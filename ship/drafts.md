# Drafts for Casey to send

Links:
- Live site: https://whats-market-five.vercel.app
- Repo: https://github.com/cjryan28/whats-market

## X post (one post plus the demo video)

> What's "market" for a supply contract? I built a tool that shows how 3,500+ real, signed commercial contracts filed with the SEC handled each term. Describe your deal and get a draft term sheet where every term shows its sample size and links to its sources.
>
> SubQ Savant read 300 whole contracts in a single 4M-token request to decide what to measure. It then extracted every in-scope contract, ~105M tokens in total.
>
> https://whats-market-five.vercel.app
> Code: https://github.com/cjryan28/whats-market
>
> @subquadratic #BuiltWithSavant #contest

This runs over 280 characters, so it needs X Premium's long posts. A short version:

> How did 3,500 signed supply contracts handle each term? Describe your deal and get a term sheet built from them, every figure with its sample size and source.
>
> Savant read 300 contracts in one 4M-token window to decide what to measure.
>
> https://whats-market-five.vercel.app
> @subquadratic #BuiltWithSavant #contest

(About 270 characters; X counts each link as 23. Check the final count in the composer.)

## Entry form answers

**Project name:** What's Market?

**One-liner:** See what is market for material commercial contracts: how 3,500+ signed supply, manufacturing, services and licensing contracts handled each term, plus a draft term sheet for your deal built from the comparable contracts.

**Track:** Document intelligence

**How did you use Savant?**
Savant did all the reading:

1. **Discovery.** Savant read 300 whole contracts (~2.9M tokens) in one request to decide which terms to measure. We compared that against the same contracts read in 15 batches of 20.
   - The single window produced better deal types and believable counts of how common each term is.
   - The batches produced more precise fields and far fewer misattributed quotes.
   - Schema v1 combines the two.
2. **Insight passes.** Savant answered seven questions a principal asks about a new supplier, such as drafting bias, supply-risk protections and exit costs. Each question went to two independent ~3M-token samples.
3. **Extraction.** Savant applied the 134-field schema to all in-scope contracts, every value with a quote that we checked word for word (97% verified).

Total: about 105M input tokens across 880 requests.

**What did you learn?**
- **Long context is best at the whole-corpus view:** which terms matter and how common they are.
- **Batches are better at precise fields and at citing the right contract.**
- **Savant notices patterns across hundreds of documents well, but its counts are not reliable.** So we measured every finding against the extraction: 32 of 42 held up on 30 or more contracts, and 8 did not.

**Repo:** https://github.com/cjryan28/whats-market
**Demo:** https://whats-market-five.vercel.app
**Post:** (link after posting)

## Demo script (60–90 seconds, screen recording on a phone or narrow window)

1. **0:00** Landing page: "See what is market for material commercial contracts." Open the "Read before relying on this" notice briefly.
2. **0:10** Explore: set Deal type to Supply and manufacturing and Industry to Pharma and biotech. Point at "198 contracts match", one distribution and its n, then expand "See 6 contracts behind this" to show the quote and the SEC link.
3. **0:30** Generate: click the medical device example. Show "Read as…", the comparable set, and the term sheet rows with their typical value, % and n. Expand one row's example contracts.
4. **0:55** Findings: scroll past two Measured findings and one Not borne out.
5. **1:10** Method: show the long-context vs batch table. Close on "Savant read 300 contracts in one 4M-token request."
