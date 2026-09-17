/**
 * Phase 1 placeholder page.
 * Replaced by the real router + landing page + dashboard in Phases 15-16.
 */
const stack = [
  "React 18 + TypeScript + Vite",
  "Tailwind CSS (command-center theme)",
  "FastAPI + WebSocket backend (Phase 13-14)",
  "PostgreSQL + Redis (docker compose)",
  "ML + OR-Tools decision engines (Phases 6-12)",
];

const phases: { id: number; name: string; done: boolean }[] = [
  { id: 1, name: "Architecture + repository setup", done: true },
  { id: 2, name: "PostgreSQL + database models", done: false },
  { id: 3, name: "Data simulators", done: false },
  { id: 4, name: "Data ingestion pipeline", done: false },
  { id: 5, name: "EDA + analytics", done: false },
  { id: 6, name: "Congestion ML", done: false },
  { id: 7, name: "Emergency-demand ML", done: false },
  { id: 8, name: "Hospital-load ML", done: false },
  { id: 9, name: "Anomaly detection", done: false },
  { id: 10, name: "Risk engine", done: false },
  { id: 11, name: "OR-Tools optimization", done: false },
  { id: 12, name: "Decision engine", done: false },
  { id: 13, name: "FastAPI APIs", done: false },
  { id: 14, name: "WebSockets", done: false },
  { id: 15, name: "React dashboard", done: false },
  { id: 16, name: "Live map", done: false },
  { id: 17, name: "What-if simulator", done: false },
  { id: 18, name: "Explainable AI", done: false },
  { id: 19, name: "LLM assistant", done: false },
  { id: 20, name: "Testing + Docker + docs", done: false },
];

export default function App() {
  return (
    <div className="min-h-screen bg-slate-950 px-6 py-12">
      <div className="mx-auto max-w-3xl">
        <header className="border-b border-slate-800 pb-6">
          <p className="font-mono text-xs uppercase tracking-[0.3em] text-cyan-400">
            Decision-support prototype
          </p>
          <h1 className="mt-2 text-4xl font-bold tracking-tight text-slate-50">
            CrisisFlow <span className="text-cyan-400">AI</span>
          </h1>
          <p className="mt-2 text-slate-400">
            Real-Time Data &amp; AI Decision Intelligence Platform — Phase 1
            foundation verified.
          </p>
        </header>

        <section className="mt-8 grid gap-6 md:grid-cols-2">
          <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-5">
            <h2 className="font-mono text-sm uppercase tracking-wider text-slate-400">
              Stack
            </h2>
            <ul className="mt-3 space-y-2 text-sm text-slate-300">
              {stack.map((item) => (
                <li key={item} className="flex gap-2">
                  <span className="text-cyan-400">▸</span>
                  {item}
                </li>
              ))}
            </ul>
          </div>

          <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-5">
            <h2 className="font-mono text-sm uppercase tracking-wider text-slate-400">
              Build phases
            </h2>
            <ul className="mt-3 space-y-1.5 font-mono text-xs">
              {phases.map((p) => (
                <li key={p.id} className="flex items-center gap-2">
                  <span className={p.done ? "text-emerald-400" : "text-slate-600"}>
                    {p.done ? "●" : "○"}
                  </span>
                  <span className="text-slate-500">Phase {String(p.id).padStart(2, "0")}</span>
                  <span className={p.done ? "text-slate-200" : "text-slate-500"}>
                    {p.name}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        </section>

        <footer className="mt-10 border-t border-slate-800 pt-4 font-mono text-xs text-slate-500">
          API health:{" "}
          <a className="text-cyan-400 hover:underline" href="/api/v1/health">
            /api/v1/health
          </a>{" "}
          · Risk scores are not scientifically validated — prototype only.
        </footer>
      </div>
    </div>
  );
}
