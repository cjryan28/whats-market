# What's Market? — build plan and scope

Written 2026-12-11 for Claude Code. Owner: Casey Ryan.

## 1. What we are building

A public web app titled **"See what is market for material commercial contracts."** A user picks filters or describes a deal in plain language and sees how real, signed contracts handled each term, then gets a draft term sheet built from those contracts.

Design reference: https://headwatts.rmcentush.com/ (one input, one clear picture, sources and limits stated on the page). Borrow the patterns, not the code.

The audience we care most about is a procurement manager weighing a new supplier against an incumbent.

## 2. Scope and deadline

- **Contracts in scope:** all commercial supply-type contracts filed in the last five years (filing years 2022 through 2026). The metadata lists about 12,300 contracts in those years before triage.
- **Extraction covers every in-scope contract.** If time or cost makes that impossible, Casey decides how to downselect. Claude Code does not cut the set on its own.
- **Deadline: Monday 2026-12-14.** Casey to confirm the time of day. See the schedule in section 8.

## 3. Who does what

**Savant is called in Phase 2a and Phase 2b and nowhere else.** Phases 0, 1, 2c, 3, 4, and 5 use Claude only.

| Phase | Work | Model |
| --- | --- | --- |
| 0. Prepare | Strip and index the 2022 to 2026 contracts | None (code written by Claude Code) |
| 1. Select | Triage each contract, then sample 300 | **Claude** |
| 2a. Discover, long context | About 300 full contracts in one request | **SubQ Savant** |
| 2b. Discover, batches | The same contracts, 20 at a time, then merged | **SubQ Savant** |
| 2c. Compare | Compare the two schemas and write up the difference | **Claude** |
| 3. Extract | Apply the chosen schema to every in-scope contract | **Claude** |
| 4. App | Build and deploy; Generate reads the user's description | **Claude** |
| 5. Ship | README, demo, drafts of the post and form | **Claude** |

## 4. Contest requirements (Subquadratic ContextMaxxing)

1. Build with **SubQ Savant**, through the SubQ API, OpenCode, or Vercel.
2. Push the code to a **public repo**. The README must say how Savant was used.
3. Post on X with the repo link and a demo. Tag @subquadratic, add #BuiltWithSavant and #contest.
4. Fill in the entry form with the post and repo links. Both are required.

Judging (from a secondhand summary): use of long context, technical execution, practicality, originality. Savant's window is 4M tokens. Listed price: $0.10 per 1M input tokens, $0.50 per 1M output. The API is OpenAI-compatible; confirm model name and limits at docs.subq.ai before writing any client code.

The story for the README and demo: the same model doing the same discovery task two ways, one large window against many small ones, with an honest account of what differed and which result the app was built on.

## 5. Ground rules

- **Single source.** Everything in the database and every filter in the app comes from the Stanford Material Contracts Corpus: the contract text and the corpus's own `metadata.csv`. No outside data. No industry codes, market cap, or financials from elsewhere. An "industry" filter is allowed only if it is read from the contract text.
- **Every number shows its sample size.** A term backed by 9 contracts says so.
- **Every claim links to its contracts.** Use `contract_link` from the metadata.
- **Public repo hygiene.** No raw contract text and no API keys in the repo. Commit code, prompts, the schema, and derived rows only. Check the corpus's terms of use before publishing derived data.
- **Not legal advice.** Say so on the page.

## 6. Data on Casey's Mac

| Path | What it is |
| --- | --- |
| `~/Downloads/archive/documents/` | 83,152 contracts in 14,944 folders (by filer ID). 70,721 HTML, 12,427 plain text, 4 PDF. 11.5 GB. |
| `~/Downloads/archive/metadata.csv` | One row per contract: year, quarter, cik, accession, company_name, form_type, date_filed, contract_link, exhibit, content_type, label, parties, parties_raw, image_count, ocr_labeled, amend, restate, joinder, termination, archive_name |
| `~/Downloads/archive/documents-prepped/` | 16,381 contracts already stripped to plain text (about 20% of the corpus, all years). Same folder structure, `.txt`. |

Known facts: every row has `label = services`. Contracts per filing year: 2022: 2,769. 2023: 2,738. 2024: 2,685. 2025: 2,635. 2026: 1,446. Stripped text averages about 11,600 tokens per contract (at 4 characters per token), so about 300 contracts fill 3.5M tokens.

**The disk is nearly full** (about 1 GB free at last check). Do not write stripped copies of contracts. Strip in memory and store only derived data.

## 7. Pipeline

### Phase 0 — Prepare (Claude Code, no model)
For contracts with filing year 2022 through 2026 only: read each one, strip HTML in memory, and record contract ID (`archive_name`), metadata fields, character count, estimated tokens, the title and first 6,000 characters, and a redaction count (markers such as `[***]`, `[*]`, `***`, `[REDACTED]`).
**Done when:** one row per contract in a local database, and a short report on token totals and how common redactions are.

### Phase 1 — Select (Claude; no Savant calls in this phase)
1. **Triage with Claude.** Claude reads each contract's title, first 1,500 tokens, and metadata, one contract at a time, and returns strict JSON: transaction type (supply, purchase, manufacturing, services, license, distribution, other), what is being supplied, who is buyer and who is supplier, whether it is a commercial supply-type contract, the industry of the goods or services as read from the text, whether it is a base agreement or an amendment, and confidence. That is roughly 18M input tokens for about 12,300 contracts. Run 200 first; Casey checks 30 before the rest runs.
2. **Sample.** From the in-scope contracts, build one discovery sample of about 300 contracts under 3.5M tokens, plus a separate **held-out set of 30** that neither discovery run sees. Stratify by transaction type and industry, prefer low redaction, and keep each amendment with its base agreement. Use a fixed random seed and write a manifest for each.
**Done when:** every 2022 to 2026 contract has a triage row, both manifests exist, and Casey has approved the scope rules.

### Phase 2 — Discover, two ways, and compare

Both runs use **Savant**, the **same 300 contracts**, the **same discovery prompt** word for word, and the same model settings. The only thing that changes is how many contracts the model sees at once. The prompt asks for:
- the transaction types present, with definitions
- for each term sheet section (**scope; term and cancellation; unit economics; strategic rights and protections**), the fields worth tracking: name, definition, allowed values, and three example contract IDs with quotes
- candidate filters, limited to what can be read from a contract
- a term sheet template per transaction type
- which terms appear together

**2a. Long-context run (Savant).** One Savant request with all 300 contracts in full. Output: **Schema L**. Save the raw response, token counts, cost, and time taken.

**2b. Batch run (Savant).** Split the same 300 into 15 batches of 20, in the same order. Send each batch to Savant as its own request, then send the 15 outputs to Savant in a final merge request. Output: **Schema B**. Save every batch output, the merge prompt, token counts, cost, and time taken.

**Repeat each run once.** Model output varies from run to run, so run 2a twice and 2b twice. A difference between L and B counts only if it is larger than the difference between the two runs of the same kind.

**2c. Compare (Claude).** Write `discovery-comparison.md` covering:
1. **Material differences.** Fields, transaction types, filters, and template sections that appear in one schema and not the other, or are defined differently. Leave out differences that are only wording, and differences no larger than run-to-run variation.
2. **A test on the held-out 30.** Apply each schema to the 30 contracts neither run saw. For each schema report how many fields could be filled, how many contracts had terms the schema had no place for, and how many fields were ambiguous to apply. Label the schemas A and B and hide which is which until scoring is done.
3. **A suggested explanation** for how the longer window produced a different result, tied to specific differences (for example, a pattern that only shows across many contracts, or an amendment read next to its base agreement).
4. **Tradeoffs** between one large window and many small ones: cost, time, what each tends to miss, how each handles rare terms and cross-contract patterns, and how easy each is to audit.
5. **A recommendation:** which schema is more useful, and when the other would be the better choice.

State these limits in the report: one sample of 300, two runs of each kind, one prompt, and one batch size. The batch run also depends on its merge step, so a weak merge can look like a weak batch result.

**Done when:** Casey has read the comparison and chosen the schema to build on (L, B, or a merge). That choice is **schema v1**.

### Phase 3 — Extract (Claude)
Apply schema v1 to **every in-scope contract**, one contract at a time, using Claude. Each row is strict JSON with a supporting quote per field, validated against the schema. Derive **relationship stage** (first agreement between the two parties in the corpus, later agreement, or amendment).

- **Before starting, give Casey the estimated token count, cost, and running time.** If it will not fit the deadline or the budget, stop and ask him how to downselect. Do not choose a subset yourself.
- **Order: newest first**, so a partial run is still the most recent contracts.
- **Run in parallel and make it resumable.** Skip contracts already extracted.

**Done when:** 50 randomly chosen rows have been checked by hand and at least 90% of fields are right; fields below that are dropped or fixed.

### Phase 4 — App (Claude)
- **Explore.** Filters come from schema v1 only (transaction type, industry from text, year, relationship stage, and so on). Each term shows as a distribution with its sample size, and lists the contracts behind it. No model call.
- **Generate.** The user describes a deal in plain language. Claude turns it into filter values, the app pulls the comparable contracts from the database, starts from the template for that type, sets each term to what is typical in that set, and cites the contracts.
- **Method.** How it was built, what Savant did and what Claude did, the discovery comparison and its findings, coverage, sample sizes, and limits.

Build the app against the first few hundred extracted rows; do not wait for extraction to finish. Default stack unless there is a reason to change: Python for the pipeline, SQLite locally, derived data exported for the app, Next.js deployed on Vercel, API keys held server-side.
**Done when:** deployed at a public URL and working on a phone.

### Phase 5 — Ship (Claude)
README (what it is; how Savant was used, with token counts; the long-context run against the batch run and what it showed; what Claude did; coverage and limits). A 60 to 90 second demo recording. Draft X post and entry form answers for Casey to send himself.

## 8. Schedule

| Day | Work | Casey's checkpoint |
| --- | --- | --- |
| Fri Dec 11 | Phase 0. Phase 1 triage and sampling. Phase 2a and 2b runs. | Check 30 triage results. Approve scope rules. |
| Sat Dec 12 | Phase 2c comparison. Extraction starts, newest first. App built against early rows. | Choose schema v1, first thing. Downselect for extraction if the estimate calls for it. |
| Sun Dec 13 | Extraction continues. Hand-check of 50 rows. Deploy. README and demo recording. | Review the live app. |
| Mon Dec 14 | Buffer. X post and entry form. | Send the post and the form. |

If anything slips, cut in this order: the repeat discovery runs, then the Generate page's polish. For extraction coverage, ask Casey. Do not cut the long-context run, the batch run, or the comparison.

## 9. Out of scope for this build
Outside data of any kind. Contracts filed before 2022. User accounts. Anything from the Customer Backed deal flow. Price benchmarks where the source contracts are redacted. Savant calls outside Phases 2a and 2b.

## 10. Open decisions for Casey
1. **The model behind Generate on the live site.** It needs a model at request time; the default here is Claude through an Anthropic API key on the server.
2. **Corpus terms of use:** confirm derived data and links can be published.
3. **Deadline time of day** on Dec 14, and the track to enter (document intelligence is the natural fit).
