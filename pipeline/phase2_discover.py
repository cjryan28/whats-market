"""Phase 2a / 2b: schema discovery with SubQ Savant, two ways.

  2a (long):  one request with all 300 discovery contracts       -> discovery/L{run}/schema.json
  2b (batch): 15 requests of 20 contracts in manifest order, then
              one merge request over the 15 outputs               -> discovery/B{run}/schema.json

Both use prompts/discovery.md word for word, the same message layout, the same JSON schema
and the same model settings. Only the number of contracts per request differs.

Usage:
  .venv/bin/python pipeline/phase2_discover.py render            # dry run: sizes only, no calls
  .venv/bin/python pipeline/phase2_discover.py long  --run 1
  .venv/bin/python pipeline/phase2_discover.py batch --run 1
  .venv/bin/python pipeline/phase2_discover.py check --name L1   # verify ids and quotes

Outputs in discovery/ are derived data (schemas with short quotes) and are committed.
Requests contain contract text and are never written to disk.
"""
import argparse
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import ROOT, load_text  # noqa: E402

PROMPT = (ROOT / "prompts" / "discovery.md").read_text()
MERGE_PROMPT = (ROOT / "prompts" / "merge.md").read_text()
MANIFEST = ROOT / "data" / "manifests" / "discovery.json"
OUT = ROOT / "discovery"
BATCH_SIZE = 20
REASONING = "high"          # Savant default; same for every request in both runs
SAVANT_PER_EST = 0.927
CLOSING = "Now return the JSON object described in the instructions above, covering all the contracts."

SECTIONS = ["scope", "term_and_cancellation", "unit_economics", "strategic_rights_and_protections"]
VALUE_TYPES = ["categorical", "boolean", "number", "currency_amount", "percentage",
               "duration", "date", "text"]


def obj(props, required=None):
    return {"type": "object", "properties": props,
            "required": required or list(props), "additionalProperties": False}


STR = {"type": "string"}
INT = {"type": "integer"}
STRS = {"type": "array", "items": STR}
EXAMPLE = obj({"contract_id": STR, "quote": STR})
SCHEMA = obj({
    "transaction_types": {"type": "array", "items": obj({
        "name": STR, "definition": STR, "example_contract_ids": STRS})},
    "fields": {"type": "array", "items": obj({
        "name": STR,
        "section": {"type": "string", "enum": SECTIONS},
        "definition": STR,
        "value_type": {"type": "string", "enum": VALUE_TYPES},
        "allowed_values": STRS,
        "applies_to": STRS,
        "observed_in_count": INT,
        "redaction": {"type": "string", "enum": ["rarely", "sometimes", "often"]},
        "amended_count": INT,
        "durability": {"type": "string", "enum": [
            "durable", "sometimes_changed", "often_changed", "not_enough_evidence"]},
        "examples": {"type": "array", "items": EXAMPLE},
    })},
    "filters": {"type": "array", "items": obj({
        "name": STR, "definition": STR, "allowed_values": STRS, "how_to_read": STR})},
    "templates": {"type": "array", "items": obj({
        "transaction_type": STR,
        "sections": {"type": "array", "items": obj({
            "section": {"type": "string", "enum": SECTIONS}, "field_names": STRS})}})},
    "co_occurrence": {"type": "array", "items": obj({
        "field_names": STRS, "pattern": STR, "contract_count": INT, "example_contract_ids": STRS})},
    "gaps_and_biases": {"type": "array", "items": obj({
        "level": {"type": "string", "enum": ["sample", "schema", "user"]},
        "issue": STR, "explanation": STR, "example_contract_ids": STRS})},
    "notes": STR,
})
RESPONSE_FORMAT = {"type": "json_schema",
                   "json_schema": {"name": "discovery_result", "strict": True, "schema": SCHEMA}}


# ---------- inputs ----------

def manifest():
    rows = json.loads(MANIFEST.read_text())["contracts"]
    for i, r in enumerate(rows, 1):
        r["cid"] = f"C{i:03d}"
    return rows


_PARTIES = {}


def parties_of(archive_name):
    if not _PARTIES:
        from common import connect
        _PARTIES.update(dict(connect().execute("SELECT archive_name, parties FROM contracts")))
    try:
        return ", ".join(json.loads(_PARTIES.get(archive_name) or "[]"))
    except json.JSONDecodeError:
        return _PARTIES.get(archive_name) or ""


def contract_block(r, text):
    rel = f"R{r['group']}"
    return (f'<contract id="{r["cid"]}" relationship="{rel}" filed="{r["year"]}" '
            f'parties="{parties_of(r["archive_name"])}">\n{text}\n</contract>')


def build_message(rows, texts):
    body = "\n\n".join(contract_block(r, texts[r["archive_name"]]) for r in rows)
    return f"{PROMPT}\n\n<contracts>\n{body}\n</contracts>\n\n{CLOSING}"


def load_texts(rows):
    return {r["archive_name"]: load_text(r["archive_name"]) for r in rows}


def batches(rows):
    return [rows[i:i + BATCH_SIZE] for i in range(0, len(rows), BATCH_SIZE)]


# ---------- calls ----------

def parse(resp):
    msg = resp.choices[0].message
    if resp.choices[0].finish_reason != "stop" or not msg.content:
        raise RuntimeError(f"incomplete response: finish_reason={resp.choices[0].finish_reason}")
    return json.loads(msg.content)


def savant_call(label, content, phase, meta, retries=0):
    import savant
    from openai import APIStatusError, APIConnectionError
    for attempt in range(retries + 1):
        try:
            resp, entry = savant.call(label, [{"role": "user", "content": content}],
                                      reasoning_effort=REASONING, response_format=RESPONSE_FORMAT,
                                      phase=phase, extra_meta=meta)
            return parse(resp), entry
        except (APIStatusError, APIConnectionError) as e:
            code = getattr(e, "status_code", None)
            if attempt < retries and (code is None or code in (429, 500, 502, 503, 504, 529)):
                wait = 30 * (2 ** attempt)
                print(f"  {label}: {code or 'connection'} error, retrying in {wait}s", flush=True)
                time.sleep(wait)
                continue
            raise


def save(name, result, entries, extra=None):
    d = OUT / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "schema.json").write_text(json.dumps(result, indent=1))
    run = {"name": name, "calls": entries,
           "prompt_tokens": sum(e["prompt_tokens"] for e in entries),
           "completion_tokens": sum(e["completion_tokens"] for e in entries),
           "reasoning_tokens": sum(e.get("reasoning_tokens") or 0 for e in entries),
           "est_cost_usd": round(sum(e["est_cost_usd"] for e in entries), 4)}
    run.update(extra or {})
    (d / "run.json").write_text(json.dumps(run, indent=1))
    print(json.dumps({k: v for k, v in run.items() if k != "calls"}, indent=1))


def run_long(run):
    name = f"L{run}"
    rows = manifest()
    texts = load_texts(rows)
    content = build_message(rows, texts)
    print(f"{name}: 1 request, {len(rows)} contracts, ~{int(len(content) / 4 * SAVANT_PER_EST):,} Savant tokens", flush=True)
    t0 = time.time()
    result, entry = savant_call(f"{name}-long", content, "2a",
                                {"run": name, "contracts": len(rows)})
    save(name, result, [entry], {"wall_seconds": round(time.time() - t0, 1),
                                 "contract_ids": [r["cid"] for r in rows]})


def run_batch(run, workers=5):
    name = f"B{run}"
    rows = manifest()
    texts = load_texts(rows)
    parts = batches(rows)
    d = OUT / name
    d.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    def one(i_part):
        i, part = i_part
        path = d / f"batch_{i:02d}.json"
        if path.exists():  # resumable
            saved = json.loads(path.read_text())
            return saved["result"], saved["call"]
        result, entry = savant_call(f"{name}-batch{i:02d}", build_message(part, texts), "2b",
                                    {"run": name, "batch": i, "contracts": len(part)}, retries=3)
        path.write_text(json.dumps({"batch": i, "contract_ids": [r["cid"] for r in part],
                                    "call": entry, "result": result}, indent=1))
        print(f"  batch {i:02d}: {entry['prompt_tokens']:,} in, {entry['completion_tokens']:,} out, "
              f"{entry['seconds']}s", flush=True)
        return result, entry

    with ThreadPoolExecutor(max_workers=workers) as ex:
        outs = list(ex.map(one, enumerate(parts, 1)))
    batch_seconds = round(time.time() - t0, 1)

    batch_results = "\n\n".join(
        f'<batch n="{i}">\n{json.dumps(res, indent=1)}\n</batch>' for i, (res, _) in enumerate(outs, 1))
    merge_content = (MERGE_PROMPT.replace("{n_batches}", str(len(parts)))
                     .replace("{discovery_prompt}", PROMPT).replace("{batch_results}", batch_results))
    (d / "merge_prompt.txt").write_text(merge_content)  # batch outputs only; no contract text
    t1 = time.time()
    merged, m_entry = savant_call(f"{name}-merge", merge_content, "2b-merge",
                                  {"run": name, "batches": len(parts)}, retries=2)
    save(name, merged, [e for _, e in outs] + [m_entry],
         {"wall_seconds": round(time.time() - t0, 1), "batch_phase_seconds": batch_seconds,
          "merge_seconds": round(time.time() - t1, 1), "batch_size": BATCH_SIZE,
          "contract_ids": [r["cid"] for r in rows]})


# ---------- checks ----------

def norm(s):
    s = s.replace("“", '"').replace("”", '"').replace("’", "'").replace("‘", "'")
    return re.sub(r"\s+", " ", s).strip().lower()


def check(name):
    """Do cited ids exist, and are quotes verbatim in the cited contract?"""
    result = json.loads((OUT / name / "schema.json").read_text())
    rows = {r["cid"]: r for r in manifest()}
    texts = {}
    ok = bad_id = bad_quote = wrong_id = 0
    misses, all_texts = [], {}
    for f in result["fields"]:
        for ex in f["examples"]:
            r = rows.get(ex["contract_id"])
            if not r:
                bad_id += 1
                continue
            if r["archive_name"] not in texts:
                texts[r["archive_name"]] = norm(load_text(r["archive_name"]))
            q = norm(ex["quote"]).strip(" .\"'…")
            if q and (q in texts[r["archive_name"]] or all(
                    part.strip() in texts[r["archive_name"]] for part in q.split("...") if part.strip())):
                ok += 1
            else:
                bad_quote += 1
                # is it a real quote attributed to the wrong contract?
                if not all_texts:
                    all_texts.update({cid: norm(load_text(rr["archive_name"])) for cid, rr in rows.items()})
                probe = q[:80]
                elsewhere = [cid for cid, tx in all_texts.items() if probe and probe in tx]
                if elsewhere:
                    wrong_id += 1
                misses.append({"field": f["name"], "contract_id": ex["contract_id"],
                               "found_in": elsewhere[:3], "quote": ex["quote"][:120]})
    summary = {
        "name": name,
        "transaction_types": len(result["transaction_types"]),
        "fields": len(result["fields"]),
        "fields_by_section": {s: sum(1 for f in result["fields"] if f["section"] == s) for s in SECTIONS},
        "filters": len(result["filters"]),
        "templates": len(result["templates"]),
        "co_occurrence": len(result["co_occurrence"]),
        "gaps_and_biases": len(result.get("gaps_and_biases", [])),
        "examples_total": ok + bad_id + bad_quote,
        "examples_verified": ok, "examples_bad_id": bad_id,
        "examples_quote_in_other_contract": wrong_id,
        "examples_quote_not_found_anywhere": bad_quote - wrong_id,
        "fields_with_amended_count_gt0": sum(1 for f in result["fields"] if f.get("amended_count", 0) > 0),
    }
    (OUT / name / "check.json").write_text(json.dumps(summary | {"quote_misses": misses}, indent=1))
    print(json.dumps(summary, indent=1))


def render():
    rows = manifest()
    texts = load_texts(rows)
    full = build_message(rows, texts)
    sizes = [len(build_message(p, texts)) for p in batches(rows)]
    prompt_est = int(len(PROMPT) / 4 * SAVANT_PER_EST)
    print(f"discovery prompt: {len(PROMPT):,} chars (~{prompt_est:,} Savant tokens)")
    print(f"2a request: {len(full):,} chars, ~{int(len(full) / 4 * SAVANT_PER_EST):,} Savant tokens "
          f"(window 4,000,000; leaves ~{4_000_000 - int(len(full) / 4 * SAVANT_PER_EST):,} for reasoning and output)")
    print(f"2b: {len(sizes)} requests; ~{int(min(sizes) / 4 * SAVANT_PER_EST):,} to "
          f"~{int(max(sizes) / 4 * SAVANT_PER_EST):,} Savant tokens each; "
          f"total ~{int(sum(sizes) / 4 * SAVANT_PER_EST):,}")
    groups = {}
    for i, part in enumerate(batches(rows), 1):
        for r in part:
            groups.setdefault(r["group"], set()).add(i)
    split = [g for g, b in groups.items() if len(b) > 1]
    print(f"relationships split across batch boundaries: {len(split)} of "
          f"{sum(1 for g in groups if sum(1 for r in rows if r['group'] == g) > 1)} multi-contract relationships")
    print(f"schema: {len(json.dumps(SCHEMA)):,} chars")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["render", "long", "batch", "check"])
    ap.add_argument("--run", type=int, default=1)
    ap.add_argument("--name")
    a = ap.parse_args()
    if a.cmd == "render":
        render()
    elif a.cmd == "long":
        run_long(a.run)
    elif a.cmd == "batch":
        run_batch(a.run)
    else:
        check(a.name)


if __name__ == "__main__":
    main()
