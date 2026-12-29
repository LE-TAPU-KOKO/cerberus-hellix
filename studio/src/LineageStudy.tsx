import { useState } from "react";
import { Download, Network } from "lucide-react";
import { Comparison } from "./ContactStudy";
import { download } from "./domain";
import signed from "../../docs/lineage-signed.json";
import external from "../../docs/lineage-public.json";

const profiles = {
  intact: "Independent sources",
  two: "Two misleading issuers",
  three: "Three misleading issuers",
  copied: "Three issuers share one origin",
  loss: "30% report loss",
};
const scopes = {
  focal: "Focal payments",
  unseen: "No prior role",
  all: "All payments",
};
const count = (v: number) => v.toLocaleString("en-US");
const { crowd, coalitions } = external;
export default function LineageStudy({ sample }: { sample: () => void }) {
  const [site, choose] = useState<keyof typeof profiles>("two");
  const [scope, pick] = useState<keyof typeof scopes>("focal");
  const [subset, filter] = useState<"all" | "sparse">("all");
  const [run, selectRun] = useState(0);
  const runs = signed.profiles[site],
    rows = runs[run][scope],
    r = rows.full;
  return (
    <section className="panel lab coldLab selectLab ctxLab contactLab lineageLab">
      <div className="line">
        <h2>How many independent sources agree?</h2>
        <button
          className="default"
          onClick={() =>
            download(
              "provenance-study.json",
              JSON.stringify({ signed, external }, null, 2),
            )
          }
        >
          <Download size={15} /> Export provenance study
        </button>
      </div>
      <div className="ctxBanner">
        <Network size={28} />
        <div>
          <strong>Follow a chain of approvals</strong>
          <p>
            Compare five registries, trace a missing parent company and inspect
            a five-person cycle. This replaces the current view with signed
            examples.
          </p>
        </div>
        <button className="default" onClick={sample}>
          Replay provenance
        </button>
      </div>
      <div className="line">
        <h3>Matched signed trials</h3>
        <select
          aria-label="Provenance environment"
          value={site}
          onChange={(e) => choose(e.target.value as typeof site)}
        >
          {Object.entries(profiles).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
        <select
          aria-label="Provenance population"
          value={scope}
          onChange={(e) => pick(e.target.value as typeof scope)}
        >
          {Object.entries(scopes).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
        <select
          aria-label="Trial seed"
          value={run}
          onChange={(e) => selectRun(Number(e.target.value))}
        >
          {[0, 1, 2].map((i) => (
            <option value={i} key={i}>
              Run {i + 1}
            </option>
          ))}
        </select>
      </div>
      <p>
        Each simulation follows the last payment in 120 groups. Switch
        environments to keep the same cases and change the evidence.{" "}
        {scope === "unseen"
          ? "This subset includes earlier chain members and excludes anyone previously named as a witness."
          : scope === "all"
            ? "All payments include the earlier approvals."
            : "Some first-time payers already appear as witnesses."}
      </p>
      <div className="ctxFacts">
        {[
          ["Closed cycles", rows.cycles],
          ["Undecided", r.undecided],
          ["Marked but supported", r.supported_marks],
          [
            "Focal runs passing",
            runs.filter((x) => x.focal.full.passed).length + " / 3",
          ],
        ].map(([k, v]) => (
          <div key={k}>
            <span>{k}</span>
            <b>{v}</b>
          </div>
        ))}
      </div>
      <Comparison
        rows={[
          ["0.13 coordination", rows.baseline],
          ["Control quorum", rows.maps],
          ["Add approval cycles", rows.full],
        ]}
      />
      <p>
        {r.tp} of {r.marked} marked payments reached review. {r.deferred_marks}{" "}
        remained unresolved. Passing requires 80% recall, no more than 1%
        ordinary reviews and at least 80% of payments decided.
      </p>
      <details>
        <summary>What if three registries copy one source?</summary>
        <div className="table">
          <table>
            <thead>
              <tr>
                <th>Scenario</th>
                <th>Shared origin</th>
                <th>Conflict votes</th>
                <th>Decision</th>
              </tr>
            </thead>
            <tbody>
              {signed.related.map((x, i) => (
                <tr key={i}>
                  <th>{x.condition}</th>
                  <td>{x.shared ? "Yes" : "No"}</td>
                  <td>{x.votes}</td>
                  <td>{x.decision}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p>
          A fabricated majority can trigger a false review. Knowing that three
          reports share one origin reduces them to one vote. Missing
          affiliations remain a risk.
        </p>
      </details>
      <div className="line">
        <h3>Unseen bidding environments</h3>
        <select
          aria-label="Coalition history"
          value={subset}
          onChange={(e) => filter(e.target.value as typeof subset)}
        >
          <option value="all">All coalitions</option>
          <option value="sparse">At most five projects</option>
        </select>
      </div>
      <p>
        Three models trained on Swiss three-firm coalitions predict
        cartel-period labels. The Japanese and Italian rows had no role in
        fitting or calibration. Even small coalitions have prior bid data.
      </p>
      <Comparison
        rows={(
          [
            ["Swiss holdout", coalitions.Swiss],
            ["Japan", coalitions.Japanese],
            ["Italy", coalitions.Italian],
          ] as const
        ).flatMap(([name, x]) =>
          (
            [
              ["dispersion", x.dispersion],
              ["linear", x.linear],
              ["forest", x.forest],
            ] as const
          ).map(([m, v]): [string, typeof coalitions.Swiss.forest.all] => [
            name + " · " + m,
            v[subset],
          ]),
        )}
      />
      <h3>When copies outvote people</h3>
      <p>
        On {count(crowd.tasks)} real relevance tasks, repeating a single answer
        five more times changed {count(crowd.naive.flips)} of{" "}
        {count(crowd.naive.trials)} decisions. Grouping by worker changed{" "}
        {crowd.grouped.flips}. The original majority was wrong on{" "}
        {count(crowd.baseline.errors)} tasks. Copy resistance alone cannot
        guarantee accuracy.
      </p>
      <p>
        Public results test separate components. Only signed evidence informs
        the payment replay.
      </p>
    </section>
  );
}
