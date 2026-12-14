# What's Market?

**See what is market for material commercial contracts.** Pick a segment, or describe a deal in plain language, and see how real signed contracts handled each term. You also get a draft term sheet built from the comparable contracts, with every term's sample size and links to its sources.

Built for the Subquadratic **ContextMaxxing** contest with **SubQ Savant** (`subq-savant-1.4`, 4M-token window) and **Claude**.

- **Data:** the [Stanford Material Contracts Corpus](https://mcc.law.stanford.edu/), contracts filed with the SEC 2022–2026. No outside data.
- **Target user:** a principal (procurement, operations, a founder) developing a commercial relationship with a new supplier.
- **Not legal advice.**

## What's in the app

| Page | What it does | Model at request time |
|---|---|---|
| **Explore** | Filters by deal type, industry (read from the contract text), relationship stage and year. Every term shows its distribution, sample size, redaction count, who holds the right, and the contracts behind it with quotes. Defaults to first agreements with a new counterparty. | none |
| **Generate** | Describe the deal. Claude Opus 5.5 maps the description to filters (one structured-output call). The app pulls the comparable contracts and sets each term to what is typical in that set. If fewer than 30 contracts match, it widens the filters and says so. | Claude |
| **Findings** | Savant's answers to seven questions a principal asks about a new supplier, each tested against the full extraction and given an evidence tier. | none |
| **Method** | How it was built, the long-context vs. batch comparison, and what's missing and skewed. | none |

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
- **The app's Generate step (Opus 5.5).**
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
  - Formatting errors (for example `.true` as a yes/no value) are now normalised. The weakest fields carry a "check the source" flag in the app: specifications reference, unit price, delivery terms, expense reimbursement, pricing basis and performance site.
- **Stages:** 1,811 first agreements, 270 later agreements, 1,489 amendments, 158 orders and statements of work.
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
ANTHROPIC_API_KEY=... npm start   # the key is only needed for Generate
```

To rebuild the data, put the corpus in `~/Downloads/archive` and set `SUBQ_API_KEY` and `ANTHROPIC_API_KEY` in `.env`. Then run the phases in `pipeline/` in order. `BUILD_PLAN.md` has the run log.

#BuiltWithSavant
