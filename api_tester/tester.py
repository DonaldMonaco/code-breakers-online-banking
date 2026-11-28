"""
Code Breakers Banking - Test Web Application (web service consumer) - CSC 430 Lab 5

A simple web page with forms. It has NO database access of its own: every button sends an
HTTP request to the Banking Web Service and shows the JSON response it gets back.

Run (after starting the web service):   python3 tester.py   then open http://127.0.0.1:5002
"""
import json
import os
import time
import uuid

import requests
from flask import Flask, render_template, request

SERVICE_URL = os.environ.get("SERVICE_URL", "http://127.0.0.1:5001")
API_KEY = os.environ.get("API_KEY", "codebreakers-demo-key")

app = Flask(__name__)


def call_service(method, path, params=None, body=None, api_key=None):
    """Call the web service and return everything the page needs to show the exchange."""
    url = SERVICE_URL + path
    headers = {"X-API-Key": API_KEY if api_key is None else api_key}
    started = time.perf_counter()
    try:
        r = requests.request(method, url, params=params, json=body, headers=headers, timeout=10)
        try:
            data = r.json()
        except ValueError:
            data = {"error": {"code": "BAD_RESPONSE", "message": r.text[:200]}}
        status = r.status_code
        shown_url = r.url
    except requests.RequestException:
        data = {"error": {"code": "SERVICE_UNREACHABLE",
                          "message": f"Could not reach the web service at {SERVICE_URL}. Is service.py running?"}}
        status, shown_url = None, url
    return {
        "method": method, "url": shown_url, "status": status,
        "ms": round((time.perf_counter() - started) * 1000),
        "request_body": json.dumps(body, indent=2) if body else None,
        "data": data, "raw": json.dumps(data, indent=2),
        "ok": status is not None and status < 400,
    }


@app.route("/", methods=["GET", "POST"])
def index():
    action = request.form.get("action")
    form = request.form
    call = None

    if action == "accounts":
        call = call_service("GET", f"/api/customers/{form.get('username', '').strip()}/accounts")
    elif action == "history":
        params = {k: form.get(k) for k in ("start", "end") if form.get(k)}
        call = call_service("GET", f"/api/accounts/{form.get('account', '').strip()}/transactions", params=params)
    elif action == "transfer":
        body = {"customer": form.get("customer", "").strip(),
                "source_account": form.get("source", "").strip(),
                "destination_account": form.get("dest", "").strip(),
                "amount": form.get("amount", "").strip(),
                "request_id": form.get("request_id") or str(uuid.uuid4())}
        call = call_service("POST", "/api/transfers", body=body)
    elif action == "lookup":
        call = call_service("GET", f"/api/transfers/{form.get('reference', '').strip()}")
    elif action == "badkey":
        call = call_service("GET", "/api/customers/mlopez/accounts", api_key="wrong-key")
    elif action == "health":
        call = call_service("GET", "/api/health")

    return render_template("index.html", call=call, action=action, form=form,
                           new_request_id=str(uuid.uuid4()), service_url=SERVICE_URL)


if __name__ == "__main__":
    print(f"Test web app running at  http://127.0.0.1:5002   (calling the service at {SERVICE_URL})")
    app.run(host="127.0.0.1", port=5002, debug=False)
