"""Build schema v1 from the 2c result (batch fields + long types), patched for the judge's
missed terms and the fields the Phase 2d insight passes need. One Claude call.

Casey approved on 2026-12-12: batch-based schema, long run's types, prune unused, patch gaps,
plus the insight-pass fields in reports/insight-passes-plan.md.

Output: schema/v1.json (committed). Usage: .venv/bin/python pipeline/schema_v1.py
"""
import glob
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import ROOT  # noqa: E402
from phase2c_compare import (CMP, MODEL, SECTIONS, STR, INT, obj, client, log, cost,  # noqa: E402
                             text_of, RAW)

OUT = ROOT / "schema" / "v1.json"
STRS = {"type": "array", "items": STR}

REQUIRED_ADDITIONS = """
#2 One-sidedness: record_holder=true on termination for convenience, consequential damages exclusion, indemnification, liability cap, audit right, assignment restriction (plus the others named in the instructions).
#3 Starting with a new supplier: qualification_or_pilot_phase (is there a qualification, validation, pilot or trial phase before full supply; its length), conditions_precedent (what must happen before obligations start), ramp_up_period (a ramp schedule for volumes or service levels at the start), acceptance_testing (acceptance tests or criteria for first deliveries or deliverables, with the period), initial_term_length (exists).
#4 Supply-risk protection: second_source_rights (buyer may qualify or buy from a second source; when), shortage_allocation (how scarce supply is allocated to the buyer), discontinuation_notice (notice before the supplier discontinues a product, in days or months), last_time_buy (buyer's final purchase window or quantity on discontinuation or termination), safety_stock (stock the supplier must hold, in weeks or units), step_in_or_manufacturing_license (buyer's right to make, have made or take over supply on supplier failure, including tech transfer or escrow).
#5 Cost of leaving: termination_fee (fee or payment owed on early or convenience termination, as a figure or formula), inventory_buyback_on_termination (who must buy back inventory, materials or work in progress, and at what price), transition_assistance (exists), wind_down_period (period during which supply or service continues after termination notice), termination_notice_days (notice for termination for convenience or non-renewal; may merge with existing notice fields but keep the figure).
#6/#7 Renegotiation: handled outside the field list (amendment change log); no field needed.
#8 Where terms live: handled by extraction status; no field needed.
""".strip()

SCHEMA_V1 = obj({
    "transaction_types": {"type": "array", "items": obj({
        "name": STR, "definition": STR, "maps_from": STRS})},
    "fields": {"type": "array", "items": obj({
        "name": STR,
        "section": {"type": "string", "enum": SECTIONS},
        "definition": STR,
        "value_type": {"type": "string", "enum": ["categorical", "boolean", "number", "currency_amount",
                                                   "percentage", "duration", "date", "text"]},
        "allowed_values": STRS,
        "applies_to": STRS,
        "record_holder": {"type": "boolean"},
        "insight_passes": STRS,
        "observed_in_count": INT,
        "amended_count": INT,
        "sources": STRS,
    })},
    "dropped": {"type": "array", "items": obj({"field": STR, "reason": STR})},
    "added": {"type": "array", "items": obj({"field": STR, "covers": STR})},
    "notes": STR,
})


def slim_fields(c):
    keep = ("name", "section", "definition", "value_type", "allowed_values", "applies_to",
            "observed_in_count", "amended_count")
    return [{k: f[k] for k in keep} for f in c["fields"]]


def missed_terms():
    out = []
    for p in sorted(glob.glob(str(RAW / "judge" / "*.json"))):
        j = json.loads(Path(p).read_text())
        for side in "XY":
            out += [m["term"] for m in j[side]["missed_terms"] if m["cause"] == "no_field_in_schema"]
    return out


def main():
    if OUT.exists():
        print(f"{OUT} exists; delete it to rebuild")
        return
    batch = json.loads((CMP / "batch_schema.json").read_text())
    long_ = json.loads((CMP / "long_schema.json").read_text())
    summary = json.loads((CMP / "summary.json").read_text())
    unused = summary["methods"]["batch"]["fields_never_used"]
    body = (f"<batch_schema>\n{json.dumps(slim_fields(batch), indent=0)}\n</batch_schema>\n\n"
            f"<long_types>\n{json.dumps([{k: t[k] for k in ('name', 'definition')} for t in long_['transaction_types']], indent=0)}\n</long_types>\n\n"
            f"<unused_fields>\n{json.dumps(unused)}\n</unused_fields>\n\n"
            f"<missed_terms>\n" + "\n".join(f"- {t}" for t in missed_terms()) + "\n</missed_terms>\n\n"
            f"<required_additions>\n{REQUIRED_ADDITIONS}\n</required_additions>")
    t0 = time.time()
    with client.messages.stream(
        model=MODEL, max_tokens=128000,
        output_config={"effort": "high", "format": {"type": "json_schema", "schema": SCHEMA_V1}},
        system=(ROOT / "prompts" / "schema_v1.md").read_text(),
        messages=[{"role": "user", "content": body}],
    ) as stream:
        msg = stream.get_final_message()
    log("schema-v1", msg.usage, False, round(time.time() - t0, 1))
    if msg.stop_reason != "end_turn":
        raise RuntimeError(f"schema v1: stop_reason {msg.stop_reason}")
    result = json.loads(text_of(msg))
    result["meta"] = {"version": "v1", "built": time.strftime("%Y-%m-%d"), "model": MODEL,
                      "from": ["discovery/compare/batch_schema.json (fields)",
                               "discovery/compare/long_schema.json (transaction types)"],
                      "prompt": "prompts/schema_v1.md"}
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(result, indent=1))
    print(f"{len(result['transaction_types'])} types, {len(result['fields'])} fields, "
          f"{len(result['dropped'])} dropped, {len(result['added'])} added, "
          f"{time.time() - t0:.0f}s, ${cost(msg.usage, False):.2f}")


if __name__ == "__main__":
    main()
