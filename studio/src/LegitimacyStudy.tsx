import { useState } from "react";
import { Download, Network } from "lucide-react";
import { download } from "./domain";
import { Comparison } from "./ContactStudy";
import signed from "../../docs/legitimacy-signed.json";
import external from "../../docs/legitimacy-public.json";

const sites = {
  standard: "Standard purchases",
  onboarding: "Supplier onboarding",
  shared: "Shared evidence",
  collusion: "Coordinated deception",
};
const modes = {
  baseline: "0.11 business intent",
  demand: "Requisition",
  corroborated: "Three witnesses",
  full: "Add language caution",
};
const pct = (v: number) => (100 * v).toFixed(2) + "%";

export default function LegitimacyStudy({ sample }: { sample: () => void }) {
  const [site, choose] = useState<keyof typeof sites>("standard");
  const [scope, pick] = useState<"first" | "all">("first");
  const [task, switchTask] = useState<keyof typeof external>("procurement");
  const { primary, replicates } = signed[site];
  const rows = primary[scope],
    r = rows.full;
  const result = external[task];
  const amount = r.undecided - rows.corroborated.undecided;
  const held = rows.corroborated.supported_marks - r.supported_marks;
  const runs = [primary, ...replicates];
  return (
    <section className="panel lab coldLab selectLab ctxLab contactLab legitimacyLab">
      <div className="line">
        <h2>Was this purchase independently confirmed?</h2>
        <button
          className="default"
          onClick={() =>
            download(
              "legitimacy-study.json",
              JSON.stringify({ signed, external }, null, 2),
            )
          }
        >
          <Download size={15} />
          Export legitimacy study
        </button>
      </div>
      <div className="ctxBanner">
        <Network size={28} />
        <div>
          <strong>Eight purchases with valid paperwork</strong>
          <p>
            Compare a prior requisition, supplier status and a callback to a
            known contact. Replace the current view with signed samples.
          </p>
        </div>
        <button className="default" onClick={sample}>
          Replay purchases
        </button>
      </div>
      <div className="line">
        <h3>Controlled signed trials</h3>
        <select
          aria-label="Legitimacy environment"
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
          aria-label="Legitimacy population"
          value={scope}
          onChange={(e) => pick(e.target.value as typeof scope)}
        >
          <option value="first">First purchases</option>
          <option value="all">All purchases</option>
        </select>
      </div>
      <p>
        Every simulated payment passes 0.11. Each run starts with 300 new
        accounts making two purchases each. All scenarios share a generator.
      </p>
      <div className="ctxFacts">
        {[
          ["Marked payments found", pct(r.recall)],
          ["Undecided", r.undecided],
          ["Shared evidence", rows.shared],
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
        Of {r.marked} marked purchases, {r.deferred_marks} remained unresolved
        and {r.supported_marks} received support. Language cues deferred{" "}
        {amount} additional purchases, including {held} marked cases. Deferral
        never counts as detection.
      </p>
      <details>
        <summary>Inspect sources and repeat runs</summary>
        <div className="grantPath">
          {Object.entries(r.reasons).map(([k, n]) => (
            <span key={k}>
              {k} · {n}
            </span>
          ))}
        </div>
        <p>
          Repeat recall ·{" "}
          {replicates.map((v) => pct(v[scope].full.recall)).join(" and ")}. Each
          run needs at least 80% recall and at most 1% ordinary alerts for first
          and all payments. Only standard purchases passed consistently.
        </p>
      </details>
      <div className="line">
        <h3>External transfer tests</h3>
        <select
          aria-label="External legitimacy task"
          value={task}
          onChange={(e) => switchTask(e.target.value as typeof task)}
        >
          <option value="procurement">Tender prices</option>
          <option value="communication">Message language</option>
        </select>
      </div>
      <p>
        {task === "procurement"
          ? "The Ukrainian source labels tenders involving a sanctioned bidder. South Korea labels bid rigging. The frozen model uses bid counts and prices."
          : "Two models learned from SMS spam. The first uses words and the second uses message structure. Both face the same two external tests, fraudulent job advertisements and mobile-money scams in Mozambique."}
      </p>
      <Comparison
        rows={
          task === "procurement"
            ? [
                ["Ukraine holdout", result.source.model],
                ["South Korea", result.target.model],
              ]
            : [
                ["SMS · words", result.source.model],
                ["SMS · structure", external.communication.source.structure],
                ["Mozambique · words", external.communication.moz.model],
                [
                  "Mozambique · structure",
                  external.communication.moz.structure,
                ],
                ["Mozambique · cues", external.communication.moz.caution],
                ["Job offers · words", result.target.model],
                [
                  "Job offers · structure",
                  external.communication.target.structure,
                ],
                ["Job offers · cues", external.communication.target.caution],
              ]
        }
      />
      <p>
        {task === "procurement" && (
          <>
            The same model flagged {external.procurement.unlabelled.flags} of{" "}
            {external.procurement.unlabelled.n} Brazilian notices without
            per-notice labels.{" "}
          </>
        )}
        These are research diagnostics. The fitted models never influence the
        signed decision.
      </p>
    </section>
  );
}
