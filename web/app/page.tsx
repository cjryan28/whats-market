import Link from "next/link";
import Cites from "./components/Cites";
import {
  applyFilters, CHECK_SOURCE, contracts, fmtNum, label, MIN_N, options, parseFilters, schema, SECTION_LABEL, shownFields, stat, Stat,
} from "@/lib/data";

export const dynamic = "force-dynamic";

function pct(a: number, b: number) {
  return b ? Math.round((100 * a) / b) : 0;
}

function FieldCard({ s }: { s: Stat }) {
  const f = s.field;
  const bucketTotal = s.buckets.reduce((a, b) => a + b[1], 0);
  const numeric = s.nums.length > 0 && s.nums.length >= bucketTotal;
  const holderTotal = s.holders.reduce((a, b) => a + b[1], 0);
  return (
    <div className="card">
      <div className="head">
        <h3>{label(f.name)}</h3>
        <span className="n">
          in {s.n} of {s.total} contracts ({pct(s.n, s.total)}%)
          {s.redacted ? ` · ${s.redacted} redacted` : ""}{s.elsewhere ? ` · ${s.elsewhere} in another document` : ""}
        </span>
      </div>
      <div className="def">{f.definition}</div>
      {CHECK_SOURCE.has(f.name) ? <div className="small low">Less reliable: under 90% right in our hand check. Check the source contract.</div> : null}
      {s.present < MIN_N && s.present > 0 ? <div className="small low">Small sample: {s.present} contracts state a value.</div> : null}
      {numeric ? (
        <>
          <div className="numline">
            Typical <b>{fmtNum(f, s.median!)}</b>
            {s.nums.length >= 4 ? <> · middle half {fmtNum(f, s.p25!)} – {fmtNum(f, s.p75!)}</> : null}
            <span className="n"> · n = {s.nums.length}</span>
          </div>
          <div className="chips">
            {s.common.map(([v, k]) => <span className="chip" key={v}>{fmtNum(f, v)} · {k}</span>)}
          </div>
        </>
      ) : (
        s.buckets.slice(0, 7).map(([b, k]) => (
          <div className="bar" key={b}>
            <span>{label(b)}</span>
            <span className="track"><span className="fill" style={{ width: `${pct(k, bucketTotal)}%`, display: "block" }} /></span>
            <span className="pct">{pct(k, bucketTotal)}%</span>
          </div>
        ))
      )}
      {!numeric && bucketTotal ? <div className="n">n = {bucketTotal} with a stated value</div> : null}
      {f.record_holder && holderTotal >= 5 ? (
        <div className="small" style={{ marginTop: 6 }}>
          Who holds the right:{" "}
          {s.holders.map(([h, k]) => `${label(h)} ${pct(k, holderTotal)}%`).join(" · ")} (n = {holderTotal})
        </div>
      ) : null}
      <Cites field={f.name} examples={s.examples.slice(0, 6)} />
    </div>
  );
}

export default async function Explore({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const sp = await searchParams;
  const f = parseFilters(sp);
  const rows = applyFilters(f);
  const opts = options();
  const types = schema().transaction_types;
  const section = (typeof sp.section === "string" && sp.section) || "all";
  const fields = shownFields().filter((x) => section === "all" || x.section === section);
  const stats = fields.map((x) => stat(x, rows)).filter((s) => s.n > 0).sort((a, b) => b.n - a.n);
  const bySection = Object.keys(SECTION_LABEL).map((k) => [k, stats.filter((s) => s.field.section === k)] as const);
  const all = contracts();
  const years = rows.map((r) => r.year);

  return (
    <>
      <h1>See what is market for material commercial contracts</h1>
      <p className="lede">
        How {all.length.toLocaleString()} signed supply, manufacturing, services and licensing contracts filed with the SEC
        (2022–2026) handled each term. Pick a segment, or <Link href="/generate">describe your deal</Link> and get a draft term sheet.
      </p>
      <details className="notice">
        <summary>Read before relying on this: what is missing and who is over-represented</summary>
        <ul>
          <li><b>Only material contracts of public companies.</b> Companies file a contract when it matters to investors, so these skew large, strategic and long-term. Routine purchase orders and private-company deals are absent.</li>
          <li><b>One side files.</b> The filer is the buyer in about 45% of contracts and the supplier in 26% (unclear in 29%). Disclosure tends to come from whichever side depends more on the deal, often the smaller party.</li>
          <li><b>Mostly established relationships.</b> About 40% are amendments. The default view below is first agreements, the closest match to signing with a new supplier.</li>
          <li><b>Redactions hide the economics.</b> Prices, minimums and caps are often redacted; counts show how many. Price benchmarks are not shown where the source is redacted.</li>
          <li><b>Industry mix is lopsided.</b> Pharma, medical devices and oil and gas dominate; small segments show small samples, flagged below {MIN_N}.</li>
          <li><b>Machine-extracted.</b> Values were read by a model, each with a quote checked word-for-word against the contract (97% verified; unverified values were dropped). Check the source before you negotiate on a number.</li>
          <li><b>Not legal advice.</b></li>
        </ul>
        <Link href="/method">Full method and limits →</Link>
      </details>

      <form className="filters" method="get">
        <label>Deal type
          <select name="type" defaultValue={f.type || ""}>
            <option value="">All types</option>
            {opts.types.map(([t, n]) => (
              <option key={t} value={t} title={types.find((x) => x.name === t)?.definition}>{label(t)} ({n})</option>
            ))}
          </select>
        </label>
        <label>Industry (from contract text)
          <select name="industry" defaultValue={f.industry || ""}>
            <option value="">All industries</option>
            {opts.industries.map(([t, n]) => <option key={t} value={t}>{t} ({n})</option>)}
          </select>
        </label>
        <label>Relationship stage
          <select name="stage" defaultValue={f.stage || "any"}>
            <option value="any">All stages</option>
            {opts.stages.map(([t, n]) => <option key={t} value={t}>{label(t)} ({n})</option>)}
          </select>
        </label>
        <label>Filed from
          <select name="from" defaultValue={f.from ? String(f.from) : ""}>
            <option value="">2022</option>{[2023, 2024, 2025, 2026].map((y) => <option key={y} value={y}>{y}</option>)}
          </select>
        </label>
        <label>Section
          <select name="section" defaultValue={section}>
            <option value="all">All terms</option>
            {Object.entries(SECTION_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </label>
        <button type="submit">Show</button>
      </form>

      <div className="summary">
        <div><div className="k">{rows.length.toLocaleString()}</div><div className="l">contracts match</div></div>
        <div><div className="k">{rows.filter((r) => r.stage === "first agreement").length.toLocaleString()}</div><div className="l">first agreements with a new counterparty</div></div>
        <div><div className="k">{rows.filter((r) => r.stage === "amendment").length.toLocaleString()}</div><div className="l">amendments</div></div>
        <div><div className="k">{years.length ? `${Math.min(...years)}–${Math.max(...years)}` : "–"}</div><div className="l">filed</div></div>
      </div>
      {rows.length < MIN_N ? <p className="low">Fewer than {MIN_N} contracts match. Treat every figure below as anecdotal, or widen the filters.</p> : null}

      {bySection.map(([k, list]) => list.length ? (
        <div className="section" key={k}>
          <h2>{SECTION_LABEL[k]}</h2>
          {list.map((s) => <FieldCard key={s.field.name} s={s} />)}
        </div>
      ) : null)}
    </>
  );
}
