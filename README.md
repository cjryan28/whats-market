# What's Market?

**Review 'what's market' as you negotiate a new, material commercial agreement.** Keep contracting simple: standardize it where you can, and focus your negotiations on what really matters. Pick the kind of agreement and the industry, and the site drafts a term sheet from real filed agreements. Each term shows what most of them say and how many include it, and you can click it to read the clauses behind it.

Built for the Subquadratic **ContextMaxxing** contest with **SubQ Savant** (`subq-savant-1.4`, 4M-token window) and **Claude**.

- **Data:** the [Material Contracts Corpus](https://mcc.law.stanford.edu/) (Stanford Law School), contracts filed with the SEC 2022–2026. No outside data. See [Data, citation and license](#data-citation-and-license).
- **Target user:** a principal (procurement, operations, a founder) developing a commercial relationship with a new supplier.
- **Not legal advice.**

## What's in the app

| Page | What it does | Model at request time |
|---|---|---|
| **Home** | A term sheet drawn as a sheet of paper. Pick the kind of agreement and the industry and press Draft. It shows the three most common terms in each of four sections (scope and supply, term and exit, economics, rights and protections). Each line gives the typical value, and a coloured stroke shows the share of agreements that include the term. Click a term to read quotes from real agreements, with links to the filed contracts. It uses first agreements with a new supplier, or every stage when there are fewer than 30. Below it, a carousel of 16 findings that held up when counted across every agreement. | none |
| **About** | Plain-language explanation: who it's for, how to use it, where the contracts come from, how they were read, how accurate it is, what it can't tell you, and the source, citation and license. The full technical write-ups are folded at the bottom. | none |

No model runs when someone uses the site. A fuller detail page (every term, a description box read by Claude, and all findings) is kept in `web/app/_deal` but not published.

## How Savant was used

Savant did the reading, and it read a lot of it at once:

| Phase | What Savant did | Requests | Input tokens | Output tokens |
|---|---|---|---|---|
| 2a · Discover, long context | Read **300 whole contracts (~2.9M tokens) in one request** and proposed what to measure, with quotes. Run twice. | 2 | 5.87M | 0.11M |
| 2b · Discover, batches | The same 300 contracts in 15 batches of 20, then merged. Run twice. | 32 | 6.33M | 1.32M |
| 2d · Insight passes | 7 research questions, each asked of **two independent ~3M-token samples** (150–330 contracts per request) | 14 | 41.7M | 0.58M |
| 3 · Extract | Applied the 134-field schema to **every in-scope contract**, 5 per request, each value with a supporting quote | 832 | 50.8M | 33.8M |
| **Total** | | **880** | **~105M** | **~36M** |

Savant's listed price is $0.10 / $0.50 per 1M tokens, so all of the above is about $28 at list.

### Long context vs. batches: what the comparison showed

Phase 2c had Claude Opus 5.5 compare the two discovery methods on 30 held-out contracts with a blind judge (full write-up: [`reports/discovery-comparison.md`](reports/discovery-comparison.md)).

- **Batches gave better fields.** The batch schema won 21 of 30 blind comparisons. Its fields were more specific and measurable: cure days, cap basis, price-change notice.
- **The single long window gave a better map.** It produced a clean set of 13 deal types and believable counts of how common each term is (governing law in 292 of 300). The batches can't produce those counts because no single request sees the whole set.
- **Citation grounding differed sharply.** The long runs attributed about 28 quotes to the wrong contract; the batch runs almost none.
- **Schema v1 takes the best of both:** the batch run's fields, the long run's deal types and prevalence counts, and the terms the judge found missing.

### Insight passes: where long context earned its keep

Each question went to two disjoint ~3M-token samples, so a finding counts only if it shows up in both. Claude matched the A and B findings, and every finding was then tested against the extraction of all contracts ([`pipeline/phase2d_measure.py`](pipeline/phase2d_measure.py)).

- **Result:** of 42 findings, 32 were **Measured** (confirmed on 30+ contracts), 8 were **Not borne out**, and 2 were **Observed** (seen in both samples, not measurable from the fields).
- **What we learned:** Savant is excellent at *noticing* a pattern across hundreds of contracts. It is unreliable at *counting* one, because most findings rest on 2–10 cited examples. That's why the app shows measured figures, not Savant's estimates.

## What Claude did

- **Triage (Haiku 5.5, batch API):** classified ~12,300 contracts and kept 3,762 in scope.
- **Comparison and judging (Opus 5.5):** extracted the held-out contracts with both schemas, judged them blind, and checked every quote.
- **Schema v1 (Opus 5.5):** wrote the final 134-field schema.
- **Replication matching (Opus 5.5):** matched the A and B findings for each insight pass.
- **Claude Code wrote the code.**

## Coverage and quality

- **Coverage:** 3,728 of 3,762 in-scope contracts extracted. 34 failed in packed requests and were not rerun before the deadline. 212 more returned no values, often press releases or blank templates filed as exhibits, and are left out. **The app uses 3,516 contracts.**
- **Quote check:**
  - 106,667 values kept;
  - every present value's quote was checked word for word against the contract text;
  - 2,959 values whose quotes weren't found were dropped (97% verified).
- **Hand check:** 196 values in 42 randomly chosen contracts were checked against the contract text ([`reports/hand-check-50.md`](reports/hand-check-50.md)). 174 were right (88.8%), or 91.1% leaving out 5 unclear cases.
  - Categorical 89%, duration 94%, number 94%, boolean 82%, currency 80%.
  - The main error: a real quote from a nearby clause that answers a different question. The quote check can't catch that.
  - Formatting errors (for example `.true` as a yes/no value) are now normalised. The weakest fields carry a "check the clauses yourself" note in the app: specifications reference, unit price, delivery terms, expense reimbursement, pricing basis and performance site.
- **Stages (in the app):** 1,709 first agreements, 249 later agreements, 1,400 amendments, 158 orders and statements of work.
- **Known limits.** Public-company filers only; deals material to the filer; heavy redaction of prices and volumes; industry mix skewed toward pharma, medical devices and oil and gas; many terms live in unfiled documents. See [`reports/limits-and-bias.md`](reports/limits-and-bias.md).

## Repo layout

```
pipeline/     Python pipeline, phases 0–3 (prepare, triage, discover, compare, insights, extract, load)
prompts/      every prompt used
schema/       schema v1 (134 fields, 13 deal types)
discovery/    Savant discovery outputs (derived; quotes only)
insights/     Savant insight-pass findings, checks and replication
reports/      comparison, limits and bias, call logs
web/          Next.js app (data/ holds derived rows only; public/qs/ holds ≤40-word quotes, 100 contracts per file)
```

No contract text and no API keys are in this repo. Contracts were stripped and read in memory only.

## Run it

```bash
cd web && npm install && npm run build
npm start
```

To rebuild the data, put the corpus in `~/Downloads/archive` and set `SUBQ_API_KEY` and `ANTHROPIC_API_KEY` in `.env`. Then run the phases in `pipeline/` in order. `BUILD_PLAN.md` has the run log.

## Data, citation and license

The contracts come from the **Material Contracts Corpus**, compiled by Peter Adelson, Pierce Kelaita and Prof. Julian Nyarko at Stanford Law School from public SEC EDGAR filings: https://mcc.law.stanford.edu/. Please cite:

> Adelson, Peter, and Nyarko, Julian. *The Material Contract Corpus.* arXiv preprint arXiv:2504.02864, 2025. https://arxiv.org/abs/2504.02864

The corpus is licensed under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). The derived data in this repo (extracted values, quotes, schema outputs and findings under `web/data/`, `web/public/qs/`, `discovery/`, `insights/` and `reports/`) is shared under the same license: non-commercial use, with attribution, and share-alike. See [`DATA-LICENSE.md`](DATA-LICENSE.md). This project is not affiliated with or endorsed by Stanford University or the SEC.

Not legal advice.

#BuiltWithSavant
