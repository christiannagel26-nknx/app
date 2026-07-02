import { useState } from "react";
import { useGame } from "@/context/GameContext";
import api, { extractError } from "@/api";
import { euro, num } from "@/lib/format";
import { toast } from "sonner";
import { sfx } from "@/lib/sfx";
import {
  Package,
  Lightning,
  ArrowRight,
  ArrowClockwise,
} from "@phosphor-icons/react";

export default function Orders() {
  const { state, refresh } = useGame();
  const [pickTruckFor, setPickTruckFor] = useState(null);

  const p = state.player;
  const orders = (state.orders || []).slice().sort((a, b) => {
    // partner orders first, then express, then by payout desc
    const pa = a.partner_id ? 0 : 1;
    const pb = b.partner_id ? 0 : 1;
    if (pa !== pb) return pa - pb;
    const ea = a.express ? 0 : 1;
    const eb = b.express ? 0 : 1;
    if (ea !== eb) return ea - eb;
    return b.payout - a.payout;
  });

  const idleTrucks = p.trucks.filter((t) => !t.trip && t.driver && t.condition >= 15);

  const compatibleTrucks = (order) =>
    idleTrucks.filter((t) => t.cargo_type === order.cargo_type);

  const accept = async (order, truckId) => {
    try {
      await api.post(`/orders/${order.id}/accept`, { truck_id: truckId });
      sfx.accept();
      toast.success(`Auftrag gestartet: ${order.origin} → ${order.destination}`);
      setPickTruckFor(null);
      refresh();
    } catch (e) {
      sfx.error();
      toast.error(extractError(e, "Auftrag konnte nicht angenommen werden"));
    }
  };

  const refreshList = async () => {
    try {
      await api.post("/orders/refresh");
      sfx.click();
      refresh();
      toast.success("Auftragsboard aktualisiert");
    } catch (e) {
      toast.error(extractError(e));
    }
  };

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div className="flex items-end justify-between flex-wrap gap-4">
        <div>
          <div className="uc-label">Frachtbörse</div>
          <h1 className="text-3xl sm:text-4xl font-bold" style={{ fontFamily: "Space Grotesk" }}>
            Offene Aufträge
          </h1>
        </div>
        <button
          className="btn-secondary flex items-center gap-2"
          onClick={refreshList}
          data-testid="refresh-orders-btn"
        >
          <ArrowClockwise size={14} weight="bold" />
          Neue Aufträge
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {orders.map((o) => {
          const compat = compatibleTrucks(o);
          const canAccept = compat.length > 0;
          return (
            <div key={o.id} className="panel panel-hover p-5" data-testid={`order-card-${o.id}`}>
              <div className="flex items-start justify-between mb-3">
                <div>
                  <div className="uc-label flex items-center gap-2">
                    <Package size={14} weight="duotone" />
                    {o.cargo_name}
                  </div>
                  <div className="font-bold text-lg mt-1" style={{ fontFamily: "Space Grotesk" }}>
                    {o.origin} <ArrowRight size={16} className="inline mx-1" /> {o.destination}
                  </div>
                  {o.partner_id && (
                    <div className="mt-1 text-xs text-amber-500" data-testid={`partner-tag-${o.id}`}>
                      🤝 Partner: {o.partner_name}
                    </div>
                  )}
                </div>
                {o.express && (
                  <div className="badge badge-amber flex items-center gap-1" data-testid="badge-express">
                    <Lightning size={10} weight="fill" />
                    EIL
                  </div>
                )}
                {o.partner_id && !o.express && (
                  <div className="badge badge-petrol">PARTNER</div>
                )}
              </div>
              <div className="text-sm text-slate-400 mb-3">
                {o.cargo_item} · {o.tons} t
              </div>
              <div className="grid grid-cols-2 gap-2 text-sm mb-4">
                <div>
                  <div className="uc-label">Distanz</div>
                  <div className="font-bold text-white" style={{ fontFamily: "Space Grotesk" }}>
                    {num(o.distance_km)} km
                  </div>
                </div>
                <div>
                  <div className="uc-label">Vergütung</div>
                  <div className="metric" style={{ fontSize: "1.15rem" }}>
                    {euro(o.payout)}
                  </div>
                </div>
              </div>

              {pickTruckFor === o.id ? (
                <div className="space-y-2">
                  <div className="uc-label mb-1">LKW wählen ({compat.length})</div>
                  {compat.length === 0 && (
                    <div className="text-xs text-red-400">Keine passenden LKW verfügbar</div>
                  )}
                  {compat.map((t) => (
                    <button
                      key={t.id}
                      onClick={() => accept(o, t.id)}
                      className="btn-secondary w-full text-left flex justify-between items-center"
                      data-testid={`accept-${o.id}-with-${t.id}`}
                    >
                      <span>
                        {t.type_name} #{t.id.slice(0, 4)}
                      </span>
                      <span className="text-amber-500">
                        {Math.round(t.speed_kmh)} km/h
                      </span>
                    </button>
                  ))}
                  <button
                    className="btn-secondary w-full"
                    onClick={() => setPickTruckFor(null)}
                    data-testid={`cancel-pick-${o.id}`}
                  >
                    Abbrechen
                  </button>
                </div>
              ) : (
                <button
                  className="btn-primary w-full"
                  disabled={!canAccept}
                  onClick={() => setPickTruckFor(o.id)}
                  data-testid={`open-pick-${o.id}`}
                  title={canAccept ? "" : "Kein passender, freier LKW mit Fahrer"}
                >
                  {canAccept ? "Annehmen" : "Kein passender LKW"}
                </button>
              )}
            </div>
          );
        })}
        {orders.length === 0 && (
          <div className="col-span-full text-center py-12 text-slate-500">
            Keine Aufträge – bitte aktualisiere.
          </div>
        )}
      </div>
    </div>
  );
}
