"""Phase 2d: long-context insight passes with SubQ Savant (plan: reports/insight-passes-plan.md).

Casey approved the plan on 2026-12-12. Each research question runs on two disjoint contract
samples (A and B) drawn from the slice it needs. Savant reads one sample in one request and
returns findings in a shared JSON format; we check every cited id and quote automatically.

  sample                      build manifests for every pass (no API calls)
  render                      sizes per request (no API calls)
  run   --pass 6 --sample A   one Savant request -> insights/p6A/result.json
  queue --passes 6,1,7        run the listed passes, A then B, one request at a time (resumable)
  check --name p6A            verify ids and quotes; re-attribute quotes found in another contract

Requests contain contract text and are never written to disk. Outputs in insights/ are derived
data (findings with short quotes) and are committed.
"""
import argparse
import json
import random
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import ROOT, connect, load_text  # noqa: E402
from phase1_sample import group_key, KIND_ORDER  # noqa: E402
from phase2_discover import norm  # noqa: E402

SEED = 4242
OUT = ROOT / "insights"
MANIFESTS = ROOT / "data" / "manifests" / "insights"
PROMPTS = ROOT / "prompts" / "insights"
SCHEMA_V1 = ROOT / "schema" / "v1.json"
EST_BUDGET = 3_450_000          # est. tokens (chars/4) per request; Savant counts ~0.85-0.93x
MAX_DOC = 60_000                # est. tokens; longer documents are left out of samples
MIN_DOC = 250
REASONING = "high"
CLOSING = "Now return the JSON object described in the instructions above, based on all the contracts."

PATTERN_TYPES = ["trade_off", "asymmetry", "direction_of_change", "sequence", "prevalence",
                 "absence", "variation_by_segment"]
STR = {"type": "string"}
INT = {"type": "integer"}
STRS = {"type": "array", "items": STR}


def obj(props):
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


RESULT = obj({
    "findings": {"type": "array", "items": obj({
        "claim": STR,
        "pattern_type": {"type": "string", "enum": PATTERN_TYPES},
        "explanation": STR,
        "fields": STRS,
        "segment": STR,
        "supporting_contract_ids": STRS,
        "counter_contract_ids": STRS,
        "supporting_count": INT,
        "counter_count": INT,
        "quotes": {"type": "array", "items": obj({"contract_id": STR, "quote": STR})},
        "testable_by_extraction": {"type": "boolean"},
        "test": STR,
        "principal_takeaway": STR,
        "caveats": STR,
    })},
    "null_results": {"type": "array", "items": obj({"looked_for": STR, "what_was_found": STR})},
    "new_terms": {"type": "array", "items": obj({
        "term": STR, "definition": STR, "contract_ids": STRS})},
    "notes": STR,
})
RESPONSE_FORMAT = {"type": "json_schema",
                   "json_schema": {"name": "insight_result", "strict": True, "schema": RESULT}}

PASSES = {
    1: "Trade-offs",
    2: "One-sidedness and who drafted it",
    3: "Starting with a new supplier",
    4: "Supply-risk protection",
    5: "Cost of leaving",
    6: "What gets renegotiated, and in which direction",
    7: "Signs of strain",
    8: "Where the real terms live",
    9: "Industry norms",
}
# passes 6 and 7 read the same relationship samples
SAMPLE_OF = {7: 6}


# ---------- population ----------

GENERIC = {"the", "inc", "corp", "corporation", "company", "co", "llc", "ltd", "holdings", "holding",
           "group", "international", "global", "technologies", "technology", "and", "of", "a"}


def first_word(name):
    for w in re.findall(r"[a-z0-9]+", (name or "").lower()):
        if w not in GENERIC and len(w) > 1:
            return w
    return ""


def filer_role(r):
    """Heuristic: does the filer's first significant name word appear in the buyer or supplier?"""
    w = first_word(r["company_name"])
    if not w:
        return "unclear"
    in_b = w in re.findall(r"[a-z0-9]+", (r["buyer"] or "").lower())
    in_s = w in re.findall(r"[a-z0-9]+", (r["supplier"] or "").lower())
    if in_b and not in_s:
        return "buyer"
    if in_s and not in_b:
        return "supplier"
    return "unclear"


def population():
    q = """SELECT c.archive_name, c.cik, c.parties, c.company_name, c.date_filed, c.year,
                  c.est_tokens, c.redaction_count, c.termination, t.transaction_type, t.industry,
                  t.document_kind, t.buyer, t.supplier
           FROM contracts c JOIN triage t USING(archive_name)
           WHERE t.is_commercial_supply = 1 AND t.transaction_type != 'cooperation'
             AND c.est_tokens BETWEEN ? AND ?"""
    cols = ["archive_name", "cik", "parties", "company_name", "date_filed", "year", "est_tokens",
            "redaction_count", "termination", "transaction_type", "industry", "document_kind",
            "buyer", "supplier"]
    rows = [dict(zip(cols, r)) for r in connect().execute(q, (MIN_DOC, MAX_DOC))]
    held = {r["archive_name"] for r in json.loads(
        (ROOT / "data" / "manifests" / "heldout.json").read_text())["contracts"]}
    groups = defaultdict(list)
    for r in rows:
        r["filer_role"] = filer_role(r)
        r["industry_key"] = (r["industry"] or "unknown").strip().lower()
        groups[group_key(r)].append(r)
    rels = []
    for key, members in sorted(groups.items(), key=lambda kv: str(kv[0])):
        if any(m["archive_name"] in held for m in members):
            continue  # keep the held-out relationships clean
        members.sort(key=lambda m: (m["date_filed"], KIND_ORDER.get(m["document_kind"], 9)))
        rels.append(members)
    for i, members in enumerate(rels):
        for m in members:
            m["rel"] = i
    return rels


# ---------- sampling ----------

def fill(rng, items, size_of, budget):
    """Shuffle items, then take them in order while they fit in the budget."""
    items = list(items)
    rng.shuffle(items)
    out, used = [], 0
    for it in items:
        s = size_of(it)
        if used + s <= budget:
            out.append(it)
            used += s
    return out


def split_two(rng, items, size_of, budget, strat=lambda x: 0, weight=lambda x: 1.0):
    """Two disjoint samples A and B, each filled to the budget, alternating within strata so both
    samples have the same mix. Items with higher weight come first (weighted shuffle)."""
    by = defaultdict(list)
    for it in items:
        by[strat(it)].append(it)
    for k in by:  # weighted random order (Efraimidis-Spirakis keys)
        by[k].sort(key=lambda it: -rng.random() ** (1.0 / max(weight(it), 1e-9)))
    # interleave strata proportionally
    order = []
    total = sum(len(v) for v in by.values())
    pos = {k: 0 for k in by}
    while len(order) < total:
        for k in sorted(by, key=lambda k: pos[k] / len(by[k])):
            if pos[k] < len(by[k]):
                order.append(by[k][pos[k]])
                pos[k] += 1
                break
    a, b, ua, ub = [], [], 0, 0
    for it in order:
        s = size_of(it)
        if ua <= ub and ua + s <= budget:
            a.append(it); ua += s
        elif ub + s <= budget:
            b.append(it); ub += s
        elif ua + s <= budget:
            a.append(it); ua += s
        if ua > budget - 2000 and ub > budget - 2000:
            break
    return a, b


def rel_size(members):
    return sum(m["est_tokens"] for m in members)


def length_weight(r):
    return min(r["est_tokens"], 25_000) ** 1.0


def bases(rels):
    return [m for g in rels for m in g if m["document_kind"] == "base_agreement"]


def build_samples():
    rels = population()
    rng = random.Random(SEED)
    samples = {}

    # 6/7: relationships with a base agreement and at least one later amendment, or two or more
    # base agreements (a re-signed deal). Whole relationships, documents in filing order.
    def multi(g):
        kinds = Counter(m["document_kind"] for m in g)
        return kinds["base_agreement"] >= 1 and (kinds["amendment"] >= 1 or kinds["base_agreement"] >= 2)
    pool = [g for g in rels if multi(g) and rel_size(g) <= 250_000]
    a, b = split_two(rng, pool, rel_size, EST_BUDGET, strat=lambda g: g[0]["transaction_type"])
    samples[6] = {"A": [m for g in a for m in g], "B": [m for g in b for m in g]}

    # 1: base agreements, stratified by type, longer ones favoured
    pool = bases(rels)
    a, b = split_two(rng, pool, lambda r: r["est_tokens"], EST_BUDGET,
                     strat=lambda r: r["transaction_type"], weight=length_weight)
    samples[1] = {"A": a, "B": b}

    # 2: buyer-filed vs supplier-filed base agreements, matched by type (equal tokens per side)
    pool = [r for r in bases(rels) if r["filer_role"] in ("buyer", "supplier")]
    halves = {}
    for role in ("buyer", "supplier"):
        side = [r for r in pool if r["filer_role"] == role]
        halves[role] = split_two(rng, side, lambda r: r["est_tokens"], EST_BUDGET // 2,
                                 strat=lambda r: r["transaction_type"], weight=length_weight)
    samples[2] = {"A": halves["buyer"][0] + halves["supplier"][0],
                  "B": halves["buyer"][1] + halves["supplier"][1]}

    # 3: first-in-corpus base agreement of each relationship
    firsts = []
    for g in rels:
        b0 = next((m for m in g if m["document_kind"] == "base_agreement"), None)
        if b0:
            firsts.append(b0)
    a, b = split_two(rng, firsts, lambda r: r["est_tokens"], EST_BUDGET,
                     strat=lambda r: r["transaction_type"], weight=length_weight)
    samples[3] = {"A": a, "B": b}

    # 4: supply and manufacturing base agreements, stratified by industry
    pool = [r for r in bases(rels) if r["transaction_type"] in ("supply", "manufacturing")]
    a, b = split_two(rng, pool, lambda r: r["est_tokens"], EST_BUDGET,
                     strat=lambda r: r["industry_key"], weight=length_weight)
    samples[4] = {"A": a, "B": b}

    # 5: base agreements of all types, plus every termination agreement (split between A and B)
    terms = [m for g in rels for m in g if str(m["termination"]).lower() in ("1", "true", "yes")]
    term_ids = {t["archive_name"] for t in terms}
    pool = [r for r in bases(rels) if r["archive_name"] not in term_ids]
    ta, tb = terms[0::2], terms[1::2]
    a, b = split_two(rng, pool, lambda r: r["est_tokens"], EST_BUDGET - 60_000,
                     strat=lambda r: r["transaction_type"], weight=length_weight)
    samples[5] = {"A": a + ta, "B": b + tb}

    # 8: mixed documents; SOWs and heavily redacted contracts over-weighted
    pool = [m for g in rels for m in g]
    dens = lambda r: r["redaction_count"] / max(1.0, r["est_tokens"] / 1000)  # noqa: E731
    w8 = lambda r: (4.0 if r["document_kind"] == "statement_of_work" else 1.0) * (1 + min(dens(r), 5))  # noqa: E731
    a, b = split_two(rng, pool, lambda r: r["est_tokens"], EST_BUDGET,
                     strat=lambda r: r["document_kind"], weight=w8)
    samples[8] = {"A": a, "B": b}

    # 9: six industries, ~40 base agreements each, same transaction types; B rotates in more
    inds = Counter(r["industry_key"] for r in bases(rels))
    named = [k for k, _ in inds.most_common() if k not in ("other", "unknown", "")]
    for letter, chosen in (("A", named[:6]), ("B", named[6:12])):
        picked = []
        per = EST_BUDGET // len(chosen)
        for ind in chosen:
            pool = [r for r in bases(rels) if r["industry_key"] == ind]
            picked += fill(rng, pool, lambda r: r["est_tokens"], per)[:45]
        samples.setdefault(9, {})[letter] = picked
    return samples


def tag_order(rows, by_relationship):
    if by_relationship:
        rows = sorted(rows, key=lambda r: (r["rel"], r["date_filed"], KIND_ORDER.get(r["document_kind"], 9)))
    for i, r in enumerate(rows, 1):
        r["cid"] = f"C{i:03d}"
    return rows


def sample_cmd():
    MANIFESTS.mkdir(parents=True, exist_ok=True)
    samples = build_samples()
    keep = ["cid", "archive_name", "rel", "document_kind", "transaction_type", "industry_key",
            "filer_role", "date_filed", "est_tokens", "redaction_count"]
    for p, sides in samples.items():
        assert not {r["archive_name"] for r in sides["A"]} & {r["archive_name"] for r in sides["B"]}
        for letter, rows in sides.items():
            rows = tag_order(list(rows), by_relationship=(p == 6))
            if p != 6:
                random.Random(f"{SEED}-{p}{letter}").shuffle(rows)
                for i, r in enumerate(rows, 1):
                    r["cid"] = f"C{i:03d}"
            path = MANIFESTS / f"p{p}{letter}.json"
            path.write_text(json.dumps({"pass": p, "sample": letter, "seed": SEED,
                                        "contracts": [{k: r[k] for k in keep} for r in rows]}, indent=1))
            print(f"p{p}{letter}: {len(rows)} docs, {len({r['rel'] for r in rows})} relationships, "
                  f"{sum(r['est_tokens'] for r in rows):,} est. tokens; "
                  f"kinds {dict(Counter(r['document_kind'] for r in rows))}; "
                  f"filer {dict(Counter(r['filer_role'] for r in rows))}")


# ---------- prompts and calls ----------

def manifest(name):
    p = SAMPLE_OF.get(int(name[1:-1]), int(name[1:-1]))
    return json.loads((MANIFESTS / f"p{p}{name[-1]}.json").read_text())["contracts"]


_PARTIES = {}


def parties_of(archive_name):
    if not _PARTIES:
        _PARTIES.update(dict(connect().execute("SELECT archive_name, parties FROM contracts")))
    try:
        return ", ".join(json.loads(_PARTIES.get(archive_name) or "[]"))
    except json.JSONDecodeError:
        return _PARTIES.get(archive_name) or ""


def field_list():
    s = json.loads(SCHEMA_V1.read_text())
    return "\n".join(f"- {f['name']}: {f['definition']}" for f in s["fields"])


def contract_block(r, text):
    return (f'<contract id="{r["cid"]}" relationship="R{r["rel"]}" kind="{r["document_kind"]}" '
            f'filed="{r["date_filed"]}" type="{r["transaction_type"]}" industry="{r["industry_key"]}" '
            f'filer_role="{r["filer_role"]}" parties="{parties_of(r["archive_name"])}">\n{text}\n</contract>')


def build_message(p, rows):
    frame = (PROMPTS / "frame.md").read_text()
    brief = (PROMPTS / f"p{p}.md").read_text()
    head = frame.replace("{brief}", brief).replace("{fields}", field_list())
    body = "\n\n".join(contract_block(r, load_text(r["archive_name"])) for r in rows)
    return f"{head}\n\n<contracts>\n{body}\n</contracts>\n\n{CLOSING}"


def run(p, letter):
    import savant
    name = f"p{p}{letter}"
    d = OUT / name
    if (d / "result.json").exists():
        print(f"{name}: done already")
        return
    rows = manifest(name)
    content = build_message(p, rows)
    print(f"{name}: {len(rows)} docs, ~{len(content) // 4:,} est. tokens; started {time.strftime('%H:%M')}", flush=True)
    t0 = time.time()
    resp, entry = savant.call(f"2d-{name}", [{"role": "user", "content": content}],
                              reasoning_effort=REASONING, response_format=RESPONSE_FORMAT, phase="2d",
                              extra_meta={"pass": p, "sample": letter, "contracts": len(rows)})
    if resp.choices[0].finish_reason != "stop" or not resp.choices[0].message.content:
        raise RuntimeError(f"{name}: finish_reason {resp.choices[0].finish_reason}")
    result = json.loads(resp.choices[0].message.content)
    d.mkdir(parents=True, exist_ok=True)
    (d / "result.json").write_text(json.dumps(result, indent=1))
    (d / "run.json").write_text(json.dumps(entry | {"wall_seconds": round(time.time() - t0, 1)}, indent=1))
    print(f"{name}: {len(result['findings'])} findings, {entry['prompt_tokens']:,} in, "
          f"{entry['completion_tokens']:,} out, {entry['seconds']}s, ${entry['est_cost_usd']}", flush=True)
    check(name)


def queue(passes):
    for letter in ("A", "B"):
        for p in passes:
            for attempt in range(2):
                try:
                    run(p, letter)
                    break
                except Exception as e:  # keep the queue moving; a failed pass can be rerun
                    print(f"p{p}{letter}: attempt {attempt + 1} failed: {e!r}", flush=True)
                    time.sleep(60)


# ---------- checks ----------

def check(name):
    d = OUT / name
    result = json.loads((d / "result.json").read_text())
    rows = {r["cid"]: r for r in manifest(name)}
    texts = {cid: norm(load_text(r["archive_name"])) for cid, r in rows.items()}

    def found(q, cid):
        t = texts.get(cid)
        if not t or not q:
            return False
        return q in t or all(part.strip() in t for part in q.split("...") if part.strip())

    stats = Counter()
    kept = []
    for f in result["findings"]:
        ids = f["supporting_contract_ids"] + f["counter_contract_ids"]
        stats["ids"] += len(ids)
        stats["ids_bad"] += sum(1 for i in ids if i not in rows)
        f["supporting_contract_ids"] = [i for i in f["supporting_contract_ids"] if i in rows]
        f["counter_contract_ids"] = [i for i in f["counter_contract_ids"] if i in rows]
        verified = []
        for qt in f["quotes"]:
            stats["quotes"] += 1
            q = norm(qt["quote"]).strip(" .\"'…")
            if found(q, qt["contract_id"]):
                stats["quotes_ok"] += 1
                verified.append(qt | {"check": "verified"})
                continue
            other = [cid for cid in texts if found(q, cid)]
            if other:
                stats["quotes_reattributed"] += 1
                verified.append({"contract_id": other[0], "quote": qt["quote"],
                                 "check": f"reattributed from {qt['contract_id']}"})
            else:
                stats["quotes_not_found"] += 1
        f["quotes"] = verified
        f["check"] = {"verified_quotes": len(verified),
                      "supporting_ids_listed": len(f["supporting_contract_ids"])}
        if verified:
            kept.append(f)
        else:
            stats["findings_dropped_no_verified_quote"] += 1
    checked = dict(result, findings=kept)
    (d / "checked.json").write_text(json.dumps(checked, indent=1))
    summary = {"name": name, "findings": len(result["findings"]), "findings_kept": len(kept),
               "null_results": len(result["null_results"]), "new_terms": len(result["new_terms"]), **stats}
    (d / "check.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary), flush=True)


def render():
    for path in sorted(MANIFESTS.glob("p*.json")):
        rows = json.loads(path.read_text())["contracts"]
        est = sum(r["est_tokens"] for r in rows)
        print(f"{path.stem}: {len(rows)} docs, {est:,} est. tokens (~{int(est * 0.9):,} Savant)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["sample", "render", "run", "queue", "check"])
    ap.add_argument("--pass", dest="p", type=int)
    ap.add_argument("--sample", default="A")
    ap.add_argument("--passes", default="6,1,7")
    ap.add_argument("--name")
    a = ap.parse_args()
    if a.cmd == "sample":
        sample_cmd()
    elif a.cmd == "render":
        render()
    elif a.cmd == "run":
        run(a.p, a.sample)
    elif a.cmd == "queue":
        queue([int(x) for x in a.passes.split(",")])
    else:
        check(a.name)


if __name__ == "__main__":
    main()
