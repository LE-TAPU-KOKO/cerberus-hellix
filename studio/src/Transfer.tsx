import { useState } from "react";
import { Download } from "lucide-react";
import { download } from "./domain";
import slices from "../../docs/transfer-slices.json";
import study from "../../docs/transfer-results.json";
import follow from "../../docs/invariants.json";
import stress from "../../docs/agent-stress.json";

const names = {
  single: "Single-site tree",
  pooled: "Pooled tree",
  syntax: "Syntax classifier",
  agreement: "Agreement",
  shared: "Shared fragments *",
  union: "All fragments *",
};
const pct = (x: number) => (x * 100).toFixed(2) + "%";
function Bar({ rate }: { rate: number }) {
  return (
    <div className="rate">
      <div>
        <span style={{ width: 100 * rate + "%" }} />
      </div>
      {pct(rate)}
    </div>
  );
}
export function Transfer() {
  const [domain, change] = useState<"ECML" | "WordPress">("WordPress");
  const [mode, set] = useState<"all" | "before" | "after">("all");
  const [familyModel, setFamilyModel] = useState<"shared" | "union">("shared");
  const families = slices[domain][mode][familyModel];
  const site = study.external[domain];
  const extra = follow.external[domain];
  const scores = { ...site.frozen, ...extra };
  const calibrated = { ...site.adaptation, ...follow.adaptation[domain] };
  const count = stress.counts;
  return (
    <section className="panel lab">
      <div className="line">
        <h2>Cross-environment detection</h2>
        <button
          className="default"
          onClick={() =>
            download(
              "transfer.json",
              JSON.stringify({ study, follow, slices, stress }, null, 2),
            )
          }
        >
          <Download size={15} />
          Export studies
        </button>
      </div>
      <p>
        Trained on SIH and CSIC requests. Both external cohorts must reach 80%
        recall at or below 1% false positives. No candidate passed.
      </p>
      <div className="line">
        <div className="modes">
          {(["WordPress", "ECML"] as const).map((d) => (
            <button
              key={d}
              className="default"
              aria-pressed={domain === d}
              onClick={() => change(d)}
            >
              {d === "ECML" ? "ECML 2007" : "WordPress 2026"}
            </button>
          ))}
        </div>
        <select
          aria-label="Evaluation split"
          value={mode}
          onChange={(e) => set(e.target.value as typeof mode)}
        >
          <option value="all">All eligible requests</option>
          <option value="before">Matched slice · frozen</option>
          <option value="after">Matched slice · recalibrated</option>
        </select>
      </div>
      <div className="table">
        <table className="transfer">
          <thead>
            <tr>
              <th>Model</th>
              <th>Recall</th>
              <th>False positives</th>
              <th>Precision</th>
              <th>F1</th>
              <th>Average precision</th>
            </tr>
          </thead>
          <tbody>
            {(Object.keys(names) as (keyof typeof names)[]).map((k) => {
              const row = mode === "all" ? scores[k] : calibrated[k][mode];
              return (
                <tr key={k}>
                  <th>{names[k]}</th>
                  <td>
                    <Bar rate={row.recall} />
                  </td>
                  <td>
                    <Bar rate={row.fp_per_100k / 100000} />
                  </td>
                  <td>{pct(row.precision)}</td>
                  <td>{row.f1.toFixed(3)}</td>
                  <td>{row.ap.toFixed(3)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p>
        {site.sample.rows.toLocaleString()} eligible requests ·{" "}
        {site.sample.groups.toLocaleString()} target groups ·{" "}
        {site.sample.positive_identical_to_negative.toLocaleString()} positives
        with an identical benign target.
      </p>
      <p>
        * Exploratory models reuse the external cohorts. Matched slices exclude
        calibration groups. Recalibration uses only benign examples from those
        groups. The labels describe requests. Impact requires separate evidence.
      </p>
      <details>
        <summary>Break down by request label</summary>
        <select
          aria-label="Fragment model"
          value={familyModel}
          onChange={(e) => setFamilyModel(e.target.value as typeof familyModel)}
        >
          <option value="shared">Shared fragments</option>
          <option value="union">All fragments</option>
        </select>
        <p>
          Flag rates for the selected split. The last column gives every
          normalized target within a label equal weight. Flags on normal or
          valid requests are false positives.
        </p>
        <div className="table">
          <table>
            <thead>
              <tr>
                <th>Source label</th>
                <th>Requests</th>
                <th>Distinct targets</th>
                <th>Flagged</th>
                <th>By request</th>
                <th>By target</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(families).map(([label, r]) => (
                <tr key={label}>
                  <th>{label}</th>
                  <td>{r.rows.toLocaleString()}</td>
                  <td>{r.groups.toLocaleString()}</td>
                  <td>{r.flagged.toLocaleString()}</td>
                  <td>{pct(r.row_rate)}</td>
                  <td>{pct(r.group_rate)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
      <hr />
      <h2>Investigator stress test</h2>
      <p>
        {stress.fixtures} synthetic cases · {stress.planners.length} planner
        conditions · {count.runs.toLocaleString()} runs ·{" "}
        {stress.failures.length} expectation failures
      </p>
      <p>
        {count.complete} complete reports, {count["budget exhausted"]} budget
        stops and {count["missing evidence"]} withheld for missing evidence.
        Planner failures are simulated.
      </p>
    </section>
  );
}
