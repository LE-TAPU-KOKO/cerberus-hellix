import { ContactDetail } from "./ContactStudy";
import { SelectDetail } from "./SelectStudy";
import { useState } from "react";
import { ShieldCheck, Download } from "lucide-react";
import { download, type ContextRecord } from "./domain";
import study from "../../docs/context-results.json";
import stress from "../../docs/signed-stress.json";
import transfer from "../../docs/context-transfer.json";

const num = (n: number | null) =>
  n === null ? "—" : n.toLocaleString(undefined, { maximumFractionDigits: 1 });
const pct = (n: number | null) =>
  n === null ? "—" : (n * 100).toFixed(2) + "%";
const sites = {
  database: [
    "Database",
    "Database logins provide role and source IP. The publisher supplies no enrollment or account creation records.",
  ],
  login: [
    "Synthetic login",
    "Simulated sessions without account IDs. We withheld account history for everyone. Fingerprint match and account age are dataset fields.",
  ],
  iam: [
    "Cloud IAM",
    "Production IAM telemetry, success events only. The archive has no incident labels. The table measures coverage and workload.",
  ],
  commerce: [
    "Purchases",
    "Separate fraud task using signup time and device ID at purchase. Every account has one row. Results cannot establish login security.",
  ],
};
type Metric = {
  n: number;
  scored: number;
  marked: number | null;
  tp: number | null;
  recall: number | null;
  precision: number | null;
  flags: number;
  background_per_100k: number | null;
  ap: number | null;
  recall95: number[] | null;
};
const labels: Record<string, string> = {
  graph: "Frozen graph",
  frequency: "Group and hour",
  sharing: "Peer sharing",
  identity: "Identity only",
  device: "Device or peer",
  context: "Joint context",
  hybrid: "Context + graph",
  learned: "Office model",
  pooled: "Pooled model",
};
function Results({ models }: { models: Record<string, Metric> }) {
  return (
    <div className="table">
      <table>
        <thead>
          <tr>
            {[
              "Method",
              "Scored",
              "Found / marked",
              "Recall",
              "95% interval",
              "Precision",
              "Flags",
              "Background / 100k",
              "Avg. precision",
            ].map((k) => (
              <th key={k}>{k}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {Object.entries(models).map(([key, m]) => (
            <tr key={key}>
              <th>{labels[key]}</th>
              <td>{num(m.scored)}</td>
              <td>
                {m.marked === null ? "—" : num(m.tp) + " / " + num(m.marked)}
              </td>
              <td>{pct(m.recall)}</td>
              <td>{m.recall95 ? m.recall95.map(pct).join(" – ") : "—"}</td>
              <td>{pct(m.precision)}</td>
              <td>{num(m.flags)}</td>
              <td>{num(m.background_per_100k)}</td>
              <td>{m.ap?.toFixed(4) ?? "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
const shifts = {
  branch: "Branch office",
  mobile: "Mobile workforce",
  enrolled: "Enrolled device",
  remote: "Remote work",
  shared: "Shared workstations",
  initial: "Enrolled device · initial test",
};
export function ContextStudy({ sample }: { sample: () => void }) {
  const [site, choose] = useState<keyof typeof sites>("database");
  const [all, setAll] = useState(false);
  const [shift, switchShift] = useState<keyof typeof shifts>("branch");
  const report = study[site].slices;
  const scope = !all && "first" in report ? report.first : report.all;
  const current = scope.models.hybrid;
  const sim =
    shift === "initial"
      ? stress.synthetic.enrolled.first
      : shift === "remote" || shift === "shared"
        ? stress.synthetic[shift].first
        : transfer.synthetic[shift];
  return (
    <section className="panel lab coldLab ctxLab">
      <div className="line">
        <h2>Identity and device context</h2>
        <button
          className="default"
          onClick={() =>
            download(
              "context-study.json",
              JSON.stringify({ study, stress, transfer }, null, 2),
            )
          }
        >
          <Download size={15} />
          Export results
        </button>
      </div>
      <div className="ctxBanner">
        <ShieldCheck size={24} />
        <div>
          <strong>Inspect a signed first login</strong>
          <p>
            Three collectors cover the request, account and device. Compare a
            device mismatch with a stale assertion. Replaces the current view.
          </p>
        </div>
        <button onClick={sample} className="default">
          Replay signed login
        </button>
      </div>
      <div className="line">
        <h3>External datasets</h3>
        <select
          aria-label="Context history"
          disabled={site === "login"}
          value={all || site === "login" ? "all" : "first"}
          onChange={(e) => setAll(e.target.value === "all")}
        >
          <option value="first">First observations</option>
          <option value="all">All observations</option>
        </select>
      </div>
      <div className="modes">
        {(Object.keys(sites) as (keyof typeof sites)[]).map((k) => (
          <button
            className="default"
            aria-pressed={site === k}
            key={k}
            onClick={() => choose(k)}
          >
            {sites[k][0]}
          </button>
        ))}
      </div>
      <p>{sites[site][1]} All external fields are unverified proxies.</p>
      <div className="seqGrid cohort">
        {[
          ["Observations", current.n],
          ["Known account age", scope.age],
          ["Peer available", scope.peer],
        ].map(([k, v]) => (
          <div key={k}>
            <small>{k}</small>
            <strong>{num(Number(v))}</strong>
          </div>
        ))}
      </div>
      <Results models={scope.models} />
      <p>
        Recall includes abstentions. Intervals are descriptive 95% Wilson
        intervals for recall. Average precision covers scored rows only. A dash
        means a metric is unavailable. No candidate qualified for deployment.
      </p>
      <hr />
      <div className="line">
        <h3>Signed simulations</h3>
        <select
          aria-label="Signed scenario"
          value={shift}
          onChange={(e) => switchShift(e.target.value as keyof typeof shifts)}
        >
          {Object.entries(shifts).map(([k, v]) => (
            <option value={k} key={k}>
              {v}
            </option>
          ))}
        </select>
      </div>
      <p>
        Each scenario has 2,000 simulated first logins. The office model learned
        from a single setting. The follow-up model pooled three settings and
        excluded sharing and graph features. Stale and missing claims count
        against recall.
      </p>
      <Results models={sim} />
      <p>
        {shift === "initial" || shift === "enrolled"
          ? "Negative control. Ordinary and marked activity have the same observable context."
          : "The simulated populations share a generator. These comparisons test sensitivity to changes in the workplace."}
      </p>
    </section>
  );
}

function yes(value?: boolean | null) {
  return value == null ? "Unknown" : value ? "Yes" : "No";
}
export function ContextDetail({ record: r }: { record: ContextRecord }) {
  const score = r.transfer && (
    <div className="transferScore">
      <b>Domain transfer · shadow only</b>
      <p>
        Score {r.transfer.score.toFixed(3)} · cutoff{" "}
        {r.transfer.cutoff.toFixed(3)} ·{" "}
        {r.transfer.flag ? "above" : "below or at"} cutoff. With device data
        hidden and clock shifted, the score is {r.transfer.alternate.toFixed(3)}
        . These scores are uncalibrated.
      </p>
    </div>
  );
  const contact = r.contact && <ContactDetail record={r.contact} />;
  if (r.directory === "missing" && r.device === "missing")
    return (
      <>
        {contact}
        {score}
      </>
    );
  return (
    <section className="originStudy signedContext">
      <div className="line">
        <h3>Login context</h3>
        <small>
          {r.state === "verified"
            ? "Three signatures verified"
            : "Score withheld"}
        </small>
      </div>
      {contact}
      {score}
      {r.state !== "verified" ? (
        <p>
          Directory · {r.directory} / Device · {r.device}.{" "}
          {r.state === "incomplete"
            ? "Both claims must be current and valid."
            : r.state}
        </p>
      ) : (
        <>
          <p>
            {r.first ? "First observed login" : "Returning account"} ·{" "}
            {r.points} points ·{" "}
            {r.review ? "Review suggested" : "Below review threshold"}
          </p>
          <div className="ctxFacts">
            <div>
              <b>Directory</b>
              <span>{r.directory_issuer}</span>
              <span>
                {Math.floor(r.age_seconds! / 3600)} hours old · {r.factor}{" "}
                factor
              </span>
              <span>Privileged · {yes(r.privileged)}</span>
            </div>
            <div>
              <b>Device</b>
              <span>{r.device_issuer}</span>
              <span>Binding · {r.binding}</span>
              <span>
                Managed · {yes(r.managed)} / Compliant · {yes(r.compliant)}
              </span>
            </div>
          </div>
          {Object.entries(r.reasons ?? {}).map(([name, points]) => (
            <div className="line" key={name}>
              <span>{name}</span>
              <code>+{points}</code>
            </div>
          ))}
          <p>
            {r.others} other accounts on this origin with verified context.{" "}
            {r.graph_flag == null
              ? "No eligible graph score."
              : r.graph_flag
                ? "Graph cutoff exceeded."
                : "Graph below cutoff."}{" "}
            Review begins at 3 points. This research score has no effect on the
            case verdict.
          </p>
          {r.selective && <SelectDetail data={r.selective} />}
        </>
      )}
    </section>
  );
}
