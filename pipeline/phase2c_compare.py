"""Phase 2c: compare long-context (L1+L2) and batch (B1+B2) discovery on the held-out 30, with Claude.

Steps (each resumable; outputs are skipped if they already exist):
  consolidate  one Claude call per method combines its two runs into one candidate schema
               -> discovery/compare/{long,batch}_schema.json
  extract      Batches API: every held-out contract x each candidate schema
               -> data/raw/compare/extract/{cand}_{H01}.json
  judge        Batches API: per contract, a blind A/B judgement (candidates shown as X/Y,
               order randomised with a fixed seed) -> data/raw/compare/judge/{H01}.json
  report       automated metrics + judge tallies -> discovery/compare/summary.json

Usage:
  .venv/bin/python pipeline/phase2c_compare.py all        # runs every step, waiting on batches
  .venv/bin/python pipeline/phase2c_compare.py report

Contract text is only ever in requests, never written to disk.
"""
import argparse
import json
import random
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import anthropic

sys.path.insert(0, str(Path(__file__).parent))
from common import ROOT, load_text  # noqa: E402

MODEL = "claude-opus-5-5"
SEED = 42
PRICE = {"in": 4.0, "out": 20.0, "cache_read": 0.40, "cache_write": 5.0}  # per 1M, standard
BATCH_DISCOUNT = 0.5
DISC = ROOT / "discovery"
CMP = DISC / "compare"
RAW = ROOT / "data" / "raw" / "compare"
HELDOUT = ROOT / "data" / "manifests" / "heldout.json"
METHODS = {"long": ["L1", "L2"], "batch": ["B1", "B2"]}
PROMPTS = ROOT / "prompts"

SECTIONS = ["scope", "term_and_cancellation", "unit_economics", "strategic_rights_and_protections"]
VALUE_TYPES = ["categorical", "boolean", "number", "currency_amount", "percentage",
               "duration", "date", "text"]


def obj(props, required=None):
    return {"type": "object", "properties": props,
            "required": required or list(props), "additionalProperties": False}


STR = {"type": "string"}
INT = {"type": "integer"}
STRS = {"type": "array", "items": STR}

CONSOLIDATED = obj({
    "transaction_types": {"type": "array", "items": obj({
        "name": STR, "definition": STR, "sources": STRS})},
    "fields": {"type": "array", "items": obj({
        "name": STR,
        "section": {"type": "string", "enum": SECTIONS},
        "definition": STR,
        "value_type": {"type": "string", "enum": VALUE_TYPES},
        "allowed_values": STRS,
        "applies_to": STRS,
        "observed_in_count": INT,
        "amended_count": INT,
        "sources": STRS})},
    "filters": {"type": "array", "items": obj({
        "name": STR, "definition": STR, "allowed_values": STRS, "how_to_read": STR})},
    "gaps_and_biases": {"type": "array", "items": obj({
        "level": {"type": "string", "enum": ["sample", "schema", "user"]},
        "issue": STR, "explanation": STR})},
    "notes": STR,
})

JUDGE_SIDE = obj({
    "errors": {"type": "array", "items": obj({"field": STR, "why": STR})},
    "missed_terms": {"type": "array", "items": obj({
        "term": STR, "cause": {"type": "string", "enum": ["no_field_in_schema", "extractor_skipped"]}})},
    "noise": {"type": "array", "items": obj({"field": STR, "why": STR})},
    "usefulness": INT,
})
JUDGE = obj({"X": JUDGE_SIDE, "Y": JUDGE_SIDE,
             "preference": {"type": "string", "enum": ["X", "Y", "tie"]}, "reason": STR})

client = anthropic.Anthropic()
LOG = ROOT / "reports" / "claude-calls.jsonl"


def cost(u, batch):
    c = (u.input_tokens * PRICE["in"] + u.output_tokens * PRICE["out"]
         + (u.cache_read_input_tokens or 0) * PRICE["cache_read"]
         + (u.cache_creation_input_tokens or 0) * PRICE["cache_write"]) / 1e6
    return c * (BATCH_DISCOUNT if batch else 1)


def log(label, u, batch, seconds=None):
    LOG.parent.mkdir(exist_ok=True)
    with LOG.open("a") as f:
        f.write(json.dumps({"label": label, "model": MODEL, "batch": batch, "seconds": seconds,
                            "input": u.input_tokens, "output": u.output_tokens,
                            "cache_read": u.cache_read_input_tokens or 0,
                            "cache_write": u.cache_creation_input_tokens or 0,
                            "est_cost_usd": round(cost(u, batch), 4)}) + "\n")


def text_of(msg):
    return next(b.text for b in msg.content if b.type == "text")


def heldout():
    rows = json.loads(HELDOUT.read_text())["contracts"]
    for i, r in enumerate(rows, 1):
        r["hid"] = f"H{i:02d}"
    return rows


# ---------- 1. consolidate ----------

def slim(run):
    s = json.loads((DISC / run / "schema.json").read_text())
    for f in s["fields"]:
        f.pop("examples", None)
    for t in s["transaction_types"]:
        t.pop("example_contract_ids", None)
    for g in s["gaps_and_biases"]:
        g.pop("example_contract_ids", None)
    return {k: s[k] for k in ("transaction_types", "fields", "filters", "gaps_and_biases", "notes")}


def consolidate_one(method):
    out = CMP / f"{method}_schema.json"
    if out.exists():
        return
    runs = METHODS[method]
    body = "\n\n".join(f'<proposal run="{r}">\n{json.dumps(slim(r), indent=1)}\n</proposal>' for r in runs)
    t0 = time.time()
    with client.messages.stream(
        model=MODEL, max_tokens=128000,
        output_config={"effort": "high", "format": {"type": "json_schema", "schema": CONSOLIDATED}},
        system=(PROMPTS / "consolidate.md").read_text(),
        messages=[{"role": "user", "content": body}],
    ) as stream:
        msg = stream.get_final_message()
    log(f"2c-consolidate-{method}", msg.usage, False, round(time.time() - t0, 1))
    if msg.stop_reason != "end_turn":
        raise RuntimeError(f"consolidate {method}: stop_reason {msg.stop_reason}")
    result = json.loads(text_of(msg))
    result["method"], result["runs"] = method, runs
    out.write_text(json.dumps(result, indent=1))
    print(f"  {method}: {len(result['transaction_types'])} types, {len(result['fields'])} fields, "
          f"{time.time() - t0:.0f}s, ${cost(msg.usage, False):.2f}")


def consolidate():
    CMP.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(2) as ex:
        list(ex.map(consolidate_one, METHODS))


def candidate(method):
    return json.loads((CMP / f"{method}_schema.json").read_text())


def render_schema(c):
    lines = ["Transaction types:"]
    lines += [f"- {t['name']}: {t['definition']}" for t in c["transaction_types"]]
    for sec in SECTIONS:
        lines.append(f"\nSection {sec}:")
        for f in c["fields"]:
            if f["section"] != sec:
                continue
            allowed = f"; allowed: {', '.join(f['allowed_values'])}" if f["allowed_values"] else ""
            lines.append(f"- {f['name']} ({f['value_type']}{allowed}): {f['definition']}")
    return "\n".join(lines)


def extract_schema(c):
    types = [t["name"] for t in c["transaction_types"]] + ["none_fit"]
    names = [f["name"] for f in c["fields"]]
    return obj({
        "transaction_type": {"type": "string", "enum": types},
        "values": {"type": "array", "items": obj({
            "field": {"type": "string", "enum": names},
            "status": {"type": "string", "enum": ["present", "redacted", "referenced"]},
            "value": STR, "quote": STR})},
    })


# ---------- batches helper ----------

def run_batch(kind, requests, store):
    """Submit requests (custom_id -> params), wait, store each result via store(custom_id, msg)."""
    state = RAW / f"{kind}_batch.json"
    if state.exists():
        batch_id = json.loads(state.read_text())["id"]
    else:
        b = client.messages.batches.create(
            requests=[{"custom_id": k, "params": p} for k, p in requests.items()])
        batch_id = b.id
        state.write_text(json.dumps({"id": batch_id, "n": len(requests)}))
        print(f"  {kind}: submitted {batch_id} ({len(requests)} requests)")
    while True:
        b = client.messages.batches.retrieve(batch_id)
        if b.processing_status == "ended":
            break
        c = b.request_counts
        print(f"  {kind}: processing {c.processing}, done {c.succeeded}, errored {c.errored}", flush=True)
        time.sleep(60)
    failed = []
    for res in client.messages.batches.results(batch_id):
        if res.result.type != "succeeded" or res.result.message.stop_reason != "end_turn":
            failed.append(res.custom_id)
            continue
        log(f"2c-{kind}-{res.custom_id}", res.result.message.usage, True)
        store(res.custom_id, res.result.message)
    state.unlink()  # a rerun resubmits only what is still missing
    print(f"  {kind}: stored {len(requests) - len(failed)}, failed {failed}")
    return failed


# ---------- 2. extract ----------

def extract():
    d = RAW / "extract"
    d.mkdir(parents=True, exist_ok=True)
    rows = heldout()
    texts = {r["hid"]: load_text(r["archive_name"]) for r in rows}
    reqs = {}
    for m in METHODS:
        c = candidate(m)
        system = [{"type": "text", "cache_control": {"type": "ephemeral"},
                   "text": (PROMPTS / "extract_compare.md").read_text().replace("{schema}", render_schema(c))}]
        fmt = {"type": "json_schema", "schema": extract_schema(c)}
        for r in rows:
            cid = f"{m}_{r['hid']}"
            if (d / f"{cid}.json").exists():
                continue
            reqs[cid] = {"model": MODEL, "max_tokens": 32000,
                         "output_config": {"effort": "medium", "format": fmt},
                         "system": system,
                         "messages": [{"role": "user", "content": f"<contract>\n{texts[r['hid']]}\n</contract>"}]}
    if reqs:
        run_batch("extract", reqs, lambda k, msg: (d / f"{k}.json").write_text(text_of(msg)))


# ---------- 3. judge ----------

def render_extraction(c, ex):
    defs = {f["name"]: f["definition"] for f in c["fields"]}
    lines = [f"transaction_type: {ex['transaction_type']}"]
    for v in ex["values"]:
        val = v["value"] if v["status"] == "present" else f"({v['status']})"
        lines.append(f"- {v['field']} [{defs.get(v['field'], '')}] = {val}\n  quote: \"{v['quote']}\"")
    return "\n".join(lines)


def judge_order(hid):
    """Blind order: which method is shown as X. Fixed by seed, not by method name."""
    return "long" if random.Random(f"{SEED}-{hid}").random() < 0.5 else "batch"


def judge():
    d = RAW / "judge"
    d.mkdir(parents=True, exist_ok=True)
    rows = heldout()
    cands = {m: candidate(m) for m in METHODS}
    system = (PROMPTS / "judge.md").read_text()
    reqs = {}
    for r in rows:
        hid = r["hid"]
        if (d / f"{hid}.json").exists():
            continue
        x = judge_order(hid)
        y = "batch" if x == "long" else "long"
        ex = {m: json.loads((RAW / "extract" / f"{m}_{hid}.json").read_text()) for m in METHODS}
        content = (f"<contract>\n{load_text(r['archive_name'])}\n</contract>\n\n"
                   f"<extraction id=\"X\">\n{render_extraction(cands[x], ex[x])}\n</extraction>\n\n"
                   f"<extraction id=\"Y\">\n{render_extraction(cands[y], ex[y])}\n</extraction>")
        reqs[hid] = {"model": MODEL, "max_tokens": 32000,
                     "output_config": {"effort": "high", "format": {"type": "json_schema", "schema": JUDGE}},
                     "system": system, "messages": [{"role": "user", "content": content}]}
    if reqs:
        run_batch("judge", reqs, lambda k, msg: (d / f"{k}.json").write_text(text_of(msg)))


# ---------- 4. report ----------

def norm(s):
    s = s.replace("“", '"').replace("”", '"').replace("’", "'").replace("‘", "'")
    return re.sub(r"\s+", " ", s).strip().lower()


def report():
    rows = heldout()
    texts = {r["hid"]: norm(load_text(r["archive_name"])) for r in rows}
    out = {"model": MODEL, "n_contracts": len(rows), "methods": {}}
    for m in METHODS:
        c = candidate(m)
        used, stat = set(), {"present": 0, "redacted": 0, "referenced": 0}
        quotes = ok = none_fit = 0
        per_contract = []
        for r in rows:
            ex = json.loads((RAW / "extract" / f"{m}_{r['hid']}.json").read_text())
            none_fit += ex["transaction_type"] == "none_fit"
            per_contract.append(len(ex["values"]))
            for v in ex["values"]:
                used.add(v["field"])
                stat[v["status"]] += 1
                if v["quote"].strip():
                    quotes += 1
                    ok += norm(v["quote"]).strip(' ."') in texts[r["hid"]]
        out["methods"][m] = {
            "types": len(c["transaction_types"]), "fields": len(c["fields"]),
            "fields_by_section": {s: sum(f["section"] == s for f in c["fields"]) for s in SECTIONS},
            "fields_used_at_least_once": len(used),
            "fields_never_used": sorted({f["name"] for f in c["fields"]} - used),
            "values_per_contract_mean": round(sum(per_contract) / len(rows), 1),
            "status_counts": stat, "quotes": quotes, "quotes_verified": ok,
            "transaction_type_none_fit": none_fit,
            "judge": {"preferred": 0, "usefulness_sum": 0, "errors": 0,
                      "missed_no_field": 0, "missed_skipped": 0, "noise": 0},
        }
    ties = 0
    for r in rows:
        j = json.loads((RAW / "judge" / f"{r['hid']}.json").read_text())
        x = judge_order(r["hid"])
        side = {"X": x, "Y": "batch" if x == "long" else "long"}
        if j["preference"] == "tie":
            ties += 1
        else:
            out["methods"][side[j["preference"]]]["judge"]["preferred"] += 1
        for s, m in side.items():
            jm = out["methods"][m]["judge"]
            jm["usefulness_sum"] += j[s]["usefulness"]
            jm["errors"] += len(j[s]["errors"])
            jm["noise"] += len(j[s]["noise"])
            jm["missed_no_field"] += sum(t["cause"] == "no_field_in_schema" for t in j[s]["missed_terms"])
            jm["missed_skipped"] += sum(t["cause"] == "extractor_skipped" for t in j[s]["missed_terms"])
    for m in METHODS:
        jm = out["methods"][m]["judge"]
        jm["usefulness_mean"] = round(jm.pop("usefulness_sum") / len(rows), 2)
    out["judge_ties"] = ties
    calls = [json.loads(line) for line in LOG.read_text().splitlines() if '"2c-' in line]
    out["claude_cost_usd"] = round(sum(c["est_cost_usd"] for c in calls), 2)
    (CMP / "summary.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=["consolidate", "extract", "judge", "report", "all"])
    a = p.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    steps = {"consolidate": consolidate, "extract": extract, "judge": judge, "report": report}
    for name in (list(steps) if a.step == "all" else [a.step]):
        print(f"== {name}", flush=True)
        steps[name]()


if __name__ == "__main__":
    main()
