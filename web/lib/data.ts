import fs from "fs";
import path from "path";

// [bucket, number, holder, raw]
export type Val = [string | null, number | null, string | null, string];
export type Contract = {
  id: number; company: string; filed: string; year: number; link: string; title: string;
  type: string; triage_type: string; industry: string; item: string; buyer: string; supplier: string;
  stage: string; redactions: number; v: Record<string, Val>;
  ch: { field: string; direction: string; change_category: string; after: string }[];
};
export type Field = {
  name: string; section: string; definition: string; value_type: string;
  allowed_values: string[] | null; record_holder: boolean;
};

let _contracts: Contract[] | null = null;
let _fields: { fields: Field[]; transaction_types: { name: string; definition: string }[] } | null = null;

const dataDir = () => path.join(process.cwd(), "data");

export function contracts(): Contract[] {
  if (!_contracts) {
    const rows: Contract[] = JSON.parse(fs.readFileSync(path.join(dataDir(), "contracts.json"), "utf8"));
    const allowed = new Map<string, Set<string>>();
    for (const f of schema().fields)
      if (f.value_type === "categorical" && f.allowed_values) allowed.set(f.name, new Set(f.allowed_values));
    const keep = new Set(["redacted", "in another document", "unstated"]);
    for (const r of rows) {
      r.industry = industryGroup(r.industry);
      for (const [k, v] of Object.entries(r.v)) {
        const a = allowed.get(k);
        // governing law and similar open lists have no allowed values: keep as read
        if (a && v[0] && !a.has(v[0]) && !keep.has(v[0])) v[0] = "other";
      }
    }
    _contracts = rows;
  }
  return _contracts;
}

export function schema() {
  if (!_fields) _fields = JSON.parse(fs.readFileSync(path.join(dataDir(), "fields.json"), "utf8"));
  return _fields!;
}

export function insights(): any {
  try {
    return JSON.parse(fs.readFileSync(path.join(dataDir(), "insights.json"), "utf8"));
  } catch {
    return { items: [] };
  }
}

// ---------- labels ----------

export const SECTION_LABEL: Record<string, string> = {
  scope: "Scope and supply",
  term_and_cancellation: "Term and exit",
  unit_economics: "Economics",
  strategic_rights_and_protections: "Rights and protections",
};

const SPECIAL: Record<string, string> = {
  ip_ownership: "IP ownership", ip_license_grant: "IP license grant", nre_and_tooling_charges: "NRE and tooling charges",
  most_favoured_customer: "Most-favoured customer", responsible_sourcing_esg: "Responsible sourcing / ESG",
  epc: "EPC", sow: "SOW",
};

export function label(s: string | null | undefined): string {
  if (!s) return "";
  if (SPECIAL[s]) return SPECIAL[s];
  const t = s.replace(/_/g, " ").replace(/\bip\b/g, "IP").replace(/\bnre\b/g, "NRE").replace(/\besg\b/g, "ESG")
    .replace(/\bepc\b/g, "EPC").replace(/\bsow\b/gi, "SOW");
  return t.charAt(0).toUpperCase() + t.slice(1);
}

export function fmtDays(d: number): string {
  if (d <= 0) return "Right away";
  if (d >= 365) {
    const y = d / 365, r = Math.round(y);
    if (Math.abs(y - r) < 0.1) return `${r} year${r === 1 ? "" : "s"}`;
    return `About ${Math.round(y * 2) / 2} years`;
  }
  if (d >= 56) {
    const m = d / 30.4, r = Math.round(m);
    return `${Math.abs(m - r) < 0.15 ? "" : "About "}${r} month${r === 1 ? "" : "s"}`;
  }
  return `${Math.round(d)} day${Math.round(d) === 1 ? "" : "s"}`;
}

export function fmtNum(field: Field, n: number): string {
  const vt = field.value_type;
  if (vt === "duration" || /_days$/.test(field.name)) return fmtDays(n);
  if (vt === "percentage") return `${+n.toFixed(2)}%`;
  if (vt === "currency_amount") {
    if (n >= 1e9) return `$${+(n / 1e9).toFixed(1)}B`;
    if (n >= 1e6) return `$${+(n / 1e6).toFixed(1)}M`;
    if (n >= 1e3) return `$${Math.round(n / 1e3)}K`;
    return `$${n}`;
  }
  return n.toLocaleString("en-US", { maximumFractionDigits: 1 });
}

// ---------- industry groups (read from contract text by triage; grouped by keyword) ----------

const GROUPS: [string, RegExp][] = [
  ["Pharma and biotech", /pharm|biotech|biolog|drug|clinical|life science|vaccine|cdmo|therapeut/],
  ["Medical devices and diagnostics", /medical|diagnos|health|dental|surgical|orthop/],
  ["Oil and gas", /oil|gas|lng|petrol|pipeline|midstream|refin/],
  ["Power, utilities and renewables", /power|electric util|utilit|solar|wind|nuclear|energy|renewable|hydrogen|battery|fuel/],
  ["Software and cloud", /software|cloud|saas|information tech|it services|data center|internet|cyber|computing/],
  ["Semiconductors and electronics", /semicond|electronic|chip|optic|photon/],
  ["Crypto and digital assets", /crypto|bitcoin|digital asset|blockchain|mining host/],
  ["Aerospace, airline and defense", /aero|airline|aviation|defense|space|aircraft/],
  ["Cars and electric vehicles", /automot|vehicle|\bev\b|truck/],
  ["Telecom and media", /telecom|wireless|media|broadcast|satellite|advertis|marketing/],
  ["Food, beverage and agriculture", /food|beverage|agri|cannabis|hemp|restaurant|tobacco|dairy/],
  ["Mining, metals and chemicals", /mining|metal|steel|chemical|lithium|copper|gold|material/],
  ["Logistics and transport", /logist|shipping|freight|transport|marine|rail/],
  ["Financial services", /financ|bank|payment|insur|mortgage|lending|fintech/],
  ["Consumer and retail", /consumer|retail|apparel|cosmetic|beauty|e-commerce|ecommerce/],
  ["Construction and real estate", /construct|real estate|engineering|building/],
];

export function industryGroup(s: string): string {
  const x = (s || "").toLowerCase();
  if (!x || x === "unknown") return "Not stated";
  for (const [g, re] of GROUPS) if (re.test(x)) return g;
  return "Other industries";
}

// ---------- filters ----------

export type Filters = { type?: string; industry?: string; stage?: string; from?: number; to?: number };

export function parseFilters(sp: Record<string, string | string[] | undefined>): Filters {
  const one = (k: string) => (typeof sp[k] === "string" && sp[k] ? (sp[k] as string) : undefined);
  return {
    type: one("type"), industry: one("industry"),
    stage: one("stage") === "any" ? undefined : one("stage") || (Object.keys(sp).length ? undefined : "first agreement"),
    from: one("from") ? +one("from")! : undefined, to: one("to") ? +one("to")! : undefined,
  };
}

export function applyFilters(f: Filters): Contract[] {
  return contracts().filter((c) =>
    (!f.type || c.type === f.type) && (!f.industry || c.industry === f.industry) &&
    (!f.stage || c.stage === f.stage) && (!f.from || c.year >= f.from) && (!f.to || c.year <= f.to));
}

export function options() {
  const cs = contracts();
  const count = (k: keyof Contract) => {
    const m = new Map<string, number>();
    for (const c of cs) m.set(String(c[k]), (m.get(String(c[k])) || 0) + 1);
    return [...m.entries()].sort((a, b) => b[1] - a[1]);
  };
  return { types: count("type"), industries: count("industry"), stages: count("stage") };
}

// ---------- aggregation ----------

export type Stat = {
  field: Field; n: number; total: number; present: number;
  redacted: number; elsewhere: number;
  buckets: [string, number][];       // categorical / boolean shares (excludes redacted / elsewhere)
  nums: number[];                    // parsed numbers
  median?: number; p25?: number; p75?: number; common: [number, number][];
  holders: [string, number][];
  examples: { id: number; company: string; filed: string; link: string; raw: string; holder: string | null }[];
};

function q(sorted: number[], p: number) {
  const i = (sorted.length - 1) * p;
  const lo = Math.floor(i), hi = Math.ceil(i);
  return sorted[lo] + (sorted[hi] - sorted[lo]) * (i - lo);
}

export function stat(field: Field, rows: Contract[], exampleOf?: string): Stat {
  const buckets = new Map<string, number>(), holders = new Map<string, number>();
  const nums: number[] = [];
  let n = 0, redacted = 0, elsewhere = 0;
  const examples: Stat["examples"] = [];
  for (const c of rows) {
    const v = c.v[field.name];
    if (!v) continue;
    n++;
    const [b, num, h, raw] = v;
    if (b === "redacted") { redacted++; continue; }
    if (b === "in another document") { elsewhere++; continue; }
    if (num !== null && num !== undefined && isFinite(num)) nums.push(num);
    else if (b) buckets.set(b, (buckets.get(b) || 0) + 1);
    if (h) holders.set(h, (holders.get(h) || 0) + 1);
    if (examples.length < 12 && (!exampleOf || b === exampleOf))
      examples.push({ id: c.id, company: c.company, filed: c.filed, link: c.link, raw, holder: h });
  }
  nums.sort((a, b) => a - b);
  const cm = new Map<number, number>();
  for (const x of nums) cm.set(x, (cm.get(x) || 0) + 1);
  const isNumeric = field.value_type !== "categorical" && field.value_type !== "boolean";
  // numeric fields: parsed numbers are the distribution; leftover buckets ("stated" etc.) are notes
  return {
    field, n, total: rows.length, present: n - redacted - elsewhere, redacted, elsewhere,
    buckets: [...buckets.entries()].sort((a, b) => b[1] - a[1]),
    nums,
    median: nums.length ? q(nums, 0.5) : undefined,
    p25: nums.length ? q(nums, 0.25) : undefined,
    p75: nums.length ? q(nums, 0.75) : undefined,
    common: [...cm.entries()].sort((a, b) => b[1] - a[1]).slice(0, isNumeric ? 5 : 0),
    holders: [...holders.entries()].sort((a, b) => b[1] - a[1]),
    examples,
  };
}

// Fields worth showing: structured values only (no free-text scope descriptions)
export function shownFields(): Field[] {
  return schema().fields.filter((f) => !["text", "date"].includes(f.value_type) &&
    !["document_type", "parties_and_roles"].includes(f.name));
}

// ---------- term sheet ----------

export const TERM_SHEET: string[] = [
  "exclusivity", "volume_commitment_type", "order_mechanism", "forecast_horizon", "binding_forecast_period",
  "delivery_terms", "title_and_risk_transfer", "inspection_rejection_period", "deemed_acceptance",
  "initial_term_length", "renewal_mechanism", "renewal_term_length", "non_renewal_notice_days",
  "termination_for_convenience", "termination_notice_days", "breach_cure_period_days", "termination_payment_basis",
  "pricing_basis", "price_adjustment_mechanism", "price_increase_cap", "payment_terms_days", "late_payment_interest",
  "invoicing_frequency", "most_favoured_customer",
  "warranty_scope", "warranty_period", "warranty_remedy", "liability_cap_basis", "consequential_damages_exclusion",
  "indemnification", "ip_ownership", "audit_right", "insurance_requirement", "confidentiality_survival_period",
  "assignment_restriction", "change_of_control", "force_majeure", "governing_law", "dispute_resolution",
];

export type Term = {
  field: Field; n: number; total: number; prevalence: number;
  typical: string; share: number | null; range?: string; holder?: string;
  cites: { id: number; company: string; filed: string; link: string; raw: string }[];
};

export function termSheet(rows: Contract[]): Term[] {
  const byName = new Map(schema().fields.map((f) => [f.name, f]));
  const out: Term[] = [];
  for (const name of TERM_SHEET) {
    const field = byName.get(name);
    if (!field) continue;
    const s = stat(field, rows);
    if (s.n === 0) continue;
    const prevalence = s.n / rows.length;
    let typical = "", share: number | null = null, range: string | undefined, key: string | undefined;
    if (s.nums.length >= Math.max(3, s.buckets.reduce((a, b) => a + b[1], 0))) {
      typical = fmtNum(field, s.median!);
      if (s.nums.length >= 4) range = `${fmtNum(field, s.p25!)} – ${fmtNum(field, s.p75!)}`;
      share = null;
    } else if (s.buckets.length) {
      const named = s.buckets.filter(([b]) => !["other", "unstated", "unclear", "stated"].includes(b));
      if (!named.length) continue;
      const [b, k] = named[0];
      const tot = s.buckets.reduce((a, x) => a + x[1], 0);
      typical = plainValue(label(b));
      share = k / tot;
      key = b;
    } else continue;
    const hs = s.holders.filter(([h]) => h !== "not_applicable");
    const htot = hs.reduce((a, x) => a + x[1], 0);
    const holder = field.record_holder && htot >= 3 ? `${label(hs[0][0])} (${Math.round((100 * hs[0][1]) / htot)}%)` : undefined;
    const cites = (key ? stat(field, rows, key).examples : s.examples)
      .filter((e) => !key || true).slice(0, 3)
      .map(({ id, company, filed, link, raw }) => ({ id, company, filed, link, raw }));
    out.push({ field, n: s.n, total: rows.length, prevalence, typical, share, range, holder, cites });
  }
  return out;
}

export const MIN_N = 30;

// Fields under 90% in the 50-contract hand check (reports/hand-check-50.md): shown with a caveat
export const CHECK_SOURCE = new Set(["specifications_reference", "unit_price_or_rate", "delivery_terms",
  "expense_reimbursement", "pricing_basis", "performance_site"]);

// ---------- plain-English names for filters ----------

export const TYPE_PLAIN: Record<string, string> = {
  supply_and_manufacturing: "Supply and manufacturing",
  management_and_professional_services: "Professional services",
  distribution_and_reseller: "Distribution and resale",
  none_fit: "Other deals",
  facility_and_hosting_services: "Facilities and hosting",
  construction_epc_services: "Construction and engineering",
  ip_license_and_co_development: "Licensing and joint development",
  raw_material_supply: "Raw material supply",
  financial_processing_services: "Payment and financial processing",
  equipment_purchase: "Equipment purchase",
  power_and_energy_supply: "Power and energy supply",
  strategic_alliance_joint_development: "Strategic alliances",
  transition_services: "Transition services",
  sales_agent_representation: "Sales agents",
};
export const typePlain = (t?: string) => (t ? TYPE_PLAIN[t] || label(t) : "All deals");

export const STAGE_PLAIN: Record<string, string> = {
  "first agreement": "First deal with this supplier",
  "later agreement": "New deal with an existing supplier",
  amendment: "Change to an existing deal",
  "order or SOW": "Order under a master deal",
};
export const stagePlain = (s?: string) => (s ? STAGE_PLAIN[s] || label(s) : "Any stage");

// Plain names for findings' evidence levels
export const TIER_PLAIN: Record<string, [string, string]> = {
  Measured: ["Holds up", "yes"],
  Observed: ["Seen, not counted", ""],
  Lead: ["Unconfirmed", ""],
  "Not borne out": ["Doesn't hold up", "no"],
};

// Plain names for the terms people see most; other fields fall back to label()
const TERM_PLAIN: Record<string, string> = {
  volume_commitment_type: "Minimum purchase commitment", order_mechanism: "How orders are placed",
  forecast_horizon: "How far ahead you forecast", binding_forecast_period: "Binding part of the forecast",
  title_and_risk_transfer: "When ownership and risk pass", inspection_rejection_period: "Time to inspect and reject",
  deemed_acceptance: "Silence counts as acceptance", initial_term_length: "Length of the first term",
  renewal_mechanism: "How it renews", renewal_term_length: "Length of each renewal",
  non_renewal_notice_days: "Notice to stop a renewal", termination_for_convenience: "Right to leave without a reason",
  termination_notice_days: "Notice to leave", breach_cure_period_days: "Time to fix a breach",
  termination_payment_basis: "What you pay when you leave", pricing_basis: "How the price is set",
  price_adjustment_mechanism: "How prices change", price_increase_cap: "Cap on price increases",
  payment_terms_days: "Days to pay an invoice", late_payment_interest: "Interest on late payments",
  invoicing_frequency: "How often you're billed", most_favoured_customer: "Best-price promise",
  warranty_scope: "What the warranty covers", warranty_period: "How long the warranty lasts",
  warranty_remedy: "What the supplier must do if it fails", liability_cap_basis: "Limit on damages",
  consequential_damages_exclusion: "No claims for indirect losses", indemnification: "Who covers claims from others",
  ip_ownership: "Who owns new inventions", audit_right: "Right to check the books",
  insurance_requirement: "Insurance each side must carry", confidentiality_survival_period: "How long secrets stay secret",
  assignment_restriction: "Limits on handing the contract to someone else", change_of_control: "What happens if a company is sold",
  force_majeure: "Events outside anyone's control", governing_law: "Which state's or country's law applies",
  dispute_resolution: "How disputes are settled",
};
export const termName = (f: string) => TERM_PLAIN[f] || label(f);

// ---------- the home page's paper term sheet ----------

export type SheetTerm = { name: string; label: string; typical: string; prevalence: number; share: number | null; check: boolean;
  cites: { id: number; company: string; filed: string; link: string; raw: string }[] };
export type Sheet = { type: string; industry: string; n: number; stage: string; widened: string[];
  sections: { key: string; label: string; terms: SheetTerm[] }[] };

// The most common terms per section for one deal type and industry, from first deals where there are enough.
export function sheetFor(type?: string, industry?: string, perSection = 3): Sheet {
  const f: Filters = { type: type || undefined, industry: industry || undefined, stage: "first agreement" };
  const widened: string[] = [];
  let rows = applyFilters(f);
  if (rows.length < MIN_N) { widened.push("every stage"); f.stage = undefined; rows = applyFilters(f); }
  const terms = termSheet(rows);
  const sections = Object.keys(SECTION_LABEL).map((key) => ({
    key, label: SECTION_LABEL[key],
    terms: terms.filter((t) => t.field.section === key).sort((a, b) => b.prevalence - a.prevalence).slice(0, perSection)
      .map((t) => ({ name: t.field.name, label: termName(t.field.name), typical: t.typical, prevalence: t.prevalence, share: t.share, check: CHECK_SOURCE.has(t.field.name), cites: t.cites })),
  }));
  return { type: type || "", industry: industry || "", n: rows.length, stage: f.stage || "", widened, sections };
}

// Plain words for values that are codes, acronyms or contract jargon
const VALUE_PLAIN: Record<string, string> = {
  "DDP": "Supplier delivers, duties paid", "EXW": "Buyer collects from the supplier", "FCA": "Supplier hands goods to the buyer's carrier",
  "FOB": "Supplier loads the goods for shipping", "Named delivery point without incoterm": "Delivered to a named place",
  "Buyer owns new IP": "Buyer owns new inventions", "Supplier owns new IP": "Supplier owns new inventions",
  "Each retains existing IP only": "Each keeps what it already owned", "Joint ownership": "Owned jointly",
  "IP infringement only": "Only claims of copying", "Product liability and IP": "Harm from the product, and copying",
  "Breach negligence or misconduct": "Breach, carelessness or misconduct", "Broad third party claims": "Most claims from others",
  "Buyer election": "Buyer chooses", "Buyer retains title throughout": "Buyer owns the goods throughout",
  "Conformance and free from defects": "Matches the specifications, no defects",
  "Consent required": "Needs the other side's consent", "Consent required except affiliates or successors": "Needs consent, except within the company group",
  "Assignment permitted on change of control": "Allowed if a company is sold",
  "Consequential and lost profits excluded": "No indirect losses or lost profits", "Consequential excluded lost profits not mentioned": "No indirect losses",
  "Contract or order value": "The contract or order value", "Cost pass through": "Supplier passes on its cost changes",
  "Cost plus": "Cost plus a markup", "Courts": "In court", "Arbitration": "Private arbitration",
  "Escalation or mediation then arbitration": "Talks first, then private arbitration", "Escalation or mediation then courts": "Talks first, then court",
  "Exchange rate adjustment": "Moves with exchange rates", "Exclusive appointment in territory or field": "Exclusive in a region or market",
  "Exclusive purchase from supplier": "Buyer buys only from this supplier", "Exclusive supply to buyer": "Supplier sells only to this buyer",
  "Fees paid in period": "Fees paid over a set period", "Multiple of fees": "A multiple of the fees",
  "Financial and quality": "Financial and quality records", "Fixed amount": "A fixed dollar amount", "Fixed no adjustment": "Fixed, no changes",
  "Good faith renegotiation": "Renegotiated in good faith", "Index linked": "Tied to a price index", "Index or market linked": "Tied to an index or market price",
  "Limited to specific orders or services": "Only certain orders or services", "Milestone based": "Paid at milestones", "Milestone or staged": "Paid in stages",
  "Mutual written extension": "Both agree in writing", "No cap": "No limit", "No warranty as is": "No warranty, sold as is",
  "Non cancellable costs and work done": "Work done and costs already committed", "Non exclusive": "Not exclusive",
  "Notice only": "Just give notice", "Only after initial period": "Only after the first term",
  "Payment obligations excused": "Payment pauses too", "Payment obligations not excused": "Payment is still due", "Silent on payment": "Says nothing about payment",
  "People's Republic of China": "China", "Republic of Korea": "South Korea",
  "Periodic review or renegotiation": "Reviewed from time to time", "Quality or facility": "Quality or site visits",
  "Regulated tariff": "A regulated rate", "Remaining commitment or fees": "The rest of the commitment",
  "Reperformance": "Redo the work", "Requirements": "Buyer buys what it needs", "Revenue share royalty or commission": "A share of revenue",
  "Split by category": "Depends on the kind of claim", "Statements of work or task orders": "Statements of work",
  "Subject to fee or wind down": "With a fee or wind-down", "Supplier price list on notice": "Supplier's price list, with notice",
  "Take or pay": "Pay even if you don't take delivery", "Termination right": "Right to end the contract", "Tiered or segmented price": "Price tiers",
  "Time and materials": "Hourly rates plus materials", "Title and non infringement only": "Only clean ownership, no copying",
  "Title and risk pass at different points": "Ownership and risk pass at different times", "Unconditional": "Any time, no conditions",
  "Workmanlike performance of services": "Work done to a professional standard", "Automatic renewal": "Renews automatically",
  "At delivery to destination": "On delivery", "At shipment or origin": "When shipped", "Accrued amounts only": "Only what's already owed",
  "Minimum quantity": "A minimum quantity", "Sole or preferred supplier": "Sole or preferred supplier",
};
export const plainValue = (s: string) => VALUE_PLAIN[s] || s;
