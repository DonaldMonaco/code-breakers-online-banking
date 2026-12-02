"""Tests for the v1.2 website features: statement download, My transfers, change password,
staff dashboard, staff search, and supervisor unlock."""
import csv
import io

import pytest

from bank import create_app
from bank.auth import password_problem
from test_banking import csrf, needs_db, sign_in_customer, sql


@pytest.fixture
def client():
    app = create_app()
    app.config["TESTING"] = True
    return app.test_client()


def sign_in_staff(client, username="arivera", password="Staff2026!"):
    token = csrf(client)
    r = client.post("/staff", data={"csrf": token, "username": username, "password": password})
    assert r.headers["Location"].endswith("/staff/dashboard")
    return token


# ---------- unit test (no database) ----------
def test_password_rules():
    assert password_problem("short1", "short1", "old") == "Use at least 8 characters."
    assert password_problem("lettersonly", "lettersonly", "old") == "Use at least one letter and one number."
    assert password_problem("Newpass123", "Newpass124", "old") == "The two new passwords don't match."
    assert password_problem("Same12345", "Same12345", "Same12345") is not None
    assert password_problem("Newpass123", "Newpass123", "old") is None


# ---------- customer ----------
@needs_db
def test_history_totals_and_statement_csv(client):
    sign_in_customer(client)
    page = client.get("/accounts/4000001024/history?start=2026-10-01").data.decode()
    assert "Money in" in page and "Download statement" in page
    r = client.get("/accounts/4000001024/statement.csv?start=2026-10-01")
    assert r.status_code == 200 and r.mimetype == "text/csv"
    assert "attachment" in r.headers["Content-Disposition"]
    rows = list(csv.reader(io.StringIO(r.data.decode())))
    assert rows[0] == ["Code Breakers Bank statement"]
    assert rows[4] == ["Date", "Description", "Type", "Amount", "Balance after"]
    assert rows[5][1] == "Opening deposit" and rows[5][3] == "2500.00"     # oldest first
    assert client.get("/accounts/4000003072/statement.csv").status_code == 404   # not mlopez's account


@needs_db
def test_my_transfers_lists_own_transfers_only(client):
    token = sign_in_customer(client)
    page = client.get("/transfers").data.decode()
    assert "TRF000001" in page and "/receipt/TRF000001" in page
    client.post("/logout", data={"csrf": token})
    sign_in_customer(client, "jchen", "James2026!")
    assert "TRF000001" not in client.get("/transfers").data.decode()


@needs_db
def test_change_password(client):
    original = sql("SELECT password_hash FROM customer WHERE username = 'mlopez'", one=True)["password_hash"]
    try:
        token = sign_in_customer(client)
        r = client.post("/settings/password", data={"csrf": token, "current": "wrong", "new": "Newpass123", "confirm": "Newpass123"})
        assert b"current password is incorrect" in r.data
        r = client.post("/settings/password", data={"csrf": token, "current": "Maria2026!", "new": "abc", "confirm": "abc"})
        assert b"at least 8 characters" in r.data
        r = client.post("/settings/password", data={"csrf": token, "current": "Maria2026!", "new": "Newpass123", "confirm": "Newpass123"})
        assert r.headers["Location"].endswith("/accounts")
        client.post("/logout", data={"csrf": token})
        token = csrf(client)
        bad = client.post("/", data={"csrf": token, "username": "mlopez", "password": "Maria2026!"})
        assert b"Username or password is incorrect" in bad.data                   # old password no longer works
        ok = client.post("/", data={"csrf": token, "username": "mlopez", "password": "Newpass123"})
        assert ok.headers["Location"].endswith("/verify")                          # new one does
    finally:
        sql("UPDATE customer SET password_hash = %s, failed_attempts = 0, locked_until = NULL WHERE username = 'mlopez'",
            (original,))


# ---------- staff ----------
@needs_db
def test_staff_dashboard_and_search(client):
    sign_in_staff(client)
    page = client.get("/staff/dashboard").data.decode()
    assert "Transfers today" in page and "TRF000001" in page
    found = client.get("/staff/search?find=1&customer=mlopez").data.decode()
    assert "TRF000001" in found and "Maria Lopez" in found
    none = client.get("/staff/search?find=1&customer=jchen").data.decode()
    assert "No transfers match" in none
    # Searching shows summaries only; nothing is logged until a transfer is opened with a reason
    count = sql("SELECT COUNT(*) AS n FROM transfer_review", one=True)["n"]
    client.get("/staff/search?find=1")
    assert sql("SELECT COUNT(*) AS n FROM transfer_review", one=True)["n"] == count


@needs_db
def test_only_supervisors_can_unlock(client):
    sql("UPDATE customer SET locked_until = NOW() + INTERVAL 15 MINUTE WHERE username = 'jchen'")
    cid = sql("SELECT customer_id FROM customer WHERE username = 'jchen'", one=True)["customer_id"]
    try:
        token = sign_in_staff(client)                                              # SUPPORT role
        assert "James Chen" in client.get("/staff/dashboard").data.decode()
        r = client.post(f"/staff/unlock/{cid}", data={"csrf": token}, follow_redirects=True)
        assert b"Only supervisors" in r.data
        assert sql("SELECT locked_until FROM customer WHERE customer_id = %s", (cid,), one=True)["locked_until"]

        client.post("/logout", data={"csrf": token})
        token = sign_in_staff(client, "mkhan", "Super2026!")                       # SUPERVISOR role
        r = client.post(f"/staff/unlock/{cid}", data={"csrf": token}, follow_redirects=True)
        assert b"jchen is unlocked" in r.data
        assert sql("SELECT locked_until FROM customer WHERE customer_id = %s", (cid,), one=True)["locked_until"] is None
    finally:
        sql("UPDATE customer SET failed_attempts = 0, locked_until = NULL WHERE username = 'jchen'")
