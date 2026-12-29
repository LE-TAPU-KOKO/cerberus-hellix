import { useState } from "react";
import { Download, ListChecks } from "lucide-react";
import { download } from "./domain";
import { Comparison } from "./ContactStudy";
import signed from "../../docs/intent-signed.json";
import external from "../../docs/intent-public.json";
const sites = {
  payments: "Payments",
  exports: "Delegated exports",
  degraded: "Missing evidence",
  confirmed: "Misled approver",
};
const names = {
  contact: "Login + grant",
  confirmation: "Add confirmation",
  policy: "Add action policy",
  continuous: "Continuous checks",
};
const num = (n: number) => n.toLocaleString("en-US");
const pct = (v: number) => (v * 100).toFixed(2) + "%";

export default function IntentStudy({ sample }: { sample: () => void }) {
  const [site, choose] = useState<keyof typeof sites>("payments");
  const [scope, select] = useState<"all" | "first">("first");
  const { primary, replicates } = signed[site];
  const data = primary[scope],
    result = data.continuous;
  const { loans: l, employee: e, commerce: c, procurement: p } = external;
  return (
    <section className="panel lab coldLab selectLab ctxLab contactLab intentLab">
      <div className="line">
        <h2>Did the action match the approval?</h2>
        <button
          className="default"
          onClick={() =>
            download(
              "action-intent.json",
              JSON.stringify({ signed, external }, null, 2),
            )
          }
        >
          <Download size={15} /> Export action study
        </button>
      </div>
      <div className="ctxBanner">
        <ListChecks size={28} />
        <div>
          <strong>One verified login · seven actions</strong>
          <p>
            Compare a recipient change before authorization with a change during
            execution. Replay replaces the current view with signed samples.
          </p>
        </div>
        <button className="default" onClick={sample}>
          Replay actions
        </button>
      </div>
      <div className="line">
        <h3>Signed simulations</h3>
        <select
          aria-label="Action environment"
          value={site}
          onChange={(ev) => choose(ev.target.value as typeof site)}
        >
          {Object.entries(sites).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
        <select
          aria-label="Action population"
          value={scope}
          onChange={(ev) => select(ev.target.value as typeof scope)}
        >
          <option value="first">First actions</option>
          <option value="all">All actions</option>
        </select>
      </div>
      <p>
        Each run starts with 600 new accounts and valid grants. All four
        scenarios use the same simulator.{" "}
        {site === "confirmed"
          ? "Most marked actions here have valid approvals and ordinary terms."
          : site === "degraded"
            ? "Half the actions are exposed to a missing claim or disrupted session signal."
            : "Each account submits four actions."}
      </p>
      <div className="ctxFacts">
        {[
          ["Marked actions found", pct(result.recall)],
          ["Undecided", num(result.undecided)],
          ["Marked but supported", num(result.supported_marks)],
          ["This slice", result.passed ? "Passed" : "Below target"],
        ].map(([k, v]) => (
          <div key={k}>
            <span>{k}</span>
            <b>{v}</b>
          </div>
        ))}
      </div>
      <Comparison
        rows={(Object.keys(names) as (keyof typeof names)[]).map((k) => [
          names[k],
          data[k],
        ])}
      />
      <p>
        Recall includes unresolved actions. Repeat runs found{" "}
        {replicates.map((r) => pct(r[scope].continuous.recall)).join(" and ")}.
        The release target requires at least 80% recall and at most 1% false
        alerts on both populations in every scenario. No scenario passed both
        tests in the primary run.
      </p>
      <details>
        <summary>Inspect continuous decisions and later receipts</summary>
        <div className="grantPath">
          {Object.entries(result.reasons).map(([k, n]) => (
            <span key={k}>
              {k} · {num(n)}
            </span>
          ))}
        </div>
        <h4>False alerts by reason</h4>
        <div className="grantPath">
          {Object.entries(result.false_reasons).map(([k, n]) => (
            <span key={k}>
              {k} · {num(n)}
            </span>
          ))}
        </div>
        <p>
          Across all {num(primary.all.continuous.n)} actions, receipts revealed{" "}
          {primary.change_hits} of {primary.change_truth} simulated changes
          after authorization. These observations never enter the initial check.
        </p>
      </details>
      <div className="line">
        <h3>Four public datasets</h3>
      </div>
      <p>
        These historical records test separate parts of the workflow. None
        includes signed intent with confirmed attack labels.
      </p>
      <div className="intentPublic">
        <article>
          <strong>Employee access · Amazon</strong>
          <p>
            On {num(e.managers[2])} unseen managers, roles alone caught{" "}
            {e.role.held.tp} of {e.role.held.marked} denials. Adding the
            resource caught {e.resource.held.tp}. On unfamiliar resources that
            fell to {e.resource.cold.tp} of {e.resource.cold.marked}.
          </p>
        </article>
        <article>
          <strong>Loan offers · BPI 2017</strong>
          <p>
            Offer IDs linked {num(l.matched)} acceptances. Picking the latest
            offer would have selected the wrong one {num(l.latest_wrong)} times.
          </p>
        </article>
        <article>
          <strong>Procurement · BPI 2019</strong>
          <p>
            Of {num(p.eligible)} items requiring three-way matching,{" "}
            {num(p.match)} matched, {num(p.ambiguous)} were ambiguous and{" "}
            {num(p.no_clearance)} lacked clearance. {num(p.value_change)} had a
            value change.
          </p>
        </article>
        <article>
          <strong>Orders · Olist</strong>
          <p>
            On first orders, counting all payments reduced mismatches from{" "}
            {num(c.first.first_payment_changed)} to{" "}
            {num(c.first.all_payments_changed)}. {num(c.first.missing)} orders
            lacked complete evidence. This is a retrospective audit.
          </p>
        </article>
      </div>
    </section>
  );
}
