import { useGame } from "@/context/GameContext";
import { euro, num, fmtDuration } from "@/lib/format";
import { Truck, TrendUp, Package, Coin } from "@phosphor-icons/react";

export default function Overview() {
  const { state } = useGame();
  const p = state.player;
  const activeTrucks = p.trucks.filter((t) => t.trip);
  const idleTrucks = p.trucks.filter((t) => !t.trip);

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div>
        <div className="uc-label">Zentrale</div>
        <h1 className="text-3xl sm:text-4xl font-bold mt-1" style={{ fontFamily: "Space Grotesk" }}>
          Betriebsübersicht
        </h1>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <BigStat testid="stat-fleet" label="Flotte" value={`${p.trucks.length} / 5`} icon={Truck} />
        <BigStat testid="stat-active" label="Unterwegs" value={`${activeTrucks.length}`} icon={Truck} tone="amber" />
        <BigStat testid="stat-deliveries" label="Lieferungen" value={num(p.deliveries_total)} icon={Package} />
        <BigStat testid="stat-profit" label="Gewinn (gesamt)" value={euro(p.profit_total)} icon={TrendUp} tone="amber" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="panel p-6 lg:col-span-2">
          <div className="flex items-center justify-between mb-4">
            <div>
              <div className="uc-label">Aktive Touren</div>
              <h2 className="text-xl font-bold mt-1" style={{ fontFamily: "Space Grotesk" }}>
                Live-Betrieb
              </h2>
            </div>
            <div className="badge badge-amber">{activeTrucks.length} aktiv</div>
          </div>
          {activeTrucks.length === 0 && (
            <div className="text-sm text-slate-500 py-8 text-center">
              Keine Fahrten laufen gerade. Nimm einen Auftrag an!
            </div>
          )}
          <div className="space-y-3">
            {activeTrucks.map((t) => (
              <ActiveRow key={t.id} truck={t} />
            ))}
          </div>
        </div>

        <div className="panel p-6">
          <div className="uc-label">Firma</div>
          <h2 className="text-xl font-bold mt-1 mb-4" style={{ fontFamily: "Space Grotesk" }}>
            Kennzahlen
          </h2>
          <div className="space-y-3 text-sm">
            <Row label="Firma" value={p.company_name} />
            <Row label="Level" value={p.level} />
            <Row label="XP" value={`${num(p.xp)} / ${num(p.next_level_xp)}`} />
            <Row label="Guthaben" value={euro(p.balance)} highlight />
            <Row label="Gold" value={num(p.gold)} highlight />
            <Row label="Umsatz gesamt" value={euro(p.revenue_total)} />
            <Row label="Freie LKW" value={`${idleTrucks.length} / ${p.trucks.length}`} />
            <Row label="Länder" value={`${p.unlocked_countries.length}`} />
            <Row label="Städte" value={`${p.unlocked_cities.length}`} />
          </div>
        </div>
      </div>
    </div>
  );
}

function ActiveRow({ truck }) {
  const t = truck.trip;
  const percent = Math.round((t.progress || 0) * 100);
  return (
    <div
      className="border border-slate-800 p-4 rounded-sm bg-[#0f131c]"
      data-testid={`active-truck-${truck.id}`}
    >
      <div className="flex items-center justify-between mb-2 flex-wrap gap-2">
        <div>
          <div className="uc-label">{truck.type_name}</div>
          <div className="font-bold" style={{ fontFamily: "Space Grotesk" }}>
            {t.origin} → {t.destination}
          </div>
        </div>
        <div className="text-right">
          <div className="uc-label">Vergütung</div>
          <div className="metric" style={{ fontSize: "1.1rem" }}>{euro(t.payout)}</div>
        </div>
      </div>
      <div className="progress-bar mb-2">
        <div className="progress-fill" style={{ width: `${percent}%` }} />
      </div>
      <div className="flex justify-between text-xs text-slate-500">
        <span>
          {percent}% · {t.cargo_item} ({t.cargo_name})
        </span>
        <span>Ankunft in {fmtDuration(t.remaining_sec)}</span>
      </div>
    </div>
  );
}

function Row({ label, value, highlight }) {
  return (
    <div className="flex items-center justify-between border-b border-slate-800/60 pb-2">
      <span className="uc-label">{label}</span>
      <span
        className={`font-bold ${highlight ? "text-amber-500" : "text-slate-200"}`}
        style={{ fontFamily: "Space Grotesk" }}
      >
        {value}
      </span>
    </div>
  );
}

function BigStat({ label, value, icon: Icon, tone, testid }) {
  return (
    <div className="panel panel-hover p-5" data-testid={testid}>
      <div className="flex items-center justify-between mb-3">
        <span className="uc-label">{label}</span>
        <Icon size={18} weight="duotone" color={tone === "amber" ? "#ffb000" : "#64748b"} />
      </div>
      <div
        className={`font-bold text-2xl ${tone === "amber" ? "text-amber-500" : "text-white"}`}
        style={{ fontFamily: "Space Grotesk", letterSpacing: "-0.02em" }}
      >
        {value}
      </div>
    </div>
  );
}
