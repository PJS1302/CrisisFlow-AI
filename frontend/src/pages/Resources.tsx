import { useCallback, useEffect, useState } from "react";
import { apiGet } from "../lib/api";
import type { Ambulance, Hospital } from "../lib/types";
import { useLive } from "../lib/ws";
import { DataTable, ErrorNote, Loading, Section } from "../components/ui";

const STATUS_COLORS: Record<string, string> = {
  AVAILABLE: "text-emerald-400",
  EN_ROUTE: "text-cyan-300",
  AT_SCENE: "text-yellow-300",
  TRANSPORTING: "text-violet-300",
  AT_HOSPITAL: "text-violet-300",
  RETURNING: "text-slate-400",
};

export default function Resources() {
  const [hospitals, setHospitals] = useState<Hospital[] | null>(null);
  const [ambulances, setAmbulances] = useState<Ambulance[] | null>(null);
  const [error, setError] = useState("");
  const { version } = useLive();

  const load = useCallback(() => {
    apiGet<{ hospitals: Hospital[]; ambulances: Ambulance[] }>("/resources")
      .then((d) => { setHospitals(d.hospitals); setAmbulances(d.ambulances); })
      .catch((e) => setError(String(e)));
  }, []);

  useEffect(load, [load, version]);

  if (error) return <ErrorNote error={error} />;
  if (!hospitals || !ambulances) return <Loading />;

  const available = ambulances.filter((a) => a.status === "AVAILABLE").length;

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold">Emergency Resources</h1>
        <p className="mt-0.5 text-xs text-slate-500">
          {available}/{ambulances.length} ambulances available · {hospitals.length} hospitals
        </p>
      </div>

      <Section title="Hospitals" subtitle="emergency-occupancy bars; red ≥ 85%">
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {hospitals.map((h) => {
            const pct = Math.round(h.occupancy_ratio * 100);
            const barColor = h.occupancy_ratio >= 0.85 ? "bg-red-500"
              : h.occupancy_ratio >= 0.65 ? "bg-orange-400" : "bg-emerald-400";
            return (
              <div key={h.hospital_id} className="rounded border border-slate-800 p-3">
                <div className="flex items-baseline justify-between">
                  <h3 className="text-sm font-semibold text-slate-200">{h.name}</h3>
                  <span className="font-mono text-xs text-slate-500">Zone {h.zone_id}</span>
                </div>
                <p className="mt-2 font-mono text-2xl font-bold text-slate-100">
                  {h.emergency_occupancy}
                  <span className="text-sm text-slate-500">/{h.emergency_capacity} <span className="text-[10px] uppercase">emergency</span></span>
                </p>
                <div className="mt-2 h-2 rounded bg-slate-800">
                  <div className={`h-2 rounded ${barColor}`} style={{ width: `${pct}%` }} />
                </div>
                <p className="mt-1.5 flex justify-between text-[11px] text-slate-500">
                  <span>{pct}% occupied</span>
                  <span>ward {h.occupied_beds}/{h.total_beds}</span>
                </p>
                {h.predicted_ratio !== undefined && (
                  <p className="mt-1 text-[11px] text-violet-300/80">
                    predicted 45 min: {Math.round(h.predicted_ratio * 100)}%
                  </p>
                )}
              </div>
            );
          })}
        </div>
      </Section>

      <Section title="Ambulance Fleet" subtitle="live status from the simulation">
        <DataTable
          columns={["Unit", "Home Zone", "Status", "Position"]}
          rows={ambulances.map((a) => [
            <span key="c" className="font-mono font-semibold text-slate-200">{a.code}</span>,
            `Zone ${a.zone_id}`,
            <span key="s" className={`font-mono text-xs font-semibold ${STATUS_COLORS[a.status] ?? "text-slate-400"}`}>
              {a.status.replace(/_/g, " ")}
            </span>,
            <span key="p" className="font-mono text-[11px] text-slate-500">
              {a.lat.toFixed(4)}, {a.lng.toFixed(4)}
            </span>,
          ])}
        />
      </Section>
    </div>
  );
}
