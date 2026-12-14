Below are {n_batches} partial discovery results. Each was produced by the same model, with the same instructions (repeated below for reference), from a different batch of contracts drawn from one sample. Together the batches cover the whole sample.

Merge them into one discovery result that follows the same instructions and the same JSON schema, as if one reader had produced it from the whole sample.

How to merge:
- Treat two fields as the same if they describe the same contract term, even if named or worded differently. Keep one name and the clearest definition, combine their allowed values into one consistent list, add their observed_in_count and amended_count values, set durability from the combined evidence, and keep up to three of the best examples.
- Keep a field that appears in only one batch.
- Do the same for transaction types, filters, templates and co-occurrence patterns.
- Do not add anything that is not in the batch results. Do not drop a field just because few batches report it.
- Keep contract ids and quotes exactly as they appear in the batch results.

Return a single JSON object that matches the required schema.

<original_instructions>
{discovery_prompt}
</original_instructions>

<batch_results>
{batch_results}
</batch_results>
