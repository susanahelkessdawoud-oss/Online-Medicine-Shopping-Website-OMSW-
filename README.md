# Online Medicine Shopping Website (OMSW)

Software Engineering course project — Group F1, Egyptian Chinese University (2026/2027).

OMSW is a web platform for a pharmacy: customers browse and search medicines, manage a cart, check out with card or cash on delivery, upload prescriptions for prescription-only medicines and track their orders; the pharmacist (admin) manages products, stock, orders and prescription verification.

## Repository layout

| Path | Content |
|---|---|
| `docs/phase1/` | Phase I SRS (v1.0) |
| `docs/phase2/stage1-srs/` | SRS v2.1 (`OMSW_SRS_v2.1_Phase2.docx`), use case, activity, state-machine, ER and initial class diagrams (`.drawio`) |
| `docs/phase2/stage2-sequence/` | Sequence diagrams SD-01 … SD-12 and system sequence diagrams SSD-01 … SSD-12 |
| `docs/phase2/stage3-communication/` | Communication diagrams COM-01 … COM-05 |
| `docs/phase2/stage4-class-diagrams/` | Class diagrams V2 and V3 and the final quality check |
| `docs/phase2/stage5-architecture/` | ARCH-01 system architecture (layers + deployment), PKG-01 package diagram, IMPL-01 implementation class diagram (MVC), OBJ-01 object diagram; `scripts/` regenerate their data from the code |
| `docs/phase2/stage6-design-patterns/` | PAT-01 Observer, PAT-02 Adapter, PAT-03 Repository — as implemented |
| `docs/phase2/stage7-testing/` | Responsive-design measurements and 60 screenshots (`scripts/capture_screens.py`) |
| `docs/phase2/OMSW_Phase2_Architecture_Implementation_Testing.docx` | Architecture, implementation modules, MVC, object diagram, design patterns, front end, test cases with actual results, traceability, project management, setup, rubric matrix |
| `docs/phase2/DIAGRAM_INVENTORY.md`, `RUBRIC_COMPLETION.md` | Every diagram with its review status; every rubric item with deliverable, path, status and evidence |
| `docs/phase2/poster/` | A2 poster (PDF) and preview |
| `docs/superpowers/plans/` | Phase 2 implementation plan |
| `docs/verification/REQUIREMENTS_CHECKLIST.md` | Evidence for every requirement (generated) |
| `omsw/` | Flask application: controllers, services, repositories, adapters, templates, static |
| `tests/` | pytest unit/integration tests; `tests/e2e/` headless-Chrome journeys |
| `.claude/` | Claude Code project settings and the `omsw-verify` skill |

All diagrams are editable Draw.io files: open them at https://app.diagrams.net (File → Open from → Device).

## Run it locally

Requires Python 3.12 or newer.

```bash
python3 -m venv .venv && . .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt
flask --app omsw init-db
flask --app omsw create-admin                        # the pharmacist account (prompts for details)
flask --app omsw run --debug                         # open http://127.0.0.1:5000
```

- **E-mail in development** is not sent: each message (verification link, reset link, order confirmation) is
  written to `instance/outbox/*.eml`. Open the newest file to follow a link. For real mail set
  `OMSW_NOTIFIER=smtp` and `OMSW_SMTP_HOST`, `OMSW_SMTP_PORT`, `OMSW_SMTP_USER`, `OMSW_SMTP_PASSWORD`,
  `OMSW_MAIL_FROM`, `OMSW_ADMIN_EMAIL`, `OMSW_BASE_URL`.
- **Card payments are simulated** (test mode, shown on the checkout page): `4242 4242 4242 4242` is approved,
  `4000 0000 0000 0002` is declined, any expiry in the future, any 3-digit code.
- **The catalogue starts empty.** Log in as the admin, add categories and products (Admin → Categories,
  Products), then shop as a customer.

## Tests and requirement verification

```bash
python3 -m pytest tests --ignore=tests/e2e -q                 # unit + integration
python3 -m playwright install chromium                        # once, for the browser tests
python3 -m pytest tests/e2e -q                                # headless browser journeys
python3 .claude/skills/omsw-verify/scripts/verify.py          # all tests + coverage + requirement report
```

The last command rewrites `docs/verification/REQUIREMENTS_CHECKLIST.md`, listing for every FR/NFR the tests
that prove it, their result, and what is only partly verified or left to deployment.

## Production notes

- Set `OMSW_SECRET_KEY` and `OMSW_FILE_KEY` (prescription encryption key) to long random values and keep them
  secret; losing `OMSW_FILE_KEY` makes stored prescriptions unreadable.
- Serve behind a web server with HTTPS (NFR-008) and set `OMSW_SECURE_COOKIES=1`.
- Back up daily (NFR-025): `flask --app omsw backup-db /backups/omsw-$(date +%F).sqlite3` from cron, and back up
  `instance/prescriptions/` with the same retention (3 years, NFR-018).
- Replace `SimulatedGateway` with a real payment provider adapter before taking real payments.

## Working on it with Claude Code

`CLAUDE.md` describes the architecture rules and which skill to use when. Run `scripts/setup-claude-plugins.sh`
once to install the project's Claude Code plugins (Superpowers, Code Simplifier, Playwright MCP, Context7,
GitHub MCP) from Anthropic's official marketplace.

## Team

Mohammad Mostafa Mohammad · Kenzy Amir Mahmoud · Thomas Fekry Fayez · Susanah El Kess Dawoud · Judy Melouk

Supervised by Dr. Heba Hamdy and Eng. Nada Mohsen.
