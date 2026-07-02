"""Iteration 4 tests: HMAC webhooks + DLQ, org/outlets, cross-outlet, batches, production, wastage, variance, AI insights."""
import os
import json
import hmac
import hashlib
import time
from datetime import datetime, timedelta, timezone

import pytest
import requests
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
BASE_URL = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")
SWIGGY_SECRET = "fc_swiggy_secret_2026"
ZOMATO_SECRET = "fc_zomato_secret_2026"


def _sign(secret: str, body: bytes) -> str:
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


@pytest.fixture(scope="module")
def owner_token():
    r = requests.post(f"{BASE_URL}/api/auth/login",
                      json={"email": "owner@feastcloud.in", "password": "demo1234"})
    assert r.status_code == 200, r.text
    return r.json()["token"]


@pytest.fixture(scope="module")
def owner_headers(owner_token):
    return {"Authorization": f"Bearer {owner_token}", "Content-Type": "application/json"}


# ==================== HMAC + DLQ ====================
class TestHMACWebhooks:
    def test_ensure_aggregator_online(self, owner_headers):
        r = requests.patch(f"{BASE_URL}/api/settings/aggregator", headers=owner_headers,
                           json={"swiggy_online": True, "zomato_online": True})
        assert r.status_code == 200

    def test_swiggy_missing_signature_401_and_dlq(self, owner_headers):
        body = json.dumps({"order_id": "TEST_SW_NOSIG_1", "items": [{"name": "Paneer", "quantity": 1, "price": 200}], "total": 200}).encode()
        r = requests.post(f"{BASE_URL}/api/webhooks/swiggy", data=body,
                          headers={"Content-Type": "application/json"})
        assert r.status_code == 401
        assert "Invalid signature" in r.text

        # Verify DLQ contains this entry
        dlq = requests.get(f"{BASE_URL}/api/webhooks/dlq", headers=owner_headers).json()
        assert any(e["source"] == "swiggy" and e["reason"] == "invalid_signature"
                   and e["payload"].get("order_id") == "TEST_SW_NOSIG_1" for e in dlq)

    def test_swiggy_valid_signature_200(self):
        body = json.dumps({"order_id": "TEST_SW_OK_1",
                           "items": [{"name": "Butter Chicken", "quantity": 2, "price": 350, "station": "hot"}],
                           "total": 700, "customer_name": "SW Test", "customer_phone": "9999900001"}).encode()
        sig = _sign(SWIGGY_SECRET, body)
        r = requests.post(f"{BASE_URL}/api/webhooks/swiggy", data=body,
                          headers={"Content-Type": "application/json", "X-Swiggy-Signature": sig})
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["accepted"] is True
        assert "ticket_no" in data

    def test_swiggy_bad_signature_401(self):
        body = json.dumps({"order_id": "TEST_SW_BAD"}).encode()
        r = requests.post(f"{BASE_URL}/api/webhooks/swiggy", data=body,
                          headers={"Content-Type": "application/json", "X-Swiggy-Signature": "0" * 64})
        assert r.status_code == 401

    def test_zomato_missing_signature_401_and_dlq(self, owner_headers):
        body = json.dumps({"order_id": "TEST_ZO_NOSIG_1", "items": [{"name": "Pizza", "qty": 1, "price": 500}], "order_total": 500}).encode()
        r = requests.post(f"{BASE_URL}/api/webhooks/zomato", data=body,
                          headers={"Content-Type": "application/json"})
        assert r.status_code == 401

        dlq = requests.get(f"{BASE_URL}/api/webhooks/dlq", headers=owner_headers).json()
        assert any(e["source"] == "zomato" and e["reason"] == "invalid_signature"
                   and e["payload"].get("order_id") == "TEST_ZO_NOSIG_1" for e in dlq)

    def test_zomato_valid_signature_200(self):
        body = json.dumps({"order_id": "TEST_ZO_OK_1",
                           "items": [{"name": "Biryani", "qty": 1, "price": 400}],
                           "order_total": 400,
                           "customer": {"name": "ZO Test", "phone": "9999900002"}}).encode()
        sig = _sign(ZOMATO_SECRET, body)
        r = requests.post(f"{BASE_URL}/api/webhooks/zomato", data=body,
                          headers={"Content-Type": "application/json", "X-Zomato-Signature": sig})
        assert r.status_code == 200
        assert r.json()["accepted"] is True


class TestDLQRedrive:
    def test_dlq_redrive_creates_order(self, owner_headers):
        # First push an invalid signature entry
        body = json.dumps({"order_id": "TEST_REDRIVE_1",
                           "items": [{"name": "Dosa", "quantity": 3, "price": 150}],
                           "total": 450, "customer_name": "Redrive", "customer_phone": "9999900003"}).encode()
        r = requests.post(f"{BASE_URL}/api/webhooks/swiggy", data=body,
                          headers={"Content-Type": "application/json"})
        assert r.status_code == 401

        dlq = requests.get(f"{BASE_URL}/api/webhooks/dlq", headers=owner_headers).json()
        entry = next(e for e in dlq if e["payload"].get("order_id") == "TEST_REDRIVE_1")

        rr = requests.post(f"{BASE_URL}/api/webhooks/dlq/{entry['id']}/redrive", headers=owner_headers)
        assert rr.status_code == 200, rr.text
        data = rr.json()
        assert data["ok"] is True
        assert "ticket_no" in data["order"]

        # Verify entry no longer in unresolved list
        dlq2 = requests.get(f"{BASE_URL}/api/webhooks/dlq", headers=owner_headers).json()
        assert not any(e["id"] == entry["id"] for e in dlq2)


# ==================== Organization ====================
class TestOrganization:
    def test_get_organization(self, owner_headers):
        r = requests.get(f"{BASE_URL}/api/organization", headers=owner_headers)
        assert r.status_code == 200
        data = r.json()
        assert data["organization"]["name"] == "FeastCloud Foods Pvt. Ltd."
        assert len(data["organization"]["brands"]) == 2
        assert len(data["outlets"]) >= 3
        names = [o["name"] for o in data["outlets"]]
        assert "FeastCloud - Bengaluru" in names
        assert "FeastCloud - Delhi" in names
        assert "FeastCloud Express - Hyd" in names

    def test_create_outlet_owner_only(self, owner_headers):
        payload = {"name": "TEST_Outlet_Chennai", "brand_id": "brand-fc", "city": "Chennai", "type": "casual"}
        r = requests.post(f"{BASE_URL}/api/outlets", headers=owner_headers, json=payload)
        assert r.status_code == 200
        assert r.json()["name"] == "TEST_Outlet_Chennai"

    def test_create_outlet_forbidden_for_non_owner(self):
        cr = requests.post(f"{BASE_URL}/api/auth/login",
                           json={"email": "chef@feastcloud.in", "password": "demo1234"})
        tok = cr.json()["token"]
        r = requests.post(f"{BASE_URL}/api/outlets",
                          headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"},
                          json={"name": "TEST_ForbidOutlet"})
        assert r.status_code == 403


class TestCrossOutletReport:
    def test_report_shape(self, owner_headers):
        r = requests.get(f"{BASE_URL}/api/reports/cross-outlet", headers=owner_headers)
        assert r.status_code == 200
        data = r.json()
        assert "outlets" in data and isinstance(data["outlets"], list)
        assert "total_revenue" in data and "total_orders" in data
        assert len(data["outlets"]) >= 3
        for row in data["outlets"]:
            for k in ["outlet_id", "outlet_name", "revenue", "orders", "aov"]:
                assert k in row


# ==================== Inventory batches ====================
class TestBatches:
    def test_add_and_list_batches(self, owner_headers):
        inv = requests.get(f"{BASE_URL}/api/inventory", headers=owner_headers).json()
        assert len(inv) > 0
        item = inv[0]
        item_id = item["id"]
        stock_before = float(item["stock"])

        future = (datetime.now(timezone.utc) + timedelta(days=20)).date().isoformat()
        r = requests.post(f"{BASE_URL}/api/inventory/{item_id}/batches", headers=owner_headers,
                          json={"qty": 5, "expiry": future, "cost_per_unit": 10.5, "batch_no": "TEST_B1"})
        assert r.status_code == 200
        batch = r.json()
        assert batch["qty"] == 5

        # Batch list sorted asc by expiry, contains new batch
        lst = requests.get(f"{BASE_URL}/api/inventory/{item_id}/batches", headers=owner_headers).json()
        expiries = [b["expiry"] for b in lst if b["expiry"]]
        assert expiries == sorted(expiries)
        assert any(b["batch_no"] == "TEST_B1" for b in lst)

        # Item stock incremented
        inv2 = requests.get(f"{BASE_URL}/api/inventory", headers=owner_headers).json()
        upd = next(i for i in inv2 if i["id"] == item_id)
        assert abs(float(upd["stock"]) - (stock_before + 5)) < 0.001

    def test_expiring_batches(self, owner_headers):
        # Add a batch expiring in 3 days
        inv = requests.get(f"{BASE_URL}/api/inventory", headers=owner_headers).json()
        item_id = inv[0]["id"]
        soon = (datetime.now(timezone.utc) + timedelta(days=3)).date().isoformat()
        requests.post(f"{BASE_URL}/api/inventory/{item_id}/batches", headers=owner_headers,
                      json={"qty": 1, "expiry": soon, "batch_no": "TEST_SOON"})
        r = requests.get(f"{BASE_URL}/api/inventory/expiring?days=7", headers=owner_headers)
        assert r.status_code == 200
        batches = r.json()
        assert any(b["batch_no"] == "TEST_SOON" for b in batches)


# ==================== Production & Wastage ====================
class TestProductionWastage:
    def test_log_production_run(self, owner_headers):
        recipes = requests.get(f"{BASE_URL}/api/recipes", headers=owner_headers).json()
        assert len(recipes) > 0
        recipe = recipes[0]
        r = requests.post(f"{BASE_URL}/api/production", headers=owner_headers,
                          json={"recipe_id": recipe["id"], "yield_qty": 2, "actual_cost": 250})
        assert r.status_code == 200, r.text
        run = r.json()
        assert "theoretical_cost" in run
        assert run["actual_cost"] == 250
        assert "variance" in run
        assert isinstance(run["consumed"], list)

        lst = requests.get(f"{BASE_URL}/api/production", headers=owner_headers).json()
        assert any(x["id"] == run["id"] for x in lst)

    def test_log_wastage(self, owner_headers):
        inv = requests.get(f"{BASE_URL}/api/inventory", headers=owner_headers).json()
        item_name = inv[0]["name"]
        r = requests.post(f"{BASE_URL}/api/wastage", headers=owner_headers,
                          json={"item_name": item_name, "qty": 1, "reason": "spoilage"})
        assert r.status_code == 200
        w = r.json()
        assert w["item_name"] == item_name
        assert w["qty"] == 1

        lst = requests.get(f"{BASE_URL}/api/wastage", headers=owner_headers).json()
        assert any(x["id"] == w["id"] for x in lst)

    def test_variance_summary(self, owner_headers):
        r = requests.get(f"{BASE_URL}/api/variance/summary", headers=owner_headers)
        assert r.status_code == 200
        d = r.json()
        for k in ["runs", "theoretical_cost", "actual_cost", "variance", "variance_pct", "wastage_events", "wastage_cost"]:
            assert k in d


# ==================== AI Insights (Claude) - single call ====================
class TestAIInsights:
    def test_insights_returns_text(self, owner_headers):
        r = requests.get(f"{BASE_URL}/api/dashboard/insights", headers=owner_headers, timeout=60)
        assert r.status_code == 200, r.text
        d = r.json()
        assert "insights" in d and "context" in d
        assert isinstance(d["insights"], str)
        assert len(d["insights"].strip()) > 40, f"insights too short: {d['insights']!r}"
        assert "food_cost_variance_pct" in d["context"]
