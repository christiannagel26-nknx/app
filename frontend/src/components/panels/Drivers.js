import { useGame } from "@/context/GameContext";
import api, { extractError } from "@/api";
import { euro } from "@/lib/format";
import { toast } from "sonner";
import { sfx } from "@/lib/sfx";
import { UserGear, ArrowClockwise, Warning } from "@phosphor-icons/react";
import { useState } from "react";

export default function Drivers() {
  const { state, refresh } = useGame();
  const p = state.player;
  const [assignFor, setAssignFor] = useState(null); // driver id -> truck picker

  const refreshMarket = async () => {
    try {
      await api.post("/drivers/refresh-market");
      sfx.click();
      toast.success("Fahrermarkt aktualisiert");
      refresh();
    } catch (e) {
      toast.error(extractError(e));
    }
  };

  const hire = async (driverId, truckId) => {
    try {
      const { data } = await api.post(`/trucks/${truckId}/assign-driver`, { driver_id: driverId });
      sfx.cash();
      toast.success(`Fahrer eingestellt · Handgeld ${euro(data.hire_fee)}`);
      setAssignFor(null);
      refresh();
    } catch (e) {
      sfx.error();
      toast.error(extractError(e));
    }
  };

  const idleTrucks = p.trucks.filter((t) => !t.trip);

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div className="flex items-end justify-between flex-wrap gap-4">
        <div>
          <div className="uc-label">Personal</div>
          <h1 className="text-3xl sm:text-4xl font-bold" style={{ fontFamily: "Space Grotesk" }}>
            Fahrermarkt
          </h1>
        </div>
        <button className="btn-secondary flex items-center gap-2" onClick={refreshMarket} data-testid="refresh-market-btn">
          <ArrowClockwise size={14} weight="bold" />
          Neue Bewerber
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {state.driver_market.map((d) => {
          const hireFee = d.wage * 40;
          return (
            <div key={d.id} className="panel p-5" data-testid={`applicant-${d.id}`}>
              <div className="flex items-start justify-between mb-3">
                <div>
                  <div className="uc-label">Bewerber</div>
                  <div className="font-bold text-lg mt-1" style={{ fontFamily: "Space Grotesk" }}>
                    {d.name}
                  </div>
                </div>
                <UserGear size={28} weight="duotone" color="#ffb000" />
              </div>
              <div className="space-y-1 text-sm mb-3">
                <Row label="Führerschein" value={d.license_class} />
                <Row label="Erfahrung" value={`${d.experience} J.`} />
                <Row label="Fahrstil" value={d.style} tone={d.style === "aggressiv" ? "red" : d.style === "sparsam" ? "green" : "default"} />
                <Row label="Risiko" value={"★".repeat(d.risk) + "☆".repeat(5 - d.risk)} tone={d.risk >= 4 ? "red" : "default"} />
                <Row label="Lohn" value={`${euro(d.wage)}/h`} />
                <Row label="Handgeld" value={euro(hireFee)} tone="amber" />
              </div>
              {d.risk >= 4 && (
                <div className="text-xs text-red-400 flex items-center gap-1 mb-2">
                  <Warning size={13} weight="bold" />
                  Hohes Risiko
                </div>
              )}

              {assignFor === d.id ? (
                <div className="space-y-2">
                  <div className="uc-label">LKW zuweisen</div>
                  {idleTrucks.length === 0 && (
                    <div className="text-xs text-slate-500">Kein freier LKW verfügbar</div>
                  )}
                  {idleTrucks.map((t) => (
                    <button
                      key={t.id}
                      onClick={() => hire(d.id, t.id)}
                      className="btn-secondary w-full text-left"
                      data-testid={`hire-${d.id}-to-${t.id}`}
                    >
                      {t.type_name} #{t.id.slice(0, 4)} {t.driver ? `(ersetzt ${t.driver.name})` : ""}
                    </button>
                  ))}
                  <button onClick={() => setAssignFor(null)} className="btn-secondary w-full">
                    Abbrechen
                  </button>
                </div>
              ) : (
                <button
                  className="btn-primary w-full"
                  onClick={() => setAssignFor(d.id)}
                  disabled={idleTrucks.length === 0 || p.balance < hireFee}
                  data-testid={`open-hire-${d.id}`}
                >
                  {p.balance < hireFee ? "Kein Handgeld" : "Einstellen"}
                </button>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

function Row({ label, value, tone }) {
  const color =
    tone === "red" ? "#f87171" : tone === "green" ? "#34d399" : tone === "amber" ? "#ffb000" : "#f8fafc";
  return (
    <div className="flex justify-between border-b border-slate-800/60 pb-1">
      <span className="uc-label">{label}</span>
      <span className="font-bold text-xs" style={{ fontFamily: "Space Grotesk", color }}>
        {value}
      </span>
    </div>
  );
}
