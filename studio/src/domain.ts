export type Observation = {
  id: string;
  at: string;
  transaction: string;
  service: string;
  kind: string;
  detail: string;
  trace?: string;
  resource?: string;
  origin?: string;
  origin_group?: string;
  principal?: string;
  operation?: string;
  change_id?: string;
  source: string;
};
export type SelectRecord = {
  quality?: {
    status: string;
    used: boolean;
    final: string;
    low: number;
    high: number;
    after: number;
    support: number;
  };
  status: string;
  initial?: string;
  final: string;
  prior?: number;
  entropy?: number;
  lower?: number;
  upper?: number;
  support?: number;
  method?: string;
  gain?: number;
  recommend?: boolean;
  after?: number;
  after_low?: number;
  after_high?: number;
  reply?: string;
  issuer?: string;
};
export type ContactRecord = {
  stage: string;
  decision: string;
  reason: string;
  first: boolean;
  appraisal?: string;
  proof?: boolean;
  binding?: string;
  relationship?: string;
  path?: string[];
  timeline?: { action: string; at: string }[];
  checks?: Record<string, string>;
};
export type ContextRecord = {
  contact?: ContactRecord;
  selective?: SelectRecord;
  transfer?: {
    score: number;
    cutoff: number;
    alternate: number;
    first: boolean;
    flag: boolean;
  };
  state: string;
  directory: string;
  device: string;
  first?: boolean;
  review?: boolean;
  points?: number;
  age_seconds?: number;
  others?: number;
  directory_issuer?: string;
  device_issuer?: string;
  managed?: boolean | null;
  compliant?: boolean | null;
  binding?: string;
  factor?: string;
  privileged?: boolean;
  graph_flag?: boolean | null;
  reasons?: Record<string, number>;
};
type Terms = {
  verb: string;
  recipient: string;
  resource: string;
  purpose: string;
  unit: string;
  quantity: number;
};
type ControlFinding = {
  pair: string[];
  root: string;
  kind: string;
  paths?: string[][];
};
type Grade = {
  cases: number;
  errors: number;
  recent_errors: number;
  vote: string;
};
export type Coordination = {
  decision: string;
  reason: string;
  new_conflict: boolean;
  graph: {
    state: string;
    links?: { subject: string; parent: string; kind: string }[];
    conflicts?: ControlFinding[];
    dependencies?: ControlFinding[];
  };
  panel: {
    state: string;
    consensus?: Record<string, string>;
    reports?: {
      issuer: string;
      status: string;
      grades?: Record<string, Grade>;
    }[];
  };
  reversals: {
    role: string;
    actor: string;
    prior: string;
    prior_case: string;
    earlier_role: string;
  }[];
};
export type Lineage = {
  decision: string;
  reason: string;
  truncated: boolean;
  cycles: { role: string; actors: string[]; cases: string[] }[];
  panel: {
    state: string;
    groups: number;
    valid: number;
    matches: number;
    divided: boolean;
    adverse: Record<string, number>;
    conflicts: { pair: string[]; root: string; votes: number }[];
    reports: {
      issuer: string;
      group: string | null;
      status: string;
      roots?: string[];
      as_of?: string;
      map?: string;
      grades?: Record<string, string>;
    }[];
  };
};
export type Transparency = {
  decision: string;
  reason: string;
  loss: string;
  alert: boolean;
  log: LogStatus;
  sequence?: number;
  head?: string;
  witnesses?: string[];
  issuers?: string[];
  registered?: number;
  present?: number;
  absent?: string[];
  lost?: string[];
  late?: string[];
  changed?: string[];
  adverse?: string[];
};
export type IntentRecord = {
  transparency?: Transparency;
  lineage?: Lineage;
  coordination?: Coordination;
  legitimacy?: {
    decision: string;
    reason: string;
    possible_deception: boolean;
    checks: Record<string, string>;
    requisition?: string;
    overlap: string[][];
    signals: string[];
    conflicts: Record<string, string>;
  };
  business?: {
    order?: string;
    supplier?: string;
    expected_supplier?: string;
    expected?: Terms;
    revision?: number;
    issued?: string;
    holder?: string;
    decision: string;
    reason: string;
    owner: string;
    mandate: string;
    conflicts: string[];
    delta?: string[];
    possible_misled: boolean;
  };
  id: string;
  first: boolean;
  decision: string;
  reason: string;
  login?: string;
  sequence?: number;
  checks?: Record<string, string>;
  confirmed?: Terms;
  requested?: Terms;
  consent?: string;
  permission?: string;
  consent_delta?: string[];
  policy_delta?: string[];
  spent?: number;
  maximum?: number;
  limit?: number;
  policy?: string;
  receipt: { state: string; executed?: Terms; fields?: string[] };
};
export type Case = {
  intent?: IntentRecord[];
  id: string;
  service: string;
  verdict: string;
  graph: {
    context?: Record<string, ContextRecord>;
    inductive: Record<
      string,
      { context: string; frozen: number | null; adaptive: number | null }
    >;
    facts: { id: string; entities: Record<string, string> }[];
    links: {
      via: string;
      value: string;
      relation: string;
      current: string;
      prior: string;
      case: string;
      seconds: number;
    }[];
    patterns: {
      id: string;
      prior_denials: {
        case: string;
        id: string;
        seconds: number;
        same_principal: boolean;
      }[];
    }[];
    sequences: {
      ids: string[];
      simultaneous: number;
      gap: string;
      novel: boolean;
      shared: boolean;
      cold: boolean;
      scores: Record<string, { surprise: number; tail: boolean }>;
    }[];
  };
  reason: string;
  next: string;
  verification: {
    profile: "sample" | "local";
    records: Record<string, string>;
    conflicts: string[];
    checks: Record<string, boolean>;
    missing: string[];
  };
  signals: {
    id: string;
    score: number;
    trees: number;
    cnn: number;
    review: boolean;
    disagree: boolean;
  }[];
  support: string[];
  events: Observation[];
};
export type Model = {
  state: string;
  version?: string;
  threshold?: number;
  scored?: number;
  review?: number;
  shape: {
    state: string;
    scored?: number;
    review?: number;
    drift?: {
      state: string;
      groups?: number;
      features?: Record<string, number>;
    };
  };
  disagreements: number;
};
type LogStatus = {
  service?: string;
  state: string;
  head?: string;
  entries?: number;
  missing_actions?: number;
  unlogged_actions?: number;
  binding_mismatches?: number;
};
export type Recovery = {
  anchors: Record<string, string>;
  log_head: string | null;
  service: string;
  verified_sources: number;
  items: {
    id: string;
    case: string | null;
    state: string;
    sources: string[];
    logged: boolean;
    delivered: boolean;
  }[];
  check?: {
    strategy: string;
    batch?: {
      size: number;
      audited: number;
      targeted: number;
      background: number;
      candidates: number;
      remaining: number;
      errors: number;
      upper: number | null;
      upper_count: number;
      flags: string[];
      release: boolean;
      similarity: { identical: number };
      commitment: string;
    };
    resolution?: {
      service: string;
      revision: string;
      cases: number;
      score?: number;
      direction?: string;
      rules: Record<
        string,
        {
          limit: number;
          chosen: null | {
            n: number;
            upper: number;
            threshold: number;
            errors: number;
          };
        }
      >;
      monitor: Record<
        string,
        { audited: number; errors: number; stopped: boolean }
      >;
    };
    audit_head?: string | null;
    sources?: Record<
      string,
      {
        positive: number;
        negative: number;
        sensitivity: number;
        specificity: number;
        suspended: boolean;
      }
    >;
    assessment?: {
      mode: string;
      range: number[];
      pattern: number[] | null;
      read_cost: number;
      terminal_loss: number;
      reason: string;
      path: { cost: number; slot: number; projected: number }[];
    };
    id: string;
    prior: string;
    decision: string;
    reason: string;
    reads: number;
    budget: number;
    original: string | null;
    archive_recovered: string[];
    steps: {
      source: string;
      outcome: string;
      original?: boolean;
      controllers?: string[];
    }[];
  };
};
export type Report = {
  recovery?: Recovery[];
  transparency?: LogStatus[];
  behavior: {
    facts: number;
    ambiguous: number;
    links: number;
    steps: number;
    state: string;
    version?: string;
  };
  settings?: { budget: number; require_chain: boolean };
  model: Model;
  activity: {
    service: string;
    principal: string;
    operation: string;
    first: string;
    last: string;
    count: number;
    case: string;
    id: string;
  }[];
  digest: string;
  policy: string;
  cases: Case[];
};
export type Trial = {
  name: string;
  counts: Record<string, number>;
  changed: number;
  absent: number;
};
export const time = (date: string) => date.slice(11, 19);
export const tones: Record<string, string> = {
  "Impact confirmed": "red",
  "Impact suspected": "amber",
  Attempted: "amber",
  Benign: "green",
  Blocked: "blue",
  Inconclusive: "gray",
};
export const kinds: Record<string, string> = {
  session: "Session check",
  deny: "Denied",
  allow: "Allowed",
  flow: "Network flow",
  request: "Request",
  response: "Response",
  alert: "Detection",
  action: "App action",
  effect: "Audit finding",
  block: "Intervention",
  clear: "Review",
};
export async function send<T>(
  data: string,
  lab = false,
  signal?: AbortSignal,
  sample = false,
  budget = 0,
  strict = false,
  lookup?: {
    service: string;
    id: string;
    reads: number;
    unanimous: boolean;
    strategy: string;
  },
): Promise<T> {
  const res = await fetch(
    "/api/investigate?lab=" +
      lab +
      "&sample=" +
      sample +
      (budget
        ? "&agent=true&budget=" + budget + "&require_chain=" + strict
        : "") +
      (lookup
        ? "&" +
          new URLSearchParams({
            lookup_service: lookup.service,
            lookup_action: lookup.id,
            reads: String(lookup.reads),
            unanimous: String(lookup.unanimous),
            strategy: lookup.strategy,
          })
        : ""),
    {
      method: "POST",
      headers: { "Content-Type": "application/x-ndjson" },
      body: data,
      signal,
    },
  );
  if (!res.ok) throw new Error((await res.json()).detail ?? "Import failed");
  return res.json();
}
export function download(filename: string, body: string) {
  const url = URL.createObjectURL(
    new Blob([body], { type: "application/octet-stream" }),
  );
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
