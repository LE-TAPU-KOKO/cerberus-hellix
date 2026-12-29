import { useState, useEffect, useRef } from "react";
import {
  ScanLine,
  ShieldCheck,
  Workflow,
  Check,
  Minus,
  ChevronRight,
  Download,
} from "lucide-react";
import {
  send,
  download,
  type Model,
  type Case,
  type Observation,
} from "./domain";
import { SaveCase } from "./Workspace";
import shape from "../../docs/shape-benchmark.json";
import card from "../../docs/path-benchmark.json";

type Trace = {
  role: string;
  tool: string;
  planner: string;
  ids: string[];
  verified: number;
};
type Run = {
  state: string;
  empty?: string[];
  memory?: {
    id: string;
    saved: string;
    same: boolean;
    status: string;
    outcome: string;
  }[];
  trace: Trace[];
  outcome?: string;
  next: string;
  priority?: string;
  unread?: string[];
  summary?: string;
  changes?: { source: string; outcome: string; ids: string[] }[];
  calls: number;
  citations?: string[];
  transitions?: { after: number; outcome: string; support: string[] }[];
};

export function Review({
  view,
  settings,
  model,
  inspect,
}: {
  view: Case;
  settings?: { budget: number; require_chain: boolean };
  model: Model;
  inspect: (e: Observation) => void;
}) {
  const [tab, setTab] = useState("");
  const [result, setResult] = useState<Run>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [strict, setStrict] = useState(settings?.require_chain ?? false);
  const [budget, setBudget] = useState(settings?.budget ?? 7);
  const controller = useRef<AbortController | null>(null);
  useEffect(() => () => controller.current?.abort(), []);
  const { checks, records, missing, profile } = view.verification;
  const verified = Object.values(records).filter(
    (x) => x === "verified",
  ).length;
  async function run() {
    const c = new AbortController();
    controller.current = c;
    setBusy(true);
    setError("");
    setResult(undefined);
    try {
      const raw = view.events
        .map(({ source, ...rest }) => JSON.stringify(rest))
        .join("\n");
      const data = await send<Run>(
        raw,
        false,
        c.signal,
        profile === "sample",
        budget,
        strict,
      );
      if (data.state === "complete" && data.outcome !== view.verdict)
        throw Error("Evidence policy changed. Reload the case.");
      setResult(data);
    } catch (e) {
      if (!c.signal.aborted)
        setError(e instanceof Error ? e.message : "Investigation failed");
    } finally {
      setBusy(false);
    }
  }
  function cite(id: string) {
    const event = view.events.find((e) => e.id === id);
    return event ? (
      <button key={id} onClick={() => inspect(event)}>
        {id}
      </button>
    ) : null;
  }
  return (
    <div className="review">
      <div className="actions">
        {(
          [
            ["Verification", ShieldCheck, verified + " signed"],
            ["Models", ScanLine, "Shadow"],
            ["Investigator", Workflow, ""],
          ] as const
        ).map(([name, Icon, n]) => (
          <button
            key={name}
            aria-expanded={tab === name}
            onClick={() => setTab(tab === name ? "" : name)}
          >
            <Icon size={16} />
            {name}
            {n && <small>{n}</small>}
            <ChevronRight size={14} />
          </button>
        ))}
      </div>
      {tab === "Verification" && (
        <div className="drawer">
          <h3>Impact verification</h3>
          <p>
            {profile === "sample"
              ? "This sample uses demonstration keys."
              : "Collector scope comes from the local trust registry."}{" "}
            A signature authenticates the recorded claim. Check the source
            before acting.
          </p>
          <div className="gates">
            {Object.entries(checks).map(([name, ok]) => (
              <span key={name} className={ok ? "pass" : ""}>
                {ok ? <Check size={16} /> : <Minus size={16} />} {name}
              </span>
            ))}
          </div>
          {!!missing.length && (
            <p>Missing impact evidence · {missing.join(", ")}</p>
          )}
          {view.events.map((e) => (
            <button
              className="line trust"
              key={e.id}
              onClick={() => inspect(e)}
            >
              <code>{e.id}</code>
              {e.source}
              <span className={records[e.id] === "verified" ? "pass" : ""}>
                {records[e.id]}
              </span>
            </button>
          ))}
        </div>
      )}
      {tab === "Models" && (
        <div className="drawer">
          <h3>Request path signals</h3>
          <p>
            Shadow experiment · Scores do not change the verdict. The transfer
            test produced 13 false alerts on 16 benign paths.
          </p>
          {model.state !== "ready" ? (
            <p>Detector {model.state}. The verifier continues independently.</p>
          ) : view.signals.length === 0 ? (
            <p>No eligible request path is visible.</p>
          ) : (
            view.signals.map((s) => (
              <div key={s.id}>
                <div className="line">
                  <div className="proofList">{cite(s.id)}</div>
                  <small>
                    {s.disagree ? "Models disagree · " : ""}
                    {s.review
                      ? "Above review threshold"
                      : "Below review threshold"}
                  </small>
                </div>
                {(
                  [
                    ["Byte CNN", s.cnn],
                    ["LightGBM", s.trees],
                    ["Ensemble", s.score],
                  ] as const
                ).map(([label, value]) => (
                  <div key={label} className="plot">
                    <strong>{label}</strong>
                    <div className="track">
                      <div style={{ width: value * 100 + "%" }} />
                    </div>
                    <code>{value.toFixed(4)}</code>
                  </div>
                ))}
              </div>
            ))
          )}
          <small>{model.version}</small>
        </div>
      )}
      {tab === "Investigator" && (
        <div className="drawer">
          <h3>Run a case investigation</h3>
          <p>
            Read the visible sources, verify the outcome and test which records
            change it. The investigator has read-only access to this replay.
          </p>
          <label>
            <input
              type="checkbox"
              checked={strict}
              disabled={busy}
              onChange={(e) => {
                setStrict(e.target.checked);
                setResult(undefined);
              }}
            />{" "}
            Require authorization, application and audit sources
          </label>
          <div className="line agentControls">
            <label>
              Source budget{" "}
              <select
                disabled={busy}
                value={budget}
                onChange={(e) => {
                  setBudget(+e.target.value);
                  setResult(undefined);
                }}
              >
                {[1, 2, 3, 4, 5, 6, 7].map((i) => (
                  <option key={i}>{i}</option>
                ))}
              </select>
            </label>
            <button className="primary" disabled={busy} onClick={run}>
              <Workflow size={16} />
              {busy ? "Investigating…" : "Run investigation"}
            </button>
          </div>
          {error && <p role="alert">{error}</p>}
          {result && (
            <div aria-live="polite" className="runLog">
              <div className="line">
                <h3>
                  {result.priority ??
                    (result.state === "missing evidence"
                      ? "Missing evidence"
                      : "Budget exhausted")}{" "}
                  · {result.trace.length} reads
                </h3>
                <button
                  className="default"
                  onClick={() =>
                    download(
                      "hellix-investigation.json",
                      JSON.stringify(result, null, 2),
                    )
                  }
                >
                  <Download size={14} />
                  Export trace
                </button>
              </div>
              {!!result.empty?.length && (
                <p>Empty sources · {result.empty.join(", ")}</p>
              )}
              {!!result.memory?.length && (
                <>
                  <h3>Prior snapshots · context only</h3>
                  {result.memory.map((m) => (
                    <p key={m.id}>
                      {new Date(m.saved).toLocaleString()} · {m.status} ·{" "}
                      {m.outcome} ·{" "}
                      {m.same ? "Same evidence" : "Different evidence"}
                    </p>
                  ))}
                </>
              )}
              {result.summary && <p>{result.summary}</p>}
              {result.unread && (
                <p>Unread sources · {result.unread.join(", ")}</p>
              )}
              {result.trace.map((t, i) => (
                <div className="step" key={t.tool}>
                  <code>0{i + 1}</code>
                  <div>
                    <strong>{t.role}</strong>
                    <small>
                      {t.planner} · {t.verified} verified
                    </small>
                  </div>
                  <div className="proofList">{t.ids.map(cite)}</div>
                </div>
              ))}
              {!!result.changes?.length && (
                <>
                  <h3>What would change the decision?</h3>
                  {result.changes.map((c) => (
                    <div className="line change" key={c.source}>
                      Without {c.source}
                      <strong>{c.outcome}</strong>
                    </div>
                  ))}
                </>
              )}
              <p>{result.next}</p>
            </div>
          )}
          <SaveCase view={view} budget={budget} strict={strict} />
        </div>
      )}
    </div>
  );
}

export function ModelLab({ model }: { model: Model }) {
  const [transfer, setTransfer] = useState(false);
  const cohort = transfer ? shape.transfer : shape.held_out;
  const rows = transfer ? card.evaluation.transfer : card.evaluation.held_out;
  const name: Record<string, string> = {
    trees: "LightGBM",
    cnn: "Byte CNN",
    ensemble: "Stacked model",
  };
  return (
    <section className="panel lab">
      <div className="line">
        <h2>Detection models</h2>
        <button
          className="default"
          onClick={() =>
            download(
              "model-benchmarks.json",
              JSON.stringify({ path: card, shape }, null, 2),
            )
          }
        >
          <Download size={16} />
          Model report
        </button>
      </div>
      <p>
        Current dataset ·{" "}
        {model.state === "ready"
          ? model.scored +
            " eligible paths · " +
            model.review +
            " above threshold · " +
            model.disagreements +
            " disagreements"
          : "Scoring " + model.state}
      </p>
      <div className="warning">
        Shadow mode · The ensemble flagged 13 of 16 benign paths in a small
        transfer set. These scores cannot trigger an outcome or reorder cases.
      </div>
      <p>
        Archived benchmark · Each normalized path has one vote. Conflicting
        labels and root paths were excluded. The model sees no host or query
        string.
      </p>
      <div className="modes">
        <button
          className="default"
          aria-pressed={!transfer}
          onClick={() => setTransfer(false)}
        >
          Held-out paths
        </button>
        <button
          className="default"
          aria-pressed={transfer}
          onClick={() => setTransfer(true)}
        >
          Transfer sample
        </button>
      </div>
      <div className="table">
        <table>
          <thead>
            <tr>
              {[
                "Model",
                "Paths",
                "F1",
                "Recall",
                "False alerts",
                "Missed",
                "Avg. precision",
                "Brier",
              ].map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {Object.entries(rows).map(([k, r]) => (
              <tr key={k}>
                <th>{name[k]}</th>
                <td>{r.n}</td>
                <td>{r.f1.toFixed(4)}</td>
                <td>{r.recall.toFixed(4)}</td>
                <td>{r.fp}</td>
                <td>{r.fn}</td>
                <td>{r.ap.toFixed(4)}</td>
                <td>{r.brier.toFixed(4)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p>
        {transfer
          ? "Only 18 new unambiguous paths remained in the second archive. This is a transfer diagnostic."
          : "Training, fusion, threshold selection and evaluation use separate path groups. Both archives come from the same project."}
      </p>
      <div className="eyebrow">
        {card.version} · seed {card.seed} · threshold {card.threshold} ·{" "}
        {model.version === card.version
          ? "Matches active model"
          : "Archived model"}
      </div>
      <div className="shift">
        <h2>Query structure and drift</h2>
        <p>
          Current dataset ·{" "}
          {model.shape.state === "ready"
            ? model.shape.scored +
              " requests with numeric summaries · " +
              model.shape.review +
              " above threshold · " +
              model.shape.drift?.state
            : "Scoring " + model.shape.state}
        </p>
        {model.shape.drift?.features && (
          <p>
            {Object.entries(model.shape.drift.features)
              .map(
                ([k, v]) =>
                  k.replaceAll("_", " ") + " " + (100 * v).toFixed(1) + " pp",
              )
              .join(" · ")}
          </p>
        )}
        <div className="warning">
          Research only · The second detector flagged every benign row in the
          transfer cohort. It uses numeric counts without storing the query
          values.
        </div>
        <h3>
          Archived {transfer ? "transfer" : "held-out"} cohort ·{" "}
          {cohort.drift.state}
        </h3>
        <p>
          {cohort.rows.toLocaleString()} query rows ·{" "}
          {cohort.groups.toLocaleString()} distinct feature vectors ·{" "}
          {cohort.fp.toLocaleString()} false alerts ·{" "}
          {cohort.fn.toLocaleString()} misses · F1 {cohort.f1.toFixed(4)}
        </p>
        {Object.entries(cohort.drift.features).map(([k, v]) => (
          <div key={k} className="plot">
            <strong>{k.replaceAll("_", " ")}</strong>
            <div className="track">
              <div style={{ width: v * 100 + "%" }} />
            </div>
            <code>{(v * 100).toFixed(1)} pp</code>
          </div>
        ))}
        <p>
          Largest differences in cumulative share at training cutoffs, in
          percentage points. A gap above 25 points triggers a drift warning.
          Fewer than 50 distinct observations are insufficient.
        </p>
      </div>
    </section>
  );
}
