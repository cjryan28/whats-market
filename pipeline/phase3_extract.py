"""Phase 3: extract schema v1 from every in-scope contract with Claude (Message Batches API).

- Every in-scope contract (triage is_commercial_supply = 1, cooperation included), newest first.
- Submitted in chunks so early rows arrive while the rest run; resumable (skips contracts that
  already have an output file).
- Output per contract: data/raw/extract/<archive_name>.json (values with short quotes, no full
  text). Calls logged to reports/claude-calls.jsonl.

Usage:
  .venv/bin/python pipeline/phase3_extract.py estimate
  .venv/bin/python pipeline/phase3_extract.py run --model claude-opus-5-5 [--limit 500] [--chunk 500]
  .venv/bin/python pipeline/phase3_extract.py status
"""
import argparse
import os
import json
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import anthropic

sys.path.insert(0, str(Path(__file__).parent))
from common import ROOT, connect, load_text  # noqa: E402

SCHEMA_V1 = ROOT / "schema" / "v1.json"
OUT = ROOT / "data" / "raw" / "extract"
STATE = ROOT / "data" / "raw" / "extract_batches.json"
LOG = ROOT / "reports" / "claude-calls.jsonl"
CLAUDE_PER_EST = 1.39            # Claude tokens per chars/4 estimate (measured in Phase 1)
SECTIONS = ["scope", "term_and_cancellation", "unit_economics", "strategic_rights_and_protections"]
# per 1M tokens, standard rates; batch is half
PRICES = {"claude-opus-5-5": (4.0, 20.0, 0.40, 5.0),
          "claude-sonnet-5-5": (2.0, 10.0, 0.10, 2.5),
          "claude-haiku-5-5": (0.10, 0.50, 0.01, 0.125)}
STR = {"type": "string"}
client = anthropic.Anthropic()


def obj(props):
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


def schema():
    return json.loads(SCHEMA_V1.read_text())


def render_schema(s):
    lines = ["Transaction types:"]
    lines += [f"- {t['name']}: {t['definition']}" for t in s["transaction_types"]]
    for sec in SECTIONS:
        lines.append(f"\nSection {sec}:")
        for f in s["fields"]:
            if f["section"] != sec:
                continue
            allowed = f"; allowed: {', '.join(f['allowed_values'])}" if f["allowed_values"] else ""
            holder = " [holder]" if f.get("record_holder") else ""
            lines.append(f"- {f['name']}{holder} ({f['value_type']}{allowed}): {f['definition']}")
    return "\n".join(lines)


def output_schema(s):
    names = [f["name"] for f in s["fields"]]
    return obj({
        "transaction_type": {"type": "string", "enum": [t["name"] for t in s["transaction_types"]] + ["none_fit"]},
        "values": {"type": "array", "items": obj({
            "field": {"type": "string", "enum": names},
            "status": {"type": "string", "enum": ["present", "redacted", "referenced"]},
            "value": STR,
            "holder": {"type": "string", "enum": ["buyer", "supplier", "mutual", "not_applicable"]},
            "referenced_document_type": {"type": "string", "enum": [
                "order", "statement_of_work", "quality_agreement", "schedule_or_exhibit",
                "other_agreement", "not_applicable"]},
            "quote": STR})},
        "changes": {"type": "array", "items": obj({
            "field": STR,
            "direction": {"type": "string", "enum": ["increase", "decrease", "extend", "shorten", "add",
                                                      "remove", "replace", "clarify"]},
            "change_category": {"type": "string", "enum": [
                "commercial_expansion", "price_change", "relief_to_buyer", "relief_to_supplier",
                "administrative"]},
            "before": STR, "after": STR, "quote": STR})},
    })


def system_prompt(s):
    text = (ROOT / "prompts" / "extract.md").read_text().replace("{schema}", render_schema(s))
    return [{"type": "text", "text": text, "cache_control": {"type": "ephemeral"}}]


def contracts():
    q = """SELECT c.archive_name, c.date_filed, c.est_tokens, t.document_kind
           FROM contracts c JOIN triage t USING(archive_name)
           WHERE t.is_commercial_supply = 1 AND c.est_tokens > 0
           ORDER BY c.date_filed DESC, c.archive_name"""
    return [dict(zip(["archive_name", "date_filed", "est_tokens", "document_kind"], r))
            for r in connect().execute(q)]


def out_path(archive_name):
    return OUT / (archive_name.replace("/", "__") + ".json")


def cost(model, u):
    pin, pout, pcr, pcw = PRICES[model]
    return 0.5 * (u.input_tokens * pin + u.output_tokens * pout + (u.cache_read_input_tokens or 0) * pcr
                  + (u.cache_creation_input_tokens or 0) * pcw) / 1e6


def log(label, model, u):
    with LOG.open("a") as f:
        f.write(json.dumps({"label": label, "model": model, "batch": True, "seconds": None,
                            "input": u.input_tokens, "output": u.output_tokens,
                            "cache_read": u.cache_read_input_tokens or 0,
                            "cache_write": u.cache_creation_input_tokens or 0,
                            "est_cost_usd": round(cost(model, u), 4)}) + "\n")


def estimate():
    s = schema()
    sys_tokens = len(system_prompt(s)[0]["text"]) / 4 * CLAUDE_PER_EST
    rows = contracts()
    n = len(rows)
    doc_tokens = sum(r["est_tokens"] for r in rows) * CLAUDE_PER_EST
    # output model from the 2c run (batch schema, effort medium): fit output ~ a + b * input
    calls = [json.loads(l) for l in LOG.open() if "2c-extract-batch" in l]
    xs = [c["input"] for c in calls]
    ys = [c["output"] for c in calls]
    mx, my = statistics.mean(xs), statistics.mean(ys)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
    a = my - b * mx
    amend_extra = 600  # change log on amendments
    out_tokens = sum(a + b * r["est_tokens"] * CLAUDE_PER_EST for r in rows) + amend_extra * sum(
        1 for r in rows if r["document_kind"] == "amendment")
    print(f"{n:,} contracts; documents ~{doc_tokens / 1e6:.1f}M Claude tokens; "
          f"system prompt ~{sys_tokens:,.0f} tokens (cached); output ~{out_tokens / 1e6:.1f}M "
          f"(fit from 2c: {a:,.0f} + {b:.3f} x input)")
    for m, (pin, pout, pcr, pcw) in PRICES.items():
        c = 0.5 * (doc_tokens * pin + out_tokens * pout + n * sys_tokens * pcr) / 1e6
        print(f"  {m}: ~${c:,.0f} at batch rates (input ${0.5 * doc_tokens * pin / 1e6:,.0f}, "
              f"output ${0.5 * out_tokens * pout / 1e6:,.0f}, cached schema ${0.5 * n * sys_tokens * pcr / 1e6:,.0f})")


def submit(model, rows, s, effort):
    system, fmt = system_prompt(s), {"type": "json_schema", "schema": output_schema(s)}
    reqs = []
    for i, r in enumerate(rows):
        text = load_text(r["archive_name"])
        reqs.append({"custom_id": f"r{i:05d}", "params": {
            "model": model, "max_tokens": 32000,
            "output_config": {"effort": effort, "format": fmt},
            "system": system,
            "messages": [{"role": "user", "content": f"<document kind=\"{r['document_kind']}\">\n{text}\n</document>"}]}})
    b = client.messages.batches.create(requests=reqs)
    return b.id, {f"r{i:05d}": r["archive_name"] for i, r in enumerate(rows)}


def collect(model, batch_id, id_map):
    stored, failed = 0, []
    for res in client.messages.batches.results(batch_id):
        name = id_map[res.custom_id]
        msg = res.result.message if res.result.type == "succeeded" else None
        if not msg or msg.stop_reason != "end_turn":
            failed.append(name)
            continue
        log("3-extract", model, msg.usage)
        text = next(b.text for b in msg.content if b.type == "text")
        data = json.loads(text)
        data["_meta"] = {"model": model, "batch_id": batch_id,
                         "input": msg.usage.input_tokens, "output": msg.usage.output_tokens}
        out_path(name).write_text(json.dumps(data, indent=1))
        stored += 1
    return stored, failed


def run(model, limit, chunk, effort, parallel):
    OUT.mkdir(parents=True, exist_ok=True)
    s = schema()
    state = json.loads(STATE.read_text()) if STATE.exists() else {"pending": []}
    pending_names = {n for p in state["pending"] for n in p["id_map"].values()}
    todo = [r for r in contracts() if not out_path(r["archive_name"]).exists()
            and r["archive_name"] not in pending_names]
    if limit:
        todo = todo[:limit]
    chunks = [todo[i:i + chunk] for i in range(0, len(todo), chunk)]

    def go(rows):
        bid, id_map = submit(model, rows, s, effort)
        state["pending"].append({"batch_id": bid, "model": model, "id_map": id_map})
        STATE.write_text(json.dumps(state))
        print(f"submitted {bid}: {len(rows)} contracts ({rows[0]['date_filed']} to {rows[-1]['date_filed']})", flush=True)

    with ThreadPoolExecutor(parallel) as ex:  # building requests reads text; submit in parallel
        list(ex.map(go, chunks))
    wait_all(state)


def wait_all(state):
    while state["pending"]:
        for p in list(state["pending"]):
            b = client.messages.batches.retrieve(p["batch_id"])
            if b.processing_status != "ended":
                continue
            stored, failed = collect(p["model"], p["batch_id"], p["id_map"])
            print(f"{p['batch_id']}: stored {stored}, failed {len(failed)} {failed[:5]}", flush=True)
            state["pending"].remove(p)
            STATE.write_text(json.dumps(state))
        if state["pending"]:
            done = len(list(OUT.glob("*.json")))
            print(f"{time.strftime('%H:%M')} {len(state['pending'])} batches pending; {done} extracted", flush=True)
            time.sleep(120)


def status():
    done = len(list(OUT.glob("*.json"))) if OUT.exists() else 0
    print(f"extracted {done} of {len(contracts())}")
    if STATE.exists():
        for p in json.loads(STATE.read_text())["pending"]:
            b = client.messages.batches.retrieve(p["batch_id"])
            print(p["batch_id"], b.processing_status, b.request_counts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["estimate", "run", "status", "wait"])
    ap.add_argument("--model", default="claude-opus-5-5", choices=list(PRICES))
    ap.add_argument("--limit", type=int)
    ap.add_argument("--chunk", type=int, default=500)
    ap.add_argument("--effort", default="medium")
    ap.add_argument("--parallel", type=int, default=2)
    a = ap.parse_args()
    if a.cmd == "estimate":
        estimate()
    elif a.cmd == "run":
        run(a.model, a.limit, a.chunk, a.effort, a.parallel)
    elif a.cmd == "wait":
        wait_all(json.loads(STATE.read_text()))
    else:
        status()




# ---------- Savant engine (Casey, 2026-12-12: use Savant while it is free) ----------

SAVANT_OUT = ROOT / "data" / "raw" / os.environ.get("SAVANT_OUT_DIR", "extract_savant")


def savant_one(r, s, effort):
    import savant
    from openai import APIStatusError, APIConnectionError
    path = SAVANT_OUT / (r["archive_name"].replace("/", "__") + ".json")
    if path.exists():
        return "skip"
    prompt = system_prompt(s)[0]["text"]
    content = (f"{prompt}\n\n<document kind=\"{r['document_kind']}\">\n{load_text(r['archive_name'])}\n</document>\n\n"
               "Return the JSON object for this document.")
    fmt = {"type": "json_schema", "json_schema": {"name": "extraction", "strict": True, "schema": output_schema(s)}}
    for attempt in range(4):
        try:
            resp, entry = savant.call(f"3-savant-{effort}-{r['archive_name'].replace('/', '__')}",
                                      [{"role": "user", "content": content}], reasoning_effort=effort,
                                      response_format=fmt, phase="3")
            if resp.choices[0].finish_reason != "stop":
                raise RuntimeError(f"finish_reason {resp.choices[0].finish_reason}")
            data = json.loads(resp.choices[0].message.content)
            data["_meta"] = {"engine": "savant", "model": entry["model"], "effort": effort,
                             "input": entry["prompt_tokens"], "output": entry["completion_tokens"],
                             "seconds": entry["seconds"]}
            path.write_text(json.dumps(data, indent=1))
            return "ok"
        except (APIStatusError, APIConnectionError, RuntimeError, json.JSONDecodeError) as e:
            if attempt == 3:
                return f"failed: {e!r}"[:200]
            time.sleep(20 * (2 ** attempt))


def savant_run(rows, effort, workers):
    SAVANT_OUT.mkdir(parents=True, exist_ok=True)
    s = schema()
    t0, done = time.time(), 0
    with ThreadPoolExecutor(workers) as ex:
        for r, res in zip(rows, ex.map(lambda r: savant_one(r, s, effort), rows)):
            done += 1
            if res not in ("ok", "skip"):
                print(f"{r['archive_name']}: {res}", flush=True)
            if done % 25 == 0:
                print(f"{time.strftime('%H:%M')} {done}/{len(rows)} ({time.time() - t0:.0f}s)", flush=True)
    print(f"finished {len(rows)} in {time.time() - t0:.0f}s", flush=True)


def savant_main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["pilot", "all"])
    ap.add_argument("--effort", default="high")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--pack", type=int, default=1)
    a = ap.parse_args(sys.argv[2:])
    if a.cmd == "pilot":
        held = json.loads((ROOT / "data" / "manifests" / "heldout.json").read_text())["contracts"]
        names = {h["archive_name"] for h in held}
        rows = [r for r in contracts() if r["archive_name"] in names]
    else:
        rows = contracts()[: a.limit] if a.limit else contracts()
    if a.pack > 1:
        savant_pack_run(rows, a.effort, a.workers, a.pack, SAVANT_OUT)
    else:
        savant_run(rows, a.effort, a.workers)


# ---------- Savant, several documents per request ----------

def packed_schema(s):
    inner = output_schema(s)
    props = {"document_id": STR, **inner["properties"]}
    return obj({"documents": {"type": "array", "items": obj(props)}})


def savant_pack(rows, s, effort, out_dir):
    import savant
    rows = [r for r in rows if not (out_dir / (r["archive_name"].replace("/", "__") + ".json")).exists()]
    if not rows:
        return "skip"
    prompt = system_prompt(s)[0]["text"]
    ids = {f"D{i:02d}": r for i, r in enumerate(rows, 1)}
    docs = "\n\n".join(f'<document id="{d}" kind="{r["document_kind"]}">\n{load_text(r["archive_name"])}\n</document>'
                       for d, r in ids.items())
    content = (f"{prompt}\n\nThere are {len(ids)} separate documents below, each in a <document> tag with an id. "
               "Extract each one on its own: every value and quote for a document must come from that document only. "
               f"Return one entry in `documents` per document id ({', '.join(ids)}).\n\n{docs}\n\n"
               "Return the JSON object now.")
    fmt = {"type": "json_schema", "json_schema": {"name": "extraction_pack", "strict": True, "schema": packed_schema(s)}}
    label = f"3-savantpack-{effort}-{rows[0]['archive_name'].replace('/', '__')}"
    for attempt in range(4):
        try:
            resp, entry = savant.call(label, [{"role": "user", "content": content}], reasoning_effort=effort,
                                      response_format=fmt, phase="3", extra_meta={"docs": len(ids)})
            if resp.choices[0].finish_reason != "stop":
                raise RuntimeError(f"finish_reason {resp.choices[0].finish_reason}")
            data = json.loads(resp.choices[0].message.content)
            got = 0
            for doc in data["documents"]:
                r = ids.get(doc.pop("document_id"))
                if not r:
                    continue
                doc["_meta"] = {"engine": "savant-pack", "model": entry["model"], "effort": effort,
                                "pack_size": len(ids), "pack_seconds": entry["seconds"],
                                "pack_output": entry["completion_tokens"]}
                (out_dir / (r["archive_name"].replace("/", "__") + ".json")).write_text(json.dumps(doc, indent=1))
                got += 1
            return f"ok {got}/{len(ids)} in {entry['seconds']}s"
        except Exception as e:  # noqa: BLE001
            if attempt == 3:
                return f"failed: {e!r}"[:200]
            time.sleep(20 * (2 ** attempt))


def savant_pack_run(rows, effort, workers, pack, out_dir):
    out_dir.mkdir(parents=True, exist_ok=True)
    s = schema()
    packs = [rows[i:i + pack] for i in range(0, len(rows), pack)]
    t0 = time.time()
    with ThreadPoolExecutor(workers) as ex:
        for i, res in enumerate(ex.map(lambda p: savant_pack(p, s, effort, out_dir), packs), 1):
            print(f"{time.strftime('%H:%M')} pack {i}/{len(packs)}: {res} ({time.time() - t0:.0f}s)", flush=True)
    print(f"finished {len(rows)} in {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "savant":
        savant_main()
    else:
        main()
