"""Regenerates docs/API.md (every HTTP route) and docs/FILE_INVENTORY.md (every tracked file).

Run from the Website-Code folder:  python3 scripts/make_docs.py
Routes are read from the controllers with ast, so a route added without a description here makes the script fail
(the documentation cannot silently drift from the code). Files are taken from `git ls-files`; a file that no rule
below explains also makes the script fail.
"""
import ast
import glob
import os
import subprocess
import sys

ROOT = os.getcwd()
ROOT_DIR = subprocess.run(['git', 'rev-parse', '--show-toplevel'], capture_output=True, text=True).stdout.strip()

# ------------------------------------------------------------------------------------------------ routes
ROUTES = {
    # auth — MOD-01 Accounts and Access
    'auth.register': ('Registration form; creates an inactive account and e-mails a verification link', 'FR-001, FR-002, FR-003, FR-075'),
    'auth.verify': ('Activates the account when the e-mailed token is valid and not expired', 'FR-004'),
    'auth.resend_verification': ('Sends a new verification link', 'FR-004, FR-075'),
    'auth.login': ('Log-in form; refuses unverified, deactivated and locked accounts; locks after 5 failures', 'FR-007, FR-008, FR-009, FR-011, FR-077'),
    'auth.logout': ('Ends the session immediately (POST with CSRF token)', 'FR-014'),
    'auth.forgot_password': ('Requests a password-reset e-mail (same answer whether or not the e-mail exists)', 'FR-012, FR-076'),
    'auth.reset_password': ('Sets a new password with a valid, unexpired reset token', 'FR-012'),
    # account
    'account.profile': ('Profile page: name and phone, addresses, password change', 'FR-005, FR-006'),
    'account.change_password': ('Changes the password after checking the current one', 'FR-005'),
    'account.add_address': ('Adds a delivery address', 'FR-006'),
    'account.edit_address': ('Edits one of the customer\'s own addresses (404 for others)', 'FR-006, NFR-013'),
    'account.default_address': ('Marks an address as the default', 'FR-006'),
    'account.delete_address': ('Deletes one of the customer\'s own addresses', 'FR-006'),
    'account.remove': ('Removes the customer\'s personal data after the password is confirmed (refused while orders are open); order records are kept', 'FR-005'),
    # catalog — MOD-02
    'catalog.home': ('Storefront: categories, search box, delivery terms read from settings', 'FR-018, FR-032'),
    'catalog.favicon': ('Serves the site icon', '—'),
    'catalog.category': ('Products of one category (active, not expired); empty-state message', 'FR-018, FR-019, FR-021, FR-022'),
    'catalog.search': ('Keyword search with category and in-stock filters; empty-state suggestions', 'FR-023, FR-024, FR-025'),
    'catalog.product': ('Product details with availability and the Rx badge', 'FR-020, FR-021'),
    # cart — MOD-03
    'cart.view': ('Cart with line subtotals, delivery fee and grand total (BR-3)', 'FR-028, FR-030, FR-031, FR-032, FR-033'),
    'cart.add': ('Adds a product; guests are sent to log in and returned afterwards', 'FR-026, FR-027, FR-029'),
    'cart.update': ('Changes a line quantity (limited by stock and the maximum per product)', 'FR-028, FR-029'),
    'cart.remove': ('Removes a cart line', 'FR-028'),
    # checkout — MOD-04, MOD-05, MOD-06
    'checkout.checkout': ('Checkout: address, payment method (card in test mode or cash on delivery), prescription upload; places the order in one transaction', 'FR-036 … FR-046, FR-048, FR-049'),
    'checkout.done': ('Confirmation page with the order number', 'FR-042'),
    # orders
    'orders.my_orders': ('The customer\'s own orders, newest first', 'FR-061'),
    'orders.order_detail': ('Order details, status timeline, prescription status (404 for other customers\' orders)', 'FR-051, FR-062, NFR-013'),
    'orders.invoice': ('Printable invoice', 'FR-035'),
    'orders.cancel': ('Customer cancellation (PENDING, AWAITING_RX, CONFIRMED); refund and stock restore', 'FR-063, FR-047, FR-071'),
    'orders.prescription_file': ('Streams the decrypted prescription to its owner only', 'FR-050, NFR-013'),
    # admin — MOD-07, MOD-09
    'admin.product_image': ('Serves an uploaded product picture', 'FR-019'),
    'admin.dashboard': ('Admin dashboard: prescriptions to review, orders to confirm/ship, low-stock alerts, latest orders', 'FR-009, FR-052, FR-057, FR-072'),
    'admin.products': ('Product list including hidden products', 'FR-064 … FR-067'),
    'admin.new_product': ('Adds a product with picture, stock, reorder level and expiry date', 'FR-064, FR-065, FR-074'),
    'admin.edit_product': ('Edits a product (price changes affect new orders only)', 'FR-066, FR-065, FR-074'),
    'admin.delete_product': ('Hides a product after confirmation', 'FR-067, FR-074'),
    'admin.restore_product': ('Shows a hidden product again', 'FR-067, FR-074'),
    'admin.categories': ('Lists and adds categories (unique names)', 'FR-068'),
    'admin.rename_category': ('Renames a category', 'FR-068'),
    'admin.delete_category': ('Removes an empty category', 'FR-068'),
    'admin.audit_log': ('Audit log of product, stock, order and account changes', 'FR-074'),
    # admin_orders
    'admin_orders.orders': ('All orders, newest first, filter by status', 'FR-057'),
    'admin_orders.order_detail': ('Full order details with history and allowed next statuses', 'FR-058, FR-060'),
    'admin_orders.change_status': ('Moves an order along PENDING → CONFIRMED → SHIPPED → DELIVERED', 'FR-059, FR-060, FR-079, BR-1'),
    'admin_orders.cancel': ('Admin cancellation with reason; refund and stock restore', 'FR-047, FR-059, FR-071'),
    'admin_orders.prescriptions': ('Queue of prescriptions waiting for review', 'FR-052, FR-053'),
    'admin_orders.approve': ('Approves the prescription; the order leaves AWAITING_RX', 'FR-054, FR-056, BR-1'),
    'admin_orders.reject': ('Rejects with a mandatory reason; cancels, refunds and restores stock', 'FR-055'),
    # admin_inventory
    'admin_inventory.inventory': ('Stock, reorder level, expiry and alerts for every product', 'FR-069, FR-072, FR-073'),
    'admin_inventory.restock': ('Adds a received quantity; resolves the alert above the reorder level', 'FR-070, FR-072'),
    # admin_users
    'admin_users.users': ('Registered users with search', 'FR-015'),
    'admin_users.user_detail': ('One user with details and orders', 'FR-016'),
    'admin_users.set_active': ('Activates or deactivates an account', 'FR-017'),
    'admin_users.settings': ('Business values: delivery fee, free-delivery threshold, reorder level, maximum quantity', 'FR-082'),
}

AREA = {'auth': 'Accounts and access', 'account': 'Customer account', 'catalog': 'Catalogue and search', 'cart': 'Cart and bill',
        'checkout': 'Checkout, payment and prescription upload', 'orders': 'Customer orders', 'admin': 'Admin: dashboard, products, categories, audit',
        'media': 'Product pictures', 'admin_orders': 'Admin: orders and prescriptions', 'admin_inventory': 'Admin: inventory',
        'admin_users': 'Admin: users and settings'}


def routes():
    out = []
    for f in sorted(glob.glob('omsw/controllers/*.py')):
        t = ast.parse(open(f).read())
        bps = {}
        for n in t.body:
            if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call) and getattr(n.value.func, 'id', '') == 'Blueprint':
                pref = next((k.value.value for k in n.value.keywords if k.arg == 'url_prefix'), '')
                bps[n.targets[0].id] = (n.value.args[0].value, pref)
        for n in t.body:
            if not isinstance(n, ast.FunctionDef):
                continue
            for d in n.decorator_list:
                if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr == 'route':
                    bp, pref = bps[d.func.value.id]
                    meth = next((k.value for k in d.keywords if k.arg == 'methods'), None)
                    meth = [e.value for e in meth.elts] if meth else ['GET']
                    guards = [ast.unparse(x) for x in n.decorator_list if x is not d]
                    access = 'Public'
                    for g in guards:
                        if 'ADMIN' in g:
                            access = 'Admin'
                        elif 'CUSTOMER' in g:
                            access = 'Customer'
                        elif 'login_required' in g:
                            access = 'Logged-in user'
                    out.append((bp, n.name, ', '.join(meth), pref + d.args[0].value, access, f))
    return out


def api_md():
    rs = routes()
    missing = [f'{b}.{fn}' for b, fn, *_ in rs if f'{b}.{fn}' not in ROUTES and b != 'media']
    if missing:
        sys.exit('Routes without a description in scripts/make_docs.py: ' + ', '.join(missing))
    lines = ['# OMSW — HTTP interface (routes)', '',
             'OMSW is a server-rendered web application: each route returns an HTML page or redirects after a form POST '
             '(Post/Redirect/Get). There is no separate JSON API; the routes below are the complete interface between the '
             'browser and the back end. Generated from `omsw/controllers/*.py` by `scripts/make_docs.py`.', '',
             'Common rules for every route:', '',
             '- **POST** forms must carry the CSRF token (`security.csrf_token`); a missing or wrong token returns 400.',
             '- **Access**: *Customer* and *Admin* routes are guarded by `security.role_required`; a guest is redirected to '
             '`/login?next=…`; a user with the wrong role gets 403. Another customer\'s record returns **404** (NFR-013).',
             '- Sessions end after 30 minutes without activity (FR-013).',
             '- Errors render `errors/error.html` with the status code (400, 403, 404, 405, 413, 500).', '']
    cur = None
    for b, fn, meth, url, access, f in rs:
        if b != cur:
            cur = b
            lines += ['', f'## {AREA.get(b, b)} — `{f}`', '', '| Method | URL | Access | Function | What it does | Requirements |',
                      '|---|---|---|---|---|---|']
        desc, req = ROUTES.get(f'{b}.{fn}', ('Serves an uploaded product picture', 'FR-019'))
        lines.append(f'| {meth} | `{url}` | {access} | `{fn}` | {desc} | {req} |')
    lines += ['', '## Command-line interface (`omsw/cli.py`)', '',
              '| Command | What it does |', '|---|---|',
              '| `flask --app omsw init-db` | Creates the tables and default settings (safe to re-run) |',
              '| `flask --app omsw create-admin` | Creates the pharmacist/admin account (prompts for the password) |',
              '| `flask --app omsw seed-demo` | Fills an empty catalogue with fictional categories and products (no accounts) |',
              '| `flask --app omsw backup-db PATH` | Online backup of the database (NFR-025) |',
              '| `flask --app omsw run --debug` | Starts the development server on http://127.0.0.1:5000 |']
    open('docs/API.md', 'w').write('\n'.join(lines) + '\n')
    return len(rs)


# ------------------------------------------------------------------------------------------------ files
def doc1(path):
    try:
        d = ast.get_docstring(ast.parse(open(path).read()))
    except Exception:
        return ''
    return (d or '').strip().split('\n')[0]


TPL = {'base.html': 'Customer page layout: header, navigation, flash messages, footer', '_nav.html': 'Navigation bar partial',
       '_forms.html': 'Form macros: labelled fields with inline errors (NFR-021)'}
MODREQ = {'auth': 'MOD-01', 'account': 'MOD-01', 'accounts': 'MOD-01', 'users': 'MOD-01', 'admin_users': 'MOD-01, MOD-09',
          'users_admin': 'MOD-01, MOD-09', 'security': 'MOD-01, NFR-008…NFR-015', 'catalog': 'MOD-02', 'products': 'MOD-02, MOD-07',
          'cart': 'MOD-03', 'checkout': 'MOD-04, MOD-05, MOD-06', 'orders': 'MOD-04', 'lifecycle': 'MOD-04, MOD-05, MOD-06',
          'order_queries': 'MOD-04', 'admin_orders': 'MOD-04, MOD-06', 'payment_gateway': 'MOD-05', 'prescriptions': 'MOD-06',
          'file_storage': 'MOD-06, MOD-07', 'admin': 'MOD-07, MOD-09', 'admin_inventory': 'MOD-07', 'inventory': 'MOD-07',
          'alerts': 'MOD-07, FR-072, FR-080', 'products_admin': 'MOD-07', 'notifier': 'MOD-08', 'notifications': 'MOD-08',
          'audit': 'MOD-09, FR-074', 'settings': 'MOD-09, FR-082', 'domain': 'BR-1…BR-3', 'db': 'NFR-006, NFR-027',
          'schema': 'Database (SRS Section 7)', 'cli': 'NFR-025', 'seed': 'Demo data', 'clock': 'Store date', 'config': 'Configuration',
          'formatting': 'Views', 'validation': 'Input validation', 'filetypes': 'FR-049', 'errors': 'NFR-021', '__init__': 'Application factory'}


def explain(full):
    """Returns (purpose, related requirement, how to use) for one tracked file (path from the repository root)."""
    if full == 'README.md': return ('Repository front page: overview, cover image, screenshots, setup, links', 'GitHub usage (bonus)', 'Read on GitHub')
    if full == '.gitignore': return ('Keeps instance/ (database, uploads, e-mails), .env and caches out of Git', 'NFR-011, NFR-020', '—')
    if full.startswith('Phase-1/'): return ('Approved Phase 1 SRS (reference)', 'Phase 1', 'Open the PDF')
    p = full[len('Website-Code/'):] if full.startswith('Website-Code/') else 'docs/phase2/' + full[len('Phase-2/'):] if full.startswith('Phase-2/') else full
    base = os.path.basename(p)
    stem = os.path.splitext(base)[0]
    if p == 'CLAUDE.md': return ('Working rules for Claude Code in this repository (architecture rules, skills, Git)', 'Process', 'Read')
    if p == '.env.example': return ('Configuration template: every OMSW_* variable with safe defaults; copy to .env', 'Setup', 'cp .env.example .env')
    if p == 'requirements.txt': return ('Runtime dependencies (pinned)', 'Setup', 'pip install -r requirements.txt')
    if p == 'requirements-dev.txt': return ('Test dependencies (pytest, Playwright)', 'Testing', 'pip install -r requirements-dev.txt')
    if p.startswith('assets/'):
        if 'banner' in p: return ('Decorative cover image for the README (not a screenshot)', 'GitHub usage (bonus)', 'Edit banner-source.html, re-render')
        if p.startswith('assets/diagrams/'): return ('PNG preview of an editable diagram, shown in the README (source: the .drawio file)', 'Documentation', 'Edit the .drawio file, re-export')
    if p.startswith('scripts/'):
        if 'setup-claude-plugins' in p: return ('Installs the Claude Code plugins listed in .claude/settings.json on a team machine', 'Process', 'bash scripts/setup-claude-plugins.sh')
        if 'make_docs' in p: return ('Regenerates docs/API.md and docs/FILE_INVENTORY.md from the code and git', 'Documentation', 'python3 scripts/make_docs.py')
    if p.startswith('.claude/'):
        if p.endswith('settings.json'): return ('Claude Code project settings: enabled plugins, denied paths', 'Process', '—')
        if p.endswith('SKILL.md'): return ('omsw-verify skill: how to verify the project against the SRS', 'Testing / traceability', 'Read')
        if p.endswith('verify.py'): return ('Runs all tests, measures coverage, maps results to requirements, writes the checklist', 'Testing / traceability', 'python3 .claude/skills/omsw-verify/scripts/verify.py')
        if p.endswith('requirements.json'): return ('All 115 requirements with the tests that verify them', 'Traceability (RTM)', 'Edit when a requirement or test changes')
    if p.startswith('omsw/static/vendor/'): return ('Bootstrap 5.3.9, vendored (no CDN dependency)', 'Front end (rubric)', '—')
    if p == 'omsw/static/css/omsw.css': return ('Project stylesheet: design tokens (purple/indigo, rounded cards), components, responsive rules', 'Front end, NFR-032', 'Edit')
    if p == 'omsw/static/js/omsw.js': return ('Progressive enhancements: confirmation dialogs for destructive actions, print button, loading state on POST forms', 'Front end', 'Edit')
    if p == 'omsw/static/favicon.svg': return ('Site icon', 'Front end', '—')
    if p == 'omsw/schema.sql': return ('Executable SQL: 16 tables, keys, foreign keys, CHECK constraints, indexes, default settings', 'Database specification (rubric)', 'Run by flask init-db')
    if p == 'omsw/templates/_icons.html': return ('Line-icon macro icon(name) used across all pages (inline SVG, decorative)', 'Front end', '{% from "_icons.html" import icon %}')
    if p.startswith('omsw/templates/'):
        rel = p[len('omsw/templates/'):]
        area = rel.split('/')[0] if '/' in rel else ''
        what = TPL.get(base) or ('E-mail body: ' + stem.replace('_', ' ') if area == 'email' else
                                 f'Page template ({area or "layout"}): {stem.replace("_", " ")}')
        return (what, MODREQ.get(area, 'Front end'), 'Rendered by the matching controller')
    if p.endswith('.py') and p.startswith(('omsw/', 'tests/', 'docs/')):
        d = doc1(os.path.join(ROOT_DIR, full)) or ('Package marker' if base == '__init__.py' else '')
        if p.startswith('tests/'):
            return (d or 'Tests: ' + stem.replace('test_', '').replace('_', ' '), 'Testing (rubric)', f'python3 -m pytest {p} -q')
        if p.startswith('docs/'):
            return (d, 'Diagram / evidence generator', f'python3 ../{full} (from Website-Code)')
        key = stem if stem != '__init__' else os.path.basename(os.path.dirname(p))
        how = 'Run with flask --app omsw …' if 'controllers' in p else 'Imported by the application'
        return (d or f'{key} module', MODREQ.get(stem, MODREQ.get(key, 'Implementation')), how)
    if p.startswith('docs/superpowers/plans/'): return ('Implementation plan used for the TDD work', 'Project management', 'Read')
    if p == 'docs/verification/REQUIREMENTS_CHECKLIST.md': return ('Evidence per requirement from the latest verify run', 'Traceability, testing', 'Regenerated by verify.py')
    if p == 'docs/API.md': return ('Every HTTP route with method, access, purpose and requirements', 'Documentation', 'Regenerated by scripts/make_docs.py')
    if p == 'docs/FILE_INVENTORY.md': return ('This file: what every tracked file is for', 'Documentation', 'Regenerated by scripts/make_docs.py')
    if p == 'docs/USER_GUIDE.md': return ('How customers and the pharmacist use the website, step by step', 'Documentation', 'Read')
    if p.startswith('docs/phase2/'):
        if p.endswith('.drawio'):
            return ('Editable UML diagram (draw.io): ' + stem, 'See DIAGRAM_INVENTORY.md', 'Open in diagrams.net or draw.io desktop')
        if p.endswith('.docx'):
            if 'SRS' in base: return ('SRS v2.1 — updated requirements, use cases, ERD, RTM, test catalogue', 'SRS (rubric)', 'Open in Word')
            if 'Architecture_Implementation' in base: return ('Phase 2 report: architecture, modules, MVC, patterns, front end, tests, RTM, rubric matrix', 'Rubric items 2–7, bonuses', 'Open in Word')
            return ('Stage document explaining the diagrams of this folder', 'Diagrams', 'Open in Word')
        if '/screenshots/' in p: return ('Real screenshot of the running site (test data) at the width in the name', 'Responsive design (bonus)', 'Open the image')
        if p.endswith('responsive_results.json'): return ('Measured overflow per page and width (60 page views)', 'Responsive design (bonus)', 'Regenerated by capture_screens.py')
        if p.endswith('.json'): return ('Data extracted from the code / a real run, used to draw IMPL-01 and OBJ-01', 'Diagrams', 'Regenerated by the scripts next to it')
        if p.endswith('.pdf'): return ('A2 poster for printing', 'Poster (bonus)', 'Print at A2')
        if p.endswith('.png') and 'poster' in p: return ('Preview of the poster', 'Poster (bonus)', 'Open the image')
        if base == 'DIAGRAM_INVENTORY.md': return ('Every diagram: rubric item, file, review status, remaining issue', 'Diagrams', 'Read')
        if base == 'RUBRIC_COMPLETION.md': return ('Every rubric item: deliverable, path, status, evidence', 'All', 'Read')
    return None


def inventory_md():
    files = subprocess.run(['git', 'ls-files'], cwd=ROOT_DIR, capture_output=True, text=True).stdout.split()
    extra = ['Website-Code/docs/API.md', 'Website-Code/docs/FILE_INVENTORY.md', 'Website-Code/docs/USER_GUIDE.md']
    files = sorted(set(files) | {e for e in extra if os.path.exists(os.path.join(ROOT_DIR, e))})
    unexplained = [f for f in files if explain(f) is None]
    if unexplained:
        sys.exit('Files without an explanation in scripts/make_docs.py: ' + ', '.join(unexplained))
    groups = {}
    for f in files:
        parts = f.split('/')
        sub = '(repository root)' if len(parts) == 1 else '/'.join(parts[:2]) if parts[0] == 'Phase-2' or len(parts) == 2 else '/'.join(parts[:3]) if len(parts) > 3 else '/'.join(parts[:2])
        if f.startswith('Phase-2/stage2-sequence/') and f.endswith('.drawio'):
            sub = 'Phase-2/stage2-sequence (24 diagrams)'
        if '/screenshots/' in f:
            sub = 'Phase-2/stage7-testing/screenshots (60 images)'
        groups.setdefault(sub, []).append(f)
    out = ['# OMSW — File inventory', '',
           f'Every file tracked in the repository ({len(files)} files), what it does, which requirement it serves and how to use it. '
           'Generated by `scripts/make_docs.py`; the script fails if a file has no explanation, so nothing is left undocumented. '
           'Not in Git on purpose: `instance/` (database, uploaded prescriptions, e-mails), `.env` (secrets) and caches.', '',
           '## How the parts connect', '',
           '- The repository has three folders: `Phase-1/` (the approved Phase 1 SRS), `Phase-2/` (SRS v2.1, every '
           'editable diagram, the Phase 2 report, the poster and the test evidence) and `Website-Code/` (the application). '
           'Inside `Website-Code/`:',
           '- `omsw/` is the whole web application (front end and back end in one Flask project): `controllers/` receive HTTP '
           'requests and render `templates/` (views); `services/` hold the business rules; `repositories/` and `db.py` talk to the '
           'SQLite database created from `schema.sql`; `adapters/` are the replaceable payment, e-mail and file-storage parts; '
           '`static/` holds CSS, JavaScript and Bootstrap.',
           '- `tests/` checks the application (unit, integration with the Flask test client, and `tests/e2e` in a real browser).',
           '- `docs/` holds the SRS, all editable diagrams, the Phase 2 report, the API and this inventory; '
           '`.claude/skills/omsw-verify` maps test results to requirements and writes `docs/verification/REQUIREMENTS_CHECKLIST.md`.', '']
    for sub in sorted(groups):
        fs = groups[sub]
        out += [f'## `{sub}`', '', '| File | Purpose | Requirement / rubric item | How to open, run or edit |', '|---|---|---|---|']
        if sub.endswith('(60 images)'):
            out.append(f'| `{len(fs)} files: <page>__<mobile-360 / tablet-768 / desktop-1280>.png` | ' + ' | '.join(explain(fs[0])) + ' |')
        elif sub.endswith('(24 diagrams)'):
            out.append('| `SD-01 … SD-12`, `SSD-01 … SSD-12` (.drawio) | Sequence and system sequence diagrams, one per use-case flow | Sequence diagrams incl. SSDs (rubric) | Open in diagrams.net |')
        else:
            for f in fs:
                a, b, c = explain(f)
                out.append(f'| `{f}` | {a} | {b} | {c} |')
        out.append('')
    open('docs/FILE_INVENTORY.md', 'w').write('\n'.join(out))
    return len(files)


if __name__ == '__main__':
    n = api_md()
    m = inventory_md()
    print(f'docs/API.md: {n} routes; docs/FILE_INVENTORY.md: {m} files')
