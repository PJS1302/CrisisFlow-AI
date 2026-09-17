import { Link } from "react-router-dom";

const PIPELINE = [
  { step: "DATA", desc: "6 correlated simulators stream traffic, weather, incidents, emergencies, hospital & ambulance state" },
  { step: "ANALYSIS", desc: "Ingestion → validation → cleaning → PostgreSQL/SQLite → Pandas analytics" },
  { step: "DETECTION", desc: "Isolation Forest + zone/hour statistical baselines flag spikes" },
  { step: "PREDICTION", desc: "Congestion 15-30 min · demand 30 min · hospital load 30-60 min ahead" },
  { step: "OPTIMIZATION", desc: "OR-Tools CP-SAT minimises severity-weighted response time" },
  { step: "DECISION", desc: "Transparent risk engine → grounded, actionable recommendations" },
  { step: "REAL-TIME", desc: "WebSocket pushes 7 channel types to this dashboard, live" },
];

export default function Landing() {
  return (
    <div>
      <header className="py-14 text-center">
        <p className="font-mono text-xs uppercase tracking-[0.35em] text-cyan-400">
          Real-Time Data &amp; AI Decision Intelligence
        </p>
        <h1 className="mt-3 text-5xl font-bold tracking-tight">
          CrisisFlow <span className="text-cyan-400">AI</span>
        </h1>
        <p className="mx-auto mt-4 max-w-2xl text-slate-400">
          A working command center that monitors a simulated city, detects
          anomalies, predicts emerging risks, optimizes emergency resources and
          explains every recommendation — end to end, in real time.
        </p>
        <div className="mt-8 flex justify-center gap-3">
          <Link to="/dashboard"
            className="rounded bg-cyan-500 px-5 py-2.5 text-sm font-semibold text-slate-950 hover:bg-cyan-400">
            Open Command Center →
          </Link>
          <Link to="/simulation"
            className="rounded border border-slate-700 px-5 py-2.5 text-sm font-semibold text-slate-300 hover:border-slate-500">
            Try the What-If Lab
          </Link>
        </div>
      </header>

      <section className="grid gap-3 md:grid-cols-7">
        {PIPELINE.map((p, i) => (
          <div key={p.step} className="rounded-lg border border-slate-800 bg-slate-900/60 p-3">
            <p className="font-mono text-[10px] text-cyan-400">{String(i + 1).padStart(2, "0")}</p>
            <h3 className="mt-1 font-mono text-xs font-bold tracking-wider text-slate-200">{p.step}</h3>
            <p className="mt-1.5 text-[11px] leading-snug text-slate-500">{p.desc}</p>
          </div>
        ))}
      </section>

      <section className="mt-10 rounded-lg border border-slate-800 bg-slate-900/60 p-5">
        <h2 className="font-mono text-sm uppercase tracking-wider text-slate-400">
          The demo story
        </h2>
        <p className="mt-3 max-w-4xl text-sm leading-relaxed text-slate-400">
          “At 10:30 I injected a simulated major accident and heavy rainfall on
          the <Link to="/simulation" className="text-cyan-400 hover:underline">What-If Lab</Link> page.
          The system detected the traffic anomaly, predicted 15-30 minute
          congestion, recomputed emergency demand, ran the OR-Tools allocation
          model, recommended a different ambulance and hospital — and every
          panel on the <Link to="/dashboard" className="text-cyan-400 hover:underline">dashboard</Link> updated
          live over WebSockets.” Every number in that story is grounded in the
          database, the models, or the optimizer — never invented.
        </p>
      </section>

      <p className="mt-8 text-center font-mono text-[11px] text-slate-600">
        Decision-support prototype · risk scores are heuristic, not validated
        scientific or medical instruments.
      </p>
    </div>
  );
}
