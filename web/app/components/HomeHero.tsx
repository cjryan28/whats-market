"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import Cites from "./Cites";
import type { Sheet } from "@/lib/data";

type Opt = [string, string, number];

// One colour per section, like fuel types on a power map.
export const INK: Record<string, string> = {
  scope: "#b07a2a",
  term_and_cancellation: "#3f6a87",
  unit_economics: "#5c7a35",
  strategic_rights_and_protections: "#9a4636",
};

export default function HomeHero({ n, initial, types, industries }: { n: number; initial: Sheet; types: Opt[]; industries: Opt[] }) {
  const [type, setType] = useState(initial.type);
  const [industry, setIndustry] = useState(initial.industry);
  const [sheet, setSheet] = useState(initial);
  const [drawn, setDrawn] = useState(false);
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState<string | null>(null);

  // Draw the strokes in after the first paint, then let widths glide between agreements.
  useEffect(() => { const t = setTimeout(() => setDrawn(true), 60); return () => clearTimeout(t); }, []);

  // The Draft button redraws the sheet for the chosen agreement and industry.
  async function draft(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true); setOpen(null);
    try { setSheet(await (await fetch(`/api/sheet?${new URLSearchParams({ type, industry })}`)).json()); } catch { /* keep the last sheet */ }
    setBusy(false);
  }
  const changed = type !== sheet.type || industry !== sheet.industry;

  return (
    <section className="hero">
      <div className="hero-words">
        <p className="kicker">
          Keep contracting simple. Standardize it where you can. Focus your negotiations on what really matters.
        </p>
        <h1>Review &lsquo;what&rsquo;s market&rsquo; as you negotiate a new, material commercial agreement.</h1>
        <p className="lede">
          <Link href="/about" className="dotted">See how {n.toLocaleString()} real commercial agreements</Link> handled each
          term, and read the clauses behind every number.
        </p>
      </div>

      <div className="paperwrap">
        <article className="paper" aria-live="polite">
          <header className="paper-head">
            <div className="eyebrow" style={{ margin: 0 }}>Commercial agreement term sheet</div>
            <form className="sheet-pick" onSubmit={draft}>
              <label><span>Agreement</span>
                <select value={type} onChange={(e) => setType(e.target.value)}>
                  <option value="">All agreements</option>
                  {types.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                </select>
              </label>
              <label><span>Industry</span>
                <select value={industry} onChange={(e) => setIndustry(e.target.value)}>
                  <option value="">Every industry</option>
                  {industries.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                </select>
              </label>
              <button type="submit" className={changed ? "ready" : ""} disabled={busy}>
                <svg className="pen" viewBox="0 0 16 16" aria-hidden="true"><path d="M11.5 1.8l2.7 2.7-8.6 8.6-3.4.7.7-3.4z M10 3.3l2.7 2.7" /></svg>
                <span>{busy ? "Drafting" : "Draft"}</span>
              </button>
            </form>
            <div className="small">
              What {sheet.n.toLocaleString()} {sheet.stage ? "first agreements with a new supplier" : "agreements"} usually say
              {sheet.widened.length ? " (too few first agreements, so every stage)" : ""}
            </div>
          </header>

          {sheet.n < 30 ? <p className="small warn">Only {sheet.n} agreements. Too few to call anything normal.</p> : null}

          <div className="flows">
            {sheet.sections.map((s) => s.terms.length ? (
              <div className="flow" key={s.key} style={{ ["--c" as any]: INK[s.key] }}>
                <div className="flow-label">{s.label}</div>
                {s.terms.map((t) => {
                  const isOpen = open === t.name;
                  return (
                    <div className={`flow-row${isOpen ? " open" : ""}`} key={t.name}>
                      <button type="button" className="flow-btn" aria-expanded={isOpen} onClick={() => setOpen(isOpen ? null : t.name)}
                        title={`In ${Math.round(100 * t.prevalence)}% of these agreements. Click to read the clauses.`}>
                        <span className="flow-line">
                          <span className="flow-name">{t.label}</span>
                          <span className="flow-dots" />
                          <span className="flow-val">{t.typical}</span>
                        </span>
                        <span className="flow-track">
                          <span className="flow-ink" style={{ width: drawn ? `${Math.max(2, Math.round(100 * t.prevalence))}%` : 0 }} />
                          <span className="flow-pct">{Math.round(100 * t.prevalence)}%</span>
                        </span>
                      </button>
                      {isOpen && t.check ? <div className="small warn">We found more reading errors in this term. Check the clauses yourself.</div> : null}
                      {isOpen ? <Cites field={t.name} examples={t.cites} open /> : null}
                    </div>
                  );
                })}
              </div>
            ) : null)}
          </div>

          <footer className="paper-foot">
            <span className="small">Stroke length: share of agreements that include the term. Click a term to read the clauses.</span>
          </footer>
        </article>
      </div>
    </section>
  );
}
