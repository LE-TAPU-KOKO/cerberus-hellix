import { useState } from "react";
import { Download, Building2 } from "lucide-react";
import { download } from "./domain";
import { Comparison } from "./ContactStudy";
import signed from "../../docs/business-signed.json";
import external from "../../docs/business-public.json";
import regulator from "../../docs/business-psr.json";

const scenarios = {
  routine: "Routine payments",
  amendments: "Frequent amendments",
  disrupted: "Disrupted feeds",
  aligned: "Deceptive paperwork",
};
const screens = {
  legacy: "0.10 confirmation + policy",
  mandate: "Add prior order",
  owner: "Add account holder",
  combined: "Both independent checks",
};
const places = {
  chicago: "Chicago",
  baton: "Baton Rouge",
  cook: "Cook County",
};
const num = (v: number) => v.toLocaleString("en-US");
const pct = (v: number) => (v * 100).toFixed(2) + "%";

export default function BusinessStudy({ sample }: { sample: () => void }) {
  const [site, choose] = useState<keyof typeof scenarios>("routine");
  const [scope, pick] = useState<"all" | "first">("first");
  const { primary, replicates } = signed[site];
  const rows = primary[scope],
    r = rows.combined;
  const runs = [primary, ...replicates];
  return (
    <section className="panel lab coldLab selectLab ctxLab contactLab businessLab">
      <div className="line">
        <h2>Can a valid approval be misleading?</h2>
        <button
          className="default"
          onClick={() =>
            download(
              "business-intent.json",
              JSON.stringify({ signed, external, regulator }, null, 2),
            )
          }
        >
          <Download size={15} /> Export business study
        </button>
      </div>
      <div className="ctxBanner">
        <Building2 size={28} />
        <div>
          <strong>One login · eight confirmed payments</strong>
          <p>
            Trace a redirected payment back to a signed purchase instruction and
            a separate account holder check. This replaces the current view with
            sample data.
          </p>
        </div>
        <button className="default" onClick={sample}>
          Replay payments
        </button>
      </div>
      <div className="line">
        <h3>Controlled signed trials</h3>
        <select
          aria-label="Payment environment"
          value={site}
          onChange={(e) => choose(e.target.value as typeof site)}
        >
          {Object.entries(scenarios).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
        <select
          aria-label="Payment population"
          value={scope}
          onChange={(e) => pick(e.target.value as typeof scope)}
        >
          <option value="first">First payments</option>
          <option value="all">All payments</option>
        </select>
      </div>
      <p>
        All approvals pass the original action check by design. Each run uses
        400 fresh accounts with two payments each. These four scenarios share a
        simulator.
      </p>
      <div className="ctxFacts">
        {[
          ["Marked payments found", pct(r.recall)],
          ["Undecided", num(r.undecided)],
          ["Marked but supported", num(r.supported_marks)],
          [
            "Runs meeting both targets",
            runs.filter(
              (run) => run.first.combined.passed && run.all.combined.passed,
            ).length + " / 3",
          ],
        ].map(([k, v]) => (
          <div key={k}>
            <span>{k}</span>
            <b>{v}</b>
          </div>
        ))}
      </div>
      <Comparison
        rows={(Object.keys(screens) as (keyof typeof screens)[]).map((k) => [
          screens[k],
          rows[k],
        ])}
      />
      <p>
        Repeat recall ·{" "}
        {replicates.map((a) => pct(a[scope].combined.recall)).join(" and ")}.
        The target requires at least 80% recall and at most 1% of ordinary
        payments flagged, for both populations. Only routine payments met it in
        all three runs.
      </p>
      <details>
        <summary>Why payments were flagged or deferred</summary>
        <div className="grantPath">
          {Object.entries(r.reasons).map(([k, n]) => (
            <span key={k}>
              {k} · {num(n)}
            </span>
          ))}
        </div>
        <p>
          Of {r.marked} marked payments, {r.deferred_marks} remained unresolved.
          A prior order and a legitimate account can both agree with misleading
          instructions.
        </p>
      </details>
      <div className="line">
        <h3>Public payments · 2024</h3>
      </div>
      <p>
        Can a payment reference resolve a recipient from 2018–2023 contracts?
        Chicago and Baton Rouge use document numbers. Cook County uses vendor
        IDs. A different name alone cannot establish deception.
      </p>
      <div className="table">
        <table>
          <thead>
            <tr>
              {[
                "Jurisdiction",
                "Distinct pairs",
                "Exact",
                "Formatting only",
                "Different",
                "Ambiguous",
                "Missing",
              ].map((t) => (
                <th key={t}>{t}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {(Object.keys(places) as (keyof typeof places)[]).map((k) => {
              const v = external[k];
              return (
                <tr key={k}>
                  <th>{places[k]}</th>
                  {[
                    v.pairs,
                    v.literal,
                    v.formatting,
                    v.different,
                    v.ambiguous,
                    v.missing,
                  ].map((n, i) => (
                    <td key={i}>{num(n)}</td>
                  ))}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <div className="line">
        <h3>UK scam reports · receiver history</h3>
      </div>
      <p>
        Using the previous year's reported scam volume per million payments
        improved on the group median for one provider group and did worse for
        the other. These rates describe providers, never individual recipients.
      </p>
      <div className="intentPublic">
        {Object.entries(regulator.groups).map(([name, g]) => (
          <article key={name}>
            <strong>
              {name} providers · {g.paired} of {g.reported} paired
            </strong>
            <p>
              Mean absolute error per million · {g.carry_error.toFixed(1)} using
              2022 history versus {g.median_error.toFixed(1)} using the median.
            </p>
          </article>
        ))}
      </div>
    </section>
  );
}
