"use client";
import { useState } from "react";
import Link from "next/link";
import Cites from "../components/Cites";

const SECTION_LABEL: Record<string, string> = {
  scope: "Scope and supply",
  term_and_cancellation: "Term and exit",
  unit_economics: "Economics",
  strategic_rights_and_protections: "Rights and protections",
};

const EXAMPLES = [
  "We're a mid-size medical device company signing our first contract manufacturing agreement with a new supplier in Asia for a Class II device.",
  "Five-year supply of lithium carbonate from a new mining company to our battery plant, with annual volume commitments.",
  "Switching our cloud hosting and managed IT services to a new provider; we want flexibility to exit.",
  "Exclusive distribution of our diagnostics kits in Latin America through a regional distributor.",
];

export default function Generate() {
  const [desc, setDesc] = useState("");
  const [busy, setBusy] = useState(false);
  const [res, setRes] = useState<any>(null);
  const [err, setErr] = useState("");

  async function go(text?: string) {
    const d = text ?? desc;
    if (text) setDesc(text);
    setBusy(true); setErr(""); setRes(null);
    try {
      const r = await fetch("/api/generate", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ description: d }) });
      const j = await r.json();
      if (!r.ok) setErr(j.error || "Something went wrong."); else setRes(j);
    } catch { setErr("Something went wrong."); }
    setBusy(false);
  }

  const sections = res ? Object.keys(SECTION_LABEL).map((k) => [k, res.terms.filter((t: any) => t.section === k)]) : [];
  const exploreHref = res ? `/?${new URLSearchParams(Object.entries({ type: res.filters.type, industry: res.filters.industry || "", stage: res.filters.stage || "any" }).filter(([, v]) => v) as any)}` : "/";

  return (
    <div className="gen">
      <h1>Draft a term sheet from real contracts</h1>
      <p className="lede">Describe the deal. Claude picks the comparable contracts; each term is set to what is typical in that set, with its sample size and the contracts behind it.</p>
      <textarea value={desc} onChange={(e) => setDesc(e.target.value)} placeholder="e.g. First supply agreement with a new contract manufacturer for our generic injectable, 3-year term, we commit to annual minimums." />
      <div className="examples">
        {EXAMPLES.map((e) => <button key={e} type="button" onClick={() => go(e)} disabled={busy}>{e.slice(0, 58)}…</button>)}
      </div>
      <button onClick={() => go()} disabled={busy || desc.trim().length < 10}>{busy ? "Finding comparable contracts…" : "Generate term sheet"}</button>
      {err ? <p className="low">{err}</p> : null}

      {res ? (
        <div style={{ marginTop: 26 }}>
          <div className="card">
            <div><b>Read as:</b> {res.picked.summary}</div>
            <div className="small" style={{ marginTop: 6 }}>
              Comparable set: <b>{res.n} contracts</b> · {res.typeLabel}
              {res.filters.industry ? ` · ${res.filters.industry}` : ""}
              {res.filters.stage ? ` · ${res.filters.stage}` : " · all stages"}
              {res.picked.principal_side !== "unclear" ? ` · you are the ${res.picked.principal_side}` : ""}
            </div>
            {res.widened.length ? <div className="small low">To reach at least 30 contracts we {res.widened.join(" and ")}.</div> : null}
            {res.picked.watch_terms?.length ? <div className="small" style={{ marginTop: 6 }}>Pay attention to: {res.picked.watch_terms.join(" · ")}</div> : null}
            <div className="small" style={{ marginTop: 6 }}><Link href={exploreHref}>See every term for this set in Explore →</Link></div>
          </div>

          <table className="sheet" style={{ marginTop: 14 }}>
            <thead><tr><th>Term</th><th>Market position</th><th className="hide-sm">Based on</th></tr></thead>
            <tbody>
              {sections.map(([k, list]: any) => list.length ? [
                <tr className="sec" key={k}><td colSpan={3}>{SECTION_LABEL[k]}</td></tr>,
                ...list.map((t: any) => (
                  <tr key={t.name}>
                    <td><b>{t.label}</b></td>
                    <td>
                      {t.prevalence < 0.25
                        ? <span className="small">Usually absent: only {Math.round(100 * t.prevalence)}% of comparable contracts address it.{t.typical ? <> When present: {t.typical}.</> : null}</span>
                        : <>
                            <b>{t.typical}</b>
                            {t.share !== null ? <span className="small"> ({Math.round(100 * t.share)}% of those that state it)</span> : null}
                            {t.range ? <span className="small"> · middle half {t.range}</span> : null}
                            {t.holder ? <div className="small">Right usually held by: {t.holder}</div> : null}
                          </>}
                      <Cites field={t.name} examples={t.cites} label={`${t.cites.length} example contracts`} />
                    </td>
                    <td className="hide-sm n">{t.n} of {t.total}{t.n < 30 ? <div className="low">small sample</div> : null}</td>
                  </tr>
                )),
              ] : null)}
            </tbody>
          </table>
          <p className="small">A starting point for negotiation drawn from what public-company counterparties signed. Not legal advice. Terms interact: read them together, and check the source contracts.</p>
        </div>
      ) : null}
    </div>
  );
}
