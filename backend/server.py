"""Spedition Tycoon - FastAPI backend server."""
from dotenv import load_dotenv
from pathlib import Path

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

import os
import re
import logging
import asyncio
from datetime import datetime, timezone

from fastapi import FastAPI, APIRouter, HTTPException, Request, Response, Depends
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, Field
from bson import ObjectId

from auth import (
    hash_password,
    verify_password,
    create_access_token,
    set_auth_cookie,
    clear_auth_cookie,
    get_current_user as _get_current_user,
    check_brute_force,
    register_failed_attempt,
    clear_failed_attempts,
)
from game_data import COUNTRIES, TRUCK_TYPES, CARGO_TYPES, GAME_CONFIG as G, all_cities
from game_logic import (
    new_player_state,
    new_truck,
    starter_driver,
    generate_orders,
    generate_driver_applicants,
    start_trip,
    complete_trip,
    is_trip_complete,
    trip_progress,
    upgrade_cost,
    compute_truck_speed,
    compute_truck_capacity,
    player_to_public,
    now_ts,
    now_iso,
    haversine,
    city_coords,
    city_country,
    CITIES,
)
from game_extensions import (
    get_or_rotate_world_phase,
    phase_effects,
    phase_public,
    ensure_extension_fields,
    tick_manager_bank,
    collect_managers,
    hire_manager,
    hire_manager_price,
    MANAGER_CONFIG,
    partner_public,
    sign_partner_contract,
    upgrade_partner,
    apply_partner_delivery,
    generate_partner_orders,
    maybe_incident,
    PARTNERS,
    PARTNER_STAGES,
    WORLD_PHASES,
)

logger = logging.getLogger("spedition")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s - %(message)s")

# Mongo
mongo_url = os.environ["MONGO_URL"]
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ["DB_NAME"]]

app = FastAPI(title="Spedition Tycoon API")
api = APIRouter(prefix="/api")


# --------------------- Dependency ---------------------
async def get_current_user(request: Request) -> dict:
    return await _get_current_user(request, db)


async def get_player(user_id: str) -> dict:
    p = await db.players.find_one({"user_id": user_id})
    if not p:
        raise HTTPException(404, detail="Spielstand nicht gefunden")
    return p


async def save_player(player: dict):
    _id = player.get("_id")
    doc = {k: v for k, v in player.items() if k != "_id"}
    if _id:
        await db.players.update_one({"_id": _id}, {"$set": doc})
    else:
        await db.players.insert_one(doc)


# --------------------- Auth Models ---------------------
class RegisterIn(BaseModel):
    username: str = Field(..., min_length=3, max_length=24)
    password: str = Field(..., min_length=6, max_length=100)
    company_name: str = Field(..., min_length=2, max_length=40)
    honeypot: str = ""


class LoginIn(BaseModel):
    username: str
    password: str
    honeypot: str = ""


# --------------------- Auth Endpoints ---------------------
@api.post("/auth/register")
async def register(payload: RegisterIn, request: Request, response: Response):
    if payload.honeypot:
        raise HTTPException(400, detail="Ungültige Anfrage")
    uname = payload.username.strip().lower()
    if not re.match(r"^[a-z0-9_.-]{3,24}$", uname):
        raise HTTPException(400, detail="Benutzername darf nur Kleinbuchstaben, Ziffern und ._- enthalten (3-24 Zeichen)")
    existing = await db.users.find_one({"username": uname})
    if existing:
        raise HTTPException(400, detail="Benutzername ist bereits vergeben")
    user_doc = {
        "username": uname,
        "password_hash": hash_password(payload.password),
        "role": "user",
        "created_at": datetime.now(timezone.utc),
    }
    result = await db.users.insert_one(user_doc)
    user_id = str(result.inserted_id)
    # Create player state
    player = new_player_state(user_id, uname, payload.company_name.strip())
    await db.players.insert_one(player)
    # Set token
    token = create_access_token(user_id, uname)
    set_auth_cookie(response, token)
    return {
        "id": user_id,
        "username": uname,
        "company_name": payload.company_name.strip(),
        "role": "user",
    }


def _client_ip(request: Request) -> str:
    """Extract the real client IP even behind Kubernetes ingress.
    Falls back to the peer host and lastly 'unknown'."""
    fwd = request.headers.get("x-forwarded-for", "")
    if fwd:
        return fwd.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


@api.post("/auth/login")
async def login(payload: LoginIn, request: Request, response: Response):
    if payload.honeypot:
        raise HTTPException(400, detail="Ungültige Anfrage")
    uname = payload.username.strip().lower()
    ip = _client_ip(request)
    # Key by username only - IP is unreliable behind K8s ingress and the intent
    # is to protect the account, not to lock out per-IP.
    await check_brute_force(db, "any", uname)
    user = await db.users.find_one({"username": uname})
    if not user or not verify_password(payload.password, user["password_hash"]):
        await register_failed_attempt(db, "any", uname)
        raise HTTPException(401, detail="Benutzername oder Passwort falsch")
    await clear_failed_attempts(db, "any", uname)
    user_id = str(user["_id"])
    token = create_access_token(user_id, uname)
    set_auth_cookie(response, token)
    player = await db.players.find_one({"user_id": user_id})
    return {
        "id": user_id,
        "username": uname,
        "company_name": player.get("company_name") if player else uname,
        "role": user.get("role", "user"),
    }


@api.post("/auth/logout")
async def logout(response: Response, user: dict = Depends(get_current_user)):
    clear_auth_cookie(response)
    return {"ok": True}


@api.get("/auth/me")
async def me(user: dict = Depends(get_current_user)):
    player = await db.players.find_one({"user_id": user["id"]})
    return {
        "id": user["id"],
        "username": user["username"],
        "company_name": player.get("company_name") if player else user["username"],
        "role": user.get("role", "user"),
    }


# --------------------- Game constants ---------------------
@api.get("/game/constants")
async def get_constants():
    return {
        "countries": COUNTRIES,
        "truck_types": TRUCK_TYPES,
        "cargo_types": CARGO_TYPES,
        "config": G,
        "partners": PARTNERS,
        "partner_stages": PARTNER_STAGES,
        "world_phases": WORLD_PHASES,
        "manager_config": MANAGER_CONFIG,
    }


# --------------------- Game state ---------------------
async def _process_completed_trips(player: dict) -> list[dict]:
    """Auto-complete any trips that finished silently is disabled - we require explicit collect."""
    return []


async def _refresh_orders_if_needed(player: dict, world_effects: dict, force: bool = False):
    count = await db.orders.count_documents({"user_id": player["user_id"], "consumed": False, "partner_id": None})
    if count < 6 or force:
        # Remove expired non-partner orders
        now = now_ts()
        await db.orders.delete_many({"user_id": player["user_id"], "consumed": False, "expires_at": {"$lt": now}, "partner_id": None})
        remaining = await db.orders.count_documents({"user_id": player["user_id"], "consumed": False, "partner_id": None})
        needed = G["max_open_orders"] - remaining
        if needed > 0:
            new = generate_orders(player, needed, world_effects=world_effects)
            for o in new:
                o["user_id"] = player["user_id"]
                o["consumed"] = False
                o["partner_id"] = None
            if new:
                await db.orders.insert_many(new)


async def _sync_partner_orders(player: dict, world_effects: dict):
    """Ensure exactly the right partner orders exist for each active contract."""
    partners = player.get("partners", {}) or {}
    active_partner_ids = [pid for pid, ps in partners.items() if ps.get("active")]
    # Delete partner orders whose contract is no longer active
    await db.orders.delete_many({
        "user_id": player["user_id"],
        "consumed": False,
        "partner_id": {"$nin": active_partner_ids + [None]},
    })
    # Remove expired partner orders
    now = now_ts()
    await db.orders.delete_many({
        "user_id": player["user_id"],
        "consumed": False,
        "partner_id": {"$ne": None},
        "expires_at": {"$lt": now},
    })
    # Refill each active partner up to 2 open orders
    for pid in active_partner_ids:
        count = await db.orders.count_documents({
            "user_id": player["user_id"],
            "consumed": False,
            "partner_id": pid,
        })
        if count < 2:
            # generate top-up
            player_copy = {**player, "partners": {pid: partners[pid]}}
            new_orders = generate_partner_orders(player_copy, world_effects)
            new_orders = new_orders[: (2 - count)]
            for o in new_orders:
                o["user_id"] = player["user_id"]
            if new_orders:
                await db.orders.insert_many(new_orders)


@api.get("/game/state")
async def game_state(user: dict = Depends(get_current_user)):
    player = await get_player(user["id"])
    changed = ensure_extension_fields(player)
    # World phase
    phase_doc = await get_or_rotate_world_phase(db)
    effects = phase_effects(phase_doc)
    # Manager tick
    tours_added = tick_manager_bank(player, effects)
    if tours_added > 0:
        changed = True
    # Driver market refresh
    if now_ts() - player.get("last_market_refresh", 0) > 300:
        applicants = generate_driver_applicants(G["driver_market_size"])
        player["driver_market"] = applicants
        player["last_market_refresh"] = now_ts()
        changed = True
    if changed:
        await save_player(player)
    await _refresh_orders_if_needed(player, effects)
    await _sync_partner_orders(player, effects)
    orders_docs = await db.orders.find({"user_id": user["id"], "consumed": False}).to_list(60)
    for o in orders_docs:
        o.pop("_id", None)
    return {
        "player": player_to_public(player),
        "orders": orders_docs,
        "driver_market": player.get("driver_market", []),
        "world_phase": phase_public(phase_doc),
        "partners": partner_public(player),
        "server_time": now_ts(),
    }


# --------------------- Orders ---------------------
@api.post("/orders/{order_id}/accept")
async def accept_order(order_id: str, body: dict, user: dict = Depends(get_current_user)):
    truck_id = body.get("truck_id")
    if not truck_id:
        raise HTTPException(400, detail="truck_id fehlt")
    player = await get_player(user["id"])
    ensure_extension_fields(player)
    order = await db.orders.find_one({"id": order_id, "user_id": user["id"], "consumed": False})
    if not order:
        raise HTTPException(404, detail="Auftrag nicht mehr verfügbar")
    truck = next((t for t in player["trucks"] if t["id"] == truck_id), None)
    if not truck:
        raise HTTPException(404, detail="LKW nicht gefunden")
    if truck.get("trip"):
        raise HTTPException(400, detail="LKW ist bereits unterwegs")
    if not truck.get("driver"):
        raise HTTPException(400, detail="LKW hat keinen Fahrer")
    if not truck["driver"].get("licensed", True):
        raise HTTPException(400, detail="Fahrer hat keinen Führerschein - bitte ersetzen")
    if truck["cargo_type"] != order["cargo_type"]:
        raise HTTPException(400, detail="LKW-Typ passt nicht zur Frachtart")
    if truck["condition"] < 15:
        raise HTTPException(400, detail="LKW zu beschädigt - bitte reparieren")
    # Apply world effects on trip
    phase_doc = await get_or_rotate_world_phase(db)
    effects = phase_effects(phase_doc)
    start_trip(player, truck, order, world_effects=effects)
    await db.orders.update_one({"id": order_id, "user_id": user["id"]}, {"$set": {"consumed": True}})
    await save_player(player)
    return {"ok": True, "trip": truck["trip"]}


@api.post("/orders/refresh")
async def refresh_orders(user: dict = Depends(get_current_user)):
    player = await get_player(user["id"])
    ensure_extension_fields(player)
    phase_doc = await get_or_rotate_world_phase(db)
    effects = phase_effects(phase_doc)
    await db.orders.delete_many({"user_id": user["id"], "consumed": False, "partner_id": None})
    await _refresh_orders_if_needed(player, effects, force=True)
    return {"ok": True}


# --------------------- Trucks: collect, buy, upgrade, repair, sell ---------------------
@api.post("/trucks/{truck_id}/collect")
async def collect_trip(truck_id: str, user: dict = Depends(get_current_user)):
    player = await get_player(user["id"])
    ensure_extension_fields(player)
    truck = next((t for t in player["trucks"] if t["id"] == truck_id), None)
    if not truck:
        raise HTTPException(404, detail="LKW nicht gefunden")
    if not truck.get("trip"):
        raise HTTPException(400, detail="Kein aktiver Trip")
    if not is_trip_complete(truck["trip"]):
        raise HTTPException(400, detail="Trip noch nicht abgeschlossen")
    phase_doc = await get_or_rotate_world_phase(db)
    effects = phase_effects(phase_doc)
    summary = complete_trip(
        player, truck,
        world_effects=effects,
        on_partner_delivery=apply_partner_delivery,
        on_incident_roll=maybe_incident,
    )
    await save_player(player)
    return {"ok": True, "summary": summary}


@api.post("/trucks/{truck_id}/skip")
async def skip_trip(truck_id: str, user: dict = Depends(get_current_user)):
    player = await get_player(user["id"])
    ensure_extension_fields(player)
    if player["gold"] < 10:
        raise HTTPException(400, detail="Nicht genug Gold (10 benötigt)")
    truck = next((t for t in player["trucks"] if t["id"] == truck_id), None)
    if not truck or not truck.get("trip"):
        raise HTTPException(400, detail="Kein aktiver Trip")
    player["gold"] -= 10
    # force finish
    truck["trip"]["started_at"] = now_ts() - truck["trip"]["duration_sec"]
    phase_doc = await get_or_rotate_world_phase(db)
    effects = phase_effects(phase_doc)
    summary = complete_trip(
        player, truck,
        world_effects=effects,
        on_partner_delivery=apply_partner_delivery,
        on_incident_roll=maybe_incident,
    )
    await save_player(player)
    return {"ok": True, "summary": summary}


class BuyTruckIn(BaseModel):
    type: str


@api.post("/trucks/buy")
async def buy_truck(payload: BuyTruckIn, user: dict = Depends(get_current_user)):
    player = await get_player(user["id"])
    if payload.type not in TRUCK_TYPES:
        raise HTTPException(400, detail="Ungültiger LKW-Typ")
    tt = TRUCK_TYPES[payload.type]
    if player["level"] < tt["unlock_level"]:
        raise HTTPException(400, detail=f"Level {tt['unlock_level']} benötigt")
    if len(player["trucks"]) >= G["max_trucks"]:
        raise HTTPException(400, detail=f"Maximale Flottengröße erreicht ({G['max_trucks']})")
    if player["balance"] < tt["base_price"]:
        raise HTTPException(400, detail="Nicht genug Guthaben")
    player["balance"] -= tt["base_price"]
    player["trucks"].append(new_truck(payload.type, assigned_driver=None))
    await save_player(player)
    return {"ok": True}


class UpgradeIn(BaseModel):
    kind: str  # "speed" | "capacity"


@api.post("/trucks/{truck_id}/upgrade")
async def upgrade_truck(truck_id: str, payload: UpgradeIn, user: dict = Depends(get_current_user)):
    player = await get_player(user["id"])
    truck = next((t for t in player["trucks"] if t["id"] == truck_id), None)
    if not truck:
        raise HTTPException(404, detail="LKW nicht gefunden")
    if truck.get("trip"):
        raise HTTPException(400, detail="Nicht während einer Fahrt")
    if payload.kind not in ("speed", "capacity"):
        raise HTTPException(400, detail="kind muss speed oder capacity sein")
    field = f"{payload.kind}_upgrade"
    if truck[field] >= G["upgrade_max_stage"]:
        raise HTTPException(400, detail="Maximalstufe erreicht")
    cost = upgrade_cost(truck, payload.kind)
    if player["balance"] < cost:
        raise HTTPException(400, detail="Nicht genug Guthaben")
    player["balance"] -= cost
    truck[field] += 1
    await save_player(player)
    return {"ok": True, "new_stage": truck[field]}


@api.post("/trucks/{truck_id}/repair")
async def repair_truck(truck_id: str, user: dict = Depends(get_current_user)):
    player = await get_player(user["id"])
    truck = next((t for t in player["trucks"] if t["id"] == truck_id), None)
    if not truck:
        raise HTTPException(404, detail="LKW nicht gefunden")
    if truck.get("trip"):
        raise HTTPException(400, detail="Nicht während einer Fahrt")
    missing = 100.0 - truck["condition"]
    cost = int(missing * G["repair_cost_per_percent"])
    if cost <= 0:
        return {"ok": True, "cost": 0}
    if player["balance"] < cost:
        raise HTTPException(400, detail="Nicht genug Guthaben")
    player["balance"] -= cost
    truck["condition"] = 100.0
    await save_player(player)
    return {"ok": True, "cost": cost}


@api.post("/trucks/{truck_id}/sell")
async def sell_truck(truck_id: str, user: dict = Depends(get_current_user)):
    player = await get_player(user["id"])
    if len(player["trucks"]) <= 1:
        raise HTTPException(400, detail="Der letzte LKW kann nicht verkauft werden")
    truck = next((t for t in player["trucks"] if t["id"] == truck_id), None)
    if not truck:
        raise HTTPException(404, detail="LKW nicht gefunden")
    if truck.get("trip"):
        raise HTTPException(400, detail="Nicht während einer Fahrt")
    tt = TRUCK_TYPES[truck["type"]]
    refund = int(tt["base_price"] * G["sell_truck_ratio"])
    player["balance"] += refund
    player["trucks"] = [t for t in player["trucks"] if t["id"] != truck_id]
    await save_player(player)
    return {"ok": True, "refund": refund}


class AssignDriverIn(BaseModel):
    driver_id: str  # driver's id (from driver market or existing)


@api.post("/trucks/{truck_id}/assign-driver")
async def assign_driver(truck_id: str, payload: AssignDriverIn, user: dict = Depends(get_current_user)):
    player = await get_player(user["id"])
    truck = next((t for t in player["trucks"] if t["id"] == truck_id), None)
    if not truck:
        raise HTTPException(404, detail="LKW nicht gefunden")
    if truck.get("trip"):
        raise HTTPException(400, detail="Nicht während einer Fahrt")
    # Try find driver among applicants (needs hiring) or existing
    applicants = player.get("driver_market", [])
    d = next((a for a in applicants if a["id"] == payload.driver_id), None)
    if d:
        # hire from market
        hire_fee = d["wage"] * 40
        if player["balance"] < hire_fee:
            raise HTTPException(400, detail=f"Handgeld {hire_fee} € nicht gedeckt")
        player["balance"] -= hire_fee
        driver = {
            "id": d["id"],
            "name": d["name"],
            "license_class": d["license_class"],
            "experience": d["experience"],
            "style": d["style"],
            "wage": d["wage"],
            "deliveries_since_raise": 0,
            "punkte": 0,
            "licensed": True,
            "hired_at": now_iso(),
        }
        # remove from market
        player["driver_market"] = [a for a in applicants if a["id"] != payload.driver_id]
        # if truck already has driver, that driver goes to bench (removed for MVP)
        truck["driver"] = driver
        await save_player(player)
        return {"ok": True, "hired": True, "hire_fee": hire_fee}
    raise HTTPException(404, detail="Fahrer nicht im Bewerbermarkt")


@api.post("/drivers/refresh-market")
async def refresh_driver_market(user: dict = Depends(get_current_user)):
    player = await get_player(user["id"])
    player["driver_market"] = generate_driver_applicants(G["driver_market_size"])
    player["last_market_refresh"] = now_ts()
    await save_player(player)
    return {"ok": True}


# --------------------- Managers ---------------------
@api.post("/managers/hire")
async def hire_manager_endpoint(user: dict = Depends(get_current_user)):
    player = await get_player(user["id"])
    ensure_extension_fields(player)
    result = hire_manager(player)
    if not result.get("ok"):
        raise HTTPException(400, detail=result.get("reason", "Fehler"))
    await save_player(player)
    return result


@api.post("/managers/collect")
async def collect_managers_endpoint(user: dict = Depends(get_current_user)):
    player = await get_player(user["id"])
    ensure_extension_fields(player)
    # Ensure any accrued time is ticked before collect
    phase_doc = await get_or_rotate_world_phase(db)
    tick_manager_bank(player, phase_effects(phase_doc))
    result = collect_managers(player)
    await save_player(player)
    return {"ok": True, **result}


# --------------------- Partners ---------------------
class PartnerIn(BaseModel):
    partner_id: str


@api.post("/partners/sign")
async def sign_partner(payload: PartnerIn, user: dict = Depends(get_current_user)):
    player = await get_player(user["id"])
    ensure_extension_fields(player)
    res = sign_partner_contract(player, payload.partner_id)
    if not res.get("ok"):
        raise HTTPException(400, detail=res.get("reason", "Fehler"))
    # Immediately populate partner orders
    phase_doc = await get_or_rotate_world_phase(db)
    effects = phase_effects(phase_doc)
    await save_player(player)
    await _sync_partner_orders(player, effects)
    return res


@api.post("/partners/upgrade")
async def upgrade_partner_endpoint(payload: PartnerIn, user: dict = Depends(get_current_user)):
    player = await get_player(user["id"])
    ensure_extension_fields(player)
    res = upgrade_partner(player, payload.partner_id)
    if not res.get("ok"):
        raise HTTPException(400, detail=res.get("reason", "Fehler"))
    await save_player(player)
    return res


# --------------------- Countries / cities ---------------------
class UnlockCountryIn(BaseModel):
    code: str


@api.post("/world/unlock-country")
async def unlock_country(payload: UnlockCountryIn, user: dict = Depends(get_current_user)):
    if payload.code not in COUNTRIES:
        raise HTTPException(400, detail="Land unbekannt")
    player = await get_player(user["id"])
    if payload.code in player["unlocked_countries"]:
        raise HTTPException(400, detail="Land bereits freigeschaltet")
    if player["level"] < 3:
        raise HTTPException(400, detail="Level 3 benötigt")
    if player["balance"] < G["country_unlock_fee"]:
        raise HTTPException(400, detail="Nicht genug Guthaben")
    player["balance"] -= G["country_unlock_fee"]
    player["unlocked_countries"].append(payload.code)
    # add first city free
    first_city = list(COUNTRIES[payload.code]["cities"].keys())[0]
    if first_city not in player["unlocked_cities"]:
        player["unlocked_cities"].append(first_city)
    await save_player(player)
    return {"ok": True, "first_city": first_city}


class UnlockCityIn(BaseModel):
    city: str


@api.post("/world/unlock-city")
async def unlock_city(payload: UnlockCityIn, user: dict = Depends(get_current_user)):
    if payload.city not in CITIES:
        raise HTTPException(400, detail="Stadt unbekannt")
    country = city_country(payload.city)
    player = await get_player(user["id"])
    if country not in player["unlocked_countries"]:
        raise HTTPException(400, detail="Land nicht freigeschaltet")
    if payload.city in player["unlocked_cities"]:
        raise HTTPException(400, detail="Stadt bereits freigeschaltet")
    if player["balance"] < G["city_unlock_fee"]:
        raise HTTPException(400, detail="Nicht genug Guthaben")
    player["balance"] -= G["city_unlock_fee"]
    player["unlocked_cities"].append(payload.city)
    await save_player(player)
    return {"ok": True}


# --------------------- Gold operations ---------------------
@api.post("/gold/loan")
async def gold_loan(body: dict, user: dict = Depends(get_current_user)):
    amount = int(body.get("gold", 1))
    if amount < 1:
        raise HTTPException(400, detail="Mindestens 1 Gold")
    player = await get_player(user["id"])
    if player["gold"] < amount:
        raise HTTPException(400, detail="Nicht genug Gold")
    player["gold"] -= amount
    player["balance"] += amount * 5000
    await save_player(player)
    return {"ok": True, "credited": amount * 5000}


# --------------------- Leaderboard ---------------------
@api.get("/leaderboard")
async def leaderboard(sort: str = "level"):
    key_map = {"level": "level", "profit": "profit_total", "deliveries": "deliveries_total"}
    key = key_map.get(sort, "level")
    docs = await db.players.find({}, {"company_name": 1, "username": 1, "level": 1, "profit_total": 1, "deliveries_total": 1, "balance": 1}).sort(key, -1).limit(50).to_list(50)
    result = []
    for d in docs:
        d.pop("_id", None)
        result.append(d)
    return {"entries": result, "sort": sort}


@api.get("/health")
async def health():
    return {"status": "ok"}


# --------------------- Router registration ---------------------
app.include_router(api)

# --------------------- CORS ---------------------
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)


# --------------------- Startup ---------------------
@app.on_event("startup")
async def startup():
    await db.users.create_index("username", unique=True)
    await db.players.create_index("user_id", unique=True)
    await db.orders.create_index([("user_id", 1), ("consumed", 1)])
    await db.login_attempts.create_index("identifier")
    # Seed admin
    admin_username = "admin"
    admin_password = os.environ.get("ADMIN_PASSWORD", "admin123")
    existing = await db.users.find_one({"username": admin_username})
    if not existing:
        result = await db.users.insert_one({
            "username": admin_username,
            "password_hash": hash_password(admin_password),
            "role": "admin",
            "created_at": datetime.now(timezone.utc),
        })
        # create player state for admin too
        admin_id = str(result.inserted_id)
        if not await db.players.find_one({"user_id": admin_id}):
            player = new_player_state(admin_id, admin_username, "Admin Logistics")
            await db.players.insert_one(player)
    logger.info("Startup complete")


@app.on_event("shutdown")
async def shutdown():
    client.close()
