# Drafts for Casey to send

Links:
- Live site: https://whats-market-five.vercel.app
- Repo: https://github.com/cjryan28/whats-market

## X post (one post plus the demo video)

> Review 'what's market' as you negotiate a new, material commercial agreement.
>
> Keep contracting simple. Standardize it where you can. Focus your negotiations on what really matters.
>
> Pick the kind of agreement and the industry, and get a term sheet drawn from 3,516 real agreements filed with the SEC. Every term shows how many agreements include it, and you can read the clauses behind it.
>
> SubQ Savant read 300 whole contracts in a single 4M-token request to decide what to measure, then read every contract: ~105M tokens in total.
>
> https://whats-market-five.vercel.app
> Code: https://github.com/cjryan28/whats-market
>
> @subquadratic #BuiltWithSavant #contest

This runs over 280 characters, so it needs X Premium's long posts. A short version:

> Review 'what's market' as you negotiate a supplier contract: a term sheet drawn from 3,516 real agreements filed with the SEC, with the clauses behind every number.
>
> Savant read 300 contracts in one 4M-token window to decide what to measure.
>
> https://whats-market-five.vercel.app
> @subquadratic #BuiltWithSavant #contest

(About 270 characters; X counts each link as 23. Check the final count in the composer.)

## Entry form answers

**Project name:** What's Market?

**One-liner:** Review 'what's market' as you negotiate a new, material commercial agreement: a term sheet drawn from 3,516 real supply, manufacturing, services and licensing agreements filed with the SEC, with the clauses behind every number.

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

## Demo script (60–90 seconds, screen recording at laptop width)

1. **0:00** Home page. Read the headline: "Review 'what's market' as you negotiate a new, material commercial agreement." Point at the term sheet on the right.
2. **0:10** On the sheet, set Agreement to Supply and manufacturing and Industry to Pharma and biotech. Draft turns dark; press it. The sheet redraws from 184 first agreements and the strokes slide to their new lengths.
3. **0:25** Point at one line, e.g. "Time to fix a breach · 30 days · 82%". The stroke length is the share of agreements that include the term.
4. **0:35** Click "Delivery terms". The clauses open with links to the filed contracts, plus the note to check the clauses yourself.
5. **0:50** Scroll to Insights and click through two or three cards.
6. **1:05** About page: scroll to "How we read them". Close on "Savant read 300 contracts in one 4M-token request."
7. **1:15** Show the footer: data from the Material Contracts Corpus (Stanford Law School), CC BY-NC-SA 4.0, not legal advice.

## Data credit to include where there's room

Data: Material Contracts Corpus, Stanford Law School (Adelson & Nyarko, 2025, arXiv:2504.02864), CC BY-NC-SA 4.0.
