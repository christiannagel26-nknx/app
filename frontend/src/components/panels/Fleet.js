import { useGame } from "@/context/GameContext";
import api, { extractError } from "@/api";
import { euro, num, fmtDuration } from "@/lib/format";
import { toast } from "sonner";
import { sfx } from "@/lib/sfx";
import {
  Truck,
  Wrench,
  Lightning,
  Package,
  UserGear,
  Coin,
  Trash,
} from "@phosphor-icons/react";

export default function Fleet() {
  const { state, refresh, constants } = useGame();
  const p = state.player;

  const buy = async (type) => {
    try {
      await api.post("/trucks/buy", { type });
      sfx.cash();
      toast.success("LKW gekauft");
      refresh();
    } catch (e) {
      sfx.error();
      toast.error(extractError(e));
    }
  };
  const upgrade = async (truckId, kind) => {
    try {
      await api.post(`/trucks/${truckId}/upgrade`, { kind });
      sfx.cash();
      toast.success(`${kind === "speed" ? "Geschwindigkeit" : "Kapazität"} verbessert`);
      refresh();
    } catch (e) {
      sfx.error();
      toast.error(extractError(e));
    }
  };
  const repair = async (truckId) => {
    try {
      const { data } = await api.post(`/trucks/${truckId}/repair`);
      sfx.cash();
      toast.success(`Repariert (${euro(data.cost)})`);
      refresh();
    } catch (e) {
      sfx.error();
      toast.error(extractError(e));
    }
  };
  const collect = async (truckId) => {
    try {
      const { data } = await api.post(`/trucks/${truckId}/collect`);
      sfx.cash();
      const s = data.summary;
      toast.success(`+ ${euro(s.net)} netto · +${s.xp_gain} XP${s.levels_gained ? " · LEVEL UP!" : ""}`);
      // Incident?
      if (s.incident) {
        setTimeout(() => {
          sfx.error();
          toast.error(`⚠ ${s.incident.name}: −${euro(s.incident_cost)}${s.incident.punkte ? ` · +${s.incident.punkte} Punkt` : ""}${s.incident.condition_dmg ? ` · −${s.incident.condition_dmg}% Zustand` : ""}`);
        }, 400);
      }
      // Partner event
      if (s.partner_event) {
        const pe = s.partner_event;
        setTimeout(() => {
          if (pe.completed_contract) {
            sfx.levelUp();
            toast.success(`🤝 Partner-Vertrag erfüllt! Bonus: ${euro(pe.bonus)} · Zufriedenheit ${pe.satisfaction}%`, { duration: 6000 });
          } else {
            toast.info(`🤝 Partner-Fortschritt: ${pe.completed} / ${pe.target}`);
          }
        }, 800);
      }
      if (s.levels_gained) {
        sfx.levelUp();
        window.dispatchEvent(new CustomEvent("spedition:levelup", { detail: s }));
      }
      refresh();
    } catch (e) {
      sfx.error();
      toast.error(extractError(e));
    }
  };
  const skip = async (truckId) => {
    if (!window.confirm("10 Gold ausgeben um Trip sofort zu beenden?")) return;
    try {
      const { data } = await api.post(`/trucks/${truckId}/skip`);
      sfx.cash();
      toast.success(`Sofort abgeschlossen · +${euro(data.summary.net)}`);
      refresh();
    } catch (e) {
      toast.error(extractError(e));
    }
  };
  const sell = async (truckId) => {
    if (!window.confirm("LKW verkaufen (50% Rückerstattung)?")) return;
    try {
      const { data } = await api.post(`/trucks/${truckId}/sell`);
      sfx.cash();
      toast.success(`LKW verkauft · +${euro(data.refund)}`);
      refresh();
    } catch (e) {
      toast.error(extractError(e));
    }
  };

  const truckTypes = constants?.truck_types || {};

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div>
        <div className="uc-label">Fuhrpark</div>
        <h1 className="text-3xl sm:text-4xl font-bold" style={{ fontFamily: "Space Grotesk" }}>
          Meine LKW · {p.trucks.length} / 5
        </h1>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {p.trucks.map((t) => (
          <div key={t.id} className="panel p-5" data-testid={`truck-card-${t.id}`}>
            <div className="flex items-start justify-between mb-3 gap-3">
              <div>
                <div className="uc-label flex items-center gap-2">
                  <Truck size={14} weight="duotone" />
                  {t.type_name}
                </div>
                <div className="font-bold text-lg mt-1" style={{ fontFamily: "Space Grotesk" }}>
                  #{t.id.slice(0, 6)}
                </div>
              </div>
              <div className="text-right space-y-1">
                {t.trip ? (
                  <span className="badge badge-amber">Unterwegs</span>
                ) : t.driver ? (
                  <span className="badge badge-green">Bereit</span>
                ) : (
                  <span className="badge badge-red">Kein Fahrer</span>
                )}
              </div>
            </div>

            <div className="grid grid-cols-3 gap-3 text-sm mb-4">
              <StatBlock label="Tempo" value={`${Math.round(t.speed_kmh)} km/h`} />
              <StatBlock label="Kapazität" value={`${Math.round(t.capacity)} t`} />
              <StatBlock label="Zustand" value={`${Math.round(t.condition)}%`} tone={t.condition < 40 ? "red" : "default"} />
            </div>

            {t.trip ? (
              <div className="border border-slate-800 p-3 rounded-sm bg-[#0f131c] mb-3">
                <div className="uc-label mb-1">
                  {t.trip.origin} → {t.trip.destination}
                </div>
                <div className="progress-bar mb-2">
                  <div className="progress-fill" style={{ width: `${(t.trip.progress || 0) * 100}%` }} />
                </div>
                <div className="flex justify-between text-xs text-slate-500">
                  <span>Rest {fmtDuration(t.trip.remaining_sec)}</span>
                  <span>{euro(t.trip.payout)} · {t.trip.cargo_item}</span>
                </div>
                <div className="mt-3 flex gap-2">
                  {t.trip.progress >= 1 ? (
                    <button
                      onClick={() => collect(t.id)}
                      className="btn-primary flex-1"
                      data-testid={`collect-${t.id}`}
                    >
                      Kassieren
                    </button>
                  ) : (
                    <>
                      <button className="btn-primary flex-1" disabled>
                        Läuft...
                      </button>
                      <button
                        onClick={() => skip(t.id)}
                        className="btn-secondary flex items-center gap-1"
                        data-testid={`skip-${t.id}`}
                      >
                        <Coin size={14} weight="fill" color="#ffb000" />
                        10
                      </button>
                    </>
                  )}
                </div>
              </div>
            ) : null}

            <div className="mb-3">
              <div className="uc-label mb-1">Fahrer</div>
              {t.driver ? (
                <div className={`flex items-center justify-between border rounded-sm p-2 bg-[#0f131c] ${t.driver.licensed === false ? "border-red-800" : "border-slate-800"}`}>
                  <div>
                    <div className="font-bold text-sm flex items-center gap-2" style={{ fontFamily: "Space Grotesk" }}>
                      {t.driver.name}
                      {t.driver.licensed === false && (
                        <span className="badge badge-red" data-testid={`no-license-${t.id}`}>Kein Führerschein</span>
                      )}
                      {(t.driver.punkte || 0) > 0 && t.driver.licensed !== false && (
                        <span className="badge badge-amber" data-testid={`punkte-${t.id}`}>{t.driver.punkte} Punkt{t.driver.punkte !== 1 ? "e" : ""}</span>
                      )}
                    </div>
                    <div className="text-xs text-slate-500">
                      {t.driver.style} · Erf. {t.driver.experience} · {euro(t.driver.wage)}/h
                    </div>
                  </div>
                  <UserGear size={22} weight="duotone" color="#94a3b8" />
                </div>
              ) : (
                <div className="text-xs text-red-400">Kein Fahrer zugewiesen (bei "Fahrer" einstellen)</div>
              )}
            </div>

            <div className="grid grid-cols-2 gap-2 mb-2">
              <UpgradeBtn
                label={`Tempo ${t.speed_upgrade}/5`}
                cost={t.upgrade_cost_speed}
                disabled={!!t.trip || t.speed_upgrade >= 5 || p.balance < t.upgrade_cost_speed}
                onClick={() => upgrade(t.id, "speed")}
                icon={Lightning}
                testid={`upgrade-speed-${t.id}`}
              />
              <UpgradeBtn
                label={`Kapazität ${t.capacity_upgrade}/5`}
                cost={t.upgrade_cost_capacity}
                disabled={!!t.trip || t.capacity_upgrade >= 5 || p.balance < t.upgrade_cost_capacity}
                onClick={() => upgrade(t.id, "capacity")}
                icon={Package}
                testid={`upgrade-capacity-${t.id}`}
              />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <button
                onClick={() => repair(t.id)}
                disabled={!!t.trip || t.condition >= 100}
                className="btn-secondary flex items-center justify-center gap-2"
                data-testid={`repair-${t.id}`}
              >
                <Wrench size={13} weight="bold" />
                Reparieren
              </button>
              <button
                onClick={() => sell(t.id)}
                disabled={!!t.trip || p.trucks.length <= 1}
                className="btn-danger flex items-center justify-center gap-2"
                data-testid={`sell-${t.id}`}
              >
                <Trash size={13} weight="bold" />
                Verkaufen
              </button>
            </div>
          </div>
        ))}
      </div>

      <div className="mt-8">
        <div className="uc-label">LKW-Markt</div>
        <h2 className="text-2xl font-bold mb-4" style={{ fontFamily: "Space Grotesk" }}>
          Neuer LKW
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-4">
          {Object.values(truckTypes).map((tt) => {
            const locked = p.level < tt.unlock_level;
            const affordable = p.balance >= tt.base_price;
            const full = p.trucks.length >= 5;
            return (
              <div key={tt.id} className="panel panel-hover p-4" data-testid={`buy-truck-${tt.id}`}>
                <div className="uc-label">{tt.name}</div>
                <div className="text-xs text-slate-500 mb-3">{tt.cargo_type}</div>
                <div className="text-sm space-y-1 mb-3">
                  <div>Tempo: <span className="text-amber-500">{tt.base_speed} km/h</span></div>
                  <div>Kap.: <span className="text-amber-500">{tt.base_capacity} t</span></div>
                  <div>Preis: <span className="text-amber-500">{euro(tt.base_price)}</span></div>
                </div>
                <button
                  className="btn-primary w-full text-xs"
                  disabled={locked || !affordable || full}
                  onClick={() => buy(tt.id)}
                >
                  {locked ? `Lvl ${tt.unlock_level}` : full ? "Voll" : !affordable ? "Zu teuer" : "Kaufen"}
                </button>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}

function StatBlock({ label, value, tone }) {
  return (
    <div>
      <div className="uc-label">{label}</div>
      <div
        className="font-bold text-sm"
        style={{
          fontFamily: "Space Grotesk",
          color: tone === "red" ? "#f87171" : "#f8fafc",
        }}
      >
        {value}
      </div>
    </div>
  );
}
function UpgradeBtn({ label, cost, disabled, onClick, icon: Icon, testid }) {
  return (
    <button
      onClick={onClick}
      disabled={disabled}
      className="btn-secondary flex items-center gap-2 justify-center"
      data-testid={testid}
    >
      <Icon size={13} weight="bold" />
      <span className="text-xs">
        {label} · {cost ? euro(cost) : "MAX"}
      </span>
    </button>
  );
}
