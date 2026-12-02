"""
Code Breakers Banking Web Service (REST API) - CSC 430 Lab 5

A middleware component with no screens. It provides two business functions over HTTP/JSON,
using the online_banking MySQL database:

  1. Account inquiry:  account balances and transaction history for a customer
  2. Fund transfer:    move money between a customer's own accounts (calls sp_transfer)

Run:   python3 service.py        (listens on http://127.0.0.1:5001)
Every request except /api/health must send the header  X-API-Key: <key>
"""
import getpass
import os
import uuid
import warnings
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from functools import wraps

import mysql.connector
from flask import Flask, g, jsonify, request

# ---------------------------------------------------------------------------
# Configuration (environment variables; the database password is never stored in code)
# ---------------------------------------------------------------------------
DB_CONFIG = {
    "host": os.environ.get("DB_HOST", "127.0.0.1"),
    "port": int(os.environ.get("DB_PORT", "3306")),
    "user": os.environ.get("DB_USER", "root"),
    "password": os.environ.get("DB_PASSWORD", ""),
    "database": os.environ.get("DB_NAME", "online_banking"),
    "autocommit": True,
}
API_KEY = os.environ.get("API_KEY", "codebreakers-demo-key")
API_VERSION = "1.0"

app = Flask(__name__)
app.json.sort_keys = False


# ---------------------------------------------------------------------------
# Errors: every error is returned as {"error": {"code": ..., "message": ...}}
# ---------------------------------------------------------------------------
class ApiError(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


@app.errorhandler(ApiError)
def handle_api_error(e):
    return jsonify(error={"code": e.code, "message": e.message}), e.status


@app.errorhandler(404)
def handle_404(_e):
    return jsonify(error={"code": "NOT_FOUND", "message": "No such endpoint."}), 404


@app.errorhandler(405)
def handle_405(_e):
    return jsonify(error={"code": "METHOD_NOT_ALLOWED", "message": "This endpoint does not accept that HTTP method."}), 405


@app.errorhandler(mysql.connector.Error)
def handle_db_error(e):
    app.logger.error("Database error: %s", e)
    return jsonify(error={"code": "DATABASE_UNAVAILABLE", "message": "The banking database could not be reached."}), 503


# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------
def db():
    if "db" not in g:
        g.db = mysql.connector.connect(**DB_CONFIG)
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def query(sql, params=(), one=False):
    cur = db().cursor(dictionary=True)
    cur.execute(sql, params)
    rows = cur.fetchall()
    cur.close()
    return (rows[0] if rows else None) if one else rows


def money(value):
    """Money is sent as a string with 2 decimals ("2300.00") so no precision is lost in JSON."""
    return f"{Decimal(value):.2f}"


def mask(account_no):
    return "****" + str(account_no)[-4:]


def iso(dt):
    return dt.isoformat(timespec="seconds") if isinstance(dt, datetime) else (dt.isoformat() if dt else None)


def get_customer(username):
    c = query("SELECT customer_id, first_name, last_name FROM customer WHERE username = %s", (username,), one=True)
    if not c:
        raise ApiError(404, "CUSTOMER_NOT_FOUND", f"No customer with username '{username}'.")
    return c


# ---------------------------------------------------------------------------
# Security: API key check
# ---------------------------------------------------------------------------
def require_api_key(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if request.headers.get("X-API-Key") != API_KEY:
            raise ApiError(401, "UNAUTHORIZED", "Missing or invalid API key. Send it in the X-API-Key header.")
        return view(*args, **kwargs)
    return wrapped


# ---------------------------------------------------------------------------
# Service status
# ---------------------------------------------------------------------------
@app.get("/api")
@app.get("/api/")
def index():
    """List the available endpoints (no API key needed), so opening /api in a browser is useful."""
    return jsonify(
        service="Code Breakers Banking API", version=API_VERSION,
        authentication="Send the header X-API-Key with every request except /api and /api/health.",
        endpoints=[
            {"method": "GET", "url": "/api/health", "purpose": "Service status and database connection"},
            {"method": "GET", "url": "/api/customers/{username}/accounts", "purpose": "A customer's accounts and balances"},
            {"method": "GET", "url": "/api/accounts/{account_number}/transactions?start=YYYY-MM-DD&end=YYYY-MM-DD",
             "purpose": "Transaction history, newest first"},
            {"method": "POST", "url": "/api/transfers",
             "purpose": "Make a transfer (JSON: customer, source_account, destination_account, amount, request_id)"},
            {"method": "GET", "url": "/api/transfers/{reference_number}", "purpose": "Look up a transfer"},
        ],
    )


@app.get("/api/health")
def health():
    """Is the service up, and can it reach the database?"""
    try:
        query("SELECT 1 AS ok", one=True)
        database = "connected"
    except mysql.connector.Error:
        database = "unavailable"
    return jsonify(service="Code Breakers Banking API", version=API_VERSION, database=database)


# ---------------------------------------------------------------------------
# Business function 1: account inquiry
# ---------------------------------------------------------------------------
@app.get("/api/customers/<username>/accounts")
@require_api_key
def customer_accounts(username):
    """All accounts of one customer with their balances."""
    c = get_customer(username)
    rows = query("""SELECT account_no, account_type, available_balance, status
                      FROM account WHERE customer_id = %s ORDER BY account_type""", (c["customer_id"],))
    return jsonify(
        customer={"username": username, "name": f"{c['first_name']} {c['last_name']}"},
        accounts=[{"account_number": r["account_no"], "masked_number": mask(r["account_no"]),
                   "type": r["account_type"], "status": r["status"],
                   "available_balance": money(r["available_balance"])} for r in rows],
        total_balance=money(sum((r["available_balance"] for r in rows), Decimal("0"))),
    )


@app.get("/api/accounts/<account_no>/transactions")
@require_api_key
def account_transactions(account_no):
    """Transaction history of one account between two dates, newest first.
    Query parameters: start, end (YYYY-MM-DD; default = the last 30 days)."""
    acct = query("SELECT account_no, account_type, available_balance FROM account WHERE account_no = %s",
                 (account_no,), one=True)
    if not acct:
        raise ApiError(404, "ACCOUNT_NOT_FOUND", f"No account with number {account_no}.")
    today = date.today()
    try:
        start = date.fromisoformat(request.args.get("start") or str(today - timedelta(days=30)))
        end = date.fromisoformat(request.args.get("end") or str(today))
    except ValueError:
        raise ApiError(400, "INVALID_DATE", "Dates must be in YYYY-MM-DD format.")
    if start > end:
        raise ApiError(400, "INVALID_DATE_RANGE", "The start date must be on or before the end date.")
    rows = query("""SELECT posted_at, description, txn_type, amount, balance_after
                      FROM account_transaction
                     WHERE account_no = %s AND posted_at >= %s AND posted_at < %s
                     ORDER BY posted_at DESC, txn_id DESC""", (account_no, start, end + timedelta(days=1)))
    return jsonify(
        account={"masked_number": mask(acct["account_no"]), "type": acct["account_type"],
                 "available_balance": money(acct["available_balance"])},
        start=str(start), end=str(end), count=len(rows),
        transactions=[{"posted_at": iso(r["posted_at"]), "description": r["description"], "type": r["txn_type"],
                       "amount": money(r["amount"]), "balance_after": money(r["balance_after"])} for r in rows],
    )


# ---------------------------------------------------------------------------
# Business function 2: fund transfer
# ---------------------------------------------------------------------------
def transfer_json(reference_no):
    t = query("""SELECT t.reference_no, t.amount, t.status, t.created_at, t.completed_at,
                        t.source_acct_no, t.dest_acct_no, s.available_balance AS src_bal, d.available_balance AS dst_bal
                   FROM transfer t
                   JOIN account s ON s.account_no = t.source_acct_no
                   JOIN account d ON d.account_no = t.dest_acct_no
                  WHERE t.reference_no = %s""", (reference_no,), one=True)
    if not t:
        raise ApiError(404, "TRANSFER_NOT_FOUND", f"No transfer with reference {reference_no}.")
    return {"reference_number": t["reference_no"], "status": t["status"], "amount": money(t["amount"]),
            "source_account": mask(t["source_acct_no"]), "destination_account": mask(t["dest_acct_no"]),
            "created_at": iso(t["created_at"]), "completed_at": iso(t["completed_at"]),
            "balances_now": {mask(t["source_acct_no"]): money(t["src_bal"]),
                             mask(t["dest_acct_no"]): money(t["dst_bal"])}}


@app.post("/api/transfers")
@require_api_key
def create_transfer():
    """Move money between two accounts owned by the same customer.
    JSON body: customer, source_account, destination_account, amount, request_id (optional)."""
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise ApiError(400, "INVALID_JSON", "Send a JSON object in the request body.")
    missing = [f for f in ("customer", "source_account", "destination_account", "amount") if not body.get(f)]
    if missing:
        raise ApiError(400, "MISSING_FIELDS", "Missing required field(s): " + ", ".join(missing) + ".")
    try:
        amount = Decimal(str(body["amount"]).replace("$", "").replace(",", "").strip())
    except InvalidOperation:
        raise ApiError(422, "INVALID_AMOUNT", "Amount must be a number.")
    if not amount.is_finite() or amount <= 0:
        raise ApiError(422, "INVALID_AMOUNT", "Amount must be greater than 0.")
    if amount != amount.quantize(Decimal("0.01")):
        raise ApiError(422, "INVALID_AMOUNT", "Amount can have at most two decimal places.")
    request_id = str(body.get("request_id") or uuid.uuid4())
    if len(request_id) > 36:
        raise ApiError(400, "INVALID_REQUEST_ID", "request_id can be at most 36 characters.")

    c = get_customer(str(body["customer"]))
    already = query("""SELECT t.reference_no, a.customer_id FROM transfer t
                         JOIN account a ON a.account_no = t.source_acct_no
                        WHERE t.request_id = %s""", (request_id,), one=True)
    if already and already["customer_id"] != c["customer_id"]:
        raise ApiError(409, "REQUEST_ID_IN_USE", "This request_id belongs to another customer's transfer.")

    cur = db().cursor(dictionary=True)
    try:
        cur.callproc("sp_transfer", (c["customer_id"], request_id, str(body["source_account"]),
                                     str(body["destination_account"]), amount))
        result = None
        with warnings.catch_warnings():  # newer mysql-connector versions turn this method into a property
            warnings.simplefilter("ignore", DeprecationWarning)
            results = cur.stored_results
            result_sets = results() if callable(results) else results
        for rs in result_sets:
            result = rs.fetchone() or result
    except mysql.connector.Error as e:
        if e.errno == 1644:  # business rule from sp_transfer (SQLSTATE 45000)
            raise ApiError(422, "TRANSFER_REJECTED", e.msg)
        raise
    finally:
        cur.close()

    ref = result["reference_no"] if isinstance(result, dict) else result[1]
    data = transfer_json(ref)
    data["duplicate_request"] = already is not None
    data["request_id"] = request_id
    return jsonify(transfer=data), (200 if already else 201)


@app.get("/api/transfers/<reference_no>")
@require_api_key
def get_transfer(reference_no):
    """Look up a transfer by its reference number, e.g. TRF000001."""
    return jsonify(transfer=transfer_json(reference_no.upper()))


if __name__ == "__main__":
    if not DB_CONFIG["password"]:
        DB_CONFIG["password"] = getpass.getpass(f"MySQL password for user '{DB_CONFIG['user']}': ")
    print("Banking web service running at  http://127.0.0.1:5001/api   (press Ctrl+C to stop)")
    app.run(host="127.0.0.1", port=5001, debug=False)
