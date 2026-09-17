import { useEffect, useState } from "react";
import { apiGet } from "../lib/api";
import type { ModelPerformance, PredictionOut, ZoneRisk } from "../lib/types";
import { ErrorNote, FactorBars, Loading, RiskChip, Section } from "../components/ui";

interface PredictionRow {
  zone_id: string;
  name: string;
  congestion: PredictionOut;
  demand: PredictionOut;
  risk: ZoneRisk;
}

export default function Predictions() {
  const [rows, setRows] = useState<PredictionRow[] | null>(null);
  const [selected, setSelected] = useState("B");
  const [perf, setPerf] = useState<ModelPerformance | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    apiGet<{ predictions: PredictionRow[] }>("/predictions")
      .then((d) => {
        setRows(d.predictions);
        if (d.predictions.length && !d.predictions.some((p) => p.zone_id === selected)) {
          setSelected(d.predictions[0].zone_id);
        }
      })
      .catch((e) => setError(String(e)));
    apiGet<ModelPerformance>("/model/performance").then(setPerf).catch(() => setPerf(null));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (error) return <ErrorNote error={error} />;
  if (!rows) return <Loading label="Loading model outputs…" />;

  const zone = rows.find((r) => r.zone_id === selected) ?? rows[0];
  const globalImportance = perf?.congestion?.global_importance ?? [];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">ML Predictions</h1>
          <p className="mt-0.5 text-xs text-slate-500">
            congestion 15-30 min ahead · emergency demand 30 min ahead — explainable
          </p>
        </div>
        <div className="flex gap-1.5">
          {rows.map((r) => (
            <button key={r.zone_id} onClick={() => setSelected(r.zone_id)}
              className={`rounded px-3 py-1.5 font-mono text-xs ${
                r.zone_id === selected
                  ? "bg-cyan-500 text-slate-950"
                  : "border border-slate-700 text-slate-400 hover:text-slate-200"}`}>
              Zone {r.zone_id}
            </button>
          ))}
        </div>
      </div>

      <div className="grid gap-5 md:grid-cols-2">
        <Section title="Congestion Probability" subtitle={`Zone ${zone.zone_id} · ${zone.name} · horizon 30 min`}>
          <div className="flex items-baseline gap-3">
            <span className="text-5xl font-bold text-cyan-300">
              {Math.round((zone.congestion?.probability ?? 0) * 100)}%
            </span>
            <span className="text-xs text-slate-500">
              model: {zone.congestion?.model_version}
            </span>
          </div>
          <div className="mt-4">
            <p className="mb-2 font-mono text-[11px] uppercase tracking-wider text-slate-500">
              Top factors (SHAP)
            </p>
            <FactorBars factors={zone.congestion?.top_factors ?? []} />
          </div>
        </Section>

        <Section title="Emergency Demand Forecast" subtitle={`next 30 min in Zone ${zone.zone_id}`}>
          <div className="flex items-baseline gap-3">
            <span className="text-5xl font-bold text-violet-300">
              {(zone.demand?.value ?? 0).toFixed(1)}
            </span>
            <span className="text-xs text-slate-500">
              expected requests · model: {zone.demand?.model_version}
            </span>
          </div>
          <div className="mt-4">
            <p className="mb-2 font-mono text-[11px] uppercase tracking-wider text-slate-500">
              Contributing signals
            </p>
            <FactorBars factors={zone.demand?.top_factors ?? []} />
          </div>
        </Section>
      </div>

      <Section title="Current zone risk" subtitle="fed by these predictions">
        <div className="flex flex-wrap items-center gap-4">
          <RiskChip level={zone.risk.level} score={zone.risk.overall} />
          {Object.entries(zone.risk.sub_risks).map(([k, v]) => (
            <div key={k} className="text-xs">
              <span className="text-slate-500">{k}: </span>
              <span className="font-mono text-slate-300">{v.toFixed(2)}</span>
            </div>
          ))}
        </div>
      </Section>

      {globalImportance.length > 0 && (
        <Section title="Global feature importance" subtitle="congestion model — all features">
          <FactorBars factors={globalImportance.map((g) => ({ feature: g.feature, contribution: g.importance }))} />
        </Section>
      )}
    </div>
  );
}
