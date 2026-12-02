# Changelog

## v1.2 (website improvements)

**Customers**
- “My transfers” page listing every transfer with a link to its receipt
- Download a statement for any date range as a CSV file (opens in Excel or Numbers)
- Money-in and money-out totals on the history page
- Change password (current password required; at least 8 characters with a letter and a number)

**Staff**
- New dashboard after sign-in: today’s transfers and total, recent transfers, locked-out customers, my recent lookups
- Search transfers by customer (username or name) and date range; opening one still requires a logged reason
- Supervisors (new sample user `mkhan`) can unlock customers locked out after 5 wrong passwords

**Look and feel**
- Dark mode that follows the device setting, with a toggle in the top bar that is remembered
- Phone layout with a menu button; redesigned sign-in page; current page highlighted in the menu

No database tables changed. The sample data adds one supervisor staff user.

## v1.1.1

- Opening `/api` in a browser now lists the endpoints instead of a "No such endpoint" error

## v1.1 (Lab 5 web service added)

- `web_service/`: REST web service with two business functions, account inquiry and fund transfer, protected by an API key
- `api_tester/`: test web application that consumes the web service and shows each HTTP request and JSON response
- `run_all.py`: starts the website, the web service and the test page with one command
- The website and the web service share the online_banking database and the `sp_transfer` stored procedure
- 16 new automated tests (26 in total), including 2 integration tests across the website and the API
- `docs/`: Lab 5 report and the UAT test plan added

## v1.0-uat (baseline for User Acceptance Testing)

- Customer sign-in with password and one-time code; lockout after 5 wrong passwords for 15 minutes
- Accounts page with masked account numbers and balances
- Transaction history filtered by date range
- Transfers between a customer's own accounts: review, confirm, receipt; safe against double submits
- Staff transfer lookup with a required reason and an access log
- Sign-out after 5 minutes without activity; CSRF protection on every form
- Code split into modules (`bank/`), database password read from the environment instead of the code
- 10 automated tests (`tests/`)

### Known limitations for UAT
- The one-time code is shown on screen (demo mode) instead of being sent by text message
- Runs on Flask's built-in development server, for local testing only
