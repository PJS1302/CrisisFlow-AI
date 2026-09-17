import { useEffect, useState } from "react";
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer,
  Scatter, ScatterChart, Tooltip as RTooltip, XAxis, YAxis, ZAxis,
} from "recharts";
import { apiGet } from "../lib/api";
import { ErrorNote, KpiCard, Loading, Section } from "../components/ui";

interface Summary {
  days: number;
  congestion_by_hour: { hour: number; congestion: number }[];
  rain_vs_speed: { correlation: number; points: { rainfall: number; speed: number }[] };
  incidents_by_condition: { condition: string; incidents: number }[];
  emergencies_by_zone: Record<string, unknown>[];
  hospital_occupancy_trend: { time: string; ratio: number }[];
  response: { avg_congestion: number; peak_congestion: number };
  row_counts: Record<string, number>;
}

const chartAxis = { stroke: "#475569", fontSize: 11 };
const tooltipStyle = { backgroundColor: "#0f172a", border: "1px solid #334155", fontSize: 12 };

export default function Analytics() {
  const [data, setData] = useState<Summary | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    apiGet<Summary>("/analytics/summary?days=3").then(setData).catch((e) => setError(String(e)));
  }, []);

  if (error) return <ErrorNote error={error} />;
  if (!data) return <Loading label="Crunching history…" />;

  const rainCorr = data.rain_vs_speed.correlation;

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold">Data Analytics</h1>
        <p className="mt-0.5 text-xs text-slate-500">
          last {data.days} day(s) · {Object.values(data.row_counts).reduce((a, b) => a + b, 0).toLocaleString()} rows analysed
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        <KpiCard title="Rainfall ↔ Speed correlation" value={rainCorr.toFixed(2)}
          detail={rainCorr < -0.4 ? "strong negative — rain slows traffic" : "weak relationship in window"}
          tone={rainCorr < -0.4 ? "low" : "default"} />
        <KpiCard title="Avg congestion" value={`${Math.round(data.response.avg_congestion * 100)}%`}
          detail="across all zones" />
        <KpiCard title="Peak congestion" value={`${Math.round(data.response.peak_congestion * 100)}%`}
          detail="worst 5-min window" tone="high" />
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <Section title="Congestion by hour" subtitle="city average — rush peaks visible">
          <ResponsiveContainer width="100%" height={220}>
            <AreaChart data={data.congestion_by_hour}>
              <CartesianGrid stroke="#1e293b" />
              <XAxis dataKey="hour" {...chartAxis} />
              <YAxis domain={[0, 1]} {...chartAxis} />
              <RTooltip contentStyle={tooltipStyle} />
              <Area dataKey="congestion" stroke="#22d3ee" fill="#22d3ee" fillOpacity={0.15} />
            </AreaChart>
          </ResponsiveContainer>
        </Section>

        <Section title={`Rainfall vs speed (r = ${rainCorr.toFixed(2)})`}
          subtitle="each point = one zone observation">
          <ResponsiveContainer width="100%" height={220}>
            <ScatterChart>
              <CartesianGrid stroke="#1e293b" />
              <XAxis dataKey="rainfall" name="rainfall mm/h" {...chartAxis} />
              <YAxis dataKey="speed" name="km/h" {...chartAxis} />
              <ZAxis range={[12, 12]} />
              <RTooltip contentStyle={tooltipStyle} />
              <Scatter data={data.rain_vs_speed.points} fill="#22d3ee" fillOpacity={0.5} />
            </ScatterChart>
          </ResponsiveContainer>
        </Section>

        <Section title="Incidents by weather condition" subtitle="rain breeds accidents">
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={data.incidents_by_condition}>
              <CartesianGrid stroke="#1e293b" />
              <XAxis dataKey="condition" {...chartAxis} />
              <YAxis {...chartAxis} />
              <RTooltip contentStyle={tooltipStyle} />
              <Bar dataKey="incidents">
                {data.incidents_by_condition.map((entry, i) => (
                  <Cell key={i} fill={entry.condition.includes("RAIN") || entry.condition === "STORM" ? "#f97316" : "#0ea5e9"} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </Section>

        <Section title="Hospital emergency load" subtitle="city average occupancy ratio (15-min)">
          <ResponsiveContainer width="100%" height={220}>
            <AreaChart data={data.hospital_occupancy_trend}>
              <CartesianGrid stroke="#1e293b" />
              <XAxis dataKey="time" tickFormatter={(t: string) => t.slice(11, 16)} {...chartAxis} />
              <YAxis domain={[0, 1]} {...chartAxis} />
              <RTooltip contentStyle={tooltipStyle} />
              <Area dataKey="ratio" stroke="#a78bfa" fill="#a78bfa" fillOpacity={0.15} />
            </AreaChart>
          </ResponsiveContainer>
        </Section>

        <Section title="Emergency requests by zone" subtitle="volume by severity" className="lg:col-span-2">
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={data.emergencies_by_zone}>
              <CartesianGrid stroke="#1e293b" />
              <XAxis dataKey="zone_id" {...chartAxis} />
              <YAxis {...chartAxis} />
              <RTooltip contentStyle={tooltipStyle} />
              <Bar dataKey="low" stackId="a" fill="#22c55e" name="LOW" />
              <Bar dataKey="medium" stackId="a" fill="#eab308" name="MEDIUM" />
              <Bar dataKey="high" stackId="a" fill="#f97316" name="HIGH" />
              <Bar dataKey="critical" stackId="a" fill="#ef4444" name="CRITICAL" />
            </BarChart>
          </ResponsiveContainer>
        </Section>
      </div>
    </div>
  );
}
