#!/usr/bin/env python3
"""OMSW requirement verification.

Runs the whole test suite (unit, integration, browser), measures line coverage of the business logic with
Python's built-in sys.monitoring, maps every test result onto the SRS v2.0 requirements in
references/requirements.json and writes an evidence report.

Usage (from the repository root):
    python3 .claude/skills/omsw-verify/scripts/verify.py                 # full run, writes the checklist
    python3 .claude/skills/omsw-verify/scripts/verify.py --skip-e2e      # no browser tests
    python3 .claude/skills/omsw-verify/scripts/verify.py --only FR-040 NFR-027
Exit code 0 = nothing failed; 1 = a mapped test failed, a mapped test is missing, or coverage < target.
Needs Python >= 3.12 (sys.monitoring) and pytest. Browser tests need Playwright + Chrome (else reported NOT RUN).
"""
import argparse
import datetime
import json
import os
import platform
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
SKILL = Path(__file__).resolve().parents[1]
COVERED_PARTS = ("omsw/services", "omsw/repositories", "omsw/adapters", "omsw/domain.py")
COVERAGE_TARGET = 70.0


# ---- coverage with sys.monitoring (no third-party package) -------------------------------------------
class LineCoverage:
    def __init__(self, root: Path, parts):
        self.root = root
        self.targets = {str((root / p).resolve()) for p in parts}
        self.hits: dict[str, set[int]] = {}

    def _wanted(self, filename: str) -> bool:
        return any(filename == t or filename.startswith(t + os.sep) for t in self.targets)

    def start(self):
        mon = sys.monitoring
        tool = mon.COVERAGE_ID
        mon.use_tool_id(tool, "omsw-verify")

        def on_line(code, line):
            if self._wanted(code.co_filename):
                self.hits.setdefault(code.co_filename, set()).add(line)
            return mon.DISABLE          # each location only needs to be seen once

        mon.register_callback(tool, mon.events.LINE, on_line)
        mon.set_events(tool, mon.events.LINE)

    def stop(self):
        mon = sys.monitoring
        mon.set_events(mon.COVERAGE_ID, 0)
        mon.free_tool_id(mon.COVERAGE_ID)

    @staticmethod
    def _executable(path: Path) -> set[int]:
        code = compile(path.read_text(encoding="utf-8"), str(path), "exec")
        lines, stack = set(), [code]
        while stack:
            c = stack.pop()
            lines.update(l for _, _, l in c.co_lines() if l is not None)
            stack.extend(k for k in c.co_consts if hasattr(k, "co_lines"))
        return lines

    def report(self):
        files = []
        for target in sorted(self.targets):
            p = Path(target)
            for f in ([p] if p.is_file() else sorted(p.rglob("*.py"))):
                exe = self._executable(f)
                if len(exe) <= 1:                # empty package markers
                    continue
                hit = self.hits.get(str(f), set()) & exe
                files.append((str(f.relative_to(self.root)), len(hit), len(exe)))
        total_hit = sum(h for _, h, _ in files)
        total = sum(t for _, _, t in files)
        return files, (100.0 * total_hit / total if total else 0.0)


# ---- test run ------------------------------------------------------------------------------------------
def run_tests(skip_e2e: bool, junit: Path, coverage: LineCoverage):
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    import pytest
    args = ["-q", "-p", "no:cacheprovider", f"--junitxml={junit}", "tests"]
    if skip_e2e:
        args += ["--ignore=tests/e2e"]
    coverage.start()
    try:
        code = pytest.main(args)
    finally:
        coverage.stop()
    return int(code)


def collect_ids():
    out = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", "tests"],
                         cwd=ROOT, capture_output=True, text=True)
    ids = set()
    for line in out.stdout.splitlines():
        if "::" in line:
            file, name = line.split("::", 1)
            ids.add(file.removeprefix("tests/").removesuffix(".py") + "::" + name.split("[")[0])
    return ids


def parse_junit(path: Path):
    """test key (e.g. 'test_cart::test_add_and_merge_lines') -> 'passed' | 'failed' | 'skipped'."""
    results: dict[str, list[str]] = {}
    for case in ET.parse(path).getroot().iter("testcase"):
        module = case.get("classname", "").removeprefix("tests.").replace(".", "/")
        key = f"{module}::{case.get('name', '').split('[')[0]}"
        if case.find("failure") is not None or case.find("error") is not None:
            outcome = "failed"
        elif case.find("skipped") is not None:
            outcome = "skipped"
        else:
            outcome = "passed"
        results.setdefault(key, []).append(outcome)
    merged = {}
    for key, outcomes in results.items():
        merged[key] = "failed" if "failed" in outcomes else ("skipped" if all(o == "skipped" for o in outcomes) else "passed")
    return merged


# ---- requirement status --------------------------------------------------------------------------------
LABELS = {"VERIFIED": "Verified", "PARTIAL": "Partly verified", "DEVIATION": "Deviation (recorded)",
          "DEPLOYMENT": "Deployment step", "NOT_VERIFIED": "Not verified", "FAILED": "FAILED", "NOT_RUN": "Not run"}


def status_of(req, results, known_ids, coverage_pct):
    kind, tests = req["kind"], req.get("tests", [])
    if kind == "coverage":
        return ("VERIFIED" if coverage_pct >= COVERAGE_TARGET else "FAILED"), [f"line coverage {coverage_pct:.1f} %"]
    evidence, outcomes = [], []
    for t in tests:
        if t not in known_ids:
            outcomes.append("missing")
            evidence.append(f"{t} (MISSING TEST)")
            continue
        o = results.get(t, "not run")
        outcomes.append(o)
        evidence.append(f"{t} ({o})")
    if "failed" in outcomes or "missing" in outcomes:
        return "FAILED", evidence
    if kind == "deployment":
        return "DEPLOYMENT", evidence
    if kind == "not-verified":
        return "NOT_VERIFIED", evidence
    if any(o != "passed" for o in outcomes):
        return "NOT_RUN", evidence
    return {"automated": "VERIFIED", "partial": "PARTIAL", "deviation": "DEVIATION"}[kind], evidence


def git(*args):
    try:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    except OSError:
        return ""


def dirty(report_path: Path) -> bool:
    """Uncommitted changes other than the report this script is about to write."""
    top = Path(git("rev-parse", "--show-toplevel") or ROOT)       # git status paths are relative to the repository root
    report = str(report_path.resolve().relative_to(top)) if report_path.resolve().is_relative_to(top) else ""
    lines = [l for l in git("status", "--porcelain").splitlines() if l[3:].strip() != report]
    return bool(lines)


def chrome_version():
    import shutil
    exe = os.environ.get("OMSW_CHROME") or shutil.which("google-chrome") or shutil.which("chromium")
    if not exe:
        return "not found"
    try:
        return subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=20).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return exe


def write_report(path: Path, reqs, rows, files, coverage_pct, exit_code, skip_e2e, results):
    counts = {}
    for _, st, _ in rows:
        counts[st] = counts.get(st, 0) + 1
    passed = sum(1 for o in results.values() if o == "passed")
    failed = sum(1 for o in results.values() if o == "failed")
    skipped = sum(1 for o in results.values() if o == "skipped")
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    out = [
        "# OMSW — Requirements verification checklist",
        "",
        f"Generated by `.claude/skills/omsw-verify/scripts/verify.py` on {now}. Do not edit by hand; re-run the script.",
        "",
        "| | |", "|---|---|",
        f"| Source of requirements | {reqs['source']} |",
        f"| Commit | `{git('rev-parse', '--short', 'HEAD')}` on `{git('rev-parse', '--abbrev-ref', 'HEAD')}`"
        f"{' (uncommitted changes)' if dirty(path) else ''} |",
        f"| Python | {platform.python_version()} |",
        f"| Browser | {'skipped (--skip-e2e)' if skip_e2e else chrome_version()} |",
        f"| Test functions | {passed} passed, {failed} failed, {skipped} skipped — parameterised cases merged "
        f"(pytest exit code {exit_code}) |",
        f"| Business-logic line coverage | {coverage_pct:.1f} % (target {COVERAGE_TARGET:.0f} %) |",
        "",
        "## Summary",
        "",
        "| Status | Requirements |", "|---|---|",
    ]
    for key in ("VERIFIED", "PARTIAL", "DEVIATION", "DEPLOYMENT", "NOT_VERIFIED", "NOT_RUN", "FAILED"):
        if counts.get(key):
            out.append(f"| {LABELS[key]} | {counts[key]} |")
    out += ["", "Statuses: **Verified** = every mapped test passed. **Partly verified** = the tests pass but cover only "
            "part of the requirement (see note). **Deviation** = implemented differently from the SRS, recorded in the note. "
            "**Deployment step** / **Not verified** = cannot be proven by code in this environment.", ""]
    for prefix, title in (("FR-", "Functional requirements"), ("NFR-", "Non-functional requirements")):
        out += [f"## {title}", "", "| ID | Requirement | Status | Evidence | Note |", "|---|---|---|---|---|"]
        for req, st, evidence in rows:
            if not req["id"].startswith(prefix):
                continue
            text = (req["title"] + ": " if req.get("title") else "") + req["text"]
            text = text if len(text) <= 160 else text[:157] + "…"
            ev = "<br>".join(f"`{e}`" for e in evidence) or "—"
            out.append(f"| {req['id']} | {text.replace('|', '/')} | **{LABELS[st]}** | {ev} | "
                       f"{req.get('note', '').replace('|', '/')} |")
        out.append("")
    out += ["## Coverage by file", "", "| File | Lines hit | Executable lines | % |", "|---|---|---|---|"]
    for f, hit, total in files:
        out.append(f"| `{f}` | {hit} | {total} | {100 * hit / total:.0f} |")
    out.append("")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(out), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--skip-e2e", action="store_true", help="do not run the browser tests")
    ap.add_argument("--only", nargs="*", help="limit the printed summary to these requirement IDs")
    ap.add_argument("--out", default="docs/verification/REQUIREMENTS_CHECKLIST.md")
    ap.add_argument("--json", help="also write machine-readable results to this file")
    args = ap.parse_args()

    reqs = json.loads((SKILL / "references" / "requirements.json").read_text(encoding="utf-8"))
    known_ids = collect_ids()
    coverage = LineCoverage(ROOT, COVERED_PARTS)
    with tempfile.TemporaryDirectory() as tmp:
        junit = Path(tmp) / "junit.xml"
        exit_code = run_tests(args.skip_e2e, junit, coverage)
        results = parse_junit(junit) if junit.exists() else {}
    files, pct = coverage.report()
    rows = [(r, *status_of(r, results, known_ids, pct)) for r in reqs["requirements"]]
    write_report(ROOT / args.out, reqs, rows, files, pct, exit_code, args.skip_e2e, results)
    if args.json:
        Path(args.json).write_text(json.dumps([{"id": r["id"], "status": s, "evidence": e} for r, s, e in rows],
                                              indent=1), encoding="utf-8")

    shown = [x for x in rows if not args.only or x[0]["id"] in args.only]
    print(f"\n{'ID':9} {'STATUS':22} EVIDENCE")
    for req, st, ev in shown:
        bad = [e for e in ev if "(failed)" in e or "MISSING" in e or "coverage" in e]
        print(f"{req['id']:9} {LABELS[st]:22} {len(ev)} item(s)" + (f" — {bad[0]}" if st == "FAILED" and bad else ""))
    summary = {}
    for _, st, _ in rows:
        summary[st] = summary.get(st, 0) + 1
    print("\n" + ", ".join(f"{LABELS[k]}: {v}" for k, v in summary.items()))
    print(f"Coverage (business logic): {pct:.1f} %  |  pytest exit code: {exit_code}  |  report: {args.out}")
    failed = summary.get("FAILED", 0) or exit_code not in (0, 5)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
