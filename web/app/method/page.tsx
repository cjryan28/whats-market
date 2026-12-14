import fs from "fs";
import path from "path";
import { marked } from "marked";
import { contracts } from "@/lib/data";

export const dynamic = "force-static";

function md(name: string) {
  const p = path.join(process.cwd(), "data", "method", name);
  return marked.parse(fs.readFileSync(p, "utf8")) as string;
}

export default function Method() {
  const n = contracts().length;
  return (
    <div className="prose">
      <h1>How this was built</h1>
      <p className="lede">Two models, one corpus. SubQ Savant read hundreds of whole contracts at once to discover what to measure; Claude checked the work, and Savant then read all {n.toLocaleString()} contracts one term at a time.</p>

      <h2>The pipeline</h2>
      <ol>
        <li><b>Prepare.</b> 12,273 contracts filed 2022–2026 in the Stanford Material Contracts Corpus, stripped to text in memory (no contract text is stored or published).</li>
        <li><b>Select (Claude Haiku 5.5).</b> Every contract triaged against written scope rules: 3,762 commercial supply, manufacturing, services and licensing contracts in scope.</li>
        <li><b>Discover, two ways (SubQ Savant).</b> The same 300 contracts (~3.5M tokens) were read in <b>one 4M-token request</b> and, separately, in 15 batches of 20 merged afterwards. Each run proposed the terms worth measuring, with quotes. Both ran twice.</li>
        <li><b>Compare (Claude Opus 5.5).</b> Both schemas extracted 30 held-out contracts; a blind judge compared them. Results below.</li>
        <li><b>Schema v1 (Claude Opus 5.5).</b> 134 fields: batch run&rsquo;s precise fields, long run&rsquo;s 13 deal types and prevalence counts, plus fields the judge found missing.</li>
        <li><b>Insight passes (SubQ Savant).</b> Seven research questions a principal cares about (drafting bias, new-supplier terms, supply risk, exit costs, renegotiation, trade-offs, strain), each asked of two independent ~3M-token samples. Findings that both samples agreed on became leads, then were measured against the full extraction. See <a href="/findings">Findings</a>.</li>
        <li><b>Extract (SubQ Savant, schema v1).</b> All in-scope contracts, five per request, newest first: 3,728 of 3,762 completed, and 212 of those returned no values (often press releases or blank templates), leaving {n.toLocaleString()} contracts in the app. Every value carries a quote. 97% of quotes were found word-for-word in the contract; the 2,959 values whose quotes were not found were dropped.</li>
        <li><b>Hand check.</b> 196 values in 42 random contracts checked against the text: 88.8% right (91.1% leaving out 5 unclear cases). The main error is a real quote from a nearby clause that answers a different question. The six weakest fields are flagged &ldquo;check the source&rdquo; in Explore.</li>
        <li><b>App (Claude).</b> Explore needs no model. Generate uses Claude Opus 5.5 once per request to map your description to filters; the term sheet itself is computed from the contracts.</li>
      </ol>

      <h2>Long context vs. batches</h2>
      <div dangerouslySetInnerHTML={{ __html: md("discovery-comparison.md").replace(/^<h1>.*?<\/h1>/, "") }} />

      <h2>What is missing and what is skewed</h2>
      <div dangerouslySetInnerHTML={{ __html: md("limits-and-bias.md").replace(/^<h1>.*?<\/h1>/, "") }} />
    </div>
  );
}
