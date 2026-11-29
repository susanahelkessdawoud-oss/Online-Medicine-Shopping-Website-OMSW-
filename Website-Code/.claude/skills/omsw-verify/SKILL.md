---
name: omsw-verify
description: Verify the OMSW (Online Medicine Shopping Website) against its SRS v2.1 requirements with evidence. Runs every unit, integration and headless-Chrome test, measures business-logic coverage, maps each result to FR-001..FR-082 and NFR-001..NFR-033, and regenerates docs/verification/REQUIREMENTS_CHECKLIST.md. Use this before claiming any OMSW feature, fix or task is done, before committing or opening a PR, when asked "does it meet the requirements", "is FR-0xx implemented", "run the tests", "verify", or when a requirement or test is added or changed — even if the user only asks to "check" or "test" the project.
---

# OMSW requirement verification

Evidence before claims. A requirement is "done" only when this skill reports it **Verified** (every mapped test
passed in this run) — never from reading the code or from an earlier run.

## Run it

From the Website-Code folder:

```bash
python3 .claude/skills/omsw-verify/scripts/verify.py              # everything, incl. browser tests (~1 min)
python3 .claude/skills/omsw-verify/scripts/verify.py --skip-e2e   # no browser available
python3 .claude/skills/omsw-verify/scripts/verify.py --only FR-040 NFR-027   # print only these (still runs all)
```

Needs Python 3.12+ and `pytest` (requirements-dev.txt). Browser tests need Playwright for Python and Chrome or
Chromium on PATH (or `OMSW_CHROME=/path/to/chrome`); without them they are reported **Not run**, never as passed.
Exit code 1 means a mapped test failed or is missing, or coverage is under 70 % (NFR-029).

## Read the result

The script prints one line per requirement and writes `docs/verification/REQUIREMENTS_CHECKLIST.md` with the
commit, environment, test counts, coverage per file, and for every requirement its status, the exact tests
used as evidence with their outcome, and a note.

| Status | Meaning | What to do |
|---|---|---|
| Verified | every mapped test passed now | nothing |
| Partly verified | tests pass but cover part of the requirement | the note says which part is unproven — say so when reporting |
| Deviation | implemented differently from the SRS on purpose | the note records why; do not call it compliant |
| Deployment step / Not verified | cannot be proven by code here (HTTPS, uptime, load) | list it as an open item for the user |
| Not run | a mapped test was skipped (e.g. no browser) | run it where it can run before claiming it |
| FAILED | a mapped test failed or no longer exists | fix with systematic debugging, then re-run |

When reporting to the user, quote the summary line and any non-Verified items with their notes. Do not round
"Partly verified" up to "done".

## Keep the map honest

The requirement → test map is `references/requirements.json` (requirement text copied from SRS v2.1).

- New or changed requirement: add or update its entry, with `kind` one of `automated`, `partial`, `deviation`,
  `deployment`, `not-verified`, `coverage`, the test keys (`file_stem::test_name`, e.g.
  `test_checkout::test_card_declined_creates_no_order`, `e2e/test_journeys::test_rx_order_approved_by_pharmacist`)
  and a `note` for anything not `automated`.
- New test that proves a requirement: add its key to that requirement.
- Never map a test that does not actually exercise the requirement, and never change a `partial`/`not-verified`
  entry to `automated` without adding the test that closes the gap.
- A renamed or deleted test makes its requirements FAILED ("MISSING TEST") — that is intended.

Commit the regenerated checklist together with the code it describes.
