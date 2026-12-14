import fs from "fs";
import path from "path";
import Link from "next/link";
import { marked } from "marked";
import { contracts, insights } from "@/lib/data";

export const dynamic = "force-static";

function md(name: string) {
  const p = path.join(process.cwd(), "data", "method", name);
  return (marked.parse(fs.readFileSync(p, "utf8")) as string).replace(/^<h1>.*?<\/h1>/, "");
}

// One row per section: heading on the left, text on the right.
function Sec({ id, title, children }: { id: string; title: string; children: React.ReactNode }) {
  return (
    <section className="about-row" id={id}>
      <h2>{title}</h2>
      <div className="about-body">{children}</div>
    </section>
  );
}

export default function About() {
  const n = contracts().length;
  const items: any[] = insights().items || [];
  const held = items.filter((i) => i.tier === "Measured").length;
  const failed = items.filter((i) => i.tier === "Not borne out").length;
  return (
    <div className="about">
      <header className="about-head">
        <h1>What&rsquo;s normal in a material commercial agreement?</h1>
        <p className="lede">
          This site shows you how {n.toLocaleString()} real commercial agreements handled each term. Use it to see what&rsquo;s
          normal before you negotiate with a new supplier.
        </p>
      </header>

      <Sec id="meaning" title="What “material commercial agreement” means">
        <p>
          It&rsquo;s an important business contract that a public company had to make public. &ldquo;Commercial&rdquo; means one
          business buys goods or services from another: supply, manufacturing, services, licensing or distribution.
          &ldquo;Material&rdquo; means the agreement matters enough to the company that the law requires it to file the contract with
          the SEC (the Securities and Exchange Commission), where anyone can read it.
        </p>
      </Sec>

      <Sec id="who" title="Who it’s for">
        <p>
          It&rsquo;s for the person at a growing company who has to negotiate a material commercial agreement with a new supplier,
          usually without a lawyer reading every draft. That might be an operations or procurement lead, a founder, or the only
          lawyer at a small company. The supplier has sent its draft of a supply, manufacturing, services, licensing or distribution
          agreement. Before you mark it up, you want to know what&rsquo;s normal for that kind of deal in your industry: how long the
          first term runs, how many days you get to pay, who can walk away and when, and whose law applies. Lawyers at large firms
          and big buyers know this because they see hundreds of these contracts. This site lets you see them too.
        </p>
      </Sec>

      <Sec id="use" title="How to use it">
        <p>
          Say you make medical devices and a new contract manufacturer has sent you its draft. Pick &ldquo;Supply and
          manufacturing&rdquo; and &ldquo;Medical devices and diagnostics&rdquo;, and the sheet draws on 59 first agreements like yours.
          Most set a 3-year first term, give 30 days to pay an invoice and 30 days to fix a breach, and renew automatically. If the
          draft gives you 15 days to pay, or locks you in for 7 years, you know it&rsquo;s worth a question, and you can read how
          other agreements worded the same term.
        </p>
        <ol>
          <li><b>Pick your agreement.</b> On the <Link href="/">home page</Link>, choose the kind of agreement and the industry, then press Draft.</li>
          <li><b>Read the term sheet.</b> It lists the most common terms in four groups: scope and supply, term and exit, economics, and rights and protections. Each line shows what most agreements like yours say.</li>
          <li><b>Read the strokes.</b> The length of the coloured line under each term shows how many of these agreements include it. A long line means most do.</li>
          <li><b>Open the clauses.</b> Click any term to read the exact words from real agreements, with a link to each filed contract.</li>
        </ol>
        <p>
          The sheet compares first agreements with a new supplier, because that&rsquo;s the closest match to signing with someone new.
          If there are fewer than 30 of those, it uses every agreement of that kind and says so. Below 30 agreements in total, it warns
          you that there are too few to call anything normal.
        </p>
      </Sec>

      <Sec id="source" title="Where the contracts come from">
        <p>
          They&rsquo;re {n.toLocaleString()} commercial agreements that US public companies filed with the SEC from 2022 to 2026.
          Stanford Law School collects these filings in the Material Contracts Corpus. We started with all 12,273 contracts filed in
          those years and kept the commercial agreements, which left 3,762. We left out loans, leases, employment and similar deals.
          Another 212 gave us nothing to count, often because the filing was a press release or a blank form.
        </p>
      </Sec>

      <Sec id="read" title="How we read them">
        <p>No person could read 3,762 contracts closely. So we used two AI models, and checked their work.</p>
        <p>
          <b>First, we decided what to measure.</b> We gave SubQ Savant, a model from Subquadratic that can read very long inputs,
          300 contracts in a single request. That&rsquo;s about 3.5 million tokens, roughly 30 novels&rsquo; worth of text. We asked it
          which terms these contracts set, and how often. We also had Savant read the same 300 contracts in 15 smaller batches, then
          compared the two approaches in a blind test on 30 contracts neither had seen. The batches gave more precise terms, like
          &ldquo;days to pay.&rdquo; The single long read gave a cleaner list of agreement types and truer counts of how common each term
          is. We kept the best of both: 134 terms.
        </p>
        <p>
          <b>Then we read every contract.</b> Savant read each contract and filled in those 134 terms. For every answer, it had to copy
          the exact words from the contract that support it. A program then looked for those words in the contract. 97% matched word for
          word. We threw out the answers whose words we couldn&rsquo;t find.
        </p>
        <p>
          <b>Finally, we looked for patterns.</b> We asked Savant seven questions a buyer would ask, such as &ldquo;Who can walk away
          early?&rdquo; It read two separate stacks of contracts, each about 3 million tokens, and answered each question twice. We kept the
          answers both stacks agreed on. Then we counted each one across every contract. {held} held up and {failed} did not. The insights
          on the home page come from the ones that held up.
        </p>
      </Sec>

      <Sec id="accuracy" title="How accurate it is">
        <p>
          About 9 in 10 values are right, so read the clauses before you rely on a number. We checked 196 values in 42 randomly chosen
          contracts against the contract text, and 174 were right. The most common mistake is a real quote from a nearby clause that
          answers a different question. Six terms had more mistakes than the rest, including price and delivery terms. When you open
          one of them, the site asks you to check the clauses yourself.
        </p>
      </Sec>

      <Sec id="limits" title="What it can’t tell you">
        <ul>
          <li><b>Only public companies&rsquo; deals.</b> At least one side is a public company, and the deal mattered enough to file. Small private deals and everyday purchase orders aren&rsquo;t here.</li>
          <li><b>Hidden prices.</b> Companies may black out prices and volumes before filing. More than half of these contracts have something blacked out.</li>
          <li><b>Old relationships.</b> About 4 in 10 contracts change an existing deal. That&rsquo;s why the term sheet uses first agreements with a new supplier where it can.</li>
          <li><b>Uneven industries.</b> Drug makers, medical devices, and oil and gas make up a large share. Some industries have only a few contracts. The site warns you when a sheet rests on fewer than 30.</li>
          <li><b>Paper, not results.</b> We see what people signed, not whether the deal worked.</li>
          <li><b>Your leverage may differ.</b> A term that&rsquo;s common here is a reference point, not a promise of what you can get.</li>
        </ul>
      </Sec>

      <Sec id="claude" title="Where Claude fits">
        <p>
          Claude Haiku 5.5 sorted all 12,273 contracts into in or out. Claude Opus 5.5 ran the blind test and built the list of 134
          terms. No model runs when you use this site. Everything on the term sheet is counted straight from the agreements.
        </p>
      </Sec>

      <Sec id="legal" title="This is not legal advice">
        <p>Laws differ by place, and terms work together. Use this site to prepare. Ask a lawyer before you sign.</p>
      </Sec>

      <Sec id="credit" title="Sources, credit and license">
        <p>
          The agreements come from the <a href="https://mcc.law.stanford.edu/">Material Contracts Corpus</a>, built by Peter Adelson,
          Pierce Kelaita and Professor Julian Nyarko at Stanford Law School. They collected the contracts from the SEC&rsquo;s public{" "}
          <a href="https://www.sec.gov/edgar">EDGAR</a> database. Each link on this site opens the contract in their collection.
        </p>
        <p className="cite-block">
          Please cite: Adelson, Peter, and Nyarko, Julian. <i>The Material Contract Corpus.</i> arXiv preprint arXiv:2504.02864, 2025.{" "}
          <a href="https://arxiv.org/abs/2504.02864">arxiv.org/abs/2504.02864</a>
        </p>
        <p>
          The corpus is licensed under{" "}
          <a href="https://creativecommons.org/licenses/by-nc-sa/4.0/">Creative Commons Attribution-NonCommercial-ShareAlike 4.0</a>.
          That means you may use it for non-commercial purposes if you give credit and share what you build under the same terms. This
          site follows those terms, and the values and quotes we extracted are shared under the same license. For commercial use of the
          corpus, contact its authors.
        </p>
        <p>
          This site is not affiliated with or endorsed by Stanford University, Stanford Law School or the SEC. The corpus&rsquo;s own
          labels are partly machine-made, and so are ours. Both can contain mistakes.
        </p>
      </Sec>

      <Sec id="tech" title="For the technical reader">
        <p>
          The code and data pipeline are on <a href="https://github.com/cjryan28/whats-market">GitHub</a>. No contract text or API keys are
          published there.
        </p>
        <div className="tech">
          <details className="group">
            <summary>Long read vs. batches: the full comparison <span /></summary>
            <div dangerouslySetInnerHTML={{ __html: md("discovery-comparison.md") }} />
          </details>
          <details className="group">
            <summary>What&rsquo;s missing and what&rsquo;s skewed: full notes <span /></summary>
            <div dangerouslySetInnerHTML={{ __html: md("limits-and-bias.md") }} />
          </details>
        </div>
      </Sec>
    </div>
  );
}
