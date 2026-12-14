import { insights } from "@/lib/data";

export const dynamic = "force-static";

const ORDER = ["Measured", "Observed", "Lead", "Not borne out"];
const TOPICS = ["new supplier", "drafting bias", "supply risk", "exit costs", "renegotiation", "trade-offs", "strain"];

export default function Findings() {
  const data = insights();
  const items: any[] = data.items || [];
  const topics = [...TOPICS, ...new Set(items.map((i) => i.topic).filter((t) => !TOPICS.includes(t)))];
  return (
    <>
      <h1>What the contracts say, measured</h1>
      <p className="lede">
        Savant read two independent samples of ~3M tokens each for seven questions a principal asks about a new supplier.
        Each finding was then tested against all extracted contracts.
      </p>
      <div className="notice">
        <b>Evidence tiers.</b> <span className="tier Measured">Measured</span> tested on 30+ contracts and holds.{" "}
        <span className="tier Observed">Observed</span> found in both samples, not measurable from the extracted fields.{" "}
        <span className="tier Lead">Lead</span> one sample only.{" "}
        <span className="tier Not">Not borne out</span> the full extraction disagrees.
      </div>
      {!items.length ? <p className="small">Findings are being measured.</p> : null}
      {topics.map((t) => {
        const list = items.filter((i) => i.topic === t).sort((a, b) => ORDER.indexOf(a.tier) - ORDER.indexOf(b.tier));
        if (!list.length) return null;
        return (
          <div className="section" key={t}>
            <h2 style={{ textTransform: "capitalize" }}>{t}</h2>
            {list.map((i) => (
              <div className="card" key={i.id}>
                <div className="head">
                  <h3>{i.claim}</h3>
                  <span className={`tier ${i.tier === "Not borne out" ? "Not" : i.tier}`}>{i.tier}</span>
                </div>
                {i.measured ? <div style={{ marginTop: 6 }}>{i.measured.text} <span className="n">n = {i.measured.n}</span></div> : null}
                <div className="small" style={{ marginTop: 4 }}>
                  {i.segment ? <>Segment: {i.segment} · </> : null}Savant samples: {i.replicated}
                </div>
                {i.takeaway ? <div className="def" style={{ marginTop: 6 }}>For a principal: {i.takeaway}</div> : null}
                {i.examples?.length ? (
                  <details className="cites"><summary>{i.examples.length} example contracts</summary>
                    {i.examples.map((e: any, k: number) => (
                      <div className="cite" key={k}><a href={e.link} target="_blank" rel="noreferrer">{e.company}</a>
                        {e.quote ? <div className="q">&ldquo;{e.quote}&rdquo;</div> : null}</div>
                    ))}
                  </details>
                ) : null}
              </div>
            ))}
          </div>
        );
      })}
    </>
  );
}
