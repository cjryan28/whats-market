"use client";
import { useRef } from "react";

type Opt = [string, string, number]; // value, label, count

// Inline filters that read as a sentence; changing one reloads the page.
export default function Picker({ q, type, industry, stage, types, industries, stages }: {
  q?: string; type?: string; industry?: string; stage?: string;
  types: Opt[]; industries: Opt[]; stages: Opt[];
}) {
  const form = useRef<HTMLFormElement>(null);
  const submit = () => form.current?.requestSubmit();
  return (
    <form ref={form} className="picker" method="get" action="/deal">
      {q ? <input type="hidden" name="q" value={q} /> : null}
      <label>Deal
        <select name="type" defaultValue={type || ""} onChange={submit}>
          <option value="">All deals</option>
          {types.map(([v, l, n]) => <option key={v} value={v}>{l} ({n})</option>)}
        </select>
      </label>
      <label>Industry
        <select name="industry" defaultValue={industry || ""} onChange={submit}>
          <option value="">All industries</option>
          {industries.map(([v, l, n]) => <option key={v} value={v}>{l} ({n})</option>)}
        </select>
      </label>
      <label>Stage
        <select name="stage" defaultValue={stage || "any"} onChange={submit}>
          <option value="any">Any stage</option>
          {stages.map(([v, l, n]) => <option key={v} value={v}>{l} ({n})</option>)}
        </select>
      </label>
      <noscript><button type="submit">Show</button></noscript>
    </form>
  );
}
