"use client";
import { useRef } from "react";
import { INK } from "./HomeHero";

// Findings that held up when counted across every agreement (web/data/insights.json, tier "Measured"),
// rewritten in plain words. pct drives the bar; section picks its colour from the term sheet.
type Insight = { id: string; big: string; text: string; pct: number; n: number; section: keyof typeof INK };

const SECTION_NAME: Record<string, string> = {
  scope: "Scope and supply", term_and_cancellation: "Term and exit",
  unit_economics: "Economics", strategic_rights_and_protections: "Rights and protections",
};

const INSIGHTS: Insight[] = [
  { id: "p5-A-8", big: "30 days", text: "is the most common time to fix a broken promise before the other side can end the agreement.", pct: 53, n: 1202, section: "term_and_cancellation" },
  { id: "p2-4-1", big: "85%", text: "of rights to check the other side's books go to one side only, usually the buyer.", pct: 85, n: 1054, section: "strategic_rights_and_protections" },
  { id: "p3-3-2", big: "96%", text: "of agreements that cover inspection treat silence as acceptance. The usual time to inspect is 21 days.", pct: 96, n: 424, section: "scope" },
  { id: "p1-A-2", big: "97%", text: "of agreements that run five years or more let prices move instead of fixing them.", pct: 97, n: 248, section: "unit_economics" },
  { id: "p2-6-0", big: "9 in 10", text: "one-sided rights to leave early belong to the buyer, not the supplier.", pct: 90, n: 580, section: "term_and_cancellation" },
  { id: "p1-3-2", big: "82%", text: "of limits on damages are tied to the fees or the contract's value, not a fixed dollar amount.", pct: 82, n: 570, section: "strategic_rights_and_protections" },
  { id: "p3-7-3", big: "1%", text: "of forecast clauses make the whole forecast binding. Usually only the next three months are firm.", pct: 1, n: 501, section: "scope" },
  { id: "p3-10-7", big: "13%", text: "of first agreements ask the buyer for a deposit or payment in advance.", pct: 13, n: 1709, section: "unit_economics" },
  { id: "p3-A-11", big: "3 to 5 years", text: "is the most common length for a first agreement with a new supplier.", pct: 42, n: 877, section: "term_and_cancellation" },
  { id: "p2-2-2", big: "90%", text: "of warranties that name a fix say it's the only fix: repair, replace, credit or refund.", pct: 90, n: 423, section: "strategic_rights_and_protections" },
  { id: "p1-0-0", big: "32%", text: "of exclusive agreements also set a minimum purchase. Exclusivity doesn't bring a minimum with it.", pct: 32, n: 483, section: "scope" },
  { id: "p6-2-1", big: "48%", text: "of changes to existing agreements change the price or fees, more than anything else.", pct: 48, n: 1368, section: "unit_economics" },
  { id: "p5-0-2", big: "76%", text: "of agreements that let you leave early charge no exit fee. You may still pay for work already done.", pct: 76, n: 937, section: "term_and_cancellation" },
  { id: "p4-13-8", big: "1%", text: "of clauses on events outside anyone's control let the buyer stop paying. Payment stays due.", pct: 1, n: 1403, section: "strategic_rights_and_protections" },
  { id: "p5-5-3", big: "96%", text: "of supply agreements that mention leftover stock make the buyer buy it when the agreement ends.", pct: 96, n: 174, section: "term_and_cancellation" },
  { id: "p2-11-3", big: "73%", text: "of manufacturing and supply agreements that deal with new inventions give the buyer some or all of them.", pct: 73, n: 481, section: "strategic_rights_and_protections" },
];

export default function Insights() {
  const track = useRef<HTMLDivElement>(null);
  const move = (dir: number) => {
    const el = track.current;
    if (!el) return;
    const card = el.querySelector<HTMLElement>(".insight");
    el.scrollBy({ left: dir * ((card?.offsetWidth || 320) + 14), behavior: "smooth" });
  };
  return (
    <section className="insights" aria-label="Insights">
      <div className="insights-head">
        <div>
          <p className="eyebrow" style={{ margin: 0 }}>Insights</p>
          <p className="small" style={{ margin: "4px 0 0" }}>Patterns that held up when we counted them across every agreement.</p>
        </div>
        <div className="insights-nav">
          <button type="button" className="ghost" aria-label="Previous insights" onClick={() => move(-1)}>&larr;</button>
          <button type="button" className="ghost" aria-label="Next insights" onClick={() => move(1)}>&rarr;</button>
        </div>
      </div>
      <div className="insights-track" ref={track}>
        {INSIGHTS.map((i) => (
          <article className="insight" key={i.id} style={{ ["--c" as any]: INK[i.section] }}>
            <div className="big">{i.big}</div>
            <div className="insight-bar" aria-label={`${i.pct}%`}>
              <span className="track"><span className="ink" style={{ width: `${Math.max(1.5, i.pct)}%` }} /></span>
              <span className="pct">{i.pct}%</span>
            </div>
            <p>{i.text}</p>
            <div className="insight-foot">
              <span className="sec"><i />{SECTION_NAME[i.section]}</span>
              <span className="n">{i.n.toLocaleString()} agreements</span>
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}
