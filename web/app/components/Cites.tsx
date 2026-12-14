"use client";
import { useState } from "react";

type Ex = { id: number; company: string; filed: string; link: string; raw: string; holder?: string | null };

export default function Cites({ field, examples, label }: { field: string; examples: Ex[]; label?: string }) {
  const [quotes, setQuotes] = useState<Record<number, string>>({});
  const [loaded, setLoaded] = useState(false);
  async function load() {
    if (loaded) return;
    setLoaded(true);
    const out: Record<number, string> = {};
    const shards = [...new Set(examples.map((e) => Math.floor(e.id / 100)))];
    await Promise.all(shards.map(async (k) => {
      try {
        const j = await (await fetch(`/qs/${k}.json`)).json();
        for (const e of examples) if (Math.floor(e.id / 100) === k && j[e.id]?.[field]) out[e.id] = j[e.id][field];
      } catch { /* quotes unavailable */ }
    }));
    setQuotes(out);
  }
  if (!examples.length) return null;
  return (
    <details className="cites" onToggle={(e) => (e.target as HTMLDetailsElement).open && load()}>
      <summary>{label || `See ${examples.length} contracts behind this`}</summary>
      {examples.map((e) => (
        <div className="cite" key={e.id}>
          <a href={e.link} target="_blank" rel="noreferrer">{e.company}</a>{" "}
          <span className="small">filed {e.filed}{e.holder ? ` · favours ${e.holder}` : ""}</span>
          {e.raw ? <div>{/^[a-z_]+$/.test(e.raw) ? (e.raw.charAt(0).toUpperCase() + e.raw.slice(1)).replace(/_/g, " ") : e.raw}</div> : null}
          {quotes[e.id] ? <div className="q">&ldquo;{quotes[e.id]}&rdquo;</div> : null}
        </div>
      ))}
    </details>
  );
}
