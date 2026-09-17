import { useCallback, useEffect, useState } from "react";
import { apiGet } from "../lib/api";
import type { Incident } from "../lib/types";
import { useLive } from "../lib/ws";
import { DataTable, ErrorNote, Loading, Section, SeverityChip } from "../components/ui";

export default function Incidents() {
  const [active, setActive] = useState(true);
  const [rows, setRows] = useState<Incident[] | null>(null);
  const [error, setError] = useState("");
  const { version } = useLive();

  const load = useCallback(() => {
    apiGet<{ incidents: Incident[] }>(`/incidents?active=${active}`)
      .then((d) => setRows(d.incidents))
      .catch((e) => setError(String(e)));
  }, [active]);

  useEffect(load, [load, version]);

  if (error) return <ErrorNote error={error} />;

  return (
    <div className="space-y-5">
      <div className="flex items-end justify-between">
        <div>
          <h1 className="text-2xl font-bold">Road Incidents</h1>
          <p className="mt-0.5 text-xs text-slate-500">
            {active ? "currently active" : "historical"} — each incident raises
            congestion and emergency demand in its zone
          </p>
        </div>
        <button onClick={() => setActive(!active)}
          className="rounded border border-slate-700 px-3 py-1.5 font-mono text-xs text-slate-400 hover:text-slate-200">
          show {active ? "history" : "active only"}
        </button>
      </div>

      <Section title={`${rows?.length ?? 0} incident(s)`}>
        {!rows ? <Loading /> : (
          <DataTable
            columns={["ID", "Zone", "Type", "Severity", "Status", "Started", "Blockage"]}
            rows={rows.map((i) => [
              <span key="id" className="font-mono text-xs text-slate-500">#{String(i.id).slice(-6)}</span>,
              <span key="z" className="font-mono">Zone {i.zone_id}</span>,
              i.type.replace(/_/g, " "),
              <SeverityChip key="s" severity={i.severity} />,
              <span key="st" className={i.status === "ACTIVE" ? "text-orange-400" : "text-slate-500"}>
                {i.status}
              </span>,
              <span key="t" className="font-mono text-xs">{i.started_at.slice(11, 19)}</span>,
              <span key="b" className="font-mono text-xs">
                {i.blockage !== undefined ? `${Math.round(i.blockage * 100)}%` : "—"}
              </span>,
            ])}
          />
        )}
      </Section>
    </div>
  );
}
