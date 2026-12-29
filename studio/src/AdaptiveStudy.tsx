import { useState } from "react";
import { ShieldCheck, Download } from "lucide-react";
import { download } from "./domain";
import trials from "../../docs/adaptive-signed.json";
import external from "../../docs/adaptive-public.json";

const scenarios = {
  accurate: "Accurate sources",
  one: "One misleading",
  two: "Two misleading",
  switch: "Two switch halfway",
  conceal: "Conceal conflicts",
  all: "All misleading",
  bad_audit: "Sources and auditors mislead",
};
const environments = {
  holdout: "Website Phishing · holdout",
  web: "Phishing Websites",
  phi: "PhiUSIIL",
  spam: "HITspam",
  birds: "Bluebirds",
};
const names = {
  majority: "0.16 · Two conflicts",
  unanimous: "0.16 · Unanimous",
  defer: "Always defer",
  cold: "No feedback",
  sparse: "Audit every fourth",
  dense: "Audit every case",
  joint: "Joint patterns · trial",
  expensive: "Costly reads",
  urgent: "Costly delay",
};
const keys = Object.keys(names) as (keyof typeof names)[];
const n = (x: number) => x.toLocaleString("en-US");
function Comparison({
  data,
  total,
  price,
  sparse,
  dense,
}: {
  data: typeof trials.one.all;
  total: number;
  price: number;
  sparse: number;
  dense: number;
}) {
  return (
    <div className="table">
      <table>
        <thead>
          <tr>
            <th>Policy</th>
            <th>Correct</th>
            <th>Wrong support</th>
            <th>False review</th>
            <th>Deferred</th>
            <th>Coverage</th>
            <th>Reads</th>
            <th>Cost / case</th>
          </tr>
        </thead>
        <tbody>
          {keys.map((k) => {
            const r = data[k];
            const audits =
              k === "dense"
                ? dense
                : ["sparse", "joint", "expensive", "urgent"].includes(k)
                  ? sparse
                  : 0;
            return (
              <tr className={k === "sparse" ? "focusPolicy" : ""} key={k}>
                <th>{names[k]}</th>
                <td>{n(r.correct)}</td>
                <td>{n(r.wrong_support)}</td>
                <td>{n(r.false_review)}</td>
                <td>{n(r.undecided)}</td>
                <td>{((100 * (total - r.undecided)) / total).toFixed(1)}%</td>
                <td>{n(r.reads)}</td>
                <td>{((r.loss + audits * price) / total).toFixed(3)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
export default function AdaptiveStudy({ sample }: { sample: () => void }) {
  const [price, setPrice] = useState(0);
  const [fault, test] = useState<keyof typeof scenarios>("two");
  const [slice, setSlice] = useState<"all" | "second">("all");
  const [env, pick] = useState<keyof typeof environments>("holdout");
  const [shift, select] = useState<"natural" | "switch">("natural");
  const r = trials[fault][slice],
    d = external[env];
  return (
    <section className="panel lab coldLab selectLab ctxLab contactLab adaptiveLab">
      <div className="line">
        <h2>When can we trust a verifier?</h2>
        <button
          className="default"
          onClick={() =>
            download(
              "adaptive-study.json",
              JSON.stringify({ trials, external, auditPrice: price }, null, 2),
            )
          }
        >
          <Download size={15} />
          Export trust study
        </button>
      </div>
      <div className="ctxBanner">
        <ShieldCheck size={28} />
        <div>
          <strong>Price the next evidence check</strong>
          <p>
            Open a payment with 48 prior audits. Verify it, then switch to
            costly reads and compare the decision. This replaces the current
            view.
          </p>
        </div>
        <button className="default" onClick={sample}>
          Replay adaptive trust
        </button>
      </div>
      <div className="line">
        <label className="auditPrice">
          Cost per completed audit{" "}
          <input
            type="range"
            min={0}
            max={16}
            step={0.1}
            value={price}
            onChange={(e) => setPrice(Number(e.target.value))}
          />
          <output>{price.toFixed(1)} units</output>
        </label>
      </div>
      <div className="line">
        <h3>Signed payment simulation</h3>
        <select
          aria-label="Source integrity"
          value={fault}
          onChange={(e) => test(e.target.value as typeof fault)}
        >
          {Object.entries(scenarios).map(([k, v]) => (
            <option value={k} key={k}>
              {v}
            </option>
          ))}
        </select>
        <select
          aria-label="Trial interval"
          value={slice}
          onChange={(e) => setSlice(e.target.value as typeof slice)}
        >
          <option value="all">All 256 cases</option>
          <option value="second">Final 128 cases</option>
        </select>
      </div>
      <p>
        With every fourth case audited, the verifier made {r.sparse.correct}{" "}
        correct decisions, {r.sparse.false_review + r.sparse.wrong_support}{" "}
        mistakes and deferred {r.sparse.undecided} cases.{" "}
        {r.sparse.undecided === (slice === "all" ? 256 : 128)
          ? "It resolved no cases in this selection."
          : ""}{" "}
        Feedback arrives four cases later.
      </p>
      <Comparison
        data={r}
        price={price}
        sparse={slice === "all" ? 63 : 32}
        dense={slice === "all" ? 252 : 128}
        total={slice === "all" ? 256 : 128}
      />
      <p>
        Wrong support costs 40 units, false review 8 and deferral 2. The three
        reads cost 0.03, 0.05 and 0.08. The final two rows change prices and use
        sparse audits. Costly reads cost 0.90, 1 and 1.20. Costly delay raises
        deferral to 5. The slider prices delivered audits in both tables without
        changing the decisions.
      </p>
      <div className="line">
        <h3>External evidence</h3>
        <select
          aria-label="Evidence environment"
          value={env}
          onChange={(e) => pick(e.target.value as typeof env)}
        >
          {Object.entries(environments).map(([k, v]) => (
            <option value={k} key={k}>
              {v}
            </option>
          ))}
        </select>
        <select
          aria-label="Signal intervention"
          value={shift}
          onChange={(e) => select(e.target.value as typeof shift)}
        >
          <option value="natural">Original reports</option>
          <option value="switch">Flip two halfway</option>
        </select>
      </div>
      <p>
        {n(d.n)} cases · {n(d.sparse_audits)} sparse audits ·{" "}
        {n(d.dense_audits)} dense audits.{" "}
        {env === "birds" || env === "spam"
          ? "These are human annotation tasks."
          : "Three correlated website indicators stand in for reports."}{" "}
        These replays measure evidence fusion. The order and feedback delay are
        simulated.
      </p>
      <Comparison
        data={d[shift]}
        price={price}
        sparse={d.sparse_audits}
        dense={d.dense_audits}
        total={d.n}
      />
      <p>
        The joint policy learns repeated answer combinations. It was added after
        the first four studies. Website Phishing was reserved for a separate
        check. No external dataset here validates the complete signed payment
        system.
      </p>
    </section>
  );
}
