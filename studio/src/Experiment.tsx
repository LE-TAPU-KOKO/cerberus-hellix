import { useState } from "react";
import dataset from "../../docs/character-baseline.json";
import { Download } from "lucide-react";
import { download } from "./domain";

const methods = [
  ["historical_rows", "Random rows"],
  ["normalized_groups", "Grouped URLs"],
  ["second_csv_unseen", "Second CSV"],
];
export function Experiment() {
  const [seed, setSeed] = useState(42);
  const runs = dataset.runs.filter((r) => r.split_seed === seed);
  return (
    <section className="panel lab">
      <div className="line">
        <h2>How stable is the URL classifier?</h2>
        <button
          className="default"
          onClick={() =>
            download(
              "character-baseline.json",
              JSON.stringify(dataset, null, 2),
            )
          }
        >
          <Download size={15} />
          Export 15 runs
        </button>
      </div>
      <p>
        Archived SIH experiment · Character n-grams and logistic regression ·
        Separate from your current case data. Select a split seed to compare
        held-out predictions.
      </p>
      <div className="seeds">
        <strong>Split seed</strong>
        {[...new Set(dataset.runs.map((r) => r.split_seed))].map((n) => (
          <button
            className="default"
            key={n}
            aria-pressed={seed === n}
            onClick={() => setSeed(n)}
          >
            {n}
          </button>
        ))}
      </div>
      <div className="plots">
        {methods.map(([key, label]) => {
          const run = runs.find((r) => r.split === key)!;
          return (
            <div key={key} className="plot">
              <strong>{label}</strong>
              <div className="track">
                <div style={{ width: run.f1 * 100 + "%" }} />
              </div>
              <code>F1 {run.f1.toFixed(4)}</code>
            </div>
          );
        })}
      </div>
      <div className="table">
        <table>
          <thead>
            <tr>
              {[
                "Partition",
                "Train",
                "Test",
                "Seen in train",
                "Positive share",
                "False alerts",
                "Missed",
                "Precision",
                "Recall",
              ].map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {methods.map(([key, label]) => {
              const r = runs.find((item) => item.split === key)!;
              return (
                <tr key={key}>
                  <th>{label}</th>
                  {[r.train, r.test, r.normalized_overlap].map((n, i) => (
                    <td key={i}>{n.toLocaleString()}</td>
                  ))}
                  <td>{((100 * (r.tp + r.fn)) / r.test).toFixed(1)}%</td>
                  <td>{r.fp}</td>
                  <td>{r.fn}</td>
                  <td>{r.precision.toFixed(4)}</td>
                  <td>{r.recall.toFixed(4)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p>
        Grouped splits keep normalized URLs together. A few large groups can
        change the balance of the test set. The second CSV excludes normalized
        URLs in the random training partition. Both files came from the same
        project.
      </p>
      <div className="eyebrow">
        Python {dataset.python} · scikit-learn {dataset.sklearn} · Estimator
        seed {dataset.estimator.random_state}
      </div>
    </section>
  );
}
