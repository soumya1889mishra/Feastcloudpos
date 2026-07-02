"""Iteration 5 (aka iter 6 in problem statement) tests:
- Voice routing (/voice/execute)
- Task SLA (sla_mins + due_at)
- Menu CRUD + modifiers (owner/manager gate)
- Tables (auto-seed 8 + open_order attach, POST)
- Role permissions (GET + PATCH owner-only)
- Order type prefixes (TAKEAWAY-/DELIVERY-)
"""
import os
from datetime import datetime, timezone

import pytest
import requests
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
BASE_URL = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")


def _login(email, password="demo1234"):
    r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["token"]


@pytest.fixture(scope="module")
def owner_headers():
    tok = _login("owner@feastcloud.in")
    return {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}


@pytest.fixture(scope="module")
def chef_headers():
    tok = _login("chef@feastcloud.in")
    return {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}


@pytest.fixture(scope="module")
def cashier_headers():
    tok = _login("cashier@feastcloud.in")
    return {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}


@pytest.fixture(scope="module")
def cleaner_headers():
    tok = _login("cleaner@feastcloud.in")
    return {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}


# ==================== Voice routing ====================
class TestVoiceRouting:
    def _get_inv_item(self, headers):
        inv = requests.get(f"{BASE_URL}/api/inventory", headers=headers).json()
        assert len(inv) > 0
        # Prefer "Tomato" if it exists, else first
        for i in inv:
            if i["name"].lower() == "tomato":
                return i
        return inv[0]

    def test_voice_wastage_creates_record_and_decrements(self, owner_headers):
        item = self._get_inv_item(owner_headers)
        stock_before = float(item["stock"])
        payload = {
            "action": {"action_type": "wastage", "item": item["name"], "quantity": 2, "unit": item.get("unit", "kg"), "reason": "spoilage"},
            "transcript": "2 kg spoiled"
        }
        r = requests.post(f"{BASE_URL}/api/voice/execute", headers=owner_headers, json=payload)
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["routed_to"] == "wastage"
        assert data["record"]["item_name"] == item["name"]
        assert data["record"]["qty"] == 2

        # Verify inventory decremented
        inv2 = requests.get(f"{BASE_URL}/api/inventory", headers=owner_headers).json()
        upd = next(i for i in inv2 if i["id"] == item["id"])
        assert abs(float(upd["stock"]) - (stock_before - 2)) < 0.001

    def test_voice_grn_creates_grn_and_increments(self, owner_headers):
        item = self._get_inv_item(owner_headers)
        stock_before = float(item["stock"])
        payload = {
            "action": {"action_type": "grn", "item": item["name"], "quantity": 5, "unit": item.get("unit", "kg")},
            "transcript": "GRN 5 kg"
        }
        r = requests.post(f"{BASE_URL}/api/voice/execute", headers=owner_headers, json=payload)
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["routed_to"] == "grn"
        assert data["record"]["grn_no"].startswith("GRN-VOICE-")
        assert data["record"]["items"][0]["name"] == item["name"]

        inv2 = requests.get(f"{BASE_URL}/api/inventory", headers=owner_headers).json()
        upd = next(i for i in inv2 if i["id"] == item["id"])
        assert abs(float(upd["stock"]) - (stock_before + 5)) < 0.001

    def test_voice_stock_count_sets_qty(self, owner_headers):
        item = self._get_inv_item(owner_headers)
        payload = {"action": {"action_type": "stock_count", "item": item["name"], "quantity": 42}, "transcript": "count 42"}
        r = requests.post(f"{BASE_URL}/api/voice/execute", headers=owner_headers, json=payload)
        assert r.status_code == 200
        assert r.json()["routed_to"] == "inventory"

        inv2 = requests.get(f"{BASE_URL}/api/inventory", headers=owner_headers).json()
        upd = next(i for i in inv2 if i["id"] == item["id"])
        assert abs(float(upd["stock"]) - 42.0) < 0.001

    def test_voice_86_item_toggles_menu(self, owner_headers):
        # Use unique name so it doesn't collide with prior runs (update_one matches only one)
        import uuid as _uuid
        name = f"TEST_86_{_uuid.uuid4().hex[:6].upper()}"
        create = requests.post(f"{BASE_URL}/api/menu", headers=owner_headers,
                               json={"name": name, "price": 100, "category": "Test", "station": "hot", "veg": True})
        assert create.status_code == 200
        item_id = create.json()["id"]

        r = requests.post(f"{BASE_URL}/api/voice/execute", headers=owner_headers,
                          json={"action": {"action_type": "86_item", "item": name}, "transcript": f"86 {name}"})
        assert r.status_code == 200, r.text
        assert r.json()["routed_to"] == "menu"

        menu = requests.get(f"{BASE_URL}/api/menu", headers=owner_headers).json()
        it = next(x for x in menu if x["id"] == item_id)
        assert it["available"] is False

    def test_voice_fallback_note_creates_task(self, owner_headers):
        r = requests.post(f"{BASE_URL}/api/voice/execute", headers=owner_headers,
                          json={"action": {"action_type": "note", "summary": "TEST_NOTE remind me to call vendor"},
                                "transcript": "TEST_NOTE remind me to call vendor"})
        assert r.status_code == 200
        data = r.json()
        assert data["routed_to"] == "task"
        assert "due_at" in data["record"]
        assert data["record"]["title"].startswith("TEST_NOTE")

    def test_voice_task_complete_marks_matching(self, owner_headers):
        # Create a task with a distinctive unique first word
        import uuid as _uuid
        marker = "TESTVX" + _uuid.uuid4().hex[:6].upper()
        cr = requests.post(f"{BASE_URL}/api/tasks", headers=owner_headers,
                           json={"title": f"{marker} cleanup counter", "role": "owner", "sla_mins": 30})
        assert cr.status_code == 200
        task_id = cr.json()["id"]

        r = requests.post(f"{BASE_URL}/api/voice/execute", headers=owner_headers,
                          json={"action": {"action_type": "task_complete", "summary": f"{marker} done"},
                                "transcript": f"{marker} done"})
        assert r.status_code == 200
        assert r.json()["routed_to"] == "task_complete"

        tasks = requests.get(f"{BASE_URL}/api/tasks", headers=owner_headers).json()
        t = next(x for x in tasks if x["id"] == task_id)
        assert t["status"] == "done"


# ==================== Task SLA ====================
class TestTaskSLA:
    def test_create_task_with_sla_sets_due_at(self, owner_headers):
        r = requests.post(f"{BASE_URL}/api/tasks", headers=owner_headers,
                          json={"title": "TEST_SLA task", "sla_mins": 15})
        assert r.status_code == 200, r.text
        task = r.json()
        assert task["sla_mins"] == 15
        assert "due_at" in task and task["due_at"]
        due = datetime.fromisoformat(task["due_at"].replace("Z", "+00:00"))
        delta_mins = (due - datetime.now(timezone.utc)).total_seconds() / 60.0
        assert 13.5 <= delta_mins <= 16.5, f"due_at delta={delta_mins}"

    def test_list_tasks_include_due_at(self, owner_headers):
        tasks = requests.get(f"{BASE_URL}/api/tasks", headers=owner_headers).json()
        assert len(tasks) > 0
        # All seeded/created tasks should now have due_at
        with_due = [t for t in tasks if t.get("due_at")]
        assert len(with_due) >= max(1, int(0.6 * len(tasks))), "Most tasks should have due_at"


# ==================== Menu CRUD + modifiers ====================
class TestMenuCRUD:
    def test_owner_can_create_menu_item_with_modifiers(self, owner_headers):
        mods = [{"group": "Spice Level", "options": [{"name": "Mild", "delta": 0}, {"name": "Hot", "delta": 20}]}]
        r = requests.post(f"{BASE_URL}/api/menu", headers=owner_headers, json={
            "name": "TEST_MENU_ItemA", "price": 200, "category": "TestCat", "station": "hot",
            "veg": True, "modifiers": mods
        })
        assert r.status_code == 200, r.text
        item = r.json()
        assert item["name"] == "TEST_MENU_ItemA"
        assert item["price"] == 200.0
        assert item["station"] == "hot"
        assert item["veg"] is True
        assert item["available"] is True
        assert item["modifiers"] == mods

        # GET verifies persistence
        menu = requests.get(f"{BASE_URL}/api/menu", headers=owner_headers).json()
        assert any(m["id"] == item["id"] and m["modifiers"] == mods for m in menu)

    def test_owner_can_update_menu_item(self, owner_headers):
        cr = requests.post(f"{BASE_URL}/api/menu", headers=owner_headers, json={
            "name": "TEST_MENU_ItemB", "price": 100, "category": "TestCat", "station": "cold", "veg": False
        })
        item_id = cr.json()["id"]

        r = requests.put(f"{BASE_URL}/api/menu/{item_id}", headers=owner_headers,
                         json={"price": 175, "available": False, "station": "hot"})
        assert r.status_code == 200
        data = r.json()
        assert data["price"] == 175.0
        assert data["available"] is False
        assert data["station"] == "hot"

    def test_non_owner_cannot_create(self, chef_headers):
        r = requests.post(f"{BASE_URL}/api/menu", headers=chef_headers,
                          json={"name": "TEST_FORBIDDEN", "price": 10, "category": "x", "station": "hot", "veg": True})
        assert r.status_code == 403


# ==================== Tables ====================
class TestTables:
    def test_get_tables_auto_seeds(self, owner_headers):
        r = requests.get(f"{BASE_URL}/api/tables", headers=owner_headers)
        assert r.status_code == 200, r.text
        tables = r.json()
        assert len(tables) >= 8
        labels = [t["label"] for t in tables]
        for l in ["T-1", "T-2", "T-3", "T-4", "T-5", "T-6", "T-7", "T-8"]:
            assert l in labels
        for t in tables:
            assert "open_order" in t  # may be None

    def test_owner_can_add_table(self, owner_headers):
        label = f"TEST-T-{datetime.now(timezone.utc).timestamp():.0f}"
        r = requests.post(f"{BASE_URL}/api/tables", headers=owner_headers, json={"label": label, "seats": 4})
        assert r.status_code == 200
        assert r.json()["label"] == label

        tables = requests.get(f"{BASE_URL}/api/tables", headers=owner_headers).json()
        assert any(t["label"] == label for t in tables)

    def test_table_shows_open_order(self, owner_headers, cashier_headers):
        # Create an order on T-1
        menu = requests.get(f"{BASE_URL}/api/menu", headers=owner_headers).json()
        assert menu, "menu must have items"
        it = menu[0]
        ord_r = requests.post(f"{BASE_URL}/api/orders", headers=cashier_headers,
                              json={"table": "T-1", "items": [{"item_id": it["id"], "name": it["name"], "qty": 1, "price": it["price"], "station": it.get("station", "hot")}]})
        assert ord_r.status_code == 200, ord_r.text
        tables = requests.get(f"{BASE_URL}/api/tables", headers=owner_headers).json()
        t1 = next(t for t in tables if t["label"] == "T-1")
        assert t1["open_order"] is not None
        assert "ticket_no" in t1["open_order"]


# ==================== Role permissions ====================
class TestRolePerms:
    def test_get_role_perms(self, owner_headers):
        r = requests.get(f"{BASE_URL}/api/settings/role-permissions", headers=owner_headers)
        assert r.status_code == 200
        data = r.json()
        assert "modules" in data
        for role in ["owner", "manager", "chef", "cashier", "cleaner", "helper", "storekeeper"]:
            assert role in data["modules"]

    def test_owner_can_patch(self, owner_headers):
        current = requests.get(f"{BASE_URL}/api/settings/role-permissions", headers=owner_headers).json()["modules"]
        modified = dict(current)
        modified["cashier"] = [m for m in modified["cashier"] if m != "crm"]
        r = requests.patch(f"{BASE_URL}/api/settings/role-permissions", headers=owner_headers,
                           json={"modules": modified})
        assert r.status_code == 200, r.text
        assert "crm" not in r.json()["modules"]["cashier"]

        # Restore
        requests.patch(f"{BASE_URL}/api/settings/role-permissions", headers=owner_headers,
                       json={"modules": current})

    def test_non_owner_cannot_patch(self, chef_headers):
        r = requests.patch(f"{BASE_URL}/api/settings/role-permissions", headers=chef_headers, json={"modules": {}})
        assert r.status_code == 403


# ==================== Order type prefixes ====================
class TestOrderTypes:
    def test_takeaway_order(self, cashier_headers, owner_headers):
        menu = requests.get(f"{BASE_URL}/api/menu", headers=owner_headers).json()
        it = menu[0]
        r = requests.post(f"{BASE_URL}/api/orders", headers=cashier_headers,
                         json={"table": "TAKEAWAY-TEST-1", "items": [{"item_id": it["id"], "name": it["name"], "qty": 1, "price": it["price"], "station": it.get("station", "hot")}]})
        assert r.status_code == 200
        assert r.json()["table"].startswith("TAKEAWAY-")

    def test_delivery_order(self, cashier_headers, owner_headers):
        menu = requests.get(f"{BASE_URL}/api/menu", headers=owner_headers).json()
        it = menu[0]
        r = requests.post(f"{BASE_URL}/api/orders", headers=cashier_headers,
                         json={"table": "DELIVERY-RIDER-42", "items": [{"item_id": it["id"], "name": it["name"], "qty": 1, "price": it["price"], "station": it.get("station", "hot")}]})
        assert r.status_code == 200
        assert r.json()["table"].startswith("DELIVERY-")
