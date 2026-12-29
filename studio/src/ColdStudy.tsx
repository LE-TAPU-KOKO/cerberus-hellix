import { useState } from "react";
import { Download, GitFork } from "lucide-react";
import study from "../../docs/inductive-results.json";
import budget from "../../docs/cold-budget.json";
import guard from "../../docs/inductive-guard.json";
import context from "../../docs/cold-context.json";
import { download } from "./domain";
const sites = {
  enterprise: "Enterprise",
  linux: "Linux",
  ssh: "OpenSSH",
  wikipedia: "Wikipedia",
  reddit: "Reddit",
};
const names = {
  history: "History only",
  graph: "Frozen graph",
  calibrated: "Local cutoffs",
  continual: "Continual graph",
};
const groups = {
  first: "All new accounts",
  peer: "New account · known peer",
  unknown: "Both endpoints new",
  returning: "Returning accounts",
  all: "All events",
};
const extra = {
  peer: "Peer only",
  backoff: "Group fallback",
  continual_peer: "Adaptive peer",
  continual_backoff: "Adaptive fallback",
  population: "Group and hour frequency",
};
const note = {
  enterprise:
    "Independent synthetic enterprise logons. The dataset has no marked first-account events. New-account recall is undefined.",
  linux:
    "Synthetic Linux authentication. Only six first-account events have anomaly labels. Five have no history at either endpoint.",
  ssh: "Observed server logs without incident labels. Lower prediction loss means better forecasting of peer categories. Detection accuracy is unknown.",
  wikipedia:
    "A separate interaction test on Wikipedia. Labels measure platform state changes.",
  reddit:
    "A separate interaction test on Reddit. Labels measure platform state changes.",
};
type Metric = {
  n: number;
  scored: number;
  marked: number | null;
  tp: number | null;
  flags: number;
  ap: number | null;
  nll: number | null;
  background_per_100k: number | null;
  recall: number | null;
};
const count = (x: number | null) =>
  x === null ? "—" : x.toLocaleString(undefined, { maximumFractionDigits: 1 });
const pct = (x: number | null) =>
  x === null ? "—" : (x * 100).toFixed(2) + "%";
function Rows({ rows }: { rows: [string, Metric][] }) {
  return (
    <div className="table">
      <table>
        <thead>
          <tr>
            <th>Model</th>
            <th>Scored</th>
            <th>Found / marked</th>
            <th>Recall</th>
            <th>Flags</th>
            <th>Background / 100k</th>
            <th>Mean loss</th>
            <th>Avg. precision</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(([label, row]) => (
            <tr key={label}>
              <th>{label}</th>
              <td>{count(row.scored)}</td>
              <td>
                {row.marked === null
                  ? "—"
                  : count(row.tp) + " / " + count(row.marked)}
              </td>
              <td>{pct(row.recall)}</td>
              <td>{count(row.flags)}</td>
              <td>{count(row.background_per_100k)}</td>
              <td>{row.nll?.toFixed(4) ?? "—"}</td>
              <td>{row.ap?.toFixed(4) ?? "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
export function ColdStudy({ sample }: { sample: () => void }) {
  const [site, choose] = useState<keyof typeof sites>("linux");
  const [split, setSplit] = useState<keyof typeof groups>("first");
  const [source, switchSource] = useState<keyof typeof context>("cloud");
  const { models, adaptation } = study.external[site];
  const base = models.graph[split];
  const audit = budget[source];
  const ext = context[source].models;
  return (
    <section className="panel lab coldLab">
      <div className="line">
        <h2>Cold-start transfer</h2>
        <button
          className="default"
          onClick={() =>
            download(
              "cold-start.json",
              JSON.stringify({ study, context, guard, budget }, null, 2),
            )
          }
        >
          <Download size={15} />
          Export results
        </button>
      </div>
      <p>
        Test sites start with empty history. A first-time account can borrow
        context from a known origin. Both endpoints new means the primary model
        abstains. No model met the release criteria.
      </p>
      <div className="line">
        <div className="modes">
          {(Object.keys(sites) as (keyof typeof sites)[]).map((k) => (
            <button
              key={k}
              aria-pressed={k === site}
              className="default"
              onClick={() => choose(k)}
            >
              {sites[k]}
            </button>
          ))}
        </div>
        <select
          aria-label="History cohort"
          value={split}
          onChange={(e) => setSplit(e.target.value as typeof split)}
        >
          {Object.entries(groups).map(([id, text]) => (
            <option key={id} value={id}>
              {text}
            </option>
          ))}
        </select>
      </div>
      <div className="seqGrid cohort">
        <div>
          <small>Events</small>
          <strong>{count(base.n)}</strong>
        </div>
        <div>
          <small>Scored</small>
          <strong>{count(base.scored)}</strong>
        </div>
        <div>
          <small>Abstained</small>
          <strong>{count(base.n - base.scored)}</strong>
        </div>
      </div>
      <p>{note[site]}</p>
      <Rows
        rows={(Object.keys(names) as (keyof typeof names)[]).map((k) => [
          names[k],
          models[k][split],
        ])}
      />
      <p>
        Recall includes missed events during abstention. Mean loss and average
        precision use scored rows. A dash indicates missing labels or
        insufficient support.
      </p>
      <details>
        <summary>How the model adapts</summary>
        <p>
          The frozen graph learns from earlier interactions at both endpoints.
          History only removes neighbor attributes. Local cutoffs change after
          completed blocks. The continual graph also updates its prediction head
          without incident labels.
        </p>
        <p>
          Across this site the model made {count(adaptation.updates)} updates.
          Loss on the original reference sample moved from{" "}
          {adaptation.before.toFixed(4)} to {adaptation.after.toFixed(4)} nats.
          An increase indicates a loss of earlier predictive performance.
        </p>
        <p>
          In a follow-up replay, a guard scaled back{" "}
          {count(guard[site].constrained)} of {count(guard[site].steps)} updates
          to limit forgetting on a separate calibration sample. Reference loss
          ended at {guard[site].probe_after.toFixed(4)} nats. Check the effect
          on flags and recall for the selected cohort below.
        </p>
        <Rows rows={[["Guarded replay", guard[site].performance[split]]]} />
      </details>
      <hr />
      <div className="line">
        <h2>Can broader context help?</h2>
        <select
          aria-label="Context dataset"
          value={source}
          onChange={(e) => switchSource(e.target.value as typeof source)}
        >
          <option value="cloud">Cloud sessions</option>
          <option value="sessions">Login profiles</option>
        </select>
      </div>
      <p>
        Separate first-account study ·{" "}
        {source === "cloud"
          ? "An IP without history can fall back to provider and authentication method. Collection provenance is unverified."
          : "Synthetic sessions use a client profile as the peer and device type plus operating system as a broader group."}
      </p>
      <div className="coveragePlot">
        {(["peer", "backoff"] as const).map((k) => (
          <div key={k}>
            <span>{extra[k]}</span>
            <div>
              <i style={{ width: (100 * ext[k].scored) / ext[k].n + "%" }} />
            </div>
            <b>
              {count(ext[k].scored)} / {count(ext[k].n)} scored
            </b>
          </div>
        ))}
      </div>
      <p>
        Coverage measures whether a score was possible. Check the marked events
        found below.
      </p>
      <Rows
        rows={(Object.keys(extra) as (keyof typeof extra)[]).map((k) => [
          extra[k],
          ext[k],
        ])}
      />
      <div className="line">
        <p>
          <strong>Could a different cutoff help?</strong> Using labels in
          hindsight and allowing at most {count(audit.backoff.budget)}{" "}
          background flags (1%), a single cutoff on frozen fallback scores could
          find at most {count(audit.backoff.reachable)} of{" "}
          {count(audit.backoff.marked)} marked events. Adaptive fallback could
          find {count(audit.continual_backoff.reachable)} and the frequency
          baseline could find {count(audit.population.reachable)}. This
          diagnostic keeps ties together. No cutoff was saved.
        </p>
      </div>
      <div className="line">
        <p>
          Replay the signed identity sample with Sam’s earlier sign-ins
          withheld. This replaces the current view.
        </p>
        <button className="default" onClick={sample}>
          <GitFork size={15} />
          Replay cold start
        </button>
      </div>
    </section>
  );
}
