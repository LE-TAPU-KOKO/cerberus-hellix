import { useState } from "react";
import { Download } from "lucide-react";
import study from "../../docs/behavior-results.json";
import online from "../../docs/behavior-online.json";
import { download } from "./domain";

const names = {
  novelty: "New link",
  frequency: "Frequency",
  transition: "Markov chain",
  gru: "GRU",
};
const pct = (value: number | null) =>
  value === null ? "—" : (value * 100).toFixed(2) + "%";
const display = (x: number | null) =>
  x === null ? "—" : x.toLocaleString(undefined, { maximumFractionDigits: 1 });
type Row = {
  tp: number;
  marked: number;
  flagged: number;
  rows: number;
  ap: number | null;
  per_100k: number | null;
  recall: number | null;
};
function Results({ rows }: { rows: [string, Row][] }) {
  return (
    <div className="table">
      <table>
        <thead>
          <tr>
            <th>Model</th>
            <th>Marked found</th>
            <th>Recall</th>
            <th>All flags</th>
            <th>Background flags / 100k</th>
            <th>Avg. precision</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(([name, row]) => (
            <tr key={name}>
              <th>{name}</th>
              <td>
                {row.tp} / {row.marked}
              </td>
              <td>{pct(row.recall)}</td>
              <td>{display(row.flagged)}</td>
              <td className={(row.per_100k ?? 0) > 1000 ? "amber" : ""}>
                {display(row.per_100k)}
              </td>
              <td>{row.ap?.toFixed(7) ?? "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
export function BehaviorStudy({ load }: { load: () => void }) {
  const [site, change] = useState<"rba" | "lanl">("lanl");
  const [split, set] = useState<"all" | "warm" | "cold">("all");
  const cohort = study.external[site];
  const local = online[site];
  const rows = cohort.primary;
  const base = rows.gru[split];
  return (
    <section className="panel lab">
      <div className="line">
        <h2>Behavior across environments</h2>
        <button
          className="default"
          onClick={() =>
            download(
              "behavior-study.json",
              JSON.stringify({ study, online }, null, 2),
            )
          }
        >
          <Download size={14} />
          Export study
        </button>
      </div>
      <p>
        Trained on synthetic CERT logons. Each model sees only earlier activity
        for an account and its origins. No candidate met the release criteria on
        both external datasets.
      </p>
      <div className="line">
        <div className="modes">
          {(["lanl", "rba"] as const).map((d) => (
            <button
              key={d}
              className="default"
              aria-pressed={site === d}
              onClick={() => change(d)}
            >
              {d === "lanl" ? "LANL enterprise" : "RBA sign-ins"}
            </button>
          ))}
        </div>
        <select
          aria-label="Account history"
          value={split}
          onChange={(e) => set(e.target.value as typeof split)}
        >
          <option value="all">All observations</option>
          <option value="warm">Has earlier history</option>
          <option value="cold">First observation</option>
        </select>
      </div>
      <div className="seqGrid cohort">
        <div>
          <small>Account-seconds</small>
          <strong>{display(base.rows)}</strong>
        </div>
        <div>
          <small>Marked observations</small>
          <strong>{base.marked}</strong>
        </div>
        <div>
          <small>Background</small>
          <strong>{display(base.rows - base.marked)}</strong>
        </div>
      </div>
      <p>
        {site === "lanl"
          ? "Enterprise authentication on the day with the most red-team annotations. Unmarked activity has no benign guarantee."
          : "Synthesized Norwegian login data. Primary labels are account takeovers. The sample has very few marked cases."}
      </p>
      <Results
        rows={(Object.keys(names) as (keyof typeof names)[]).map((k) => [
          names[k],
          rows[k][split],
        ])}
      />
      <p>
        Scores must strictly exceed the CERT 99th percentile. The binary
        new-link score ties its cutoff and never fires. Flag rates measure
        analyst workload.
      </p>
      <details>
        <summary>Exploratory local adaptation · all observations</summary>
        <p>
          Every hour, update thresholds and transition counts using completed
          hours. The model abstains until it has 1,000 earlier observations.
          These results reuse the external cohorts.
        </p>
        <Results
          rows={[
            ["Local transitions", local.transition],
            ["Origin sharing", local.sharing],
            ["Edge familiarity", local.edge],
          ]}
        />
        <p>
          {display(local.transition.waiting)} observations in the initial wait,
          including {local.transition.marked_while_waiting} marked.
        </p>
      </details>
      <hr />
      <div className="line">
        <div>
          <h3>Trace an identity through signed records</h3>
          <p>
            Load 18 synthetic events to investigate a shared origin. This
            replaces the current view.
          </p>
        </div>
        <button className="default" onClick={load}>
          Open identity sample
        </button>
      </div>
    </section>
  );
}
