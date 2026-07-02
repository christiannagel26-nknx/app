import { useGame } from "@/context/GameContext";
import api, { extractError } from "@/api";
import { euro, num } from "@/lib/format";
import { toast } from "sonner";
import { sfx } from "@/lib/sfx";
import { Handshake, Trophy, Lock, ArrowUp } from "@phosphor-icons/react";

export default function Partners() {
  const { state, refresh } = useGame();
  const p = state.player;
  const partners = state.partners || [];

  const sign = async (pid) => {
    try {
      await api.post("/partners/sign", { partner_id: pid });
      sfx.cash();
      toast.success("Partner-Vertrag unterschrieben · 2 Sonder-Aufträge stehen bereit");
      refresh();
    } catch (e) {
      sfx.error();
      toast.error(extractError(e));
    }
  };

  const upgrade = async (pid) => {
    try {
      const { data } = await api.post("/partners/upgrade", { partner_id: pid });
      sfx.levelUp();
      toast.success(`Partner-Stufe ${data.new_stage} erreicht!`);
      refresh();
    } catch (e) {
      sfx.error();
      toast.error(extractError(e));
    }
  };

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div>
        <div className="uc-label">Verträge</div>
        <h1 className="text-3xl sm:text-4xl font-bold" style={{ fontFamily: "Space Grotesk" }}>
          Geschäftspartner
        </h1>
        <div className="text-sm text-slate-400 mt-2">
          Unterschreibe Verträge für exklusive Sonder-Aufträge (+30 % Vergütung). Erfülle das Soll und erhalte einen Bonus. Ab 70 % Zufriedenheit kannst du aufstufen.
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {partners.map((partner) => {
          const active = partner.active;
          const stageCfg = partner.next_stage_cfg;
          const satPct = partner.satisfaction;
          return (
            <div key={partner.id} className="panel p-5" data-testid={`partner-${partner.id}`}>
              <div className="flex items-start justify-between mb-3">
                <div>
                  <div className="uc-label flex items-center gap-2">
                    <Handshake size={13} weight="duotone" />
                    Stufe {partner.stage} · {partner.contracts_completed} Verträge erfüllt
                  </div>
                  <div className="font-bold text-lg mt-1" style={{ fontFamily: "Space Grotesk" }}>
                    {partner.name}
                  </div>
                  <div className="text-xs text-slate-500 mt-1">
                    Fracht-Typ: {partner.cargo_type}
                  </div>
                </div>
                {!partner.unlocked ? (
                  <span className="badge badge-slate flex items-center gap-1">
                    <Lock size={10} weight="fill" />
                    Lvl {partner.unlock_level} · {partner.unlock_deliveries} Lieferungen
                  </span>
                ) : active ? (
                  <span className="badge badge-amber">Aktiv</span>
                ) : (
                  <span className="badge badge-green">Frei</span>
                )}
              </div>

              <div className="mb-3">
                <div className="flex items-center justify-between mb-1">
                  <span className="uc-label">Zufriedenheit</span>
                  <span
                    className="font-bold text-xs"
                    style={{
                      fontFamily: "Space Grotesk",
                      color: satPct >= 70 ? "#10b981" : "#94a3b8",
                    }}
                  >
                    {satPct} %
                  </span>
                </div>
                <div className="progress-bar" style={{ height: "5px" }}>
                  <div
                    className="progress-fill"
                    style={{
                      width: `${satPct}%`,
                      background: satPct >= 70 ? "#10b981" : undefined,
                    }}
                  />
                </div>
              </div>

              {active ? (
                <div className="border border-amber-800/50 bg-amber-500/5 p-3 rounded-sm mb-3">
                  <div className="uc-label flex items-center gap-2 mb-2">
                    <Trophy size={12} weight="fill" color="#ffb000" />
                    Aktiver Vertrag · Stufe {active.stage}
                  </div>
                  <div className="flex justify-between mb-2 text-xs">
                    <span>Fortschritt</span>
                    <span className="text-amber-500 font-bold" style={{ fontFamily: "Space Grotesk" }}>
                      {active.completed} / {active.target}
                    </span>
                  </div>
                  <div className="progress-bar mb-2" style={{ height: "6px" }}>
                    <div
                      className="progress-fill"
                      style={{ width: `${(active.completed / active.target) * 100}%` }}
                    />
                  </div>
                  <div className="text-xs text-slate-400">
                    Bonus bei Abschluss: <span className="text-amber-500 font-bold">{euro(active.bonus)}</span>
                  </div>
                </div>
              ) : (
                <div className="text-sm space-y-1 mb-3">
                  <Row label="Nächster Vertrag – Soll" value={`${stageCfg.target} Lieferungen`} />
                  <Row label="Gebühr" value={euro(stageCfg.fee)} />
                  <Row label="Erfüllungs-Bonus" value={euro(stageCfg.bonus)} tone="amber" />
                  <Row label="Auftrags-Boost" value={`+${Math.round((stageCfg.payout_multiplier - 1) * 100)} %`} tone="amber" />
                </div>
              )}

              <div className="flex gap-2">
                {active ? (
                  <button className="btn-secondary flex-1" disabled>
                    Vertrag läuft
                  </button>
                ) : (
                  <button
                    className="btn-primary flex-1"
                    disabled={!partner.unlocked || p.balance < stageCfg.fee}
                    onClick={() => sign(partner.id)}
                    data-testid={`partner-sign-${partner.id}`}
                  >
                    {!partner.unlocked
                      ? "Gesperrt"
                      : p.balance < stageCfg.fee
                      ? "Zu teuer"
                      : `Unterzeichnen (${euro(stageCfg.fee)})`}
                  </button>
                )}
                <button
                  className="btn-secondary flex items-center gap-1"
                  disabled={!partner.unlocked || active || satPct < 70 || partner.stage >= 5}
                  onClick={() => upgrade(partner.id)}
                  title="Ab 70% Zufriedenheit"
                  data-testid={`partner-upgrade-${partner.id}`}
                >
                  <ArrowUp size={13} weight="bold" />
                  Aufstufen
                </button>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

function Row({ label, value, tone }) {
  const color = tone === "amber" ? "#ffb000" : "#f8fafc";
  return (
    <div className="flex justify-between border-b border-slate-800/50 pb-1">
      <span className="uc-label">{label}</span>
      <span className="font-bold text-xs" style={{ fontFamily: "Space Grotesk", color }}>
        {value}
      </span>
    </div>
  );
}
