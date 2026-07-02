"""
Staff-First AI Multilingual Restaurant Operating System - Backend
"""
from fastapi import FastAPI, APIRouter, HTTPException, Depends, UploadFile, File, Form
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import io
import json
import logging
import uuid
import jwt
import bcrypt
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
    outlet: str = "Spice Route - Bandra"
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
    return user


# =========================================================
# Seed data
# =========================================================
DEMO_PASSWORD = "demo1234"

SEED_USERS = [
    {"email": "owner@spiceroute.in", "name": "Priya Menon", "role": "owner"},
    {"email": "manager@spiceroute.in", "name": "Ravi Kumar", "role": "manager"},
    {"email": "chef@spiceroute.in", "name": "Chef Arjun", "role": "chef"},
    {"email": "cashier@spiceroute.in", "name": "Sunita Rao", "role": "cashier"},
    {"email": "cleaner@spiceroute.in", "name": "Ramesh S.", "role": "cleaner"},
    {"email": "helper@spiceroute.in", "name": "Deepak K.", "role": "helper"},
    {"email": "store@spiceroute.in", "name": "Meena Iyer", "role": "storekeeper"},
]

SEED_TASKS = [
    {"title": "Open wash area & check sanitizer", "title_hi": "वॉश एरिया खोलें और सैनिटाइज़र जांचें", "title_ta": "கழுவும் பகுதியைத் திற", "role": "cleaner", "priority": "high"},
    {"title": "Mop dining floor before 11:00", "title_hi": "11:00 से पहले डाइनिंग फ्लोर पोंछें", "role": "cleaner", "priority": "medium"},
    {"title": "Prep 12 kg onions for lunch service", "title_hi": "लंच सर्विस के लिए 12 किलो प्याज तैयार करें", "role": "helper", "priority": "high", "station": "prep"},
    {"title": "Collect 2 crates milk from cold store", "title_hi": "कोल्ड स्टोर से 2 क्रेट दूध लें", "role": "helper", "priority": "medium"},
    {"title": "Approve batch yield variance - Biryani", "title_hi": "बिरयानी बैच यील्ड विचरण स्वीकृत करें", "role": "chef", "priority": "high", "station": "hot"},
    {"title": "Update tomorrow's specials board", "role": "chef", "priority": "low"},
    {"title": "86 Paneer Tikka at counter", "title_hi": "काउंटर पर पनीर टिक्का 86", "role": "cashier", "priority": "high"},
    {"title": "Reconcile morning cash drawer", "role": "cashier", "priority": "medium"},
    {"title": "Confirm milk low-stock count", "title_hi": "दूध लो-स्टॉक काउंट पुष्टि करें", "role": "storekeeper", "priority": "high"},
    {"title": "GRN for tomato delivery (18 kg)", "role": "storekeeper", "priority": "medium"},
    {"title": "Review outlet P&L (weekly)", "role": "manager", "priority": "medium"},
    {"title": "Approve overtime for 3 staff", "role": "manager", "priority": "high"},
    {"title": "Check dashboard - food cost this week", "role": "owner", "priority": "low"},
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
            doc = {**u, "id": str(uuid.uuid4()), "password": pw, "outlet": "Spice Route - Bandra", "lang": "en"}
            await db.users.insert_one(doc)
        logger.info("Seeded users")

    if await db.tasks.count_documents({}) == 0:
        now = datetime.now(timezone.utc).isoformat()
        for t in SEED_TASKS:
            await db.tasks.insert_one({**t, "id": str(uuid.uuid4()), "status": "pending", "created_at": now})
        logger.info("Seeded tasks")

    if await db.menu.count_documents({}) == 0:
        for m in SEED_MENU:
            await db.menu.insert_one({**m, "id": str(uuid.uuid4()), "available": True})
        logger.info("Seeded menu")

    if await db.inventory.count_documents({}) == 0:
        now = datetime.now(timezone.utc).isoformat()
        for i in SEED_INVENTORY:
            await db.inventory.insert_one({**i, "id": str(uuid.uuid4()), "last_updated": now})
        logger.info("Seeded inventory")

    if await db.recipes.count_documents({}) == 0:
        for r in SEED_RECIPES:
            await db.recipes.insert_one({**r, "id": str(uuid.uuid4())})
        logger.info("Seeded recipes")


@app.on_event("startup")
async def on_startup():
    await seed_db()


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
    users = await db.users.find({}, {"_id": 0, "password": 0}).to_list(100)
    return {"accounts": users, "password": DEMO_PASSWORD}


# ---------------- Tasks ----------------
@api.get("/tasks")
async def list_tasks(user: dict = Depends(current_user)):
    q = {} if user["role"] in ["owner", "manager"] else {"role": user["role"]}
    tasks = await db.tasks.find(q, {"_id": 0}).to_list(200)
    tasks.sort(key=lambda t: ({"high": 0, "medium": 1, "low": 2}.get(t.get("priority", "medium"), 1), t.get("status") == "done"))
    return tasks


@api.post("/tasks")
async def create_task(body: dict, user: dict = Depends(current_user)):
    task = {
        "id": str(uuid.uuid4()),
        "title": body.get("title", "Untitled"),
        "role": body.get("role", user["role"]),
        "priority": body.get("priority", "medium"),
        "status": "pending",
        "station": body.get("station"),
        "note": body.get("note"),
        "voice_note": body.get("voice_note"),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.tasks.insert_one(task)
    task.pop("_id", None)
    return task


@api.patch("/tasks/{task_id}")
async def update_task(task_id: str, body: dict, user: dict = Depends(current_user)):
    update = {k: v for k, v in body.items() if k in ["status", "note", "voice_note", "priority"]}
    if update.get("status") == "done":
        update["completed_at"] = datetime.now(timezone.utc).isoformat()
    await db.tasks.update_one({"id": task_id}, {"$set": update})
    task = await db.tasks.find_one({"id": task_id}, {"_id": 0})
    return task


# ---------------- Menu ----------------
@api.get("/menu")
async def get_menu(user: dict = Depends(current_user)):
    items = await db.menu.find({}, {"_id": 0}).to_list(500)
    return items


@api.patch("/menu/{item_id}")
async def toggle_menu_item(item_id: str, body: dict, user: dict = Depends(current_user)):
    await db.menu.update_one({"id": item_id}, {"$set": {"available": bool(body.get("available", True))}})
    return await db.menu.find_one({"id": item_id}, {"_id": 0})


# ---------------- Orders / KDS ----------------
@api.post("/orders")
async def create_order(body: OrderCreate, user: dict = Depends(current_user)):
    total = sum(i.qty * i.price for i in body.items)
    count = await db.orders.count_documents({})
    order = {
        "id": str(uuid.uuid4()),
        "ticket_no": 1000 + count + 1,
        "table": body.table,
        "items": [i.model_dump() for i in body.items],
        "total": total,
        "status": "new",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "cashier": user["name"],
    }
    await db.orders.insert_one(order)
    order.pop("_id", None)
    return order


@api.get("/orders")
async def list_orders(status: Optional[str] = None, user: dict = Depends(current_user)):
    q = {"status": status} if status else {}
    orders = await db.orders.find(q, {"_id": 0}).sort("created_at", -1).to_list(200)
    return orders


@api.get("/kds")
async def kds_view(user: dict = Depends(current_user)):
    orders = await db.orders.find({"status": {"$in": ["new", "preparing"]}}, {"_id": 0}).sort("created_at", 1).to_list(100)
    return orders


@api.patch("/orders/{order_id}/status")
async def update_order_status(order_id: str, body: dict, user: dict = Depends(current_user)):
    new_status = body.get("status")
    update = {"status": new_status}
    if new_status == "ready":
        update["ready_at"] = datetime.now(timezone.utc).isoformat()
    await db.orders.update_one({"id": order_id}, {"$set": update})
    return await db.orders.find_one({"id": order_id}, {"_id": 0})


# ---------------- Inventory ----------------
@api.get("/inventory")
async def list_inventory(user: dict = Depends(current_user)):
    items = await db.inventory.find({}, {"_id": 0}).to_list(500)
    items.sort(key=lambda x: x["stock"] <= x["reorder_level"], reverse=True)
    return items


@api.patch("/inventory/{item_id}")
async def adjust_inventory(item_id: str, body: dict, user: dict = Depends(current_user)):
    update = {"last_updated": datetime.now(timezone.utc).isoformat()}
    if "stock" in body:
        update["stock"] = float(body["stock"])
    if "delta" in body:
        item = await db.inventory.find_one({"id": item_id})
        if item:
            update["stock"] = max(0, float(item["stock"]) + float(body["delta"]))
    await db.inventory.update_one({"id": item_id}, {"$set": update})
    return await db.inventory.find_one({"id": item_id}, {"_id": 0})


# ---------------- Recipes ----------------
@api.get("/recipes")
async def list_recipes(user: dict = Depends(current_user)):
    return await db.recipes.find({}, {"_id": 0}).to_list(500)


# ---------------- Attendance ----------------
@api.post("/attendance/check-in")
async def check_in(user: dict = Depends(current_user)):
    existing = await db.attendance.find_one({"user_id": user["id"], "check_out": None})
    if existing:
        raise HTTPException(status_code=400, detail="Already checked in")
    doc = {
        "id": str(uuid.uuid4()),
        "user_id": user["id"],
        "user_name": user["name"],
        "role": user["role"],
        "check_in": datetime.now(timezone.utc).isoformat(),
        "check_out": None,
        "hours": None,
    }
    await db.attendance.insert_one(doc)
    doc.pop("_id", None)
    return doc


@api.post("/attendance/check-out")
async def check_out(user: dict = Depends(current_user)):
    existing = await db.attendance.find_one({"user_id": user["id"], "check_out": None})
    if not existing:
        raise HTTPException(status_code=400, detail="Not checked in")
    ci = datetime.fromisoformat(existing["check_in"])
    co = datetime.now(timezone.utc)
    hours = round((co - ci).total_seconds() / 3600, 2)
    await db.attendance.update_one(
        {"id": existing["id"]},
        {"$set": {"check_out": co.isoformat(), "hours": hours}},
    )
    return await db.attendance.find_one({"id": existing["id"]}, {"_id": 0})


@api.get("/attendance")
async def list_attendance(user: dict = Depends(current_user)):
    q = {} if user["role"] in ["owner", "manager"] else {"user_id": user["id"]}
    records = await db.attendance.find(q, {"_id": 0}).sort("check_in", -1).to_list(200)
    return records


# ---------------- Dashboard ----------------
@api.get("/dashboard/summary")
async def dashboard_summary(user: dict = Depends(current_user)):
    orders = await db.orders.find({}, {"_id": 0}).to_list(1000)
    tasks_total = await db.tasks.count_documents({})
    tasks_done = await db.tasks.count_documents({"status": "done"})
    inv = await db.inventory.find({}, {"_id": 0}).to_list(500)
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
