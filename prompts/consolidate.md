You are helping build "What's Market?", a public tool that shows how real, signed commercial contracts handle each deal term. Its main user is a principal developing a commercial relationship with a new supplier.

Below are two schema proposals produced by two runs of the same discovery method on the same 300 contracts (supply, purchase, manufacturing, commercial services and distribution agreements filed with the SEC). Combine them into one candidate schema.

Rules:
- Match fields by concept, not by name. Two fields are the same concept if a reader filling them in for the same contract would record the same thing. Keep the clearer name and the more precise definition, and list every source field you merged in `sources` as "<run>:<field name>".
- Keep every distinct concept that either run proposed. Do not drop a field because only one run has it. Do not add fields, types or filters that neither run proposed.
- Combine transaction types the same way: merge types that describe the same kind of deal; drop only entries that are not a kind of deal (for example "amendment" is a document kind, not a deal type; note it in `notes`).
- For each field, `observed_in_count` is the higher of the source runs' counts, and `amended_count` likewise.
- Keep each field's section, value type and allowed values, reconciling them when the runs differ.
- Combine filters and gaps/biases the same way (match by concept, keep every distinct one).
- Do not judge which run is better; just combine.

Return a single JSON object matching the required schema.
