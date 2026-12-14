# Hand check of 50 extracted contracts

**Result: 174 of 196 values are right (88.8%). If the 5 unclear cases are left out, 174 of 191 are right (91.1%).** The extraction sits right at the 90% gate. It does not clear the gate by a comfortable margin.

## Method
- `random.Random(50).sample` picked 50 rows from `data/extract_verified.jsonl`.
- For each row I checked up to 6 kept values: at least 2 categorical or boolean, and at least 1 numeric where the row had one. I skipped document_type, parties_and_roles, effective_date and products_and_services_scope.
- I read each value against the contract text and the field definition in `schema/v1.json`.
- 5 of the 50 rows had no values at all, and several had only 1 to 3. That left 196 checks over 42 contracts, not about 300.
- The full per-value list is in `reports/hand-check-50.json`.

Verdicts: 174 correct, 15 wrong value, 1 wrong holder, 1 wrong status, 5 unclear.

| By value type | n | correct |
|---|---|---|
| categorical | 121 | 89% |
| boolean | 17 | 82% |
| currency_amount | 15 | 80% |
| duration | 18 | 94% |
| number | 18 | 94% |
| percentage | 5 | 100% |

By status: present 89% (n=172), redacted 83% (n=18), referenced 100% (n=6).

## Fields under 90% (fields with 3 or more checks)
These samples are small. With n=3, a single miss puts a field at 67%, so treat these as flags, not measurements.

| Field | correct / n | Recommendation |
|---|---|---|
| specifications_reference | 3/5 | Caveat. It says "in exhibit" when the exhibit is a product list or no location is given. |
| unit_price_or_rate | 7/9 | Caveat. It sometimes puts a redacted cap in this field, or marks a blank template as "redacted". |
| performance_site | 4/5 | Fix. 142 values across the dataset are addresses, not categories. Map them to single_named_site. |
| pricing_basis | 5/6 | Fix. Free-text values fall outside the allowed list. Normalise them to `other: ...`. |
| dispute_resolution | 3/4 | Keep. The one miss was "other" where escalation_then_courts fit. |
| breach_cure_period_days | 3/4 | Keep. The one case was unclear (repeated warning periods). |
| delivery_terms | 2/3 | Caveat. It took an Incoterm that applies to the buyer's own shipments. |
| audit_right | 2/3 | Caveat the holder. It picked the wrong party as auditor. |
| expense_reimbursement | 2/3 | Caveat. It read a cap on development work as an expense cap. |
| acceptance_testing, regulatory_responsibility, volume_commitment_type | 2/3 each | Keep. Each miss was an unclear case where the field fit the contract poorly. |

Fields checked only once or twice that were wrong: deemed_acceptance, invoice_dispute_mechanism, marketing_promotion_obligation, milestone_payments, equity_consideration, field_of_use and customer_supplied_materials. That is too few checks to judge them, but the misses match pattern 1 below.

Fields at 100%, each with 3 to 8 checks: currency, governing_law, payment_terms_days, term_end_trigger, ip_ownership, order_mechanism, renewal_mechanism, force_majeure, FM termination threshold, confidentiality, attorneys' fees, subcontracting, performance_standard, revenue share rate.

## Common error patterns
1. **The value comes from a nearby clause about something else (about 9 of 22 misses).** Examples: a $[***] cap on development work recorded as a unit price, as a pricing basis and as an expense cap; DAP terms for the buyer's empty cylinders recorded as the product delivery term; a redacted product list recorded as the specifications; minimum purchase targets recorded as a marketing obligation; monthly fees recorded as milestone payments; one service's commitment period recorded as the agreement term. The quote checks out against the text, but the field does not match it. The quote check cannot catch this kind of error.
2. **Values outside the allowed format (2 misses here, and common across the whole dataset).** These are free text in categorical fields (an address in performance_site, a made-up pricing_basis) and malformed booleans such as `.true`. Across all rows, 711 kept categorical values are outside the allowed list, and 836 of 13,760 kept booleans are not true/false (for example `''`, `>true`, `:true`, `.true`, `.`). A normalisation pass would fix most of these without calling the model again.
3. **Documents that are not contracts, or are not filled in (4 misses).** One row was a press release, and terms (equity consideration, field of use) were extracted from its marketing text. One was an unsigned blank template whose empty price was marked "redacted". Party roles were also inverted once: the supplier's audit right was recorded with buyer as the holder.

## Other notes
- In 212 of the 3,728 rows (5.7%), no values were extracted. That is a coverage gap, separate from accuracy.
- Redacted and referenced statuses are reliable. The only wrong status was a blank template.
- Number fields sometimes carry units ("12 months" in a days field, "30 days"). The meaning is right, but the format is inconsistent.

## Recommendation
- Before release, run the normalisation pass on booleans and categorical values, then re-score. Several misses here were format problems, so the fix would likely move strict accuracy above 90%.
- Show specifications_reference, unit_price_or_rate, delivery_terms and expense_reimbursement with a "check source" caveat.
- Hide or caveat fields extracted from rows that are press releases or templates.
- None of these fields has enough checks to justify dropping it from the app on this evidence alone.
