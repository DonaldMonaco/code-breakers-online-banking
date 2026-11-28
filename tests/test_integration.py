"""
Integration tests: the customer website (bank/) and the web service (web_service/) work on the
same database and the same sp_transfer rules, so a transfer made through one is seen by the other.
"""
import os
import re
import sys
import uuid

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "web_service"))
import service  # noqa: E402

from bank import create_app  # noqa: E402
from test_banking import needs_db, sign_in_customer  # noqa: E402

KEY = {"X-API-Key": service.API_KEY}


@pytest.fixture
def website_client():
    app = create_app()
    app.config["TESTING"] = True
    return app.test_client()


@pytest.fixture
def api():
    return service.app.test_client()


@needs_db
def test_api_transfer_appears_on_the_website(website_client, api):
    r = api.post("/api/transfers", headers=KEY, json={"customer": "mlopez", "source_account": "4000001024",
                 "destination_account": "4000002048", "amount": "7.77", "request_id": str(uuid.uuid4())})
    assert r.status_code == 201
    ref = r.get_json()["transfer"]["reference_number"]
    api_balance = r.get_json()["transfer"]["balances_now"]["****1024"]

    sign_in_customer(website_client)
    page = website_client.get("/accounts").data.decode()
    assert "${:,.2f}".format(float(api_balance)) in page                 # same balance on the website
    receipt = website_client.get(f"/receipt/{ref}").data.decode()
    assert ref in receipt and "$7.77" in receipt                         # website shows the API transfer


@needs_db
def test_website_transfer_appears_in_the_api(website_client, api):
    token = sign_in_customer(website_client)
    website_client.post("/transfer", data={"csrf": token, "source": "4000002048", "dest": "4000001024", "amount": "3.21"})
    with website_client.session_transaction() as s:
        request_id = s["pending_transfer"]["request_id"]
    r = website_client.post("/transfer/confirm", data={"csrf": token, "request_id": request_id})
    ref = re.search(r"/receipt/(TRF\d+)", r.headers["Location"]).group(1)

    t = api.get(f"/api/transfers/{ref}", headers=KEY).get_json()["transfer"]
    assert t["amount"] == "3.21" and t["source_account"] == "****2048"
    history = api.get("/api/accounts/4000001024/transactions", headers=KEY).get_json()["transactions"]
    assert history[0]["description"] == "Transfer from 2048" and history[0]["amount"] == "3.21"
