# OMSW — Online Medicine Shopping Website (Group F1)

Flask 3.1 + SQLite web shop for medicines, built from `../Phase-2/stage1-srs` (SRS v2.1: FR-001..FR-082,
NFR-001..NFR-033) and the class diagrams in `../Phase-2/stage4-class-diagrams`. All commands below run in this
`Website-Code/` folder; the repository root holds only `Phase-1/`, `Phase-2/`, `Website-Code/`, `.gitignore` and `README.md`. The implementation plan is
`docs/superpowers/plans/2026-11-28-omsw-phase2-implementation.md`.

## Commands

```bash
pip install -r requirements.txt -r requirements-dev.txt
flask --app omsw init-db                 # create tables + default settings (safe to re-run)
flask --app omsw create-admin            # prompts for name, e-mail, password
flask --app omsw run --debug             # http://127.0.0.1:5000 ; e-mails land in instance/outbox/*.eml
python3 -m pytest tests --ignore=tests/e2e -q          # unit + integration (~45 s)
python3 -m pytest tests/e2e -q                         # headless Chrome (needs Playwright + Chrome)
python3 .claude/skills/omsw-verify/scripts/verify.py   # everything + requirement evidence report
flask --app omsw backup-db /path/backup.sqlite3        # online backup (NFR-025)
```

## Architecture (keep it this way)

- `omsw/controllers/` — HTTP only: parse the request, call a service, render. **No SQL** (enforced by
  `tests/test_architecture.py`).
- `omsw/services/` — business rules and transactions. `omsw/domain.py` — pure rules (billing, order
  transitions, Luhn). `omsw/repositories/` — SQL, parameterised only.
- `omsw/adapters/` — `IPaymentGateway` (SimulatedGateway, test mode) and `INotificationService`
  (Outbox/SMTP), file storage (prescriptions Fernet-encrypted). Services never import concrete adapters.
- Every multi-step write goes through `db.transaction()` (BEGIN IMMEDIATE, re-entrant). E-mails are queued with
  `notifications.send_after_commit` so a rolled-back change sends nothing and a mail failure undoes nothing.
- Business values (delivery fee, threshold, reorder level, max qty) come from the `settings` table, never code.
- Times: `clock.now()` (UTC) and `clock.today()` (store date, Africa/Cairo). Tests freeze time with
  `app.config["NOW"]`.

## Non-negotiable rules

- Prescription-only orders leave AWAITING_RX **only** through pharmacist approval (BR-1, NFR-004).
- Stock never negative; reduce/restore only through `InventoryService` (audited, Observer alerts).
- Never store or log card numbers/CVV, passwords, tokens or prescription contents (NFR-011, NFR-020).
- A customer only ever sees their own data: return 404 (not 403) for other people's records (NFR-013).
- No fake data, placeholder buttons, hard-coded success states or TODOs in place of an implementation.
- Every requirement change: update `.claude/skills/omsw-verify/references/requirements.json`.

## Skills and plugins — when to use which

Installed for this project via `.claude/settings.json` (run `scripts/setup-claude-plugins.sh` once per
machine). Skills from the claude.ai account (`code-review`, `skill-creator`, `frontend-design-anchors`) sync in
automatically — do not install second copies.

| Situation | Use | Notes |
|---|---|---|
| Any new feature or bug fix | `superpowers:test-driven-development` | Failing test first, watch it fail, minimal code, watch it pass. No production code without a red test. |
| Work with more than ~3 steps | `superpowers:writing-plans` → `superpowers:executing-plans` | Plans live in `docs/superpowers/plans/`. Execute task by task, committing after each green task. |
| A test fails or behaviour is wrong | `superpowers:systematic-debugging` | Reproduce → find root cause → failing test → fix. No guess-and-check patches. |
| About to say "done", "fixed", "passing" | `superpowers:verification-before-completion` **then** `omsw-verify` | Only claim what this run's output shows. `omsw-verify` gives per-requirement evidence. |
| Branch ready for review | `superpowers:requesting-code-review`, then the `code-review` plugin on the PR | The skill prepares the review request; the plugin reviews the pull request. |
| After a feature passes, before review | `code-simplifier` | Readability only; behaviour must not change — re-run the full suite after. |
| Parallel or risky work | `superpowers:using-git-worktrees` | One worktree per feature branch; never commit to `main` directly. |
| Library API question (Flask, Werkzeug, Jinja2, pytest, Playwright, cryptography, Bootstrap 5.3) | `context7` | Ask for the version pinned in `requirements*.txt` / `omsw/static/vendor`, not the latest. |
| Exploring the running site, reproducing a UI bug | `playwright` MCP | Regression tests themselves stay in `tests/e2e` (Python Playwright), so CI does not need the MCP. |
| Issues, PRs, CI status | `github` MCP | Needs `GITHUB_PERSONAL_ACCESS_TOKEN`. Never force-push or delete branches without the owner's approval. |
| UI work | `frontend-design-anchors` for discipline; tokens in `omsw/static/css/omsw.css` | Keep the pharmacy style chosen by the team (2026-11-29): white/lavender surfaces, purple `#5B3FD6` / indigo `#4528B5` accent, rounded cards with soft shadows, system sans, line icons from `templates/_icons.html` (no inline styles: CSP). Real content only, no invented features. |
| A repeated procedure worth reusing | `skill-creator` | Project skills go in `.claude/skills/`. |

## Git

- Feature branches (`feature/...`), commits per completed, tested task, PR into `main`.
- Commit the regenerated `docs/verification/REQUIREMENTS_CHECKLIST.md` with the code it describes.
- Never commit `instance/` (database, outbox, prescriptions), `.env` or tokens.
