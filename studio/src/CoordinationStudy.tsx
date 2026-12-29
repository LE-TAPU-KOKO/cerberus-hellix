import { useState } from "react";
import { Download, GitMerge } from "lucide-react";
import { Comparison } from "./ContactStudy";
import { download } from "./domain";
import signed from "../../docs/coordination-signed.json";
import external from "../../docs/coordination-public.json";

const sites = {
  standard: "Standard purchases",
  outsourced: "Outsourced operations",
  minority: "One dishonest auditor",
  majority: "Two dishonest auditors",
};
const modes = {
  baseline: "0.12 corroboration",
  ownership: "Add control map",
  reciprocity: "Add role reversals",
  full: "Add audit history",
};
export default function CoordinationStudy({ sample }: { sample: () => void }) {
  const [site, choose] = useState<keyof typeof sites>("standard");
  const [scope, pick] = useState<"first" | "all" | "unseen">("first");
  const [cohort, select] = useState<"first" | "both" | "all">("first");
  const { primary, replicates } = signed.profiles[site],
    rows = primary[scope],
    r = rows.full;
  const { alpha, wiki, otc } = external.ratings,
    { degree, graph } = external.reviews;
  const runs = [primary, ...replicates];
  return (
    <section className="panel lab coldLab selectLab ctxLab contactLab coordinationLab">
      <div className="line">
        <h2>Who stands behind each approval?</h2>
        <button
          className="default"
          onClick={() =>
            download(
              "coordination-study.json",
              JSON.stringify({ signed, external }, null, 2),
            )
          }
        >
          <Download size={15} /> Export coordination study
        </button>
      </div>
      <div className="ctxBanner">
        <GitMerge size={28} />
        <div>
          <strong>Trace the links between eight payments</strong>
          <p>
            Follow a common parent company, inspect conflicting audit reports
            and open the earlier transaction behind a role reversal. This
            replaces the current view with signed samples.
          </p>
        </div>
        <button className="default" onClick={sample}>
          Replay approvals
        </button>
      </div>
      <div className="line">
        <h3>Controlled signed trials</h3>
        <select
          aria-label="Coordination environment"
          value={site}
          onChange={(e) => choose(e.target.value as typeof site)}
        >
          {Object.entries(sites).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
        <select
          aria-label="Coordination population"
          value={scope}
          onChange={(e) => pick(e.target.value as typeof scope)}
        >
          <option value="first">First purchases</option>
          <option value="unseen">No prior payment role</option>
          <option value="all">All purchases</option>
        </select>
      </div>
      <p>
        Every simulated purchase passes 0.12. Each run has 240 new payers making
        two purchases each. A new payer may already have approved another
        purchase. All profiles share a generator.{" "}
        {scope === "unseen" &&
          "This exploratory subset excludes prior payers and witnesses. Only ownership can trigger review here."}
      </p>
      <div className="ctxFacts">
        {[
          ["Role reversals", rows.reversals],
          ["Adverse audits", rows.adverse],
          ["Undecided", r.undecided],
          [
            "Runs meeting targets",
            runs.filter((x) => x.first.full.passed && x.all.full.passed)
              .length + " / 3",
          ],
        ].map(([k, v]) => (
          <div key={k}>
            <span>{k}</span>
            <b>{v}</b>
          </div>
        ))}
      </div>
      <Comparison
        rows={(Object.keys(modes) as (keyof typeof modes)[]).map((k) => [
          modes[k],
          rows[k],
        ])}
      />
      <p>
        In this run, {r.deferred_marks} marked purchases stayed unresolved and{" "}
        {r.supported_marks} received support. Targets require at least 80%
        recall and at most 1% false alerts on first and all purchases.
      </p>
      <details>
        <summary>
          Inspect the same reciprocal approval under nine audit panels
        </summary>
        <div className="table">
          <table>
            <thead>
              <tr>
                <th>Trial</th>
                <th>Misleading reports</th>
                <th>Panel</th>
                <th>Decision</th>
              </tr>
            </thead>
            <tbody>
              {signed.stress.map((x, i) => (
                <tr key={i}>
                  <th>{x.case}</th>
                  <td>{x.changed.map((v) => "ABC"[v]).join(", ") || "—"}</td>
                  <td>{x.panel}</td>
                  <td>{x.decision}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p>
          Two misleading reports overturn the panel. The approval history still
          prevents support.
        </p>
      </details>
      <div className="line">
        <h3>Transfer to unseen voting networks</h3>
        <select
          aria-label="Network history"
          value={cohort}
          onChange={(e) => select(e.target.value as typeof cohort)}
        >
          <option value="first">First incoming vote</option>
          <option value="both">Both parties new</option>
          <option value="all">All votes</option>
        </select>
      </div>
      <p>
        A model fitted on Bitcoin OTC predicts negative ratings and votes. Each
        network starts empty. The masked runs hide previous vote signs while
        retaining earlier connections.
      </p>
      {cohort === "both" ? (
        <Comparison
          rows={[
            ["Bitcoin Alpha · graph", alpha.graph.both],
            ["Wikipedia · graph", wiki.graph.both],
          ]}
        />
      ) : (
        <Comparison
          rows={[
            ["OTC holdout · graph", otc.graph[cohort]],
            ["Alpha · recipient", alpha.recipient[cohort]],
            ["Alpha · masked", alpha.blind[cohort]],
            ["Alpha · graph", alpha.graph[cohort]],
            ["Wikipedia · recipient", wiki.recipient[cohort]],
            ["Wikipedia · masked", wiki.blind[cohort]],
            ["Wikipedia · graph", wiki.graph[cohort]],
          ]}
        />
      )}
      <h3>Transfer across review platforms</h3>
      <Comparison
        rows={[
          ["Yelp holdout · graph", graph.yelp],
          ["Amazon · degree", degree.amazon],
          ["Amazon · graph", graph.amazon],
        ]}
      />
      <p>
        The review models see the full network structure. Public labels measure
        disagreement or review quality. Neither experiment validates payment
        fraud detection. These models have no influence on payment decisions.
      </p>
    </section>
  );
}
