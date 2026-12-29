import { useState } from "react";
import { Download, ScanSearch } from "lucide-react";
import { download, type SelectRecord } from "./domain";
import guide from "../../docs/select-guide.json";
import transfer from "../../docs/select-transfer.json";
import logins from "../../docs/select-logins.json";
import signed from "../../docs/select-signed.json";
const fmt = (n: number) =>
  n.toLocaleString(undefined, { maximumFractionDigits: 1 });
const pct = (p: number | null | undefined) =>
  p == null ? "—" : (100 * p).toFixed(2) + "%";
const names: Record<string, string> = {
  none: "No reads",
  random: "Random · 20%",
  risk: "Risk · 20%",
  entropy: "Entropy · 20%",
  value: "Value · 20%",
  small: "Value · 5%",
  full: "Full budget",
  outage: "Half available",
  missing: "No replies",
};
const sources = {
  guide: "GUIDE · initial",
  transfer: "GUIDE · new sites",
  logins: "Login datasets",
  signed: "Signed simulations",
};
const loginNames = {
  finn: "FinnGen",
  anom: "AnomX",
  brady: "Brady",
  master: "Trusted devices",
};
const notes = {
  finn: "Every user token occurs once. A failed or denied challenge is weak evidence for the synthetic suspicion flag.",
  anom: "Only login rows. We reveal the recorded login outcome after selection. An anomaly flag has no independent incident adjudication.",
  brady:
    "Timing and typing data from simulated users. None of the first observations are marked.",
  master:
    "The trusted-device dataset has no positive labels. Only workload is interpretable.",
};
type Row = {
  n: number;
  asked: number;
  answered: number;
  tp: number | null;
  marked: number | null;
  recall: number | null;
  precision: number | null;
  background_per_100k: number | null;
  brier: number;
  undecided?: number;
};
function Rows({ data }: { data: Record<string, Row> }) {
  return (
    <div className="table">
      <table>
        <thead>
          <tr>
            {[
              "Method",
              "Requested",
              "Answered",
              "Found / marked",
              "Recall",
              "Precision",
              "Background / 100k",
              "Brier loss",
              ...(data.value.undecided == null ? [] : ["Undecided"]),
            ].map((k) => (
              <th key={k}>{k}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {Object.entries(data).map(([k, r]) => (
            <tr className={k === "value" ? "focusPolicy" : ""} key={k}>
              <th>{names[k]}</th>
              <td>{fmt(r.asked)}</td>
              <td>{fmt(r.answered)}</td>
              <td>
                {fmt(r.tp ?? 0)} / {fmt(r.marked ?? 0)}
              </td>
              <td>{pct(r.recall)}</td>
              <td>{pct(r.precision)}</td>
              <td>
                {r.background_per_100k == null
                  ? "—"
                  : fmt(r.background_per_100k)}
              </td>
              <td>{r.brier.toFixed(4)}</td>
              {r.undecided != null && <td>{fmt(r.undecided)}</td>}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
export function SelectStudy({ sample }: { sample: () => void }) {
  const [site, setSite] = useState<keyof typeof sources>("guide");
  const [file, setFile] = useState<keyof typeof logins>("finn");
  const [scenario, choose] = useState<keyof typeof signed>("expected");
  const [first, scope] = useState(false);
  const [method, view] = useState<keyof typeof guide.policies>("value");
  const showGuide = site === "guide" || site === "transfer";
  const cohort = site === "guide" ? guide : transfer;
  const sets = cohort.policies[method].conformal;
  const data =
    site === "signed"
      ? signed[scenario]
      : site === "logins"
        ? logins[file][first ? "first" : "all"]
        : first
          ? Object.fromEntries(
              Object.entries(cohort.policies).map(([k, v]) => [k, v.first]),
            )
          : cohort.policies;
  const row = data.value;
  const follow = transfer.pooled_followup;
  return (
    <section className="panel lab coldLab selectLab">
      <div className="line">
        <h2>When is another check worth it?</h2>
        <button
          className="default"
          onClick={() =>
            download(
              "verification-study.json",
              JSON.stringify({ guide, transfer, logins, signed }, null, 2),
            )
          }
        >
          <Download size={15} />
          Export study
        </button>
      </div>
      <div className="ctxBanner">
        <ScanSearch size={24} />
        <div>
          <strong>Inspect an independent check</strong>
          <p>
            Replay four signed first logins. Compare a conflict with a missing
            reply. This replaces the current view.
          </p>
        </div>
        <button className="default" onClick={sample}>
          Replay verification
        </button>
      </div>
      <div className="modes">
        {(Object.keys(sources) as (keyof typeof sources)[]).map((k) => (
          <button
            className="default"
            key={k}
            aria-pressed={k === site}
            onClick={() => {
              setSite(k);
              scope(false);
            }}
          >
            {sources[k]}
          </button>
        ))}
      </div>
      <div className="line">
        {showGuide && (
          <h3>
            {fmt(cohort.source.split.at(-1)!.organizations)} held-out
            organizations
          </h3>
        )}
        {site === "logins" && (
          <select
            aria-label="Login publication"
            value={file}
            onChange={(e) => setFile(e.target.value as typeof file)}
          >
            {Object.entries(loginNames).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
        )}
        {site === "signed" ? (
          <select
            aria-label="Verifier quality"
            value={scenario}
            onChange={(e) => choose(e.target.value as typeof scenario)}
          >
            <option value="expected">Assumed quality</option>
            <option value="degraded">Degraded quality</option>
            <option value="missing">No response</option>
          </select>
        ) : (
          <select
            aria-label="Verification cohort"
            value={first ? "first" : "all"}
            onChange={(e) => scope(e.target.value === "first")}
          >
            <option value="all">All observations</option>
            <option value="first">
              {showGuide
                ? "First incident per site"
                : "First observation per account"}
            </option>
          </select>
        )}
      </div>
      <p>
        {site === "signed"
          ? "Simulated first logins. The value policy requests checks only when estimated benefit exceeds one percentage point. The budget applies to eligible observations. Missing evidence counts against recall."
          : site === "logins"
            ? notes[file]
            : site === "guide"
              ? "Real incident triage. The initial model sees an alert category and may retrieve the detector or a summary of affected entities."
              : "The follow-up model sees detector metadata and may read evidence from the first alert. These organizations were absent from the initial study."}
      </p>
      <div className="seqGrid cohort">
        {[
          ["Observations", fmt(row.n)],
          ["Checks at 20% budget", fmt(row.asked)],
          ["Value policy recall", pct(row.recall)],
        ].map(([label, val]) => (
          <div key={label}>
            <small>{label}</small>
            <strong>{val}</strong>
          </div>
        ))}
      </div>
      <Rows data={data} />
      <p>
        Value prioritizes expected improvement. Entropy prioritizes uncertainty.
        Lower Brier loss means better probability estimates. A dash marks
        undefined metrics.{" "}
        {showGuide
          ? "Each policy uses its own calibration cutoff. The read budget rounds down within each organization."
          : ""}
      </p>
      {showGuide && (
        <>
          <hr />
          <div className="line">
            <h3>How often does the model choose one label?</h3>
            <select
              aria-label="Uncertainty policy"
              value={method}
              onChange={(e) => view(e.target.value as typeof method)}
            >
              {Object.keys(guide.policies).map((k) => (
                <option key={k} value={k}>
                  {names[k]}
                </option>
              ))}
            </select>
          </div>
          <p>
            All incidents · A prediction set can include either class, both or
            neither. Coverage measures whether the true label is among the
            possibilities.
          </p>
          <div className="coveragePlot">
            {[
              ["One label", sets.singleton],
              ["Both labels", sets.double],
              ["No label", sets.empty],
            ].map(([k, v]) => (
              <div key={k}>
                <span>{k}</span>
                <div>
                  <i
                    style={{
                      width: pct(Number(v) / cohort.policies[method].n),
                    }}
                  />
                </div>
                <b>{fmt(Number(v))} incidents</b>
              </div>
            ))}
          </div>
          <p>
            Set coverage {pct(sets.coverage)} overall and{" "}
            {pct(sets.class_coverage[1])} for true positives. Error among
            single-label predictions was {pct(sets.singleton_error)}. The
            calibration target was 90% per class.
          </p>
          {site === "transfer" && (
            <details>
              <summary>Why were so few checks requested?</summary>
              <p>
                {fmt(follow.sites_under_five)} sites had fewer than five
                incidents. A separate follow-up pooled the 20% budget across
                sites. It used {follow.value.asked} reads across{" "}
                {follow.value.sites_asked} sites. This reused the same cases.
              </p>
              <Rows
                data={{
                  random: follow.random,
                  entropy: follow.entropy,
                  risk: follow.risk,
                  value: follow.value,
                }}
              />
            </details>
          )}
        </>
      )}
    </section>
  );
}

export function SelectDetail({ data: d }: { data: SelectRecord }) {
  if (d.status !== "ready")
    return <p>Selective verification unavailable · {d.status}</p>;
  return (
    <div className="selectDetail">
      <div className="line">
        <h3>Selective verification</h3>
        <b>{d.quality?.final ?? d.final}</b>
      </div>
      <p>
        Simulated calibration · {fmt(d.support!)} observations · entropy{" "}
        {d.entropy!.toFixed(2)} bits
      </p>
      {(
        [
          ["Before", d.lower!, d.upper!, d.prior!],
          ["Fixed", d.after_low!, d.after_high!, d.after!],
          ...(d.quality
            ? [
                [
                  "Audited",
                  d.quality.low,
                  d.quality.high,
                  d.quality.after,
                ] as const,
              ]
            : []),
        ] as const
      ).map(([key, low, high, p]) => (
        <div className="uncertaintyBar" key={key}>
          <span>{key}</span>
          <div>
            <i style={{ left: pct(low), width: pct(high - low) }} />
            <em style={{ left: pct(p) }} />
          </div>
          <b>{pct(p)}</b>
          <small>
            {pct(low)} – {pct(high)}
          </small>
        </div>
      ))}
      <p>
        {d.recommend
          ? "Recommended check · " + d.method
          : "No additional check recommended"}{" "}
        · expected error reduction {pct(d.gain)}
      </p>
      <strong>
        Reply · {d.reply}
        {d.issuer ? " · " + d.issuer : ""}
      </strong>
      <p>
        Fixed assumptions give “{d.final}”.{" "}
        {d.quality && (
          <>
            The audit gate reports “{d.quality.status}” with {d.quality.support}{" "}
            prior observations.{" "}
            {d.quality.used ? "Reply applied." : "Original estimate retained."}
          </>
        )}{" "}
        Ranges reflect variation across simulated settings and assumed reply
        quality. This replay cannot initiate a challenge or change the case
        verdict.
      </p>
    </div>
  );
}
