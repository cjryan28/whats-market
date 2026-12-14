"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";

export const EXAMPLES: [string, string][] = [
  ["A medical device maker", "We're a mid-size medical device company signing our first contract manufacturing agreement with a new supplier in Asia for a Class II device."],
  ["Lithium for a battery plant", "Five-year supply of lithium carbonate from a new mining company to our battery plant, with annual volume commitments."],
  ["Cloud and IT services", "Switching our cloud hosting and managed IT services to a new provider; we want flexibility to exit."],
  ["A diagnostics distributor", "Exclusive distribution of our diagnostics kits in Latin America through a regional distributor."],
];

// One box, one button. Sends the description to the deal page, which reads it.
export default function Ask({ initial = "", button = "Look it up" }: { initial?: string; button?: string }) {
  const router = useRouter();
  const [text, setText] = useState(initial);
  const go = (q: string) => q.trim().length >= 10 && router.push(`/deal?q=${encodeURIComponent(q.trim())}`);
  return (
    <>
      <form className="ask" onSubmit={(e) => { e.preventDefault(); go(text); }}>
        <textarea
          aria-label="Describe your deal"
          placeholder="Describe your deal: what you're buying, from whom, for how long"
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); go(text); } }}
        />
        <button type="submit" disabled={text.trim().length < 10}>{button}</button>
      </form>
      <div className="tries">
        <span>Or try:</span>
        {EXAMPLES.map(([k, v]) => <button key={k} type="button" onClick={() => { setText(v); go(v); }}>{k}</button>)}
      </div>
    </>
  );
}
