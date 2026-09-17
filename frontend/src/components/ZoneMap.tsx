import { CircleMarker, MapContainer, Popup, TileLayer, Tooltip } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import type { Zone } from "../lib/types";
import { riskColor } from "./ui";

/** Live zone map (Leaflet + OSM tiles). Zone circles render even when tiles
 *  are unavailable (offline preview), degrading to a schematic view. */
export default function ZoneMap({ zones, height = 420 }: {
  zones: Zone[]; height?: number;
}) {
  const center: [number, number] = [11.008, 76.975];
  return (
    <div className="overflow-hidden rounded-lg border border-slate-800" style={{ background: "#0f172a" }}>
      <MapContainer center={center} zoom={12} style={{ height }} scrollWheelZoom>
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        {zones.map((z) => {
          const color = riskColor(z.risk.level);
          return (
            <CircleMarker
              key={z.zone_id}
              center={[z.lat, z.lng]}
              radius={10 + (z.risk.overall / 100) * 14}
              pathOptions={{ color, fillColor: color, fillOpacity: 0.45, weight: 2 }}
            >
              <Tooltip permanent direction="top" opacity={1}
                className="!bg-transparent !border-0 !shadow-none font-mono text-xs font-bold">
                <span style={{ color, textShadow: "0 1px 3px #000" }}>{z.zone_id}</span>
              </Tooltip>
              <Popup>
                <div style={{ fontFamily: "monospace", fontSize: 12 }}>
                  <strong>Zone {z.zone_id} — {z.name}</strong><br />
                  Risk: {Math.round(z.risk.overall)} ({z.risk.level})<br />
                  Congestion: {(z.congestion * 100).toFixed(0)}% · {z.speed} km/h<br />
                  {z.condition} · {z.rainfall} mm/h<br />
                  Emergencies (30m): {z.requests_30m}<br />
                  Active incidents: {z.active_incidents}
                </div>
              </Popup>
            </CircleMarker>
          );
        })}
      </MapContainer>
    </div>
  );
}
