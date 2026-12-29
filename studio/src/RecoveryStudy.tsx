import { useState } from "react";
import { Download, SearchCheck } from "lucide-react";
import { download } from "./domain";
import signed from "../../docs/recovery-signed.json";
import external from "../../docs/recovery-public.json";

const policies = {
  prior: "0.15 archive",
  adaptive0: "Archive only · 0",
  adaptive1: "Up to 1 read",
  adaptive2: "Up to 2 reads",
  adaptive3: "Up to 3 reads",
  strict_adaptive: "Unanimous · up to 3",
  fixed: "Always read 3",
};
const stress = {
  one_false: "One misleading",
  two_false: "Two misleading",
  all_false: "All misleading",
  one_missing: "One unavailable report",
  one_absent: "Missing dispatch entry",
};
const methods = {
  amount: "Amount alone",
  single: "One invoice",
  gated: "Check ambiguous amounts",
  always: "Always check register",
};
const n = (v: number) => v.toLocaleString("en-US");
export default function RecoveryStudy({ sample }: { sample: () => void }) {
  const [city, pick] = useState<"urbana" | "baton-rouge">("baton-rouge");
  const [scope, filter] = useState<"all" | "first" | "loss">("all");
  const [test, stressTest] = useState<keyof typeof stress>("two_false");
  const data = external[city][scope],
    f = external.filings;
  function row(k: keyof typeof signed, label: string) {
    const x = signed[k];
    return (
      <tr key={k} className={k === "adaptive3" ? "focusPolicy" : ""}>
        <th>{label}</th>
        <td>{x.correct}</td>
        <td>{x.wrong_support}</td>
        <td>{x.false_review}</td>
        <td>{x.undecided}</td>
        <td>{x.reads}</td>
      </tr>
    );
  }
  return (
    <section className="panel lab coldLab selectLab ctxLab contactLab recoveryLab">
      <div className="line">
        <h2>What went missing?</h2>
        <button
          className="default"
          onClick={() =>
            download(
              "recovery-study.json",
              JSON.stringify({ signed, external }, null, 2),
            )
          }
        >
          <Download size={15} /> Export recovery study
        </button>
      </div>
      <div className="ctxBanner">
        <SearchCheck size={28} />
        <div>
          <strong>
            Find a payment missing from both the delivery and the archive
          </strong>
          <p>
            Open nine simulated cases. Verify the missing reports on the first
            payment, then select the lead marked “outside both records” to
            recover a signed copy. This replaces the current view.
          </p>
        </div>
        <button className="default" onClick={sample}>
          Replay recovery
        </button>
      </div>
      <div className="line">
        <h3>What does another read buy?</h3>
        <select
          value={test}
          aria-label="Independent source behavior"
          onChange={(e) => stressTest(e.target.value as typeof test)}
        >
          {Object.entries(stress).map(([k, v]) => (
            <option value={k} key={k}>
              {v}
            </option>
          ))}
        </select>
      </div>
      <p>
        256 simulated conditions per row. Independent sources report accurately
        in the first seven rows. The final two rows apply the selected failure.
        A review asks an investigator to check a shared controller.
      </p>
      <div className="table">
        <table>
          <thead>
            <tr>
              <th>Policy</th>
              <th>Correct</th>
              <th>Wrong support</th>
              <th>False review</th>
              <th>Deferred</th>
              <th>Reads</th>
            </tr>
          </thead>
          <tbody>
            {(Object.keys(policies) as (keyof typeof policies)[]).map((k) =>
              row(k, policies[k]),
            )}
            {row(test, stress[test] + " · 2 votes")}
            {row(`strict_${test}`, stress[test] + " · 3 votes")}
          </tbody>
        </table>
      </div>
      <p>
        All policies in 0.16 require three matching clear reports and earlier
        evidence checks for support. Requiring three conflicts for review can
        leave every case undecided when sources disagree.
      </p>
      <div className="line">
        <h3>Can we reconstruct the invoice?</h3>
        <select
          aria-label="Municipality"
          value={city}
          onChange={(e) => pick(e.target.value as typeof city)}
        >
          <option value="baton-rouge">Baton Rouge</option>
          <option value="urbana">Urbana</option>
        </select>
        <select
          aria-label="Invoice pool"
          value={scope}
          onChange={(e) => filter(e.target.value as typeof scope)}
        >
          <option value="all">All payments</option>
          <option value="first">First per vendor</option>
          <option value="loss">Remove a true invoice</option>
        </select>
      </div>
      <p>
        {n(data.amount.n)} payments from public registers with simulated bank
        descriptions and dates. Each register lookup costs one modeled read.
        Exact matches require the vendor and every invoice ID.
      </p>
      <div className="table">
        <table>
          <thead>
            <tr>
              <th>Lookup</th>
              <th>Correct</th>
              <th>Wrong</th>
              <th>Deferred</th>
              <th>Reads</th>
            </tr>
          </thead>
          <tbody>
            {(Object.keys(methods) as (keyof typeof methods)[]).map((k) => (
              <tr key={k}>
                <th>{methods[k]}</th>
                <td>{n(data[k].correct)}</td>
                <td>{n(data[k].wrong)}</td>
                <td>{n(data[k].deferred)}</td>
                <td>{n(data[k].reads)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p>
        {scope === "loss"
          ? "The true answer is impossible here. Every unique alternative is wrong."
          : "A unique sum can be misleading when an invoice is absent. Try removing a true invoice."}
      </p>
      <h3>Independent US committee filings · 2022 cycle</h3>
      <p>
        Among {n(f.matched)} mutually unique pairs, the archive restored{" "}
        {n(f.recovered)} of {n(f.withheld)} deliberately hidden outgoing
        filings. Another {n(f.no_outgoing)} incoming filings already lacked a
        counterpart under this rule. Their cause is unknown. These studies
        measure reconciliation only.
      </p>
    </section>
  );
}
