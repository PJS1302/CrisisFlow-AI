import { NavLink, Outlet } from "react-router-dom";
import { useLive } from "../lib/ws";

const NAV = [
  { to: "/", label: "Home", icon: "⌂", end: true },
  { to: "/dashboard", label: "Command Center", icon: "◉" },
  { to: "/analytics", label: "Analytics", icon: "📈" },
  { to: "/predictions", label: "Predictions", icon: "🔮" },
  { to: "/incidents", label: "Incidents", icon: "⚠" },
  { to: "/resources", label: "Resources", icon: "🚑" },
  { to: "/recommendations", label: "AI Decisions", icon: "🧠" },
  { to: "/simulation", label: "What-If Lab", icon: "🧪" },
  { to: "/model-performance", label: "Model Performance", icon: "📊" },
  { to: "/assistant", label: "AI Assistant", icon: "💬" },
];

export default function Layout() {
  const { connected } = useLive();
  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <div className="flex">
        {/* Sidebar */}
        <aside className="fixed inset-y-0 left-0 z-20 w-56 border-r border-slate-800 bg-slate-950/95">
          <div className="border-b border-slate-800 px-5 py-5">
            <p className="font-mono text-[10px] uppercase tracking-[0.25em] text-cyan-400">
              Decision-support
            </p>
            <h1 className="mt-1 text-xl font-bold tracking-tight">
              CrisisFlow <span className="text-cyan-400">AI</span>
            </h1>
          </div>
          <nav className="space-y-0.5 px-3 py-4">
            {NAV.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  `flex items-center gap-2.5 rounded px-3 py-2 text-sm ${
                    isActive
                      ? "bg-cyan-500/10 text-cyan-300"
                      : "text-slate-400 hover:bg-slate-800/60 hover:text-slate-200"
                  }`}
              >
                <span className="w-4 text-center text-xs">{item.icon}</span>
                {item.label}
              </NavLink>
            ))}
          </nav>
          <div className="absolute bottom-4 w-full px-5">
            <div className="flex items-center gap-2 text-xs text-slate-500">
              <span className={`inline-block h-2 w-2 rounded-full ${connected ? "animate-pulse bg-emerald-400" : "bg-red-500"}`} />
              {connected ? "Live stream connected" : "Stream offline"}
            </div>
          </div>
        </aside>

        {/* Main */}
        <main className="ml-56 min-h-screen flex-1">
          <div className="mx-auto max-w-7xl px-6 py-6">
            <Outlet />
            <footer className="mt-10 border-t border-slate-800 pt-4 font-mono text-[11px] text-slate-600">
              CrisisFlow AI — decision-support prototype. Risk scores are not
              scientifically or medically validated.
            </footer>
          </div>
        </main>
      </div>
    </div>
  );
}
