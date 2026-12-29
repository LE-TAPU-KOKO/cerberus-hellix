import { useState } from "react";
import { Download, ClipboardCheck } from "lucide-react";
import { download } from "./domain";
import signed from "../../docs/limited-signed.json";
import transfer from "../../docs/limited-public.json";
import local from "../../docs/limited-followup.json";

const sites = {
  cic: "CICIDS2017",
  zeek: "IoT-23",
  ctu: "CTU-13",
  hikari: "HIKARI-2021",
  bccc: "BCCC Cloud 2024",
};
const networks = {
  nfbotiot: "BoT-IoT",
  nftoniot: "ToN-IoT",
  "nf-cse-cic-ids2018": "CSE-CIC-IDS2018",
};
const faults = {
  natural: "Original reports",
  copy: "Copy scores",
  shared: "Shared flips · 20%",
  reverse: "Reverse both",
  disguised: "Copy directions only",
  constant: "Constant scores",
};
const f = (x: number) =>
  x.toLocaleString("en-US", { maximumFractionDigits: 2 });
const rate = (x: number) => f(x * 100) + "%";
function Select<K extends string>({
  label,
  value,
  options,
  change,
}: {
  label: string;
  value: K;
  options: Record<K, string>;
  change: (s: K) => void;
}) {
  return (
    <select
      aria-label={label}
      value={value}
      onChange={(e) => change(e.target.value as K)}
    >
      {Object.keys(options).map((k) => (
        <option key={k} value={k}>
          {options[k as K]}
        </option>
      ))}
    </select>
  );
}

export default function LimitedStudy({ sample }: { sample: () => void }) {
  const [pilot, setPilot] = useState<"16" | "32">("16");
  const [fault, setFault] = useState<"natural" | "copy" | "shared">("natural");
  const [site, setSite] = useState<keyof typeof networks>("nf-cse-cic-ids2018");
  const [risk, setRisk] = useState<keyof typeof faults>("natural");
  const [budget, setBudget] =
    useState<keyof typeof signed.targets.natural.budgets>("64");
  const net = transfer.targets[site][fault];
  const sim = signed.targets[risk];
  const row = sim.budgets[budget];
  return (
    <section className="panel lab coldLab selectLab ctxLab contactLab adaptiveLab limitedLab">
      <div className="line">
        <h2>How far can a few labels go?</h2>
        <button
          className="default"
          onClick={() =>
            download(
              "few-label-study.json",
              JSON.stringify({ signed, transfer, local }, null, 2),
            )
          }
        >
          <Download size={15} />
          Export batch study
        </button>
      </div>
      <div className="ctxBanner">
        <ClipboardCheck size={28} />
        <div>
          <strong>Audit a closed group of alerts</strong>
          <p>
            Inspect two signed reports and the evidence behind a review
            recommendation. This opens a 64-label simulation and replaces the
            current view.
          </p>
        </div>
        <button className="default" onClick={sample}>
          Replay batch audit
        </button>
      </div>
      <div className="line">
        <h3>Local training · 4,096 flows per collection</h3>
        <Select
          label="Pilot labels"
          options={{ "16": "16 pilot labels", "32": "32 pilot labels" }}
          value={pilot}
          change={setPilot}
        />
        <Select
          label="Flow source behavior"
          options={{
            natural: faults.natural,
            copy: faults.copy,
            shared: faults.shared,
          }}
          value={fault}
          change={setFault}
        />
      </div>
      <p>
        Train on {pilot} local examples. Freeze the two predictions, then audit
        up to 32 other cases. Send the remaining group to review only if its
        upper error bound is at most 15% and no warning fires.
      </p>
      <div className="table">
        <table>
          <thead>
            <tr>
              <th>Collection</th>
              <th>Attack share</th>
              <th>Labels used</th>
              <th>Passed / 100</th>
              <th>Reviews</th>
              <th>False reviews</th>
              <th>Deferred</th>
              <th>Over limit / 100</th>
            </tr>
          </thead>
          <tbody>
            {(Object.keys(sites) as (keyof typeof sites)[]).map((k) => {
              const t = local.targets[k],
                a = t.pilots[pilot][fault];
              return (
                <tr key={k}>
                  <th>
                    {sites[k]}
                    {k === "bccc" || k === "hikari" ? " *" : ""}
                  </th>
                  <td>{rate(t.positive / t.size)}</td>
                  <td>{f(+pilot + a.audits)}</td>
                  <td>{f(100 * a.issued)}</td>
                  <td>{f(a.review)}</td>
                  <td>{f(a.wrong)}</td>
                  <td>{f(a.deferred)}</td>
                  <td>{f(100 * a.unsafe)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p>
        * Final holdouts. Counts are means across 100 draws of each collection.
        Passed counts draws that sent any cases to review. Over limit counts
        draws whose issued reviews exceeded 15% errors. A withheld group earns
        no correct decisions. Both predictors use the same pilot labels.
      </p>
      <div className="line">
        <h3>Frozen UNSW models</h3>
        <Select
          label="Transfer collection"
          options={networks}
          value={site}
          change={setSite}
        />
      </div>
      <div className="sourceAudit">
        <div>
          <small>Matching alerts</small>
          <b>{f(net.agreement.reviews)} cases</b>
          <span>Before audit</span>
        </div>
        <div>
          <small>False reviews</small>
          <b>{f(net.agreement.wrong)} cases</b>
          <span>Among matching alerts</span>
        </div>
        <div>
          <small>After 32 audits</small>
          <b>{f(net.budgets["32"].review)} reviews</b>
          <span>Mean per draw</span>
        </div>
        <div>
          <small>Warning rate</small>
          <b>{rate(net.budgets["32"].flagged)}</b>
          <span>Across draws</span>
        </div>
      </div>
      <p>
        These three collections share a flow exporter. The source behavior
        setting above applies here too. With the original signals all three
        groups were withheld.
      </p>
      <div className="line">
        <h3>Signed simulation · 256 cases</h3>
        <Select
          label="Witness behavior"
          options={faults}
          value={risk}
          change={setRisk}
        />
        <Select
          label="Audit allowance"
          value={budget}
          change={setBudget}
          options={{
            "0": "No labels",
            "8": "8 labels",
            "16": "16 labels",
            "32": "32 labels",
            "48": "48 labels",
            "64": "64 labels",
          }}
        />
      </div>
      <div className="sourceAudit">
        <div>
          <small>Matching signed scores</small>
          <b>{sim.similarity.identical} of 256</b>
          <span>
            {sim.similarity.flag
              ? "Possible copying"
              : sim.similarity.indistinguishable
                ? "No observable diversity"
                : sim.similarity.direction_flag
                  ? "Identical directions"
                  : "No score alarm"}
          </span>
        </div>
        <div>
          <small>Any warning</small>
          <b>{rate(row.flagged)}</b>
          <span>{rate(row.linked)} linked errors in background</span>
        </div>
        <div>
          <small>Draws with reviews</small>
          <b>{rate(row.issued)}</b>
          <span>{f(row.review)} reviews per draw</span>
        </div>
        <div>
          <small>False reviews per draw</small>
          <b>{f(row.wrong)}</b>
          <span>{f(row.deferred)} deferred</span>
        </div>
      </div>
      <p>
        {+budget >= 48
          ? "Sixteen labels check background errors. The rest audit candidate reviews."
          : "This budget targets candidate reviews only."}{" "}
        Identical directions across varied cases trigger an exploratory warning
        added after the study. The study resamples signed scores. A shared
        mistake can come from hard cases, copying or a shared upstream system.
        Independent sources cannot be proven from these tests. No payment is
        authorized.
      </p>
    </section>
  );
}
