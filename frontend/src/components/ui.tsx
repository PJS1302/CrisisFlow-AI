import type { ReactNode } from "react";

// Shared command-center UI kit.

export const LEVEL_COLORS: Record<string, string> = {
  LOW: "text-emerald-400 border-emerald-500/40 bg-emerald-500/10",
  MODERATE: "text-yellow-300 border-yellow-500/40 bg-yellow-500/10",
  HIGH: "text-orange-400 border-orange-500/40 bg-orange-500/10",
  CRITICAL: "text-red-400 border-red-500/40 bg-red-500/10",
};

export const MAP_COLORS: Record<string, string> = {
  LOW: "#22c55e", MODERATE: "#eab308", HIGH: "#f97316", CRITICAL: "#ef4444",
};

export const PRIORITY_COLORS: Record<string, string> = {
  CRITICAL: "text-red-400", HIGH: "text-orange-400",
  MEDIUM: "text-yellow-300", LOW: "text-emerald-400",
};

export function riskColor(level: string): string {
  return MAP_COLORS[level] ?? "#64748b";
}

export function Section({ title, subtitle, children, className = "" }: {
  title: string; subtitle?: string; children: ReactNode; className?: string;
}) {
  return (
    <section className={`rounded-lg border border-slate-800 bg-slate-900/60 ${className}`}>
      <header className="border-b border-slate-800 px-4 py-3">
        <h2 className="font-mono text-sm font-semibold uppercase tracking-wider text-slate-200">
          {title}
        </h2>
        {subtitle && <p className="mt-0.5 text-xs text-slate-500">{subtitle}</p>}
      </header>
      <div className="p-4">{children}</div>
    </section>
  );
}

export function KpiCard({ title, value, detail, tone = "default" }: {
  title: string; value: string; detail?: string;
  tone?: "default" | "critical" | "high" | "moderate" | "low";
}) {
  const toneClass = {
    default: "text-cyan-300",
    critical: "text-red-400", high: "text-orange-400",
    moderate: "text-yellow-300", low: "text-emerald-400",
  }[tone];
  return (
    <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-4">
      <p className="font-mono text-xs uppercase tracking-wider text-slate-500">{title}</p>
      <p className={`mt-1 text-3xl font-bold tabular-nums ${toneClass}`}>{value}</p>
      {detail && <p className="mt-1 text-xs text-slate-500">{detail}</p>}
    </div>
  );
}

export function RiskChip({ level, score }: { level: string; score?: number }) {
  return (
    <span className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 font-mono text-xs font-semibold ${LEVEL_COLORS[level] ?? LEVEL_COLORS.LOW}`}>
      {level}{score !== undefined && ` · ${Math.round(score)}`}
    </span>
  );
}

export function SeverityChip({ severity }: { severity: string }) {
  const map: Record<string, string> = {
    LOW: "text-emerald-400", MEDIUM: "text-yellow-300",
    HIGH: "text-orange-400", CRITICAL: "text-red-400",
  };
  return (
    <span className={`font-mono text-xs font-semibold ${map[severity] ?? "text-slate-400"}`}>
      {severity}
    </span>
  );
}

export function FactorBars({ factors }: {
  factors: { feature: string; contribution: number }[];
}) {
  const max = Math.max(...factors.map((f) => Math.abs(f.contribution)), 1e-9);
  return (
    <ul className="space-y-1.5">
      {factors.map((f) => (
        <li key={f.feature} className="flex items-center gap-2 text-xs">
          <span className="w-36 shrink-0 truncate text-slate-400">{f.feature}</span>
          <div className="h-2 flex-1 rounded bg-slate-800">
            <div
              className="h-2 rounded bg-cyan-500/80"
              style={{ width: `${(Math.abs(f.contribution) / max) * 100}%` }}
            />
          </div>
          <span className="w-14 shrink-0 text-right font-mono tabular-nums text-slate-500">
            {f.contribution >= 0 ? "+" : ""}{f.contribution.toFixed(3)}
          </span>
        </li>
      ))}
    </ul>
  );
}

export function DataTable({ columns, rows }: {
  columns: string[];
  rows: ReactNode[][];
}) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b border-slate-800 font-mono text-xs uppercase tracking-wider text-slate-500">
            {columns.map((c) => <th key={c} className="px-3 py-2">{c}</th>)}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i} className="border-b border-slate-800/50 hover:bg-slate-800/30">
              {row.map((cell, j) => (
                <td key={j} className="px-3 py-2 text-slate-300">{cell}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Loading({ label = "Loading live data…" }: { label?: string }) {
  return (
    <div className="flex items-center justify-center p-10 text-sm text-slate-500">
      <span className="mr-2 inline-block h-2 w-2 animate-pulse rounded-full bg-cyan-400" />
      {label}
    </div>
  );
}

export function ErrorNote({ error }: { error: string }) {
  return (
    <div className="rounded border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-300">
      {error}
    </div>
  );
}
