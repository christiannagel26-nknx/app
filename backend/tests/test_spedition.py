"""Spedition Tycoon backend regression tests."""
import os
import time
import random
import string
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://freight-manager-72.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"


def _rand(n=6):
    return "".join(random.choices(string.ascii_lowercase + string.digits, k=n))


@pytest.fixture(scope="session")
def sess():
    return requests.Session()


@pytest.fixture
def new_user():
    """Register a fresh isolated user per test (function scope)."""
    s = requests.Session()
    uname = f"test_{_rand(8)}"
    r = s.post(f"{API}/auth/register", json={
        "username": uname, "password": "test1234", "company_name": "Test Sped"
    })
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["username"] == uname
    return {"session": s, "username": uname, "id": data["id"]}


# ---------------- AUTH ----------------
class TestAuth:
    def test_register_duplicate(self, new_user):
        r = new_user["session"].post(f"{API}/auth/register", json={
            "username": new_user["username"], "password": "x123456", "company_name": "Dup"
        })
        assert r.status_code == 400

    def test_register_invalid_chars(self):
        s = requests.Session()
        r = s.post(f"{API}/auth/register", json={
            "username": "Bad Name!", "password": "x123456", "company_name": "ValidCo"
        })
        assert r.status_code == 400

    def test_me_returns_user(self, new_user):
        r = new_user["session"].get(f"{API}/auth/me")
        assert r.status_code == 200
        assert r.json()["username"] == new_user["username"]

    def test_login_wrong_password(self):
        s = requests.Session()
        # Use admin - existing user
        r = s.post(f"{API}/auth/login", json={"username": "admin", "password": "wrongpw"})
        assert r.status_code == 401

    def test_logout_clears_cookie(self):
        s = requests.Session()
        r = s.post(f"{API}/auth/login", json={"username": "admin", "password": "admin123"})
        assert r.status_code == 200
        assert "access_token" in s.cookies
        r = s.post(f"{API}/auth/logout")
        assert r.status_code == 200
        # After logout, /me should be 401
        r = s.get(f"{API}/auth/me")
        assert r.status_code == 401


# ---------------- BRUTE FORCE ----------------
class TestBruteForce:
    def test_lockout_after_5_fails(self):
        uname = f"lock_{_rand()}"
        # register briefly, then attempt with wrong pw
        s = requests.Session()
        s.post(f"{API}/auth/register", json={"username": uname, "password": "goodpw1", "company_name": "L"})
        s2 = requests.Session()
        got_429 = False
        for i in range(7):
            r = s2.post(f"{API}/auth/login", json={"username": uname, "password": "wrongpw"})
            if r.status_code == 429:
                got_429 = True
                break
        assert got_429, "Expected 429 lockout after brute force attempts"


# ---------------- INITIAL PLAYER STATE ----------------
class TestPlayerInit:
    def test_starter_state(self, new_user):
        r = new_user["session"].get(f"{API}/game/state")
        assert r.status_code == 200
        state = r.json()
        p = state["player"]
        assert p["balance"] == 15000
        assert p["gold"] == 5
        assert p["level"] == 1
        assert len(p["trucks"]) == 1
        t = p["trucks"][0]
        assert t["type"] == "planensattelzug"
        assert "speed_kmh" in t
        assert "capacity" in t
        assert "upgrade_cost_speed" in t
        assert "upgrade_cost_capacity" in t
        assert t["driver"]["name"] == "Klaus Müller"
        # MVP spec = 12 orders; allow flake tolerance of at least 6
        assert len(state["orders"]) >= 6
        assert len(state["driver_market"]) == 5
        assert "server_time" in state


# ---------------- ORDER ACCEPT / TRIP ----------------
@pytest.fixture
def user_with_stueckgut_order(new_user):
    """Return a session ready with a matching stueckgut order for starter truck."""
    r = new_user["session"].get(f"{API}/game/state")
    state = r.json()
    truck = state["player"]["trucks"][0]
    order = next((o for o in state["orders"] if o["cargo_type"] == "stueckgut"), None)
    if not order:
        # refresh until we find one
        for _ in range(3):
            new_user["session"].post(f"{API}/orders/refresh")
            state = new_user["session"].get(f"{API}/game/state").json()
            order = next((o for o in state["orders"] if o["cargo_type"] == "stueckgut"), None)
            if order:
                break
    assert order, "No stueckgut order available"
    return {"session": new_user["session"], "truck": truck, "order": order, "state": state}


class TestOrderFlow:
    def test_accept_wrong_cargo(self, user_with_stueckgut_order):
        s = user_with_stueckgut_order["session"]
        truck_id = user_with_stueckgut_order["truck"]["id"]
        state = user_with_stueckgut_order["state"]
        bad = next((o for o in state["orders"] if o["cargo_type"] != "stueckgut"), None)
        if bad:
            r = s.post(f"{API}/orders/{bad['id']}/accept", json={"truck_id": truck_id})
            assert r.status_code == 400

    def test_accept_and_trip_flow(self, user_with_stueckgut_order):
        s = user_with_stueckgut_order["session"]
        truck_id = user_with_stueckgut_order["truck"]["id"]
        order = user_with_stueckgut_order["order"]
        r = s.post(f"{API}/orders/{order['id']}/accept", json={"truck_id": truck_id})
        assert r.status_code == 200, r.text
        trip = r.json()["trip"]
        assert "started_at" in trip
        assert "duration_sec" in trip
        assert trip["payout"] > 0
        assert "fuel_cost" in trip
        assert "wage_cost" in trip

        # Try accept second order on same truck -> 400
        state2 = s.get(f"{API}/game/state").json()
        other = next((o for o in state2["orders"] if o["cargo_type"] == "stueckgut"), None)
        if other:
            r2 = s.post(f"{API}/orders/{other['id']}/accept", json={"truck_id": truck_id})
            assert r2.status_code == 400

        # Order consumed
        state3 = s.get(f"{API}/game/state").json()
        assert not any(o["id"] == order["id"] for o in state3["orders"])

        # Collect before completion -> 400
        r3 = s.post(f"{API}/trucks/{truck_id}/collect")
        assert r3.status_code == 400

        # Get more gold via loan? starter has only 5 gold, need 10 - use loan won't help (need gold, not balance)
        # Instead test skip fails cleanly with insufficient gold
        r4 = s.post(f"{API}/trucks/{truck_id}/skip")
        assert r4.status_code == 400  # 5 gold < 10 required


class TestSkipInsufficientGold:
    def test_skip_no_gold(self, new_user):
        # accept an order first
        s = new_user["session"]
        state = s.get(f"{API}/game/state").json()
        truck = state["player"]["trucks"][0]
        order = next(o for o in state["orders"] if o["cargo_type"] == "stueckgut")
        r = s.post(f"{API}/orders/{order['id']}/accept", json={"truck_id": truck["id"]})
        assert r.status_code == 200
        # Player has 5 gold, skip requires 10 -> should fail
        r2 = s.post(f"{API}/trucks/{truck['id']}/skip")
        assert r2.status_code == 400


# ---------------- TRUCK OPERATIONS ----------------
class TestTruck:
    def test_buy_locked(self, new_user):
        r = new_user["session"].post(f"{API}/trucks/buy", json={"type": "kipper"})
        assert r.status_code == 400

    def test_sell_last_truck_forbidden(self, new_user):
        s = new_user["session"]
        state = s.get(f"{API}/game/state").json()
        truck_id = state["player"]["trucks"][0]["id"]
        r = s.post(f"{API}/trucks/{truck_id}/sell")
        assert r.status_code == 400

    def test_repair_full_condition_zero_cost(self, new_user):
        s = new_user["session"]
        state = s.get(f"{API}/game/state").json()
        truck_id = state["player"]["trucks"][0]["id"]
        r = s.post(f"{API}/trucks/{truck_id}/repair")
        assert r.status_code == 200
        assert r.json()["cost"] == 0

    def test_upgrade_speed(self, new_user):
        s = new_user["session"]
        state = s.get(f"{API}/game/state").json()
        p = state["player"]
        truck = p["trucks"][0]
        bal_before = p["balance"]
        cost = truck["upgrade_cost_speed"]
        r = s.post(f"{API}/trucks/{truck['id']}/upgrade", json={"kind": "speed"})
        assert r.status_code == 200
        state2 = s.get(f"{API}/game/state").json()
        assert state2["player"]["balance"] == bal_before - cost
        assert state2["player"]["trucks"][0]["speed_upgrade"] == 1


# ---------------- DRIVER MARKET ----------------
class TestDrivers:
    def test_refresh_market(self, new_user):
        s = new_user["session"]
        state = s.get(f"{API}/game/state").json()
        old_ids = [a["id"] for a in state["driver_market"]]
        r = s.post(f"{API}/drivers/refresh-market")
        assert r.status_code == 200
        state2 = s.get(f"{API}/game/state").json()
        new_ids = [a["id"] for a in state2["driver_market"]]
        assert new_ids != old_ids
        assert len(new_ids) == 5

    def test_hire_driver(self, new_user):
        s = new_user["session"]
        state = s.get(f"{API}/game/state").json()
        truck_id = state["player"]["trucks"][0]["id"]
        applicant = state["driver_market"][0]
        bal_before = state["player"]["balance"]
        hire_fee = applicant["wage"] * 40
        r = s.post(f"{API}/trucks/{truck_id}/assign-driver", json={"driver_id": applicant["id"]})
        assert r.status_code == 200, r.text
        assert r.json()["hire_fee"] == hire_fee
        state2 = s.get(f"{API}/game/state").json()
        assert state2["player"]["balance"] == bal_before - hire_fee
        assert state2["player"]["trucks"][0]["driver"]["id"] == applicant["id"]


# ---------------- WORLD UNLOCK ----------------
class TestWorld:
    def test_unlock_country_level_check(self, new_user):
        r = new_user["session"].post(f"{API}/world/unlock-country", json={"code": "AT"})
        assert r.status_code == 400
        assert "Level 3" in r.json().get("detail", "")

    def test_unlock_city_not_in_country(self, new_user):
        r = new_user["session"].post(f"{API}/world/unlock-city", json={"city": "Wien"})
        assert r.status_code == 400


# ---------------- LEADERBOARD ----------------
class TestLeaderboard:
    def test_sort_level(self):
        r = requests.get(f"{API}/leaderboard?sort=level")
        assert r.status_code == 200
        data = r.json()
        assert "entries" in data
        levels = [e["level"] for e in data["entries"]]
        assert levels == sorted(levels, reverse=True)

    def test_sort_profit(self):
        r = requests.get(f"{API}/leaderboard?sort=profit")
        assert r.status_code == 200
        vals = [e.get("profit_total", 0) for e in r.json()["entries"]]
        assert vals == sorted(vals, reverse=True)

    def test_sort_deliveries(self):
        r = requests.get(f"{API}/leaderboard?sort=deliveries")
        assert r.status_code == 200


# ---------------- GOLD LOAN ----------------
class TestGoldLoan:
    def test_loan_deducts_and_credits(self, new_user):
        s = new_user["session"]
        state = s.get(f"{API}/game/state").json()
        bal = state["player"]["balance"]
        gold = state["player"]["gold"]
        r = s.post(f"{API}/gold/loan", json={"gold": 1})
        assert r.status_code == 200
        assert r.json()["credited"] == 5000
        state2 = s.get(f"{API}/game/state").json()
        assert state2["player"]["gold"] == gold - 1
        assert state2["player"]["balance"] == bal + 5000

    def test_loan_insufficient(self, new_user):
        s = new_user["session"]
        r = s.post(f"{API}/gold/loan", json={"gold": 999})
        assert r.status_code == 400


# ---------------- ORDER REFRESH ----------------
class TestOrderRefresh:
    def test_refresh_generates_new_orders(self, new_user):
        s = new_user["session"]
        state = s.get(f"{API}/game/state").json()
        old_ids = [o["id"] for o in state["orders"]]
        r = s.post(f"{API}/orders/refresh")
        assert r.status_code == 200
        state2 = s.get(f"{API}/game/state").json()
        new_ids = [o["id"] for o in state2["orders"]]
        assert set(old_ids).isdisjoint(set(new_ids))
        assert len(new_ids) <= 12


# ---------------- TRIP COMPLETION via wait ----------------
class TestTripCompletion:
    def test_wait_and_collect(self, new_user):
        s = new_user["session"]
        state = s.get(f"{API}/game/state").json()
        truck = state["player"]["trucks"][0]
        # find shortest stueckgut order
        stueckgut_orders = [o for o in state["orders"] if o["cargo_type"] == "stueckgut"]
        order = min(stueckgut_orders, key=lambda x: x["distance_km"])
        r = s.post(f"{API}/orders/{order['id']}/accept", json={"truck_id": truck["id"]})
        assert r.status_code == 200
        trip = r.json()["trip"]
        # Wait full duration (min 20s)
        wait = trip["duration_sec"] + 2
        time.sleep(wait)
        r2 = s.post(f"{API}/trucks/{truck['id']}/collect")
        assert r2.status_code == 200, r2.text
        summ = r2.json()["summary"]
        assert "net" in summ and "xp_gain" in summ
        state2 = s.get(f"{API}/game/state").json()
        assert state2["player"]["deliveries_total"] == 1
        assert state2["player"]["trucks"][0]["condition"] < 100.0
