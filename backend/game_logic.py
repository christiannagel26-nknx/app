"""Core game logic: player state, orders, trips, distances."""
import math
import random
import uuid
from datetime import datetime, timezone
from typing import Optional

from game_data import (
    COUNTRIES,
    TRUCK_TYPES,
    CARGO_TYPES,
    GAME_CONFIG as G,
    DRIVER_NAMES,
    DRIVER_STYLES,
    all_cities,
)

CITIES = all_cities()


# ---------------------- Utility ----------------------

def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def now_ts() -> float:
    return datetime.now(timezone.utc).timestamp()


def haversine(lat1, lon1, lat2, lon2) -> float:
    r = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def city_coords(city_name: str):
    if city_name not in CITIES:
        return None
    _, lat, lon = CITIES[city_name]
    return (lat, lon)


def city_country(city_name: str) -> Optional[str]:
    if city_name not in CITIES:
        return None
    return CITIES[city_name][0]


# ---------------------- Player state ----------------------

def new_player_state(user_id: str, username: str, company_name: str) -> dict:
    starter_truck = new_truck("planensattelzug", assigned_driver=starter_driver())
    return {
        "user_id": user_id,
        "username": username,
        "company_name": company_name,
        "balance": G["starting_balance"],
        "gold": G["starting_gold"],
        "xp": 0,
        "level": 1,
        "deliveries_total": 0,
        "revenue_total": 0.0,
        "profit_total": 0.0,
        "trucks": [starter_truck],
        "drivers_hired_ids": [starter_truck["driver"]["id"]],
        "unlocked_countries": [G["starting_country"]],
        "unlocked_cities": list(G["starting_cities"]),
        "created_at": now_iso(),
        "last_market_refresh": 0.0,
    }


def starter_driver() -> dict:
    return {
        "id": str(uuid.uuid4()),
        "name": "Klaus Müller",
        "license_class": "CE",
        "experience": 5,
        "style": "normal",
        "wage": 15,
        "deliveries_since_raise": 0,
        "hired_at": now_iso(),
    }


def new_truck(truck_type_id: str, assigned_driver: Optional[dict] = None) -> dict:
    tt = TRUCK_TYPES[truck_type_id]
    return {
        "id": str(uuid.uuid4()),
        "type": truck_type_id,
        "type_name": tt["name"],
        "cargo_type": tt["cargo_type"],
        "condition": 100.0,
        "speed_upgrade": 0,
        "capacity_upgrade": 0,
        "driver": assigned_driver,
        "trip": None,
        "purchased_at": now_iso(),
    }


def compute_truck_speed(truck: dict) -> float:
    tt = TRUCK_TYPES[truck["type"]]
    stage = truck.get("speed_upgrade", 0)
    return tt["base_speed"] * (1.0 + G["upgrade_speed_bonus_per_stage"] * stage)


def compute_truck_capacity(truck: dict) -> float:
    tt = TRUCK_TYPES[truck["type"]]
    stage = truck.get("capacity_upgrade", 0)
    return tt["base_capacity"] * (1.0 + G["upgrade_capacity_bonus_per_stage"] * stage)


def upgrade_cost(truck: dict, kind: str) -> int:
    tt = TRUCK_TYPES[truck["type"]]
    current = truck["speed_upgrade"] if kind == "speed" else truck["capacity_upgrade"]
    if current >= G["upgrade_max_stage"]:
        return 0
    base = int(tt["base_price"] * 0.12)
    return int(base * (G["upgrade_cost_multiplier"] ** current))


def level_xp_threshold(level: int) -> int:
    return level * G["level_xp_base"]


# ---------------------- Order generation ----------------------

def generate_orders(player: dict, count: int = 12) -> list:
    unlocked_cities = [c for c in player["unlocked_cities"] if c in CITIES]
    if len(unlocked_cities) < 2:
        return []
    level = player["level"]
    orders = []
    # cargo types unlocked
    unlocked_truck_types = [t for t, tt in TRUCK_TYPES.items() if tt["unlock_level"] <= level]
    unlocked_cargo_types = [TRUCK_TYPES[t]["cargo_type"] for t in unlocked_truck_types]
    for _ in range(count):
        origin = random.choice(unlocked_cities)
        dest = random.choice([c for c in unlocked_cities if c != origin])
        o_lat, o_lon = city_coords(origin)
        d_lat, d_lon = city_coords(dest)
        distance = haversine(o_lat, o_lon, d_lat, d_lon)
        cargo = random.choice(unlocked_cargo_types)
        item = random.choice(CARGO_TYPES[cargo]["items"])
        tons = random.randint(8, 24)
        rate = CARGO_TYPES[cargo]["rate_per_km"]
        # payout roughly rate * km * (1 + tons/60) * random
        payout = distance * rate * (1 + tons / 60.0) * random.uniform(0.9, 1.15)
        # Eilauftrag chance
        express = random.random() < 0.12
        if express:
            payout *= 1.4
        orders.append({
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
            "payout": int(payout),
            "express": express,
            "expires_at": now_ts() + (300 if express else 1800),
            "created_at": now_iso(),
        })
    return orders


# ---------------------- Trip mechanics ----------------------

def start_trip(player: dict, truck: dict, order: dict) -> dict:
    speed_kmh = compute_truck_speed(truck)
    # in-game: 15 km / real second, but also apply truck speed relative
    # duration_sec: distance_km / (km_per_sec) * time_stretch, scaled by truck speed relative to base 90 km/h
    base_kmh = 90.0
    relative = base_kmh / speed_kmh
    duration_sec = (order["distance_km"] / G["km_per_sec"]) * G["time_stretch"] * relative
    # ensure minimum 20s
    duration_sec = max(20.0, duration_sec)
    fuel_cost = order["distance_km"] * G["fuel_cost_per_km"]
    driver_wage_cost = (duration_sec / 3600.0) * G["driver_wage_per_hour"] * 60  # scaled up
    wear = order["distance_km"] / 100.0 * G["wear_per_100km"]
    trip = {
        "order_id": order["id"],
        "origin": order["origin"],
        "destination": order["destination"],
        "origin_lat": order["origin_lat"],
        "origin_lon": order["origin_lon"],
        "dest_lat": order["dest_lat"],
        "dest_lon": order["dest_lon"],
        "distance_km": order["distance_km"],
        "cargo_type": order["cargo_type"],
        "cargo_name": order["cargo_name"],
        "cargo_item": order["cargo_item"],
        "payout": order["payout"],
        "fuel_cost": int(fuel_cost),
        "wage_cost": int(driver_wage_cost),
        "wear": round(wear, 2),
        "started_at": now_ts(),
        "duration_sec": duration_sec,
        "express": order.get("express", False),
    }
    truck["trip"] = trip
    return trip


def trip_progress(trip: dict) -> float:
    if not trip:
        return 0.0
    elapsed = now_ts() - trip["started_at"]
    p = elapsed / trip["duration_sec"]
    return max(0.0, min(1.0, p))


def is_trip_complete(trip: dict) -> bool:
    return trip_progress(trip) >= 1.0


def complete_trip(player: dict, truck: dict) -> dict:
    """Complete the truck's trip, apply money/xp changes to player. Returns summary dict."""
    trip = truck["trip"]
    payout = trip["payout"]
    fuel = trip["fuel_cost"]
    wage = trip["wage_cost"]
    net = payout - fuel - wage
    player["balance"] += net
    player["revenue_total"] += payout
    player["profit_total"] += net
    player["deliveries_total"] += 1
    # XP
    xp_gain = max(1, int(payout / G["xp_divisor"]))
    player["xp"] += xp_gain
    # Gold every 10 deliveries
    gold_gain = 0
    if player["deliveries_total"] % 10 == 0:
        gold_gain = G["gold_per_10_deliveries"]
        player["gold"] += gold_gain
    # Level up
    levels_gained = 0
    while player["xp"] >= level_xp_threshold(player["level"]):
        player["xp"] -= level_xp_threshold(player["level"])
        player["level"] += 1
        player["gold"] += G["gold_per_level"]
        levels_gained += 1
    # Truck condition
    truck["condition"] = max(0.0, truck["condition"] - trip["wear"])
    truck["trip"] = None
    return {
        "payout": payout,
        "fuel_cost": fuel,
        "wage_cost": wage,
        "net": net,
        "xp_gain": xp_gain,
        "gold_gain": gold_gain,
        "levels_gained": levels_gained,
        "new_level": player["level"],
        "delivery_total": player["deliveries_total"],
    }


# ---------------------- Driver market ----------------------

def generate_driver_applicants(count: int = 5) -> list:
    applicants = []
    for _ in range(count):
        name = random.choice(DRIVER_NAMES)
        experience = random.randint(1, 20)
        style = random.choice(DRIVER_STYLES)
        # wage: base 10-25 depending on experience and style
        wage = 10 + int(experience * 0.8) + (5 if style == "aggressiv" else 0) + random.randint(-2, 4)
        risk = 0
        if style == "aggressiv":
            risk += 2
        if experience < 3:
            risk += 1
        if wage < 15:
            risk += 1
        applicants.append({
            "id": str(uuid.uuid4()),
            "name": name,
            "license_class": random.choice(["C", "CE", "CE+ADR"]),
            "experience": experience,
            "style": style,
            "wage": wage,
            "risk": max(1, min(5, risk + 1)),
        })
    return applicants


# ---------------------- Sanitize for MongoDB ----------------------

def player_to_public(player: dict) -> dict:
    """Return a JSON-safe copy for the client. Adds computed fields."""
    p = {**player}
    p.pop("_id", None)
    # For each truck compute derived stats + trip progress
    trucks = []
    for t in p.get("trucks", []):
        tc = {**t}
        tc["speed_kmh"] = round(compute_truck_speed(t), 1)
        tc["capacity"] = round(compute_truck_capacity(t), 1)
        tc["upgrade_cost_speed"] = upgrade_cost(t, "speed")
        tc["upgrade_cost_capacity"] = upgrade_cost(t, "capacity")
        if t.get("trip"):
            trip = {**t["trip"]}
            trip["progress"] = round(trip_progress(t["trip"]), 4)
            trip["remaining_sec"] = max(0, int(t["trip"]["duration_sec"] * (1 - trip["progress"])))
            tc["trip"] = trip
        trucks.append(tc)
    p["trucks"] = trucks
    p["next_level_xp"] = level_xp_threshold(p["level"])
    return p
