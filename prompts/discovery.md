You are helping build a public tool called "What's Market?", which shows how real, signed commercial contracts handle each deal term. Its main user is a principal developing a commercial relationship with a new supplier. The tool will extract the same set of fields from several thousand commercial supply-type contracts (supply, purchase, manufacturing, commercial services and distribution agreements filed with the SEC), then show, for each field, how often each value occurs.

Your job is discovery: read the contracts below and decide what the tool should track. You are not summarising individual contracts. You are designing the schema that will be applied to every contract later, based on what these contracts actually contain.

The contracts follow in <contract> tags. Each has an id (C001, C002, ...), a relationship id (contracts with the same relationship id are between the same parties, for example a base agreement and its amendments), the filing year, and the parties. Some text is redacted by the filer; redaction markers look like [***]. Treat redacted values as unknown, and note where a field is often redacted.

Produce the following, using only what you can see in these contracts:

1. **Transaction types.** The kinds of deal present, each with a one or two sentence definition that a reader could apply to a new contract, and up to three example contract ids.

2. **Fields, grouped into four term sheet sections:**
   - scope: what is bought and sold, exclusivity, territory, volumes and forecasts, specifications, and similar.
   - term_and_cancellation: duration, renewal, termination rights, notice periods, effects of termination, and similar.
   - unit_economics: pricing, price adjustment, minimums and take-or-pay, payment terms, rebates, currency, and similar.
   - strategic_rights_and_protections: warranties, liability caps, indemnities, IP, audit, most-favoured-customer, change of control, supply assurance, and similar.

   For each field give: a short snake_case name; a definition precise enough that two people reading the same contract would fill it in the same way; the value type; the allowed values (for categorical fields, the full list of categories you would use; for numeric fields, the unit, such as "days" or "% of annual fees"); the transaction types it applies to; how many of these contracts contain it (observed_in_count); how often its value is redacted (redaction); its durability (see below); and up to three examples, each with a contract id and a short verbatim quote (at most 40 words) from that contract that shows the term.

   Durability: how often this term is changed after the original deal is signed. Use the amendments, and the later agreements between the same parties (same relationship id), to judge it. Give amended_count, the number of amendments or later agreements here that change this term, and a rating: durable (rarely changed once agreed), sometimes_changed, often_changed, or not_enough_evidence (too few amendments or later agreements touch this area to say). A principal will use this to see which terms tend to hold and which get renegotiated as a relationship matures.

   Include a field only if at least one contract here contains it. Prefer fields that principal would use to judge whether a proposed deal is typical. Include rare terms if they matter commercially, and say they are rare through observed_in_count. Split a concept into two fields only if contracts treat the two parts differently.

3. **Filters.** Candidate filters for the tool, limited to things that can be read from a contract's own text (for example transaction type, industry of the goods or services, whether it is an amendment). No outside data. For each: name, definition, allowed values, and how to read it from a contract.

4. **Term sheet templates.** For each transaction type, the fields (by name) that belong on its term sheet, in order, by section.

5. **Terms that appear together.** Patterns where fields tend to occur together or where one term's value goes with another's (for example, longer terms with take-or-pay minimums). For each: the fields involved, the pattern in one sentence, how many contracts show it, and up to three example contract ids.

6. **Gaps and biases.** From that principal's point of view, what these contracts cannot show, or may show in a skewed way. Consider three levels:
   - sample: kinds of deals, parties, industries or relationship stages that seem missing or over-represented in this set of contracts, and whose side of the deal the documents tend to favour;
   - schema: terms that are usually redacted, left to other documents (orders, schedules, side letters, quality agreements), or too inconsistent to capture reliably;
   - user: ways a principal starting a new supplier relationship could be misled by treating these contracts as "market", given who files them and why.
   For each: the level, the issue in a short phrase, a one or two sentence explanation, and up to three example contract ids where they illustrate it.

7. **Notes.** Anything else the schema designer should know: terms that are hard to read consistently, where amendments typically change a base agreement, and where redaction limits what can be shown.

Rules:
- Use only these contracts. Do not add fields from general knowledge that no contract here contains.
- Every contract id you cite must be one of the ids below, and every quote must be copied exactly from that contract.
- Return a single JSON object that matches the required schema.
