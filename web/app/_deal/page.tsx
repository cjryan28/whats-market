import Link from "next/link";
import Ask from "../components/Ask";
import Cites from "../components/Cites";
import Picker from "./Picker";
import Reader from "./Reader";
import {
  applyFilters, CHECK_SOURCE, Contract, fmtNum, insights, label, MIN_N, options, parseFilters, SECTION_LABEL, shownFields,
  stagePlain, stat, Stat, termName, STAGE_PLAIN, termSheet, TIER_PLAIN, typePlain, TYPE_PLAIN,
} from "@/lib/data";

export const dynamic = "force-dynamic";

const pct = (a: number, b: number) => (b ? Math.round((100 * a) / b) : 0);

function FieldCard({ s }: { s: Stat }) {
  const f = s.field;
  const bucketTotal = s.buckets.reduce((a, b) => a + b[1], 0);
  const numeric = s.nums.length > 0 && s.nums.length >= bucketTotal;
  const holders = s.holders.filter(([h]) => h !== "not_applicable");
  const holderTotal = holders.reduce((a, b) => a + b[1], 0);
  return (
    <div className="card">
      <div className="head">
        <h3>{termName(f.name)}</h3>
        <span className="n">{pct(s.n, s.total)}% of contracts</span>
      </div>
      <div className="def">{f.definition}</div>
      {numeric ? (
        <>
          <div className="numline"><span className="big">{fmtNum(f, s.median!)}</span><span className="small">is typical</span></div>
          {s.nums.length >= 4 && s.p25 !== s.p75 ? <div className="small">Most fall between {fmtNum(f, s.p25!)} and {fmtNum(f, s.p75!)}.</div> : null}
          <div className="chips">{s.common.map(([v, k]) => <span className="chip" key={v}>{fmtNum(f, v)} · {k}</span>)}</div>
        </>
      ) : (
        s.buckets.slice(0, 6).map(([b, k]) => (
          <div className="bar" key={b}>
            <span>{label(b)}</span>
            <span className="track"><span className="fill" style={{ width: `${pct(k, bucketTotal)}%` }} /></span>
            <span className="pct">{pct(k, bucketTotal)}%</span>
          </div>
        ))
      )}
      {f.record_holder && holderTotal >= 5 ? (
        <div className="small" style={{ marginTop: 8 }}>
          Who gets this right: {holders.slice(0, 3).map(([h, k]) => `${label(h).toLowerCase()} ${pct(k, holderTotal)}%`).join(", ")}
        </div>
      ) : null}
      <div className="small" style={{ marginTop: 8 }}>
        Based on {numeric ? s.nums.length : bucketTotal} contracts that state it
        {s.redacted ? `. ${s.redacted} more hid it (redacted)` : ""}
        {s.elsewhere ? `. ${s.elsewhere} put it in another document` : ""}.
      </div>
      {CHECK_SOURCE.has(f.name) ? <div className="small warn" style={{ marginTop: 4 }}>We found more reading errors in this term. Check the contract before you rely on it.</div> : null}
      {s.present > 0 && s.present < MIN_N ? <div className="small warn" style={{ marginTop: 4 }}>Only {s.present} contracts: treat this as a few examples, not a norm.</div> : null}
      <Cites field={f.name} examples={s.examples.slice(0, 6)} />
    </div>
  );
}

function Finding({ i }: { i: any }) {
  const [tier, cls] = TIER_PLAIN[i.tier] || [i.tier, ""];
  return (
    <div className="finding">
      <div className="head" style={{ display: "flex", justifyContent: "space-between", gap: 10, alignItems: "baseline" }}>
        {i.measured?.value ? <span className="big">{i.measured.value}</span> : <span />}
        <span className={`tag ${cls}`}>{tier}</span>
      </div>
      <p><b style={{ fontWeight: 500 }}>{i.claim}</b></p>
      {i.measured ? <p className="small">{i.measured.text}</p> : null}
      {i.takeaway ? <p className="small">What to do: {i.takeaway}</p> : null}
      {i.examples?.length ? (
        <details className="cites"><summary>See {i.examples.length} example contracts</summary>
          {i.examples.map((e: any, k: number) => (
            <div className="cite" key={k}><a href={e.link} target="_blank" rel="noreferrer">{e.company}</a>
              {e.quote ? <div className="q">&ldquo;{e.quote}&rdquo;</div> : null}</div>
          ))}
        </details>
      ) : null}
    </div>
  );
}

// Rank findings by how much they touch the terms that show up in this set of contracts.
function rankFindings(items: any[], rows: Contract[], stage?: string) {
  const common = new Set<string>();
  for (const f of shownFields()) {
    const k = rows.reduce((a, c) => a + (c.v[f.name] ? 1 : 0), 0);
    if (rows.length && k / rows.length >= 0.2) common.add(f.name);
  }
  const score = (i: any) =>
    (i.fields || []).filter((x: string) => common.has(x)).length +
    (stage === "first agreement" && i.topic === "new supplier" ? 2 : 0) +
    (stage === "amendment" && ["renegotiation", "strain"].includes(i.topic) ? 2 : 0);
  return [...items].sort((a, b) => score(b) - score(a));
}

export default async function Deal({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const sp = await searchParams;
  const one = (k: string) => (typeof sp[k] === "string" ? (sp[k] as string) : "");
  const q = one("q"), sum = one("sum"), side = one("side");
  const watch = one("watch").split("|").filter(Boolean);

  // A description with no filters yet: let Claude read it first.
  if (q && !one("type")) {
    return (
      <div className="dealhead">
        <div>
          <p className="eyebrow">Your deal</p>
          <p className="lede" style={{ fontStyle: "italic" }}>&ldquo;{q}&rdquo;</p>
          <Reader q={q} />
        </div>
      </div>
    );
  }

  const f = parseFilters(Object.fromEntries(Object.entries(sp).filter(([k]) => ["type", "industry", "stage", "from", "to"].includes(k))));
  let rows = applyFilters(f);
  const widened: string[] = [];
  if (sum) {
    // Only for a described deal: widen until there are enough contracts to compare.
    if (rows.length < MIN_N && f.industry) { widened.push(`left out the industry (only ${rows.length} contracts in ${f.industry})`); f.industry = undefined; rows = applyFilters(f); }
    if (rows.length < MIN_N && f.stage) { widened.push(`included every stage (only ${rows.length} were a ${stagePlain(f.stage).toLowerCase()})`); f.stage = undefined; rows = applyFilters(f); }
  }

  const o = options();
  const terms = termSheet(rows);
  const stats = shownFields().map((x) => stat(x, rows)).filter((s) => s.n > 0).sort((a, b) => b.n - a.n);
  const items: any[] = insights().items || [];
  const ranked = rankFindings(items.filter((i) => i.tier !== "Not borne out"), rows, f.stage);
  const myths = items.filter((i) => i.tier === "Not borne out");
  const first = rows.filter((r) => r.stage === "first agreement").length;

  const sections = Object.keys(SECTION_LABEL);
  const termRows = sections.map((k) => [k, terms.filter((t) => t.field.section === k)] as const);

  return (
    <>
      <div className="dealhead">
        <div>
          {q ? <><p className="eyebrow">Your deal</p><p className="youdeal">&ldquo;{q}&rdquo;</p></> : <p className="eyebrow">Contracts like yours</p>}
          <h1 style={{ fontSize: 56 }}>{rows.length.toLocaleString()} {q ? "contracts like yours" : "contracts to compare"}</h1>
          <Picker
            q={q || undefined} type={f.type} industry={f.industry} stage={f.stage}
            types={o.types.map(([t, n]) => [t, TYPE_PLAIN[t] || label(t), n])}
            industries={o.industries.map(([t, n]) => [t, t, n])}
            stages={o.stages.map(([t, n]) => [t, STAGE_PLAIN[t] || label(t), n])}
          />
          <p className="sub">
            {typePlain(f.type)}{f.industry ? ` in ${f.industry.toLowerCase()}` : ""}. {first.toLocaleString()} are a first deal with a new supplier.
            {rows.length < MIN_N ? <span className="warn"> That is too few to call anything normal. Widen the filters.</span> : null}
          </p>
          {widened.length ? <p className="small">To find at least {MIN_N} contracts, we {widened.join(" and ")}.</p> : null}
        </div>
        <div className="panel">
          {sum ? (
            <>
              <p className="eyebrow">How Claude read it</p>
              <p style={{ margin: 0 }}>{sum}{side && side !== "unclear" ? ` You are the ${side}.` : ""}</p>
              {watch.length ? (
                <ul className="watch">
                  <li className="small">Pay close attention to:</li>
                  {watch.map((w) => <li key={w}>{w}</li>)}
                </ul>
              ) : null}
            </>
          ) : (
            <>
              <p className="eyebrow">Describe your deal</p>
              <p className="small" style={{ marginTop: 0 }}>Claude will pick the closest contracts for you.</p>
            </>
          )}
          <div style={{ marginTop: 16 }}><Ask key={q} initial={q} button={q ? "Look again" : "Look it up"} /></div>
        </div>
      </div>

      <nav className="toc">
        <a href="#start">Where to start</a>
        <a href="#watch">What to watch for</a>
        <a href="#all">Every term</a>
        <a href="#limits">Before you rely on this</a>
      </nav>

      <section id="start">
        <h2>Where to start</h2>
        <p className="sub">
          For each term, what most of these {rows.length.toLocaleString()} contracts say. Use it as a first draft of your terms, then
          open any row to read the clauses behind it.
        </p>
        <table className="sheet">
          <thead><tr><th className="term">Term</th><th>What most say</th><th className="num">Contracts</th></tr></thead>
          <tbody>
            {termRows.map(([k, list]) => list.length ? [
              <tr className="sec" key={k}><td colSpan={3}>{SECTION_LABEL[k]}</td></tr>,
              ...list.map((t) => (
                <tr key={t.field.name}>
                  <td className="term">{termName(t.field.name)}</td>
                  <td>
                    {t.prevalence < 0.25 ? (
                      <span className="small">Most leave this out. Only {Math.round(100 * t.prevalence)}% mention it{t.typical ? `; when they do, the usual answer is ${t.typical.toLowerCase()}` : ""}.</span>
                    ) : (
                      <>
                        <span className="val">{t.typical}</span>
                        {t.share !== null ? <span className="small"> · {Math.round(100 * t.share)}% of those that say</span> : null}
                        {t.range && t.range.split(" – ")[0] !== t.range.split(" – ")[1] ? <div className="small">Most fall between {t.range.replace(" – ", " and ")}</div> : null}
                        {t.holder ? <div className="small">Usually held by the {t.holder.replace(/^(\w)/, (m) => m.toLowerCase())}</div> : null}
                      </>
                    )}
                    {CHECK_SOURCE.has(t.field.name) ? <div className="small warn">Check the contract: more reading errors here.</div> : null}
                    <Cites field={t.field.name} examples={t.cites} label="Read the clauses" />
                  </td>
                  <td className="num n">{t.n}{t.n < MIN_N ? <div className="warn">few</div> : null}</td>
                </tr>
              )),
            ] : null)}
          </tbody>
        </table>
      </section>

      <section id="watch">
        <h2>What to watch for</h2>
        <p className="sub">
          Patterns we found by reading thousands of contracts, then counted across all of them. The ones most related to this
          kind of deal come first.
        </p>
        <div className="findings">{ranked.slice(0, 6).map((i) => <Finding key={i.id} i={i} />)}</div>
        <details className="group" style={{ marginTop: 24 }}>
          <summary>All {ranked.length} patterns <span /></summary>
          <div className="findings">{ranked.slice(6).map((i) => <Finding key={i.id} i={i} />)}</div>
        </details>
        <details className="group">
          <summary>{myths.length} things people assume that the contracts don&rsquo;t back up <span /></summary>
          <div className="findings">{myths.map((i) => <Finding key={i.id} i={i} />)}</div>
        </details>
      </section>

      <section id="all">
        <h2>Every term, in detail</h2>
        <p className="sub">How often each term appears, the spread of answers, and who usually gets the right.</p>
        {sections.map((k) => {
          const list = stats.filter((s) => s.field.section === k);
          return list.length ? (
            <details className="group" key={k}>
              <summary>{SECTION_LABEL[k]} <span className="n">{list.length} terms</span></summary>
              <div className="cards">{list.map((s) => <FieldCard key={s.field.name} s={s} />)}</div>
            </details>
          ) : null;
        })}
      </section>

      <section id="limits">
        <h2>Before you rely on this</h2>
        <div className="notice">
          <ul>
            <li><b>These are big companies&rsquo; deals.</b> Every contract was filed by a public company because it mattered to investors. Your leverage may differ.</li>
            <li><b>Prices are often hidden.</b> Companies may black out prices and volumes. We count those, but show no price where it was hidden.</li>
            <li><b>Many are changes to old deals.</b> About 4 in 10 are amendments. Pick &ldquo;First deal with this supplier&rdquo; to compare like with like.</li>
            <li><b>A model read the contracts.</b> We checked a random sample by hand: about 9 in 10 values were right. Read the clauses before you negotiate on a number.</li>
            <li><b>Common isn&rsquo;t the same as right for you.</b> Terms trade off against each other. This is not legal advice.</li>
          </ul>
          <p className="small" style={{ marginBottom: 0 }}><Link href="/about">How we built this, and what it can&rsquo;t tell you</Link></p>
        </div>
      </section>
    </>
  );
}
