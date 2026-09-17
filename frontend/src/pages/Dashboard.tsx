import { useCallback, useEffect, useState } from "react";
import { apiGet } from "../lib/api";
import type { Overview } from "../lib/types";
import { useLive } from "../lib/ws";
import ZoneMap from "../components/ZoneMap";
import {
  ErrorNote, FactorBars, KpiCard, Loading, PRIORITY_COLORS, RiskChip, Section,
} from "../components/ui";

export default function Dashboard() {
  const { version, messages } = useLive();
  const [data, setData] = useState<Overview | null>(null);
  const [error, setError] = useState("");

  const refresh = useCallback(() => {
    apiGet<Overview>("/overview").then(setData).catch((e) => setError(String(e)));
  }, []);

  useEffect(() => {
    refresh();
    const t = window.setInterval(refresh, 10000);
    return () => window.clearInterval(t);
  }, [refresh]);

  useEffect(() => {
    if (version > 0) refresh();
  }, [version, refresh]);

  if (error) return <ErrorNote error={error} />;
  if (!data) return <Loading label="Connecting to the live pipeline…" />;

  const k = data.kpis;
  const worst = [...data.zones].sort((a, b) => b.risk.overall - a.risk.overall)[0];
  const topRec = data.recommendations[0];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h1 className="text-2xl font-bold">Real-Time Command Center</h1>
          <p className="mt-0.5 text-xs text-slate-500">
            sim clock {data.sim_time.slice(11, 19)} · cycle #{data.cycle} ·
            solver {data.solver} · models {data.model_trained ? "trained" : "heuristic fallback"}
          </p>
        </div>
        <RiskChip level={k.overall_level} score={k.overall_risk} />
      </div>

      {/* KPI row */}
      <div className="grid gap-4 md:grid-cols-4">
        <KpiCard title="City Risk" value={`${Math.round(k.overall_risk)}%`}
          detail={`worst zone: ${worst?.zone_id ?? "-"} @ ${Math.round(worst?.risk.overall ?? 0)}`}
          tone={k.overall_level === "CRITICAL" ? "critical" : k.overall_level === "HIGH" ? "high" : "moderate"} />
        <KpiCard title="Congestion 15-30m" value={`${Math.round(k.avg_congestion_prediction * 100)}%`}
          detail="avg zone probability" />
        <KpiCard title="Demand next 30m" value={`${Math.round(k.demand_next_30m_city)}`}
          detail="predicted citywide requests" />
        <KpiCard title="Hospital load" value={`${Math.round(k.hospital_load_avg * 100)}%`}
          detail="avg emergency occupancy" />
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <Section title="Live Map" subtitle="circle size & colour = zone risk"
          className="lg:col-span-2">
          <ZoneMap zones={data.zones} />
        </Section>

        <div className="space-y-5">
          <Section title="Zone Risk" subtitle="transparent weighted score">
            <ul className="space-y-2.5">
              {data.zones.map((z) => (
                <li key={z.zone_id}>
                  <div className="flex items-center justify-between text-xs">
                    <span className="text-slate-300">Zone {z.zone_id} · {z.name}</span>
                    <RiskChip level={z.risk.level} score={z.risk.overall} />
                  </div>
                  <div className="mt-1 h-1.5 rounded bg-slate-800">
                    <div className="h-1.5 rounded bg-gradient-to-r from-cyan-500 to-cyan-300"
                      style={{ width: `${Math.min(100, z.risk.overall)}%` }} />
                  </div>
                </li>
              ))}
            </ul>
          </Section>

          <Section title="Live Feed" subtitle="websocket events">
            <ul className="max-h-56 space-y-1.5 overflow-y-auto font-mono text-[11px]">
              {data.feed.length === 0 && <li className="text-slate-600">waiting for events…</li>}
              {data.feed.map((f, i) => (
                <li key={i} className="flex gap-2">
                  <span className={
                    f.kind === "EMERGENCY" ? "text-red-400" :
                      f.kind === "INCIDENT" ? "text-orange-400" :
                        f.kind === "ANOMALY" ? "text-yellow-300" :
                          f.kind === "AI" ? "text-cyan-300" : "text-slate-500"}>
                    {f.kind}
                  </span>
                  <span className="truncate text-slate-400">{f.text}</span>
                </li>
              ))}
            </ul>
          </Section>
        </div>
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <Section title="Predictions" subtitle="per-zone model output">
          <div className="space-y-3">
            {data.zones.map((z) => (
              <div key={z.zone_id} className="rounded border border-slate-800 p-3">
                <div className="flex items-center justify-between">
                  <span className="font-mono text-xs text-slate-300">Zone {z.zone_id}</span>
                  <span className="text-[11px] text-slate-500">
                    {z.predictions.congestion?.model_version ?? "-"}
                  </span>
                </div>
                <p className="mt-1 text-sm text-slate-300">
                  congestion <span className="font-bold text-cyan-300">
                    {Math.round((z.predictions.congestion?.probability ?? 0) * 100)}%
                  </span>{" "}
                  · demand <span className="font-bold text-cyan-300">
                    {(z.predictions.demand?.value ?? 0).toFixed(1)}
                  </span>
                </p>
              </div>
            ))}
          </div>
        </Section>

        <Section title="Top AI Recommendation" subtitle="grounded in live data">
          {topRec ? (
            <div>
              <p className={`font-mono text-xs font-bold ${PRIORITY_COLORS[topRec.priority]}`}>
                {topRec.priority} · {topRec.recommendation_type}
              </p>
              <p className="mt-2 text-sm font-semibold text-slate-200">{topRec.action}</p>
              <p className="mt-2 text-xs leading-relaxed text-slate-400">{topRec.reason}</p>
              {topRec.expected_impact && (
                <p className="mt-2 text-xs text-emerald-400/80">→ {topRec.expected_impact}</p>
              )}
            </div>
          ) : <p className="text-sm text-slate-500">no recommendations this cycle</p>}
        </Section>

        <Section title={`Active Incidents (${data.incidents.length})`}
          subtitle={data.anomalies.length ? `${data.anomalies.length} anomaly signal(s)` : "no anomalies"}>
          <ul className="space-y-2 text-xs">
            {data.incidents.slice(0, 6).map((i) => (
              <li key={i.id} className="flex items-center justify-between rounded border border-slate-800 px-2.5 py-1.5">
                <span className="text-slate-300">{i.type.replace(/_/g, " ")} · Z{i.zone_id}</span>
                <span className={i.severity === "CRITICAL" ? "text-red-400" : "text-orange-400"}>
                  {i.severity}
                </span>
              </li>
            ))}
            {data.incidents.length === 0 && <li className="text-slate-600">all clear</li>}
          </ul>
        </Section>
      </div>

      {data.zones[0]?.predictions.congestion?.top_factors && (
        <Section title="Why the top congestion call?"
          subtitle={`Zone ${worst?.zone_id} — SHAP contributions from the selected model`}>
          <FactorBars factors={worst?.predictions.congestion?.top_factors ?? []} />
        </Section>
      )}

      {messages.length > 0 && messages[0].type === "recommendation_update" && (
        <p className="font-mono text-[11px] text-cyan-400">
          ⟳ new recommendation pushed over WebSocket just now
        </p>
      )}
    </div>
  );
}
