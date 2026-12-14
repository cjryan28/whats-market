# Build plan: What's Market?

Working plan for `whats-market-spec.md`. Deadline **Mon 2026-12-14, 11:59pm PT**.

## Decisions so far (2026-12-11)
- Claude phases run through the **Anthropic API + Message Batches** (50% off, resumable).
- Triage model: **Claude Haiku 5.5** (`claude-haiku-5-5`). Extraction model: chosen after the cost estimate in Phase 3 (default Claude Opus 5.5; Sonnet 5.5 is the cheaper option).
- Keys live in `.env` (gitignored); see `.env.example`.
- GitHub and Vercel accounts still need setting up (Casey, before Sunday).

## Status
| Phase | State | Output |
| --- | --- | --- |
| 0 Prepare | **Done** | `data/corpus.db` (contracts table), `reports/phase0-report.md` |
| 1 Triage | **Done**: 12,273 triaged, 3,762 in scope (31%), $3.04 | `pipeline/phase1_triage.py`, `prompts/triage.md`, `reports/triage-review.md` |
| 1 Sample | **Built** (richer-contract design, Casey approved 2026-12-11): 300 discovery at ~3.2M Savant tokens, 30 random held-out | `data/manifests/`, `reports/sample-report.md` |
| 2a/2b Savant | Prompts and script drafted; dry run OK; waiting on Casey's read of the prompts | `prompts/discovery.md`, `prompts/merge.md`, `pipeline/phase2_discover.py` |
| 2c Compare | Not started | `discovery-comparison.md` |
| 3 Extract | Not started | |
| 4 App | Not started | Next.js on Vercel |
| 5 Ship | Not started | README, demo, post drafts |

## Run order
```
.venv/bin/python pipeline/phase0_prepare.py          # done
.venv/bin/python pipeline/phase1_triage.py submit --pilot 200
.venv/bin/python pipeline/phase1_triage.py collect
.venv/bin/python pipeline/phase1_triage.py review --n 30   # Casey checks reports/triage-review.md
.venv/bin/python pipeline/phase1_triage.py submit --all     # after approval
.venv/bin/python pipeline/phase1_triage.py collect
```

## Notes from review of the spec
- Disk has ~30 GB free (spec said ~1 GB); we still strip in memory only.
- `label=services` on every row does not mean services contracts; the corpus includes employment, cooperation and M&A exhibits, so triage will cut the set substantially.
- 49 contracts are nearly empty after stripping (<250 tokens), and the 2 PDFs are skipped (zero text).
- Savant's 4M window: plan the 2a request at about 3.3M contract tokens to leave room for the prompt and the output.

## Scope rules (Casey, 2026-12-11)
- Cooperation agreements are in scope. Applied in code (title or opening text matches "Cooperation Agreement"; 128 in corpus), because the model stretched it to collaborations.
- Out of scope: financial services (banking, advisory, fairness opinions, custody, transfer agent, investment management, securitization), related-party admin agreements, individual consultants.
- Also out: clinical study site agreements (hospital/university/investigator runs a study; CRO services stay in), interim management and restructuring staffing. In: licenses or co-development deals with a supply or purchase commitment.
- Casey reviewed 30 pilot verdicts (2026-12-11): no errors; the 3 borderline calls set the rules above.
- Pilot result: 74 of 200 (37%) in scope; projects to about 4,500 contracts and about 65M tokens for extraction.

## Token calibration (2026-12-11)
- Claude's tokenizer gives about **1.39x** the chars/4 estimate on full contracts (15-contract sample). Savant's tokenizer is unknown.
- In-scope contracts: 48.4M est. tokens, about 67M Claude tokens.
- Savant calibration call (approved by Casey, logged in `reports/savant-calls.jsonl`): one 45,656-char contract = 10,578 Savant tokens, i.e. **0.93x chars/4** and 0.62x Claude's count. Cost about $0.001.
- So the 300-contract discovery sample (2.23M est.) is about **2.07M Savant tokens**, roughly half the 4M window.

## Sample design (2026-12-11)
- Discovery finds terms; frequencies come from full extraction. Coverage math and rationale in `reports/sample-report.md`.
- 300 contracts, ~3.2M Savant tokens; 35 base+amendment relationships; weighted toward base agreements and length (cap 50k est. tokens), redaction penalised by density; 60 industry strata, square-root allocation.
- Held-out 30: simple random sample of in-scope (non-cooperation) contracts.

## User and disclaimer (Casey, 2026-12-11)
- Main user: a principal developing a commercial relationship with a new supplier (replaces the spec's procurement manager vs incumbent).
- Limits and bias point of view, at sample, schema and user level: `reports/limits-and-bias.md` (draft; becomes the landing-page disclaimer). Discovery prompt section 6 asks Savant for the same, in both runs.

## Durability (Casey, 2026-12-11)
Goal: flag, per term, whether it tends to hold or gets renegotiated as a relationship matures.
- **Discovery (2a/2b):** each field gets `amended_count` and a `durability` rating (durable, sometimes_changed, often_changed, not_enough_evidence), judged from amendments and later agreements in the sample. This is also a long-vs-batch test: the long window sees every amendment next to its base.
- **Extraction (Phase 3), the measured version:**
  1. Every amendment row records `fields_changed`: which schema fields it modifies, with a quote and the new value. Amendments say what they change, so this works even when the base agreement isn't in the corpus.
  2. For relationships with more than one agreement in the corpus, compare extracted values across agreements and record whether each field changed.
  3. Per field, durability = share of amendments and later agreements that change it, with n. Rated durable / sometimes / often by fixed thresholds set once we see the distribution (proposed: under 10%, 10-30%, over 30%), and "not enough evidence" below a minimum n (proposed 20).
- **App:** each term shows its durability flag next to its distribution, with n and links to the amendments that changed it. Also listed in the limits page: durability is measured only on relationships whose amendments were filed.

## Run log
- **L1 (2a, long context), 2026-12-11:** 2,933,313 prompt tokens (Savant counts ~0.85x chars/4 on the full set), 48,953 output (24,309 reasoning), 667 s, ~$0.32. 13 transaction types, 73 fields (scope 17, term 14, economics 14, protections 28), 14 filters, 13 templates, 8 co-occurrence patterns, 9 gaps/biases.
  - Citations: of 83 examples, 52 verified, 29 are verbatim quotes from a *different* contract in the sample (misattributed id, no consistent offset), 2 not found anywhere. Only 83 examples for 73 fields (asked up to 3 each).
  - Durability: only 10 of 73 fields have amended_count > 0, and ratings often don't match counts (e.g. "often_changed" with amended_count 0). Weak signal from discovery; extraction will measure it properly.
  - Triage leakage visible: types include financial_processing_services and utility power.
- **B1 (2b, 15 batches of 20 + merge), 2026-12-11:** 16 calls, 3,137,206 prompt tokens, 615,449 output (402,644 reasoning), ~$0.62, 69 min wall (batches 58 min at 5 concurrent, merge 11 min). All finish_reason stop.
  - 40 transaction types (merge kept near-duplicates and one-offs: e.g. "amendment_agreement", "investment_letter", "supply_of_goods" vs "supply_framework"), 106 fields (scope 26, term 19, economics 28, protections 33), 19 filters, 9 templates, 20 co-occurrence patterns, 19 gaps/biases. Only 14 field names match L1 exactly.
  - Citations: 269 examples, 259 verified (96%), 3 in another contract, 7 not found. Much better grounding than L1 (63%).
  - Durability: 53 of 106 fields have amended_count > 0; 56 rated not_enough_evidence. More honest than L1, and ratings track counts better (initial_term_length 27 amended -> often_changed; pricing_basis 22 -> often_changed).
  - Long tail: ~40 fields seen in 1-8 contracts; the merge followed "don't drop anything" literally.
- **L2 (2a repeat), 2026-12-11:** same input as L1; 2,933,313 prompt tokens, 62,755 output, 887 s, ~$0.32. 12 types, 48 fields (scope 14, term 11, economics 9, protections 14), 11 filters, 8 templates, 6 co-occurrence, 9 gaps.
  - Citations: 118 examples, 81 verified (69%), 27 in another contract, 10 not found. Same misattribution pattern as L1.
  - Durability: 44 of 48 fields have amended_count > 0 (L1: 10 of 73). Long-run durability is unstable run to run.
  - Only 8 field names match L1 exactly; field count 73 vs 48. Run-to-run variance in the long run is large.
- **B2 (2b repeat), 2026-12-11:** same input as B1; 3,193,959 prompt tokens, 705,289 output, ~$0.67, 43 min wall. 14 types (merge consolidated this time), 146 fields (scope 37, term 24, economics 42, protections 43), 24 filters, 14 templates, 19 co-occurrence, 29 gaps.
  - Citations: 349 examples, 346 verified (99%), 2 in another contract, 1 not found.
  - Durability: 62 of 146 with amended_count > 0; 72 not_enough_evidence. Of 28 field names shared with B1, 16 have the same rating.
  - Exact field-name overlap between any two runs is low (8-28); matching by concept is Phase 2c's job.
- **Phase 2 total:** 4 runs + 1 calibration call, ~$1.94 of Savant (assumed prices).
- **2c comparison, 2026-12-11:** `reports/discovery-comparison.md`. Claude consolidated L1+L2 -> long (13 types, 84 fields) and B1+B2 -> batch (37 types, 164 fields); extracted the held-out 30 with each; blind A/B judge. Batch preferred 21-8 (1 tie), usefulness 3.47 vs 3.07, fewer schema gaps (86 vs 136); similar error rates; 30 batch fields unused. Claude cost $10.10. Recommendation: B fields + L types + prune + patch gaps. Awaiting Casey's schema v1 choice.

## Phase 2d: long-context insight passes (approved by Casey 2026-12-12)
Casey (2026-12-11) asked for Savant passes on nine research questions for the principal; this extends Savant use beyond the spec's 2a/2b. Plan: `reports/insight-passes-plan.md`. 18 runs (2 disjoint samples per question), ~$6 Savant + ~$9 Claude, ~4 h serial. Savant finds patterns; extraction measures them; evidence tiers Measured / Observed / Lead / Not borne out.

- **2026-12-12:** Casey approved the plan and schema v1 as recommended (batch fields + long types + prune + patch gaps + insight-pass fields). `pipeline/schema_v1.py` -> `schema/v1.json` (one Opus call). Samples: `pipeline/phase2d_insights.py sample` -> `data/manifests/insights/p{1..9}{A,B}.json` (seed 4242, held-out relationships excluded, docs 250-60,000 est. tokens, ~3.45M est. tokens per request; #6 and #7 share relationship samples). Prompts: `prompts/insights/frame.md` + `p1..p9.md`. Phase 3 code: `pipeline/phase3_extract.py`, `prompts/extract.md` (adds holder, referenced_document_type, amendment change log).
- **2026-12-12, insight passes #6/#1/#7 (A and B):** 6 runs, ~$1.92 Savant, 7-16 min each. Quote checks: 122 of 137 quotes verified in place, 12 re-attributed, 3 not found; 5 findings dropped. Replication (Claude, $0.23): p6 3 matched (3 agree), p1 2 matched (1 agree, 1 contradict), p7 4 matched (2 agree, 2 contradict). Most findings rest on 2-10 contracts: Savant reports examples, not counts. Treat as leads to test against extraction.
- **2026-12-12, extraction engine:** Casey chose Savant (free for a day) over Claude for Phase 3. Pilot on held-out 30 (schema v1): one doc per request, high effort: 34.5 values/contract, 98.5% quotes verified, ~290 s request time per contract (about 30 h for all). Low effort: 30.1 values, 96.5%, barely faster. Packed 10 per request: 32.3 values, 95.9%, ~35 s per contract. Full run started with 5 per request, 10 concurrent, newest first (`phase3_extract.py savant all --pack 5`, out `data/raw/extract_savant/`). Values whose quote fails verification will be dropped at load.
