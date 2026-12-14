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
  if (d >= 330 && Math.abs(d / 365 - Math.round(d / 365)) < 0.1) {
    const y = Math.round(d / 365);
    return `${y} year${y === 1 ? "" : "s"}`;
  }
  if (d >= 56 && Math.abs(d / 30.4 - Math.round(d / 30.4)) < 0.15) {
    const m = Math.round(d / 30.4);
    return `${m} month${m === 1 ? "" : "s"}`;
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
  ["Oil, gas and LNG", /oil|gas|lng|petrol|pipeline|midstream|refin/],
  ["Power, utilities and renewables", /power|electric util|utilit|solar|wind|nuclear|energy|renewable|hydrogen|battery|fuel/],
  ["Software, cloud and IT", /software|cloud|saas|information tech|it services|data center|internet|cyber|computing/],
  ["Semiconductors and electronics", /semicond|electronic|chip|optic|photon/],
  ["Crypto and digital assets", /crypto|bitcoin|digital asset|blockchain|mining host/],
  ["Aerospace, airline and defense", /aero|airline|aviation|defense|space|aircraft/],
  ["Automotive and EV", /automot|vehicle|\bev\b|truck/],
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
      typical = label(b);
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
