import { useState } from "react";
import { Download, Scale } from "lucide-react";
import { download } from "./domain";
import signed from "../../docs/resolution-signed.json";
import external from "../../docs/resolution-public.json";

type Row = {
  correct: number;
  wrong_support: number;
  false_review: number;
  undecided: number;
  reads: number;
  loss: number;
};
const primary = {
  two: "Two misleading",
  one: "One misleading",
  accurate: "Accurate",
  switch: "Two switch halfway",
  conceal: "Conceal conflicts",
  all: "All misleading",
  bad_audit: "Original audits also wrong",
};
const reserve = {
  reserve: "Noisy reserve",
  one_reversed: "One reserve reversed",
  both_reversed: "Both reserves reversed",
  switch: "Both switch halfway",
  selective_loss: "Missing adverse reports",
};
const sites = {
  SpamAssasin: "SpamAssassin",
  Ling: "Ling",
  CEAS_08: "CEAS 2008",
  YouTube: "YouTube · channel holdout",
  TREC_07: "TREC 2007 · recheck holdout",
};
const fmt = (x: number) => x.toLocaleString("en-US");
function Table({ rows }: { rows: [string, Row][] }) {
  return (
    <div className="table">
      <table>
        <thead>
          <tr>
            <th>Evidence route</th>
            <th>Correct</th>
            <th>Wrong support</th>
            <th>False review</th>
            <th>Deferred</th>
            <th>Coverage</th>
            <th>Reads</th>
            <th>Loss / case</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(([name, r], i) => {
            const n =
              r.correct + r.false_review + r.wrong_support + r.undecided;
            return (
              <tr
                key={name}
                className={i === rows.length - 1 ? "focusPolicy" : ""}
              >
                <th>{name}</th>
                <td>{fmt(r.correct)}</td>
                <td>{fmt(r.wrong_support)}</td>
                <td>{fmt(r.false_review)}</td>
                <td>{fmt(r.undecided)}</td>
                <td>{(100 * (1 - r.undecided / n)).toFixed(1)}%</td>
                <td>{fmt(r.reads)}</td>
                <td>{(r.loss / n).toFixed(3)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
export default function ResolutionStudy({ sample }: { sample: () => void }) {
  const [fault, setFault] = useState<keyof typeof primary>("two");
  const [backup, setBackup] = useState<keyof typeof reserve>("reserve");
  const [site, setSite] = useState<keyof typeof sites>("SpamAssasin");
  const [flip, setFlip] = useState<"original" | "reversal">("original");
  const [count, setCount] = useState<0 | 1 | 2>(0);
  const r = signed.scenarios[fault],
    checked = r[`guard_${backup}` as const];
  const d = external.targets[site],
    out = d[flip].results,
    profile = d.calibration.local;
  const pair = d[flip].paired.local;
  return (
    <section className="panel lab coldLab selectLab ctxLab contactLab adaptiveLab resolutionLab">
      <div className="line">
        <h2>Can we resolve a disputed decision?</h2>
        <button
          className="default"
          onClick={() =>
            download(
              "resolution-study.json",
              JSON.stringify({ signed, external }, null, 2),
            )
          }
        >
          <Download size={15} />
          Export recovery results
        </button>
      </div>
      <div className="ctxBanner">
        <Scale size={28} />
        <div>
          <strong>Check two independent control maps</strong>
          <p>
            Open a disputed payment. Compare the calibrated reserve reports with
            Adaptive · Balanced on the same case. This replaces your current
            view.
          </p>
        </div>
        <button className="default" onClick={sample}>
          Replay decision recovery
        </button>
      </div>
      <div className="line">
        <h3>Signed simulation · 256 cases</h3>
        <select
          aria-label="Original panel"
          value={fault}
          onChange={(e) => setFault(e.target.value as typeof fault)}
        >
          {Object.entries(primary).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
        <select
          aria-label="Reserve behavior"
          value={backup}
          onChange={(e) => setBackup(e.target.value as typeof backup)}
        >
          {Object.entries(reserve).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
      </div>
      <div className="sourceAudit">
        <div>
          <small>Deferred by 0.17</small>
          <b>{r.prior.undecided} cases</b>
        </div>
        <div>
          <small>Correctly recovered</small>
          <b>{checked.recovered_correct} cases</b>
        </div>
        <div>
          <small>Incorrectly recovered</small>
          <b>{checked.recovered_wrong} cases</b>
        </div>
        <div>
          <small>Still deferred overall</small>
          <b>{checked.undecided} cases</b>
        </div>
      </div>
      <Table
        rows={[
          ["0.17 · Sparse audits", r.prior],
          ["Reserve · Frozen", r[backup]],
          ["Reserve · Monitored", checked],
          ["Balanced + review recheck", r[`recheck_${backup}` as const]],
        ]}
      />
      <p>
        The cards compare monitored reserve with 0.17 on the same cases.
        Recovered counts cover only the original deferrals. The table compares
        full alternative routes. The reserve gets two additional sources and 512
        simulated calibration cases. Reversing the reserve reports tests how
        long mistakes continue before an alarm.
      </p>
      <div className="line">
        <h3>Previously unused collections</h3>
        <select
          aria-label="Message collection"
          value={site}
          onChange={(e) => setSite(e.target.value as typeof site)}
        >
          {Object.entries(sites).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
        <select
          aria-label="Primary intervention"
          value={flip}
          onChange={(e) => setFlip(e.target.value as typeof flip)}
        >
          <option value="original">Original classifiers</option>
          <option value="reversal">Reverse first two</option>
        </select>
      </div>
      <p>
        {fmt(d.n)} held-out messages · {fmt(profile.cases)} separate local
        labels. The classifiers train on Enron and TREC 2006.{" "}
        {site === "YouTube"
          ? "The final check uses public video comments."
          : site === "TREC_07"
            ? "This later collection shares a benchmark family with TREC 2006."
            : "The mail collections share a curator."}{" "}
        These are tests of spam classification.
      </p>
      <div className="sourceAudit">
        {Object.entries(profile.rules).map(([k, v]) => (
          <div key={k}>
            <small>
              {k === "review" ? "Review" : "Support"} · {v.limit * 100}% limit
            </small>
            <b>
              {v.chosen
                ? "Minimum score " + v.chosen.threshold + "/100"
                : "No qualifying threshold"}
            </b>
            <span>
              {v.chosen
                ? (v.chosen.upper * 100).toFixed(2) + "% upper error bound"
                : "All decisions in this direction defer"}
            </span>
          </div>
        ))}
      </div>
      <Table
        rows={[
          ["0.17 · No feedback", out.cold],
          ["0.17 · Sparse audits", out.sparse],
          ["Agreement only", out.agreement],
          ["Pooled · No local labels", out.pooled],
          ["Local · 64 labels", out.small],
          ["Local calibration", out.local],
          ["Balanced + review recheck", out.recheck_0],
        ]}
      />
      <p>
        Of the prior sparse policy’s deferrals, local calibration recovered{" "}
        {fmt(pair.recovered_correct)} correctly and {fmt(pair.recovered_wrong)}{" "}
        incorrectly. It also gave up {fmt(pair.retracted_correct)} previously
        correct decisions.
      </p>
      <div className="line">
        <h3>Post-calibration errors</h3>
        <select
          aria-label="Reserve reversal"
          value={count}
          onChange={(e) => setCount(+e.target.value as typeof count)}
        >
          <option value="0">No change</option>
          <option value="1">Reverse one</option>
          <option value="2">Reverse both</option>
        </select>
      </div>
      <Table
        rows={[
          [
            "Frozen",
            count === 0
              ? out.local
              : count === 1
                ? out.bad_reserve_1
                : out.bad_reserve_2,
          ],
          ["Monitored", out[`guard_${count}` as const]],
          ["Balanced + review recheck", out[`recheck_${count}` as const]],
        ]}
      />
      <p>
        Review recheck only revisits deferrals with two spare reads and can
        never add support. Every fourth outcome reaches the monitor four cases
        later. Alarms suspend support and review separately. Loss counts wrong
        support at 40 units, false review at 8, delay at 2 and each reserve read
        at 0.10. Collection and audit labor are excluded. No payment is
        executed.
      </p>
    </section>
  );
}
