import { useCallback, useEffect, useState } from "react";
import { apiGet, apiPatch } from "../lib/api";
import type { Recommendation } from "../lib/types";
import { useLive } from "../lib/ws";
import { ErrorNote, Loading, PRIORITY_COLORS, Section } from "../components/ui";

export default function Recommendations() {
  const [rows, setRows] = useState<Recommendation[] | null>(null);
  const [error, setError] = useState("");
  const { version } = useLive();

  const load = useCallback(() => {
    apiGet<{ recommendations: Recommendation[] }>("/recommendations?limit=60")
      .then((d) => setRows(d.recommendations))
      .catch((e) => setError(String(e)));
  }, []);

  useEffect(load, [load, version]);

  const setStatus = async (id: number, status: string) => {
    try {
      await apiPatch(`/recommendations/${id}`, { status });
      load();
    } catch (e) {
      setError(String(e));
    }
  };

  if (error) return <ErrorNote error={error} />;
  if (!rows) return <Loading label="Loading decision log…" />;

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold">AI Decisions &amp; Recommendations</h1>
        <p className="mt-0.5 text-xs text-slate-500">
          every reason string cites the numbers that triggered it — persisted to
          the recommendations table
        </p>
      </div>

      <div className="space-y-3">
        {rows.length === 0 && (
          <Section title="Nothing yet"><p className="text-sm text-slate-500">
            run a few simulation cycles or inject a scenario on the What-If Lab.
          </p></Section>
        )}
        {rows.map((r) => (
          <div key={r.id} className="rounded-lg border border-slate-800 bg-slate-900/60 p-4">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
              <span className={`font-mono text-xs font-bold ${PRIORITY_COLORS[r.priority]}`}>
                {r.priority}
              </span>
              <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-[11px] text-slate-400">
                {r.recommendation_type}
              </span>
              {r.zone_id && (
                <span className="font-mono text-[11px] text-cyan-400">Zone {r.zone_id}</span>
              )}
              <span className="ml-auto font-mono text-[11px] text-slate-600">
                {r.timestamp?.slice(11, 19)} · {r.status}
              </span>
            </div>
            <p className="mt-2 text-sm font-semibold text-slate-200">{r.action}</p>
            <p className="mt-1 text-xs leading-relaxed text-slate-400">{r.reason}</p>
            {r.expected_impact && (
              <p className="mt-1.5 text-xs text-emerald-400/80">→ {r.expected_impact}</p>
            )}
            {r.id && r.status === "PENDING" && (
              <div className="mt-3 flex gap-2">
                <button onClick={() => setStatus(r.id!, "ACKNOWLEDGED")}
                  className="rounded border border-emerald-500/40 px-2.5 py-1 font-mono text-[11px] text-emerald-400 hover:bg-emerald-500/10">
                  acknowledge
                </button>
                <button onClick={() => setStatus(r.id!, "DISMISSED")}
                  className="rounded border border-slate-700 px-2.5 py-1 font-mono text-[11px] text-slate-500 hover:text-slate-300">
                  dismiss
                </button>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
