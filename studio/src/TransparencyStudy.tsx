import { useState } from "react";
import { Download, Archive } from "lucide-react";
import { download } from "./domain";
import signed from "../../docs/transparency-signed.json";
import external from "../../docs/transparency-public.json";

const methods = {
  prior: "0.14 provenance",
  presence: "Require five slots",
  full: "Witnessed log + unanimity",
};
const stages = {
  delivery: "Missing after registration",
  registration: "Missing before registration",
  replacement: "Signed replacements",
  intact: "Complete delivery",
};
const count = (x: number) => x.toLocaleString("en-US");
type Counts = Partial<Record<string, number>>;

export default function TransparencyStudy({ sample }: { sample: () => void }) {
  const [stage, pick] = useState("delivery");
  const [kind, choose] = useState("omission");
  const [size, select] = useState(3);
  const r = signed.conditions.find(
    (x) => x.kind === kind && x.stage === stage && x.size === size,
  )!;
  const lost = signed.paired.filter((x) => x.loss === "dissent missing").length;
  const outcomes = (k: keyof typeof methods): Counts => r[k];
  return (
    <section className="panel lab coldLab selectLab ctxLab contactLab transparencyLab">
      <div className="line">
        <h2>Did every report arrive?</h2>
        <button
          className="default"
          onClick={() =>
            download(
              "transparency-study.json",
              JSON.stringify({ signed, external }, null, 2),
            )
          }
        >
          <Download size={15} /> Export transparency study
        </button>
      </div>
      <div className="ctxBanner">
        <Archive size={28} />
        <div>
          <strong>Two missing reports change a payment decision</strong>
          <p>
            Open nine signed examples and compare the independent archive with
            the delivered evidence. This replaces the current view.
          </p>
        </div>
        <button className="default" onClick={sample}>
          Replay transparency
        </button>
      </div>
      <div className="line">
        <h3>Compromised authorities</h3>
        <select
          aria-label="Registry behavior"
          value={kind}
          onChange={(e) => choose(e.target.value)}
        >
          <option value="omission">Conceal a conflict</option>
          <option value="fabrication">Invent a conflict</option>
        </select>
        <select
          aria-label="Delivery condition"
          value={stage}
          onChange={(e) => pick(e.target.value)}
        >
          {Object.entries(stages).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
        <select
          aria-label="Compromised issuers"
          value={size}
          onChange={(e) => select(Number(e.target.value))}
        >
          {[0, 1, 2, 3, 4, 5].map((i) => (
            <option key={i} value={i}>
              {i} of 5 compromised
            </option>
          ))}
        </select>
      </div>
      <p>
        Each row covers all {r.n} placements of the selected issuers on one
        simulated payment.{" "}
        {kind === "omission"
          ? "The supplier and callback contact share a controller. Support is an error."
          : "The supplier and callback contact are independent. Review is an error."}{" "}
        {stage === "replacement"
          ? "All contrary reports are replaced by valid signed revisions."
          : stage === "intact"
            ? "All five reports arrive."
            : "Reports from the remaining honest issuers are removed."}
      </p>
      <div className="table">
        <table>
          <thead>
            <tr>
              <th>Screen</th>
              <th>Review</th>
              <th>Undecided</th>
              <th>Supported</th>
            </tr>
          </thead>
          <tbody>
            {(Object.keys(methods) as (keyof typeof methods)[]).map((k) => (
              <tr key={k} className={k === "full" ? "focusPolicy" : ""}>
                <th>{methods[k]}</th>
                <td>{outcomes(k).review ?? 0}</td>
                <td>{outcomes(k).undecided ?? 0}</td>
                <td>{outcomes(k).supported ?? 0}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="grantPath">
        {Object.entries(r.loss).map(([label, v]) => (
          <span key={label}>
            {label} · {v}
          </span>
        ))}
      </div>
      <p>
        Unanimity withholds support when registered sources disagree. If every
        source agrees on a false account before logging, the log preserves the
        error.
      </p>
      <details>
        <summary>Could random loss remove only the dissent?</summary>
        <p>
          Yes. For a panel of three clear and two adverse reports, {lost} of{" "}
          {signed.paired.length} equally weighted pairs removed exactly the
          adverse reports. The pattern alone cannot establish intent.
        </p>
      </details>
      <h3>Unseen public transparency logs</h3>
      <div className="table">
        <table>
          <thead>
            <tr>
              <th>Source</th>
              <th>Verified entries</th>
              <th>Changed records rejected</th>
              <th>Short proofs rejected</th>
            </tr>
          </thead>
          <tbody>
            {(["pypi", "npm", "go"] as const).map((k, i) => {
              const x = external[k];
              return (
                <tr key={k}>
                  <th>{["PyPI", "npm", "Go checksum database"][i]}</th>
                  <td>
                    {count(x.verified)} / {count(x.entries)}
                  </td>
                  <td>{x.changed_rejected}</td>
                  <td>{x.short_rejected}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p>
        PyPI and npm share Rekor. Of 40 metadata endpoints,{" "}
        {external.pypi.absent + external.npm.absent} returned no attestations at
        the requested URL. Go uses a separate log. We changed one record and
        shortened one proof per Go tile and per Rekor entry.
      </p>
      <div className="ctxFacts">
        {[
          ["Go ranges", external.go.tiles],
          ["Deletion trials", external.go.omissions],
          ["Detected by survivors", external.go.survivor_alerts],
          ["Detected by range", external.go.range_alerts],
        ].map(([k, v]) => (
          <div key={k}>
            <span>{k}</span>
            <b>{count(Number(v))}</b>
          </div>
        ))}
      </div>
      <p>
        The surviving proofs stayed valid. Comparing expected and received
        positions located each controlled omission. Public tests measure log
        integrity and coverage. They provide no payment fraud labels.
      </p>
    </section>
  );
}
