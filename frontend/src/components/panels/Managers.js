import { useGame } from "@/context/GameContext";
import api, { extractError } from "@/api";
import { euro, num, fmtDuration } from "@/lib/format";
import { toast } from "sonner";
import { sfx } from "@/lib/sfx";
import { UserGear, ArrowClockwise, Timer, CoinVertical } from "@phosphor-icons/react";
import { useEffect, useState } from "react";

export default function Managers() {
  const { state, refresh, constants } = useGame();
  const p = state.player;
  const managers = p.managers || [];
  const bank = p.manager_bank || { net_earnings: 0, tours_count: 0, last_tick_at: 0 };
  const cfg = constants?.manager_config || {
    tour_interval_sec: 180,
    max_buffered_tours: 80,
    payout_multiplier: 0.75,
    cash_price_1_2: 75000,
    gold_price_3_plus: 50,
    max_managers: 5,
  };

  const [nextTourSec, setNextTourSec] = useState(0);

  useEffect(() => {
    if (managers.length === 0) return;
    const perManager = cfg.tour_interval_sec / managers.length;
    const tick = () => {
      const now = Date.now() / 1000;
      const passed = now - (bank.last_tick_at || now);
      const rem = perManager - (passed % perManager);
      setNextTourSec(Math.max(0, Math.floor(rem)));
    };
    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, [managers.length, bank.last_tick_at, cfg.tour_interval_sec]);

  const nextHireIndex = managers.length + 1;
  const nextHireCurrency = managers.length < 2 ? "cash" : "gold";
  const nextHirePrice = managers.length < 2 ? cfg.cash_price_1_2 : cfg.gold_price_3_plus;
  const canHire =
    managers.length < cfg.max_managers &&
    (nextHireCurrency === "cash" ? p.balance >= nextHirePrice : p.gold >= nextHirePrice);

  const hire = async () => {
    try {
      const { data } = await api.post("/managers/hire");
      sfx.cash();
      toast.success(`${data.manager.name} eingestellt (${nextHireCurrency === "cash" ? euro(data.paid_amount) : data.paid_amount + " Gold"})`);
      refresh();
    } catch (e) {
      sfx.error();
      toast.error(extractError(e));
    }
  };

  const collect = async () => {
    if (bank.tours_count === 0) return;
    try {
      const { data } = await api.post("/managers/collect");
      sfx.cash();
      toast.success(`Manager-Erlös eingesammelt · +${euro(data.earnings)} (${data.tours} Auto-Touren)`);
      refresh();
    } catch (e) {
      toast.error(extractError(e));
    }
  };

  const pufferPct = Math.min(100, (bank.tours_count / cfg.max_buffered_tours) * 100);
  const pufferFull = bank.tours_count >= cfg.max_buffered_tours;

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div>
        <div className="uc-label">Idle-Mechanik</div>
        <h1 className="text-3xl sm:text-4xl font-bold" style={{ fontFamily: "Space Grotesk" }}>
          Manager · Auto-Touren
        </h1>
        <div className="text-sm text-slate-400 mt-2">
          Jeder Manager fährt alle {cfg.tour_interval_sec}s automatisch eine Tour · {Math.round(cfg.payout_multiplier * 100)}% Erlös · max {cfg.max_buffered_tours} Touren im Puffer
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="panel p-6 lg:col-span-2">
          <div className="flex items-center justify-between mb-4">
            <div>
              <div className="uc-label">Auto-Puffer</div>
              <h2 className="text-2xl font-bold mt-1" style={{ fontFamily: "Space Grotesk" }}>
                {euro(bank.net_earnings)}
              </h2>
              <div className="text-xs text-slate-500 mt-1">
                {bank.tours_count} / {cfg.max_buffered_tours} Touren gepuffert
              </div>
            </div>
            <button
              onClick={collect}
              disabled={bank.tours_count === 0}
              className="btn-primary flex items-center gap-2"
              data-testid="collect-managers-btn"
            >
              <CoinVertical size={16} weight="fill" />
              Einsammeln
            </button>
          </div>
          <div className="progress-bar mb-2" style={{ height: "10px" }}>
            <div
              className="progress-fill"
              style={{
                width: `${pufferPct}%`,
                background: pufferFull ? "#ef4444" : undefined,
              }}
            />
          </div>
          <div className="flex justify-between text-xs text-slate-500 mt-1">
            <span>
              {pufferFull ? (
                <span className="text-red-400">⚠ Puffer voll - Erlöse pausieren</span>
              ) : managers.length > 0 ? (
                <span>Nächste Auto-Tour in {fmtDuration(nextTourSec)}</span>
              ) : (
                <span>Kein Manager eingestellt</span>
              )}
            </span>
            <span>{Math.round(pufferPct)}%</span>
          </div>
        </div>

        <div className="panel p-6">
          <div className="uc-label">Team-Übersicht</div>
          <h2 className="text-2xl font-bold mt-1 mb-3" style={{ fontFamily: "Space Grotesk" }}>
            {managers.length} / {cfg.max_managers}
          </h2>
          <button
            className="btn-primary w-full flex items-center justify-center gap-2"
            disabled={!canHire}
            onClick={hire}
            data-testid="hire-manager-btn"
          >
            Manager #{nextHireIndex} einstellen<br />
            <span className="text-xs">
              {nextHireCurrency === "cash" ? euro(nextHirePrice) : `${nextHirePrice} Gold`}
            </span>
          </button>
          <div className="text-xs text-slate-500 mt-3">
            Manager 1–2: 75.000 € · Manager 3–5: 50 Gold
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {managers.map((m) => (
          <div key={m.id} className="panel p-4" data-testid={`manager-${m.id}`}>
            <div className="flex items-center gap-3">
              <div className="w-11 h-11 flex items-center justify-center bg-[#0f4c5c] rounded-sm">
                <UserGear size={22} weight="duotone" color="#ffb000" />
              </div>
              <div>
                <div className="uc-label">Manager</div>
                <div className="font-bold" style={{ fontFamily: "Space Grotesk" }}>
                  {m.name}
                </div>
              </div>
            </div>
            <div className="flex justify-between mt-3 text-xs">
              <span className="uc-label">Intervall</span>
              <span className="text-amber-500">{fmtDuration(cfg.tour_interval_sec)}</span>
            </div>
          </div>
        ))}
        {managers.length === 0 && (
          <div className="col-span-full text-center py-12 text-slate-500 text-sm">
            Noch keine Manager. Einstellen für passives Einkommen!
          </div>
        )}
      </div>
    </div>
  );
}
