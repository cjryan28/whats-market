You are helping build a public tool called "What's Market?", which shows how real, signed commercial contracts handle each deal term. Its main user is a principal developing a commercial relationship with a new supplier: someone about to negotiate supply, manufacturing, services, distribution or licensing terms who wants to know what is typical and what to ask for.

The tool already extracts a fixed set of fields from every contract (listed below) and will count values across ~3,600 contracts. Your job is different and needs you to read many contracts at once: answer one research question by finding **patterns across these contracts** that a principal would use when negotiating. Do not summarise contracts one by one.

## The research question

{brief}

## The contracts

The contracts follow in <contract> tags. Each tag carries:
- `id` (C001, C002, ...): cite contracts only by these ids.
- `relationship`: documents with the same relationship id were filed by the same company with the same parties (for example a base agreement, its amendments and later agreements).
- `kind`: base_agreement, amendment, statement_of_work or other.
- `filed`: the SEC filing date (not always the signing date; use dates in the text when they matter).
- `type` and `industry`: from an earlier classification; may be imperfect.
- `filer_role`: whether the company that filed the contract is the buyer or the supplier, from a name-matching heuristic; "unclear" when it could not tell. The buyer is the party receiving goods, services or rights (customer, purchaser, distributor, licensee); the supplier is the party providing them.
- `parties`.

Some text is redacted by the filer (markers like [***]). Treat redacted values as unknown, and say so when redaction limits a finding.

## What to return

1. **findings**: the patterns you found, most useful to the principal first. Aim for 8 to 20. Each finding has:
   - `claim`: the pattern in one plain sentence, with rough proportions where you can count them ("about 2 in 3 of the supply agreements that grant exclusivity also set a minimum purchase commitment; few non-exclusive ones do").
   - `pattern_type`: trade_off (one term goes with another, as if exchanged), asymmetry (a right or burden sits with one side), direction_of_change (how terms move over time), sequence (what happens in what order), prevalence (how common something is in a segment), absence (something a principal might expect that is rarely there), variation_by_segment (differs by type, industry, filer role or stage).
   - `explanation`: why the pattern plausibly exists, from what the contracts themselves say or show. Say when it is your inference.
   - `fields`: the field names from the list below that the finding involves; add a short free-text term if no field fits.
   - `segment`: where it holds (for example "supply agreements in pharma", "all types"), or "all".
   - `supporting_contract_ids` and `counter_contract_ids`: the contracts that show the pattern and those that go against it (list them all, not just examples), with `supporting_count` and `counter_count`.
   - `quotes`: up to 3, each a verbatim excerpt of at most 40 words copied exactly from the cited contract. Copy character for character; do not paraphrase or join separate passages.
   - `testable_by_extraction` and `test`: whether the pattern can be checked by counting the extracted fields across all contracts, and if so the exact comparison ("share with minimum_volume_commitment present, among contracts with exclusivity = exclusive vs non_exclusive, supply agreements only"). Use the field names below.
   - `principal_takeaway`: one sentence on what the principal should do or ask for in light of this. Practical, not legal advice.
   - `caveats`: what could make this wrong (small numbers, redaction, the filer-role heuristic, only filed documents).
2. **null_results**: patterns you looked for and did not find, or found no consistent evidence for. These are as useful as findings: a principal should know when something commonly assumed is not borne out here.
3. **new_terms**: commercially important terms you saw that no field below covers, each with a definition and the contract ids.
4. **notes**: anything else, including limits of this sample.

## Rules

- Use only these contracts. Do not add patterns from general knowledge that these contracts do not show.
- Count; don't guess. If you cannot count something, say "several" or "a few" and explain in caveats.
- Every contract id you cite must be one of the ids below, and every quote must be copied exactly from the contract you cite it for.
- Report what you find even if it is "no pattern".

## Fields the tool extracts

{fields}
