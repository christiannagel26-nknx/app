"""Static game data for Spedition Tycoon."""

# 8 Countries with major cities and real coordinates
COUNTRIES = {
    "DE": {
        "name": "Deutschland",
        "flag": "🇩🇪",
        "cities": {
            "Berlin": (52.5200, 13.4050),
            "Hamburg": (53.5511, 9.9937),
            "München": (48.1351, 11.5820),
            "Köln": (50.9375, 6.9603),
            "Frankfurt": (50.1109, 8.6821),
            "Stuttgart": (48.7758, 9.1829),
            "Dortmund": (51.5136, 7.4653),
            "Leipzig": (51.3397, 12.3731),
        },
    },
    "AT": {
        "name": "Österreich",
        "flag": "🇦🇹",
        "cities": {
            "Wien": (48.2082, 16.3738),
            "Salzburg": (47.8095, 13.0550),
            "Graz": (47.0707, 15.4395),
            "Innsbruck": (47.2692, 11.4041),
        },
    },
    "CH": {
        "name": "Schweiz",
        "flag": "🇨🇭",
        "cities": {
            "Zürich": (47.3769, 8.5417),
            "Bern": (46.9480, 7.4474),
            "Genf": (46.2044, 6.1432),
            "Basel": (47.5596, 7.5886),
        },
    },
    "NL": {
        "name": "Niederlande",
        "flag": "🇳🇱",
        "cities": {
            "Amsterdam": (52.3676, 4.9041),
            "Rotterdam": (51.9244, 4.4777),
            "Utrecht": (52.0907, 5.1214),
            "Eindhoven": (51.4416, 5.4697),
        },
    },
    "CZ": {
        "name": "Tschechien",
        "flag": "🇨🇿",
        "cities": {
            "Prag": (50.0755, 14.4378),
            "Brno": (49.1951, 16.6068),
            "Ostrava": (49.8209, 18.2625),
        },
    },
    "PL": {
        "name": "Polen",
        "flag": "🇵🇱",
        "cities": {
            "Warschau": (52.2297, 21.0122),
            "Krakau": (50.0647, 19.9450),
            "Breslau": (51.1079, 17.0385),
            "Poznań": (52.4064, 16.9252),
        },
    },
    "FR": {
        "name": "Frankreich",
        "flag": "🇫🇷",
        "cities": {
            "Paris": (48.8566, 2.3522),
            "Lyon": (45.7640, 4.8357),
            "Marseille": (43.2965, 5.3698),
            "Strasbourg": (48.5734, 7.7521),
        },
    },
    "IT": {
        "name": "Italien",
        "flag": "🇮🇹",
        "cities": {
            "Rom": (41.9028, 12.4964),
            "Mailand": (45.4642, 9.1900),
            "Neapel": (40.8518, 14.2681),
            "Turin": (45.0703, 7.6869),
        },
    },
}


def all_cities():
    """Return a dict city_name -> (country_code, lat, lon)."""
    result = {}
    for code, data in COUNTRIES.items():
        for name, coords in data["cities"].items():
            result[name] = (code, coords[0], coords[1])
    return result


# 5 truck types with attributes
TRUCK_TYPES = {
    "planensattelzug": {
        "id": "planensattelzug",
        "name": "Planensattelzug",
        "cargo_type": "stueckgut",
        "unlock_level": 1,
        "base_price": 30000,
        "base_capacity": 24,  # tons
        "base_speed": 90,  # km/h
        "icon": "Truck",
    },
    "kuehlsattelzug": {
        "id": "kuehlsattelzug",
        "name": "Kühlsattelzug",
        "cargo_type": "kuehlfracht",
        "unlock_level": 2,
        "base_price": 45000,
        "base_capacity": 22,
        "base_speed": 88,
        "icon": "Snowflake",
    },
    "kipper": {
        "id": "kipper",
        "name": "Kipper",
        "cargo_type": "schuettgut",
        "unlock_level": 3,
        "base_price": 40000,
        "base_capacity": 30,
        "base_speed": 82,
        "icon": "Truck",
    },
    "tanksattelzug": {
        "id": "tanksattelzug",
        "name": "Tanksattelzug",
        "cargo_type": "fluessigfracht",
        "unlock_level": 4,
        "base_price": 60000,
        "base_capacity": 28,
        "base_speed": 85,
        "icon": "Drop",
    },
    "tieflader": {
        "id": "tieflader",
        "name": "Tieflader",
        "cargo_type": "schwertransport",
        "unlock_level": 6,
        "base_price": 90000,
        "base_capacity": 50,
        "base_speed": 75,
        "icon": "TruckTrailer",
    },
}


CARGO_TYPES = {
    "stueckgut": {
        "id": "stueckgut",
        "name": "Stückgut",
        "items": ["Paletten", "Elektronik", "Textilien", "Maschinenteile", "Konsumgüter"],
        "rate_per_km": 2.4,
    },
    "kuehlfracht": {
        "id": "kuehlfracht",
        "name": "Kühlfracht",
        "items": ["Lebensmittel", "Pharma", "Milchprodukte", "Tiefkühlkost", "Impfstoffe"],
        "rate_per_km": 3.2,
    },
    "schuettgut": {
        "id": "schuettgut",
        "name": "Schüttgut",
        "items": ["Kies", "Sand", "Getreide", "Kohle", "Zement"],
        "rate_per_km": 2.0,
    },
    "fluessigfracht": {
        "id": "fluessigfracht",
        "name": "Flüssigfracht",
        "items": ["Kraftstoff", "Chemie", "Milch", "Bier", "Öl"],
        "rate_per_km": 3.5,
    },
    "schwertransport": {
        "id": "schwertransport",
        "name": "Schwertransport",
        "items": ["Baumaschinen", "Windrad-Rotor", "Trafo", "Yacht", "Kranteil"],
        "rate_per_km": 5.2,
    },
}


# Config
GAME_CONFIG = {
    "starting_balance": 15000,
    "starting_gold": 5,
    "starting_country": "DE",
    "starting_cities": ["Berlin", "Hamburg", "München", "Köln"],
    "max_trucks": 5,
    "km_per_sec": 15.0,  # kilometers per real second
    "time_stretch": 1.15,
    "fuel_cost_per_km": 0.35,
    "driver_wage_per_hour": 15.0,
    "wear_per_100km": 0.8,  # % condition drop
    "repair_cost_per_percent": 200,
    "xp_divisor": 12,
    "level_xp_base": 1000,
    "gold_per_10_deliveries": 1,
    "gold_per_level": 2,
    "upgrade_max_stage": 5,
    "upgrade_speed_bonus_per_stage": 0.08,  # +8% speed
    "upgrade_capacity_bonus_per_stage": 0.15,  # +15% capacity
    "upgrade_cost_multiplier": 1.5,  # per stage
    "country_unlock_fee": 25000,
    "city_unlock_fee": 8000,
    "max_open_orders": 12,
    "driver_market_size": 5,
    "sell_truck_ratio": 0.5,
}


DRIVER_NAMES = [
    "Klaus Müller", "Hans Schmidt", "Bernd Weber", "Frank Wagner", "Uwe Becker",
    "Jürgen Fischer", "Dieter Hoffmann", "Manfred Schulz", "Karl Bauer", "Werner Koch",
    "Andrzej Kowalski", "Piotr Nowak", "Marek Wiśniewski", "Jan Kaczmarek",
    "Luigi Rossi", "Marco Bianchi", "Giovanni Ferrari", "Antonio Esposito",
    "Pierre Dubois", "Jacques Martin", "Michel Bernard", "Laurent Petit",
    "Jan van Dijk", "Peter de Vries", "Kees Jansen",
    "Franz Huber", "Josef Gruber", "Stefan Wagner",
]

DRIVER_STYLES = ["aggressiv", "normal", "sparsam"]
