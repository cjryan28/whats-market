You are helping build "What's Market?", a public tool that shows how real, signed commercial contracts handle each deal term. Its main user is a principal developing a commercial relationship with a new supplier. The schema you write will be used by Claude to extract every one of ~3,600 contracts (supply, purchase, manufacturing, commercial services, distribution and license agreements filed with the SEC, plus their amendments and statements of work). Counts on the site come from that extraction, so every field must be something an extractor can fill reliably from one document.

You get:
1. `<batch_schema>`: the candidate schema built from two batched discovery runs (164 fields). A blind test on 30 held-out contracts preferred it.
2. `<long_types>`: 13 transaction types from the long-context runs. Use these as schema v1's transaction types (you may tighten definitions; do not add or remove types unless two are plainly the same deal).
3. `<unused_fields>`: batch fields that were never used on the 30 held-out contracts.
4. `<missed_terms>`: terms a judge found in held-out contracts that neither schema had a field for.
5. `<required_additions>`: fields the research passes need. Every one must be in schema v1.

Build schema v1:
- **Merge duplicates.** Fields an extractor would fill with the same fact become one field. Examples: indemnification / supplier_indemnity / customer_indemnity become one field with a holder; minimum-commitment variants that record the same obligation; termination_payment_or_buyout vs termination fee. List every source field in `sources`.
- **Prune.** Drop an unused field when it is a niche variant of a kept field, or too rare to show a distribution (seen in 1–2 discovery contracts) and not in the required additions. Keep an unused field only if a principal would clearly look for it. Record each drop in `dropped` with a reason.
- **Patch gaps.** Add a field for a missed term when it recurs across contracts or a principal would clearly look for it (for example jury trial waiver, prevailing-party fees, title and risk of loss, best-efforts/promotion obligations, recall cost allocation, defect or rejection thresholds, price dispute resolution). Do not add one-off deal specifics. Record each in `added` with the missed terms it covers.
- **Economics ask for figures.** For price, minimums, fees, caps, interest, credits and similar, the definition tells the extractor to record the number, unit and basis (for example "$2.10 per unit", "12 months' fees", "1.5% per month"), not only a category. Use value_type currency_amount, percentage, number or duration where the value is a figure; keep a categorical companion only when the category is itself useful (for example liability_cap_basis).
- **Categorical fields:** allowed_values must be a short, closed, mutually exclusive list a reader can apply, and always end with "other". Booleans need no allowed values.
- **Holder.** Set `record_holder` true for rights or obligations that can sit with either party or both, so the extractor records who holds it (buyer, supplier, mutual). It must be true at least for: termination for convenience, consequential damages exclusion, indemnification, liability cap, audit right, assignment restriction, exclusivity, most favoured customer, non-compete/non-solicit, step-in. "Buyer" means the party receiving goods, services or rights (customer, purchaser, distributor, licensee); "supplier" the party providing them.
- **Definitions:** one or two plain sentences that say what to record and where it is usually found. No legal advice.
- **applies_to:** "all" or the transaction type names where the field normally appears.
- `insight_passes`: the research passes that use the field (from the required additions list, by number), else empty.
- `observed_in_count` and `amended_count`: carry over the highest source value; use 0 for new fields.
- Aim for roughly 110–135 fields in total. Keep the four sections.

Return a single JSON object matching the required schema.
