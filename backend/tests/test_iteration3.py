"""FeastCloud OS iteration 3 - Backend tests for new endpoints:
- Aggregator webhooks (Swiggy/Zomato) + settings toggle
- Object storage uploads + file serve + task photo attach
- WhatsApp vendor share + vendor accept via token
- Onboarding (outlet, menu-import, invite-staff)
- KOT print HTML
"""
import os
import io
import uuid
import pytest
import requests

from pathlib import Path
_env = Path(__file__).resolve().parents[2] / "frontend" / ".env"
if "REACT_APP_BACKEND_URL" not in os.environ and _env.exists():
    for line in _env.read_text().splitlines():
        if line.startswith("REACT_APP_BACKEND_URL="):
            os.environ["REACT_APP_BACKEND_URL"] = line.split("=", 1)[1].strip()
BASE_URL = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")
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
    assert r.status_code == 200
    return r.json()["token"]


@pytest.fixture(scope="session")
def cleaner_token():
    r = requests.post(f"{API}/auth/login", json={"email": "cleaner@feastcloud.in", "password": "demo1234"})
    assert r.status_code == 200
    return r.json()["token"]


@pytest.fixture(scope="session")
def h(owner_token):
    return {"Authorization": f"Bearer {owner_token}"}


@pytest.fixture(scope="session")
def hcl(cleaner_token):
    return {"Authorization": f"Bearer {cleaner_token}"}


# ---------- Aggregator Settings ----------
class TestAggregatorSettings:
    def test_get_defaults(self, h):
        # ensure ON before webhook tests
        requests.patch(f"{API}/settings/aggregator", json={"swiggy_online": True, "zomato_online": True}, headers=h)
        r = requests.get(f"{API}/settings/aggregator", headers=h)
        assert r.status_code == 200
        d = r.json()
        assert d.get("swiggy_online") is True
        assert d.get("zomato_online") is True

    def test_patch_toggle(self, h):
        r = requests.patch(f"{API}/settings/aggregator", json={"zomato_online": False}, headers=h)
        assert r.status_code == 200
        assert r.json()["zomato_online"] is False
        # Restore
        requests.patch(f"{API}/settings/aggregator", json={"zomato_online": True}, headers=h)


# ---------- Aggregator Webhooks ----------
class TestAggregatorWebhooks:
    def test_swiggy_webhook_public_no_auth(self):
        payload = {
            "order_id": f"SW-{uuid.uuid4().hex[:8]}",
            "items": [{"item_id": "m1", "name": "TEST_Paneer", "quantity": 2, "price": 240, "station": "tandoor"}],
            "total": 480,
            "customer_name": "TEST_John",
            "customer_phone": "9999999999",
            "delivery_address": "123 Test St",
        }
        r = requests.post(f"{API}/webhooks/swiggy", json=payload)
        assert r.status_code == 200
        d = r.json()
        assert d["accepted"] is True
        assert "ticket_no" in d and "id" in d

    def test_zomato_webhook_public_no_auth(self):
        payload = {
            "order_id": f"ZM-{uuid.uuid4().hex[:8]}",
            "items": [{"item_id": "m2", "name": "TEST_Biryani", "qty": 1, "price": 320, "station": "hot"}],
            "order_total": 320,
            "customer": {"name": "TEST_Jane", "phone": "8888888888", "address": "45 Test Rd"},
        }
        r = requests.post(f"{API}/webhooks/zomato", json=payload)
        assert r.status_code == 200
        d = r.json()
        assert d["accepted"] is True and "ticket_no" in d

    def test_webhook_creates_kds_order_with_source(self, h):
        # send a new swiggy order
        ext = f"SW-{uuid.uuid4().hex[:8]}"
        r = requests.post(f"{API}/webhooks/swiggy", json={
            "order_id": ext,
            "items": [{"item_id": "m1", "name": "TEST_KDS", "quantity": 1, "price": 100, "station": "hot"}],
            "total": 100,
        })
        assert r.status_code == 200
        oid = r.json()["id"]
        # verify visible in KDS
        r2 = requests.get(f"{API}/kds", headers=h)
        assert r2.status_code == 200
        orders = r2.json()
        found = [o for o in orders if o.get("id") == oid]
        assert len(found) == 1
        assert found[0].get("source") == "swiggy"

    def test_swiggy_webhook_offline(self, h):
        # toggle swiggy off
        requests.patch(f"{API}/settings/aggregator", json={"swiggy_online": False}, headers=h)
        r = requests.post(f"{API}/webhooks/swiggy", json={
            "order_id": "SW-off", "items": [{"name": "x", "quantity": 1, "price": 10}], "total": 10,
        })
        assert r.status_code == 200
        d = r.json()
        assert d["accepted"] is False
        assert "outlet offline" in d.get("reason", "").lower()
        # restore
        requests.patch(f"{API}/settings/aggregator", json={"swiggy_online": True}, headers=h)


# ---------- Uploads / Files / Task Photo ----------
class TestUploadsAndTaskPhoto:
    def _tiny_png(self):
        # minimal 1x1 PNG
        return bytes.fromhex(
            "89504E470D0A1A0A0000000D49484452000000010000000108060000001F15C4890000000A49444154789C6300010000000500010D0A2DB40000000049454E44AE426082"
        )

    def test_upload_and_serve(self, owner_token):
        headers = {"Authorization": f"Bearer {owner_token}"}
        files = {"file": ("tiny.png", self._tiny_png(), "image/png")}
        data = {"purpose": "task_photo"}
        r = requests.post(f"{API}/uploads", headers=headers, files=files, data=data)
        assert r.status_code == 200, r.text
        rec = r.json()
        assert "id" in rec and "storage_path" in rec
        # serve via ?auth=
        r2 = requests.get(f"{API}/files/{rec['id']}?auth={owner_token}")
        assert r2.status_code == 200
        assert r2.headers.get("content-type", "").startswith("image/")
        assert len(r2.content) > 0

    def test_serve_requires_auth(self):
        r = requests.get(f"{API}/files/nonexistent-id")
        assert r.status_code == 401

    def test_task_photo_attach(self, h, owner_token, hcl):
        # cleaner has some seeded tasks
        r = requests.get(f"{API}/tasks", headers=hcl)
        assert r.status_code == 200
        tasks = r.json()
        assert len(tasks) > 0
        tid = tasks[0]["id"]
        # upload file
        headers = {"Authorization": f"Bearer {owner_token}"}
        files = {"file": ("t.png", self._tiny_png(), "image/png")}
        up = requests.post(f"{API}/uploads", headers=headers, files=files, data={"purpose": "task_photo"})
        fid = up.json()["id"]
        # attach
        r2 = requests.patch(f"{API}/tasks/{tid}/photo", json={"file_id": fid}, headers=h)
        assert r2.status_code == 200
        assert r2.json().get("photo_file_id") == fid


# ---------- WhatsApp / Vendor Accept ----------
class TestWhatsappAndVendorAccept:
    @pytest.fixture(scope="class")
    def po_id(self, owner_token):
        h = {"Authorization": f"Bearer {owner_token}"}
        # find or create vendor
        r = requests.get(f"{API}/vendors", headers=h)
        vendors = r.json()
        assert len(vendors) > 0
        v = vendors[0]
        body = {
            "vendor_id": v["id"],
            "items": [{"name": "TEST_Onion", "qty": 5, "unit": "kg", "rate": 20}],
            "notes": "TEST_PO"
        }
        r2 = requests.post(f"{API}/purchase-orders", json=body, headers=h)
        assert r2.status_code == 200, r2.text
        return r2.json()["id"]

    def test_whatsapp_link(self, po_id, h):
        r = requests.get(f"{API}/purchase-orders/{po_id}/whatsapp-link", headers=h)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["wa_link"].startswith("https://wa.me/")
        assert "vendor_name" in d and "message" in d
        assert "phone" in d

    def test_vendor_accept_wrong_token(self, po_id, h):
        # first hit wa-link to set token
        requests.get(f"{API}/purchase-orders/{po_id}/whatsapp-link", headers=h)
        r = requests.post(f"{API}/vendor/accept/{po_id}?token=WRONG")
        assert r.status_code == 403

    def test_vendor_accept_public_correct_token(self, po_id, h):
        # regenerate token via wa-link
        w = requests.get(f"{API}/purchase-orders/{po_id}/whatsapp-link", headers=h)
        # extract token from message
        msg = w.json()["message"]
        assert "token=" in msg
        token = msg.split("token=")[1].split()[0].strip()
        # public: NO auth header
        r = requests.post(f"{API}/vendor/accept/{po_id}?token={token}")
        assert r.status_code == 200, r.text
        d = r.json()
        assert d.get("ok") is True
        assert "po_no" in d


# ---------- Onboarding ----------
class TestOnboarding:
    def test_patch_outlet(self, h):
        new_name = f"TEST_Outlet_{uuid.uuid4().hex[:6]}"
        r = requests.patch(f"{API}/onboarding/outlet", json={"outlet_name": new_name}, headers=h)
        assert r.status_code == 200
        assert r.json()["outlet"] == new_name
        # restore
        requests.patch(f"{API}/onboarding/outlet", json={"outlet_name": "FeastCloud - Bengaluru"}, headers=h)

    def test_patch_outlet_forbidden_for_cleaner(self, hcl):
        r = requests.patch(f"{API}/onboarding/outlet", json={"outlet_name": "X"}, headers=hcl)
        assert r.status_code == 403

    def test_menu_import_csv(self, owner_token):
        headers = {"Authorization": f"Bearer {owner_token}"}
        csv_bytes = (
            "name,category,price,station,veg\n"
            f"TEST_Item_A_{uuid.uuid4().hex[:5]},Starter,150,tandoor,true\n"
            f"TEST_Item_B_{uuid.uuid4().hex[:5]},Main,250,hot,false\n"
        ).encode("utf-8")
        files = {"file": ("menu.csv", io.BytesIO(csv_bytes), "text/csv")}
        r = requests.post(f"{API}/onboarding/menu-import", headers=headers, files=files)
        assert r.status_code == 200, r.text
        assert r.json()["added"] == 2

    def test_invite_staff_and_duplicate(self, h):
        email = f"test_staff_{uuid.uuid4().hex[:6]}@feastcloud.in"
        body = {"email": email, "name": "TEST Staff", "role": "cashier", "password": "testpass1234"}
        r = requests.post(f"{API}/onboarding/invite-staff", json=body, headers=h)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["email"] == email
        assert d["role"] == "cashier"
        assert "password" not in d
        # verify new user can login
        r2 = requests.post(f"{API}/auth/login", json={"email": email, "password": "testpass1234"})
        assert r2.status_code == 200
        # duplicate
        r3 = requests.post(f"{API}/onboarding/invite-staff", json=body, headers=h)
        assert r3.status_code == 400


# ---------- KOT print HTML ----------
class TestKOTPrint:
    def test_kot_html(self, h, cashier_token):
        # create an order first
        headers = {"Authorization": f"Bearer {cashier_token}"}
        menu = requests.get(f"{API}/menu", headers=headers).json()
        assert len(menu) > 0
        item = menu[0]
        order_body = {
            "items": [{"item_id": item["id"], "name": item["name"], "qty": 1, "price": item["price"], "station": item.get("station", "main")}],
            "table": "T-TEST", "total": item["price"],
        }
        r = requests.post(f"{API}/orders", json=order_body, headers=headers)
        assert r.status_code == 200
        oid = r.json()["id"]
        # get KOT html
        r2 = requests.get(f"{API}/orders/{oid}/kot?auth={cashier_token}")
        assert r2.status_code == 200
        assert "text/html" in r2.headers.get("content-type", "")
        assert "KOT" in r2.text or "kot" in r2.text.lower()
