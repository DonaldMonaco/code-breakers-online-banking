# Code Breakers Online Banking

CSC 430 final project, Team Code Breakers: Donald Monaco, Justin Fuquen, Zhi Zhang, Ting Xu Zheng, Stephen Mai.

An online banking system for existing customers of one bank. Customers sign in with a password and a one-time code, view their balances and transaction history, and transfer money between their own accounts. Bank staff look up transfers, and every lookup is recorded. The same banking functions are also offered to other programs through a REST web service.

**Current version:** `v1.2` (new customer and staff features, dark mode, phone layout). **UAT baseline:** `v1.0-uat`.

## For the UAT team: start here

You can run the whole system on your own computer (Mac or Windows) in about 10 minutes, then follow our UAT Test Plan.

**What you need:** Python 3.10 or newer, and MySQL 8.0.16 or newer (MariaDB 10.5+ also works) running on `127.0.0.1:3306`. You need a MySQL user that can create a database, for example `root`.

**1. Download the code**
```
git clone https://github.com/DonaldMonaco/code-breakers-online-banking.git
cd code-breakers-online-banking
```
(Or click the green **Code** button on GitHub → **Download ZIP**, unzip it, and open a terminal in that folder.)

**2. Load the database.** Also run this before each test session; it resets everything to the starting test data the plan expects. It asks for your MySQL password.
```
mysql -h 127.0.0.1 -u root -p -e "source database/online_banking_db.sql"
```
- Mac with the MySQL installer: use `/usr/local/mysql/bin/mysql` instead of `mysql`.
- Windows: use the full path if `mysql` isn't found, e.g. `"C:\Program Files\MySQL\MySQL Server 8.4\bin\mysql.exe"`.

**3. Install the Python packages** (first time only)

| Mac / Linux | Windows (PowerShell) |
|---|---|
| `python3 -m venv .venv` | `py -m venv .venv` |
| `source .venv/bin/activate` | `.venv\Scripts\Activate.ps1` |
| `pip install -r requirements.txt` | `pip install -r requirements.txt` |

If Windows refuses to run `Activate.ps1`, run `Set-ExecutionPolicy -Scope Process Bypass` first.

**4. Start the system**
```
python run_all.py
```
(`python3 run_all.py` on a Mac.) Type your MySQL password once. Leave the window open; press Ctrl+C to stop.

**5. Test.** Open the UAT Test Plan, [`docs/final/3_UAT_Test_Plan.docx`](docs/final/3_UAT_Test_Plan.docx), and follow the scripts in Section 6.2. Sign-ins are in the plan (Section 3.1) and under [Test accounts](#test-accounts) below. The one-time code appears on screen in a yellow box. Where a script says “Database reset to baseline”, stop the system, repeat step 2, and start it again.

| Program | Address |
|---|---|
| Customer & staff website | http://127.0.0.1:5050 (staff sign-in: http://127.0.0.1:5050/staff) |
| Banking web service (API) | http://127.0.0.1:5001/api |
| Web service test page | http://127.0.0.1:5002 |

**If something goes wrong**
- *Access denied for user 'root'*: the MySQL password typed was wrong. Check it with `mysql -h 127.0.0.1 -u root -p -e "SELECT VERSION();"`.
- *Address already in use*: another program is using port 5050, 5001 or 5002. Stop it, or restart the computer, and try again.
- *Database unavailable* on a page: MySQL isn't running, or the database wasn't loaded (step 2).

Please send exceptions to Code Breakers using the Exception Report form (Section 7 of the plan).

## How the course labs fit together

| Lab | What it produced | Where it is in this repo |
|---|---|---|
| Lab 3 | Requirements (F1–F10, N1–N5) and GUI design | Implemented by the customer & staff website (`app.py`, `bank/`) |
| Lab 4 | Database design and MySQL implementation | `database/online_banking_db.sql`, `docs/Lab4_Database_Design_Report.docx` |
| Lab 5 | Web service (REST API) and a test web application | `web_service/`, `api_tester/`, `docs/Lab5_Banking_Web_Service.docx` |
| Final | Baseline code, UAT test plan, presentation | This repo, `docs/final/3_UAT_Test_Plan.docx`, `docs/Presentation.pptx` |

```
   Customers & staff                   Other programs
   (web browser)                       (API test page, mobile app, partner bank…)
         │                                     │  HTTP + JSON + X-API-Key
         ▼                                     ▼
 ┌──────────────────────┐            ┌──────────────────────────┐
 │ Customer & staff     │            │ Banking web service      │
 │ website  :5050       │            │ (REST API)  :5001        │
 │ app.py, bank/        │            │ web_service/service.py   │
 └──────────┬───────────┘            └────────────┬─────────────┘
            │        same tables, same sp_transfer rules       │
            └──────────────────────┬───────────────────────────┘
                                   ▼
                       MySQL  online_banking  (Lab 4)
```

Both front doors use the same database and the same `sp_transfer` stored procedure, so a transfer made through the API appears immediately in the website’s history and receipts, and the other way around. The integration tests check this.

## Quick start (all three programs at once)

1. Load the database (resets it to the sample data):
   ```
   mysql -h 127.0.0.1 -u root -p < database/online_banking_db.sql
   ```
   On a Mac with the MySQL installer, use `/usr/local/mysql/bin/mysql`.
2. Install the Python packages once:
   ```
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
3. Start everything:
   ```
   source .venv/bin/activate
   python3 run_all.py
   ```
   Type your MySQL password once. Then open:

   | Program | URL |
   |---|---|
   | Customer & staff website | http://127.0.0.1:5050 (staff: http://127.0.0.1:5050/staff) |
   | Banking web service (API) | http://127.0.0.1:5001/api/health |
   | Web service test page | http://127.0.0.1:5002 |

   Press Ctrl+C to stop all three. To run one program on its own: `python3 app.py`, `cd web_service && python3 service.py`, or `cd api_tester && python3 tester.py`.

## Features and requirements

| Requirement | What the user can do | Where |
|---|---|---|
| F1 | Sign in with a password and a 6-digit one-time code. 5 wrong passwords lock sign-in for 15 minutes | `bank/auth.py` |
| F2 | See their accounts with masked numbers and available balances | `bank/customer.py` |
| F3 | See an account's transaction history for a date range, newest first | `bank/customer.py` |
| F4–F6 | Transfer between their own accounts: form, review with balances after, confirm, receipt | `bank/customer.py`, `sp_transfer` |
| F7 | A double click or retry never moves money twice | `sp_transfer` (unique `request_id`) |
| N4 | Signed out after 5 minutes without activity | `bank/security.py` |
| F10, N5 | Staff look up a transfer by reference number; each lookup is logged with a reason; staff cannot move money | `bank/staff.py` |
| v1.2 | Customers: “My transfers” list with receipts, statement download (CSV), money-in/out totals, change password | `bank/customer.py`, `bank/auth.py` |
| v1.2 | Staff: dashboard (today’s transfers, locked-out customers, my recent lookups), search transfers by customer and date; supervisors can unlock customers | `bank/staff.py` |
| v1.2 | Light and dark mode (follows the device, with a toggle), phone layout with a menu button | `bank/templates/base.html`, `bank/static/style.css` |

## Project structure

```
code-breakers-online-banking/
├── run_all.py                 Starts the website, the web service and the API test page together
├── app.py                     Starts the customer & staff website
├── bank/                      The website, one module per area
│   ├── __init__.py            Builds the app and connects the modules
│   ├── config.py              Settings (database connection, time limits)
│   ├── db.py                  Database connection and query helpers
│   ├── security.py            Form protection, inactivity timeout, access checks
│   ├── formatting.py          Money and account-number display
│   ├── auth.py                Customer sign-in, one-time code, sign-out
│   ├── customer.py            Accounts, history, transfers, receipt
│   ├── staff.py               Staff sign-in, transfer lookup, access log
│   ├── templates/             HTML pages (one per screen)
│   └── static/style.css       Styling
├── web_service/
│   └── service.py             Lab 5 REST API: account inquiry and fund transfer
├── api_tester/
│   ├── tester.py              Lab 5 test web application that consumes the API
│   ├── templates/index.html
│   └── static/style.css
├── database/
│   └── online_banking_db.sql  Tables, sp_transfer stored procedure, sample data
├── tests/
│   ├── test_banking.py        Website tests
│   ├── test_service.py        Web service tests
│   └── test_integration.py    Website and API share data and rules
└── docs/                      Lab 4 and Lab 5 reports, E-R diagram, UAT test plan, presentation
```

## Module descriptions

| Module | Purpose | Main functions |
|---|---|---|
| `app.py` | Entry point. Asks for the MySQL password if it isn't set, then starts the server on port 5050 | — |
| `bank/__init__.py` | Application factory. Registers the three page modules, the display filters, and the error pages ("Not found", "Database unavailable") | `create_app()` |
| `bank/config.py` | All settings in one place, read from environment variables so no password is stored in the code | `DB_CONFIG`, `SESSION_TIMEOUT`, `MAX_FAILED`, `LOCK_MINUTES` |
| `bank/db.py` | Opens one MySQL connection per web request and closes it afterwards. Every query uses parameters (`%s`), never string building, which prevents SQL injection | `query()`, `execute()` |
| `bank/security.py` | Runs before every request: checks the hidden form token (CSRF protection) and signs out idle users. Provides the access checks that keep customers and staff to their own pages | `security_checks()`, `customer_required`, `staff_required`, `own_account()` |
| `bank/formatting.py` | Shows money as `$1,234.50` and account numbers as `••••1024` | `money()`, `mask()` |
| `bank/auth.py` | Customer sign-in. Checks the password hash, counts failed attempts, locks the account after 5, creates the one-time code (shown on screen in demo mode instead of sent by text) | `login()`, `verify()`, `logout()` |
| `bank/customer.py` | Customer pages. Validates transfer amounts and accounts, keeps the pending transfer and its request ID in the session, and calls the `sp_transfer` stored procedure on confirm | `accounts()`, `history()`, `transfer()`, `review()`, `confirm()`, `receipt()` |
| `bank/staff.py` | Staff pages. Requires a reason for every lookup and saves it in `transfer_review` before showing the transfer | `staff_login()`, `staff_search()`, `staff_transfer()` |
| `web_service/service.py` | Lab 5 REST web service. Checks the API key, validates input, returns JSON, and calls the same `sp_transfer` procedure as the website | `customer_accounts()`, `account_transactions()`, `create_transfer()`, `get_transfer()` |
| `api_tester/tester.py` | Lab 5 test web application. Has no database access; every button calls the web service and shows the result and the raw HTTP exchange | `call_service()`, `index()` |
| `run_all.py` | Asks for the MySQL password once and starts the three programs; Ctrl+C stops all of them | `main()` |
| `database/online_banking_db.sql` | Six tables with keys and CHECK constraints, indexes, the `sp_transfer` stored procedure, and sample data | `sp_transfer` |

### How a transfer works

1. `transfer()` checks the form: two different accounts that belong to the customer, an amount over $0 with at most 2 decimals, enough money.
2. `review()` shows the balances after the transfer. A new request ID is created for this review.
3. `confirm()` calls `sp_transfer`. In one database transaction it locks both accounts, checks ownership and funds again, saves the transfer and a debit and a credit, and updates both balances. Any failure rolls everything back.
4. If the same request ID arrives again, `sp_transfer` returns the original transfer instead of moving money twice.
5. `receipt()` shows the reference number (e.g. `TRF000002`) and the new balances.

## Database

Six tables: `customer`, `account`, `transfer`, `account_transaction`, `staff`, `transfer_review`. The E-R diagram and data dictionary are in `docs/`.

## Web service API (Lab 5)

All responses are JSON. Every endpoint except `/api/health` needs the header `X-API-Key: codebreakers-demo-key` (change it with the `API_KEY` environment variable). Full documentation with examples: `docs/Lab5_Banking_Web_Service.docx`.

| Method | URL | Purpose |
|---|---|---|
| GET | `/api/health` | Service status and database connection |
| GET | `/api/customers/{username}/accounts` | A customer’s accounts and balances |
| GET | `/api/accounts/{account_number}/transactions?start=YYYY-MM-DD&end=YYYY-MM-DD` | Transaction history, newest first |
| POST | `/api/transfers` | Make a transfer. Body: `customer`, `source_account`, `destination_account`, `amount`, optional `request_id` |
| GET | `/api/transfers/{reference_number}` | Look up a transfer |

Example:
```
curl -H "X-API-Key: codebreakers-demo-key" http://127.0.0.1:5001/api/customers/mlopez/accounts
```

## Test accounts

| Role | Username | Password | Notes |
|---|---|---|---|
| Customer | `mlopez` | `Maria2026!` | Checking ••••1024 and Savings ••••2048 |
| Customer | `jchen` | `James2026!` | Checking ••••3072 |
| Staff (support) | `arivera` | `Staff2026!` | Sign in at `/staff` |
| Staff (supervisor) | `mkhan` | `Super2026!` | Can also unlock locked-out customers |

These are demo accounts in the sample data only. Passwords are stored as PBKDF2 hashes, never as plain text. In demo mode the one-time code appears on screen in a yellow box.

## Running the tests

With the database loaded:
```
export DB_PASSWORD='your-password'
python3 -m pytest -v
```
33 automated tests: 17 for the website (including the v1.2 features) (sign-in, lockout, account privacy, transfer rules, double-submit protection, staff audit log, form protection, statements, password change, staff search and unlock), 14 for the web service (API key, every endpoint, error codes, transfer rules, duplicate requests), and 2 integration tests showing that a transfer made through either the website or the API is seen by the other. Tests that need the database are skipped if it can’t be reached.
