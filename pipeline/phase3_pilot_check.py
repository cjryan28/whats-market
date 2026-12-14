"""Check the Savant extraction pilot on the held-out 30: quotes, coverage, speed, and agreement
with Opus (2c, batch schema) on fields both schemas share."""
import json
import statistics as st
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import ROOT, load_text  # noqa: E402
from phase2_discover import norm  # noqa: E402

held = json.loads((ROOT / "data/manifests/heldout.json").read_text())["contracts"]
SHARED = {"governing_law": "governing_law", "payment_terms_days": "payment_terms_days",
          "initial_term_length": "initial_term_length", "breach_cure_period_days": "breach_cure_period_days",
          "termination_for_convenience": "termination_for_convenience", "currency": "currency"}
stats, secs, nvals, agree = Counter(), [], [], Counter()
for i, h in enumerate(held, 1):
    p = ROOT / "data/raw" / __import__("os").environ.get("SAVANT_OUT_DIR","extract_savant") / (h["archive_name"].replace("/", "__") + ".json")
    if not p.exists():
        stats["missing"] += 1
        continue
    d = json.loads(p.read_text())
    t = norm(load_text(h["archive_name"]))
    secs.append(d["_meta"].get("seconds", d["_meta"].get("pack_seconds", 0))); nvals.append(len(d["values"]))
    for v in d["values"]:
        stats["values"] += 1
        stats[f"status_{v['status']}"] += 1
        q = norm(v["quote"]).strip(" .\"'…")
        ok = q and (q in t or all(x.strip() in t for x in q.split("...") if x.strip()))
        stats["quote_ok" if ok else "quote_bad"] += 1
        if v["holder"] != "not_applicable":
            stats["with_holder"] += 1
    stats["changes"] += len(d["changes"])
    o = ROOT / f"data/raw/compare/extract/batch_H{i:02d}.json"
    if o.exists():
        ov = {v["field"]: v["value"] for v in json.loads(o.read_text())["values"] if v["status"] == "present"}
        sv = {v["field"]: v["value"] for v in d["values"] if v["status"] == "present"}
        for a, b in SHARED.items():
            if a in sv or b in ov:
                agree[f"{a}:both" if a in sv and b in ov else f"{a}:only_{'savant' if a in sv else 'opus'}"] += 1
                if a in sv and b in ov and norm(sv[a])[:12] == norm(ov[b])[:12]:
                    agree[f"{a}:same_prefix"] += 1
print(dict(stats))
print(f"contracts {len(secs)}; values/contract mean {st.mean(nvals):.1f}; seconds median {st.median(secs):.0f}, max {max(secs):.0f}")
for k in sorted(agree):
    print(k, agree[k])
