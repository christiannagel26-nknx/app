# Spedition Tycoon — PRD

## Original Problem Statement
Browser-based truck logistics tycoon game (asynchronous multiplayer, German only). Users found a trucking company, accept freight orders, dispatch trucks with drivers on real-time trips across 8 European countries, earn money, level up, buy/upgrade trucks, hire drivers, unlock new markets, and compete on a global leaderboard.

Original spec used Node/Express/SQLite/Vanilla JS. This implementation targets **React + FastAPI + MongoDB** per user's explicit choice.

## User Personas
- **Casual player** – short sessions, wants clear next actions (accept order → collect payout → upgrade).
- **Mid-core optimizer** – studies routes, upgrades and driver risk, chases the leaderboard.

## Core Requirements (Static)
- Deutsche Sprache throughout · dark petrol/asphalt theme with amber accents.
- All game logic server-side, JSON API only, client is a display.
- Anti-cheat: no client-side money/xp; deterministic trip completion by server timestamps.
- Real cities & distances (haversine) across DE/AT/CH/NL/CZ/PL/FR/IT.
- 5 truck types matched to 5 cargo types.
- Level unlocks: L2 reefer, L3 tipper + country unlocks, L4 tanker, L6 lowloader.

## What's Implemented (MVP – 2026-02)
- **Auth:** username+password with bcrypt, HttpOnly JWT cookie (30d), honeypot, brute-force lockout (5 attempts / 15 min, keyed by username to survive K8s ingress).
- **Player state:** balance, gold, xp, level, deliveries_total, revenue_total, profit_total, trucks, unlocked countries/cities.
- **Orders:** auto-generated pool of up to 12 open orders (12% Eilauftrag chance, +40% payout, 5-min expiry). Refresh endpoint. Accept requires matching cargo_type + free truck with driver + condition ≥ 15%.
- **Trips:** Server-side simulation. Duration = distance/15 km-per-sec × 1.15 × (base 90 / truck speed). Minimum 20s. Payout - fuel (0.35 €/km) - driver wage (relative to duration). Wear = 0.8 % per 100 km. Collect endpoint pays out + XP + auto-gold every 10 deliveries + auto-levelup with +2 gold. Skip-with-gold (10 gold) closes trip immediately.
- **Trucks:** Buy (respects level + max 5), upgrade Tempo/Kapazität (5 stages each, +8% / +15% per stage, +50% cost per stage), repair (200 €/%), sell (50% refund, blocked if only truck or on trip).
- **Drivers:** 5-slot market with license/experience/style/risk/wage. Hire = handgeld (wage × 40) + assign to truck.
- **World:** 8 countries with real coordinates. Unlock country (25.000 €, L3+) auto-adds first city. Unlock city (8.000 €).
- **Gold loan:** 1 gold → 5000 € instant, zinsfrei.
- **Leaderboard:** sortable by Level / Gewinn / Lieferungen.
- **Live map:** Leaflet + CARTO Dark Matter tiles, city dots (amber if unlocked), animated truck markers with client-side interpolation between server snapshots (3s poll).
- **UI/UX:** Dashboard mit Top-Bar (metrics), Tabs, Toaster, Konfetti auf Level-Up, hoch-zählende Zustände, SFX (Web Audio API), Space Grotesk + JetBrains Mono, Phosphor Icons.

## Backlog / Deferred (P1)
- **Manager idle-mechanic** (auto-tours alle 3 min, 75 % payout, max 5 manager, 4h Puffer).
- **Business partners / Vertragssystem** (6 Partner mit Stufen, 30 % Bonus-Aufträge, Zufriedenheit).
- **Bank & Kredit** (25/50/100/250k @ 35 % Zins, automatische Tilgung von 35 % pro Lieferung).
- **Welt-Ereignisse** (server-wide Dieselpreis-Phasen etc.) & Staus/JAM auf laufenden Fahrten.
- **Fahrer-Ereignisse** (Zwischenfälle, Ruhepausen 30 s nach 70 s Fahrt, Gehaltserhöhung nach 12 Fahrten, Punkte-System, Diebstahl, Versicherung).
- **Tutorial** (Guided Onboarding).
- **Admin-Konsole** (/_leitstand).

## P2 Nice-to-have
- Mobile Layout Polish, DSGVO/Impressum, Systemd-Dienst, Domain+HTTPS, Gold-Shop-Integration (Paddle/Lemon Squeezy).

## Files Changed / Created (2026-02)
- backend: `server.py` (routes, startup), `auth.py` (bcrypt+JWT), `game_data.py` (static), `game_logic.py` (mechanics)
- frontend: routes + AuthContext + GameContext + pages (Login, Register, Dashboard) + panels (Overview, Orders, Fleet, Drivers, MapPanel, World, Leaderboard) + LevelUpModal + lib (sfx, format, api)
- theme: full CSS rewrite (`index.css`) with amber/petrol tokens

## Known Non-Blockers
- Occasionally initial refresh generates 11 (not 12) orders due to first-run race between `_refresh_orders_if_needed` and initial `state` fetch; next state call fills to 12.
- CORS is currently `*`; must be locked to production domain before deploy.
- No email flow (username-only registration).
