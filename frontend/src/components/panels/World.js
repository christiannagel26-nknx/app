import { useGame } from "@/context/GameContext";
import api, { extractError } from "@/api";
import { euro } from "@/lib/format";
import { toast } from "sonner";
import { sfx } from "@/lib/sfx";
import { LockOpen, Globe, MapPin } from "@phosphor-icons/react";

export default function World() {
  const { state, constants, refresh } = useGame();
  const p = state.player;
  const countries = constants?.countries || {};

  const unlockCountry = async (code) => {
    try {
      await api.post("/world/unlock-country", { code });
      sfx.cash();
      toast.success("Land freigeschaltet");
      refresh();
    } catch (e) {
      sfx.error();
      toast.error(extractError(e));
    }
  };
  const unlockCity = async (city) => {
    try {
      await api.post("/world/unlock-city", { city });
      sfx.cash();
      toast.success(`Stadt ${city} freigeschaltet`);
      refresh();
    } catch (e) {
      sfx.error();
      toast.error(extractError(e));
    }
  };

  const cityFee = constants?.config?.city_unlock_fee || 8000;
  const countryFee = constants?.config?.country_unlock_fee || 25000;

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div>
        <div className="uc-label">Expansion</div>
        <h1 className="text-3xl sm:text-4xl font-bold" style={{ fontFamily: "Space Grotesk" }}>
          Länder & Städte
        </h1>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {Object.entries(countries).map(([code, c]) => {
          const isUnlocked = p.unlocked_countries.includes(code);
          return (
            <div key={code} className="panel p-5" data-testid={`country-${code}`}>
              <div className="flex items-start justify-between mb-3">
                <div>
                  <div className="uc-label flex items-center gap-2">
                    <Globe size={13} weight="duotone" />
                    Land · {code}
                  </div>
                  <div className="font-bold text-xl mt-1" style={{ fontFamily: "Space Grotesk" }}>
                    {c.flag} {c.name}
                  </div>
                </div>
                {isUnlocked ? (
                  <span className="badge badge-green">Aktiv</span>
                ) : (
                  <button
                    className="btn-primary text-xs"
                    disabled={p.level < 3 || p.balance < countryFee}
                    onClick={() => unlockCountry(code)}
                    data-testid={`unlock-country-${code}`}
                  >
                    <LockOpen size={12} weight="bold" className="inline mr-1" />
                    {euro(countryFee)}
                  </button>
                )}
              </div>

              <div className="space-y-2">
                {Object.keys(c.cities).map((city) => {
                  const cityUnlocked = p.unlocked_cities.includes(city);
                  return (
                    <div key={city} className="flex items-center justify-between text-sm border-b border-slate-800/50 pb-2">
                      <div className="flex items-center gap-2">
                        <MapPin size={13} weight={cityUnlocked ? "fill" : "duotone"} color={cityUnlocked ? "#ffb000" : "#64748b"} />
                        <span className={cityUnlocked ? "text-white font-bold" : "text-slate-400"} style={{ fontFamily: "Space Grotesk" }}>
                          {city}
                        </span>
                      </div>
                      {cityUnlocked ? (
                        <span className="uc-label">Aktiv</span>
                      ) : (
                        <button
                          className="btn-secondary text-xs"
                          disabled={!isUnlocked || p.balance < cityFee}
                          onClick={() => unlockCity(city)}
                          data-testid={`unlock-city-${city}`}
                        >
                          {euro(cityFee)}
                        </button>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
