import { useState, type ReactNode } from "react";
import { Download, Printer, Check, ChevronRight, Trash2 } from "lucide-react";
import { download, type Observation } from "./domain";
import "./ecosystem.css";

const formats = {
  capa: "capa · static JSON",
  yara: "YARA-X · local file",
  trufflehog: "TruffleHog · JSON / JSONL",
  webcheck: "Web Check · headers JSON",
  osquery: "osquery · file hashes",
  velociraptor: "Velociraptor · file hashes",
  otlp: "OpenTelemetry · OTLP traces",
  opa: "OPA · decision log",
  zeek: "Zeek · HTTP records",
  suricata: "Suricata · EVE records",
};
type Tool = keyof typeof formats;
export type Attachment = {
  tool: Tool;
  event: string;
  content: string;
  version?: string;
  sha256?: string;
};
type Imported = {
  tool: Tool;
  slot: number;
  event: string;
  state: string;
  sha256?: string;
  version?: string;
  bytes?: number;
  issue?: string;
  binding?: string;
  facts?: Record<string, unknown>;
};
type Match = {
  rule: string;
  title: string;
  level: string;
  fields: string[];
  slots: number[];
  events: string[];
  recommendation: string;
  techniques: string[];
  source: Record<string, string>;
};
export type EvidenceSet = {
  imports: Imported[];
  matches: Match[];
  shared_files: string[];
  techniques: string[];
  manifest: string;
  sigma: { state: string; rules: number; engine?: string; sha256?: string };
};
type Finding = {
  status: string;
  data: {
    title: string;
    description: string;
    summary: string;
    recommendation: string;
    affected_components: string[];
    references: string[];
  };
};
export type Phase = {
  key: string;
  input: number;
  output?: number;
  ms?: number;
};
export type ToolRun = {
  stages: Phase[];
  ecosystem: EvidenceSet;
  finding: Finding;
};

export async function streamRun<T>(
  job: object,
  signal: AbortSignal,
  progress: (rows: Phase[]) => void,
  protect: boolean | "range" = false,
) {
  const response = await fetch(
    protect === "range"
      ? "/api/range/run"
      : protect
        ? "/api/protect/analyze"
        : "/api/pipeline/live",
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(protect ? { "X-Hellix": "protect" } : {}),
      },
      body: JSON.stringify(job),
      signal,
    },
  );
  if (!response.ok)
    throw Error((await response.json()).detail || "Pipeline unavailable");
  if (!response.body) throw Error("Missing response");
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buf = "";
  const rows: Phase[] = [];
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += value;
    let i;
    while ((i = buf.indexOf("\n")) >= 0) {
      const m = JSON.parse(buf.slice(0, i));
      buf = buf.slice(i + 1);
      if (m.error) throw Error(m.error);
      if (m.result) return m.result as T;
      if (m.phase) rows.push({ key: m.phase, input: m.input });
      if (m.stage) rows[rows.length - 1] = m.stage;
      progress([...rows]);
    }
  }
  throw Error("Incomplete investigation stream.");
}

export function Attach({
  events,
  items,
  change,
}: {
  events: Observation[];
  items: Attachment[];
  change: (rows: Attachment[]) => void;
}) {
  const [tool, setTool] = useState<Tool>("capa"),
    [id, setId] = useState(events[0].id);
  const [version, setVersion] = useState("");
  const [error, setError] = useState(""),
    [pending, setPending] = useState(false);
  async function attach(file: File) {
    setPending(true);
    setError("");
    try {
      const bytes = items.reduce(
        (n, i) =>
          n +
          (i.tool === "yara"
            ? atob(i.content).length
            : new TextEncoder().encode(i.content).length),
        file.size,
      );
      if (!file.size || bytes > 4194304 || items.length >= 16)
        throw Error("Select up to 16 reports totaling 4 MiB.");
      const data = new Uint8Array(await file.arrayBuffer());
      let content = "";
      if (tool === "yara") {
        let binary = "";
        for (let p = 0; p < data.length; p += 16384)
          binary += String.fromCharCode(...data.subarray(p, p + 16384));
        content = btoa(binary);
      } else
        content = new TextDecoder("utf-8", {
          fatal: true,
          ignoreBOM: true,
        }).decode(data);
      const declared = tool === "yara" ? "" : version.trim();
      if (declared && !/^[vV]?[0-9]{1,4}(\.[0-9]{1,5}){0,3}$/.test(declared))
        throw Error("Use a numeric tool version, e.g. 1.2.3.");
      const hash = new Uint8Array(await crypto.subtle.digest("SHA-256", data));
      const sha256 = Array.from(hash, (b) =>
        b.toString(16).padStart(2, "0"),
      ).join("");
      change([
        ...items,
        { tool, event: id, content, sha256, version: declared || undefined },
      ]);
      setVersion("");
    } catch (e) {
      setError(String(e));
    } finally {
      setPending(false);
    }
  }
  return (
    <details className="toolAttach">
      <summary>Attach tool evidence · {items.length}</summary>
      <p>
        Use approved local exports. Files go only to this workstation. Prefer
        masked reports. Attachments cannot establish impact.
      </p>
      <label>
        Format
        <select
          value={tool}
          onChange={(e) => {
            setTool(e.target.value as Tool);
            setVersion("");
          }}
        >
          {Object.entries(formats).map(([key, label]) => (
            <option key={key} value={key}>
              {label}
            </option>
          ))}
        </select>
      </label>
      <label>
        Link to event
        <select value={id} onChange={(e) => setId(e.target.value)}>
          {events.map((e) => (
            <option key={e.id} value={e.id}>
              {e.id} · {e.kind}
            </option>
          ))}
        </select>
      </label>
      {tool !== "yara" && (
        <label>
          Tool version (optional)
          <input
            value={version}
            placeholder="1.2.3"
            maxLength={24}
            onChange={(e) => setVersion(e.target.value)}
          />
        </label>
      )}
      <input
        aria-label="Tool evidence file"
        type="file"
        disabled={pending}
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) void attach(f);
          e.target.value = "";
        }}
      />
      {error && <p role="alert">{error}</p>}
      {items.map((v, i) => (
        <div className="pipeRow" key={i}>
          <small>
            {v.tool} · {v.event}
          </small>
          <button
            aria-label={"Remove attachment " + (i + 1)}
            onClick={() => change(items.filter((_, j) => j !== i))}
          >
            <Trash2 size={14} />
          </button>
        </div>
      ))}
    </details>
  );
}

const stages: Record<string, string[]> = {
  intake: [
    "Intake",
    "sources",
    "events",
    "Read the snapshot and check the origin of its records.",
  ],
  policy: [
    "Verification",
    "events",
    "transactions",
    "Separate a warning from evidence that an action took effect.",
  ],
  agent: [
    "Investigator",
    "focus events",
    "source reads",
    "Choose a source, check signatures and try removing each source.",
  ],
  tools: [
    "Detection rules",
    "attachments",
    "matches",
    "Compare the transaction and attached reports with local Sigma rules.",
  ],
  flows: [
    "Rare flows",
    "flows",
    "reviews",
    "Only an independently audited group can produce review suggestions.",
  ],
  behavior: [
    "Behavior",
    "events",
    "links and steps",
    "Look for earlier signed activity involving the same identities.",
  ],
  intent: [
    "Intent",
    "intent events",
    "checks and leads",
    "Compare approvals with execution, business evidence and inventories.",
  ],
  models: [
    "Request models",
    "requests",
    "scores",
    "Score visible paths and numerical request shapes when available.",
  ],
  review: [
    "Final review",
    "transactions",
    "policy citations",
    "Recheck the conclusion and its citations against the original events.",
  ],
};
export function Architecture({ rows }: { rows: Phase[] }) {
  const [selected, set] = useState("");
  const row = rows.find((t) => t.key === selected) ?? rows.at(-1);
  if (!row) return null;
  const [title, left, right, description] = stages[row.key];
  return (
    <div className="stageBoard">
      <div className="stageGrid">
        {rows.map((s, i) => (
          <button
            key={s.key}
            aria-pressed={s.key === row.key}
            data-state={
              s.ms === undefined ? "running" : s.output ? "done" : "empty"
            }
            onClick={() => set(s.key)}
          >
            <code>{String(i + 1).padStart(2, "0")}</code>
            <strong>{stages[s.key][0]}</strong>
            {s.ms === undefined ? (
              <small>Running…</small>
            ) : (
              <small>
                {s.output} {stages[s.key][2]}
              </small>
            )}
          </button>
        ))}
      </div>
      <div className="stageNote">
        <div className="line">
          <strong>{title}</strong>
          <code>{row.ms === undefined ? "In progress" : row.ms + " ms"}</code>
        </div>
        <p>{description}</p>
        <div className="toolLine">
          {row.input} {left}
          <ChevronRight size={14} />
          {row.output ?? "…"} {right}
        </div>
      </div>
    </div>
  );
}

function Recipe({ events }: { events: Observation[] }) {
  const [origin, setOrigin] = useState("");
  const [input, setInput] = useState("Hello%20Hellix");
  const [steps, setSteps] = useState<string[]>(["URL decode"]);
  const [next, setNext] = useState("From Base64");
  let value = input;
  const history = [];
  for (const name of steps) {
    try {
      if (name === "URL decode") value = decodeURIComponent(value);
      else if (name === "From Base64")
        value = new TextDecoder("utf8", { fatal: true }).decode(
          Uint8Array.from(atob(value), (x) => x.charCodeAt(0)),
        );
      else {
        const hex = value.replace(/\s/g, "");
        if (!/^(?:[0-9a-fA-F]{2})+$/.test(hex)) throw Error();
        value = new TextDecoder("utf8", { fatal: true }).decode(
          Uint8Array.from(hex.match(/../g)!, (n) => parseInt(n, 16)),
        );
      }
      history.push(value);
    } catch {
      history.push("Invalid input for " + name);
      break;
    }
  }
  return (
    <details className="recipe">
      <summary>Decode a value locally</summary>
      <p>
        CyberChef-style text operations. Use non-sensitive input. This
        scratchpad stays in the browser and is excluded from reports.
      </p>
      <label>
        Start from
        <select
          aria-label="Recipe source"
          value={origin}
          onChange={(e) => {
            const id = e.target.value;
            setOrigin(id);
            setInput(events.find((v) => v.id === id)?.detail ?? "");
          }}
        >
          <option value="">Manual text</option>
          {events.map((v) => (
            <option key={v.id} value={v.id}>
              {v.id} · {v.kind}
            </option>
          ))}
        </select>
      </label>
      <textarea
        aria-label="Recipe input"
        maxLength={4096}
        value={input}
        onChange={(e) => {
          setInput(e.target.value);
          setOrigin("");
        }}
      />
      {history.map((v, i) => (
        <div className="pipeRow" key={i}>
          <strong>{steps[i]}</strong>
          <code>{v}</code>
        </div>
      ))}
      <div className="toolLine">
        <select
          aria-label="Decode operation"
          value={next}
          onChange={(e) => setNext(e.target.value)}
        >
          {["URL decode", "From Base64", "From Hex"].map((o) => (
            <option key={o}>{o}</option>
          ))}
        </select>
        <button
          className="default"
          disabled={steps.length >= 4}
          onClick={() => setSteps([...steps, next])}
        >
          Add step
        </button>
        <button className="default" onClick={() => setSteps([])}>
          Clear steps
        </button>
      </div>
    </details>
  );
}

export function Tools({
  run,
  events,
  cite,
}: {
  run: ToolRun;
  events: Observation[];
  cite: (id: string) => ReactNode;
}) {
  const d = run.ecosystem;
  const count = (k: string) => d.imports.filter((x) => x.state === k).length;
  return (
    <div className="toolView">
      <div className="line">
        <h3>Rule and artifact review</h3>
        <small>
          {d.sigma.rules} local rules · {d.sigma.state}
        </small>
      </div>
      <p>
        {count("accepted")} accepted · {count("rejected")} rejected ·{" "}
        {count("duplicate")} duplicates · {d.shared_files.length} shared file{" "}
        {d.shared_files.length === 1 ? "digest" : "digests"}
      </p>
      <p>
        Rules suggest checks. A file digest can link reports without proving
        execution. ATT&amp;CK tags describe possible techniques.
      </p>
      <div className="toolLine">
        <button
          className="default"
          onClick={() =>
            download(
              "tool-manifest.json",
              JSON.stringify(
                { manifest: d.manifest, sigma: d.sigma, imports: d.imports },
                null,
                2,
              ),
            )
          }
        >
          <Download size={15} />
          Export manifest
        </button>
      </div>
      {d.imports.map((x) => (
        <details key={x.slot}>
          <summary>
            {x.slot}. {formats[x.tool]} · {x.state}
          </summary>
          {x.state === "accepted" ? (
            <>
              <p>
                {x.binding} · {x.bytes} bytes · version {x.version}
              </p>
              {cite(x.event)}
              <code>SHA-256 {x.sha256}</code>
              <pre>{JSON.stringify(x.facts, null, 2)}</pre>
            </>
          ) : (
            <p>
              {x.state === "duplicate"
                ? "Only the first copy counted."
                : x.issue + " This input was excluded."}
            </p>
          )}
        </details>
      ))}
      <h3>{d.matches.length} rule matches</h3>
      {d.matches.map((m) => (
        <div className="ruleCard" key={m.rule}>
          <div className="toolLine">
            <small className="ruleLevel">{m.level}</small>
            <strong>{m.title}</strong>
          </div>
          <p>{m.recommendation}</p>
          <div className="pipeLinks">{m.events.map(cite)}</div>
          <small>
            {m.slots.length > 0 && "Attachments " + m.slots.join(", ") + " · "}
            {m.fields.join(" + ")} · {m.rule}
          </small>
        </div>
      ))}
      {d.techniques.length > 0 && (
        <div className="toolLine">
          ATT&amp;CK{" "}
          {d.techniques.map((k) => (
            <a
              key={k}
              rel="noreferrer"
              target="_blank"
              href={
                "https://attack.mitre.org/techniques/" +
                k.replace(".", "/") +
                "/"
              }
            >
              {k}
            </a>
          ))}
        </div>
      )}
      <Recipe events={events} />
      <details>
        <summary>Technical details</summary>
        <p>
          pySigma {d.sigma.engine} · Exact selection fields on normalized
          observations
        </p>
        <code>Rules · {d.sigma.sha256}</code>
        <code>Import manifest · {d.manifest}</code>
      </details>
    </div>
  );
}

export function ReportExport({
  run,
  children,
}: {
  run: ToolRun;
  children?: ReactNode;
}) {
  const doc = run.finding.data;
  return (
    <div className="exportView">
      <div className="toolLine">
        <button
          className="default"
          onClick={() =>
            download("finding.json", JSON.stringify(run.finding, null, 2))
          }
        >
          <Download size={15} />
          SysReptor JSON
        </button>
        <button className="default" onClick={() => window.print()}>
          <Printer size={15} />
          Print / PDF
        </button>
      </div>
      <p>
        Review before sharing. Component and event IDs are replaced with stable
        references. No upload is performed.
      </p>
      <article className="safeReport">
        <small>CERBERUS HELLIX / REVIEW DRAFT</small>
        {children}
        <h2>{doc.title}</h2>
        <p>{doc.summary}</p>
        <h3>Evidence and limitations</h3>
        <p>{doc.description}</p>
        <h3>Recommended checks</h3>
        <p>{doc.recommendation}</p>
        <small>Component · {doc.affected_components.join(", ")}</small>
        {doc.references.map((x) => (
          <p key={x}>{x}</p>
        ))}
      </article>
    </div>
  );
}

export function ToolSummary({ run, show }: { run: ToolRun; show: () => void }) {
  const d = run.ecosystem;
  return (
    <button className="toolSummary" onClick={show}>
      <Check size={16} />
      <span>
        {d.matches.length} local rule matches · {d.imports.length} attachments
      </span>
      <ChevronRight size={15} />
    </button>
  );
}
