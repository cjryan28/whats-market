# Discovery comparison: one long window (L) vs batches + merge (B)

Phase 2c, 2026-12-11. Claude Opus 5.5 did all the work in this phase; Savant ran only in 2a and 2b.

**Bottom line:** the batch schema (B) did better on the held-out test, winning 21 of 30 blind comparisons, with 8 for L and 1 tie. Its advantage is specific, measurable fields: days, percentages, cap basis, price-change notice. The long-window schema (L) is better in three other ways: a clean set of 13 transaction types, believable counts of how common each term is, and coarse fields that cover almost every contract. **Recommendation: build schema v1 from B's fields, with L's transaction types and L's prevalence counts, then prune B's long tail.** Details are in section 5.

## How the comparison was run

1. **Repeats.** The spec ran each method twice: L1, L2 (one request with all 300 contracts) and B1, B2 (15 requests of 20 contracts, then a merge request).
2. **Consolidation.** Claude combined each method's two runs into one candidate schema, matching fields by concept, with the same prompt for both methods (`prompts/consolidate.md`). Outputs are `discovery/compare/long_schema.json` and `batch_schema.json`.
3. **Extraction.** Claude extracted all 30 held-out contracts (neither method saw them) with each candidate schema, using the same prompt (`prompts/extract_compare.md`).
4. **Blind judging.** For each contract, a Claude judge saw the contract text and both extractions labelled X and Y. A fixed random seed decided which method was X: L for 13 contracts, B for 17. The judge listed wrong values, important terms missed (no field for them vs extractor skipped them), and low-value fields. It then scored usefulness from 1 to 5 and picked X, Y or tie. Labels were mapped back to methods only after all scoring finished (`prompts/judge.md`).
5. **Automated checks.** Every quote was checked verbatim against the contract text.

## 1. Run-to-run variation, and the differences that exceed it

| | L1 | L2 | B1 | B2 |
|---|---|---|---|---|
| Transaction types | 13 | 12 | 40 | 14 |
| Fields | 73 | 48 | 106 | 146 |
| Discovery quotes verified | 63% | 69% | 96% | 99% |
| Quotes attributed to the wrong contract | 29 | 27 | 3 | 2 |
| Fields with any amendment evidence | 10 | 44 | 53 | 62 |
| Gaps/biases listed | 9 | 9 | 19 | 29 |

Exact field names overlap very little between any two runs (8–28 shared names), so all comparisons below are by concept. Per the spec, a difference counts only if it is larger than the difference between two runs of the same kind.

**Larger than run-to-run variation (these count):**
- **Citation grounding.** Both L runs attributed about 28 verbatim quotes to the wrong contract. Both B runs had almost none. This is the clearest method effect.
- **Granularity.** B consistently splits terms into measurable parts:
  - `breach_cure_period_days`, `convenience_notice_days`, `non_renewal_notice_days`
  - `liability_cap_basis`, `price_change_notice_period`, `price_escalation_cap_percent`
  - `confidentiality_survival_years`, `invoicing_frequency`, `inspection_acceptance_period`

  L uses broader concept fields instead, such as `termination_for_cause_cure_period`, `pricing_mechanism`, `service_fee_model` and `effect_of_termination_and_sell_off`.
- **Volume and long tail.** B proposes many more fields: 106 and 146 per run, 164 after consolidation, against L's 84. 68 of B's 164 consolidated fields were seen in only 1–5 discovery contracts, for example `management_fee`, `board_observer_rights`, `local_hiring_goal` and `revolving_credit_conversion_option`.
- **Prevalence counts.** L's `observed_in_count` values look like real counts over the whole set: governing law 292 of 300, payment terms 274, effective date 290. B's are sums across batches and are far lower for near-universal terms (governing law 114, payment terms 127). They can't be right for terms nearly every contract has. Only the long window saw all 300 at once.
- **Gaps and biases.** B found more: 19 and 29 per run, 37 after consolidation, against 9 per run for L.

**Within run-to-run variation (don't count):**
- **Number of transaction types.** B1 produced 40, but B2 produced 14, close to L's 12–13. Even so, B's consolidation of B1+B2 came out at 37 types, many of them one-offs such as `nuclear_fuel_supply`, `hotel_management_agreement` and `investment_letter`. L's 13 types are the usable list.
- **Durability ratings.** They are unstable in both methods. L1 had amendment evidence for 10 fields, L2 for 44. B1 and B2 agree on only 16 of their 28 shared field names. Discovery can't measure durability; extraction will (see BUILD_PLAN).

**Boilerplate fields.** L is more likely to list widespread boilerplate as its own field: `jury_trial_waiver` (129), `debarment_representation` (74), `anti_bribery_compliance` (118), `confidentiality_obligations` (285). On the held-out test, "jury trial waiver" was the term B was most often missing (4 contracts).

**Filters.** L has 19, B has 30. B adds filters that matter for the stated user: `registrant_role` / `party_role` (is the filer buyer or supplier), `drafting_bias`, `pricing_visibility`, `relationship_document_count` and `redaction_level`. L adds `party_count`, `delivery_term_present` and `payment_in_advance`. Both have transaction type, is-amendment, industry, governing law, dispute forum and term-length bucket.

**Templates.** These were not consolidated. The raw runs have 8–14 templates each, and their structure tracks each run's own type list, so they add nothing beyond the type and field differences above.

## 2. Held-out test (30 contracts neither run saw)

| | L (long) | B (batch) |
|---|---|---|
| Candidate schema: types / fields | 13 / 84 | 37 / 164 |
| Fields used at least once in the 30 | 84 (all) | 134 (30 never used) |
| Values filled per contract (mean) | 27.4 | 36.1 |
| Extraction quotes verified verbatim | 813 / 823 (98.8%) | 1,067 / 1,082 (98.6%) |
| **Blind preference** | **8** | **21** (1 tie) |
| Usefulness, mean of 1–5 | 3.07 | 3.47 |
| Wrong or unsupported values (judge) | 67 (8.1% of values) | 72 (6.7%) |
| Important terms with no field in the schema | 136 | 86 |
| Contracts with at least one such term | 30 of 30 | 29 of 30 |
| Important terms the extractor skipped | 70 | 92 |
| Fields judged low-value or ambiguous ("noise") | 81 | 108 |

**Why B won:**
- **It records the numbers a principal benchmarks.** Judges repeatedly cited actual unit prices, inspection windows, price-change notice, force majeure exit days, cap basis and markup percentages.
- **It has fewer schema gaps:** 86 terms with no field, against 136 for L.

**Why L won its 8:**
- **B's values were sometimes vaguer or wrong.** In a few contracts B reduced royalties, payment schedules or markups to a category where L recorded the actual figures (H22, H26, H29). In others B got the direction of a payment wrong (H13), or mislabelled a termination payment (H09, H19).
- **These look like problems in field definitions and extraction instructions, not schema coverage.** They can be fixed in schema v1 by asking for the figure alongside the category.

**What both schemas missed:**
- **Every contract had at least one term neither schema covered,** which is expected with one-off clauses.
- **Common gaps:** party identities, jury trial waiver, prevailing-party attorneys' fees, title and risk of loss, and inspection or deemed acceptance.

**Costs to keep in mind:**
- **B is noisier:** 108 low-value flags against 81 for L.
- **30 of B's fields were never used in 30 contracts.** That's expected for very rare terms, but it costs extraction tokens on every contract.

## 3. Suggested explanation

The long window sees all 300 contracts at once. That produces three things batches can't:
- **Real prevalence counts,** such as governing law in 292 of 300.
- **A consolidated type list.** It names categories that cover the set, rather than whatever 20 contracts happen to contain.
- **A preference for fields that apply broadly,** which explains the coarse, high-coverage fields and the near-universal boilerplate fields.

The cost is precision. Asked for verbatim quotes across about 2.9M tokens, it repeatedly copied real text but credited it to the wrong contract. It likely also abstracts terms into broader concepts because it can't hold every detail.

Each batch sees 20 contracts in full detail. It notices specific mechanics (cure days, cap basis, notice periods) and cites them accurately. But it can't tell a rare term from a common one, so every batch's one-off clause becomes a field. The merge step then has to judge which proposals belong together, and it did that inconsistently: 40 types in B1, 14 in B2.

**Amendment next to its base.** I expected the long window to judge durability better, because it sees every amendment next to its base agreement. The data doesn't show that. L's durability evidence was the least stable of all, and neither method's ratings were consistent between runs.

## 4. Tradeoffs

| | One long window (L) | Batches + merge (B) |
|---|---|---|
| Savant cost per run | ~$0.32 | ~$0.62–0.67 (16 calls; output ~10x larger) |
| Time per run | 11–15 min | 43–69 min wall time at 5 concurrent |
| Citation accuracy | ~65%; misattributes quotes across contracts | 96–99% |
| Rare terms | Under-surfaces them; keeps the schema compact | Surfaces many; the merge keeps one-offs |
| Cross-contract patterns and prevalence | Better: real counts over the full set | Weak: counts are per batch and sum inconsistently |
| Taxonomy (types, filters) | Clean, stable (12–13 types) | Depends on the merge; unstable (14–40) |
| Auditability | One opaque call; quotes need checking | Each batch is inspectable; quotes reliable; the merge is a second opaque step |
| Failure mode | Confident but misattributed evidence | Bloat and duplicates the merge didn't catch |

## 5. Recommendation

**Use B as the base for schema v1, with three changes:**
1. **Transaction types:** take L's 13 types (B's 37 are fragmented). Map B's one-off types to the nearest of L's, or to "other".
2. **Prune B's long tail.** Drop or fold in the 30 fields never used on the held-out 30 (25 of them were also seen in 2 or fewer discovery contracts), including `management_fee`, `board_observer_rights`, `local_hiring_goal`, `interest_rate` and `price_floor`. Keep a few that are rare but matter commercially (for example `price_floor`, `liquidated_damages_cap`, `post_termination_non_compete`) if you want them shown as "rare". This cuts extraction cost on every contract.
3. **Patch the gaps both missed:**
   - Add: party identities, jury trial waiver, prevailing-party fees, title and risk of loss.
   - Merge duplicate pairs: `indemnification` / `supplier_indemnity` / `customer_indemnity`, and `forecast_commitment` / `binding_forecast_window_days`.
   - Make every economics field ask for the actual figure as well as the category.

**When L would be the better choice:**
- When the goal is a compact, stable schema with dependable prevalence, for example a first-pass screen or the app's filters.
- When budget or time is tight: half the cost, a fifth of the time.

**When B would be the better choice:** when the goal is a term sheet a principal can benchmark figure by figure, which is this tool.

## Limits

- **One sample, one setup.** One sample of 300 contracts, two runs of each method, one prompt, one batch size (20).
- **B depends on its merge step.** The B1 merge kept 40 types and the B2 merge kept 14, so a weak merge can look like a weak batch result.
- **The consolidation step adds a third model judgment.** It's the same prompt for both methods, but it's still a model judgment.
- **Claude graded Claude.** The extractor and the judge are the same model (Claude Opus 5.5), so the test measures each schema as Claude applies it, and the judge may share the extractor's blind spots.
- **The labels aren't fully blind.** Field naming styles differ, so a judge could in principle tell the schemas apart.
- **Small test set.** The held-out set is 30 contracts: 21–8 is a clear preference, but the per-measure differences (error rates, usefulness) are small and would need a larger test set to be firm.
- **Claude cost for 2c:** $10.10 (includes about $1.60 for a consolidation attempt that ran out of output space and was rerun).
