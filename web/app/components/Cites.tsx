"use client";
import { useEffect, useState } from "react";

type Ex = { id: number; company: string; filed: string; link: string; raw: string; holder?: string | null };

const plain = (s: string) => (/^[a-z_]+$/.test(s) ? (s.charAt(0).toUpperCase() + s.slice(1)).replace(/_/g, " ") : s);

// Quotes live in /qs/<id/100>.json; fetch only the shards needed.
async function loadQuotes(field: string, examples: Ex[]) {
  const out: Record<number, string> = {};
  const shards = [...new Set(examples.map((e) => Math.floor(e.id / 100)))];
  await Promise.all(shards.map(async (k) => {
    try {
      const j = await (await fetch(`/qs/${k}.json`)).json();
      for (const e of examples) if (Math.floor(e.id / 100) === k && j[e.id]?.[field]) out[e.id] = j[e.id][field];
    } catch { /* quotes unavailable */ }
  }));
  return out;
}

function List({ examples, quotes }: { examples: Ex[]; quotes: Record<number, string> }) {
  return (
    <>
      {examples.map((e) => (
        <div className="cite" key={e.id}>
          <a href={e.link} target="_blank" rel="noreferrer">{e.company}</a>{" "}
          <span className="small">filed {e.filed}{e.holder ? ` · favours ${e.holder}` : ""}</span>
          {quotes[e.id] ? <div className="q">&ldquo;{quotes[e.id]}&rdquo;</div> : e.raw ? <div>{plain(e.raw)}</div> : null}
        </div>
      ))}
    </>
  );
}

// open: show the clauses straight away (used inside the home page's term sheet)
export default function Cites({ field, examples, label, open }: { field: string; examples: Ex[]; label?: string; open?: boolean }) {
  const [quotes, setQuotes] = useState<Record<number, string>>({});
  const [loaded, setLoaded] = useState(false);
  const load = async () => { if (loaded) return; setLoaded(true); setQuotes(await loadQuotes(field, examples)); };
  useEffect(() => { if (open) load(); }); // eslint-disable-line react-hooks/exhaustive-deps
  if (!examples.length) return null;
  if (open) return <div className="cites-open"><List examples={examples} quotes={quotes} /></div>;
  return (
    <details className="cites" onToggle={(e) => (e.target as HTMLDetailsElement).open && load()}>
      <summary>{label || `See ${examples.length} contracts behind this`}</summary>
      <List examples={examples} quotes={quotes} />
    </details>
  );
}
