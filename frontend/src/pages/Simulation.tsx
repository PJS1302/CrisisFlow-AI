import { useState } from "react";
import { apiPost } from "../lib/api";
import type { WhatIfResult } from "../lib/types";
import { ErrorNote, RiskChip, Section } from "../components/ui";

const SCENARIOS = [
  { name: "HEAVY_RAINFALL", label: "Heavy rainfall (45 min)", desc: "all zones" },
  { name: "MAJOR_ACCIDENT", label: "Major accident", desc: "blocks a corridor + trauma demand" },
  { name: "MULTI_CRISIS", label: "Multi-crisis", desc: "storm + 2 accidents + surge" },
  { name: "ROAD_CLOSURE", label: "Road closure", desc: "90 min blockage" },
];

const ZONES = ["A", "B", "C", "D", "E", "F"];

function Slider({ label, value, onChange, min, max, unit }: {
  label: string; value: number; onChange: (v: number) => void;
  min: number; max: number; unit: string;
}) {
  return (
    <label className="block">
      <div className="flex justify-between text-xs">
        <span className="text-slate-400">{label}</span>
        <span className="font-mono text-cyan-300">{value}{unit}</span>
      </div>
      <input type="range" min={min} max={max} step={value < 0 || min < 0 ? 5 : 1} value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="mt-1.5 w-full accent-cyan-400" />
    </label>
  );
}

export default function Simulation() {
  const [rain, setRain] = useState(30);
  const [traffic, setTraffic] = useState(20);
  const [closures, setClosures] = useState(2);
  const [demand, setDemand] = useState(15);
  const [zone, setZone] = useState<string>("ALL");
  const [result, setResult] = useState<WhatIfResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [toast, setToast] = useState("");
  const [error, setError] = useState("");

  const runWhatIf = async () => {
    setBusy(true); setError("");
    try {
      const res = await apiPost<WhatIfResult>("/simulation/whatif", {
        rain_pct: rain, traffic_pct: traffic, closures, demand_pct: demand,
        zone_id: zone === "ALL" ? null : zone,
      });
      setResult(res);
    } catch (e) { setError(String(e)); }
    setBusy(false);
  };

  const inject = async (name: string) => {
    setBusy(true); setError(""); setToast("");
    try {
      await apiPost("/simulation/scenario", {
        name, zone_id: zone === "ALL" ? "B" : zone,
      });
      setToast(`Scenario "${name}" injected — watch the Command Center update live.`);
    } catch (e) { setError(String(e)); }
    setBusy(false);
  };

  const zonesToShow = result
    ? Object.keys(result.before).filter((z) => zone === "ALL" || z === zone)
    : [];

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold">What-If Lab</h1>
        <p className="mt-0.5 text-xs text-slate-500">
          change conditions → the SAME trained models + risk engine recompute
          everything; nothing here is hardcoded
        </p>
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <Section title="Scenario inputs" subtitle="relative changes vs current live state">
          <div className="space-y-4">
            <Slider label="Rainfall" value={rain} onChange={setRain} min={0} max={100} unit="%" />
            <Slider label="Traffic volume" value={traffic} onChange={setTraffic} min={0} max={100} unit="%" />
            <Slider label="Road closures added" value={closures} onChange={setClosures} min={0} max={6} unit="" />
            <Slider label="Emergency demand" value={demand} onChange={setDemand} min={0} max={100} unit="%" />
            <div>
              <p className="text-xs text-slate-400">Zone</p>
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                {["ALL", ...ZONES].map((z) => (
                  <button key={z} onClick={() => setZone(z)}
                    className={`rounded px-2.5 py-1 font-mono text-[11px] ${
                      zone === z ? "bg-cyan-500 text-slate-950"
                        : "border border-slate-700 text-slate-400"}`}>
                    {z}
                  </button>
                ))}
              </div>
            </div>
            <button onClick={runWhatIf} disabled={busy}
              className="w-full rounded bg-cyan-500 py-2 text-sm font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-50">
              {busy ? "running models…" : "Run what-if →"}
            </button>
          </div>
        </Section>

        <Section title="Inject live scenario" subtitle="mutates the running simulation">
          <div className="space-y-2.5">
            {SCENARIOS.map((s) => (
              <button key={s.name} onClick={() => inject(s.name)} disabled={busy}
                className="w-full rounded border border-slate-700 px-3 py-2.5 text-left hover:border-cyan-500/60 disabled:opacity-50">
                <p className="text-sm font-semibold text-slate-200">{s.label}</p>
                <p className="text-[11px] text-slate-500">{s.desc}</p>
              </button>
            ))}
          </div>
          {toast && (
            <p className="mt-3 rounded border border-cyan-500/40 bg-cyan-500/10 p-2.5 font-mono text-[11px] text-cyan-300">
              ✓ {toast}
            </p>
          )}
        </Section>

        <Section title="Before / After" subtitle="model recomputation on modified features">
          {!result && <p className="text-sm text-slate-500">run a what-if to see results</p>}
          {result && (
            <div className="space-y-3">
              {zonesToShow.slice(0, 6).map((z) => {
                const b = result.before[z], a = result.after[z];
                const delta = Math.round(a.risk - b.risk);
                return (
                  <div key={z} className="rounded border border-slate-800 p-3">
                    <div className="flex items-center justify-between">
                      <span className="font-mono text-xs text-slate-300">Zone {z}</span>
                      <span className={`font-mono text-xs font-bold ${delta > 0 ? "text-red-400" : delta < 0 ? "text-emerald-400" : "text-slate-400"}`}>
                        {delta >= 0 ? "+" : ""}{delta} risk
                      </span>
                    </div>
                    <div className="mt-2 flex items-center gap-3">
                      <RiskChip level={b.level} score={b.risk} />
                      <span className="text-slate-600">→</span>
                      <RiskChip level={a.level} score={a.risk} />
                    </div>
                    <p className="mt-2 text-[11px] text-slate-500">
                      congestion {Math.round(b.congestion_probability * 100)}% → {Math.round(a.congestion_probability * 100)}%
                      · demand {b.demand_next_30m.toFixed(1)} → {a.demand_next_30m.toFixed(1)}
                    </p>
                  </div>
                );
              })}
            </div>
          )}
        </Section>
      </div>

      {error && <ErrorNote error={error} />}

      {result && result.recommendations_after.length > 0 && (
        <Section title="What the system WOULD recommend under those conditions"
          subtitle="generated by the decision engine from the modified state">
          <div className="grid gap-3 md:grid-cols-2">
            {result.recommendations_after.slice(0, 6).map((r, i) => (
              <div key={i} className="rounded border border-slate-800 p-3">
                <p className={`font-mono text-[11px] font-bold ${r.priority === "CRITICAL" ? "text-red-400" : "text-orange-400"}`}>
                  {r.priority} · {r.recommendation_type}
                </p>
                <p className="mt-1 text-sm font-semibold text-slate-200">{r.action}</p>
                <p className="mt-1 text-[11px] text-slate-500">{r.reason}</p>
              </div>
            ))}
          </div>
        </Section>
      )}
    </div>
  );
}
