import { useState } from "react";
import { apiPost } from "../lib/api";
import type { AssistantResult } from "../lib/types";
import { ErrorNote, Section } from "../components/ui";

interface ChatItem extends AssistantResult { at: string }

const SUGGESTIONS = [
  "Why is Zone B critical?",
  "What is causing the congestion in Zone C?",
  "Which ambulance should be deployed?",
  "What happens if rainfall increases by 30%?",
];

export default function Assistant() {
  const [question, setQuestion] = useState("");
  const [chat, setChat] = useState<ChatItem[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const ask = async (q: string) => {
    if (!q.trim()) return;
    setBusy(true); setError("");
    try {
      const res = await apiPost<AssistantResult>("/assistant/ask", { question: q });
      setChat((prev) => [{ ...res, at: new Date().toLocaleTimeString() }, ...prev]);
      setQuestion("");
    } catch (e) { setError(String(e)); }
    setBusy(false);
  };

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <div>
        <h1 className="text-2xl font-bold">AI Assistant</h1>
        <p className="mt-0.5 text-xs text-slate-500">
          answers are composed ONLY from the live snapshot — models, risk engine
          and optimizer outputs. No invented statistics.
        </p>
      </div>

      <div className="flex flex-wrap gap-2">
        {SUGGESTIONS.map((s) => (
          <button key={s} onClick={() => ask(s)} disabled={busy}
            className="rounded border border-slate-700 px-3 py-1.5 text-xs text-slate-400 hover:border-cyan-500/60 hover:text-cyan-300 disabled:opacity-50">
            {s}
          </button>
        ))}
      </div>

      <div className="flex gap-2">
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && ask(question)}
          placeholder="Ask about any zone, prediction, resource or scenario…"
          className="flex-1 rounded border border-slate-700 bg-slate-900 px-4 py-2.5 text-sm text-slate-200 placeholder:text-slate-600 focus:border-cyan-500 focus:outline-none"
        />
        <button onClick={() => ask(question)} disabled={busy}
          className="rounded bg-cyan-500 px-5 py-2.5 text-sm font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-50">
          {busy ? "…" : "Ask"}
        </button>
      </div>

      {error && <ErrorNote error={error} />}

      <div className="space-y-3">
        {chat.map((c, i) => (
          <div key={i} className="rounded-lg border border-slate-800 bg-slate-900/60 p-4">
            <p className="font-mono text-xs text-slate-500">❯ {c.question}</p>
            <p className="mt-2 text-sm leading-relaxed text-slate-200">{c.answer}</p>
            <p className="mt-2 font-mono text-[10px] text-slate-600">
              {c.at} · grounded in: {c.grounded_in.join(", ")}
              {c.llm_mode ? " · LLM mode" : " · rule engine"}
            </p>
          </div>
        ))}
        {chat.length === 0 && (
          <Section title="How it works">
            <p className="text-xs leading-relaxed text-slate-400">
              database / analytics → structured context → grounded answer.
              When an <code className="text-cyan-400">OPENAI_API_KEY</code> is
              configured the same context is passed to an LLM under a strict
              “use only this data” system prompt; otherwise the deterministic
              rule engine answers.
            </p>
          </Section>
        )}
      </div>
    </div>
  );
}
