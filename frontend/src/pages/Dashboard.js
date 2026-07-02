import { useState } from "react";
import { useAuth } from "@/context/AuthContext";
import { useGame } from "@/context/GameContext";
import {
  House,
  Package,
  Truck,
  UserGear,
  MapTrifold,
  Trophy,
  Globe,
  SignOut,
  CoinVertical,
  Lightning,
  Handshake,
  Robot,
} from "@phosphor-icons/react";
import { euro, num } from "@/lib/format";
import Overview from "@/components/panels/Overview";
import Orders from "@/components/panels/Orders";
import Fleet from "@/components/panels/Fleet";
import Drivers from "@/components/panels/Drivers";
import MapPanel from "@/components/panels/MapPanel";
import Leaderboard from "@/components/panels/Leaderboard";
import World from "@/components/panels/World";
import Managers from "@/components/panels/Managers";
import Partners from "@/components/panels/Partners";
import LevelUpModal from "@/components/LevelUpModal";
import WorldPhaseBanner from "@/components/WorldPhaseBanner";
import { sfx } from "@/lib/sfx";

const TABS = [
  { id: "overview", label: "Übersicht", icon: House },
  { id: "orders", label: "Aufträge", icon: Package },
  { id: "fleet", label: "Flotte", icon: Truck },
  { id: "drivers", label: "Fahrer", icon: UserGear },
  { id: "managers", label: "Manager", icon: Robot },
  { id: "partners", label: "Partner", icon: Handshake },
  { id: "map", label: "Karte", icon: MapTrifold },
  { id: "world", label: "Länder", icon: Globe },
  { id: "leaderboard", label: "Rangliste", icon: Trophy },
];

export default function Dashboard() {
  const { user, logout } = useAuth();
  const { state } = useGame();
  const [tab, setTab] = useState("overview");

  if (!state) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <div className="uc-label">Lade Betrieb...</div>
      </div>
    );
  }

  const p = state.player;

  return (
    <div className="min-h-screen flex flex-col" data-testid="dashboard-page">
      {/* Top bar */}
      <header className="border-b border-slate-800 bg-[#0b0e14] sticky top-0 z-40">
        <div className="flex items-center justify-between px-4 sm:px-8 py-3 gap-4">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 flex items-center justify-center bg-amber-500 rounded-sm">
              <Truck size={22} weight="duotone" color="#000" />
            </div>
            <div>
              <div className="uc-label" style={{ color: "#64748b" }}>
                Spedition
              </div>
              <div
                className="font-bold text-sm tracking-wide"
                data-testid="topbar-company-name"
                style={{ fontFamily: "Space Grotesk" }}
              >
                {p.company_name}
              </div>
            </div>
          </div>

          <div className="flex items-center gap-3 sm:gap-6 flex-wrap justify-end">
            <WorldPhaseBanner />
            <Stat
              testid="topbar-balance"
              label="Guthaben"
              value={euro(p.balance)}
              tone="amber"
            />
            <Stat
              testid="topbar-gold"
              label="Gold"
              value={num(p.gold)}
              icon={<CoinVertical size={16} weight="fill" color="#ffb000" />}
            />
            <Stat
              testid="topbar-level"
              label="Level"
              value={p.level}
              icon={<Lightning size={16} weight="fill" color="#ffb000" />}
            />
            <div className="hidden sm:block min-w-[140px]">
              <div className="uc-label mb-1">
                XP {num(p.xp)} / {num(p.next_level_xp)}
              </div>
              <div className="progress-bar">
                <div
                  className="progress-fill"
                  style={{ width: `${Math.min(100, (p.xp / p.next_level_xp) * 100)}%` }}
                />
              </div>
            </div>
            <button
              className="btn-secondary flex items-center gap-2"
              onClick={() => {
                sfx.click();
                logout();
              }}
              data-testid="logout-btn"
            >
              <SignOut size={14} weight="bold" />
              <span className="hidden sm:inline">Abmelden</span>
            </button>
          </div>
        </div>
        {/* Tab bar */}
        <div className="flex overflow-x-auto px-2 sm:px-6 border-t border-slate-800/60">
          {TABS.map((t) => {
            const Icon = t.icon;
            return (
              <button
                key={t.id}
                onClick={() => {
                  sfx.click();
                  setTab(t.id);
                }}
                className={`tab-btn ${tab === t.id ? "active" : ""}`}
                data-testid={`tab-${t.id}`}
              >
                <Icon size={16} weight="duotone" />
                <span>{t.label}</span>
              </button>
            );
          })}
        </div>
      </header>

      <main className="flex-1 p-4 sm:p-8">
        {tab === "overview" && <Overview />}
        {tab === "orders" && <Orders />}
        {tab === "fleet" && <Fleet />}
        {tab === "drivers" && <Drivers />}
        {tab === "managers" && <Managers />}
        {tab === "partners" && <Partners />}
        {tab === "map" && <MapPanel />}
        {tab === "world" && <World />}
        {tab === "leaderboard" && <Leaderboard />}
      </main>

      <LevelUpModal />

      <footer className="border-t border-slate-800 py-3 px-6 text-center uc-label" style={{ color: "#475569" }}>
        Willkommen, {user?.username} · Spedition Tycoon v2.4
      </footer>
    </div>
  );
}

function Stat({ label, value, icon, tone, testid }) {
  return (
    <div className="text-right" data-testid={testid}>
      <div className="uc-label flex items-center gap-1 justify-end">
        {icon}
        <span>{label}</span>
      </div>
      <div
        className="font-bold"
        style={{
          fontFamily: "Space Grotesk",
          color: tone === "amber" ? "#ffb000" : "#f8fafc",
          fontSize: "1.05rem",
          letterSpacing: "-0.01em",
        }}
      >
        {value}
      </div>
    </div>
  );
}
