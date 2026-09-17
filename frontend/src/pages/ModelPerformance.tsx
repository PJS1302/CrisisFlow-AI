import { useEffect, useState } from "react";
import { apiGet } from "../lib/api";
import type { ModelPerformance, ModelReport } from "../lib/types";
import { DataTable, ErrorNote, FactorBars, Loading, Section } from "../components/ui";

function ReportCard({ title, report }: { title: string; report: ModelReport }) {
  const metricKeys = Object.keys(
    Object.values(report.candidates)[0] ?? {},
  ) as (keyof (typeof report.candidates)[string])[];
  return (
    <Section title={title} subtitle={report.label}>
      <div className="mb-3 flex flex-wrap gap-x-6 gap-y-1 text-xs text-slate-500">
        <span>rows: <span className="font-mono text-slate-300">{report.rows.toLocaleString()}</span></span>
        {report.positive_rate !== undefined && (
          <span>positive rate: <span className="font-mono text-slate-300">{(report.positive_rate * 100).toFixed(1)}%</span></span>
        )}
        <span>selected: <span className="font-mono font-bold text-cyan-300">{report.selected}</span></span>
      </div>

      <DataTable
        columns={["model", ...metricKeys.map(String)]}
        rows={Object.entries(report.candidates).map(([name, metrics]) => [
          <span key="n" className={name === report.selected ? "font-bold text-cyan-300" : ""}>
            {name}{name === report.selected ? " ✓" : ""}
          </span>,
          ...metricKeys.map((k) => (
            <span key={k} className="font-mono text-xs tabular-nums">
              {metrics[k] === null ? "—" : String(metrics[k])}
            </span>
          )),
        ])}
      />

      <p className="mt-3 rounded border border-slate-800 bg-slate-950/60 p-2.5 text-[11px] leading-relaxed text-slate-400">
        <span className="font-mono text-slate-500">selection: </span>
        {report.selection_rationale}
      </p>

      {report.global_importance.length > 0 && (
        <div className="mt-4">
          <p className="mb-2 font-mono text-[11px] uppercase tracking-wider text-slate-500">
            Global feature importance
          </p>
          <FactorBars factors={report.global_importance.map((g) => ({
            feature: g.feature, contribution: g.importance,
          }))} />
        </div>
      )}

      {report.decision_thresholds && (
        <p className="mt-3 font-mono text-[11px] text-slate-500">
          tuned decision thresholds: {JSON.stringify(report.decision_thresholds)}
        </p>
      )}
    </Section>
  );
}

export default function ModelPerformance() {
  const [perf, setPerf] = useState<ModelPerformance | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    apiGet<ModelPerformance>("/model/performance").then(setPerf).catch((e) => setError(String(e)));
  }, []);

  if (error) return <ErrorNote error={error} />;
  if (!perf) return <Loading label="Loading evaluation report…" />;

  if (!perf.trained) {
    return (
      <div className="space-y-4">
        <h1 className="text-2xl font-bold">Model Performance</h1>
        <ErrorNote error={perf.note ?? "No trained artifacts found."} />
        <p className="text-sm text-slate-400">
          The system runs on documented heuristic fallbacks. Train the models with:
        </p>
        <pre className="rounded border border-slate-800 bg-slate-950 p-4 font-mono text-xs text-cyan-300">
{`python scripts/generate_history.py --days 14
python scripts/train_models.py`}
        </pre>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold">Model Performance</h1>
        <p className="mt-0.5 text-xs text-slate-500">
          time-ordered split (last 20% = test, no shuffling) · trained {perf.trained_at?.slice(0, 19)}
        </p>
      </div>
      {perf.congestion && <ReportCard title="1 · Traffic Congestion Prediction" report={perf.congestion} />}
      {perf.demand && <ReportCard title="2 · Emergency Demand Forecast" report={perf.demand} />}
      {perf.hospital && <ReportCard title="3 · Hospital Load Forecast" report={perf.hospital} />}
      {perf.anomaly && (
        <Section title="4 · Anomaly Detection" subtitle="Isolation Forest + statistical baselines">
          <pre className="overflow-x-auto rounded border border-slate-800 bg-slate-950 p-3 font-mono text-[11px] text-slate-400">
            {JSON.stringify(perf.anomaly, null, 2)}
          </pre>
        </Section>
      )}
      <p className="font-mono text-[11px] text-slate-600">
        Models are re-trainable offline; the live loop only ever loads artifacts
        for inference (train/infer separation).
      </p>
    </div>
  );
}
