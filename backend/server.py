"""
Staff-First AI Multilingual Restaurant Operating System - Backend
"""
from fastapi import FastAPI, APIRouter, HTTPException, Depends, UploadFile, File, Form, Header, Query, Request
from fastapi.responses import Response, HTMLResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import io
import csv
import json
import hmac
import hashlib
import logging
import uuid
import jwt
import bcrypt
import requests
from urllib.parse import quote
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Optional, Literal
from datetime import datetime, timezone, timedelta

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

mongo_url = os.environ["MONGO_URL"]
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ["DB_NAME"]]

JWT_SECRET = os.environ["JWT_SECRET"]
EMERGENT_LLM_KEY = os.environ.get("EMERGENT_LLM_KEY", "")
SWIGGY_WEBHOOK_SECRET = os.environ.get("SWIGGY_WEBHOOK_SECRET", "")
ZOMATO_WEBHOOK_SECRET = os.environ.get("ZOMATO_WEBHOOK_SECRET", "")

app = FastAPI(title="Restaurant OS API")
api = APIRouter(prefix="/api")
security = HTTPBearer(auto_error=False)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("restaurant-os")


# =========================================================
# Models
# =========================================================
Role = Literal[
    "owner", "manager", "chef", "cashier", "cleaner", "helper", "storekeeper"
]


class User(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    email: str
    name: str
    role: Role
    outlet: str = "FeastCloud - Bengaluru"
    lang: str = "en"


class LoginBody(BaseModel):
    email: str
    password: str


class Task(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    title_hi: Optional[str] = None
    title_ta: Optional[str] = None
    role: Role
    priority: Literal["low", "medium", "high"] = "medium"
    station: Optional[str] = None
    status: Literal["pending", "in_progress", "done"] = "pending"
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    completed_at: Optional[str] = None
    note: Optional[str] = None
    voice_note: Optional[str] = None


class MenuItem(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    name_hi: Optional[str] = None
    name_ta: Optional[str] = None
    category: str
    price: float
    station: str = "main"
    available: bool = True
    veg: bool = True


class OrderItem(BaseModel):
    item_id: str
    name: str
    qty: int
    price: float
    station: str = "main"
    notes: Optional[str] = None


class Order(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    ticket_no: int
    table: str
    items: List[OrderItem]
    total: float
    status: Literal["new", "preparing", "ready", "served", "paid"] = "new"
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    ready_at: Optional[str] = None
    cashier: str


class OrderCreate(BaseModel):
    table: str
    items: List[OrderItem]


class InventoryItem(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    name_hi: Optional[str] = None
    unit: str
    stock: float
    reorder_level: float
    cost_per_unit: float
    last_updated: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class Recipe(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    name_hi: Optional[str] = None
    station: str
    yield_qty: str
    steps: List[str]
    steps_hi: Optional[List[str]] = None
    ingredients: List[dict]


class Attendance(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    user_name: str
    role: Role
    check_in: str
    check_out: Optional[str] = None
    hours: Optional[float] = None


# =========================================================
# Auth helpers
# =========================================================
def hash_pw(pw: str) -> str:
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode()


def verify_pw(pw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode(), hashed.encode())
    except Exception:
        return False


def make_token(user: dict) -> str:
    payload = {
        "sub": user["id"],
        "email": user["email"],
        "role": user["role"],
        "org_id": user.get("org_id", "org-feastcloud"),
        "exp": datetime.now(timezone.utc) + timedelta(days=7),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


async def current_user(cred: HTTPAuthorizationCredentials = Depends(security)) -> dict:
    if not cred:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        data = jwt.decode(cred.credentials, JWT_SECRET, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid token")
    user = await db.users.find_one({"id": data["sub"]}, {"_id": 0, "password": 0})
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    # Ensure org_id present (legacy users default to demo tenant)
    user["org_id"] = user.get("org_id") or data.get("org_id") or "org-feastcloud"
    return user


# ---- Multi-tenancy helpers ----
def Q(user: dict, extra: Optional[dict] = None) -> dict:
    """Query filter scoped to the caller's tenant."""
    q = {"org_id": user.get("org_id", "org-feastcloud")}
    if extra: q.update(extra)
    return q


def D(user: dict, doc: dict) -> dict:
    """Stamp tenant id on a document being inserted."""
    doc["org_id"] = user.get("org_id", "org-feastcloud")
    return doc


DEMO_ORG_ID = "org-feastcloud"


async def _backfill_org_id():
    """Ensure every existing doc has org_id set (idempotent)."""
    cols = ["users", "tasks", "menu", "orders", "inventory", "recipes", "attendance",
            "vendors", "purchase_orders", "grns", "customers", "feedback",
            "production_runs", "wastage", "batches", "files", "webhook_dlq"]
    for c in cols:
        await db[c].update_many({"org_id": {"$exists": False}}, {"$set": {"org_id": DEMO_ORG_ID}})


# =========================================================
# Seed data
# =========================================================
DEMO_PASSWORD = "demo1234"

SEED_USERS = [
    {"email": "owner@feastcloud.in", "name": "Priya Menon", "role": "owner"},
    {"email": "manager@feastcloud.in", "name": "Ravi Kumar", "role": "manager"},
    {"email": "chef@feastcloud.in", "name": "Chef Arjun", "role": "chef"},
    {"email": "cashier@feastcloud.in", "name": "Sunita Rao", "role": "cashier"},
    {"email": "cleaner@feastcloud.in", "name": "Ramesh S.", "role": "cleaner"},
    {"email": "helper@feastcloud.in", "name": "Deepak K.", "role": "helper"},
    {"email": "store@feastcloud.in", "name": "Meena Iyer", "role": "storekeeper"},
]

SEED_TASKS = [
    {"title": "Open wash area & check sanitizer", "title_hi": "वॉश एरिया खोलें और सैनिटाइज़र जांचें", "title_ta": "கழுவும் பகுதியைத் திற", "role": "cleaner", "priority": "high", "sla_mins": 30},
    {"title": "Mop dining floor before 11:00", "title_hi": "11:00 से पहले डाइनिंग फ्लोर पोंछें", "role": "cleaner", "priority": "medium", "sla_mins": 60},
    {"title": "Prep 12 kg onions for lunch service", "title_hi": "लंच सर्विस के लिए 12 किलो प्याज तैयार करें", "role": "helper", "priority": "high", "station": "prep", "sla_mins": 90},
    {"title": "Collect 2 crates milk from cold store", "title_hi": "कोल्ड स्टोर से 2 क्रेट दूध लें", "role": "helper", "priority": "medium", "sla_mins": 45},
    {"title": "Approve batch yield variance - Biryani", "title_hi": "बिरयानी बैच यील्ड विचरण स्वीकृत करें", "role": "chef", "priority": "high", "station": "hot", "sla_mins": 15},
    {"title": "Update tomorrow's specials board", "role": "chef", "priority": "low", "sla_mins": 240},
    {"title": "86 Paneer Tikka at counter", "title_hi": "काउंटर पर पनीर टिक्का 86", "role": "cashier", "priority": "high", "sla_mins": 10},
    {"title": "Reconcile morning cash drawer", "role": "cashier", "priority": "medium", "sla_mins": 30},
    {"title": "Confirm milk low-stock count", "title_hi": "दूध लो-स्टॉक काउंट पुष्टि करें", "role": "storekeeper", "priority": "high", "sla_mins": 20},
    {"title": "GRN for tomato delivery (18 kg)", "role": "storekeeper", "priority": "medium", "sla_mins": 60},
    {"title": "Review outlet P&L (weekly)", "role": "manager", "priority": "medium", "sla_mins": 120},
    {"title": "Approve overtime for 3 staff", "role": "manager", "priority": "high", "sla_mins": 30},
    {"title": "Check dashboard - food cost this week", "role": "owner", "priority": "low", "sla_mins": 180},
]

SEED_MENU = [
    {"name": "Paneer Tikka", "name_hi": "पनीर टिक्का", "name_ta": "பன்னீர் திக்கா", "category": "Starters", "price": 320, "station": "tandoor", "veg": True},
    {"name": "Chicken Biryani", "name_hi": "चिकन बिरयानी", "name_ta": "சிக்கன் பிரியாணி", "category": "Mains", "price": 380, "station": "hot", "veg": False},
    {"name": "Butter Naan", "name_hi": "बटर नान", "category": "Breads", "price": 60, "station": "tandoor", "veg": True},
    {"name": "Dal Makhani", "name_hi": "दाल मखनी", "category": "Mains", "price": 260, "station": "hot", "veg": True},
    {"name": "Masala Dosa", "name_hi": "मसाला डोसा", "name_ta": "மசாலா தோசை", "category": "South Indian", "price": 180, "station": "griddle", "veg": True},
    {"name": "Filter Coffee", "name_hi": "फ़िल्टर कॉफ़ी", "name_ta": "பில்டர் காபி", "category": "Beverages", "price": 80, "station": "beverage", "veg": True},
    {"name": "Gulab Jamun (2 pcs)", "name_hi": "गुलाब जामुन", "category": "Desserts", "price": 120, "station": "cold", "veg": True},
    {"name": "Tandoori Roti", "category": "Breads", "price": 40, "station": "tandoor", "veg": True},
]

SEED_INVENTORY = [
    {"name": "Tomato", "name_hi": "टमाटर", "unit": "kg", "stock": 18, "reorder_level": 10, "cost_per_unit": 32},
    {"name": "Onion", "name_hi": "प्याज", "unit": "kg", "stock": 25, "reorder_level": 15, "cost_per_unit": 28},
    {"name": "Paneer", "name_hi": "पनीर", "unit": "kg", "stock": 4, "reorder_level": 5, "cost_per_unit": 320},
    {"name": "Basmati Rice", "name_hi": "बासमती चावल", "unit": "kg", "stock": 40, "reorder_level": 20, "cost_per_unit": 110},
    {"name": "Milk", "name_hi": "दूध", "unit": "litre", "stock": 8, "reorder_level": 12, "cost_per_unit": 62},
    {"name": "Chicken", "name_hi": "चिकन", "unit": "kg", "stock": 12, "reorder_level": 8, "cost_per_unit": 260},
    {"name": "Coriander", "name_hi": "धनिया", "unit": "bunch", "stock": 6, "reorder_level": 10, "cost_per_unit": 15},
    {"name": "Ghee", "name_hi": "घी", "unit": "litre", "stock": 5, "reorder_level": 3, "cost_per_unit": 640},
]

SEED_RECIPES = [
    {
        "name": "Paneer Tikka",
        "name_hi": "पनीर टिक्का",
        "station": "tandoor",
        "yield_qty": "1 plate (200g)",
        "steps": [
            "Marinate paneer cubes with yogurt, ginger-garlic paste and spices for 30 mins",
            "Skewer with onion and bell pepper",
            "Cook in tandoor at 280°C for 8 minutes",
            "Brush with butter, garnish with lemon and chaat masala",
        ],
        "steps_hi": [
            "पनीर को दही, अदरक-लहसुन और मसालों में 30 मिनट मैरिनेट करें",
            "प्याज और शिमला मिर्च के साथ सींक पर लगाएं",
            "तंदूर में 280°C पर 8 मिनट पकाएं",
            "मक्खन लगाएं, नींबू और चाट मसाला डालें",
        ],
        "ingredients": [
            {"name": "Paneer", "qty": 0.2, "unit": "kg"},
            {"name": "Onion", "qty": 0.05, "unit": "kg"},
            {"name": "Yogurt", "qty": 0.05, "unit": "kg"},
        ],
    },
    {
        "name": "Chicken Biryani",
        "name_hi": "चिकन बिरयानी",
        "station": "hot",
        "yield_qty": "1 plate (450g)",
        "steps": [
            "Marinate chicken with spices and yogurt for 1 hour",
            "Parboil basmati rice with whole spices",
            "Layer chicken and rice, seal with dough",
            "Cook on dum for 20 minutes",
        ],
        "ingredients": [
            {"name": "Chicken", "qty": 0.25, "unit": "kg"},
            {"name": "Basmati Rice", "qty": 0.15, "unit": "kg"},
            {"name": "Onion", "qty": 0.08, "unit": "kg"},
        ],
    },
]


async def seed_db():
    if await db.users.count_documents({}) == 0:
        pw = hash_pw(DEMO_PASSWORD)
        for u in SEED_USERS:
            doc = {**u, "id": str(uuid.uuid4()), "password": pw, "outlet": "FeastCloud - Bengaluru", "lang": "en", "org_id": DEMO_ORG_ID}
            await db.users.insert_one(doc)
        logger.info("Seeded users")

    if await db.tasks.count_documents({}) == 0:
        now = datetime.now(timezone.utc)
        for t in SEED_TASKS:
            due = (now + timedelta(minutes=t.get("sla_mins", 60))).isoformat()
            await db.tasks.insert_one({**t, "id": str(uuid.uuid4()), "status": "pending", "created_at": now.isoformat(), "due_at": due, "org_id": DEMO_ORG_ID})
        logger.info("Seeded tasks")

    if await db.menu.count_documents({}) == 0:
        for m in SEED_MENU:
            await db.menu.insert_one({**m, "id": str(uuid.uuid4()), "available": True, "org_id": DEMO_ORG_ID})
        logger.info("Seeded menu")

    if await db.inventory.count_documents({}) == 0:
        now = datetime.now(timezone.utc).isoformat()
        for i in SEED_INVENTORY:
            await db.inventory.insert_one({**i, "id": str(uuid.uuid4()), "last_updated": now, "org_id": DEMO_ORG_ID})
        logger.info("Seeded inventory")

    if await db.recipes.count_documents({}) == 0:
        for r in SEED_RECIPES:
            await db.recipes.insert_one({**r, "id": str(uuid.uuid4()), "org_id": DEMO_ORG_ID})
        logger.info("Seeded recipes")

    # Backfill legacy docs
    await _backfill_org_id()


@app.on_event("startup")
async def on_startup():
    await seed_db()


# =========================================================
# Signup — NEW tenant self-serve
# =========================================================
STARTER_MENU = [
    {"name": "House Special", "category": "Mains", "price": 250, "station": "hot", "veg": True},
    {"name": "Chai", "category": "Beverages", "price": 30, "station": "beverage", "veg": True},
]
STARTER_INVENTORY = [
    {"name": "Onion", "unit": "kg", "stock": 0, "reorder_level": 5, "cost_per_unit": 30},
    {"name": "Tomato", "unit": "kg", "stock": 0, "reorder_level": 5, "cost_per_unit": 32},
]


class SignupBody(BaseModel):
    company_name: str
    outlet_name: str
    owner_name: str
    email: str
    password: str
    city: Optional[str] = ""


@api.post("/auth/signup")
async def signup(body: SignupBody):
    email = body.email.lower().strip()
    if not email or not body.password or len(body.password) < 6:
        raise HTTPException(400, "Email + password (min 6 chars) required")
    if await db.users.find_one({"email": email}):
        raise HTTPException(400, "Email already registered")

    org_id = f"org-{uuid.uuid4().hex[:12]}"
    org_doc = {
        "id": org_id,
        "name": body.company_name.strip(),
        "brands": [{"id": f"brand-{uuid.uuid4().hex[:6]}", "name": body.company_name.strip()}],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.organizations.insert_one(org_doc)

    outlet_id = f"outlet-{uuid.uuid4().hex[:8]}"
    outlet_doc = {
        "id": outlet_id,
        "name": body.outlet_name.strip(),
        "brand_id": org_doc["brands"][0]["id"],
        "city": body.city or "",
        "type": "casual",
        "gst": "",
        "org_id": org_id,
    }
    await db.outlets.insert_one(outlet_doc)

    user_id = str(uuid.uuid4())
    user_doc = {
        "id": user_id,
        "email": email,
        "name": body.owner_name.strip(),
        "role": "owner",
        "outlet": body.outlet_name.strip(),
        "lang": "en",
        "password": hash_pw(body.password),
        "org_id": org_id,
    }
    await db.users.insert_one(user_doc)

    # Seed a tiny starter set so the new tenant isn't blank
    now = datetime.now(timezone.utc).isoformat()
    for m in STARTER_MENU:
        await db.menu.insert_one({**m, "id": str(uuid.uuid4()), "available": True, "org_id": org_id})
    for i in STARTER_INVENTORY:
        await db.inventory.insert_one({**i, "id": str(uuid.uuid4()), "last_updated": now, "org_id": org_id})

    token = make_token(user_doc)
    user_doc.pop("password", None); user_doc.pop("_id", None)
    return {"token": token, "user": user_doc}


# =========================================================
# Routes
# =========================================================
@api.get("/")
async def root():
    return {"message": "Restaurant OS API", "status": "ok"}


# ---------------- Auth ----------------
@api.post("/auth/login")
async def login(body: LoginBody):
    user = await db.users.find_one({"email": body.email.lower()})
    if not user or not verify_pw(body.password, user["password"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = make_token(user)
    user.pop("_id", None)
    user.pop("password", None)
    return {"token": token, "user": user}


@api.get("/auth/me")
async def me(user: dict = Depends(current_user)):
    return user


@api.get("/auth/demo-accounts")
async def demo_accounts():
    users = await db.users.find({"org_id": DEMO_ORG_ID}, {"_id": 0, "password": 0}).to_list(100)
    return {"accounts": users, "password": DEMO_PASSWORD}


# ---------------- Tasks ----------------
@api.get("/tasks")
async def list_tasks(user: dict = Depends(current_user)):
    extra = None if user["role"] in ["owner", "manager"] else {"role": user["role"]}
    tasks = await db.tasks.find(Q(user, extra), {"_id": 0}).to_list(200)
    tasks.sort(key=lambda t: ({"high": 0, "medium": 1, "low": 2}.get(t.get("priority", "medium"), 1), t.get("status") == "done"))
    return tasks


@api.post("/tasks")
async def create_task(body: dict, user: dict = Depends(current_user)):
    sla = int(body.get("sla_mins") or 60)
    now = datetime.now(timezone.utc)
    task = D(user, {
        "id": str(uuid.uuid4()),
        "title": body.get("title", "Untitled"),
        "role": body.get("role", user["role"]),
        "priority": body.get("priority", "medium"),
        "status": "pending",
        "station": body.get("station"),
        "note": body.get("note"),
        "voice_note": body.get("voice_note"),
        "sla_mins": sla,
        "due_at": (now + timedelta(minutes=sla)).isoformat(),
        "created_at": now.isoformat(),
    })
    await db.tasks.insert_one(task)
    task.pop("_id", None)
    return task


@api.patch("/tasks/{task_id}")
async def update_task(task_id: str, body: dict, user: dict = Depends(current_user)):
    update = {k: v for k, v in body.items() if k in ["status", "note", "voice_note", "priority"]}
    if update.get("status") == "done":
        update["completed_at"] = datetime.now(timezone.utc).isoformat()
    await db.tasks.update_one(Q(user, {"id": task_id}), {"$set": update})
    task = await db.tasks.find_one(Q(user, {"id": task_id}), {"_id": 0})
    return task


# ---------------- Menu ----------------
@api.get("/menu")
async def get_menu(user: dict = Depends(current_user)):
    items = await db.menu.find(Q(user), {"_id": 0}).to_list(500)
    return items


@api.patch("/menu/{item_id}")
async def toggle_menu_item(item_id: str, body: dict, user: dict = Depends(current_user)):
    await db.menu.update_one(Q(user, {"id": item_id}), {"$set": {"available": bool(body.get("available", True))}})
    return await db.menu.find_one(Q(user, {"id": item_id}), {"_id": 0})


# ---------------- Orders / KDS ----------------
@api.post("/orders")
async def create_order(body: OrderCreate, user: dict = Depends(current_user)):
    total = sum(i.qty * i.price for i in body.items)
    count = await db.orders.count_documents(Q(user))
    order = D(user, {
        "id": str(uuid.uuid4()),
        "ticket_no": 1000 + count + 1,
        "table": body.table,
        "items": [i.model_dump() for i in body.items],
        "total": total,
        "status": "new",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "cashier": user["name"],
    })
    await db.orders.insert_one(order)
    order.pop("_id", None)
    return order


@api.get("/orders")
async def list_orders(status: Optional[str] = None, user: dict = Depends(current_user)):
    extra = {"status": status} if status else None
    orders = await db.orders.find(Q(user, extra), {"_id": 0}).sort("created_at", -1).to_list(200)
    return orders


@api.get("/kds")
async def kds_view(user: dict = Depends(current_user)):
    orders = await db.orders.find(Q(user, {"status": {"$in": ["new", "preparing"]}}), {"_id": 0}).sort("created_at", 1).to_list(100)
    return orders


@api.patch("/orders/{order_id}/status")
async def update_order_status(order_id: str, body: dict, user: dict = Depends(current_user)):
    new_status = body.get("status")
    update = {"status": new_status}
    if new_status == "ready":
        update["ready_at"] = datetime.now(timezone.utc).isoformat()
    await db.orders.update_one(Q(user, {"id": order_id}), {"$set": update})
    return await db.orders.find_one(Q(user, {"id": order_id}), {"_id": 0})


# ---------------- Inventory ----------------
@api.get("/inventory")
async def list_inventory(user: dict = Depends(current_user)):
    items = await db.inventory.find(Q(user), {"_id": 0}).to_list(500)
    items.sort(key=lambda x: x["stock"] <= x["reorder_level"], reverse=True)
    return items


@api.patch("/inventory/{item_id}")
async def adjust_inventory(item_id: str, body: dict, user: dict = Depends(current_user)):
    update = {"last_updated": datetime.now(timezone.utc).isoformat()}
    if "stock" in body:
        update["stock"] = float(body["stock"])
    if "delta" in body:
        item = await db.inventory.find_one(Q(user, {"id": item_id}))
        if item:
            update["stock"] = max(0, float(item["stock"]) + float(body["delta"]))
    await db.inventory.update_one(Q(user, {"id": item_id}), {"$set": update})
    return await db.inventory.find_one(Q(user, {"id": item_id}), {"_id": 0})


# ---------------- Recipes ----------------
@api.get("/recipes")
async def list_recipes(user: dict = Depends(current_user)):
    return await db.recipes.find(Q(user), {"_id": 0}).to_list(500)


# ---------------- Attendance ----------------
@api.post("/attendance/check-in")
async def check_in(user: dict = Depends(current_user)):
    existing = await db.attendance.find_one(Q(user, {"user_id": user["id"], "check_out": None}))
    if existing:
        raise HTTPException(status_code=400, detail="Already checked in")
    doc = D(user, {
        "id": str(uuid.uuid4()),
        "user_id": user["id"],
        "user_name": user["name"],
        "role": user["role"],
        "check_in": datetime.now(timezone.utc).isoformat(),
        "check_out": None,
        "hours": None,
    })
    await db.attendance.insert_one(doc)
    doc.pop("_id", None)
    return doc


@api.post("/attendance/check-out")
async def check_out(user: dict = Depends(current_user)):
    existing = await db.attendance.find_one(Q(user, {"user_id": user["id"], "check_out": None}))
    if not existing:
        raise HTTPException(status_code=400, detail="Not checked in")
    ci = datetime.fromisoformat(existing["check_in"])
    co = datetime.now(timezone.utc)
    hours = round((co - ci).total_seconds() / 3600, 2)
    await db.attendance.update_one(
        Q(user, {"id": existing["id"]}),
        {"$set": {"check_out": co.isoformat(), "hours": hours}},
    )
    return await db.attendance.find_one(Q(user, {"id": existing["id"]}), {"_id": 0})


@api.get("/attendance")
async def list_attendance(user: dict = Depends(current_user)):
    extra = None if user["role"] in ["owner", "manager"] else {"user_id": user["id"]}
    records = await db.attendance.find(Q(user, extra), {"_id": 0}).sort("check_in", -1).to_list(200)
    return records


# ---------------- Dashboard ----------------
@api.get("/dashboard/summary")
async def dashboard_summary(user: dict = Depends(current_user)):
    orders = await db.orders.find(Q(user), {"_id": 0}).to_list(1000)
    tasks_total = await db.tasks.count_documents(Q(user))
    tasks_done = await db.tasks.count_documents(Q(user, {"status": "done"}))
    inv = await db.inventory.find(Q(user), {"_id": 0}).to_list(500)
    low_stock = [i for i in inv if i["stock"] <= i["reorder_level"]]

    today = datetime.now(timezone.utc).date().isoformat()
    todays_orders = [o for o in orders if o["created_at"][:10] == today]
    revenue_today = sum(o["total"] for o in todays_orders)

    by_status = {}
    for o in orders:
        by_status[o["status"]] = by_status.get(o["status"], 0) + 1

    # Simple weekly trend (last 7 days by count)
    from collections import defaultdict
    trend = defaultdict(lambda: {"orders": 0, "revenue": 0})
    for o in orders:
        d = o["created_at"][:10]
        trend[d]["orders"] += 1
        trend[d]["revenue"] += o["total"]
    trend_list = [{"date": d, **v} for d, v in sorted(trend.items())][-7:]

    return {
        "revenue_today": revenue_today,
        "orders_today": len(todays_orders),
        "tasks_total": tasks_total,
        "tasks_done": tasks_done,
        "low_stock_count": len(low_stock),
        "low_stock_items": low_stock[:5],
        "orders_by_status": by_status,
        "trend": trend_list,
    }


# ---------------- AI Voice ----------------
@api.post("/voice/transcribe")
async def transcribe_audio(
    audio: UploadFile = File(...),
    language: str = Form("en"),
    user: dict = Depends(current_user),
):
    from emergentintegrations.llm.openai import OpenAISpeechToText

    stt = OpenAISpeechToText(api_key=EMERGENT_LLM_KEY)
    data = await audio.read()
    # Wrap bytes in a named file-like for the client
    file_obj = io.BytesIO(data)
    file_obj.name = audio.filename or "audio.webm"
    lang_map = {"en": "en", "hi": "hi", "ta": "ta"}
    resp = await stt.transcribe(
        file=file_obj,
        model="whisper-1",
        response_format="json",
        language=lang_map.get(language, "en"),
        prompt="Indian restaurant operations: GRN, wastage, stock counts, prep, dish names like paneer, biryani, dal.",
    )
    return {"text": getattr(resp, "text", str(resp))}


@api.post("/voice/parse")
async def parse_voice(body: dict, user: dict = Depends(current_user)):
    """Parse transcribed text into a structured operational action."""
    from emergentintegrations.llm.chat import LlmChat, UserMessage

    text = body.get("text", "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="Empty text")

    system = (
        "You are an assistant for a restaurant operating system. "
        "Convert the staff's voice dictation into ONE structured JSON action. "
        "Return ONLY valid JSON, no prose. Choose the best action_type from: "
        "'grn' (goods receipt), 'wastage', 'stock_count', 'task_complete', "
        "'86_item' (item out of stock), 'note'. "
        "Schema: {\"action_type\": string, \"summary\": string, \"item\": string|null, "
        "\"quantity\": number|null, \"unit\": string|null, \"reason\": string|null, "
        "\"confidence\": number}. "
        "Recognize Indian restaurant terms in English, Hindi and Tamil."
    )

    chat = LlmChat(
        api_key=EMERGENT_LLM_KEY,
        session_id=f"voice-parse-{user['id']}",
        system_message=system,
    ).with_model("anthropic", "claude-sonnet-4-6")

    result = ""
    try:
        async for ev in chat.stream_message(UserMessage(text=text)):
            content = getattr(ev, "content", None)
            if content:
                result += content
    except Exception as e:
        logger.error(f"LLM error: {e}")
        raise HTTPException(status_code=500, detail=f"AI parse failed: {e}")

    # Extract JSON from response
    parsed = None
    try:
        start = result.find("{")
        end = result.rfind("}")
        if start != -1 and end != -1:
            parsed = json.loads(result[start:end + 1])
    except Exception:
        parsed = None

    if not parsed:
        parsed = {"action_type": "note", "summary": text, "confidence": 0.4}

    return {"transcript": text, "action": parsed}


# =========================================================
# Procurement — Vendors, Purchase Orders, GRN
# =========================================================
SEED_VENDORS = [
    {"name": "Fresh Farms Bengaluru", "contact": "Kumar Reddy", "phone": "+91 98450 12345", "email": "orders@freshfarms.in", "categories": ["Vegetables", "Fruits"], "rating": 4.6},
    {"name": "Karnataka Dairy Co-op", "contact": "Latha M.", "phone": "+91 97430 55621", "email": "supply@kmf.coop", "categories": ["Dairy"], "rating": 4.8},
    {"name": "Coastal Meats Pvt Ltd", "contact": "Anwar Sheikh", "phone": "+91 90080 71234", "email": "sales@coastalmeats.in", "categories": ["Chicken", "Mutton", "Seafood"], "rating": 4.3},
    {"name": "Aromatic Spice House", "contact": "Rajesh Iyer", "phone": "+91 98860 33210", "email": "trade@aromaticspice.in", "categories": ["Spices", "Dry Goods"], "rating": 4.5},
]

SEED_CUSTOMERS = [
    {"name": "Anita Sharma", "phone": "+91 98765 43210", "email": "anita@example.com", "visits": 12, "total_spend": 8420, "loyalty_points": 84, "last_visit": "2026-02-05"},
    {"name": "Vikas Patel", "phone": "+91 98111 22334", "email": "", "visits": 5, "total_spend": 3160, "loyalty_points": 31, "last_visit": "2026-02-06"},
    {"name": "Fatima Sheikh", "phone": "+91 90080 77890", "email": "fatima@example.com", "visits": 22, "total_spend": 15650, "loyalty_points": 156, "last_visit": "2026-02-07"},
]


async def seed_business():
    if await db.vendors.count_documents({}) == 0:
        for v in SEED_VENDORS:
            await db.vendors.insert_one({**v, "id": str(uuid.uuid4()), "created_at": datetime.now(timezone.utc).isoformat()})
    if await db.customers.count_documents({}) == 0:
        for c in SEED_CUSTOMERS:
            await db.customers.insert_one({**c, "id": str(uuid.uuid4())})


@app.on_event("startup")
async def on_startup_business():
    await seed_business()


# ---------------- Vendors ----------------
@api.get("/vendors")
async def list_vendors(user: dict = Depends(current_user)):
    return await db.vendors.find(Q(user), {"_id": 0}).to_list(200)


@api.post("/vendors")
async def create_vendor(body: dict, user: dict = Depends(current_user)):
    doc = D(user, {
        "id": str(uuid.uuid4()),
        "name": body.get("name", "Unnamed"),
        "contact": body.get("contact", ""),
        "phone": body.get("phone", ""),
        "email": body.get("email", ""),
        "categories": body.get("categories", []),
        "rating": float(body.get("rating", 0)),
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    await db.vendors.insert_one(doc)
    doc.pop("_id", None)
    return doc


# ---------------- Purchase Orders ----------------
@api.get("/purchase-orders")
async def list_pos(user: dict = Depends(current_user)):
    return await db.purchase_orders.find(Q(user), {"_id": 0}).sort("created_at", -1).to_list(200)


@api.post("/purchase-orders")
async def create_po(body: dict, user: dict = Depends(current_user)):
    items = body.get("items", [])
    total = sum(float(i.get("qty", 0)) * float(i.get("rate", 0)) for i in items)
    count = await db.purchase_orders.count_documents(Q(user))
    po = D(user, {
        "id": str(uuid.uuid4()),
        "po_no": f"PO-{2026}-{count + 1:04d}",
        "vendor_id": body.get("vendor_id"),
        "vendor_name": body.get("vendor_name", ""),
        "items": items,
        "total": total,
        "status": "sent",
        "expected_date": body.get("expected_date", ""),
        "created_by": user["name"],
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    await db.purchase_orders.insert_one(po)
    po.pop("_id", None)
    return po


@api.post("/purchase-orders/{po_id}/receive")
async def receive_po(po_id: str, body: dict, user: dict = Depends(current_user)):
    po = await db.purchase_orders.find_one(Q(user, {"id": po_id}))
    if not po:
        raise HTTPException(404, "PO not found")
    received_items = body.get("items", po.get("items", []))
    grn = D(user, {
        "id": str(uuid.uuid4()),
        "grn_no": f"GRN-{2026}-{await db.grns.count_documents(Q(user)) + 1:04d}",
        "po_id": po_id,
        "po_no": po["po_no"],
        "vendor_name": po["vendor_name"],
        "items": received_items,
        "received_by": user["name"],
        "received_at": datetime.now(timezone.utc).isoformat(),
    })
    await db.grns.insert_one(grn)
    await db.purchase_orders.update_one(Q(user, {"id": po_id}), {"$set": {"status": "received", "received_at": grn["received_at"]}})

    for it in received_items:
        name = it.get("name")
        qty = float(it.get("qty", 0))
        if name and qty > 0:
            inv_item = await db.inventory.find_one(Q(user, {"name": name}))
            if inv_item:
                await db.inventory.update_one(
                    Q(user, {"id": inv_item["id"]}),
                    {"$set": {"stock": float(inv_item["stock"]) + qty, "last_updated": grn["received_at"]}},
                )
    grn.pop("_id", None)
    return grn


@api.get("/grns")
async def list_grns(user: dict = Depends(current_user)):
    return await db.grns.find(Q(user), {"_id": 0}).sort("received_at", -1).to_list(200)


# =========================================================
# CRM — Customers, Feedback
# =========================================================
@api.get("/customers")
async def list_customers(user: dict = Depends(current_user)):
    return await db.customers.find(Q(user), {"_id": 0}).sort("total_spend", -1).to_list(500)


@api.post("/customers")
async def create_customer(body: dict, user: dict = Depends(current_user)):
    doc = D(user, {
        "id": str(uuid.uuid4()),
        "name": body.get("name", ""),
        "phone": body.get("phone", ""),
        "email": body.get("email", ""),
        "visits": 0,
        "total_spend": 0,
        "loyalty_points": 0,
        "last_visit": None,
    })
    await db.customers.insert_one(doc)
    doc.pop("_id", None)
    return doc


@api.get("/feedback")
async def list_feedback(user: dict = Depends(current_user)):
    return await db.feedback.find(Q(user), {"_id": 0}).sort("created_at", -1).to_list(200)


@api.post("/feedback")
async def create_feedback(body: dict, user: dict = Depends(current_user)):
    doc = D(user, {
        "id": str(uuid.uuid4()),
        "customer_name": body.get("customer_name", "Anonymous"),
        "phone": body.get("phone", ""),
        "rating": int(body.get("rating", 5)),
        "comment": body.get("comment", ""),
        "order_id": body.get("order_id"),
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    await db.feedback.insert_one(doc)
    doc.pop("_id", None)
    return doc


# =========================================================
# Payments (POS) — GST, discount, split
# =========================================================
@api.post("/orders/{order_id}/pay")
async def pay_order(order_id: str, body: dict, user: dict = Depends(current_user)):
    order = await db.orders.find_one(Q(user, {"id": order_id}))
    if not order:
        raise HTTPException(404, "Order not found")

    subtotal = float(order["total"])
    discount_pct = float(body.get("discount_pct", 0))
    discount = round(subtotal * discount_pct / 100, 2)
    after_disc = subtotal - discount
    gst_rate = float(body.get("gst_rate", 5))
    gst = round(after_disc * gst_rate / 100, 2)
    grand_total = round(after_disc + gst, 2)

    payments = body.get("payments", [])  # [{method:'cash'|'upi'|'card', amount:number}]
    paid = round(sum(float(p.get("amount", 0)) for p in payments), 2)
    if abs(paid - grand_total) > 0.5:
        raise HTTPException(400, f"Payment mismatch: paid {paid} vs total {grand_total}")

    receipt = {
        "subtotal": subtotal,
        "discount_pct": discount_pct,
        "discount": discount,
        "gst_rate": gst_rate,
        "gst": gst,
        "grand_total": grand_total,
        "payments": payments,
        "customer_name": body.get("customer_name", ""),
        "customer_phone": body.get("customer_phone", ""),
        "paid_at": datetime.now(timezone.utc).isoformat(),
    }

    await db.orders.update_one(Q(user, {"id": order_id}), {"$set": {"status": "paid", "receipt": receipt}})

    # Update customer stats if phone provided
    phone = body.get("customer_phone", "").strip()
    if phone:
        cust = await db.customers.find_one(Q(user, {"phone": phone}))
        if cust:
            await db.customers.update_one(
                Q(user, {"id": cust["id"]}),
                {"$set": {
                    "visits": int(cust.get("visits", 0)) + 1,
                    "total_spend": float(cust.get("total_spend", 0)) + grand_total,
                    "loyalty_points": int(cust.get("loyalty_points", 0)) + int(grand_total // 100),
                    "last_visit": datetime.now(timezone.utc).date().isoformat(),
                }},
            )

    order = await db.orders.find_one(Q(user, {"id": order_id}), {"_id": 0})
    return order


# =========================================================
# Payroll — attendance-based export
# =========================================================
@api.get("/payroll")
async def payroll_summary(user: dict = Depends(current_user)):
    """Compute payroll from attendance records (last 30 days)."""
    users = await db.users.find(Q(user), {"_id": 0, "password": 0}).to_list(200)
    hourly_rate = {"owner": 0, "manager": 250, "chef": 220, "cashier": 130, "cleaner": 90, "helper": 100, "storekeeper": 140}
    records = await db.attendance.find(Q(user), {"_id": 0}).to_list(2000)
    summary = []
    for u in users:
        user_recs = [r for r in records if r["user_id"] == u["id"] and r.get("hours")]
        total_hours = round(sum(float(r["hours"]) for r in user_recs), 2)
        rate = hourly_rate.get(u["role"], 100)
        gross = round(total_hours * rate, 2)
        pf = round(gross * 0.12, 2)
        esi = round(gross * 0.0075, 2)
        net = round(gross - pf - esi, 2)
        summary.append({
            "user_id": u["id"],
            "name": u["name"],
            "role": u["role"],
            "hours": total_hours,
            "rate": rate,
            "gross": gross,
            "pf": pf,
            "esi": esi,
            "net": net,
            "shifts": len(user_recs),
        })
    return summary


@api.get("/payroll/export.csv")
async def payroll_csv(user: dict = Depends(current_user)):
    from fastapi.responses import Response
    data = await payroll_summary(user)
    lines = ["Name,Role,Shifts,Hours,Rate (₹/hr),Gross (₹),PF (12%),ESI (0.75%),Net (₹)"]
    for r in data:
        lines.append(f"{r['name']},{r['role']},{r['shifts']},{r['hours']},{r['rate']},{r['gross']},{r['pf']},{r['esi']},{r['net']}")
    return Response(
        content="\n".join(lines),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=payroll-{datetime.now().strftime('%Y-%m-%d')}.csv"},
    )


# =========================================================
# Aggregator Ingest (Swiggy/Zomato stub)
# =========================================================
@api.post("/aggregator/order")
async def aggregator_order(body: dict, user: dict = Depends(current_user)):
    """Push an order from an aggregator (Swiggy/Zomato/etc). Adds to KDS."""
    count = await db.orders.count_documents({})
    order = {
        "id": str(uuid.uuid4()),
        "ticket_no": 1000 + count + 1,
        "table": body.get("source", "Swiggy").upper(),
        "items": body.get("items", []),
        "total": float(body.get("total", 0)),
        "status": "new",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "cashier": body.get("source", "Aggregator"),
        "source": body.get("source", "swiggy"),
    }
    await db.orders.insert_one(order)
    order.pop("_id", None)
    return order



# =========================================================
# Object Storage (Emergent) — photo proof
# =========================================================
STORAGE_URL = "https://integrations.emergentagent.com/objstore/api/v1/storage"
APP_NAME = "feastcloud"
_storage_key = None


def init_storage():
    global _storage_key
    if _storage_key:
        return _storage_key
    try:
        r = requests.post(f"{STORAGE_URL}/init", json={"emergent_key": EMERGENT_LLM_KEY}, timeout=30)
        r.raise_for_status()
        _storage_key = r.json()["storage_key"]
        logger.info("Storage initialized")
    except Exception as e:
        logger.error(f"Storage init failed: {e}")
    return _storage_key


def put_object(path: str, data: bytes, content_type: str) -> dict:
    key = init_storage()
    r = requests.put(
        f"{STORAGE_URL}/objects/{path}",
        headers={"X-Storage-Key": key, "Content-Type": content_type},
        data=data, timeout=120,
    )
    r.raise_for_status()
    return r.json()


def get_object(path: str) -> tuple:
    key = init_storage()
    r = requests.get(
        f"{STORAGE_URL}/objects/{path}",
        headers={"X-Storage-Key": key}, timeout=60,
    )
    r.raise_for_status()
    return r.content, r.headers.get("Content-Type", "application/octet-stream")


@app.on_event("startup")
async def on_startup_storage():
    init_storage()


@api.post("/uploads")
async def upload_file(file: UploadFile = File(...), purpose: str = Form("task_photo"), user: dict = Depends(current_user)):
    ext = (file.filename or "bin").split(".")[-1].lower()
    path = f"{APP_NAME}/uploads/{user['id']}/{uuid.uuid4()}.{ext}"
    data = await file.read()
    if len(data) > 8 * 1024 * 1024:
        raise HTTPException(400, "File too large (max 8MB)")
    result = put_object(path, data, file.content_type or "image/jpeg")
    doc = {
        "id": str(uuid.uuid4()),
        "storage_path": result["path"],
        "original_filename": file.filename,
        "content_type": file.content_type,
        "size": result["size"],
        "uploaded_by": user["id"],
        "purpose": purpose,
        "is_deleted": False,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.files.insert_one(doc)
    doc.pop("_id", None)
    return doc


@api.get("/files/{file_id}")
async def serve_file(file_id: str, auth: Optional[str] = Query(None), authorization: Optional[str] = Header(None)):
    # Accept either Bearer header OR ?auth=token
    token = None
    if authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ", 1)[1]
    elif auth:
        token = auth
    if not token:
        raise HTTPException(401, "Not authenticated")
    try:
        jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(401, "Invalid token")
    rec = await db.files.find_one({"id": file_id, "is_deleted": False})
    if not rec:
        raise HTTPException(404, "Not found")
    data, ct = get_object(rec["storage_path"])
    return Response(content=data, media_type=rec.get("content_type", ct))


@api.patch("/tasks/{task_id}/photo")
async def attach_task_photo(task_id: str, body: dict, user: dict = Depends(current_user)):
    file_id = body.get("file_id")
    await db.tasks.update_one({"id": task_id}, {"$set": {"photo_file_id": file_id}})
    return await db.tasks.find_one({"id": task_id}, {"_id": 0})


# =========================================================
# Aggregator Webhooks — Swiggy / Zomato
# =========================================================
def _verify_signature(body: bytes, signature: Optional[str], secret: str) -> bool:
    if not secret:
        return True  # dev mode: no secret set, allow unsigned
    if not signature:
        return False
    expected = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


async def _push_to_dlq(source: str, payload: dict, reason: str):
    await db.webhook_dlq.insert_one({
        "id": str(uuid.uuid4()),
        "source": source,
        "payload": payload,
        "reason": reason,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "retries": 0,
        "resolved": False,
    })


async def _create_aggregator_order(source: str, items: list, total: float, external_id: str, customer: dict):
    count = await db.orders.count_documents({})
    order = {
        "id": str(uuid.uuid4()),
        "ticket_no": 1000 + count + 1,
        "table": source.upper(),
        "items": items,
        "total": float(total),
        "status": "new",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "cashier": source.title(),
        "source": source,
        "external_id": external_id,
        "customer": customer,
    }
    await db.orders.insert_one(order)
    order.pop("_id", None)
    return order


@app.post("/api/webhooks/swiggy")
async def webhook_swiggy(request: "Request", x_swiggy_signature: Optional[str] = Header(None)):
    body = await request.body()
    if not _verify_signature(body, x_swiggy_signature, SWIGGY_WEBHOOK_SECRET):
        try: payload = json.loads(body.decode())
        except Exception: payload = {"raw": body.decode(errors="ignore")}
        await _push_to_dlq("swiggy", payload, "invalid_signature")
        raise HTTPException(401, "Invalid signature")
    try:
        request_data = json.loads(body.decode())
    except Exception:
        raise HTTPException(400, "Invalid JSON")
    settings = await db.settings.find_one({"key": "aggregator"}) or {}
    if not settings.get("swiggy_online", True):
        await _push_to_dlq("swiggy", request_data, "outlet_offline")
        return {"accepted": False, "reason": "outlet offline"}
    items = [
        {"item_id": i.get("item_id", ""), "name": i.get("name", ""), "qty": int(i.get("quantity", 1)),
         "price": float(i.get("price", 0)), "station": i.get("station", "main")}
        for i in request_data.get("items", [])
    ]
    total = float(request_data.get("total", sum(i["qty"] * i["price"] for i in items)))
    external_id = request_data.get("order_id", str(uuid.uuid4()))
    customer = {
        "name": request_data.get("customer_name", ""),
        "phone": request_data.get("customer_phone", ""),
        "address": request_data.get("delivery_address", ""),
    }
    order = await _create_aggregator_order("swiggy", items, total, external_id, customer)
    return {"accepted": True, "ticket_no": order["ticket_no"], "id": order["id"]}


@app.post("/api/webhooks/zomato")
async def webhook_zomato(request: "Request", x_zomato_signature: Optional[str] = Header(None)):
    body = await request.body()
    if not _verify_signature(body, x_zomato_signature, ZOMATO_WEBHOOK_SECRET):
        try: payload = json.loads(body.decode())
        except Exception: payload = {"raw": body.decode(errors="ignore")}
        await _push_to_dlq("zomato", payload, "invalid_signature")
        raise HTTPException(401, "Invalid signature")
    try:
        request_data = json.loads(body.decode())
    except Exception:
        raise HTTPException(400, "Invalid JSON")
    settings = await db.settings.find_one({"key": "aggregator"}) or {}
    if not settings.get("zomato_online", True):
        await _push_to_dlq("zomato", request_data, "outlet_offline")
        return {"accepted": False, "reason": "outlet offline"}
    items = [
        {"item_id": i.get("item_id", ""), "name": i.get("name", ""), "qty": int(i.get("qty", 1)),
         "price": float(i.get("price", 0)), "station": i.get("station", "main")}
        for i in request_data.get("items", [])
    ]
    total = float(request_data.get("order_total", sum(i["qty"] * i["price"] for i in items)))
    external_id = request_data.get("order_id", str(uuid.uuid4()))
    customer = {
        "name": request_data.get("customer", {}).get("name", ""),
        "phone": request_data.get("customer", {}).get("phone", ""),
        "address": request_data.get("customer", {}).get("address", ""),
    }
    order = await _create_aggregator_order("zomato", items, total, external_id, customer)
    return {"accepted": True, "ticket_no": order["ticket_no"], "id": order["id"]}


@api.get("/settings/aggregator")
async def get_aggregator_settings(user: dict = Depends(current_user)):
    s = await db.settings.find_one({"key": "aggregator"}, {"_id": 0}) or {
        "key": "aggregator", "swiggy_online": True, "zomato_online": True,
    }
    return s


@api.patch("/settings/aggregator")
async def update_aggregator_settings(body: dict, user: dict = Depends(current_user)):
    update = {k: bool(v) for k, v in body.items() if k in ["swiggy_online", "zomato_online"]}
    await db.settings.update_one({"key": "aggregator"}, {"$set": {"key": "aggregator", **update}}, upsert=True)
    return await db.settings.find_one({"key": "aggregator"}, {"_id": 0})


# =========================================================
# WhatsApp vendor share (no API keys — uses wa.me link)
# =========================================================
@api.get("/purchase-orders/{po_id}/whatsapp-link")
async def po_whatsapp(po_id: str, user: dict = Depends(current_user)):
    po = await db.purchase_orders.find_one({"id": po_id}, {"_id": 0})
    if not po:
        raise HTTPException(404, "PO not found")
    vendor = await db.vendors.find_one({"id": po["vendor_id"]}, {"_id": 0})
    if not vendor:
        raise HTTPException(404, "Vendor not found")

    accept_token = uuid.uuid4().hex[:16]
    await db.purchase_orders.update_one({"id": po_id}, {"$set": {"accept_token": accept_token}})

    frontend_url = os.environ.get("FRONTEND_URL", "")
    lines = [f"📦 *FeastCloud Purchase Order*", f"PO: *{po['po_no']}*", ""]
    for it in po["items"]:
        lines.append(f"• {it.get('name')} — {it.get('qty')} {it.get('unit', '')} @ ₹{it.get('rate')}")
    lines.append("")
    lines.append(f"*Total: ₹{po['total']:.2f}*")
    lines.append("")
    if frontend_url:
        lines.append(f"✅ Accept: {frontend_url}/vendor/accept/{po_id}?token={accept_token}")
    lines.append("Reply YES to confirm.")
    message = "\n".join(lines)

    phone = "".join(c for c in vendor.get("phone", "") if c.isdigit())
    wa_link = f"https://wa.me/{phone}?text={quote(message)}"
    return {"wa_link": wa_link, "phone": vendor.get("phone"), "vendor_name": vendor.get("name"), "message": message}


@app.post("/api/vendor/accept/{po_id}")
async def vendor_accept_po(po_id: str, token: str = Query(...)):
    po = await db.purchase_orders.find_one({"id": po_id})
    if not po:
        raise HTTPException(404, "PO not found")
    if po.get("accept_token") != token:
        raise HTTPException(403, "Invalid token")
    await db.purchase_orders.update_one(
        {"id": po_id},
        {"$set": {"vendor_accepted": True, "vendor_accepted_at": datetime.now(timezone.utc).isoformat()}},
    )
    return {"ok": True, "po_no": po["po_no"], "vendor_name": po["vendor_name"]}


# =========================================================
# Onboarding — menu CSV import, staff invite, outlet setup
# =========================================================
@api.patch("/onboarding/outlet")
async def update_outlet(body: dict, user: dict = Depends(current_user)):
    if user["role"] not in ["owner", "manager"]:
        raise HTTPException(403, "Owner or manager only")
    outlet_name = body.get("outlet_name", "").strip()
    if not outlet_name:
        raise HTTPException(400, "outlet_name required")
    await db.users.update_many({"org_id": user["org_id"]}, {"$set": {"outlet": outlet_name}})
    await db.outlets.update_one({"org_id": user["org_id"]}, {"$set": {"name": outlet_name}})
    return {"ok": True, "outlet": outlet_name}


@api.post("/onboarding/menu-import")
async def import_menu(file: UploadFile = File(...), user: dict = Depends(current_user)):
    if user["role"] not in ["owner", "manager"]:
        raise HTTPException(403, "Owner or manager only")
    content = (await file.read()).decode("utf-8-sig", errors="ignore")
    reader = csv.DictReader(io.StringIO(content))
    added = 0
    for row in reader:
        name = (row.get("name") or row.get("Name") or "").strip()
        if not name:
            continue
        try:
            price = float(row.get("price") or row.get("Price") or 0)
        except Exception:
            price = 0
        doc = D(user, {
            "id": str(uuid.uuid4()),
            "name": name,
            "name_hi": (row.get("name_hi") or "").strip() or None,
            "name_ta": (row.get("name_ta") or "").strip() or None,
            "category": (row.get("category") or "Uncategorized").strip(),
            "price": price,
            "station": (row.get("station") or "main").strip(),
            "veg": (row.get("veg") or "true").lower() in ["true", "yes", "1", "veg"],
            "available": True,
        })
        await db.menu.insert_one(doc)
        added += 1
    return {"added": added}


@api.post("/onboarding/invite-staff")
async def invite_staff(body: dict, user: dict = Depends(current_user)):
    if user["role"] not in ["owner", "manager"]:
        raise HTTPException(403, "Owner or manager only")
    email = body.get("email", "").lower().strip()
    if not email:
        raise HTTPException(400, "email required")
    if await db.users.find_one({"email": email}):
        raise HTTPException(400, "user exists")
    doc = {
        "id": str(uuid.uuid4()),
        "email": email,
        "name": body.get("name", email.split("@")[0]),
        "role": body.get("role", "helper"),
        "outlet": user.get("outlet", ""),
        "lang": "en",
        "password": hash_pw(body.get("password", DEMO_PASSWORD)),
        "org_id": user["org_id"],
    }
    await db.users.insert_one(doc)
    doc.pop("_id", None); doc.pop("password", None)
    return doc


# =========================================================
# KDS station routing / expo
# =========================================================
@api.get("/kds/expo")
async def kds_expo(user: dict = Depends(current_user)):
    orders = await db.orders.find(
        {"status": {"$in": ["new", "preparing", "ready"]}}, {"_id": 0}
    ).sort("created_at", 1).to_list(200)
    stations = {}
    for o in orders:
        for it in o["items"]:
            st = it.get("station", "main")
            if st not in stations:
                stations[st] = []
            stations[st].append({
                "ticket_no": o["ticket_no"],
                "table": o["table"],
                "item": it,
                "created_at": o["created_at"],
                "status": o["status"],
                "source": o.get("source"),
            })
    return {"stations": stations, "orders": orders}


# =========================================================
# KOT print (HTML)
# =========================================================
@api.get("/orders/{order_id}/kot", response_class=HTMLResponse)
async def kot_html(order_id: str, auth: Optional[str] = Query(None)):
    if auth:
        try:
            jwt.decode(auth, JWT_SECRET, algorithms=["HS256"])
        except jwt.PyJWTError:
            raise HTTPException(401, "Invalid token")
    order = await db.orders.find_one({"id": order_id}, {"_id": 0})
    if not order:
        raise HTTPException(404, "Order not found")
    by_station = {}
    for it in order["items"]:
        st = it.get("station", "main")
        by_station.setdefault(st, []).append(it)

    kot_time = datetime.fromisoformat(order["created_at"]).strftime("%d %b %H:%M")
    station_blocks = ""
    for st, its in by_station.items():
        rows = "".join(
            f"<tr><td style='padding:4px 8px;font-weight:700;font-size:20px'>×{it['qty']}</td>"
            f"<td style='padding:4px 8px;font-size:18px'>{it['name']}</td></tr>"
            for it in its
        )
        station_blocks += f"""
        <div style='page-break-after: always; padding:16px; border-top:2px dashed #333; margin-top:8px'>
          <div style='text-align:center; font-weight:800; font-size:22px; text-transform:uppercase; letter-spacing:2px; margin-bottom:8px'>{st}</div>
          <table style='width:100%; border-collapse:collapse'>{rows}</table>
        </div>"""

    html = f"""<!doctype html><html><head><meta charset="utf-8"><title>KOT #{order['ticket_no']}</title>
<style>body {{font-family:'Courier New',monospace;max-width:400px;margin:0 auto;padding:12px}}
@media print {{ body {{margin:0}} }}</style></head>
<body>
<div style='text-align:center;border-bottom:2px solid #000;padding-bottom:8px'>
  <div style='font-size:14px;font-weight:600'>FeastCloud OS</div>
  <div style='font-size:28px;font-weight:800'>KOT #{order['ticket_no']}</div>
  <div style='font-size:14px'>Table: <b>{order['table']}</b> · {kot_time}</div>
  {f"<div style='font-size:12px;color:#666'>Source: {order.get('source','').upper()}</div>" if order.get('source') else ''}
</div>
{station_blocks}
<script>window.onload=()=>window.print();</script>
</body></html>"""
    return HTMLResponse(content=html)


# =========================================================
# Menu list for onboarding preview
# =========================================================
@api.delete("/menu/{item_id}")
async def delete_menu_item(item_id: str, user: dict = Depends(current_user)):
    if user["role"] not in ["owner", "manager"]:
        raise HTTPException(403, "Owner or manager only")
    await db.menu.delete_one(Q(user, {"id": item_id}))
    return {"ok": True}


# ---------------- Menu Management (CRUD + add-ons) ----------------
@api.post("/menu")
async def create_menu_item(body: dict, user: dict = Depends(current_user)):
    if user["role"] not in ["owner", "manager"]:
        raise HTTPException(403, "Owner/manager only")
    doc = D(user, {
        "id": str(uuid.uuid4()),
        "name": body.get("name", "New item").strip(),
        "name_hi": body.get("name_hi") or None,
        "category": body.get("category", "Uncategorized"),
        "price": float(body.get("price", 0)),
        "station": body.get("station", "main"),
        "veg": bool(body.get("veg", True)),
        "available": True,
        "modifiers": body.get("modifiers", []),
    })
    await db.menu.insert_one(doc)
    doc.pop("_id", None)
    return doc


@api.put("/menu/{item_id}")
async def edit_menu_item(item_id: str, body: dict, user: dict = Depends(current_user)):
    if user["role"] not in ["owner", "manager"]:
        raise HTTPException(403, "Owner/manager only")
    update = {k: v for k, v in body.items() if k in [
        "name", "name_hi", "name_ta", "category", "price", "station", "veg", "available", "modifiers"
    ]}
    if "price" in update:
        update["price"] = float(update["price"])
    await db.menu.update_one(Q(user, {"id": item_id}), {"$set": update})
    return await db.menu.find_one(Q(user, {"id": item_id}), {"_id": 0})


# ---------------- Tables (dine-in) ----------------
@api.get("/tables")
async def list_tables(user: dict = Depends(current_user)):
    tables = await db.tables.find(Q(user), {"_id": 0}).sort("label", 1).to_list(200)
    if not tables:
        for label, seats in [("T-1", 4), ("T-2", 4), ("T-3", 2), ("T-4", 6), ("T-5", 4), ("T-6", 2), ("T-7", 8), ("T-8", 4)]:
            await db.tables.insert_one(D(user, {"id": str(uuid.uuid4()), "label": label, "seats": seats}))
        tables = await db.tables.find(Q(user), {"_id": 0}).sort("label", 1).to_list(200)
    open_orders = await db.orders.find(Q(user, {"status": {"$in": ["new", "preparing", "ready", "served"]}}), {"_id": 0}).to_list(500)
    by_table = {o["table"]: o for o in open_orders}
    for t in tables:
        t["open_order"] = by_table.get(t["label"])
    return tables


@api.post("/tables")
async def add_table(body: dict, user: dict = Depends(current_user)):
    if user["role"] not in ["owner", "manager"]:
        raise HTTPException(403, "Owner/manager only")
    doc = D(user, {
        "id": str(uuid.uuid4()),
        "label": body.get("label", f"T-{await db.tables.count_documents(Q(user)) + 1}"),
        "seats": int(body.get("seats", 4)),
    })
    await db.tables.insert_one(doc)
    doc.pop("_id", None)
    return doc


# ---------------- Role Permissions ----------------
DEFAULT_ROLE_MODULES = {
    "owner":       ["dashboard", "task_feed", "pos", "kds", "inventory", "production", "procurement", "crm", "recipes", "attendance", "payroll", "organization", "settings", "menu_admin", "tables"],
    "manager":     ["dashboard", "task_feed", "pos", "kds", "inventory", "production", "procurement", "crm", "attendance", "payroll", "settings", "menu_admin", "tables"],
    "chef":        ["task_feed", "kds", "recipes", "inventory", "production"],
    "cashier":     ["task_feed", "pos", "kds", "crm", "tables"],
    "cleaner":     ["task_feed", "attendance"],
    "helper":      ["task_feed", "inventory", "attendance"],
    "storekeeper": ["task_feed", "inventory", "procurement", "attendance"],
}


@api.get("/settings/role-permissions")
async def get_role_perms(user: dict = Depends(current_user)):
    rec = await db.settings.find_one({"key": "role_permissions", "org_id": user["org_id"]}, {"_id": 0})
    if not rec:
        rec = {"key": "role_permissions", "org_id": user["org_id"], "modules": DEFAULT_ROLE_MODULES}
    return rec


@api.patch("/settings/role-permissions")
async def update_role_perms(body: dict, user: dict = Depends(current_user)):
    if user["role"] != "owner":
        raise HTTPException(403, "Owner only")
    modules = body.get("modules", DEFAULT_ROLE_MODULES)
    await db.settings.update_one(
        {"key": "role_permissions", "org_id": user["org_id"]},
        {"$set": {"key": "role_permissions", "org_id": user["org_id"], "modules": modules}},
        upsert=True,
    )
    return {"ok": True, "modules": modules}


# ---------------- Voice AI: route parsed action ----------------
async def _create_note_task(user: dict, summary: str):
    now = datetime.now(timezone.utc)
    doc = D(user, {
        "id": str(uuid.uuid4()),
        "title": summary or "Voice note",
        "role": user["role"],
        "priority": "medium",
        "status": "pending",
        "sla_mins": 60,
        "due_at": (now + timedelta(minutes=60)).isoformat(),
        "created_at": now.isoformat(),
    })
    await db.tasks.insert_one(doc)
    doc.pop("_id", None)
    return doc


@api.post("/voice/execute")
async def voice_execute(body: dict, user: dict = Depends(current_user)):
    """Route a parsed voice action to the correct operational module."""
    action = body.get("action") or {}
    action_type = action.get("action_type", "note")
    summary = action.get("summary") or body.get("transcript", "")
    item = action.get("item")
    qty = action.get("quantity")
    unit = action.get("unit")

    if action_type == "wastage" and item and qty is not None:
        inv = await db.inventory.find_one(Q(user, {"name": item}))
        cost = float(qty) * float((inv or {}).get("cost_per_unit", 0))
        if inv:
            await db.inventory.update_one(Q(user, {"id": inv["id"]}), {"$set": {"stock": max(0, float(inv["stock"]) - float(qty))}})
        doc = D(user, {
            "id": str(uuid.uuid4()), "item_name": item, "qty": float(qty),
            "unit": unit or (inv or {}).get("unit", ""),
            "reason": action.get("reason") or "voice", "cost": round(cost, 2),
            "logged_by": user["name"], "created_at": datetime.now(timezone.utc).isoformat(),
        })
        await db.wastage.insert_one(doc)
        doc.pop("_id", None)
        return {"routed_to": "wastage", "record": doc}

    if action_type == "grn" and item and qty is not None:
        inv = await db.inventory.find_one(Q(user, {"name": item}))
        if inv:
            await db.inventory.update_one(Q(user, {"id": inv["id"]}),
                {"$set": {"stock": float(inv["stock"]) + float(qty),
                          "last_updated": datetime.now(timezone.utc).isoformat()}})
        grn = D(user, {
            "id": str(uuid.uuid4()),
            "grn_no": f"GRN-VOICE-{uuid.uuid4().hex[:6].upper()}",
            "po_id": None, "po_no": "VOICE",
            "vendor_name": "Voice entry",
            "items": [{"name": item, "qty": float(qty), "unit": unit or ""}],
            "received_by": user["name"],
            "received_at": datetime.now(timezone.utc).isoformat(),
        })
        await db.grns.insert_one(grn)
        grn.pop("_id", None)
        return {"routed_to": "grn", "record": grn}

    if action_type == "stock_count" and item and qty is not None:
        inv = await db.inventory.find_one(Q(user, {"name": item}))
        if inv:
            await db.inventory.update_one(Q(user, {"id": inv["id"]}),
                {"$set": {"stock": float(qty), "last_updated": datetime.now(timezone.utc).isoformat()}})
            return {"routed_to": "inventory", "record": {"item": item, "new_stock": float(qty)}}

    if action_type == "86_item" and item:
        res = await db.menu.update_one(Q(user, {"name": item}), {"$set": {"available": False}})
        if res.matched_count:
            return {"routed_to": "menu", "record": {"item": item, "available": False}}

    if action_type == "task_complete":
        pending = await db.tasks.find(Q(user, {"status": {"$ne": "done"}}), {"_id": 0}).to_list(200)
        for t in pending:
            if t["title"].lower().split()[0] in (summary or "").lower():
                await db.tasks.update_one(Q(user, {"id": t["id"]}),
                    {"$set": {"status": "done", "completed_at": datetime.now(timezone.utc).isoformat()}})
                return {"routed_to": "task_complete", "record": t}

    # Fallback → task note
    return {"routed_to": "task", "record": await _create_note_task(user, summary)}


SEED_ORG = {
    "id": "org-feastcloud",
    "name": "FeastCloud Foods Pvt. Ltd.",
    "brands": [
        {"id": "brand-fc", "name": "FeastCloud"},
        {"id": "brand-express", "name": "FeastCloud Express"},
    ],
}
SEED_OUTLETS = [
    {"id": "outlet-blr", "name": "FeastCloud - Bengaluru", "brand_id": "brand-fc", "city": "Bengaluru", "type": "casual", "gst": "29ABCDE1234F1Z5"},
    {"id": "outlet-del", "name": "FeastCloud - Delhi",     "brand_id": "brand-fc", "city": "Delhi",     "type": "casual", "gst": "07ABCDE1234F1Z5"},
    {"id": "outlet-hyd", "name": "FeastCloud Express - Hyd", "brand_id": "brand-express", "city": "Hyderabad", "type": "qsr", "gst": "36ABCDE1234F1Z5"},
]


async def seed_org():
    if await db.organizations.count_documents({}) == 0:
        await db.organizations.insert_one({**SEED_ORG})
    if await db.outlets.count_documents({}) == 0:
        for o in SEED_OUTLETS:
            await db.outlets.insert_one({**o, "org_id": SEED_ORG["id"]})


@app.on_event("startup")
async def on_startup_org():
    await seed_org()


@api.get("/organization")
async def get_organization(user: dict = Depends(current_user)):
    org = await db.organizations.find_one({"id": user["org_id"]}, {"_id": 0})
    outlets = await db.outlets.find({"org_id": user["org_id"]}, {"_id": 0}).to_list(200)
    return {"organization": org, "outlets": outlets}


@api.post("/outlets")
async def create_outlet(body: dict, user: dict = Depends(current_user)):
    if user["role"] != "owner":
        raise HTTPException(403, "Owner only")
    doc = {
        "id": str(uuid.uuid4()),
        "name": body.get("name", "New Outlet"),
        "brand_id": body.get("brand_id", ""),
        "city": body.get("city", ""),
        "type": body.get("type", "casual"),
        "gst": body.get("gst", ""),
        "org_id": user["org_id"],
    }
    await db.outlets.insert_one(doc)
    doc.pop("_id", None)
    return doc


@api.get("/reports/cross-outlet")
async def cross_outlet_report(user: dict = Depends(current_user)):
    """Simulated per-outlet performance report."""
    outlets = await db.outlets.find({"org_id": user["org_id"]}, {"_id": 0}).to_list(50)
    orders = await db.orders.find(Q(user), {"_id": 0}).to_list(2000)
    total_rev = sum(o.get("total", 0) for o in orders) or 1
    total_ord = len(orders) or 1
    # Distribute across outlets with deterministic split (real system would tag by outlet)
    weights = [0.48, 0.34, 0.18][:len(outlets)]
    rows = []
    for w, o in zip(weights + [0] * (len(outlets) - len(weights)), outlets):
        rev = round(total_rev * w, 2)
        ords = int(total_ord * w)
        aov = round(rev / max(ords, 1), 2)
        rows.append({
            "outlet_id": o["id"], "outlet_name": o["name"], "city": o["city"],
            "type": o["type"], "revenue": rev, "orders": ords, "aov": aov,
        })
    return {"outlets": rows, "total_revenue": total_rev, "total_orders": total_ord}


# =========================================================
# Inventory Batches (batch/expiry tracking)
# =========================================================
@api.get("/inventory/{item_id}/batches")
async def list_batches(item_id: str, user: dict = Depends(current_user)):
    return await db.batches.find(Q(user, {"item_id": item_id}), {"_id": 0}).sort("expiry", 1).to_list(200)


@api.post("/inventory/{item_id}/batches")
async def add_batch(item_id: str, body: dict, user: dict = Depends(current_user)):
    item = await db.inventory.find_one(Q(user, {"id": item_id}))
    if not item:
        raise HTTPException(404, "Item not found")
    qty = float(body.get("qty", 0))
    doc = D(user, {
        "id": str(uuid.uuid4()),
        "item_id": item_id,
        "item_name": item["name"],
        "batch_no": body.get("batch_no") or f"B-{uuid.uuid4().hex[:6].upper()}",
        "qty": qty,
        "unit": item.get("unit", ""),
        "expiry": body.get("expiry", ""),
        "received_at": datetime.now(timezone.utc).isoformat(),
        "cost_per_unit": float(body.get("cost_per_unit", item.get("cost_per_unit", 0))),
    })
    await db.batches.insert_one(doc)
    await db.inventory.update_one(Q(user, {"id": item_id}), {"$set": {"stock": float(item["stock"]) + qty, "last_updated": doc["received_at"]}})
    doc.pop("_id", None)
    return doc


@api.get("/inventory/expiring")
async def expiring_batches(days: int = 7, user: dict = Depends(current_user)):
    cutoff = (datetime.now(timezone.utc) + timedelta(days=days)).date().isoformat()
    batches = await db.batches.find(Q(user, {"expiry": {"$lte": cutoff, "$ne": ""}}), {"_id": 0}).sort("expiry", 1).to_list(200)
    return batches


# =========================================================
# Production & Wastage
# =========================================================
@api.post("/production")
async def log_production(body: dict, user: dict = Depends(current_user)):
    """Log a production run against a recipe. Auto-consumes inventory."""
    recipe_id = body.get("recipe_id")
    yield_qty = float(body.get("yield_qty", 1))  # multiplier of the base recipe yield
    recipe = await db.recipes.find_one({"id": recipe_id})
    if not recipe:
        raise HTTPException(404, "Recipe not found")

    consumed = []
    theoretical_cost = 0
    for ing in recipe.get("ingredients", []):
        need = float(ing.get("qty", 0)) * yield_qty
        item = await db.inventory.find_one({"name": ing["name"]})
        if item:
            new_stock = max(0, float(item["stock"]) - need)
            await db.inventory.update_one({"id": item["id"]}, {"$set": {"stock": new_stock, "last_updated": datetime.now(timezone.utc).isoformat()}})
            theoretical_cost += need * float(item.get("cost_per_unit", 0))
            consumed.append({"name": ing["name"], "qty": need, "unit": ing.get("unit", "")})

    doc = {
        "id": str(uuid.uuid4()),
        "recipe_id": recipe_id,
        "recipe_name": recipe["name"],
        "yield_qty": yield_qty,
        "theoretical_cost": round(theoretical_cost, 2),
        "actual_cost": float(body.get("actual_cost", theoretical_cost)),
        "variance": round(float(body.get("actual_cost", theoretical_cost)) - theoretical_cost, 2),
        "consumed": consumed,
        "produced_by": user["name"],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.production_runs.insert_one(doc)
    doc.pop("_id", None)
    return doc


@api.get("/production")
async def list_production(user: dict = Depends(current_user)):
    return await db.production_runs.find({}, {"_id": 0}).sort("created_at", -1).to_list(200)


@api.post("/wastage")
async def log_wastage(body: dict, user: dict = Depends(current_user)):
    item_name = body.get("item_name", "")
    qty = float(body.get("qty", 0))
    reason = body.get("reason", "spoilage")
    item = await db.inventory.find_one({"name": item_name})
    cost = 0
    if item:
        cost = qty * float(item.get("cost_per_unit", 0))
        await db.inventory.update_one({"id": item["id"]}, {"$set": {"stock": max(0, float(item["stock"]) - qty)}})
    doc = {
        "id": str(uuid.uuid4()),
        "item_name": item_name,
        "qty": qty,
        "unit": (item or {}).get("unit", ""),
        "reason": reason,
        "cost": round(cost, 2),
        "logged_by": user["name"],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.wastage.insert_one(doc)
    doc.pop("_id", None)
    return doc


@api.get("/wastage")
async def list_wastage(user: dict = Depends(current_user)):
    return await db.wastage.find({}, {"_id": 0}).sort("created_at", -1).to_list(500)


@api.get("/variance/summary")
async def variance_summary(user: dict = Depends(current_user)):
    """Recipe variance summary: total theoretical vs actual cost."""
    runs = await db.production_runs.find({}, {"_id": 0}).to_list(1000)
    theoretical = sum(r["theoretical_cost"] for r in runs)
    actual = sum(r["actual_cost"] for r in runs)
    variance = round(actual - theoretical, 2)
    variance_pct = round((variance / theoretical * 100) if theoretical else 0, 2)
    wastage = await db.wastage.find({}, {"_id": 0}).to_list(1000)
    wastage_cost = sum(w["cost"] for w in wastage)
    return {
        "runs": len(runs),
        "theoretical_cost": round(theoretical, 2),
        "actual_cost": round(actual, 2),
        "variance": variance,
        "variance_pct": variance_pct,
        "wastage_events": len(wastage),
        "wastage_cost": round(wastage_cost, 2),
    }


# =========================================================
# Dead-Letter Queue for aggregator webhooks
# =========================================================
@api.get("/webhooks/dlq")
async def list_dlq(user: dict = Depends(current_user)):
    return await db.webhook_dlq.find({"resolved": False}, {"_id": 0}).sort("created_at", -1).to_list(200)


@api.post("/webhooks/dlq/{dlq_id}/redrive")
async def redrive_dlq(dlq_id: str, user: dict = Depends(current_user)):
    dlq = await db.webhook_dlq.find_one({"id": dlq_id})
    if not dlq:
        raise HTTPException(404, "DLQ entry not found")
    src = dlq["source"]
    payload = dlq["payload"]
    items = payload.get("items", [])
    total = float(payload.get("total", payload.get("order_total", sum(i.get("qty", i.get("quantity", 1)) * i.get("price", 0) for i in items))))
    external_id = payload.get("order_id", str(uuid.uuid4()))
    customer = payload.get("customer") if isinstance(payload.get("customer"), dict) else {
        "name": payload.get("customer_name", ""), "phone": payload.get("customer_phone", "")
    }
    norm_items = [
        {"item_id": i.get("item_id", ""), "name": i.get("name", ""),
         "qty": int(i.get("quantity", i.get("qty", 1))), "price": float(i.get("price", 0)),
         "station": i.get("station", "main")}
        for i in items
    ]
    order = await _create_aggregator_order(src, norm_items, total, external_id, customer)
    await db.webhook_dlq.update_one({"id": dlq_id}, {"$set": {"resolved": True, "resolved_order_id": order["id"], "resolved_at": datetime.now(timezone.utc).isoformat()}, "$inc": {"retries": 1}})
    return {"ok": True, "order": order}


# =========================================================
# AI Insights (Claude natural-language dashboard narrative)
# =========================================================
@api.get("/dashboard/insights")
async def dashboard_insights(user: dict = Depends(current_user)):
    from emergentintegrations.llm.chat import LlmChat, UserMessage

    summary = await dashboard_summary(user)
    variance = await variance_summary(user)
    wastage = await db.wastage.find({}, {"_id": 0}).sort("created_at", -1).to_list(20)
    inv = await db.inventory.find({}, {"_id": 0}).to_list(500)
    low_stock = [i for i in inv if i["stock"] <= i["reorder_level"]]

    ctx = {
        "revenue_today": summary["revenue_today"],
        "orders_today": summary["orders_today"],
        "tasks_done_ratio": f"{summary['tasks_done']}/{summary['tasks_total']}",
        "low_stock_items": [i["name"] for i in low_stock[:8]],
        "food_cost_variance_pct": variance["variance_pct"],
        "wastage_cost_last_period": variance["wastage_cost"],
        "recent_wastage": [{"item": w["item_name"], "qty": w["qty"], "reason": w["reason"]} for w in wastage[:5]],
        "trend": summary.get("trend", []),
    }

    system = (
        "You are the operations analyst for a chain of Indian restaurants (FeastCloud). "
        "Given metrics JSON, produce 3-4 crisp, actionable insights for the owner. "
        "Rules: Use short paragraphs. Rupees not $. Mention specific item names, numbers, and % where possible. "
        "Explain WHY, not just WHAT. Suggest ONE next action. Do not hedge. No emojis. "
        "Return plain markdown text only, no JSON."
    )

    chat = LlmChat(
        api_key=EMERGENT_LLM_KEY,
        session_id=f"insights-{user['id']}",
        system_message=system,
    ).with_model("anthropic", "claude-sonnet-4-6")

    prompt = f"Restaurant metrics:\n```json\n{json.dumps(ctx, indent=2)}\n```\n\nGenerate the daily brief for the owner."

    result = ""
    try:
        async for ev in chat.stream_message(UserMessage(text=prompt)):
            content = getattr(ev, "content", None)
            if content:
                result += content
    except Exception as e:
        logger.error(f"Insights LLM error: {e}")
        result = "Unable to generate insights right now. Please retry."

    return {"insights": result.strip(), "context": ctx}


app.include_router(api)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("shutdown")
async def shutdown():
    client.close()
