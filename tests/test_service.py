"""
Automated tests for the Banking Web Service.

Load the database first (this resets it to the sample data):
    mysql -h 127.0.0.1 -u root -p < database/online_banking_db.sql
Then, from the project folder:
    DB_PASSWORD='your-mysql-password' python3 -m pytest -v
"""
import os
import sys
import uuid
from decimal import Decimal

import mysql.connector
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "web_service"))
import service  # noqa: E402

KEY = {"X-API-Key": service.API_KEY}


def _db_available():
    try:
        mysql.connector.connect(**service.DB_CONFIG).close()
        return True
    except mysql.connector.Error:
        return False


pytestmark = pytest.mark.skipif(not _db_available(), reason="online_banking database not reachable")


@pytest.fixture
def client():
    service.app.config["TESTING"] = True
    with service.app.test_client() as c:
        yield c


def balances(client):
    data = client.get("/api/customers/mlopez/accounts", headers=KEY).get_json()
    return {a["account_number"]: Decimal(a["available_balance"]) for a in data["accounts"]}


def transfer(client, amount, source="4000001024", dest="4000002048", customer="mlopez", request_id=None):
    body = {"customer": customer, "source_account": source, "destination_account": dest, "amount": amount}
    if request_id:
        body["request_id"] = request_id
    return client.post("/api/transfers", json=body, headers=KEY)


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.get_json()["database"] == "connected"


def test_index_lists_endpoints(client):
    r = client.get("/api")
    assert r.status_code == 200 and len(r.get_json()["endpoints"]) == 5


def test_api_key_required(client):
    assert client.get("/api/customers/mlopez/accounts").status_code == 401
    r = client.get("/api/customers/mlopez/accounts", headers={"X-API-Key": "wrong"})
    assert r.status_code == 401 and r.get_json()["error"]["code"] == "UNAUTHORIZED"


def test_accounts(client):
    r = client.get("/api/customers/mlopez/accounts", headers=KEY)
    d = r.get_json()
    assert r.status_code == 200
    assert [a["masked_number"] for a in d["accounts"]] == ["****1024", "****2048"]
    assert Decimal(d["total_balance"]) == sum(Decimal(a["available_balance"]) for a in d["accounts"])


def test_unknown_customer(client):
    r = client.get("/api/customers/nobody/accounts", headers=KEY)
    assert r.status_code == 404 and r.get_json()["error"]["code"] == "CUSTOMER_NOT_FOUND"


def test_transactions_and_date_checks(client):
    r = client.get("/api/accounts/4000001024/transactions?start=2026-10-01", headers=KEY)
    d = r.get_json()
    assert r.status_code == 200 and d["count"] >= 2
    dates = [t["posted_at"] for t in d["transactions"]]
    assert dates == sorted(dates, reverse=True)                       # newest first
    assert client.get("/api/accounts/4000001024/transactions?start=2026-12-01&end=2026-10-01",
                      headers=KEY).get_json()["error"]["code"] == "INVALID_DATE_RANGE"
    assert client.get("/api/accounts/4000001024/transactions?start=10/01/2026",
                      headers=KEY).get_json()["error"]["code"] == "INVALID_DATE"
    assert client.get("/api/accounts/9999999999/transactions", headers=KEY).status_code == 404


def test_transfer_moves_money_and_is_idempotent(client):
    before = balances(client)
    rid = str(uuid.uuid4())
    r = transfer(client, "12.34", request_id=rid)
    assert r.status_code == 201
    t = r.get_json()["transfer"]
    assert t["status"] == "COMPLETED" and t["amount"] == "12.34" and not t["duplicate_request"]
    after = balances(client)
    assert after["4000001024"] == before["4000001024"] - Decimal("12.34")
    assert after["4000002048"] == before["4000002048"] + Decimal("12.34")

    again = transfer(client, "12.34", request_id=rid)                 # same request sent twice
    assert again.status_code == 200
    assert again.get_json()["transfer"]["reference_number"] == t["reference_number"]
    assert again.get_json()["transfer"]["duplicate_request"] is True
    assert balances(client) == after                                  # no money moved the second time

    lookup = client.get(f"/api/transfers/{t['reference_number']}", headers=KEY)
    assert lookup.status_code == 200 and lookup.get_json()["transfer"]["amount"] == "12.34"


@pytest.mark.parametrize("amount, code", [("0", "INVALID_AMOUNT"), ("-5", "INVALID_AMOUNT"), ("abc", "INVALID_AMOUNT"),
                                          ("1.005", "INVALID_AMOUNT"), ("999999", "TRANSFER_REJECTED")])
def test_transfer_rejects_bad_amounts(client, amount, code):
    before = balances(client)
    r = transfer(client, amount)
    assert r.status_code == 422 and r.get_json()["error"]["code"] == code
    assert balances(client) == before


def test_transfer_business_rules(client):
    same = transfer(client, "10", dest="4000001024")
    assert same.status_code == 422 and "different accounts" in same.get_json()["error"]["message"]
    other = transfer(client, "10", dest="4000003072")                 # James Chen's account
    assert other.status_code == 422 and "your own" in other.get_json()["error"]["message"]
    missing = client.post("/api/transfers", json={"customer": "mlopez"}, headers=KEY)
    assert missing.status_code == 400 and missing.get_json()["error"]["code"] == "MISSING_FIELDS"
    not_json = client.post("/api/transfers", data="hello", headers=KEY)
    assert not_json.status_code == 400 and not_json.get_json()["error"]["code"] == "INVALID_JSON"


def test_request_id_of_another_customer_is_refused(client):
    rid = str(uuid.uuid4())
    assert transfer(client, "1.00", request_id=rid).status_code == 201
    r = transfer(client, "1.00", customer="jchen", source="4000003072", dest="4000001024", request_id=rid)
    assert r.status_code == 409 and r.get_json()["error"]["code"] == "REQUEST_ID_IN_USE"


def test_unknown_transfer_and_endpoint(client):
    assert client.get("/api/transfers/TRF999999", headers=KEY).get_json()["error"]["code"] == "TRANSFER_NOT_FOUND"
    assert client.get("/api/nothing-here", headers=KEY).get_json()["error"]["code"] == "NOT_FOUND"
    assert client.delete("/api/transfers", headers=KEY).status_code == 405
