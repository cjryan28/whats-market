# Plan: long-context insight passes (Phase 2d)

Draft, 2026-12-11. Status: awaiting Casey's approval. This plan goes beyond the spec, which calls Savant only in 2a/2b. Casey asked for these passes.

## Why

Discovery showed that a schema is a local finding: 20 contracts at a time found more terms and cited them better (`discovery-comparison.md`). The long window won on questions about the whole set: prevalence, a stable taxonomy, coverage. So the long window should answer questions about the set, not design the fields. Each pass below asks one research question that only shows up across many documents, from the point of view of a principal starting a relationship with a new supplier.

**Principle: Savant finds the pattern, extraction measures it, quotes show it.** Numbers shown in the app come from Phase 3 extraction over every in-scope contract, with n. Savant supplies the hypothesis, the explanation, the segment where it holds, and example contracts. Where extraction can't measure a pattern, the app shows it as an observed pattern, labelled as such, never as a number.

## The nine passes

Corpus facts used for sizing (in scope, excluding cooperation):
- 3,634 contracts and 47.5M est. tokens: 1,967 base agreements, 1,427 amendments, 188 statements of work (SOWs).
- 512 relationships with more than one document: 1,584 documents, 16.5M tokens. Of those, 138 have both a base agreement and an amendment (391 documents, 5.8M).
- Filer role on base agreements: buyer 899, supplier 478, unclear 590.
- Only 13 in-scope documents are flagged as termination agreements.

One pass fits ~3.45M est. tokens (≈3.2M Savant tokens, leaving room for output), so roughly 250–300 contracts or 100+ relationships.

| # | Research question | Contracts in the window | Why it needs a long window |
|---|---|---|---|
| 1 | **Trade-offs.** If I ask for X, what usually comes with it? (exclusivity ↔ minimums, longer term ↔ price caps, take-or-pay ↔ allocation priority, cap level ↔ price) | ~250 base agreements, stratified by type, long ones favoured | A trade is visible only by contrasting contracts that have X with those that don't |
| 2 | **One-sidedness and who drafted it.** Which rights are mutual, and how do terms shift between buyer-filed and supplier-filed contracts? | ~125 buyer-filed + ~125 supplier-filed base agreements, matched by type | Needs both sides in view at once to see the shift |
| 3 | **Starting with a new supplier.** How do first agreements handle qualification, pilots, conditions precedent, ramp-up, acceptance, short first terms? | ~250 first-in-corpus base agreements | The norm for a first deal shows up only across many first deals |
| 4 | **Supply-risk protection.** What do principals get: second source, shortage allocation, discontinuation notice, final buying window, safety stock, step-in? | ~250 supply + manufacturing base agreements, stratified by industry | Which protections cluster, and where, is a whole-set question |
| 5 | **Cost of leaving.** Termination fees, inventory buyback, notice, transition help, wind-down: what is the typical exit package? | ~250 base agreements, all types, plus the 13 termination agreements | The typical exit package is a combination of terms, not one field |
| 6 | **What gets renegotiated, and in which direction.** Price up or down, minimums, term extensions, scope, exclusivity; time to first amendment | ~100–120 whole relationships (base + all amendments, in date order) | Each amendment means something only next to its base and the earlier amendments |
| 7 | **Signs of strain.** Amendments that cut minimums, add credits, extend deadlines or waive defaults: what did those relationships look like at the start? | Same relationship sets as #6 (separate request) | Links the opening terms to later trouble across many relationships |
| 8 | **Where the real terms live.** Which terms are deferred to orders, SOWs, quality agreements, or redacted schedules? | ~250 mixed documents, including SOWs and heavily redacted contracts | A pattern of deferral across document types. Extraction's "referenced" status counts most of it, so this pass adds the why |
| 9 | **Industry norms.** Which terms differ by industry, and why? | ~40 base agreements each from 6 industries (pharma, medical devices, software, oil and gas, food, semiconductors), same transaction types | A comparison side by side, with type held fixed |

**Two disjoint samples per question.** L1 and L2 disagreed a lot, so one run isn't enough. Each question runs twice on two different contract samples from the same slice. A pattern found in both is more likely to describe the market than one sample. The populations are large enough for this everywhere except #9's smaller industries; that pass's second sample rotates in the next industries. Samples avoid the held-out 30, so they stay clean for later checks.

## Method for each pass

1. **Sample.** Same machinery as Phase 1: fixed seed, manifest saved, relationships kept together, no downselect of the extraction set. The contract tag adds `kind`, `filer_role`, `industry` and `date` so Savant can segment. These come from triage and metadata, not outside data.
2. **Prompt.** One shared frame (tool, user, rules: only these contracts, real ids, exact quotes) plus the question-specific brief. Each brief asks Savant to also report **null results**, meaning patterns it looked for and didn't find, and **terms not in schema v1**.
3. **Output, one JSON schema for all passes:**
   - `findings[]`, each with:
     - the claim in one sentence;
     - `pattern_type` (trade_off, asymmetry, direction_of_change, sequence, prevalence, absence, variation_by_segment);
     - the fields involved (schema v1 names, plus free-text terms);
     - the segment where it holds (type, industry, filer role, stage);
     - the supporting and counter contract ids with counts;
     - up to 3 quotes;
     - whether extraction can test it, and if so the exact test (for example "share with min commitment, among contracts with vs without exclusivity");
     - caveats.
   - `null_results[]` and `new_terms[]`.
4. **Check the citations automatically.** Ids must exist and quotes must be verbatim. A quote found verbatim in a *different* contract in the window gets re-attributed automatically; this fixes the L1/L2 failure mode. Findings that keep no verified evidence are dropped.
5. **Check replication.** Claude matches findings across the two samples by concept, using the 2c approach.
6. **Test against extraction** after Phase 3. Every testable finding is computed on the full in-scope corpus, by segment, with n and a simple effect size, such as "62% vs 21%, n = 410 / 1,120".
7. **Assign one evidence tier per finding:**
   - **Measured:** the extraction test holds, and n is at least 30 in each compared group.
   - **Observed:** found in both samples with verified quotes, but extraction can't measure it.
   - **Lead:** found in one sample only. Kept for the Method page, not shown on term sheets.
   - **Not borne out:** extraction contradicts it. Not shown as an insight, but listed on the Method page as a place where the long-window read was wrong.

## Fields schema v1 needs so extraction can test these

The schema v1 draft adds these to the recommended batch-based schema:

| For | Fields |
|---|---|
| #2 | `holder` on key rights: termination for convenience, consequential exclusion, indemnity, liability cap, audit, assignment (buyer / supplier / mutual). `filer_role` (derived from triage + metadata, not extracted) |
| #3 | `qualification_or_pilot_phase`, `conditions_precedent`, `ramp_up_period`, `acceptance_testing`, `initial_term_length` (exists) |
| #4 | `second_source_rights`, `shortage_allocation`, `discontinuation_notice` / `last_time_buy`, `safety_stock`, `step_in_or_manufacturing_license` |
| #5 | `termination_fee`, `inventory_buyback_on_termination`, `transition_assistance`, `wind_down_period`, `termination_notice_days` (some exist) |
| #6, #7 | On amendments: `fields_changed[]`, each with a `direction` (increase, decrease, extend, shorten, add, remove, replace) and a `change_category` (commercial expansion, price change, relief to the buyer, relief to the supplier, administrative) |
| #8 | Extraction status `referenced` with `referenced_document_type` (order, SOW, quality agreement, schedule, other) |
| #9 | Industry comes from triage; nothing new |

## How answers show in the term sheet app

What appears depends on what each pass finds. Rules that hold everywhere:
- Numbers come only from extraction, always with n and links to the contracts.
- Savant's text is labelled "Pattern read across N contracts by Savant".
- Each insight carries its evidence tier.
- Leads, null results and patterns that weren't borne out appear on the Method page, not on term sheets.

### Where things go

- **Term sheet (per term):** the term's distribution as before, plus small badges and chips driven by the passes:
  - durability and direction (#6);
  - "depends on who drafted" (#2);
  - "usually paired with" (#1);
  - "differs by industry" (#9);
  - "often set outside the contract" (#8).
- **Insights page:** one card per research question, with the finding, its tier, the measured numbers, examples, and what Savant looked for and didn't find.
- **Starting a new supplier preset:** a term-sheet template that brings #3, #4 and #5 to the top as a checklist of what to ask for.
- **Relationship timeline:** for a multi-document relationship, the base agreement and each amendment, with what changed (#6, #7).

### Answer shape → representation

| Pass | If the answer is... | ...the app shows |
|---|---|---|
| 1 Trade-offs | A strong association, measured | A "Usually paired with" chip on both terms: "With exclusivity, 62% have a minimum commitment vs 21% without (n=…)". Also a negotiation note on the Insights card |
| | Holds only in one segment | The chip appears only when that filter is active (for example pharma manufacturing) |
| | Observed but not measurable (for example "suppliers trade lower price for a longer term") | The Insights card only, with examples; no chip |
| | No consistent trade-off | The Insights card lists it under "Looked for, not found" |
| 2 One-sidedness | A term shifts by filer role | A "Depends on who drafted" badge. The distribution can be split by buyer- or supplier-filed, and a short note warns that this term's "market" leans to the filer. Also feeds the limits page |
| | No shift | No badge; the limits page notes that drafting bias wasn't detected for these terms |
| | Mutual vs one-way breakdown | A stacked bar for each right: mutual, buyer only, supplier only |
| 3 New supplier | Onboarding terms are common | The preset leads with them, with prevalence and typical values (for example a median pilot of 90 days) |
| | Rare in contracts but referenced elsewhere | Shown as "usually set in the SOW or quality agreement", linked to #8. Not shown as "rare", which would mislead |
| 4 Supply risk | Protections vary by industry or type | A checklist on the preset: each protection with how often principals get it, filtered by segment, so the user sees what is realistic to ask for |
| | They cluster (for example supply assurance comes with exclusivity) | A "Usually paired with" chip, same as #1 |
| 5 Cost of leaving | A typical exit package exists | An exit-profile panel: notice, fee, buyback, transition help, each with its distribution, plus Savant's one-paragraph description of the typical package. No composite lock-in score; it would hide its assumptions |
| | Exit terms differ by type or term length | The panel follows the active filters |
| 6 Renegotiation | Terms change often, in a consistent direction | Durability flag plus a direction arrow on the term (for example "price changed in 31% of amendments, mostly up"), and median time to first amendment. The timeline view shows real examples |
| | Little change | "Durable" flag, with n |
| | Too few relationships | "Not enough evidence", with n. Never a guess |
| 7 Strain | Opening terms predict later relief | An early-warning note on the Insights card and the term ("relationships that later cut minimums often started with…"). Shown only if measured, with a clear caveat: filed amendments are a biased view of strain |
| | Weak evidence | Method page only |
| 8 Where terms live | A term is often referenced or redacted | An "Often set outside the contract" indicator on the term. Its n counts only contracts where the value is visible, and the share that is redacted or referenced is shown |
| 9 Industry | A term differs by industry | A "Differs by industry" badge that opens a small comparison by industry, with Savant's explanation of why |
| | No difference | Nothing; the industry filter still works |

**Generate page.** When it builds a term sheet for a described deal, it uses the same chips. Example: "You set exclusivity: comparable deals usually also include a minimum commitment." It only uses Measured findings.

## Cost, time, order

- **Savant:** 9 questions × 2 samples = 18 runs at about $0.32 each, about **$6**. Each run takes 11–15 minutes. They have to run one at a time, because the 5M concurrent-token limit only fits one ~3M request, so about **4 hours**. That can overlap with Claude extraction, which runs on a different provider.
- **Claude:** replication matching at about $1 per question, about **$9**. Extraction tests are computed locally, so they're free.
- **Order:**
  1. Finish the schema v1 draft (including the fields above), so the extraction estimate and the passes start from the same schema.
  2. Build the samples and prompts for #6/#7 and #1 first. Those have the strongest case for a long window.
  3. Run passes while extraction runs.
  4. Test against extraction as rows arrive.
- **Cut order if time runs short:**
  1. #8 (extraction already counts most of it);
  2. #9 (the industry filter covers most of it);
  3. drop to one sample for #3–#5, marking every finding as a Lead unless extraction measures it.

## Limits to state

- **Filed contracts only:** what companies chose or had to file, with redactions. Strain and renegotiation are seen only where amendments were filed.
- **Filer role is a heuristic.** It matches the filer's name to buyer and supplier, and 30% of base agreements are unclear.
- **One prompt per question, and Savant's reading may be wrong** (L1/L2 misattributed quotes). That is why every number comes from extraction and every quote is checked.
- **Association is not cause.** "Usually paired with" describes what co-occurs, not what was traded in negotiation, unless the contract says so.
