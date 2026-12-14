"""Phase 3 load: verify every extracted quote against its contract, normalise values, derive
relationship stage, and export the derived rows the app reads.

    .venv/bin/python pipeline/phase3_load.py            # verify + export
Writes:
    data/extract_verified.jsonl        one row per contract (gitignored data/ area)
    web/data/contracts.json            compact rows for the app (no contract text; values only)
    web/data/fields.json               schema v1 fields, labels and value types
    web/public/qs/<n>.json             quotes for contracts n*100..n*100+99 (<= 40 words each) for citations
    reports/extraction-load.json       coverage and verification counts
"""
import json
import re
import sys
from collections import Counter, defaultdict
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import ROOT, connect, load_text  # noqa: E402
from phase1_sample import group_key  # noqa: E402

SRC = ROOT / "data" / "raw" / "extract_savant"
WEB = ROOT / "web"
SCHEMA = json.loads((ROOT / "schema" / "v1.json").read_text())
VT = {f["name"]: f["value_type"] for f in SCHEMA["fields"]}


def norm(s):
    s = (s or "").replace("“", '"').replace("”", '"').replace("’", "'").replace("‘", "'")
    s = s.replace(" ", " ")
    return re.sub(r"\s+", " ", s).strip().lower()


def verify(item):
    archive_name, path = item
    d = json.loads(Path(path).read_text())
    try:
        text = norm(load_text(archive_name))
    except Exception:
        text = ""
    for v in d.get("values", []):
        q = norm(v.get("quote", ""))
        v["quote_ok"] = bool(q) and q in text
        if not v["quote_ok"] and q:  # tolerate ellipses: every long piece must be present
            parts = [p.strip() for p in re.split(r"\.\.\.|…|\[\.\.\.\]", q) if len(p.strip()) > 12]
            v["quote_ok"] = bool(parts) and all(p in text for p in parts)
    for c in d.get("changes", []):
        q = norm(c.get("quote", ""))
        c["quote_ok"] = bool(q) and q in text
    return archive_name, d


UNIT_DAYS = {"day": 1, "business day": 1.4, "week": 7, "month": 30.4, "year": 365, "quarter": 91}
NUM_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
             "nine": 9, "ten": 10, "twelve": 12, "eighteen": 18, "twenty": 20, "thirty": 30,
             "sixty": 60, "ninety": 90}


def to_days(s):
    s = s.lower()
    for w, n in NUM_WORDS.items():
        s = re.sub(rf"\b{w}\b", str(n), s)
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:\(\d+\)\s*)?(business day|day|week|month|year|quarter)", s)
    if m:
        return round(float(m.group(1)) * UNIT_DAYS[m.group(2)])
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*", s)
    return round(float(m.group(1))) if m else None


def to_num(s):
    m = re.search(r"-?\d[\d,]*(?:\.\d+)?", s or "")
    if not m:
        return None
    try:
        return float(m.group(0).replace(",", ""))
    except ValueError:
        return None


def to_money(s):
    """Only plain dollar figures; formulas ('12 months of fees') stay text."""
    m = re.search(r"(?:US)?\$\s?(\d[\d,]*(?:\.\d+)?)\s*(million|billion|m\b|k\b)?", s or "", re.I)
    if not m:
        return None
    x = float(m.group(1).replace(",", ""))
    mult = {"million": 1e6, "m": 1e6, "billion": 1e9, "k": 1e3}.get((m.group(2) or "").lower(), 1)
    return x * mult


def to_bool(s):
    s = re.sub(r"[^a-z0-9]", "", (s or "").lower())  # tolerate '.true', ':true', '>true' (hand check)
    if s in ("true", "yes", "y", "1"):
        return "yes"
    if s in ("false", "no", "n", "0", "none"):
        return "no"
    return None


def normalise(field, v):
    """Return (bucketed value for distributions, numeric value or None)."""
    raw = (v.get("value") or "").strip()
    vt = VT.get(field, "text")
    if v["status"] == "redacted":
        return "redacted", None
    if v["status"] == "referenced":
        return "in another document", None
    if vt == "categorical":
        return (raw.split(":")[0].strip() if raw.lower().startswith("other") else raw) or "unstated", None
    if vt == "boolean":
        return to_bool(raw) or "unclear", None
    if vt == "duration":
        d = to_days(raw)
        return ("stated" if d is None else None), d
    if vt in ("number", "percentage"):
        n = to_num(raw)
        return ("stated" if n is None else None), n
    if vt == "currency_amount":
        n = to_money(raw)
        return ("formula or other" if n is None else "dollar figure"), n
    if vt == "date":
        return None, None
    return None, None


def main():
    files = {p.stem: p for p in SRC.glob("*.json")}
    cols = ["archive_name", "cik", "parties", "company_name", "date_filed", "year", "contract_link",
            "title", "redaction_count", "transaction_type", "industry", "document_kind", "buyer",
            "supplier", "supplied_item"]
    q = f"""SELECT {", ".join("c." + c if c not in ("transaction_type", "industry", "document_kind",
            "buyer", "supplier", "supplied_item") else "t." + c for c in cols)}
            FROM contracts c JOIN triage t USING(archive_name) WHERE t.is_commercial_supply = 1"""
    rows = [dict(zip(cols, r)) for r in connect().execute(q)]
    stem = lambda a: a.replace("/", "__")  # noqa: E731
    have = [r for r in rows if stem(r["archive_name"]) in files]
    print(f"{len(rows)} in scope, {len(have)} extracted", flush=True)

    with Pool(8) as pool:
        out = dict(pool.imap_unordered(verify, [(r["archive_name"], str(files[stem(r["archive_name"])]))
                                               for r in have], chunksize=8))

    # relationship stage: first base agreement of the relationship in the corpus, later, or amendment
    groups = defaultdict(list)
    for r in have:
        groups[group_key(r)].append(r)
    for members in groups.values():
        members.sort(key=lambda m: m["date_filed"] or "")
        seen_base = False
        for m in members:
            dt = next((v["value"] for v in out[m["archive_name"]]["values"]
                       if v["field"] == "document_type"), "") or ""
            m["doc_type"] = dt
            if dt.startswith("amendment") or m["document_kind"] == "amendment":
                m["stage"] = "amendment"
            elif dt.startswith("statement_of_work"):
                m["stage"] = "order or SOW"
            elif not seen_base:
                m["stage"] = "first agreement"
                seen_base = True
            else:
                m["stage"] = "later agreement"
            m["rel_size"] = len(members)

    stats = Counter()
    per_field = defaultdict(Counter)
    compact, verified_lines = [], []
    (WEB / "public" / "qs").mkdir(parents=True, exist_ok=True)
    shards = defaultdict(dict)  # quotes in files of 100 contracts each
    (WEB / "data").mkdir(parents=True, exist_ok=True)
    have.sort(key=lambda r: r["date_filed"] or "", reverse=True)
    i = -1
    for r in have:
        d = out[r["archive_name"]]
        vals, quotes = {}, {}
        for v in d["values"]:
            f = v["field"]
            if f not in VT:
                stats["unknown_field"] += 1
                continue
            stats["values"] += 1
            per_field[f]["values"] += 1
            if v["status"] == "present" and not v["quote_ok"]:
                stats["dropped_unverified"] += 1
                per_field[f]["dropped"] += 1
                continue
            stats["kept"] += 1
            bucket, num = normalise(f, v)
            holder = v.get("holder") or "not_applicable"
            raw = (v.get("value") or "")[:140]
            vals[f] = [bucket, num, None if holder == "not_applicable" else holder, raw]
            if v.get("quote"):
                quotes[f] = v["quote"][:400]
        if not vals:  # nothing extracted (often a non-contract or blank template): keep out of denominators
            stats["contracts_without_values"] += 1
            continue
        changes = [{k: c.get(k) for k in ("field", "direction", "change_category", "after")}
                   for c in d.get("changes", []) if c.get("quote_ok")]
        stats["changes"] += len(d.get("changes", []))
        stats["changes_kept"] += len(changes)
        i += 1
        compact.append({
            "id": i, "company": r["company_name"], "filed": r["date_filed"], "year": int(r["year"]),
            "link": r["contract_link"], "title": (r["title"] or "")[:120],
            "type": d.get("transaction_type") or "none_fit", "triage_type": r["transaction_type"],
            "industry": (r["industry"] or "unknown").strip().lower(), "item": (r["supplied_item"] or "")[:80],
            "buyer": (r["buyer"] or "")[:80], "supplier": (r["supplier"] or "")[:80],
            "stage": r["stage"], "redactions": r["redaction_count"] or 0,
            "v": vals, "ch": changes,
        })
        shards[i // 100][i] = quotes
        verified_lines.append(json.dumps({"archive_name": r["archive_name"], **d}, ensure_ascii=False))

    for k, v in shards.items():
        (WEB / "public" / "qs" / f"{k}.json").write_text(json.dumps(v, ensure_ascii=False, separators=(",", ":")))
    (ROOT / "data" / "extract_verified.jsonl").write_text("\n".join(verified_lines))
    (WEB / "data" / "contracts.json").write_text(json.dumps(compact, ensure_ascii=False, separators=(",", ":")))
    (WEB / "data" / "fields.json").write_text(json.dumps({
        "fields": [{k: f[k] for k in ("name", "section", "definition", "value_type", "allowed_values",
                                      "record_holder")} for f in SCHEMA["fields"]],
        "transaction_types": SCHEMA["transaction_types"]}, ensure_ascii=False))
    report = {"in_scope": len(rows), "extracted": len(have), **stats,
              "stages": Counter(r["stage"] for r in have),
              "types": Counter(c["type"] for c in compact),
              "per_field": {f: dict(c) for f, c in sorted(per_field.items())}}
    (ROOT / "reports" / "extraction-load.json").write_text(json.dumps(report, indent=1))
    print(json.dumps({k: v for k, v in report.items() if k != "per_field"}, indent=1))


if __name__ == "__main__":
    main()
