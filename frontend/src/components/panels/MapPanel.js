import { Fragment, useEffect, useState, useMemo } from "react";
import { MapContainer, TileLayer, Marker, Popup, CircleMarker, Polyline } from "react-leaflet";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { useGame } from "@/context/GameContext";
import { euro, fmtDuration } from "@/lib/format";

// Truck icon
const truckIcon = L.divIcon({
  className: "",
  html: `<div class="truck-marker">▶</div>`,
  iconSize: [22, 22],
  iconAnchor: [11, 11],
});

function interpolate(lat1, lon1, lat2, lon2, t) {
  return [lat1 + (lat2 - lat1) * t, lon1 + (lon2 - lon1) * t];
}

export default function MapPanel() {
  const { state, constants } = useGame();
  const [showCityNames, setShowCityNames] = useState(true);
  const [tick, setTick] = useState(0);

  // rerender for smooth truck movement
  useEffect(() => {
    const id = setInterval(() => setTick((t) => t + 1), 1000);
    return () => clearInterval(id);
  }, []);

  const p = state.player;
  const countries = constants?.countries || {};

  const cityMarkers = useMemo(() => {
    const out = [];
    Object.values(countries).forEach((c) => {
      Object.entries(c.cities).forEach(([name, coords]) => {
        out.push({ name, lat: coords[0], lon: coords[1], unlocked: p.unlocked_cities.includes(name) });
      });
    });
    return out;
  }, [countries, p.unlocked_cities]);

  const activeTrucks = p.trucks.filter((t) => t.trip);

  // Compute live positions
  const nowRefreshed = tick; // used to trigger re-render
  const trucksOnMap = activeTrucks.map((t) => {
    const trip = t.trip;
    // Compute local elapsed based on server-provided remaining_sec at last state; add local drift
    const serverT = trip.progress || 0;
    // Since state refreshes every 3s and we want smooth motion, extrapolate:
    const localAdd = Math.min(1 - serverT, ((Date.now() / 1000) - state.server_time) / trip.duration_sec);
    const t01 = Math.max(0, Math.min(1, serverT + localAdd));
    const [lat, lon] = interpolate(trip.origin_lat, trip.origin_lon, trip.dest_lat, trip.dest_lon, t01);
    return { truck: t, trip, lat, lon, progress: t01 };
  });

  void nowRefreshed;

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div className="flex items-end justify-between flex-wrap gap-4">
        <div>
          <div className="uc-label">Live-Karte</div>
          <h1 className="text-3xl sm:text-4xl font-bold" style={{ fontFamily: "Space Grotesk" }}>
            Europa · Verkehr
          </h1>
        </div>
        <label className="flex items-center gap-2 text-sm cursor-pointer" data-testid="toggle-city-names">
          <input type="checkbox" checked={showCityNames} onChange={(e) => setShowCityNames(e.target.checked)} style={{ width: "auto" }} />
          <span>Stadtnamen anzeigen</span>
        </label>
      </div>

      <div className="panel p-2" style={{ height: "68vh" }}>
        <MapContainer
          center={[50.5, 10]}
          zoom={5}
          scrollWheelZoom
          style={{ height: "100%", width: "100%", borderRadius: 2 }}
        >
          <TileLayer
            attribution='&copy; <a href="https://carto.com/">CARTO</a>'
            url="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"
          />

          {cityMarkers.map((c) => (
            <CircleMarker
              key={c.name}
              center={[c.lat, c.lon]}
              radius={c.unlocked ? 5 : 3}
              pathOptions={{
                color: c.unlocked ? "#ffb000" : "#475569",
                fillColor: c.unlocked ? "#ffb000" : "#334155",
                fillOpacity: c.unlocked ? 1 : 0.6,
                weight: 1,
              }}
            >
              {showCityNames && (
                <Popup>
                  <div className="font-bold">{c.name}</div>
                  <div className="text-xs">{c.unlocked ? "Freigeschaltet" : "Gesperrt"}</div>
                </Popup>
              )}
            </CircleMarker>
          ))}

          {trucksOnMap.map(({ truck, trip, lat, lon, progress }) => (
            <Fragment key={truck.id}>
              <Polyline
                positions={[
                  [trip.origin_lat, trip.origin_lon],
                  [trip.dest_lat, trip.dest_lon],
                ]}
                pathOptions={{ color: "#ffb000", opacity: 0.35, weight: 2, dashArray: "6 6" }}
              />
              <Marker position={[lat, lon]} icon={truckIcon}>
                <Popup>
                  <div className="text-xs">
                    <div className="font-bold">{truck.type_name}</div>
                    <div>
                      {trip.origin} → {trip.destination}
                    </div>
                    <div>{Math.round(progress * 100)}%</div>
                    <div>Rest {fmtDuration(trip.duration_sec * (1 - progress))}</div>
                    <div className="text-amber-600">{euro(trip.payout)}</div>
                  </div>
                </Popup>
              </Marker>
            </Fragment>
          ))}
        </MapContainer>
      </div>
    </div>
  );
}
