"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

// Sends the description to Claude once, then reloads the page with the matching filters in the URL.
export default function Reader({ q }: { q: string }) {
  const router = useRouter();
  const [err, setErr] = useState("");
  useEffect(() => {
    let live = true;
    (async () => {
      try {
        const r = await fetch("/api/generate", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ description: q }) });
        const j = await r.json();
        if (!live) return;
        if (!r.ok) { setErr(j.error || "Something went wrong."); return; }
        const p = j.picked;
        const sp = new URLSearchParams({ q, type: p.type, industry: p.industry === "any" ? "" : p.industry, stage: p.stage, sum: p.summary, side: p.principal_side, watch: (p.watch_terms || []).join("|") });
        router.replace(`/deal?${sp}`, { scroll: false });
      } catch { if (live) setErr("Something went wrong. Try again, or pick a deal type below."); }
    })();
    return () => { live = false; };
  }, [q, router]);
  return err ? <p className="warn">{err}</p> : <p className="loading">Reading your deal and finding similar contracts…</p>;
}
