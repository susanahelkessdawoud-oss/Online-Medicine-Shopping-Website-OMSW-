# OMSW — User guide

How the two kinds of users work with the website. Start the site first (README → *Run it locally*; all commands run in the `Website-Code` folder), then open
http://127.0.0.1:5000. In development every e-mail the site sends is written to `instance/outbox/` as an `.eml` file;
open the newest one in any mail program or text editor to follow its link.

## First start (once)

1. `flask --app omsw init-db` — creates the database.
2. `flask --app omsw create-admin` — creates the pharmacist account (you choose the e-mail and password).
3. Optional: `flask --app omsw seed-demo` — adds fictional demo categories and products so the shop is not empty.
   Without it, the pharmacist adds categories and products under **Admin → Categories / Products**.

## Customer

| Task | Where | What happens |
|---|---|---|
| Create an account | **Create account** | Fill in name, e-mail, phone and password (at least 8 characters with letters and digits). A verification e-mail is sent; the account works after you open its link. |
| Log in / out | **Log in**, **Log out** | Five wrong passwords lock the account for 15 minutes. After 30 minutes without activity you are logged out. **Forgot your password?** on the log-in page e-mails a reset link valid for 30 minutes. |
| Find medicines | **Shop**, **Search**, the search box in the header | The home page shows categories and featured in-stock medicines. Browse by category or search by name, manufacturer or category; filter by category and "in stock only". Products marked **Rx** need a prescription. **Add** on a product card puts one unit in the cart. |
| Fill the cart | product page → **Add to cart**, then **Cart** | Change quantities or remove lines. The bill shows each line, the delivery fee (free above the threshold set by the pharmacist) and the total. The cart is kept between visits. |
| Check out | **Cart → Checkout** | Choose a saved address (or add one), choose **Credit card** or **Cash on delivery**. If the cart contains an Rx product, upload the prescription (JPG, PNG or PDF, at most 5 MB). **Place order** shows the order number and e-mails a confirmation. |
| Pay by card | checkout | The shop runs the payment gateway in **test mode**: use `4242 4242 4242 4242` (approved) or `4000 0000 0000 0002` (declined), any future expiry and any 3-digit code. No real money is charged and card numbers are never stored. |
| Follow an order | **My orders** | Status badges and a timeline: Pending → Confirmed → Shipped → Delivered, or Awaiting prescription for Rx orders. The prescription status (pending, approved, rejected with reason) is shown on the order. |
| Cancel | order page → **Cancel order** | Possible while the order is Pending, Awaiting prescription or Confirmed. A card payment is refunded and the stock is returned. |
| Invoice | order page → **Invoice** → **Print** | Printable invoice with items, delivery fee and total. |
| Dashboard and profile | **My account** | Opens with your dashboard: total orders, open orders, items in the cart and your three most recent orders. Below it: change name and phone, manage delivery addresses (one default), change the password, or remove your personal data (kept orders stay for record keeping). |

## Pharmacist (admin)

Log in with the admin account; the **Dashboard** opens and shows prescriptions to review, orders to confirm and to
ship, and open low-stock alerts.

| Task | Where | What happens |
|---|---|---|
| Review prescriptions | **Prescriptions** | Each waiting order shows the ordered Rx items and the uploaded file. **Approve and confirm order** moves it to Confirmed. **Reject** needs a reason: the order is cancelled, the card payment refunded, the stock returned and the customer e-mailed. An Rx order can leave *Awaiting prescription* only this way. |
| Process orders | **Orders** → an order | Filter by status. The button **Mark as …** moves the order one step: Pending → Confirmed → Shipped → Delivered. **Cancel order** (with a reason) refunds and restores stock. Each change is recorded in the history and e-mailed to the customer. |
| Products | **Products** | Add or edit a product (category, manufacturer, price, dosage form, Rx flag, picture, stock, reorder level, expiry date). **Delete** hides it from customers; **Restore** shows it again. Price changes apply to new orders only. |
| Categories | **Categories** | Add, rename, or remove an empty category. |
| Inventory | **Inventory** | Stock, reorder level, expiry and alerts; low-stock rows first. Enter a received quantity and **Add** to restock; the alert closes once stock is above the reorder level. Expired products are hidden from the shop automatically. |
| Customers | **Customers** | Search users, open one to see details and orders, deactivate or activate the account. |
| Settings | **Settings** | Delivery fee, free-delivery threshold, default reorder level and maximum quantity per product. |
| Audit log | **Audit log** | Who changed which product, stock, order or account, and when. |

## Mobile use

Every page works from 360 px wide: the menu collapses behind the menu button, forms stack, and wide tables
(admin lists, invoice) scroll inside their own box. Measured evidence: `Phase-2/stage7-testing/` in the repository.
