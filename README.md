<p align="center"><img src="Website-Code/assets/omsw-banner.png" alt="OMSW — Online Medicine Shopping Website" width="100%"></p>

<h1 align="center">OMSW — Online Medicine Shopping Website</h1>

<p align="center"><b>Order medicines online. Prescription medicines are dispensed only after a pharmacist approves the prescription.</b></p>

<p align="center">
  <img alt="Python 3.12+" src="https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white">
  <img alt="Flask 3.1" src="https://img.shields.io/badge/Flask-3.1-000000?logo=flask&logoColor=white">
  <img alt="SQLite 3" src="https://img.shields.io/badge/SQLite-3-003B57?logo=sqlite&logoColor=white">
  <img alt="Bootstrap 5.3" src="https://img.shields.io/badge/Bootstrap-5.3-7952B3?logo=bootstrap&logoColor=white">
  <img alt="Tests: 204 passing on the last run" src="https://img.shields.io/badge/tests-204%20passing-12704A">
  <img alt="UML: draw.io" src="https://img.shields.io/badge/UML-draw.io-F08705">
</p>

<p align="center">
  <a href="#run-it-locally">Run it</a> ·
  <a href="#screenshots">Screenshots</a> ·
  <a href="Phase-2/OMSW_Phase2_Architecture_Implementation_Testing.docx">Phase 2 report</a> ·
  <a href="Phase-2/stage1-srs/OMSW_SRS_v2.1_Phase2.docx">SRS v2.1</a> ·
  <a href="Phase-2/RUBRIC_COMPLETION.md">Rubric checklist</a> ·
  <a href="Website-Code/docs/USER_GUIDE.md">User guide</a>
</p>

Software Engineering course project — **Group F1**, Egyptian Chinese University (2026/2027).

OMSW is a working online pharmacy. Customers browse and search medicines, fill a cart with an automatic bill, check
out by card (simulated gateway, test mode) or cash on delivery, upload a prescription for prescription-only medicines
and follow their orders. The pharmacist (admin) reviews prescriptions, processes orders, and manages products,
categories, stock, customers and business settings.

| Folder | What is inside |
|---|---|
| [`Phase-1/`](Phase-1) | The approved Phase 1 SRS |
| [`Phase-2/`](Phase-2) | SRS v2.1, all 45 editable UML diagrams (draw.io), the Phase 2 report, the poster and the test evidence |
| [`Website-Code/`](Website-Code) | The website: Flask application, database schema, tests and technical documentation |

| | |
|---|---|
| Stack | Python 3.12+ · Flask 3.1 · Jinja2 · SQLite 3 · Bootstrap 5.3 (vendored) |
| Tests | 204 test cases (pytest; 16 run in headless Chrome with Playwright), all passing on the last run |
| Requirements | 115 (FR-001 … FR-082, NFR-001 … NFR-033): 102 verified by tests, 9 partly, 0 failed ([checklist](Website-Code/docs/verification/REQUIREMENTS_CHECKLIST.md)) |
| Coverage | 93.0 % of business-logic lines |

## Contents

[Features](#features) · [Screenshots](#screenshots) · [Architecture](#architecture) · [Folder structure](#folder-structure) ·
[Run it locally](#run-it-locally) · [Configuration](#configuration) · [Using the website](#using-the-website) ·
[Tests](#tests-and-requirement-verification) · [Documentation and diagrams](#documentation-and-diagrams) · [Team](#team)

## Features

**Customer** — home page with search, delivery terms, categories and featured in-stock medicines · register with e-mail verification · log in (lock-out after 5 failures, 30-minute idle timeout,
password reset by e-mail) · browse categories, search and filter · product pages with availability and the Rx badge ·
cart kept between visits with line subtotals, delivery fee (free above a threshold) and total · checkout with saved
addresses, card or cash on delivery · prescription upload (JPG/PNG/PDF ≤ 5 MB, encrypted at rest) · order list,
status timeline, cancellation with refund, printable invoice · My account dashboard (orders, open orders, recent orders), profile, addresses, password, data removal.

**Pharmacist / admin** — dashboard (prescriptions to review, orders to confirm and ship, low-stock alerts) ·
approve or reject prescriptions with a reason · move orders Pending → Confirmed → Shipped → Delivered or cancel with
refund · products with pictures, Rx flag, stock, reorder level and expiry (expired products hidden automatically) ·
categories · restocking and low-stock alerts (e-mailed) · customers (activate/deactivate) · settings (delivery fee,
threshold, reorder level, max quantity) · audit log.

**Design** — white and lavender surfaces, purple/indigo accent, rounded cards with soft shadows and line icons; the same look on mobile and desktop.

**Everywhere** — role-based access (other customers' records return 404), CSRF protection on every form, scrypt
password hashes, card numbers never stored, every e-mail sent only after the database change commits, responsive
from 360 px.

## Screenshots

Real screenshots of the running application with test data, taken by
[`capture_screens.py`](Phase-2/stage7-testing/scripts/capture_screens.py) in headless Chrome
(all 60 captures: [`Phase-2/stage7-testing/screenshots`](Phase-2/stage7-testing/screenshots)).

| Desktop (1280 px) | Phone (360 px) |
|---|---|
| <img src="Phase-2/stage7-testing/screenshots/home__desktop-1280.png" alt="Home page, desktop" width="560"> | <img src="Phase-2/stage7-testing/screenshots/home__mobile-360.png" alt="Home page, phone" width="180"> |
| <img src="Phase-2/stage7-testing/screenshots/checkout__desktop-1280.png" alt="Checkout, desktop" width="560"> | <img src="Phase-2/stage7-testing/screenshots/checkout__mobile-360.png" alt="Checkout, phone" width="180"> |
| <img src="Phase-2/stage7-testing/screenshots/order-detail__desktop-1280.png" alt="Order detail with status timeline, desktop" width="560"> | <img src="Phase-2/stage7-testing/screenshots/order-detail__mobile-360.png" alt="Order detail, phone" width="180"> |
| <img src="Phase-2/stage7-testing/screenshots/admin-prescriptions__desktop-1280.png" alt="Pharmacist prescription queue, desktop" width="560"> | <img src="Phase-2/stage7-testing/screenshots/admin-prescriptions__mobile-360.png" alt="Prescription queue, phone" width="180"> |
| <img src="Phase-2/stage7-testing/screenshots/admin-inventory__desktop-1280.png" alt="Inventory, desktop" width="560"> | <img src="Phase-2/stage7-testing/screenshots/admin-inventory__mobile-360.png" alt="Inventory, phone" width="180"> |

## Architecture

Layered **Model-View-Controller**: Flask blueprints (controllers) render Jinja2 templates (views) and call services
and pure domain rules (model), which use repositories and the SQLite database. Payment, e-mail and file storage are
**adapters** registered in `app.extensions`; stock changes notify **observers** (low-stock alerts). The rules are
enforced by `tests/test_architecture.py` (no SQL in controllers, no concrete adapters in services).

<img src="Website-Code/assets/diagrams/ARCH-01-preview.png" alt="ARCH-01 system architecture" width="100%">

<sub>Preview of [ARCH-01](Phase-2/stage5-architecture/ARCH-01-SystemArchitecture.drawio) — open the `.drawio` file in diagrams.net to zoom or edit.</sub>

Design patterns in the code: **Observer** (`InventoryService` → `IStockObserver` ← `StockAlertService`),
**Adapter** (`IPaymentGateway` ← `SimulatedGateway`; `OutboxNotifier` / `SmtpNotifier`), **Repository**
(`UserRepository`, `ProductRepository`, `SettingsRepository`), plus MVC and a unit of work (`db.transaction()`).
Details, participants and tests: [Phase 2 report, Section 6](Phase-2/OMSW_Phase2_Architecture_Implementation_Testing.docx).

## Folder structure

```
Online-Medicine-Shopping-Website-OMSW-/
├── Phase-1/                   approved Phase 1 SRS (PDF)
├── Phase-2/                   Phase 2 deliverables
│   ├── stage1-srs/            SRS v2.1 (.docx), use case, activity, state machine, ERD, class diagram V1
│   ├── stage2-sequence/       12 sequence + 12 system sequence diagrams and their document
│   ├── stage3-communication/  5 communication diagrams and their document
│   ├── stage4-class-diagrams/ class diagrams V2 and V3 (design patterns)
│   ├── stage5-architecture/   architecture, package, implementation (MVC) and object diagrams
│   ├── stage6-design-patterns/ Observer, Adapter, Repository as implemented
│   ├── stage7-testing/        responsive measurements and 60 screenshots
│   ├── poster/                A2 poster (PDF)
│   ├── OMSW_Phase2_Architecture_Implementation_Testing.docx   the Phase 2 report
│   ├── DIAGRAM_INVENTORY.md   every diagram with its review status
│   └── RUBRIC_COMPLETION.md   every rubric item with file, status and evidence
├── Website-Code/              the website (front end + back end) — run every command in this folder
│   ├── omsw/                  the Flask application
│   │   ├── controllers/       HTTP routes (see docs/API.md)
│   │   ├── services/          business rules and transactions
│   │   ├── repositories/      parameterised SQL
│   │   ├── adapters/          payment gateway, e-mail, encrypted file storage
│   │   ├── templates/         Jinja2 pages (views) and e-mails
│   │   ├── static/            CSS, JavaScript, Bootstrap 5.3
│   │   ├── schema.sql         the database: 16 tables
│   │   └── domain.py, db.py, seed.py, cli.py …
│   ├── tests/                 pytest (unit, integration) and tests/e2e (real browser)
│   ├── docs/                  API reference, user guide, file inventory, requirement checklist
│   ├── assets/                README cover image and diagram preview
│   ├── scripts/               documentation generator, Claude Code plugin setup
│   ├── requirements.txt       Python packages
│   └── .env.example           configuration template
├── .gitignore
└── README.md
```

Every file is explained in [Website-Code/docs/FILE_INVENTORY.md](Website-Code/docs/FILE_INVENTORY.md).

## Run it locally

Prerequisites: **Python 3.12 or newer** and Git. SQLite is part of Python; nothing else is needed.
Type the commands **one line at a time**.

**Windows (Command Prompt)**

```
git clone https://github.com/susanahelkessdawoud-oss/Online-Medicine-Shopping-Website-OMSW-.git
cd Online-Medicine-Shopping-Website-OMSW-\Website-Code
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
flask --app omsw init-db
flask --app omsw create-admin
flask --app omsw seed-demo
flask --app omsw run
```

**macOS / Linux**

```
git clone https://github.com/susanahelkessdawoud-oss/Online-Medicine-Shopping-Website-OMSW-.git
cd Online-Medicine-Shopping-Website-OMSW-/Website-Code
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
flask --app omsw init-db
flask --app omsw create-admin
flask --app omsw seed-demo
flask --app omsw run
```

Then open **http://127.0.0.1:5000**.

- `create-admin` asks for the pharmacist's name, e-mail and password (twice); type each answer and press Enter.
- `seed-demo` (optional) adds a demo catalogue of medicines common in Egypt with demo prices. Products show a neutral
  icon until the pharmacist uploads a real photo under **Admin → Products → Edit**.
- **E-mail in development** is not sent: each message (verification link, reset link, order confirmation, status
  change, low-stock alert) is written to `instance/outbox/*.eml`. Open the newest file to follow a link.
- **Card payments are simulated** (test mode, shown on the checkout page): `4242 4242 4242 4242` is approved,
  `4000 0000 0000 0002` is declined; any future expiry and any 3-digit code. No real payment is made.
- To start again with an empty shop, stop the server (Ctrl+C), delete `instance/omsw.sqlite3` and run `init-db` again.
- `instance/` (database, encrypted prescriptions, e-mails) and `.env` are never committed.

## Configuration

All settings are environment variables (or lines in `.env`); every one has a safe development default in
`omsw/config.py`. The template with explanations is [`.env.example`](Website-Code/.env.example).

| Variable | Default | Purpose |
|---|---|---|
| `OMSW_SECRET_KEY` | development key (warning logged) | Signs sessions — **set in production** |
| `OMSW_FILE_KEY` | derived from the secret key | Fernet key for prescription files — **set in production, keep safe** |
| `OMSW_SECURE_COOKIES` | `0` | `1` when served over HTTPS |
| `OMSW_DATABASE`, `OMSW_UPLOAD_FOLDER`, `OMSW_IMAGE_FOLDER`, `OMSW_OUTBOX` | under `instance/` | Storage locations |
| `OMSW_BASE_URL` | `http://localhost:5000` | Used in e-mailed links |
| `OMSW_TIMEZONE` | `Africa/Cairo` | Store date (expiry, "today") |
| `OMSW_NOTIFIER` | `outbox` | `smtp` to send real e-mail with `OMSW_SMTP_HOST`, `_PORT`, `_USER`, `_PASSWORD`, `OMSW_MAIL_FROM` |
| `OMSW_ADMIN_EMAIL` | `pharmacist@omsw.local` | Receives low-stock alerts |

Business values (delivery fee, free-delivery threshold, reorder level, maximum quantity) are not configuration:
the pharmacist changes them under **Admin → Settings**.

**Production:** set the two keys, serve behind HTTPS with `OMSW_SECURE_COOKIES=1`, back up daily with
`flask --app omsw backup-db /backups/omsw-$(date +%F).sqlite3` together with `instance/prescriptions/`, and replace
`SimulatedGateway` with a real payment-provider adapter before taking real payments.

## Using the website

1. Log in as the admin you created → **Dashboard**. Add categories and products (or run `seed-demo`).
2. Log out, **Create account** as a customer, open the verification e-mail in `instance/outbox/`, log in.
3. Search, add products to the **Cart**, **Checkout**: choose the address and payment, upload a prescription if the
   cart has an Rx product, **Place order**.
4. As the admin: **Prescriptions → Approve and confirm order**, then **Orders → Mark as shipped / delivered**.
5. As the customer: **My orders** shows the timeline; **Invoice → Print**; **Cancel order** while allowed.

Full guide for both roles: [Website-Code/docs/USER_GUIDE.md](Website-Code/docs/USER_GUIDE.md). Every route: [Website-Code/docs/API.md](Website-Code/docs/API.md).

## Tests and requirement verification

In the `Website-Code` folder:

```bash
pip install -r requirements-dev.txt
python -m pytest tests --ignore=tests/e2e -q                  # unit + integration
python -m playwright install chromium                         # once, for the browser tests
python -m pytest tests/e2e -q                                 # headless browser journeys
python .claude/skills/omsw-verify/scripts/verify.py           # all tests + coverage + requirement report
```

The last command rewrites [`Website-Code/docs/verification/REQUIREMENTS_CHECKLIST.md`](Website-Code/docs/verification/REQUIREMENTS_CHECKLIST.md):
for every FR/NFR the tests that prove it and their result, and what is only partly verified or left to deployment.
Test cases with the template and actual results: Phase 2 report, Section 8 and Appendix A.

## Documentation and diagrams

| Document | File |
|---|---|
| SRS v2.1 (requirements, use cases, ERD, RTM, test catalogue) | [Phase-2/stage1-srs/OMSW_SRS_v2.1_Phase2.docx](Phase-2/stage1-srs/OMSW_SRS_v2.1_Phase2.docx) |
| Phase 2 report (architecture, modules, MVC, patterns, front end, tests, rubric matrix) | [Phase-2/OMSW_Phase2_Architecture_Implementation_Testing.docx](Phase-2/OMSW_Phase2_Architecture_Implementation_Testing.docx) |
| Rubric completion matrix | [Phase-2/RUBRIC_COMPLETION.md](Phase-2/RUBRIC_COMPLETION.md) |
| Diagram inventory (review status of every diagram) | [Phase-2/DIAGRAM_INVENTORY.md](Phase-2/DIAGRAM_INVENTORY.md) |
| Poster (A2) | [Phase-2/poster/OMSW_Poster_A2.pdf](Phase-2/poster/OMSW_Poster_A2.pdf) |
| Phase 1 SRS | [Phase-1/OMSW_SRS_Phase1.pdf](Phase-1/OMSW_SRS_Phase1.pdf) |

All 45 diagrams are editable draw.io files — open them at https://app.diagrams.net (File → Open from → Device):

| Diagrams | Folder |
|---|---|
| Use case UCD-01, activity AD-01…03, state machine SM-01, ERD-01, class diagram V1 | [stage1-srs](Phase-2/stage1-srs) |
| Sequence SD-01…12 and system sequence SSD-01…12 | [stage2-sequence](Phase-2/stage2-sequence) |
| Communication COM-01…05 | [stage3-communication](Phase-2/stage3-communication) |
| Class diagrams V2 (design) and V3 (with design patterns) | [stage4-class-diagrams](Phase-2/stage4-class-diagrams) |
| Architecture ARCH-01, package PKG-01, implementation class diagram (MVC) IMPL-01, object diagram OBJ-01 | [stage5-architecture](Phase-2/stage5-architecture) |
| Design patterns PAT-01 Observer, PAT-02 Adapter, PAT-03 Repository | [stage6-design-patterns](Phase-2/stage6-design-patterns) |

## Working on it with Claude Code

`Website-Code/CLAUDE.md` describes the architecture rules and which skill to use when. Run `Website-Code/scripts/setup-claude-plugins.sh`
once per machine to install the project's Claude Code plugins.

## Team

Mohammad Mostafa Mohammad · Kenzy Amir Mahmoud · Thomas Fekry Fayez · Susanah El Kess Dawoud · Judy Melouk

Supervised by Dr. Heba Hamdy and Eng. Nada Mohsen.
