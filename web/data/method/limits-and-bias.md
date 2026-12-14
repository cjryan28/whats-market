# What's missing and what's skewed: a point of view

Draft, 2026-12-11. Written for the landing page's usage disclaimer and the Method page. The sample-level numbers below come from the 3,634 in-scope contracts (cooperation agreements excluded). Schema-level points are provisional until the discovery runs finish; both Savant runs are also asked for their own view (section 6 of `prompts/discovery.md`), and their answers will be folded in. Final numbers come after extraction.

The user we have in mind: **a principal developing a commercial relationship with a new supplier.**

## 1. The sample: which contracts we can see

**Only deals that involve a public company.** Every contract here was filed with the SEC by a registrant, so at least one party is a public company (or about to become one). Supply deals between two private companies, which are most supply relationships, are absent.

**Only deals that were material to the filer.** Companies file contracts that matter to them: large, long-term, strategic or unusual ones. Routine buying on standard terms (purchase orders, click-through terms, catalogue pricing) almost never appears. The corpus leans toward bespoke deals, and toward small filers for whom a mid-sized contract is material, such as a small biotech's manufacturing agreement with its CDMO.

**Concentrated in a few industries.** Pharmaceuticals account for 19% of in-scope contracts, medical devices 7%, oil and gas 5% and software 3%. Many industries have only a handful of contracts.

**Some filers recur.** 1,221 companies filed the in-scope contracts. A few file many: one regional airline filed 79, mostly amendments to capacity purchase agreements. The top 10 filers account for 8%.

**Many contracts surface during M&A.** About 13% were filed with merger registration statements (S-4), where a target's material contracts are disclosed.

**Much of it is renegotiation.** 39% are amendments. Another 11% are later agreements between parties who already had an earlier agreement in the corpus. Only about half are the first agreement between those parties that the corpus shows. Even that overstates new relationships, because earlier agreements may never have been filed.

**Whose document it is.** Where the filer's role is clear, the filer is the buyer in 45% of contracts and the supplier in 26%. It is unclear in 29%. Disclosure tends to come from whichever side depends more on the deal, which is often the smaller party.

**Our own selection.** A model (Claude Haiku 5.5) triaged every contract against written scope rules, and Casey reviewed a sample. Financial services, related-party administration agreements, individual consultants, clinical study site agreements and interim management engagements are excluded. Cooperation agreements are included but kept separate, because most are activist-investor settlements rather than supply deals. Filing years run from 2022 to 2026, and 2026 is a partial year.

## 2. The schema: what the fields can and cannot capture

**The numbers that matter most are the most redacted.** 58% of in-scope contracts carry redaction markers, and 29% carry more than 25. SEC rules let filers omit competitively harmful details, and what they omit is mostly prices, volumes, minimums and rebates. Unit economics will therefore be the thinnest section exactly where a principal most wants a benchmark. We show no price benchmarks where the source is redacted.

**Many terms live in documents that weren't filed.** Master agreements point to purchase orders, statements of work, quality agreements, pricing schedules and side letters, and those are often not filed. A field can look absent when it was simply agreed elsewhere.

**The schema was discovered from a sample.** It was built from 300 contracts. A sample of that size reliably surfaces terms present in about 2% or more of contracts; rarer terms may be missing. The held-out test (30 random contracts the discovery runs never saw) measures how often a contract has terms the schema has no place for.

**Extraction makes errors.** Each field is read by a model with a supporting quote. Fields that score below 90% accuracy in a 50-row hand check are dropped or fixed.

**Text only, no outcomes.** We see what was signed, not whether it worked: no data on performance, disputes, renewals that didn't happen or deals that failed in negotiation.

**Durability is only as good as what got filed.** A term's durability flag comes from the amendments and later agreements in the corpus. Companies file amendments when they are material, so small tweaks are under-counted and big renegotiations over-counted. Relationships that ended quietly leave no trace.

**Industry is read from the text,** not taken from a standard classification. Two similar deals can land in differently named industries.

## 3. The user: how a principal could be misled

**"Market" here means what larger, often public, counterparties signed.** If your supplier is a major manufacturer and you are a growing private company, you may not have the leverage these filers had. A term that is common here is a reference point, not a promise of what you can get.

**Mature relationships are a different negotiation.** Amendments and later agreements reflect trust, volume history and switching costs that a new relationship doesn't have. For a first deal with a new supplier, first agreements are the relevant comparison. The app should make relationship stage a prominent filter and default to first agreements.

**Common is not the same as fair, or as right for you.** Terms trade off against each other: a long term with a take-or-pay minimum may be balanced by price protection elsewhere. Read terms alongside the ones they appear with, not one at a time.

**Small groups mislead.** Once filtered by industry and deal type, many terms rest on a few contracts. Every number shows its sample size; treat anything under about 20 contracts as anecdotal.

**We can't see what never got filed.** Deals that failed in negotiation, and terms a supplier refused, are not here.

**Not legal advice.** Governing law, regulation and enforceability vary, and nothing here substitutes for counsel.

## 4. Draft landing-page disclaimer

> **What this is, and isn't.** These figures come from about 3,600 commercial contracts that US public companies filed with the SEC from 2022 to 2026. That means bigger, more strategic deals, at least one public-company party, and heavy redaction of prices and volumes. Many are amendments to long-standing relationships. Use them as a reference point for a new supplier relationship, not as a promise of what you can negotiate. Every figure shows how many contracts it rests on and links to them. This is not legal advice.

## Open items
- Add schema-level gaps from the discovery runs, and compare the two runs' views in `discovery-comparison.md`.
- Replace sample-level estimates with post-extraction figures, including redaction rates per field.
- Recheck the filer-side split once extraction confirms buyer and supplier for every contract.
