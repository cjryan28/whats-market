"""Phase 0: strip and index 2022-2026 contracts (no model calls).

Reads each contract, strips HTML in memory, and writes one row per contract
to data/corpus.db. Writes a short report to reports/phase0-report.md.

Usage: .venv/bin/python pipeline/phase0_prepare.py [--limit N]
"""
import argparse
import json
import statistics
import sys
import time
from collections import Counter, defaultdict
from multiprocessing import Pool

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from common import (CHARS_PER_TOKEN, ROOT, connect, count_redactions,  # noqa: E402
                    guess_title, in_scope_metadata, load_text)

META_COLS = [
    "year", "quarter", "cik", "accession", "company_name", "form_type",
    "date_filed", "contract_link", "exhibit", "exhibit_lead", "content_type",
    "label", "parties", "parties_raw", "image_count", "ocr_labeled", "amend",
    "restate", "joinder", "termination",
]

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS contracts (
  archive_name TEXT PRIMARY KEY,
  {", ".join(c + " TEXT" for c in META_COLS)},
  char_count INTEGER,
  est_tokens INTEGER,
  title TEXT,
  head_6000 TEXT,
  redaction_count INTEGER,
  redaction_legend INTEGER,
  error TEXT
);
"""


def process(row):
    name = row["archive_name"]
    try:
        text = load_text(name)
        red, legend = count_redactions(text)
        return dict(
            row, char_count=len(text), est_tokens=len(text) // CHARS_PER_TOKEN,
            title=guess_title(text), head_6000=text[:6000],
            redaction_count=red, redaction_legend=int(legend), error=None,
        )
    except Exception as e:  # keep going; record the failure
        return dict(row, char_count=0, est_tokens=0, title="", head_6000="",
                    redaction_count=0, redaction_legend=0, error=repr(e)[:500])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    con = connect()
    con.executescript(SCHEMA)
    done = {r[0] for r in con.execute("SELECT archive_name FROM contracts")}
    rows = [r for r in in_scope_metadata() if r["archive_name"] not in done]
    if args.limit:
        rows = rows[: args.limit]
    print(f"{len(done)} already indexed, {len(rows)} to process", flush=True)

    cols = ["archive_name"] + META_COLS + [
        "char_count", "est_tokens", "title", "head_6000",
        "redaction_count", "redaction_legend", "error"]
    sql = f"INSERT OR REPLACE INTO contracts ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})"
    t0 = time.time()
    with Pool() as pool:
        for i, rec in enumerate(pool.imap_unordered(process, rows, chunksize=16), 1):
            con.execute(sql, [rec.get(c) for c in cols])
            if i % 500 == 0:
                con.commit()
                print(f"  {i}/{len(rows)}  {time.time() - t0:.0f}s", flush=True)
    con.commit()
    write_report(con)


def write_report(con):
    rows = con.execute(
        "SELECT year, est_tokens, redaction_count, redaction_legend, amend, error, title "
        "FROM contracts").fetchall()
    by_year = defaultdict(list)
    for r in rows:
        by_year[r[0]].append(r)
    toks = [r[1] for r in rows if not r[5]]
    errors = [r for r in rows if r[5]]
    empty = [r for r in rows if not r[5] and r[1] < 250]
    red_any = sum(1 for r in rows if r[2] > 0)
    legend = sum(1 for r in rows if r[3])
    no_title = sum(1 for r in rows if not r[6])

    def pct(n, d):
        return f"{100 * n / d:.1f}%" if d else "n/a"

    q = statistics.quantiles(toks, n=20) if len(toks) > 20 else []
    lines = [
        "# Phase 0 report: prepared contracts, 2022-2026", "",
        f"Contracts indexed: **{len(rows):,}**. Errors: {len(errors)}. "
        f"Nearly empty (<250 est. tokens): {len(empty)}. No title found: {no_title}.", "",
        "Token estimates use 4 characters per token on stripped text.", "",
        "## Tokens", "",
        f"- Total: **{sum(toks):,}** est. tokens",
        f"- Mean {statistics.mean(toks):,.0f}, median {statistics.median(toks):,.0f}",
    ]
    if q:
        lines.append(f"- 5th pct {q[0]:,.0f}, 95th pct {q[18]:,.0f}, max {max(toks):,}")
    lines += ["", "| Year | Contracts | Est. tokens | Mean | Amendments | With redaction markers |",
              "| --- | --- | --- | --- | --- | --- |"]
    for y in sorted(by_year):
        rs = by_year[y]
        t = [r[1] for r in rs]
        lines.append(
            f"| {y} | {len(rs):,} | {sum(t):,} | {statistics.mean(t):,.0f} | "
            f"{sum(1 for r in rs if r[4] == 'true'):,} | {pct(sum(1 for r in rs if r[2] > 0), len(rs))} |")
    buckets = Counter()
    for r in rows:
        c = r[2]
        buckets["0" if c == 0 else "1-5" if c <= 5 else "6-25" if c <= 25 else "26+"] += 1
    lines += [
        "", "## Redactions", "",
        f"- Contracts with at least one marker (`[***]`, `[*]`, `***`, `[REDACTED]`): "
        f"**{red_any:,} ({pct(red_any, len(rows))})**",
        f"- Contracts carrying the SEC omission legend: {legend:,} ({pct(legend, len(rows))}). "
        "The legend itself is not counted as a marker.",
        "- Markers per contract: " + ", ".join(
            f"{k}: {buckets[k]:,}" for k in ["0", "1-5", "6-25", "26+"]),
    ]
    if errors:
        lines += ["", "## Errors", ""] + [f"- {e}" for e in Counter(r[5][:80] for r in errors).most_common(10)]
    out = ROOT / "reports" / "phase0-report.md"
    out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
