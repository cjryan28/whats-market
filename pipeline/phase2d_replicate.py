"""Phase 2d: match findings across samples A and B of one insight pass (Claude), so each finding
gets a replication status. Output: insights/p<N>_replication.json.
Usage: .venv/bin/python pipeline/phase2d_replicate.py 6 1 7
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import ROOT  # noqa: E402
from phase2c_compare import MODEL, client, cost, log, text_of  # noqa: E402

OUT = ROOT / "insights"
STR, INT = {"type": "string"}, {"type": "integer"}


def obj(p):
    return {"type": "object", "properties": p, "required": list(p), "additionalProperties": False}


SCHEMA = obj({
    "matches": {"type": "array", "items": obj({
        "a_index": INT, "b_index": INT,
        "match": {"type": "string", "enum": ["same", "partial"]},
        "direction": {"type": "string", "enum": ["agree", "contradict"]},
        "merged_claim": STR, "note": STR})},
    "a_only": {"type": "array", "items": INT},
    "b_only": {"type": "array", "items": INT},
    "null_matches": {"type": "array", "items": obj({"a_looked_for": STR, "b_looked_for": STR, "merged": STR})},
    "contradicted_by_null": {"type": "array", "items": obj({"side": STR, "index": INT, "null_result": STR})},
    "summary": STR,
})


def view(name):
    r = json.loads((OUT / name / "checked.json").read_text())
    fs = [{"index": i, "claim": f["claim"], "pattern_type": f["pattern_type"], "fields": f["fields"],
           "segment": f["segment"], "supporting_count": f["supporting_count"],
           "counter_count": f["counter_count"]} for i, f in enumerate(r["findings"])]
    return {"findings": fs, "null_results": r["null_results"]}


def run(p):
    out = OUT / f"p{p}_replication.json"
    if out.exists():
        return
    body = f"<sample id=\"A\">\n{json.dumps(view(f'p{p}A'), indent=1)}\n</sample>\n\n<sample id=\"B\">\n{json.dumps(view(f'p{p}B'), indent=1)}\n</sample>"
    t0 = time.time()
    with client.messages.stream(model=MODEL, max_tokens=32000,
                                output_config={"effort": "high", "format": {"type": "json_schema", "schema": SCHEMA}},
                                system=(ROOT / "prompts" / "insights" / "replicate.md").read_text(),
                                messages=[{"role": "user", "content": body}]) as st:
        msg = st.get_final_message()
    log(f"2d-replicate-p{p}", msg.usage, False, round(time.time() - t0, 1))
    res = json.loads(text_of(msg))
    out.write_text(json.dumps(res, indent=1))
    print(f"p{p}: {len(res['matches'])} matched ({sum(m['direction'] == 'agree' for m in res['matches'])} agree), "
          f"A-only {len(res['a_only'])}, B-only {len(res['b_only'])}, ${cost(msg.usage, False):.2f}")


if __name__ == "__main__":
    for a in sys.argv[1:]:
        run(int(a))
