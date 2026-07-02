import { useEffect, useState } from "react";
import api from "@/api";
import { euro, num } from "@/lib/format";
import { Trophy } from "@phosphor-icons/react";

export default function Leaderboard() {
  const [entries, setEntries] = useState([]);
  const [sort, setSort] = useState("level");

  useEffect(() => {
    api.get(`/leaderboard?sort=${sort}`).then((r) => setEntries(r.data.entries));
  }, [sort]);

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      <div className="flex items-end justify-between flex-wrap gap-4">
        <div>
          <div className="uc-label">Wettbewerb</div>
          <h1 className="text-3xl sm:text-4xl font-bold" style={{ fontFamily: "Space Grotesk" }}>
            Rangliste
          </h1>
        </div>
        <div className="flex gap-2">
          {["level", "profit", "deliveries"].map((s) => (
            <button
              key={s}
              onClick={() => setSort(s)}
              className={s === sort ? "btn-primary" : "btn-secondary"}
              data-testid={`sort-${s}`}
            >
              {s === "level" ? "Level" : s === "profit" ? "Gewinn" : "Lieferungen"}
            </button>
          ))}
        </div>
      </div>

      <div className="panel p-6">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-slate-800 text-slate-500">
              <th className="text-left py-3 uc-label">#</th>
              <th className="text-left py-3 uc-label">Spedition</th>
              <th className="text-left py-3 uc-label">Spieler</th>
              <th className="text-right py-3 uc-label">Level</th>
              <th className="text-right py-3 uc-label">Gewinn</th>
              <th className="text-right py-3 uc-label">Lieferungen</th>
            </tr>
          </thead>
          <tbody>
            {entries.map((e, i) => (
              <tr key={`${e.username}-${i}`} className="border-b border-slate-800/50" data-testid={`leaderboard-row-${i}`}>
                <td className="py-3">
                  {i < 3 ? (
                    <Trophy
                      size={18}
                      weight="fill"
                      color={i === 0 ? "#ffb000" : i === 1 ? "#94a3b8" : "#b45309"}
                    />
                  ) : (
                    <span className="text-slate-500">{i + 1}</span>
                  )}
                </td>
                <td className="py-3 font-bold" style={{ fontFamily: "Space Grotesk" }}>
                  {e.company_name}
                </td>
                <td className="py-3 text-slate-400">{e.username}</td>
                <td className="py-3 text-right font-bold text-amber-500" style={{ fontFamily: "Space Grotesk" }}>
                  {e.level}
                </td>
                <td className="py-3 text-right">{euro(e.profit_total)}</td>
                <td className="py-3 text-right">{num(e.deliveries_total)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {entries.length === 0 && (
          <div className="text-center text-slate-500 py-8">Noch keine Einträge</div>
        )}
      </div>
    </div>
  );
}
