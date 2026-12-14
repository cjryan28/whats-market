"""Phase 2d measure: test the Savant insight-pass findings against the full extraction.

Reads insights/p{1..7}_replication.json and insights/p{N}{A,B}/checked.json, runs a small
deterministic test per finding against web/data/contracts.json (schema v1 fields), assigns
an evidence tier and writes web/data/insights.json. No model calls.

Tiers:
  Measured      testable, n >= 30, measurement supports the claim's direction
  Not borne out testable, n >= 30, measurement contradicts it
  Observed      replicated across samples (or contradicted) but not measurable from fields / n < 30
  Lead          single-sample and untestable

Run: .venv/bin/python pipeline/phase2d_measure.py
"""
import datetime
import json
import re
import statistics as st
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INS = ROOT / "insights"
MAN = ROOT / "data" / "manifests" / "insights"
C = json.loads((ROOT / "web" / "data" / "contracts.json").read_text())
BY_ARCHIVE = {c["link"].split("/data/", 1)[1]: c for c in C}
SAMPLE_OF = {7: 6}  # pass 7 reused pass 6 samples
TOPIC = {1: "trade-offs", 2: "drafting bias", 3: "new supplier", 4: "supply risk",
         5: "exit costs", 6: "renegotiation", 7: "strain"}

SUPPLY = {"supply_and_manufacturing", "raw_material_supply", "equipment_purchase"}
SERVICES = {"management_and_professional_services", "facility_and_hosting_services",
            "financial_processing_services", "transition_services"}
EMPTY = {"none", "no", "not_addressed", "not_stated", "none_stated", "redacted",
         "in another document", "unclear"}


# ---------- helpers ----------

def v(c, f):
    return c["v"].get(f)


def bucket(c, f):
    x = v(c, f)
    return x[0] if x else None


def holder(c, f):
    x = v(c, f)
    return x[2] if x else None


def num(c, f):
    x = v(c, f)
    return x[1] if x and isinstance(x[1], (int, float)) else None


def present(c, f):
    """Field extracted with a substantive value (not none/redacted/elsewhere)."""
    x = v(c, f)
    return bool(x) and x[0] not in EMPTY


def agr(c):
    return c["stage"] in ("first agreement", "later agreement")


def first(c):
    return c["stage"] == "first agreement"


def amd(c):
    return c["stage"] == "amendment"


def pharma(c):
    return bool(re.search(r"pharma|biotech|biolog", c["industry"] or "", re.I))


def pct(a, b):
    return f"{100 * a / b:.0f}%" if b else "n/a"


def res(n, value, text, supports):
    return {"n": n, "value": value, "text": text, "supports": supports}


def changes(c, fields=None, cats=None):
    return [x for x in c["ch"] if (fields is None or x["field"] in fields)
            and (cats is None or x["change_category"] in cats)]


# ---------- tests (one per finding) ----------

MINCOMMIT = {"minimum_quantity", "minimum_spend_or_fee", "take_or_pay", "minimum_sales_target"}


def has_min(c):
    return bucket(c, "volume_commitment_type") in MINCOMMIT or bool(v(c, "minimum_commitment_amount"))


def t_p1_excl_min():
    ex = [c for c in C if agr(c) and (bucket(c, "exclusivity") or "").startswith("exclusive")]
    ne = [c for c in C if agr(c) and bucket(c, "exclusivity") == "non_exclusive"]
    a, b = sum(map(has_min, ex)), sum(map(has_min, ne))
    s = a / len(ex)
    return res(len(ex), pct(a, len(ex)),
               f"{pct(a, len(ex))} of {len(ex)} exclusive agreements also carry a minimum purchase, spend or "
               f"sales commitment (vs {pct(b, len(ne))} of {len(ne)} non-exclusive ones).", s < 0.5)


def t_p1_cap_basis():
    xs = [bucket(c, "liability_cap_basis") for c in C
          if bucket(c, "liability_cap_basis") in ("fees_paid_in_period", "contract_or_order_value", "fixed_amount")]
    a = sum(x != "fixed_amount" for x in xs)
    return res(len(xs), pct(a, len(xs)),
               f"{pct(a, len(xs))} of {len(xs)} liability caps with a stated basis are tied to fees paid or "
               f"contract value; {pct(len(xs) - a, len(xs))} are a fixed dollar figure.", a / len(xs) > 0.5)


def t_p2_indem_carve():
    xs = [c for c in C if present(c, "indemnification") and present(c, "liability_cap")
          and v(c, "liability_limitation_carve_outs") and v(c, "liability_limitation_carve_outs")[3]]
    a = sum(bool(re.search(r"indemn", v(c, "liability_limitation_carve_outs")[3], re.I)) for c in xs)
    return res(len(xs), pct(a, len(xs)),
               f"In {pct(a, len(xs))} of {len(xs)} contracts with both an indemnity and a liability cap whose "
               f"carve-outs were extracted, indemnity obligations are carved out of the cap.", a / len(xs) > 0.5)


def t_p2_warranty_excl():
    xs = [bucket(c, "warranty_remedy_exclusive") for c in C if bucket(c, "warranty_remedy_exclusive") in ("yes", "no")]
    a = xs.count("yes")
    return res(len(xs), pct(a, len(xs)),
               f"Where the contract says whether the warranty remedy is exclusive, {pct(a, len(xs))} of {len(xs)} "
               f"make the stated remedy (repair, replace, credit or refund) the only one.", a / len(xs) > 0.5)


def one_sided(f, cond=lambda c: True, ok=None):
    xs = [holder(c, f) for c in C if cond(c) and present(c, f) and holder(c, f) in ("buyer", "supplier", "mutual")
          and (ok is None or bucket(c, f) in ok)]
    return xs, Counter(xs)


def t_p2_audit():
    xs, k = one_sided("audit_right")
    a = k["buyer"] + k["supplier"]
    return res(len(xs), pct(a, len(xs)),
               f"{pct(a, len(xs))} of {len(xs)} audit clauses give the right to one side only "
               f"(buyer {pct(k['buyer'], len(xs))}, supplier {pct(k['supplier'], len(xs))}); "
               f"{pct(k['mutual'], len(xs))} are reciprocal.", a / len(xs) > 0.6)


def t_p2_assign():
    xs, k = one_sided("assignment_restriction")
    a = k["buyer"] + k["supplier"]
    return res(len(xs), pct(a, len(xs)),
               f"Only {pct(a, len(xs))} of {len(xs)} assignment restrictions bind one side; "
               f"{pct(k['mutual'], len(xs))} apply to both parties.", a / len(xs) > 0.5)


def t_p2_tfc_buyer():
    xs, k = one_sided("termination_for_convenience")
    return res(k["buyer"] + k["supplier"], pct(k["buyer"], k["buyer"] + k["supplier"]),
               f"Of {k['buyer'] + k['supplier']} one-sided convenience-termination rights, {pct(k['buyer'], k['buyer'] + k['supplier'])} "
               f"belong to the buyer ({k['buyer']} buyer vs {k['supplier']} supplier).", k["buyer"] > k["supplier"])


def t_p2_ip():
    seg = SUPPLY | {"ip_license_and_co_development", "strategic_alliance_joint_development"}
    keep = {"split_by_category", "buyer_owns_new_ip", "joint_ownership", "supplier_owns_new_ip", "each_retains_existing_ip_only"}
    xs = [bucket(c, "ip_ownership") for c in C if agr(c) and c["type"] in seg and bucket(c, "ip_ownership") in keep]
    a = sum(x in ("split_by_category", "buyer_owns_new_ip", "joint_ownership") for x in xs)
    return res(len(xs), pct(a, len(xs)),
               f"In {pct(a, len(xs))} of {len(xs)} manufacturing, supply and development agreements that allocate new IP, "
               f"the buyer gets some or all of it (split by category, buyer-owned or joint); "
               f"{pct(xs.count('supplier_owns_new_ip'), len(xs))} give it all to the supplier.", a / len(xs) > 0.5)


def t_p3_cp():
    xs = [c for c in C if first(c)]
    a = sum(present(c, "conditions_precedent") for c in xs)
    return res(len(xs), pct(a, len(xs)),
               f"{pct(a, len(xs))} of {len(xs)} first agreements state a condition precedent "
               f"(approval, financing, related agreement or other) before obligations start.", a / len(xs) < 0.2)


def t_p3_qual():
    xs = [c for c in C if first(c) and c["type"] in SUPPLY and pharma(c)]
    a = sum(present(c, "qualification_or_pilot_phase") or bucket(c, "conditions_precedent") == "qualification_or_customer_approval"
            or present(c, "ramp_up_period") for c in xs)
    return res(len(xs), pct(a, len(xs)),
               f"Only {pct(a, len(xs))} of {len(xs)} pharma/biotech supply and manufacturing first agreements have an "
               f"extracted qualification, pilot or ramp-up phase (the extraction may miss phases described only in work orders).",
               a / len(xs) > 0.5)


def t_p3_accept():
    d = [bucket(c, "deemed_acceptance") for c in C if bucket(c, "deemed_acceptance") in ("yes", "no")]
    days = [num(c, "inspection_rejection_period") for c in C if num(c, "inspection_rejection_period") is not None]
    a = d.count("yes")
    w = sum(10 <= x <= 60 for x in days)
    return res(len(d), pct(a, len(d)),
               f"{pct(a, len(d))} of {len(d)} contracts that address it treat silence as acceptance; stated inspection windows "
               f"have a median of {st.median(days):.0f} days and {pct(w, len(days))} of {len(days)} fall in 10-60 days.",
               a / len(d) > 0.5)


def t_p3_remedy():
    keep = {"repair_or_replace", "buyer_election", "reperformance", "refund_or_credit"}
    xs = [bucket(c, "warranty_remedy") for c in C if c["type"] in SUPPLY and bucket(c, "warranty_remedy") in keep]
    a = xs.count("repair_or_replace")
    return res(len(xs), pct(a, len(xs)),
               f"In supply and manufacturing agreements, {pct(a, len(xs))} of {len(xs)} stated warranty remedies are "
               f"repair or replace at the supplier's option; {pct(xs.count('buyer_election'), len(xs))} let the buyer choose.",
               a / len(xs) > 0.5)


def t_p3_forecast():
    xs = [bucket(c, "forecast_binding_type") for c in C if bucket(c, "forecast_binding_type") in
          ("non_binding_forecast", "rolling_forecast_with_firm_window", "fully_binding_forecast")]
    days = [num(c, "binding_forecast_period") for c in C if num(c, "binding_forecast_period") is not None]
    full = xs.count("fully_binding_forecast")
    med = st.median(days)
    return res(len(xs), f"{pct(full, len(xs))} fully binding",
               f"Only {pct(full, len(xs))} of {len(xs)} forecast clauses make the whole forecast binding; where a firm window "
               f"is stated (n={len(days)}) its median is {med:.0f} days.", full / len(xs) < 0.2 and med <= 120)


def t_p3_volume():
    buyer_side = {"minimum_quantity", "minimum_spend_or_fee", "take_or_pay", "requirements",
                  "minimum_sales_target", "binding_forecast_only"}
    xs = [bucket(c, "volume_commitment_type") for c in C if present(c, "volume_commitment_type")
          and bucket(c, "volume_commitment_type") != "other"]
    a = sum(x in buyer_side for x in xs)
    return res(len(xs), pct(a, len(xs)),
               f"{pct(a, len(xs))} of {len(xs)} volume commitments are buyer-side purchase commitments "
               f"(minimum quantity {pct(xs.count('minimum_quantity'), len(xs))}, take-or-pay {pct(xs.count('take_or_pay'), len(xs))}); "
               f"{pct(xs.count('full_output'), len(xs))} commit the supplier's full output.", a / len(xs) > 0.5)


def t_p3_prepay():
    xs = [c for c in C if first(c)]
    a = sum(present(c, "prepayment_or_deposit") for c in xs)
    return res(len(xs), pct(a, len(xs)),
               f"{pct(a, len(xs))} of {len(xs)} first agreements require a prepayment or deposit.", a / len(xs) < 0.5)


def t_p3_tfc_type():
    sv = [c for c in C if first(c) and c["type"] in SERVICES]
    su = [c for c in C if first(c) and c["type"] in SUPPLY]
    a = sum(present(c, "termination_for_convenience") for c in sv)
    b = [c for c in su if present(c, "termination_for_convenience")]
    fee = sum(bucket(c, "termination_for_convenience") == "subject_to_fee_or_wind_down" or present(c, "termination_fee") for c in b)
    return res(len(su), pct(len(b), len(su)),
               f"Convenience termination appears in {pct(len(b), len(su))} of {len(su)} supply/manufacturing first agreements "
               f"vs {pct(a, len(sv))} of {len(sv)} services ones; where supply deals allow it, {pct(fee, len(b))} attach a fee or wind-down.",
               len(b) / len(su) < a / len(sv) and fee / len(b) >= 0.5)


def t_p3_quality():
    xs = [c for c in C if agr(c) and c["type"] in SUPPLY and pharma(c)]
    a = sum(bucket(c, "quality_agreement_reference") in ("to_be_executed", "attached_or_incorporated", "referenced_only") for c in xs)
    return res(len(xs), pct(a, len(xs)),
               f"{pct(a, len(xs))} of {len(xs)} pharma/biotech supply and manufacturing agreements refer quality matters "
               f"to a separate quality agreement.", a / len(xs) > 0.5)


def t_p4_ld():
    keep = {"liquidated_damages_or_credits", "supplier_pays_expedite_or_cover_costs", "termination_right", "other", "none_stated"}
    xs = [bucket(c, "late_delivery_remedy") for c in C if c["type"] in SUPPLY and bucket(c, "late_delivery_remedy") in keep]
    k = Counter(xs)
    a = k["liquidated_damages_or_credits"]
    return res(len(xs), pct(a, len(xs)),
               f"{pct(a, len(xs))} of {len(xs)} supply agreements that address late delivery use liquidated damages or credits, "
               f"the most common remedy (cap levels and sole-remedy wording not measured).",
               a == max(k.values()) and a / len(xs) >= 1 / 3)


def t_p4_fm():
    keep = {"silent_on_payment", "payment_obligations_not_excused", "payment_obligations_excused"}
    xs = [bucket(c, "force_majeure") for c in C if bucket(c, "force_majeure") in keep]
    a = xs.count("payment_obligations_excused")
    return res(len(xs), pct(a, len(xs)),
               f"Only {pct(a, len(xs))} of {len(xs)} force majeure clauses excuse payment; "
               f"{pct(xs.count('payment_obligations_not_excused'), len(xs))} say expressly that payment is still due and the rest are silent.",
               a / len(xs) < 0.1)


def t_p4_second():
    keep = {"free_to_source_elsewhere", "only_after_supplier_failure", "preapproved_second_source"}
    xs = [bucket(c, "second_source_rights") for c in C if c["type"] in SUPPLY and bucket(c, "second_source_rights") in keep]
    a = xs.count("only_after_supplier_failure")
    return res(len(xs), pct(a, len(xs)),
               f"Of {len(xs)} supply agreements that give a second-source right, {pct(a, len(xs))} make it depend on a supplier "
               f"failure; {pct(xs.count('free_to_source_elsewhere'), len(xs))} let the buyer source elsewhere freely.", a / len(xs) > 0.5)


def t_p4_stepin():
    xs = [c for c in C if agr(c) and c["type"] in SUPPLY]
    a = sum(present(c, "step_in_or_manufacturing_license") and bucket(c, "step_in_or_manufacturing_license") != "other" for c in xs)
    return res(len(xs), pct(a, len(xs)),
               f"{pct(a, len(xs))} of {len(xs)} supply and manufacturing agreements let the buyer take over manufacture, "
               f"get a manufacturing licence or a technology transfer if the supplier fails.", a / len(xs) < 0.2)


def t_p4_capacity():
    xs = [c for c in C if agr(c) and c["type"] in SUPPLY]
    cap = [c for c in xs if v(c, "contracted_quantity_or_capacity")]
    nocap = [c for c in xs if not v(c, "contracted_quantity_or_capacity")]
    f = lambda c: has_min(c) or bool(v(c, "upfront_or_reservation_fee"))
    a, b = sum(map(f, cap)), sum(map(f, nocap))
    return res(len(cap), pct(a, len(cap)),
               f"{pct(a, len(cap))} of {len(cap)} supply agreements with a stated quantity or capacity also have a buyer minimum "
               f"or reservation fee, vs {pct(b, len(nocap))} of those without.", a / len(cap) > 0.5 and a / len(cap) > b / len(nocap))


def t_p4_safety():
    xs = [c for c in C if agr(c) and c["type"] in SUPPLY]
    a = sum(bool(v(c, "safety_stock")) for c in xs)
    return res(len(xs), pct(a, len(xs)),
               f"{pct(a, len(xs))} of {len(xs)} supply and manufacturing agreements include a safety stock obligation.", a / len(xs) < 0.5)


def t_p5_tfc_mutual():
    xs, k = one_sided("termination_for_convenience")
    return res(len(xs), pct(k["buyer"], len(xs)),
               f"Of {len(xs)} convenience-termination rights, {pct(k['buyer'], len(xs))} belong to the buyer only, "
               f"{pct(k['mutual'], len(xs))} to both parties and {pct(k['supplier'], len(xs))} to the supplier only.",
               k["buyer"] > k["mutual"])


def t_p5_notice():
    committed = lambda c: has_min(c) or (bucket(c, "exclusivity") or "").startswith("exclusive") or bool(v(c, "contracted_quantity_or_capacity"))
    xs = [c for c in C if agr(c) and present(c, "termination_for_convenience") and num(c, "termination_notice_days") is not None]
    a = [num(c, "termination_notice_days") for c in xs if committed(c)]
    b = [num(c, "termination_notice_days") for c in xs if not committed(c) and c["type"] in SERVICES]
    return res(len(a) + len(b), f"{st.median(a):.0f} vs {st.median(b):.0f} days",
               f"Median convenience-exit notice is {st.median(a):.0f} days in {len(a)} agreements with volume, capacity or "
               f"exclusivity commitments vs {st.median(b):.0f} days in {len(b)} ordinary services agreements.",
               st.median(a) > st.median(b))


def t_p5_nofee():
    xs = [c for c in C if agr(c) and present(c, "termination_for_convenience")]
    a = sum(not present(c, "termination_fee") and bucket(c, "termination_for_convenience") != "subject_to_fee_or_wind_down" for c in xs)
    return res(len(xs), pct(a, len(xs)),
               f"{pct(a, len(xs))} of {len(xs)} agreements with a convenience exit attach no termination fee to it "
               f"(payment of work done or non-cancellable costs may still apply).", a / len(xs) >= 0.5)


def t_p5_transition():
    seg = {"supply_and_manufacturing", "transition_services"}
    xs = [c for c in C if agr(c) and c["type"] in seg]
    a = sum(present(c, "transition_assistance") for c in xs)
    days = [num(c, "wind_down_period") for c in C if num(c, "wind_down_period") is not None]
    return res(len(xs), pct(a, len(xs)),
               f"Only {pct(a, len(xs))} of {len(xs)} manufacturing and transition-services agreements provide exit transition "
               f"assistance; where a wind-down period is stated (n={len(days)}) the median is {st.median(days):.0f} days.",
               a / len(xs) >= 0.3)


def t_p5_inventory():
    keep = {"buyer_buys_at_cost", "buyer_buys_other_basis", "buyer_buys_at_contract_price", "supplier_repurchases", "none"}
    xs = [bucket(c, "inventory_buyback_on_termination") for c in C if c["type"] in SUPPLY
          and bucket(c, "inventory_buyback_on_termination") in keep]
    a = sum(x.startswith("buyer_buys") for x in xs)
    return res(len(xs), pct(a, len(xs)),
               f"In {pct(a, len(xs))} of {len(xs)} supply/manufacturing agreements that address leftover inventory, "
               f"the buyer must buy it on termination; {pct(xs.count('supplier_repurchases'), len(xs))} have the supplier buy it back.",
               a / len(xs) >= 0.6)


def t_p5_noncompete():
    days = [num(c, "non_compete_post_term_period") for c in C if num(c, "non_compete_post_term_period") is not None]
    a = sum(x >= 365 for x in days)
    return res(len(days), pct(a, len(days)),
               f"{pct(a, len(days))} of {len(days)} post-term restrictive covenants with a stated length run a year or longer "
               f"(median {st.median(days):.0f} days).", a / len(days) > 0.5)


def t_p5_termagr():
    xs = [c for c in C if re.search(r"terminat", c["title"] or "", re.I)]
    a = sum(present(c, "termination_fee") or bucket(c, "termination_payment_basis") in ("fixed_fee", "remaining_commitment_or_fees") for c in xs)
    return res(len(xs), pct(a, len(xs)),
               f"Only {len(xs)} documents in the extraction are titled as termination agreements; {a} of them carries a negotiated exit payment.",
               a / len(xs) > 0.5 if xs else None)


TERM_F = {"initial_term_length", "term_end_trigger", "renewal_term_length"}


def t_p6_extend():
    ch = [x for c in C if amd(c) for x in changes(c, TERM_F) if x["direction"] in ("extend", "increase", "shorten", "decrease")]
    a = sum(x["direction"] in ("extend", "increase") for x in ch)
    return res(len(ch), pct(a, len(ch)),
               f"{pct(a, len(ch))} of {len(ch)} amendment changes to the contract term lengthen it; {len(ch) - a} shorten it.",
               a / len(ch) >= 0.9)


def t_p6_price():
    am = [c for c in C if amd(c) and c["ch"]]
    PRICE = {"unit_price_or_rate", "pricing_basis", "price_adjustment_mechanism", "total_contract_value", "payment_terms_days"}
    groups = Counter()
    for c in am:
        fs = {x["field"] for x in c["ch"]}
        if fs & PRICE or any(x["change_category"] == "price_change" for x in c["ch"]):
            groups["price"] += 1
        if fs & TERM_F:
            groups["term"] += 1
        if fs & {"products_and_services_scope", "contracted_quantity_or_capacity"}:
            groups["scope/quantity"] += 1
    top = groups.most_common(1)[0][0]
    return res(len(am), pct(groups["price"], len(am)),
               f"{pct(groups['price'], len(am))} of {len(am)} amendments change price or fee terms, vs {pct(groups['term'], len(am))} "
               f"that change the term and {pct(groups['scope/quantity'], len(am))} that change scope or quantity.", top == "price")


def t_p6_security():
    F = {"prepayment_or_deposit", "performance_security", "set_off_rights"}
    ch = [x for c in C if c["stage"] != "first agreement" for x in changes(c, F)
          if x["direction"] in ("add", "increase", "remove", "decrease")]
    a = sum(x["direction"] in ("add", "increase") for x in ch)
    return res(len(ch), pct(a, len(ch)),
               f"Across {len(ch)} recorded amendment changes to deposits, guarantees or set-off, {pct(a, len(ch))} add or increase security.",
               a / len(ch) > 0.5 if ch else None)


def t_p7_commit():
    F = {"minimum_commitment_amount", "volume_commitment_type", "shortfall_consequence", "minimum_order_quantity"}
    ch = [x for c in C if amd(c) for x in changes(c, F)]
    rel = [x for x in ch if x["direction"] in ("decrease", "remove") or x["change_category"] == "relief_to_buyer"]
    up = [x for x in ch if x not in rel and x["direction"] in ("increase", "add")]
    n = len(rel) + len(up)
    return res(n, pct(len(rel), n),
               f"Of {n} amendment changes to minimum or volume commitments with a clear direction, {pct(len(rel), n)} reduce, "
               f"remove or relieve the buyer's commitment and {pct(len(up), n)} raise or add one.", len(rel) > len(up))


def t_p7_extend():
    am = [c for c in C if amd(c)]
    a = sum(any(x["direction"] in ("extend", "increase") for x in changes(c, TERM_F)) for c in am)
    return res(len(am), pct(a, len(am)),
               f"{pct(a, len(am))} of {len(am)} amendments extend the contract term.", a / len(am) >= 0.1)


def t_p7_pricedir():
    F = {"unit_price_or_rate", "pricing_basis", "total_contract_value", "rebate_discount_or_credit"}
    ch = [x for c in C if amd(c) for x in changes(c, F) if x["direction"] in ("increase", "decrease")]
    up = sum(x["direction"] == "increase" for x in ch)
    return res(len(ch), f"{pct(up, len(ch))} up / {pct(len(ch) - up, len(ch))} down",
               f"Of {len(ch)} amendment price changes with a direction, {pct(up, len(ch))} raise prices or value and "
               f"{pct(len(ch) - up, len(ch))} lower them.", min(up, len(ch) - up) / len(ch) >= 0.2)


def t_p7_supplierrelief():
    am = [c for c in C if amd(c) and c["ch"]]
    a = sum(any(x["change_category"] == "relief_to_supplier" for x in c["ch"]) for c in am)
    b = sum(any(x["change_category"] == "relief_to_buyer" for x in c["ch"]) for c in am)
    return res(len(am), pct(a, len(am)),
               f"{pct(a, len(am))} of {len(am)} amendments include a change that relieves or protects the supplier, "
               f"vs {pct(b, len(am))} with relief for the buyer.", a / len(am) >= 0.05)


# single-sample, directly testable
def t_s_longterm_price():
    xs = [c for c in C if agr(c) and (num(c, "initial_term_length") or 0) >= 1825 and present(c, "price_adjustment_mechanism")]
    a = sum(bucket(c, "price_adjustment_mechanism") != "fixed_no_adjustment" for c in xs)
    return res(len(xs), pct(a, len(xs)),
               f"{pct(a, len(xs))} of {len(xs)} agreements with an initial term of five years or more allow prices to move "
               f"(index, review, cost pass-through or price list) rather than holding them fixed.", a / len(xs) > 0.5)


def t_s_setoff():
    xs = [(bucket(c, "set_off_rights"), holder(c, "set_off_rights")) for c in C if bucket(c, "set_off_rights") in ("yes", "no")]
    one_buyer = sum(b == "yes" and h == "buyer" for b, h in xs)
    none_ = sum(b == "no" for b, h in xs)
    mutual = sum(b == "yes" and h == "mutual" for b, h in xs)
    sup = sum(b == "yes" and h == "supplier" for b, h in xs)
    a = one_buyer + none_
    return res(len(xs), pct(a, len(xs)),
               f"{pct(a, len(xs))} of {len(xs)} set-off clauses either give set-off to the buyer only or exclude it; "
               f"{pct(mutual, len(xs))} are mutual and {pct(sup, len(xs))} favour the supplier.", a / len(xs) > 0.5 and mutual / len(xs) < 0.25)


def t_s_term():
    days = [num(c, "initial_term_length") for c in C if first(c) and num(c, "initial_term_length") is not None]
    a = sum(1095 <= x <= 1826 for x in days)
    return res(len(days), pct(a, len(days)),
               f"{pct(a, len(days))} of {len(days)} first agreements with a stated initial term run three to five years "
               f"(median {st.median(days) / 365:.1f} years; {pct(sum(x <= 366 for x in days), len(days))} are one year or less).",
               a / len(days) >= 0.4 and 1095 <= st.median(days) <= 1826)


def t_s_cure():
    days = [num(c, "breach_cure_period_days") for c in C if num(c, "breach_cure_period_days") is not None]
    k = Counter(days)
    a = k[30]
    return res(len(days), pct(a, len(days)),
               f"{pct(a, len(days))} of {len(days)} breach cure periods are exactly 30 days, the most common length.",
               k.most_common(1)[0][0] == 30 and a / len(days) >= 0.4)


# ---------- item specs ----------
# key: (pass, A index, B index) for replicated; (pass, sample, index) for single-sample
# claim: short plain claim; test: function or None if not measurable from fields
SPECS = [
    ((1, 0, 0), "Exclusive deals often come without a minimum purchase commitment; ask for the floor separately.", t_p1_excl_min,
     "agreements with an exclusivity clause"),
    ((1, 3, 2), "Liability caps are usually set as a multiple of fees paid or contract value, not a fixed dollar figure.", t_p1_cap_basis,
     "contracts with a stated liability-cap basis"),
    ((2, 1, 7), "Indemnities usually sit outside the liability cap.", t_p2_indem_carve,
     "contracts with an indemnity and a liability cap"),
    ((2, 2, 2), "Product warranties run from supplier to buyer, and the remedy is usually limited to repair, replacement, credit or refund.",
     t_p2_warranty_excl, "contracts with an express warranty remedy"),
    ((2, 4, 1), "About four in five audit clauses give the right to one side only, usually the buyer.", t_p2_audit,
     "contracts with an audit right"),
    ((2, 5, 6), "Assignment and change-of-control protections tend to favour one side.", t_p2_assign,
     "contracts with an assignment restriction"),
    ((2, 6, 0), "When only one side can terminate for convenience, it is usually the buyer.", t_p2_tfc_buyer,
     "contracts with a one-sided convenience-termination right"),
    ((2, 9, 5), "About 70% of price-adjustment clauses let the supplier raise prices without giving the buyer a matching right to a reduction.",
     None, "supply contracts with a price-adjustment clause"),
    ((2, 11, 3), "In development and manufacturing deals the supplier keeps its process IP while the buyer gets rights in product-specific IP.",
     t_p2_ip, "manufacturing, supply and development agreements that allocate new IP"),
    ((3, 0, 1), "Most first agreements start on signature or a set date; formal conditions precedent are rare.", t_p3_cp,
     "first agreements"),
    ((3, 2, 0), "Most pharma manufacturing agreements include a technology-transfer or qualification phase before commercial supply.",
     t_p3_qual, "pharma/biotech supply and manufacturing first agreements"),
    ((3, 3, 2), "Deliveries usually come with a 10-60 day inspection window, and silence counts as acceptance.", t_p3_accept,
     "contracts addressing acceptance of deliveries"),
    ((3, 5, 10), "Warranty remedies are usually limited to repair or replacement.", t_p3_remedy,
     "supply and manufacturing agreements with a stated warranty remedy"),
    ((3, 7, 3), "With rolling forecasts, only a short near-term window is binding; the rest is an estimate.", t_p3_forecast,
     "contracts with a forecast clause"),
    ((3, 8, 15), "Where minimum volume commitments exist, they bind the buyer (annual minimums or take-or-pay).", t_p3_volume,
     "contracts with a volume commitment"),
    ((3, 10, 7), "Upfront deposits or prepayments appear in only a minority of first agreements.", t_p3_prepay,
     "first agreements"),
    ((3, 12, 4), "Termination for convenience is common in services deals but rare in supply deals, where it usually carries a fee.",
     t_p3_tfc_type, "first agreements, supply/manufacturing vs services"),
    ((3, 13, 11), "In pharma and biotech, quality matters are usually handed to a separate quality agreement.", t_p3_quality,
     "pharma/biotech supply and manufacturing agreements"),
    ((4, 4, 7), "Late-delivery liquidated damages are common in supply deals, capped at a modest share of order value, and often the buyer's only remedy.",
     t_p4_ld, "supply agreements that address late delivery"),
    ((4, 13, 8), "Force majeure suspends the supplier's performance but does not excuse the buyer from paying.", t_p4_fm,
     "contracts with a force majeure clause"),
    ((4, 6, 0), "Rights to switch to a second source are triggered by a supply failure, not available at will.", t_p4_second,
     "supply agreements with a second-source right"),
    ((4, 1, 9), "Buyer rights to make the product themselves after a supplier failure are rare.", t_p4_stepin,
     "supply and manufacturing agreements"),
    ((4, 3, 5), "Reserved supplier capacity is usually given in exchange for a buyer volume commitment.", t_p4_capacity,
     "supply agreements with stated quantity or capacity"),
    ((4, 0, 3), "Safety stock obligations appear in only a minority of supply and manufacturing agreements.", t_p4_safety,
     "supply and manufacturing agreements"),
    ((5, 1, 1), "Convenience termination rights are more often the buyer's alone than mutual.", t_p5_tfc_mutual,
     "contracts with a convenience-termination right"),
    ((5, 2, 0), "Where volumes, capacity or exclusivity are committed, the notice to exit is much longer than in ordinary services deals (30-90 days).",
     t_p5_notice, "agreements with a convenience exit and stated notice"),
    ((5, 0, 2), "Exit payments are not a default; many convenience exits carry no fee.", t_p5_nofee,
     "agreements with a convenience exit"),
    ((5, 4, 5), "Transition assistance after exit is common in manufacturing and outsourcing, lasting about 90 days to six months, at the customer's cost.",
     t_p5_transition, "manufacturing and transition-services agreements"),
    ((5, 5, 3), "On termination, the buyer usually has to buy the supplier's remaining inventory and committed materials.", t_p5_inventory,
     "supply/manufacturing agreements that address leftover inventory"),
    ((5, 7, 6), "Post-term non-competes and non-solicits, when present, usually run a year or longer.", t_p5_noncompete,
     "contracts with a post-term restrictive covenant of stated length"),
    ((5, 13, 7), "Termination agreements settle the exit with negotiated payments, often paid over time, rather than a simple walk-away.",
     t_p5_termagr, "termination agreements"),
    ((6, 1, 0), "When a later document changes the contract term, it almost always extends it.", t_p6_extend,
     "amendment changes to the contract term"),
    ((6, 2, 1), "Price and fee terms are what amendments change most often.", t_p6_price, "amendments"),
    ((6, 10, 6), "Later documents tend to add payment security (deposits, guarantees, set-off) that earlier versions lacked.", t_p6_security,
     "amendments and later agreements"),
    ((7, 0, 1), "When amendments change minimum commitments, they cut or relieve them more often than they raise them.", t_p7_commit,
     "amendment changes to minimum or volume commitments"),
    ((7, 4, 0), "Amendments that extend the contract end date are common.", t_p7_extend, "amendments"),
    ((7, 2, 3), "Price changes in amendments run in both directions: cuts and discounts as well as increases.", t_p7_pricedir,
     "amendment price changes"),
    ((7, 7, 5), "Some renegotiations add protections for the supplier, not just relief for the buyer.", t_p7_supplierrelief,
     "amendments"),
    # single-sample, directly testable
    ((1, "A", 2), "Long-term deals (five years or more) usually let prices move rather than holding them fixed.", t_s_longterm_price,
     "agreements with an initial term of five years or more"),
    ((2, "A", 12), "Set-off is usually the buyer's alone or excluded entirely; mutual set-off is uncommon.", t_s_setoff,
     "contracts addressing set-off"),
    ((3, "A", 11), "Initial terms cluster at three to five years.", t_s_term, "first agreements with a stated initial term"),
    ((5, "A", 8), "Cure periods for material breach are usually 30 days.", t_s_cure, "contracts with a stated cure period"),
]


# ---------- examples ----------

_MAN = {}


def contract_for(p, sample, cid):
    key = (SAMPLE_OF.get(p, p), sample)
    if key not in _MAN:
        m = json.loads((MAN / f"p{key[0]}{key[1]}.json").read_text())["contracts"]
        _MAN[key] = {r["cid"]: r["archive_name"] for r in m}
    return BY_ARCHIVE.get(_MAN[key].get(cid))


def examples(p, finds):
    out, seen = [], set()
    for sample, f in finds:
        for q in f.get("quotes", []):
            if q.get("check") != "verified":
                continue
            c = contract_for(p, sample, q["contract_id"])
            if not c or c["id"] in seen:
                continue
            seen.add(c["id"])
            out.append({"link": c["link"], "company": c["company"], "quote": q["quote"]})
            if len(out) == 2:
                return out
    return out


def main():
    checked, reps = {}, {}
    for p in range(1, 8):
        reps[p] = json.loads((INS / f"p{p}_replication.json").read_text())
        for s in "AB":
            checked[(p, s)] = json.loads((INS / f"p{p}{s}" / "checked.json").read_text())["findings"]

    items = []
    for key, claim, test, segment in SPECS:
        p = key[0]
        if isinstance(key[1], str):
            finds = [(key[1], checked[(p, key[1])][key[2]])]
            replicated = "one sample"
        else:
            m = next(x for x in reps[p]["matches"] if x["a_index"] == key[1] and x["b_index"] == key[2])
            finds = [("A", checked[(p, "A")][key[1]]), ("B", checked[(p, "B")][key[2]])]
            replicated = "both samples" if m["direction"] == "agree" else "contradicted"
        r = test() if test else None
        if r and r["n"] >= 30 and r["supports"] is not None:
            tier = "Measured" if r["supports"] else "Not borne out"
        elif replicated == "one sample" and not r:
            tier = "Lead"
        else:
            tier = "Observed"
        fields = []
        for _, f in finds:
            fields += [x for x in f["fields"] if x not in fields]
        items.append({
            "id": f"p{p}-" + ("-".join(map(str, key[1:]))),
            "pass": p,
            "topic": TOPIC[p],
            "claim": claim,
            "tier": tier,
            "measured": {"n": r["n"], "value": r["value"], "text": r["text"]} if r else None,
            "segment": segment,
            "replicated": replicated,
            "fields": fields,
            "takeaway": finds[0][1].get("principal_takeaway", ""),
            "examples": examples(p, finds),
        })

    out = {"generated": datetime.date.today().isoformat(), "items": items}
    (ROOT / "web" / "data" / "insights.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    for it in items:
        m = it["measured"] or {}
        print(f"{it['id']:10} {it['tier']:14} {it['replicated']:13} n={m.get('n', '-'):>5} {m.get('value', '-'):>16}  {it['claim'][:70]}")
        if m:
            print(f"{'':12}{m['text']}")
    print(Counter(it["tier"] for it in items))
    print("examples:", sum(len(it["examples"]) for it in items), "items without:", [it["id"] for it in items if not it["examples"]])


if __name__ == "__main__":
    main()
