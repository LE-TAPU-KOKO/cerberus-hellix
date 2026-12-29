import { useEffect, useState, useRef } from "react";
import {
  ArrowUpRight,
  Download,
  Workflow,
  ListChecks,
  ShieldCheck,
  ChevronRight,
  Trash2,
} from "lucide-react";
import { download, type Observation, type Report } from "./domain";
import { read } from "./Workspace";
import "./pipeline.css";
import {
  Attach,
  Architecture,
  Tools,
  ReportExport,
  ToolSummary,
  streamRun,
  type Phase,
  type Attachment,
  type ToolRun,
} from "./Ecosystem";

type Source = {
  exercise?: { room: string; focus: string; omit: string[] };
  artifacts?: import("./Ecosystem").Attachment[];
  flows?: object;
  report: Report;
  raw: string;
  sample: boolean;
  feed?: string;
  revision?: number;
};
type Saved = {
  id: string;
  txn: string;
  service: string;
  outcome: string;
  saved: string;
  sample: number;
};
type Result = ToolRun & {
  state: string;
  case: string;
  service: string;
  profile: string;
  snapshot: string;
  saved?: string;
  digest: string;
  elapsed_ms: number;
  planner: {
    status: string;
    requested: string;
    calls: {
      tool: string;
      state: string;
      choice?: string;
      ms: number;
      tokens?: number;
    }[];
  };
  agent: {
    next: string;
    summary: string;
    citations: string[];
    unread?: string[];
    empty: string[];
    changes: { source: string; outcome: string; ids: string[] }[];
    trace: { role: string; planner: string; ids: string[]; verified: number }[];
  };
  outcome: string;
  warnings: string[];
  coverage: { version: string; name: string; count: number; state: string }[];
  brief: {
    priority: string;
    triggers: Record<string, string[]>;
    controls: {
      id: string;
      receipt: string;
      steps: { check: string; decision: string; reason: string }[];
    }[];
  };
  insights: { role: string; text: string; ids: string[] }[];
  next_checks: { id: string; text: string }[];
  queue: { case: string; priority: string; service: string }[];
  memory: {
    receipts: { snapshot: string; outcome: string }[];
    snapshots: { outcome: string; same: boolean }[];
  };
  recovery?: {
    id: string;
    decision: string;
    reason: string;
    strategy: string;
    reads: number;
  };
  flow?: {
    stage: string;
    trained: number;
    requested?: string[];
    review?: string[];
    hits: number;
  };
};
const labels: Record<string, string> = {
  offline: "Built-in · offline",
  ollama: "Ollama · local",
  cloud: "OpenAI · hosted",
};
const strategies = [
  "legacy",
  "balanced",
  "expensive",
  "urgent",
  "joint",
  "reserve",
  "recheck",
  "batch",
];

export default function Pipeline({
  data,
  autoRun,
  initial,
  inspect,
  open,
}: {
  data: Source;
  autoRun?: boolean;
  initial?: string;
  inspect: (x: Observation) => void;
  open: (s: string) => void;
}) {
  const { report } = data;
  const [focus, setFocus] = useState(initial || report.cases[0].id);
  const [budget, setBudget] = useState(8),
    [strict, setStrict] = useState(false);
  const [provider, setProvider] = useState("offline"),
    [providers, setProviders] = useState(["offline"]);
  const [action, setAction] = useState(""),
    [reads, setReads] = useState(2),
    [strategy, setStrategy] = useState("legacy");
  const [save, setSave] = useState(false),
    [file, setFile] = useState<File>();
  const [artifacts, setArtifacts] = useState<Attachment[]>(
    focus === data.exercise?.focus ? data.artifacts || [] : [],
  );
  const [progress, setProgress] = useState<Phase[]>([]);
  const [result, setResult] = useState<Result>(),
    [busy, setBusy] = useState(false);
  const [error, setError] = useState(""),
    [saved, setSaved] = useState<Saved[]>([]);
  const [tab, setTab] = useState("Findings");
  const abort = useRef<AbortController | null>(null);
  const target = report.cases.find((c) => c.id === focus)!;
  const leads =
    report.recovery
      ?.find((w) => w.service === target.service)
      ?.items.filter((item) => item.case === focus || !item.case) || [];
  function refresh() {
    read<Saved[]>("receipts")
      .then(setSaved)
      .catch(() => setError("Journal unavailable."));
  }
  useEffect(() => {
    read<{ providers: string[] }>("pipeline")
      .then((x) => setProviders(x.providers))
      .catch(() => setError("Planner settings unavailable."));
    refresh();
    if (autoRun) void run(data.sample && focus === "HX-1042");
    return () => abort.current?.abort();
  }, []);
  function clear() {
    setResult(undefined);
    setError("");
    setTab("Findings");
  }
  function choose(key: string) {
    clear();
    setArtifacts(key === data.exercise?.focus ? data.artifacts || [] : []);
    setAction("");
    setFocus(key);
  }
  function cite(id: string) {
    const e = target.events.find((e) => e.id === id);
    return e ? (
      <button key={id} className="pipeCite" onClick={() => inspect(e)}>
        {id}
      </button>
    ) : null;
  }
  async function run(demo = false) {
    setProgress([]);
    clear();
    setBusy(true);
    const controller = new AbortController();
    abort.current = controller;
    try {
      if (file && file.size > 4000000)
        throw Error("Flow transcript exceeds 4 MB.");
      const flows = file
        ? new TextDecoder("utf8", { fatal: true }).decode(
            await file.arrayBuffer(),
          )
        : data.flows;
      const uploads = demo ? await read<Attachment[]>("tool-demo") : artifacts;
      if (demo) setArtifacts(uploads);
      const job = {
        artifacts: uploads,
        ...(data.feed
          ? { stream: data.feed, revision: data.revision }
          : { raw: data.raw }),
        sample: data.sample,
        expected: report.digest,
        focus,
        budget,
        require_chain: strict,
        provider,
        remember: save,
        flows,
        lookup: action
          ? { service: target.service, action, reads, strategy }
          : undefined,
      };
      const r = await streamRun<Result>(job, controller.signal, setProgress);
      if (
        r.case !== focus ||
        r.snapshot !== report.digest ||
        (r.state === "complete" && r.outcome !== target.verdict)
      )
        throw Error("Evidence or trust changed. Refresh this investigation.");
      setResult(r);
      if (r.saved) refresh();
    } catch (e) {
      if (!controller.signal.aborted) setError(String(e));
    } finally {
      setBusy(false);
    }
  }
  async function receipt(row: Saved, remove: boolean) {
    try {
      if (remove && !window.confirm("Remove this local run receipt?")) return;
      const body = await read("receipts/" + row.id, {
        method: remove ? "DELETE" : "GET",
      });
      if (remove) refresh();
      else
        download(
          "hellix-receipt-" + row.id + ".json",
          JSON.stringify(body, null, 2),
        );
    } catch (e) {
      setError(String(e));
    }
  }
  const r = result;
  return (
    <div className="pipeline">
      <aside className="panel">
        <h3>
          <Workflow size={18} />
          Investigation settings
        </h3>
        <fieldset disabled={busy} onChange={clear}>
          <label>
            Focus transaction
            <select value={focus} onChange={(e) => choose(e.target.value)}>
              {report.cases.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.id} · {c.service}
                </option>
              ))}
            </select>
          </label>
          <label>
            Planner
            <select
              value={provider}
              onChange={(e) => setProvider(e.target.value)}
            >
              {providers.map((p) => (
                <option key={p} value={p}>
                  {labels[p]}
                </option>
              ))}
            </select>
          </label>
          {provider === "cloud" && (
            <p>
              Running sends only source names, event types and check categories
              to OpenAI. No record text or identifiers are sent.
            </p>
          )}
          <label>
            Source budget
            <select value={budget} onChange={(e) => setBudget(+e.target.value)}>
              {[1, 2, 3, 4, 5, 6, 7, 8].map((b) => (
                <option key={b} value={b}>
                  {b} source {b === 1 ? "read" : "reads"}
                </option>
              ))}
            </select>
          </label>
          <label className="checkRow">
            <input
              type="checkbox"
              checked={strict}
              onChange={(e) => setStrict(e.target.checked)}
            />
            Require all three impact sources
          </label>
          {leads.length > 0 && (
            <>
              <label>
                Recovery action
                <select
                  value={action}
                  onChange={(e) => setAction(e.target.value)}
                >
                  <option value="">Inventory only</option>
                  {leads.map((x) => (
                    <option key={x.id} value={x.id}>
                      {x.id} · {x.state}
                    </option>
                  ))}
                </select>
              </label>
              {action && (
                <div className="pipePair">
                  <label>
                    Strategy
                    <select
                      aria-label="Strategy"
                      value={strategy}
                      onChange={(e) => setStrategy(e.target.value)}
                    >
                      {strategies.map((x) => (
                        <option key={x}>{x}</option>
                      ))}
                    </select>
                  </label>
                  <label>
                    Extra reads
                    <select
                      value={reads}
                      onChange={(e) => setReads(+e.target.value)}
                    >
                      {[0, 1, 2, 3].map((i) => (
                        <option key={i}>{i}</option>
                      ))}
                    </select>
                  </label>
                </div>
              )}
            </>
          )}
          {data.exercise && (
            <p className="meta">
              Range simulation ·{" "}
              {data.flows && !file ? "Label transcript included. " : ""}
              {data.exercise.omit.length
                ? "Withheld " + data.exercise.omit.join(", ")
                : "Original replay"}
            </p>
          )}
          <Attach
            key={focus}
            events={target.events}
            items={artifacts}
            change={(rows) => {
              clear();
              setArtifacts(rows);
            }}
          />
          <details>
            <summary>Optional flow session</summary>
            <p>
              Attach a 0.20 transcript to replay its separate label and audit
              results. Flow scores cannot confirm impact.
            </p>
            <input
              aria-label="Flow transcript"
              type="file"
              accept=".json"
              onChange={(e) => setFile(e.target.files?.[0])}
            />
          </details>
          <label className="checkRow">
            <input
              type="checkbox"
              checked={save}
              onChange={(e) => setSave(e.target.checked)}
            />
            Save a local run receipt
          </label>
          <button className="primary" onClick={() => run()}>
            {busy ? "Investigating…" : "Run pipeline"}{" "}
            <ChevronRight size={16} />
          </button>
          {data.sample && focus === "HX-1042" && artifacts.length === 0 && (
            <button className="default" onClick={() => run(true)}>
              Run tool demo
            </button>
          )}
        </fieldset>
        <p>
          Only the focused transaction uses the source budget. Context checks
          use the full snapshot. No enforcement actions are available.
        </p>
        <details>
          <summary>Local receipts · {saved.length}</summary>
          {saved.map((row) => (
            <div className="pipeRow" key={row.id}>
              <div>
                <strong>{row.txn}</strong> · {row.sample ? "sample" : "local"}
                <p>
                  {row.service} · {row.outcome}
                </p>
                <small>{row.saved.slice(0, 19)} UTC</small>
              </div>
              <button
                aria-label={"Export receipt " + row.id}
                onClick={() => receipt(row, false)}
              >
                <Download size={15} />
              </button>
              <button
                aria-label={"Delete receipt " + row.id}
                onClick={() => receipt(row, true)}
              >
                <Trash2 size={15} />
              </button>
            </div>
          ))}
        </details>
      </aside>
      <section className="panel pipeOutput" aria-live="polite">
        <div className="line">
          <span className="eyebrow">
            {data.sample ? "SAMPLE" : "LOCAL"} · {target.service} / {focus}
          </span>
          <button onClick={() => open(focus)}>
            View transaction <ArrowUpRight size={15} />
          </button>
        </div>
        {error && <p role="alert">{error}</p>}
        {busy && progress.length > 0 ? (
          <Architecture rows={progress} />
        ) : !r ? (
          <div className="pipeIntro">
            <Workflow size={36} />
            <h2>
              {busy
                ? "Checking the evidence…"
                : "Follow one transaction across the evidence"}
            </h2>
            <p>
              Start with {target.events.length} observations in this case.
              Compare related activity across {report.cases.length}{" "}
              transactions, examine the sources behind the outcome and see what
              still needs verification.
            </p>
            <div className="pipeStages">
              {[
                "Read sources",
                "Verify outcome",
                "Check context",
                "Challenge findings",
              ].map((s, i) => (
                <div key={s}>
                  <code>0{i + 1}</code>
                  <strong>{s}</strong>
                </div>
              ))}
            </div>
          </div>
        ) : (
          <>
            <div className="pipeHero">
              <div>
                <div className="eyebrow">
                  {r.brief?.priority || "Withheld"} · {r.elapsed_ms} ms ·
                  Planner {r.planner.status}
                </div>
                <h2>{r.outcome || r.state}</h2>
                <p>{r.agent.summary || r.agent.next}</p>
              </div>
              <button
                className="default"
                onClick={() =>
                  download(
                    "hellix-investigation.json",
                    JSON.stringify(r, null, 2),
                  )
                }
              >
                <Download size={15} />
                Export run
              </button>
            </div>
            {r.saved && <p>Receipt saved locally.</p>}
            {r.state !== "complete" ? (
              <p>
                Outstanding sources ·{" "}
                {[...(r.agent.unread || []), ...r.agent.empty].join(", ")}. No
                conclusion issued.
              </p>
            ) : (
              <>
                <div className="pipeStats">
                  {[
                    [r.agent.trace.length, "Source reads"],
                    [r.agent.citations.length, "Citations"],
                    [r.agent.changes.length, "Critical sources"],
                    [r.planner.calls.length, "Planner calls"],
                  ].map(([v, k]) => (
                    <div key={k}>
                      <strong>{v}</strong>
                      <small>{k}</small>
                    </div>
                  ))}
                </div>
                <div className="modes">
                  {[
                    "Findings",
                    "Tools",
                    "Pipeline map",
                    ...(data.sample && focus === "HX-1042"
                      ? ["Compare results"]
                      : []),
                    "Source trace",
                    "Coverage",
                    "Queue",
                    "Report",
                  ].map((t) => (
                    <button
                      className="default"
                      key={t}
                      aria-pressed={t === tab}
                      onClick={() => setTab(t)}
                    >
                      {t}
                    </button>
                  ))}
                </div>
                {tab === "Tools" && (
                  <Tools run={r} cite={cite} events={target.events} />
                )}
                {tab === "Pipeline map" && <Architecture rows={r.stages} />}
                {tab === "Report" && <ReportExport run={r} />}
                {tab === "Compare results" && (
                  <div className="comparison">
                    <h3>Did the refund go through?</h3>
                    <p>
                      Simulation · A payment service accepted a refund after a
                      denial. The browser saw HTTP 200. Only the signed ledger
                      entry shows that the balance changed.
                    </p>
                    <div className="ruleCard">
                      <strong>All sources · {r.outcome}</strong>
                      <div className="pipeLinks">
                        {r.agent.citations.map(cite)}
                      </div>
                    </div>
                    <p>
                      Hellix checked the same transaction again, leaving out one
                      source each time. Select an event to see the record that
                      was removed.
                    </p>
                    {r.agent.changes.map((c) => (
                      <div className="pipeRow" key={c.source}>
                        <div>
                          Without {c.source}
                          <p>
                            {c.source === "Audit"
                              ? "No record of the balance change."
                              : c.source === "Authorization"
                                ? "The policy decision is missing."
                                : "The service action is missing."}
                          </p>
                        </div>
                        <div className="pipeLinks">{c.ids.map(cite)}</div>
                        <strong>{c.outcome}</strong>
                      </div>
                    ))}
                    <h3>Other transactions in this simulation</h3>
                    {report.cases
                      .filter((c) => c.id !== focus)
                      .map((c) => (
                        <div className="pipeRow" key={c.id}>
                          <span>
                            {c.service} · {c.id}
                          </span>
                          <strong>{c.verdict}</strong>
                          <button
                            className="default"
                            onClick={() => open(c.id)}
                          >
                            View case
                          </button>
                        </div>
                      ))}
                  </div>
                )}
                {tab === "Findings" && (
                  <>
                    <h3>
                      <ShieldCheck size={18} />
                      Policy evidence
                    </h3>
                    <div className="pipeLinks">
                      {r.agent.citations.map(cite)}
                    </div>
                    <p>{r.agent.next}</p>
                    <ToolSummary run={r} show={() => setTab("Tools")} />
                    {r.insights.length > 0 && (
                      <>
                        <h3>Specialist findings</h3>
                        <small>
                          Context for review · excluded from the impact decision
                        </small>
                        {r.insights.map((s, i) => (
                          <div className="pipeRow" key={i}>
                            <div>
                              <strong>{s.role}</strong>
                              <p>{s.text}</p>
                            </div>
                            <div className="pipeLinks">{s.ids.map(cite)}</div>
                          </div>
                        ))}
                      </>
                    )}
                    {r.warnings.map((w) => (
                      <p className="pipeWarning" key={w}>
                        {w}
                      </p>
                    ))}
                    {r.recovery && (
                      <div className="pipeRow">
                        <div>
                          <strong>
                            {r.recovery.id} · {r.recovery.decision}
                          </strong>
                          <p>
                            {r.recovery.reason} · {r.recovery.strategy} ·{" "}
                            {r.recovery.reads} extra reads
                          </p>
                        </div>
                      </div>
                    )}
                    {r.flow && (
                      <p>
                        Separate flow session · {r.flow.stage} ·{" "}
                        {r.flow.trained} labels · {r.flow.review?.length || 0}{" "}
                        reviews
                      </p>
                    )}
                    {r.brief.controls.map((c) => (
                      <details key={c.id}>
                        <summary>
                          {c.id} · {c.steps.length} control checks · receipt{" "}
                          {c.receipt}
                        </summary>
                        {c.steps.map((s) => (
                          <div className="pipeRow" key={s.check}>
                            <div>
                              {s.check} · {s.decision}
                              <p>{s.reason}</p>
                            </div>
                          </div>
                        ))}
                      </details>
                    ))}
                    <h3>
                      <ListChecks size={18} />
                      Suggested checks
                    </h3>
                    {r.next_checks
                      .filter(
                        (t) =>
                          t.id !== "evidence" || r.next_checks.length === 1,
                      )
                      .map((t) => (
                        <div className="pipeRow" key={t.id}>
                          <div>
                            {t.text}
                            <div className="pipeLinks">
                              {r.brief.triggers[t.id]?.map(cite)}
                            </div>
                          </div>
                        </div>
                      ))}
                    <details>
                      <summary>
                        Earlier investigations ·{" "}
                        {r.memory.receipts.length + r.memory.snapshots.length}
                      </summary>
                      <p>
                        Historical context only. Earlier outcomes cannot verify
                        this run.
                      </p>
                      {r.memory.receipts.map((m, i) => (
                        <p key={i}>
                          {m.outcome} ·{" "}
                          {m.snapshot === r.snapshot
                            ? "same snapshot"
                            : "different snapshot"}
                        </p>
                      ))}
                      {r.memory.snapshots.map((m, i) => (
                        <p key={i}>
                          {m.outcome} ·{" "}
                          {m.same
                            ? "same transaction evidence"
                            : "different transaction evidence"}
                        </p>
                      ))}
                    </details>
                  </>
                )}
                {tab === "Coverage" && (
                  <>
                    <p>
                      Across this snapshot, counts describe inputs or results
                      for each stage. A stage without applicable evidence
                      contributes no conclusion.
                    </p>
                    {r.coverage.map((s) => (
                      <div className="pipeRow" key={s.version}>
                        <code>{s.version}</code>
                        <strong>{s.name}</strong>
                        <span>
                          {s.count} · {s.state}
                        </span>
                      </div>
                    ))}
                  </>
                )}
                {tab === "Queue" && (
                  <>
                    <p>
                      Suggested order for further investigation. Select a
                      transaction to configure a new run.
                    </p>
                    {r.queue.map((q) => (
                      <button
                        key={q.case}
                        className="pipeRow"
                        onClick={() => choose(q.case)}
                      >
                        {q.case} · {q.service}
                        <span>{q.priority} →</span>
                      </button>
                    ))}
                  </>
                )}
              </>
            )}
            {(tab === "Source trace" || r.state !== "complete") && (
              <>
                {r.agent.trace.map((t, i) => (
                  <div key={i} className="pipeRow">
                    <code>0{i + 1}</code>
                    <div>
                      <strong>{t.role}</strong>
                      <p>
                        {t.planner} · {t.verified} verified
                      </p>
                    </div>
                    <div className="pipeLinks">{t.ids.map(cite)}</div>
                  </div>
                ))}
                {r.agent.changes?.map((c) => (
                  <p key={c.source}>
                    Without {c.source} → {c.outcome}
                  </p>
                ))}
                {r.planner.calls.map((c, i) => (
                  <p key={i}>
                    {c.tool} · {c.state} · {c.choice || "offline"} · {c.ms} ms{" "}
                    {c.tokens ? " · " + c.tokens + " tokens" : ""}
                  </p>
                ))}
                <p>
                  Snapshot · <code>{r.snapshot}</code>
                </p>
              </>
            )}
          </>
        )}
      </section>
    </div>
  );
}
