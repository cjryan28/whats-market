"""Phase 1, step 2: build the discovery sample and the held-out set.

Design (agreed with Casey 2026-12-11; reasoning in reports/sample-report.md):
- Discovery is for finding which terms exist, not for measuring how common they are (the
  app's frequencies come from extracting every in-scope contract). So the sample favours
  rich contracts: full base agreements carry most term sections, short amendments few.
- Draw from in-scope contracts only, cooperation agreements excluded (Casey's call).
- Held-out set: a plain random sample of 30 in-scope contracts, so the Phase 2c coverage
  test measures the schemas on typical contracts. Drawn first; its relationships are
  removed from the discovery pool.
- Discovery: exactly 300 contracts, filling a Savant token budget (default ~3.2M Savant
  tokens; Savant measured 0.93x the chars/4 estimate on 2026-12-11).
  1. ~35 relationship "pairs": a base agreement plus its amendments in the corpus (same filer
     CIK and party set), so the long-context run can read amendments next to their base.
  2. The rest from single contracts, weighted toward base agreements and longer documents.
  Stratified by transaction type x industry with square-root allocation (rare strata get a
  boost). Redaction is penalised by density (markers per 1,000 tokens), not raw count, so
  long contracts are not punished for being long.
- Amendments never appear without their base when the base is in the in-scope set.
- Fixed seed. Manifests list contracts in a fixed order with each relationship adjacent
  (base first), so the Phase 2b batches of 20 follow the same order as the 2a window.

Usage: .venv/bin/python pipeline/phase1_sample.py [--target 300] [--savant-budget 3200000]
"""
import argparse
import json
import math
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import ROOT, connect  # noqa: E402

SEED = 42
HELDOUT_N = 30
SAVANT_PER_EST = 0.927          # calibration-1, reports/savant-calls.jsonl
MIN_TOKENS, MAX_TOKENS = 250, 50_000
LENGTH_CAP = 25_000             # longer than this earns no extra weight
TOP_INDUSTRIES = 60
N_PAIRS = 35
MAX_PAIR_MEMBERS = 4
EXCLUDE_FROM_SAMPLES = {"cooperation"}
KIND_ORDER = {"base_agreement": 0, "statement_of_work": 1, "amendment": 2, "other": 3}
KIND_WEIGHT = {"base_agreement": 1.0, "statement_of_work": 0.5, "amendment": 0.3, "other": 0.3}


def load(con):
    q = """SELECT c.archive_name, c.cik, c.parties, c.date_filed, c.year, c.contract_link,
                  c.est_tokens, c.redaction_count, c.title, t.transaction_type, t.industry,
                  t.document_kind
           FROM contracts c JOIN triage t USING(archive_name)
           WHERE t.is_commercial_supply = 1"""
    cols = ["archive_name", "cik", "parties", "date_filed", "year", "contract_link", "est_tokens",
            "redaction_count", "title", "transaction_type", "industry", "document_kind"]
    return [dict(zip(cols, r)) for r in con.execute(q)]


def add_buckets(rows):
    counts = Counter((r["industry"] or "").strip().lower() for r in rows)
    counts.pop("", None)
    top = {k for k, _ in counts.most_common(TOP_INDUSTRIES)}
    for r in rows:
        ind = (r["industry"] or "").strip().lower()
        r["industry_bucket"] = ind if ind in top else ("unknown" if not ind else "other industries")
        r["stratum"] = (r["transaction_type"], r["industry_bucket"])
        r["density"] = r["redaction_count"] / max(1.0, r["est_tokens"] / 1000)


def group_key(r):
    try:
        parties = tuple(sorted(json.loads(r["parties"])))
    except (json.JSONDecodeError, TypeError):
        parties = (r["parties"],)
    return (r["cik"], parties)


def relationships(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[group_key(r)].append(r)
    out = []
    for i, (_, members) in enumerate(sorted(groups.items(), key=lambda kv: str(kv[0]))):
        members.sort(key=lambda r: (KIND_ORDER.get(r["document_kind"], 9), r["date_filed"]))
        for m in members:
            m["group"] = i
        out.append(members)
    return out


def contract_weight(r, length_exp):
    redaction = 1.0 / (1.0 + r["density"] / 2.0)
    length = min(r["est_tokens"], LENGTH_CAP) ** length_exp
    return KIND_WEIGHT.get(r["document_kind"], 0.3) * redaction * length


def weighted_pick(rng, items, wfn):
    ws = [wfn(x) for x in items]
    x = rng.uniform(0, sum(ws))
    for item, w in zip(items, ws):
        x -= w
        if x <= 0:
            return item
    return items[-1]


def build_discovery(groups, rng, target, est_budget, length_exp):
    # 1. relationship pairs: a base agreement plus 1-3 amendments/SOWs
    pair_pool = [g for g in groups
                 if 2 <= len(g) <= MAX_PAIR_MEMBERS and g[0]["document_kind"] == "base_agreement"]
    pair_w = lambda g: contract_weight(g[0], length_exp) / len(g)  # noqa: E731
    chosen, used_groups = [], set()
    while len(chosen) < N_PAIRS and pair_pool:
        g = weighted_pick(rng, pair_pool, pair_w)
        pair_pool.remove(g)
        chosen.append(list(g))
        used_groups.add(g[0]["group"])

    # 2. singles: whole single-contract relationships, or the base agreement alone from a
    #    larger relationship (an amendment is never taken without its base)
    singles = []
    for g in groups:
        if g[0]["group"] in used_groups:
            continue
        if len(g) == 1:
            singles.append(g[0])
        elif g[0]["document_kind"] == "base_agreement":
            singles.append(g[0])
    by_stratum = defaultdict(list)
    for r in singles:
        by_stratum[r["stratum"]].append(r)
    n_now = sum(len(g) for g in chosen)
    remaining = target - n_now
    sq = {s: math.sqrt(len(v)) for s, v in by_stratum.items()}
    tot = sum(sq.values())
    quota = {s: max(1, round(remaining * v / tot)) for s, v in sq.items()}

    tokens = sum(m["est_tokens"] for g in chosen for m in g)
    picked = []
    progress = True
    while progress and n_now + len(picked) < target:
        progress = False
        for s in sorted(by_stratum, key=lambda s: -quota[s]):
            if n_now + len(picked) >= target:
                break
            if quota[s] <= 0 or not by_stratum[s]:
                continue
            r = weighted_pick(rng, by_stratum[s], lambda r: contract_weight(r, length_exp))
            by_stratum[s].remove(r)
            slots_left = target - n_now - len(picked)
            # keep enough budget per remaining slot for an average contract
            if tokens + r["est_tokens"] > est_budget - (slots_left - 1) * 1500:
                continue
            picked.append(r)
            tokens += r["est_tokens"]
            quota[s] -= 1
            progress = True
        if not progress:  # quotas exhausted but slots left: relax quotas
            if any(by_stratum.values()) and n_now + len(picked) < target and any(q <= 0 for q in quota.values()):
                quota = {s: 1 for s in quota}
                progress = True
    return chosen + [[r] for r in picked]


def flatten(groups_list, rng):
    order = list(groups_list)
    rng.shuffle(order)
    keep = ["archive_name", "contract_link", "title", "transaction_type", "industry",
            "industry_bucket", "document_kind", "year", "est_tokens", "redaction_count", "group"]
    return [{k: m[k] for k in keep} for g in order for m in g]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", type=int, default=300)
    ap.add_argument("--savant-budget", type=int, default=3_200_000)
    ap.add_argument("--length-exp", type=float, default=1.3)
    a = ap.parse_args()
    est_budget = int(a.savant_budget / SAVANT_PER_EST)

    rows = load(connect())
    add_buckets(rows)
    pop = [r for r in rows if r["transaction_type"] not in EXCLUDE_FROM_SAMPLES
           and MIN_TOKENS <= r["est_tokens"] <= MAX_TOKENS]
    groups = relationships(pop)

    rng = random.Random(SEED)
    held = rng.sample(sorted(pop, key=lambda r: r["archive_name"]), HELDOUT_N)
    held_groups = {r["group"] for r in held}
    disc_groups = build_discovery([g for g in groups if g[0]["group"] not in held_groups],
                                  rng, a.target, est_budget, a.length_exp)

    disc = flatten(disc_groups, rng)
    held_rows = flatten([[r] for r in held], rng)
    assert len({r["archive_name"] for r in disc}) == len(disc)
    assert not {r["archive_name"] for r in disc} & {r["archive_name"] for r in held_rows}

    out_dir = ROOT / "data" / "manifests"
    out_dir.mkdir(parents=True, exist_ok=True)
    meta = {"seed": SEED, "target": a.target, "savant_token_budget": a.savant_budget,
            "savant_per_est": SAVANT_PER_EST, "length_exp": a.length_exp,
            "token_range": [MIN_TOKENS, MAX_TOKENS], "pairs": N_PAIRS,
            "excluded_types": sorted(EXCLUDE_FROM_SAMPLES)}
    (out_dir / "discovery.json").write_text(json.dumps({"meta": meta, "contracts": disc}, indent=1))
    (out_dir / "heldout.json").write_text(json.dumps(
        {"meta": meta | {"method": "simple random sample of in-scope contracts"}, "contracts": held_rows}, indent=1))
    report(pop, disc, held_rows, disc_groups, a)


def report(pop, disc, held, disc_groups, a):
    def pct(rs, key):
        c = Counter(r[key] for r in rs)
        return {k: 100 * v / len(rs) for k, v in c.items()}

    def compare(title, key):
        p, d, h = pct(pop, key), pct(disc, key), pct(held, key)
        keys = sorted(p, key=lambda k: -p[k])
        out = [f"### {title}", "", "| Value | Population | Discovery | Held-out |", "| --- | --- | --- | --- |"]
        out += [f"| {k} | {p.get(k, 0):.0f}% | {d.get(k, 0):.0f}% | {h.get(k, 0):.0f}% |" for k in keys]
        return out + [""]

    import statistics as st
    est = sum(r["est_tokens"] for r in disc)
    pairs = [g for g in disc_groups if len(g) > 1]
    lines = [
        "# Phase 1 sample report", "",
        "## Why the sample looks like this", "",
        "Discovery finds which terms exist; it does not estimate how common they are (that comes "
        "from extracting all in-scope contracts). To see a term at least 3 times with 95% "
        "confidence, a sample of average contracts needs about 6.3/p contracts, where p is the "
        "share of contracts carrying the term: about 125 for 5%, 315 for 2%, 630 for 1%, 1,260 "
        "for 0.5%. Full base agreements carry most term sections and short amendments few, so the "
        "sample favours rich base agreements, which act like a larger sample of average contracts. "
        "The held-out 30 are a plain random sample, so the Phase 2c test of unplaced terms checks "
        "coverage on typical contracts.", "",
        f"Population: {len(pop):,} in-scope contracts ({MIN_TOKENS:,} to {MAX_TOKENS:,} est. tokens, "
        "cooperation agreements excluded).", "",
        f"**Discovery:** {len(disc)} contracts; {est:,} est. tokens, about "
        f"**{int(est * SAVANT_PER_EST):,} Savant tokens** (budget {a.savant_budget:,}). "
        f"{len(pairs)} base-plus-amendment relationships ({sum(len(g) for g in pairs)} contracts).",
        f"Median length: population {st.median(r['est_tokens'] for r in pop):,.0f}, "
        f"discovery {st.median(r['est_tokens'] for r in disc):,.0f} est. tokens. "
        f"Median redaction density (markers per 1k tokens): population "
        f"{st.median(r['density'] for r in pop):.2f}, discovery "
        f"{st.median(r['redaction_count'] / max(1, r['est_tokens'] / 1000) for r in disc):.2f}.", "",
        f"**Held-out:** {len(held)} contracts, {sum(r['est_tokens'] for r in held):,} est. tokens, "
        "simple random sample, no shared relationships with discovery.", "",
    ]
    lines += compare("Transaction type", "transaction_type")
    lines += compare("Document kind", "document_kind")
    lines += compare("Filing year", "year")
    lines += compare("Industry (bucketed)", "industry_bucket")
    p = ROOT / "reports" / "sample-report.md"
    p.write_text("\n".join(lines) + "\n")
    print("\n".join(lines[8:]))


if __name__ == "__main__":
    main()
