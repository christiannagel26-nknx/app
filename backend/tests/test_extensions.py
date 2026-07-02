"""Iteration 2 tests: Managers idle, Business Partners, World Phases, Driver Incidents."""
import os
import time
import random
import string
import pytest
import requests
from pymongo import MongoClient

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
MONGO_URL = os.environ.get("MONGO_URL", "mongodb://localhost:27017")
DB_NAME = os.environ.get("DB_NAME", "spedition_tycoon")


def _rand(n=8):
    return "".join(random.choices(string.ascii_lowercase + string.digits, k=n))


@pytest.fixture(scope="module")
def mongo():
    client = MongoClient(MONGO_URL)
    return client[DB_NAME]


def _boost_player(mongo, user_id, **fields):
    mongo.players.update_one({"user_id": user_id}, {"$set": fields})


def _get_player_doc(mongo, user_id):
    return mongo.players.find_one({"user_id": user_id})


def _mongo_update(mongo, user_id, update):
    mongo.players.update_one({"user_id": user_id}, update)


@pytest.fixture
def rich_user(mongo):
    """Register a new user and boost their balance/level/deliveries in mongo."""
    s = requests.Session()
    uname = f"rich_{_rand()}"
    r = s.post(f"{API}/auth/register", json={
        "username": uname, "password": "test1234", "company_name": "RichCo"
    })
    assert r.status_code == 200, r.text
    uid = r.json()["id"]
    # Boost player
    _boost_player(
        mongo, uid,
        balance=500000, gold=100, level=6, deliveries_total=80,
        unlocked_countries=["DE"],
    )
    # Force game state to pick up changes
    s.get(f"{API}/game/state")
    return {"session": s, "id": uid, "username": uname}


# ============================================================================
# MANAGERS
# ============================================================================
class TestManagers:
    def test_hire_first_manager_deducts_75k(self, rich_user, mongo):
        s = rich_user["session"]
        state = s.get(f"{API}/game/state").json()
        bal_before = state["player"]["balance"]
        r = s.post(f"{API}/managers/hire")
        assert r.status_code == 200, r.text
        j = r.json()
        assert j.get("ok") is True
        assert "manager" in j and "id" in j["manager"] and "name" in j["manager"]
        assert j.get("paid_currency") == "cash"
        assert j.get("paid_amount") == 75000
        state2 = s.get(f"{API}/game/state").json()
        assert state2["player"]["balance"] == bal_before - 75000
        assert len(state2["player"]["managers"]) == 1
        # bank fields exist
        mb = state2["player"]["manager_bank"]
        assert "net_earnings" in mb and "tours_count" in mb and "last_tick_at" in mb

    def test_hire_insufficient_balance_returns_400(self, mongo):
        # Register poor user
        s = requests.Session()
        uname = f"poor_{_rand()}"
        s.post(f"{API}/auth/register", json={"username": uname, "password": "test1234", "company_name": "PoorCo"})
        r = s.post(f"{API}/managers/hire")
        assert r.status_code == 400

    def test_third_manager_costs_50_gold(self, rich_user):
        s = rich_user["session"]
        # Hire 2 (first already? state)
        state = s.get(f"{API}/game/state").json()
        n = len(state["player"]["managers"])
        while n < 2:
            r = s.post(f"{API}/managers/hire")
            assert r.status_code == 200, r.text
            n = len(s.get(f"{API}/game/state").json()["player"]["managers"])
        # Third manager
        gold_before = s.get(f"{API}/game/state").json()["player"]["gold"]
        r = s.post(f"{API}/managers/hire")
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["paid_currency"] == "gold"
        assert j["paid_amount"] == 50
        state2 = s.get(f"{API}/game/state").json()
        assert state2["player"]["gold"] == gold_before - 50
        assert len(state2["player"]["managers"]) == 3

    def test_manager_tick_accrues_after_time_travel(self, mongo):
        # Fresh user with cities+countries + 1 manager
        s = requests.Session()
        uname = f"mtick_{_rand()}"
        r = s.post(f"{API}/auth/register", json={"username": uname, "password": "test1234", "company_name": "TCo"})
        uid = r.json()["id"]
        _boost_player(mongo, uid, balance=200000, level=6, deliveries_total=80)
        s.get(f"{API}/game/state")
        assert s.post(f"{API}/managers/hire").status_code == 200
        # Rewind last_tick_at by 600 seconds -> should generate ~ 600/180 = 3 tours
        mongo.players.update_one({"user_id": uid}, {"$set": {"manager_bank.last_tick_at": time.time() - 600}})
        state = s.get(f"{API}/game/state").json()
        mb = state["player"]["manager_bank"]
        assert mb["tours_count"] > 0
        assert mb["net_earnings"] > 0

    def test_manager_buffer_cap_80(self, mongo):
        s = requests.Session()
        uname = f"mcap_{_rand()}"
        r = s.post(f"{API}/auth/register", json={"username": uname, "password": "test1234", "company_name": "CapCo"})
        uid = r.json()["id"]
        _boost_player(mongo, uid, balance=200000, level=6, deliveries_total=80)
        s.get(f"{API}/game/state")
        s.post(f"{API}/managers/hire")
        # Rewind by 6 hours - way more than the 4h buffer
        mongo.players.update_one({"user_id": uid}, {"$set": {"manager_bank.last_tick_at": time.time() - 6 * 3600}})
        state = s.get(f"{API}/game/state").json()
        assert state["player"]["manager_bank"]["tours_count"] == 80

    def test_manager_collect(self, mongo):
        s = requests.Session()
        uname = f"mcol_{_rand()}"
        r = s.post(f"{API}/auth/register", json={"username": uname, "password": "test1234", "company_name": "ColCo"})
        uid = r.json()["id"]
        _boost_player(mongo, uid, balance=200000, level=6, deliveries_total=80)
        s.get(f"{API}/game/state")
        s.post(f"{API}/managers/hire")
        mongo.players.update_one({"user_id": uid}, {"$set": {"manager_bank.last_tick_at": time.time() - 600}})
        state = s.get(f"{API}/game/state").json()
        earnings = state["player"]["manager_bank"]["net_earnings"]
        tours = state["player"]["manager_bank"]["tours_count"]
        bal_before = state["player"]["balance"]
        assert earnings > 0
        r = s.post(f"{API}/managers/collect")
        assert r.status_code == 200
        j = r.json()
        assert j["ok"] is True
        assert j["tours"] == tours
        # earnings roughly match (could be a bit more from an extra tick)
        state2 = s.get(f"{API}/game/state").json()
        assert state2["player"]["manager_bank"]["tours_count"] == 0
        assert state2["player"]["balance"] >= bal_before + earnings


# ============================================================================
# PARTNERS
# ============================================================================
class TestPartners:
    def test_partners_in_state(self, rich_user):
        state = rich_user["session"].get(f"{API}/game/state").json()
        partners = state.get("partners")
        assert isinstance(partners, list)
        assert len(partners) == 6
        expected_ids = {"baeckerei", "kuehl", "baumarkt", "pharma", "moebel", "autoteile"}
        assert {p["id"] for p in partners} == expected_ids
        for p in partners:
            for k in ["name", "cargo_type", "unlock_level", "unlock_deliveries",
                      "unlocked", "stage", "satisfaction", "contracts_completed",
                      "active", "next_stage_cfg"]:
                assert k in p, f"partner missing key {k}"

    def test_locked_for_new_user(self, mongo):
        s = requests.Session()
        uname = f"lp_{_rand()}"
        rr = s.post(f"{API}/auth/register", json={"username": uname, "password": "test1234", "company_name": "LockedCo"})
        assert rr.status_code == 200, rr.text
        r = s.get(f"{API}/game/state")
        assert r.status_code == 200, r.text
        state = r.json()
        assert "partners" in state, f"state keys: {list(state.keys())}"
        for p in state["partners"]:
            assert p["unlocked"] is False, f"{p['id']} should be locked for new user"

    def test_baeckerei_unlocked_at_lvl2_del5(self, mongo):
        s = requests.Session()
        uname = f"bk_{_rand()}"
        r = s.post(f"{API}/auth/register", json={"username": uname, "password": "test1234", "company_name": "BK"})
        uid = r.json()["id"]
        _boost_player(mongo, uid, level=2, deliveries_total=5)
        state = s.get(f"{API}/game/state").json()
        b = next(p for p in state["partners"] if p["id"] == "baeckerei")
        assert b["unlocked"] is True

    def test_sign_locked_partner_returns_400(self, mongo):
        s = requests.Session()
        uname = f"sl_{_rand()}"
        s.post(f"{API}/auth/register", json={"username": uname, "password": "test1234", "company_name": "SL"})
        r = s.post(f"{API}/partners/sign", json={"partner_id": "pharma"})
        assert r.status_code == 400

    def test_sign_baeckerei_creates_orders(self, rich_user):
        s = rich_user["session"]
        state = s.get(f"{API}/game/state").json()
        bal_before = state["player"]["balance"]
        r = s.post(f"{API}/partners/sign", json={"partner_id": "baeckerei"})
        assert r.status_code == 200, r.text
        # Fee deducted 1500
        state2 = s.get(f"{API}/game/state").json()
        assert state2["player"]["balance"] == bal_before - 1500
        # Two partner orders generated
        partner_orders = [o for o in state2["orders"] if o.get("partner_id") == "baeckerei"]
        assert len(partner_orders) == 2, f"expected 2 partner orders, got {len(partner_orders)}"
        for o in partner_orders:
            assert o.get("partner_name")

    def test_cannot_sign_twice(self, rich_user):
        s = rich_user["session"]
        # first sign (may already be active from previous test)
        state = s.get(f"{API}/game/state").json()
        b = next(p for p in state["partners"] if p["id"] == "baeckerei")
        if not b.get("active"):
            r = s.post(f"{API}/partners/sign", json={"partner_id": "baeckerei"})
            assert r.status_code == 200
        # second sign fails
        r = s.post(f"{API}/partners/sign", json={"partner_id": "baeckerei"})
        assert r.status_code == 400

    def test_upgrade_requires_70_satisfaction(self, mongo):
        s = requests.Session()
        uname = f"up_{_rand()}"
        r = s.post(f"{API}/auth/register", json={"username": uname, "password": "test1234", "company_name": "UP"})
        uid = r.json()["id"]
        _boost_player(mongo, uid, balance=50000, level=6, deliveries_total=80)
        s.get(f"{API}/game/state")
        # sign first to init partner
        s.post(f"{API}/partners/sign", json={"partner_id": "baeckerei"})
        # Cancel by clearing active + set satisfaction<70
        mongo.players.update_one({"user_id": uid}, {"$set": {"partners.baeckerei.active": None, "partners.baeckerei.satisfaction": 30}})
        r = s.post(f"{API}/partners/upgrade", json={"partner_id": "baeckerei"})
        assert r.status_code == 400
        # Now boost satisfaction
        mongo.players.update_one({"user_id": uid}, {"$set": {"partners.baeckerei.satisfaction": 75}})
        r = s.post(f"{API}/partners/upgrade", json={"partner_id": "baeckerei"})
        assert r.status_code == 200, r.text
        assert r.json()["new_stage"] == 2


# ============================================================================
# WORLD PHASES
# ============================================================================
class TestWorldPhases:
    def test_world_phase_in_state(self, rich_user):
        state = rich_user["session"].get(f"{API}/game/state").json()
        wp = state.get("world_phase")
        assert wp is not None
        for k in ["id", "name", "desc", "color", "effects", "started_at", "ends_at"]:
            assert k in wp
        for m in ["fuel_multiplier", "incident_multiplier", "payout_multiplier", "wage_multiplier"]:
            assert m in wp["effects"]

    def test_phase_rotates_on_expiry(self, rich_user, mongo):
        s = rich_user["session"]
        state = s.get(f"{API}/game/state").json()
        pid_before = state["world_phase"]["id"]
        # expire by setting started_at deep in past
        mongo.world_state.update_one({"_id": "current"}, {"$set": {"started_at": time.time() - 3600}})
        state2 = s.get(f"{API}/game/state").json()
        pid_after = state2["world_phase"]["id"]
        assert pid_after != pid_before, f"phase should rotate, both {pid_before}"


# ============================================================================
# INCIDENTS
# ============================================================================
class TestIncidents:
    def test_incidents_over_multiple_trips(self, mongo):
        """Run many skip-trips on an aggressive driver + low condition truck; expect >=1 incident."""
        s = requests.Session()
        uname = f"inc_{_rand()}"
        r = s.post(f"{API}/auth/register", json={"username": uname, "password": "test1234", "company_name": "INC"})
        uid = r.json()["id"]
        # Give gold for skipping and lower condition + aggressive driver via direct mongo
        mongo.players.update_one({"user_id": uid}, {"$set": {
            "gold": 5000, "balance": 500000
        }})
        s.get(f"{API}/game/state")
        # patch truck condition & driver style
        doc = _get_player_doc(mongo, uid)
        truck = doc["trucks"][0]
        truck["condition"] = 20
        truck["driver"]["style"] = "aggressiv"
        truck["driver"]["punkte"] = 0
        mongo.players.update_one({"user_id": uid}, {"$set": {"trucks": doc["trucks"]}})

        incidents_seen = 0
        license_lost = False
        for i in range(30):
            # Always ensure truck condition & gold for aggressive driver each iteration
            doc = _get_player_doc(mongo, uid)
            for t in doc["trucks"]:
                t["condition"] = 25
                t["driver"]["style"] = "aggressiv"
            mongo.players.update_one({"user_id": uid}, {"$set": {"trucks": doc["trucks"], "gold": 5000, "balance": 500000}})
            state = s.get(f"{API}/game/state").json()
            trucks = state["player"]["trucks"]
            truck = trucks[0]
            if not truck.get("driver", {}).get("licensed", True):
                license_lost = True
                break
            # get any matching order
            matching = [o for o in state["orders"] if o["cargo_type"] == truck["cargo_type"]]
            if not matching:
                s.post(f"{API}/orders/refresh")
                continue
            order = matching[0]
            ra = s.post(f"{API}/orders/{order['id']}/accept", json={"truck_id": truck["id"]})
            if ra.status_code == 400 and "Führerschein" in ra.text:
                license_lost = True
                break
            if ra.status_code != 200:
                print(f"accept failed {ra.status_code}: {ra.text}")
                continue
            rs = s.post(f"{API}/trucks/{truck['id']}/skip")
            if rs.status_code != 200:
                print(f"skip failed {rs.status_code}: {rs.text}")
                continue
            summary = rs.json()["summary"]
            inc = summary.get("incident")
            if inc:
                incidents_seen += 1
                assert "id" in inc and "name" in inc
                assert "cost" in inc and "condition_dmg" in inc and "punkte" in inc
        assert incidents_seen >= 1 or license_lost, f"expected at least 1 incident in 30 aggressive trips, got {incidents_seen}"

    def test_license_lost_blocks_accept(self, mongo):
        s = requests.Session()
        uname = f"lic_{_rand()}"
        r = s.post(f"{API}/auth/register", json={"username": uname, "password": "test1234", "company_name": "LIC"})
        uid = r.json()["id"]
        s.get(f"{API}/game/state")
        # Directly set driver to unlicensed
        doc = _get_player_doc(mongo, uid)
        doc["trucks"][0]["driver"]["licensed"] = False
        doc["trucks"][0]["driver"]["punkte"] = 3
        mongo.players.update_one({"user_id": uid}, {"$set": {"trucks": doc["trucks"]}})
        state = s.get(f"{API}/game/state").json()
        truck = state["player"]["trucks"][0]
        order = next(o for o in state["orders"] if o["cargo_type"] == truck["cargo_type"])
        r = s.post(f"{API}/orders/{order['id']}/accept", json={"truck_id": truck["id"]})
        assert r.status_code == 400
        assert "Führerschein" in r.text
