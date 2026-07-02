"""Extensions: Manager idle system, Business Partners, World phases, Driver incidents."""
import random
import uuid
from datetime import datetime, timezone

from game_data import COUNTRIES, TRUCK_TYPES, CARGO_TYPES, GAME_CONFIG as G
from game_logic import (
    CITIES,
    haversine,
    city_coords,
    now_ts,
    now_iso,
    level_xp_threshold,
)


# =============================================================================
# WORLD PHASES (server-wide, rotate every 15 minutes)
# =============================================================================
WORLD_PHASES = {
    "ruhig": {
        "id": "ruhig",
        "name": "Ruhige Lage",
        "desc": "Alles läuft normal",
        "color": "#94a3b8",
        "effects": {"fuel_multiplier": 1.0, "incident_multiplier": 1.0, "payout_multiplier": 1.0, "wage_multiplier": 1.0},
    },
    "diesel_hoch": {
        "id": "diesel_hoch",
        "name": "Dieselpreis hoch",
        "desc": "Kraftstoff kostet 50 % mehr",
        "color": "#ef4444",
        "effects": {"fuel_multiplier": 1.5, "incident_multiplier": 1.0, "payout_multiplier": 1.0, "wage_multiplier": 1.0},
    },
    "boom": {
        "id": "boom",
        "name": "Gute Konjunktur",
        "desc": "Aufträge zahlen 20 % mehr",
        "color": "#10b981",
        "effects": {"fuel_multiplier": 1.0, "incident_multiplier": 1.0, "payout_multiplier": 1.2, "wage_multiplier": 1.0},
    },
    "blitzer": {
        "id": "blitzer",
        "name": "Blitzer-Marathon",
        "desc": "Doppelt so viele Zwischenfälle",
        "color": "#f59e0b",
        "effects": {"fuel_multiplier": 1.0, "incident_multiplier": 2.0, "payout_multiplier": 1.0, "wage_multiplier": 1.0},
    },
    "streik": {
        "id": "streik",
        "name": "Fahrer-Streik",
        "desc": "Fahrerlöhne + 40 %",
        "color": "#a855f7",
        "effects": {"fuel_multiplier": 1.0, "incident_multiplier": 1.0, "payout_multiplier": 1.0, "wage_multiplier": 1.4},
    },
    "eis": {
        "id": "eis",
        "name": "Winter-Chaos",
        "desc": "Mehr Verschleiß + Zwischenfälle",
        "color": "#38bdf8",
        "effects": {"fuel_multiplier": 1.1, "incident_multiplier": 1.6, "payout_multiplier": 1.1, "wage_multiplier": 1.0, "wear_multiplier": 1.5},
    },
}
WORLD_PHASE_DURATION_SEC = 15 * 60  # 15 minutes


async def get_or_rotate_world_phase(db) -> dict:
    """Return current world phase document. Rotate if expired."""
    doc = await db.world_state.find_one({"_id": "current"})
    now = now_ts()
    if doc is None or (now - doc.get("started_at", 0)) >= WORLD_PHASE_DURATION_SEC:
        prev_id = doc.get("phase_id") if doc else None
        pool = [pid for pid in WORLD_PHASES.keys() if pid != prev_id]
        new_id = random.choice(pool)
        doc = {
            "_id": "current",
            "phase_id": new_id,
            "started_at": now,
            "duration_sec": WORLD_PHASE_DURATION_SEC,
        }
        await db.world_state.replace_one({"_id": "current"}, doc, upsert=True)
    return doc


def phase_effects(phase_doc: dict) -> dict:
    return WORLD_PHASES.get(phase_doc.get("phase_id", "ruhig"), WORLD_PHASES["ruhig"])["effects"]


def phase_public(phase_doc: dict) -> dict:
    p = WORLD_PHASES.get(phase_doc.get("phase_id", "ruhig"), WORLD_PHASES["ruhig"])
    return {
        "id": p["id"],
        "name": p["name"],
        "desc": p["desc"],
        "color": p["color"],
        "effects": p["effects"],
        "started_at": phase_doc.get("started_at", now_ts()),
        "ends_at": phase_doc.get("started_at", now_ts()) + phase_doc.get("duration_sec", WORLD_PHASE_DURATION_SEC),
    }


# =============================================================================
# MANAGERS (idle auto-tours)
# =============================================================================
MANAGER_NAMES = [
    "Sabine Bauer", "Tobias Wolf", "Karin Neumann", "Ralf Schuster",
    "Silvia Meyer", "Andreas Roth", "Petra König", "Detlef Schwarz",
    "Christine Braun", "Volker Krüger",
]
MANAGER_CONFIG = {
    "tour_interval_sec": 180,  # 3 minutes per manager
    "max_buffered_tours": 80,  # 4h buffer
    "payout_multiplier": 0.75,  # 75% malus
    "cash_price_1_2": 75000,
    "gold_price_3_plus": 50,
    "max_managers": 5,
}


def ensure_extension_fields(player: dict) -> bool:
    """Backfill new fields onto existing player docs. Returns True if changed."""
    changed = False
    if "managers" not in player:
        player["managers"] = []
        changed = True
    if "manager_bank" not in player:
        player["manager_bank"] = {"net_earnings": 0, "tours_count": 0, "last_tick_at": now_ts()}
        changed = True
    if "partners" not in player:
        player["partners"] = {}
        changed = True
    return changed


def hire_manager_price(player: dict) -> tuple[str, int]:
    """Return (currency, amount) for the NEXT manager slot. currency='cash' or 'gold'."""
    n = len(player.get("managers", []))
    if n < 2:
        return ("cash", MANAGER_CONFIG["cash_price_1_2"])
    return ("gold", MANAGER_CONFIG["gold_price_3_plus"])


def _synthetic_tour_net(player: dict, world_effects: dict) -> tuple[int, str, str]:
    """Compute one auto-tour net gain (already after 75% malus)."""
    unlocked_cities = [c for c in player.get("unlocked_cities", []) if c in CITIES]
    if len(unlocked_cities) < 2:
        return 0, "", ""
    unlocked_truck_types = [t for t, tt in TRUCK_TYPES.items() if tt["unlock_level"] <= player.get("level", 1)]
    if not unlocked_truck_types:
        return 0, "", ""
    origin = random.choice(unlocked_cities)
    dest = random.choice([c for c in unlocked_cities if c != origin])
    o_lat, o_lon = city_coords(origin)
    d_lat, d_lon = city_coords(dest)
    distance = haversine(o_lat, o_lon, d_lat, d_lon)
    cargo = random.choice([TRUCK_TYPES[t]["cargo_type"] for t in unlocked_truck_types])
    rate = CARGO_TYPES[cargo]["rate_per_km"]
    tons = random.randint(10, 22)
    gross = distance * rate * (1 + tons / 60.0) * random.uniform(0.9, 1.1) * world_effects.get("payout_multiplier", 1.0)
    fuel = distance * G["fuel_cost_per_km"] * world_effects.get("fuel_multiplier", 1.0)
    wage = distance / 90.0 * G["driver_wage_per_hour"] * world_effects.get("wage_multiplier", 1.0)
    net = (gross - fuel - wage) * MANAGER_CONFIG["payout_multiplier"]
    return max(0, int(net)), origin, dest


def tick_manager_bank(player: dict, world_effects: dict) -> int:
    """Advance manager auto-tour accumulator based on elapsed time. Returns tours added."""
    managers = player.get("managers", [])
    if not managers:
        return 0
    bank = player.get("manager_bank") or {"net_earnings": 0, "tours_count": 0, "last_tick_at": now_ts()}
    n = len(managers)
    interval = MANAGER_CONFIG["tour_interval_sec"] / n
    now = now_ts()
    elapsed = now - bank.get("last_tick_at", now)
    tours = int(elapsed / interval)
    if tours <= 0:
        return 0
    cap = MANAGER_CONFIG["max_buffered_tours"] - bank.get("tours_count", 0)
    tours = max(0, min(tours, cap))
    if tours == 0:
        # buffer full - freeze last_tick_at (income stops accumulating)
        bank["last_tick_at"] = now
        player["manager_bank"] = bank
        return 0
    total_net = 0
    for _ in range(tours):
        net, _o, _d = _synthetic_tour_net(player, world_effects)
        total_net += net
    bank["net_earnings"] = bank.get("net_earnings", 0) + total_net
    bank["tours_count"] = bank.get("tours_count", 0) + tours
    bank["last_tick_at"] = bank.get("last_tick_at", now) + tours * interval
    # if we hit the cap, advance last_tick to now so incremental time between ticks isn't lost
    if bank["tours_count"] >= MANAGER_CONFIG["max_buffered_tours"]:
        bank["last_tick_at"] = now
    player["manager_bank"] = bank
    return tours


def collect_managers(player: dict) -> dict:
    bank = player.get("manager_bank") or {"net_earnings": 0, "tours_count": 0, "last_tick_at": now_ts()}
    earnings = int(bank.get("net_earnings", 0))
    tours = bank.get("tours_count", 0)
    player["balance"] += earnings
    bank["net_earnings"] = 0
    bank["tours_count"] = 0
    bank["last_tick_at"] = now_ts()
    player["manager_bank"] = bank
    return {"earnings": earnings, "tours": tours}


def hire_manager(player: dict) -> dict:
    currency, price = hire_manager_price(player)
    if len(player.get("managers", [])) >= MANAGER_CONFIG["max_managers"]:
        return {"ok": False, "reason": "Maximale Manager-Anzahl erreicht"}
    if currency == "cash":
        if player["balance"] < price:
            return {"ok": False, "reason": f"Nicht genug Guthaben ({price} €)"}
        player["balance"] -= price
    else:
        if player.get("gold", 0) < price:
            return {"ok": False, "reason": f"Nicht genug Gold ({price})"}
        player["gold"] -= price
    manager = {
        "id": str(uuid.uuid4()),
        "name": random.choice(MANAGER_NAMES),
        "hired_at": now_iso(),
    }
    player.setdefault("managers", []).append(manager)
    # reset last_tick_at so first manager starts fresh
    if "manager_bank" not in player or not player["manager_bank"]:
        player["manager_bank"] = {"net_earnings": 0, "tours_count": 0, "last_tick_at": now_ts()}
    else:
        player["manager_bank"]["last_tick_at"] = now_ts()
    return {"ok": True, "manager": manager, "paid_currency": currency, "paid_amount": price}


# =============================================================================
# BUSINESS PARTNERS
# =============================================================================
PARTNERS = {
    "baeckerei": {
        "id": "baeckerei",
        "name": "Landbäckerei Krumm",
        "cargo_type": "stueckgut",
        "icon": "Bread",
        "unlock_level": 2,
        "unlock_deliveries": 5,
    },
    "kuehl": {
        "id": "kuehl",
        "name": "KühlPost Logistik",
        "cargo_type": "kuehlfracht",
        "unlock_level": 3,
        "unlock_deliveries": 15,
    },
    "baumarkt": {
        "id": "baumarkt",
        "name": "Bau-Konzern Weber",
        "cargo_type": "schuettgut",
        "unlock_level": 4,
        "unlock_deliveries": 25,
    },
    "pharma": {
        "id": "pharma",
        "name": "Pharma-Werk Nord",
        "cargo_type": "kuehlfracht",
        "unlock_level": 5,
        "unlock_deliveries": 40,
    },
    "moebel": {
        "id": "moebel",
        "name": "Möbelhaus Lindner",
        "cargo_type": "stueckgut",
        "unlock_level": 5,
        "unlock_deliveries": 50,
    },
    "autoteile": {
        "id": "autoteile",
        "name": "AutoTeile Zentral",
        "cargo_type": "stueckgut",
        "unlock_level": 6,
        "unlock_deliveries": 70,
    },
}

# Stage config: target deliveries, sign fee, contract bonus payout, order payout multiplier
PARTNER_STAGES = [
    {"stage": 1, "target": 4, "fee": 1500,  "bonus": 8000,  "payout_multiplier": 1.30},
    {"stage": 2, "target": 6, "fee": 3500,  "bonus": 18000, "payout_multiplier": 1.35},
    {"stage": 3, "target": 8, "fee": 7500,  "bonus": 38000, "payout_multiplier": 1.40},
    {"stage": 4, "target": 10, "fee": 14000, "bonus": 70000, "payout_multiplier": 1.45},
    {"stage": 5, "target": 12, "fee": 24000, "bonus": 120000,"payout_multiplier": 1.50},
]


def partner_stage_config(stage: int) -> dict:
    return PARTNER_STAGES[max(0, min(len(PARTNER_STAGES) - 1, stage - 1))]


def is_partner_unlocked(player: dict, partner_id: str) -> bool:
    p = PARTNERS.get(partner_id)
    if not p:
        return False
    return (
        player.get("level", 1) >= p["unlock_level"]
        and player.get("deliveries_total", 0) >= p["unlock_deliveries"]
    )


def get_or_init_partner_state(player: dict, partner_id: str) -> dict:
    partners = player.setdefault("partners", {})
    if partner_id not in partners:
        partners[partner_id] = {
            "stage": 1,
            "satisfaction": 0,
            "contracts_completed": 0,
            "active": None,
        }
    return partners[partner_id]


def sign_partner_contract(player: dict, partner_id: str) -> dict:
    p = PARTNERS.get(partner_id)
    if not p:
        return {"ok": False, "reason": "Unbekannter Partner"}
    if not is_partner_unlocked(player, partner_id):
        return {"ok": False, "reason": "Partner noch nicht freigeschaltet"}
    ps = get_or_init_partner_state(player, partner_id)
    if ps.get("active"):
        return {"ok": False, "reason": "Aktiver Vertrag läuft bereits"}
    stage_cfg = partner_stage_config(ps["stage"])
    if player["balance"] < stage_cfg["fee"]:
        return {"ok": False, "reason": f"Vertragsgebühr {stage_cfg['fee']} € nicht gedeckt"}
    player["balance"] -= stage_cfg["fee"]
    ps["active"] = {
        "stage": ps["stage"],
        "target": stage_cfg["target"],
        "completed": 0,
        "fee_paid": stage_cfg["fee"],
        "bonus": stage_cfg["bonus"],
        "payout_multiplier": stage_cfg["payout_multiplier"],
        "signed_at": now_iso(),
    }
    return {"ok": True, "contract": ps["active"]}


def upgrade_partner(player: dict, partner_id: str) -> dict:
    ps = get_or_init_partner_state(player, partner_id)
    if ps.get("active"):
        return {"ok": False, "reason": "Nicht während aktivem Vertrag"}
    if ps["satisfaction"] < 70:
        return {"ok": False, "reason": f"Mindestens 70 % Zufriedenheit nötig ({ps['satisfaction']} %)"}
    if ps["stage"] >= len(PARTNER_STAGES):
        return {"ok": False, "reason": "Maximale Stufe erreicht"}
    ps["stage"] += 1
    ps["satisfaction"] = 0
    return {"ok": True, "new_stage": ps["stage"]}


def partner_public(player: dict) -> list:
    out = []
    for pid, meta in PARTNERS.items():
        ps = player.get("partners", {}).get(pid) or {"stage": 1, "satisfaction": 0, "contracts_completed": 0, "active": None}
        stage_cfg = partner_stage_config(ps.get("stage", 1))
        unlocked = is_partner_unlocked(player, pid)
        out.append({
            **meta,
            "unlocked": unlocked,
            "stage": ps.get("stage", 1),
            "satisfaction": ps.get("satisfaction", 0),
            "contracts_completed": ps.get("contracts_completed", 0),
            "active": ps.get("active"),
            "next_stage_cfg": stage_cfg,
        })
    return out


def generate_partner_orders(player: dict, world_effects: dict) -> list:
    """For each active partner contract, generate 2 partner-tagged orders."""
    from game_logic import generate_orders  # circular safe
    partners = player.get("partners", {}) or {}
    partner_orders = []
    for pid, ps in partners.items():
        active = ps.get("active")
        if not active:
            continue
        meta = PARTNERS.get(pid)
        if not meta:
            continue
        unlocked_cities = [c for c in player.get("unlocked_cities", []) if c in CITIES]
        if len(unlocked_cities) < 2:
            continue
        # generate 2 orders forced to partner cargo type
        for _ in range(2):
            origin = random.choice(unlocked_cities)
            dest = random.choice([c for c in unlocked_cities if c != origin])
            o_lat, o_lon = city_coords(origin)
            d_lat, d_lon = city_coords(dest)
            distance = haversine(o_lat, o_lon, d_lat, d_lon)
            cargo = meta["cargo_type"]
            item = random.choice(CARGO_TYPES[cargo]["items"])
            tons = random.randint(10, 22)
            rate = CARGO_TYPES[cargo]["rate_per_km"]
            base = distance * rate * (1 + tons / 60.0) * random.uniform(0.95, 1.05)
            payout = int(base * active["payout_multiplier"] * world_effects.get("payout_multiplier", 1.0))
            partner_orders.append({
                "id": str(uuid.uuid4()),
                "origin": origin,
                "origin_lat": o_lat,
                "origin_lon": o_lon,
                "destination": dest,
                "dest_lat": d_lat,
                "dest_lon": d_lon,
                "distance_km": round(distance, 1),
                "cargo_type": cargo,
                "cargo_name": CARGO_TYPES[cargo]["name"],
                "cargo_item": item,
                "tons": tons,
                "payout": payout,
                "express": False,
                "partner_id": pid,
                "partner_name": meta["name"],
                "expires_at": now_ts() + 1800,
                "created_at": now_iso(),
                "consumed": False,
            })
    return partner_orders


def apply_partner_delivery(player: dict, partner_id: str) -> dict:
    """Called on trip completion when trip has partner_id. Returns event dict for UI."""
    if not partner_id:
        return {}
    ps = get_or_init_partner_state(player, partner_id)
    active = ps.get("active")
    if not active:
        return {}
    active["completed"] = active.get("completed", 0) + 1
    event = {"partner_id": partner_id, "completed": active["completed"], "target": active["target"]}
    if active["completed"] >= active["target"]:
        # Contract fulfilled
        player["balance"] += active["bonus"]
        ps["contracts_completed"] = ps.get("contracts_completed", 0) + 1
        ps["satisfaction"] = min(100, ps.get("satisfaction", 0) + 15)
        event["completed_contract"] = True
        event["bonus"] = active["bonus"]
        event["satisfaction"] = ps["satisfaction"]
        ps["active"] = None
    return event


# =============================================================================
# DRIVER INCIDENTS
# =============================================================================
INCIDENT_TYPES = [
    {"id": "blitzer", "name": "Blitzer", "cost_range": (100, 350), "condition_dmg": 0, "punkte": 1},
    {"id": "panne", "name": "Panne", "cost_range": (400, 1800), "condition_dmg": 15, "punkte": 0},
    {"id": "unfall", "name": "Unfall", "cost_range": (2500, 7000), "condition_dmg": 35, "punkte": 1},
    {"id": "uebernachtung", "name": "Ungeplante Übernachtung", "cost_range": (150, 400), "condition_dmg": 0, "punkte": 0},
    {"id": "polizei", "name": "Polizei-Kontrolle", "cost_range": (80, 250), "condition_dmg": 0, "punkte": 0},
]


def maybe_incident(driver: dict, truck: dict, world_effects: dict) -> dict | None:
    """Roll for an incident on trip completion. Returns incident dict or None."""
    if not driver:
        return None
    style = driver.get("style", "normal")
    base = {"aggressiv": 0.18, "normal": 0.07, "sparsam": 0.03}.get(style, 0.07)
    condition = truck.get("condition", 100)
    wear_factor = 1.0 + (100 - condition) / 100.0
    incident_mul = world_effects.get("incident_multiplier", 1.0)
    prob = min(0.60, base * wear_factor * incident_mul)
    if random.random() >= prob:
        return None
    # Aggressive drivers weight toward serious incidents
    weights = {"blitzer": 3, "panne": 2, "unfall": 1, "uebernachtung": 3, "polizei": 2}
    if style == "aggressiv":
        weights = {"blitzer": 5, "panne": 3, "unfall": 3, "uebernachtung": 1, "polizei": 3}
    elif style == "sparsam":
        weights = {"blitzer": 1, "panne": 2, "unfall": 1, "uebernachtung": 3, "polizei": 2}
    pool = []
    for inc in INCIDENT_TYPES:
        pool.extend([inc] * weights.get(inc["id"], 1))
    chosen = random.choice(pool)
    cost = random.randint(*chosen["cost_range"])
    return {
        "id": chosen["id"],
        "name": chosen["name"],
        "cost": cost,
        "condition_dmg": chosen["condition_dmg"],
        "punkte": chosen["punkte"],
    }
