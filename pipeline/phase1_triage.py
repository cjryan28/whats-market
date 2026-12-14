"""Phase 1, step 1: triage each 2022-2026 contract with Claude (Message Batches).

Input per contract: metadata, title, and first ~1,500 tokens (head_6000 from Phase 0).
Output: one strict-JSON row per contract in the `triage` table.

Usage:
  .venv/bin/python pipeline/phase1_triage.py submit --pilot 200   # random pilot (seed 42)
  .venv/bin/python pipeline/phase1_triage.py submit --all         # everything not yet triaged
  .venv/bin/python pipeline/phase1_triage.py collect              # wait for open batches, store results
  .venv/bin/python pipeline/phase1_triage.py review --n 30        # write reports/triage-review.md
  .venv/bin/python pipeline/phase1_triage.py stats
"""
import argparse
import json
import random
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import ROOT, connect  # noqa: E402

import anthropic  # noqa: E402
from anthropic.types.message_create_params import MessageCreateParamsNonStreaming  # noqa: E402
from anthropic.types.messages.batch_create_params import Request  # noqa: E402

MODEL = "claude-haiku-5-5"
SEED = 42
PROMPT = (ROOT / "prompts" / "triage.md").read_text()

# Scope rule set by Casey: cooperation agreements are in scope. Applied in code, not by the
# model, because the model kept stretching "cooperation" to collaborations and alliances.
# Matches "Cooperation Agreement" in the title or the opening text (catches amendments).
COOP_RE = __import__("re").compile(r"\bcooperation\s+agreement\b", __import__("re").I)


def is_cooperation(title, head):
    return bool(COOP_RE.search(title or "") or COOP_RE.search((head or "")[:2000]))

SCHEMA = {
    "type": "object",
    "properties": {
        "transaction_type": {"type": "string", "enum": [
            "supply", "purchase", "manufacturing", "services", "license", "distribution", "other"]},
        "supplied_item": {"type": "string"},
        "buyer": {"type": "string"},
        "supplier": {"type": "string"},
        "is_commercial_supply": {"type": "boolean"},
        "industry": {"type": "string"},
        "document_kind": {"type": "string", "enum": [
            "base_agreement", "amendment", "statement_of_work", "other"]},
        "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
        "reason": {"type": "string"},
    },
    "required": ["transaction_type", "supplied_item", "buyer", "supplier", "is_commercial_supply",
                 "industry", "document_kind", "confidence", "reason"],
    "additionalProperties": False,
}

DDL = """
CREATE TABLE IF NOT EXISTS triage (
  archive_name TEXT PRIMARY KEY,
  transaction_type TEXT, supplied_item TEXT, buyer TEXT, supplier TEXT,
  is_commercial_supply INTEGER, industry TEXT, document_kind TEXT,
  confidence TEXT, reason TEXT,
  model TEXT, batch_id TEXT, input_tokens INTEGER, output_tokens INTEGER, raw TEXT
);
CREATE TABLE IF NOT EXISTS batches (
  batch_id TEXT PRIMARY KEY, phase TEXT, submitted_at TEXT, n INTEGER,
  status TEXT, id_map TEXT
);
"""


def user_message(r):
    meta = {k: r[k] for k in ("company_name", "form_type", "date_filed", "exhibit", "parties",
                              "amend", "restate", "joinder", "termination")}
    return (f"Metadata: {json.dumps(meta)}\n\nTitle (heuristic): {r['title']}\n\n"
            f"Opening text:\n<contract>\n{r['head_6000']}\n</contract>")


def build_request(custom_id, r):
    return Request(custom_id=custom_id, params=MessageCreateParamsNonStreaming(
        model=MODEL,
        max_tokens=2048,  # thinking counts toward max_tokens on Haiku 5.5
        output_config={"effort": "low",
                       "format": {"type": "json_schema", "schema": SCHEMA}},
        system=PROMPT,
        messages=[{"role": "user", "content": user_message(r)}],
    ))


def submit(con, client, pilot, everything):
    con.row_factory = __import__("sqlite3").Row
    done = {x[0] for x in con.execute("SELECT archive_name FROM triage")}
    pending = set()
    for (m,) in con.execute("SELECT id_map FROM batches WHERE phase='triage' AND status!='collected'"):
        pending.update(json.loads(m).values())
    rows = [r for r in con.execute("SELECT * FROM contracts ORDER BY archive_name")
            if r["archive_name"] not in done and r["archive_name"] not in pending]
    if pilot:
        rows = random.Random(SEED).sample(rows, min(pilot, len(rows)))
    elif not everything:
        sys.exit("pass --pilot N or --all")
    print(f"Submitting {len(rows)} contracts")
    for start in range(0, len(rows), 10000):
        chunk = rows[start:start + 10000]
        id_map = {f"t{start + i}": r["archive_name"] for i, r in enumerate(chunk)}
        reqs = [build_request(cid, r) for cid, r in zip(id_map, chunk)]
        b = client.messages.batches.create(requests=reqs)
        con.execute("INSERT INTO batches VALUES (?,?,?,?,?,?)",
                    (b.id, "triage", time.strftime("%Y-%m-%dT%H:%M:%S"), len(chunk),
                     b.processing_status, json.dumps(id_map)))
        con.commit()
        print(f"  batch {b.id}: {len(chunk)} requests")


def collect(con, client, wait):
    open_batches = con.execute(
        "SELECT batch_id, id_map FROM batches WHERE phase='triage' AND status!='collected'").fetchall()
    for batch_id, id_map in open_batches:
        id_map = json.loads(id_map)
        while True:
            b = client.messages.batches.retrieve(batch_id)
            if b.processing_status == "ended" or not wait:
                break
            c = b.request_counts
            print(f"  {batch_id}: processing {c.processing}, done {c.succeeded}, errors {c.errored}", flush=True)
            time.sleep(60)
        if b.processing_status != "ended":
            print(f"  {batch_id}: {b.processing_status}")
            continue
        ok = bad = 0
        for res in client.messages.batches.results(batch_id):
            name = id_map[res.custom_id]
            if res.result.type != "succeeded":
                bad += 1
                print(f"  {name}: {res.result.type}")
                continue
            msg = res.result.message
            text = next((blk.text for blk in msg.content if blk.type == "text"), "")
            try:
                d = json.loads(text)
            except json.JSONDecodeError:
                bad += 1
                print(f"  {name}: bad JSON (stop_reason={msg.stop_reason})")
                continue
            title, head = con.execute(
                "SELECT title, head_6000 FROM contracts WHERE archive_name=?", (name,)).fetchone()
            if is_cooperation(title, head):
                d["transaction_type"], d["is_commercial_supply"] = "cooperation", True
                d["reason"] = "Cooperation agreement (in scope by rule). Model: " + d["reason"]
            con.execute(
                "INSERT OR REPLACE INTO triage VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (name, d["transaction_type"], d["supplied_item"], d["buyer"], d["supplier"],
                 int(d["is_commercial_supply"]), d["industry"], d["document_kind"],
                 d["confidence"], d["reason"], MODEL, batch_id,
                 msg.usage.input_tokens, msg.usage.output_tokens, text))
            ok += 1
        con.execute("UPDATE batches SET status='collected' WHERE batch_id=?", (batch_id,))
        con.commit()
        print(f"  {batch_id}: stored {ok}, failed {bad} (failed ones are retried on the next submit)")


def review(con, n):
    rows = con.execute(
        "SELECT t.archive_name, c.contract_link, c.title, c.parties, t.transaction_type, "
        "t.is_commercial_supply, t.supplied_item, t.buyer, t.supplier, t.industry, "
        "t.document_kind, t.confidence, t.reason FROM triage t JOIN contracts c USING(archive_name) "
        "ORDER BY t.archive_name").fetchall()
    pick = random.Random(SEED).sample(rows, min(n, len(rows)))
    out = ["# Triage review: %d random contracts" % len(pick), "",
           "For each one, open the link and mark the verdict right or wrong. "
           "Note anything the scope rules (prompts/triage.md) got wrong.", ""]
    for i, r in enumerate(pick, 1):
        out += [f"## {i}. {r[2] or '(no title)'}", "",
                f"- Link: {r[1]}", f"- Parties (metadata): {r[3]}",
                f"- **In scope: {'YES' if r[5] else 'no'}** ({r[11]} confidence). {r[12]}",
                f"- Type: {r[4]}; kind: {r[10]}; industry: {r[9] or '-'}",
                f"- Supplied: {r[6] or '-'}; buyer: {r[7] or '-'}; supplier: {r[8] or '-'}",
                "- Your verdict: ", ""]
    p = ROOT / "reports" / "triage-review.md"
    p.write_text("\n".join(out))
    print(f"wrote {p}")


def stats(con):
    n = con.execute("SELECT COUNT(*) FROM triage").fetchone()[0]
    total = con.execute("SELECT COUNT(*) FROM contracts").fetchone()[0]
    print(f"triaged {n}/{total}")
    if not n:
        return
    q = lambda s: con.execute(s).fetchall()  # noqa: E731
    ins = q("SELECT COUNT(*), SUM(c.est_tokens) FROM triage t JOIN contracts c USING(archive_name) "
            "WHERE is_commercial_supply=1")[0]
    print(f"in scope: {ins[0]} ({100 * ins[0] / n:.0f}%), est. tokens {ins[1] or 0:,}")
    print("types:", Counter(dict(q("SELECT transaction_type, COUNT(*) FROM triage GROUP BY 1"))))
    print("in-scope types:", dict(q("SELECT transaction_type, COUNT(*) FROM triage WHERE is_commercial_supply=1 GROUP BY 1")))
    print("kinds (in scope):", dict(q("SELECT document_kind, COUNT(*) FROM triage WHERE is_commercial_supply=1 GROUP BY 1")))
    print("confidence:", dict(q("SELECT confidence, COUNT(*) FROM triage GROUP BY 1")))
    print("top industries:", q("SELECT industry, COUNT(*) FROM triage WHERE is_commercial_supply=1 GROUP BY 1 ORDER BY 2 DESC LIMIT 15"))
    tok = q("SELECT SUM(input_tokens), SUM(output_tokens) FROM triage")[0]
    # Haiku 5.5: $0.10 / $0.50 per 1M (prompts <100K); Batches 50% off
    print(f"tokens in {tok[0]:,} out {tok[1]:,}; est. cost ${(tok[0] * 0.10 + tok[1] * 0.50) / 1e6 * 0.5:.2f}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["submit", "collect", "review", "stats"])
    ap.add_argument("--pilot", type=int, default=0)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--no-wait", action="store_true")
    ap.add_argument("--n", type=int, default=30)
    a = ap.parse_args()
    con = connect()
    con.executescript(DDL)
    if a.cmd in ("submit", "collect"):
        client = anthropic.Anthropic()
        if a.cmd == "submit":
            submit(con, client, a.pilot, a.all)
        else:
            collect(con, client, not a.no_wait)
    elif a.cmd == "review":
        review(con, a.n)
    else:
        stats(con)


if __name__ == "__main__":
    main()
