"""FeastCloud OS - Backend tests for new modules (Procurement, CRM, Payment, Payroll, Aggregator)"""
import os
import pytest
import requests

BASE_URL = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") if os.environ.get("REACT_APP_BACKEND_URL") else "https://app-studio-1991.preview.emergentagent.com"
API = f"{BASE_URL}/api"


# ---------- Fixtures ----------
@pytest.fixture(scope="session")
def owner_token():
    r = requests.post(f"{API}/auth/login", json={"email": "owner@feastcloud.in", "password": "demo1234"})
    assert r.status_code == 200, r.text
    return r.json()["token"]


@pytest.fixture(scope="session")
def cashier_token():
    r = requests.post(f"{API}/auth/login", json={"email": "cashier@feastcloud.in", "password": "demo1234"})
    assert r.status_code == 200, r.text
    return r.json()["token"]


@pytest.fixture(scope="session")
def h(owner_token):
    return {"Authorization": f"Bearer {owner_token}", "Content-Type": "application/json"}


@pytest.fixture(scope="session")
def hc(cashier_token):
    return {"Authorization": f"Bearer {cashier_token}", "Content-Type": "application/json"}


# ---------- Auth ----------
class TestAuth:
    def test_login_owner(self):
        r = requests.post(f"{API}/auth/login", json={"email": "owner@feastcloud.in", "password": "demo1234"})
        assert r.status_code == 200
        d = r.json()
        assert "token" in d and d["user"]["role"] == "owner"
        assert d["user"]["outlet"] == "FeastCloud - Bengaluru"

    def test_login_all_roles(self):
        emails = ["manager@feastcloud.in", "chef@feastcloud.in", "cashier@feastcloud.in",
                  "cleaner@feastcloud.in", "helper@feastcloud.in", "store@feastcloud.in"]
        for e in emails:
            r = requests.post(f"{API}/auth/login", json={"email": e, "password": "demo1234"})
            assert r.status_code == 200, f"Failed for {e}: {r.text}"

    def test_login_bad(self):
        r = requests.post(f"{API}/auth/login", json={"email": "owner@feastcloud.in", "password": "wrong"})
        assert r.status_code == 401


# ---------- Vendors ----------
class TestVendors:
    def test_list_seeded_vendors(self, h):
        r = requests.get(f"{API}/vendors", headers=h)
        assert r.status_code == 200
        vs = r.json()
        assert len(vs) >= 4
        names = [v["name"] for v in vs]
        assert "Fresh Farms Bengaluru" in names

    def test_create_vendor(self, h):
        payload = {"name": "TEST_Vendor_XYZ", "contact": "T", "phone": "1", "email": "t@t.in", "categories": ["Test"], "rating": 4.0}
        r = requests.post(f"{API}/vendors", headers=h, json=payload)
        assert r.status_code == 200
        d = r.json()
        assert d["name"] == "TEST_Vendor_XYZ"
        assert "id" in d


# ---------- Purchase Orders + GRN ----------
class TestPOandGRN:
    def test_po_flow_with_inventory_increment(self, h):
        # Get a vendor
        vendors = requests.get(f"{API}/vendors", headers=h).json()
        vendor = vendors[0]

        # Get initial inventory stock for Tomato
        inv_before = requests.get(f"{API}/inventory", headers=h).json()
        tomato_before = next((i for i in inv_before if i["name"] == "Tomato"), None)
        assert tomato_before is not None
        stock_before = float(tomato_before["stock"])

        # Create PO
        po_payload = {
            "vendor_id": vendor["id"],
            "vendor_name": vendor["name"],
            "items": [{"name": "Tomato", "qty": 5, "unit": "kg", "rate": 30}],
        }
        r = requests.post(f"{API}/purchase-orders", headers=h, json=po_payload)
        assert r.status_code == 200, r.text
        po = r.json()
        assert po["po_no"].startswith("PO-2026-")
        assert po["total"] == 150.0
        assert po["status"] == "sent"
        po_id = po["id"]

        # List POs
        r = requests.get(f"{API}/purchase-orders", headers=h)
        assert r.status_code == 200
        assert any(p["id"] == po_id for p in r.json())

        # Receive PO -> GRN
        r = requests.post(f"{API}/purchase-orders/{po_id}/receive", headers=h, json={})
        assert r.status_code == 200, r.text
        grn = r.json()
        assert grn["grn_no"].startswith("GRN-2026-")
        assert grn["po_no"] == po["po_no"]

        # PO status now received
        pos = requests.get(f"{API}/purchase-orders", headers=h).json()
        this_po = next(p for p in pos if p["id"] == po_id)
        assert this_po["status"] == "received"

        # Inventory incremented
        inv_after = requests.get(f"{API}/inventory", headers=h).json()
        tomato_after = next(i for i in inv_after if i["name"] == "Tomato")
        assert float(tomato_after["stock"]) == stock_before + 5

        # GRN list
        r = requests.get(f"{API}/grns", headers=h)
        assert r.status_code == 200
        assert any(g["id"] == grn["id"] for g in r.json())


# ---------- CRM ----------
class TestCRM:
    def test_list_customers_sorted(self, h):
        r = requests.get(f"{API}/customers", headers=h)
        assert r.status_code == 200
        cs = r.json()
        names = [c["name"] for c in cs]
        assert "Anita Sharma" in names and "Vikas Patel" in names and "Fatima Sheikh" in names
        # sorted by spend desc
        spends = [c["total_spend"] for c in cs]
        assert spends == sorted(spends, reverse=True)

    def test_create_customer(self, h):
        r = requests.post(f"{API}/customers", headers=h, json={"name": "TEST_Cust", "phone": "+91 90000 00001"})
        assert r.status_code == 200
        assert r.json()["name"] == "TEST_Cust"

    def test_feedback_crud(self, h):
        r = requests.post(f"{API}/feedback", headers=h, json={"customer_name": "TEST_FB", "rating": 4, "comment": "Nice food"})
        assert r.status_code == 200
        d = r.json()
        assert d["rating"] == 4 and d["comment"] == "Nice food"
        r = requests.get(f"{API}/feedback", headers=h)
        assert r.status_code == 200
        assert any(f["customer_name"] == "TEST_FB" for f in r.json())


# ---------- Payment ----------
class TestPayment:
    def test_pay_with_discount_gst_and_loyalty(self, hc, h):
        # Create order as cashier
        menu = requests.get(f"{API}/menu", headers=hc).json()
        m = menu[0]
        order_payload = {"table": "T-9", "items": [{"item_id": m["id"], "name": m["name"], "qty": 2, "price": m["price"], "station": m.get("station", "main")}]}
        r = requests.post(f"{API}/orders", headers=hc, json=order_payload)
        assert r.status_code == 200
        order = r.json()
        subtotal = order["total"]
        # Compute expected
        discount = round(subtotal * 0.10, 2)
        after = subtotal - discount
        gst = round(after * 0.05, 2)
        grand = round(after + gst, 2)

        # Get Anita's current stats
        custs = requests.get(f"{API}/customers", headers=h).json()
        anita_before = next(c for c in custs if c["phone"] == "+91 98765 43210")

        pay_body = {
            "discount_pct": 10,
            "gst_rate": 5,
            "payments": [{"method": "upi", "amount": grand}],
            "customer_phone": "+91 98765 43210",
        }
        r = requests.post(f"{API}/orders/{order['id']}/pay", headers=hc, json=pay_body)
        assert r.status_code == 200, r.text
        paid_order = r.json()
        assert paid_order["status"] == "paid"
        assert paid_order["receipt"]["grand_total"] == grand

        # Loyalty updated
        custs2 = requests.get(f"{API}/customers", headers=h).json()
        anita_after = next(c for c in custs2 if c["phone"] == "+91 98765 43210")
        assert anita_after["visits"] == anita_before["visits"] + 1
        assert anita_after["total_spend"] > anita_before["total_spend"]

    def test_pay_mismatch(self, hc):
        menu = requests.get(f"{API}/menu", headers=hc).json()
        m = menu[0]
        r = requests.post(f"{API}/orders", headers=hc, json={"table": "T-M", "items": [{"item_id": m["id"], "name": m["name"], "qty": 1, "price": m["price"], "station": "main"}]})
        oid = r.json()["id"]
        r = requests.post(f"{API}/orders/{oid}/pay", headers=hc, json={"discount_pct": 0, "gst_rate": 5, "payments": [{"method": "cash", "amount": 1}]})
        assert r.status_code == 400


# ---------- Payroll ----------
class TestPayroll:
    def test_payroll_summary(self, h):
        r = requests.get(f"{API}/payroll", headers=h)
        assert r.status_code == 200
        rows = r.json()
        assert len(rows) == 7
        for row in rows:
            assert "name" in row and "role" in row and "hours" in row and "rate" in row
            assert "gross" in row and "pf" in row and "esi" in row and "net" in row and "shifts" in row

    def test_payroll_csv(self, h):
        r = requests.get(f"{API}/payroll/export.csv", headers=h)
        assert r.status_code == 200
        assert "text/csv" in r.headers.get("content-type", "")
        assert "attachment" in r.headers.get("content-disposition", "")
        assert "Name,Role" in r.text


# ---------- Aggregator ----------
class TestAggregator:
    def test_aggregator_order_added_to_kds(self, h):
        payload = {"source": "swiggy", "items": [{"name": "Chicken Biryani", "qty": 1, "price": 380}], "total": 500}
        r = requests.post(f"{API}/aggregator/order", headers=h, json=payload)
        assert r.status_code == 200
        order = r.json()
        assert order["source"] == "swiggy"
        assert order["status"] == "new"

        # Should appear in KDS
        r = requests.get(f"{API}/kds", headers=h)
        assert r.status_code == 200
        assert any(o["id"] == order["id"] for o in r.json())
