import { useState } from "react";
import {
  Fingerprint,
  UsersRound,
  KeyRound,
  Download,
  ArrowRight,
} from "lucide-react";
import { type ContactRecord, download } from "./domain";
import signed from "../../docs/contact-signed.json";
import external from "../../docs/contact-public.json";
import vectors from "../../docs/contact-vectors.json";

const count = (n: number) => n.toLocaleString("en-US");
const pct = (n: number | null) =>
  n == null ? "—" : (n * 100).toFixed(2) + "%";
const sites = {
  managed: "Managed fleet",
  workshop: "Shared workshop",
  interrupted: "Interrupted feeds",
  valid: "Valid grants",
};
const policies = {
  behavior: "0.8 behavior",
  proof: "Proof + appraisal",
  enrollment: "Add enrollment",
  full: "Full relationships",
};
const sources = {
  directory: "Account directory",
  investigator: "ATO Investigator",
  manager: "AI Risk Manager",
  ehr: "Health records",
  pay: "Payment test",
  baf: "Bank applications",
};
const notes = {
  directory:
    "The generator creates new devices and country changes for attacks. Only three first logins had a matching prior inventory record. Device sharing alone produced every false alert.",
  investigator:
    "Both failed and successful logins enter the test. The only usable signal here is earlier account sharing of a device.",
  manager:
    "Only device categories were available. The proxy abstains because two accounts with the same device type need not share a device.",
  ehr: "We compared the role and department on access with an earlier hire profile. The label concerns health-record misuse.",
  pay: "The test interval starts in October. No account was younger than 30 days, so the one-day rule never applied.",
  baf: "No device had three distinct email addresses. The predeclared rule never fired. Only application-level results are available.",
};
type Result = {
  n: number;
  scored: number;
  flags: number;
  marked: number;
  tp: number;
  recall: number | null;
  precision: number | null;
  background_per_100k: number | null;
};
export function Comparison({ rows }: { rows: [string, Result][] }) {
  return (
    <div className="table">
      <table>
        <thead>
          <tr>
            {[
              "Screen",
              "Decided",
              "Hits / marked",
              "False alerts",
              "Recall",
              "Precision",
              "Background flagged",
            ].map((x) => (
              <th key={x}>{x}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map(([name, r], i) => (
            <tr
              key={name}
              className={i === rows.length - 1 ? "focusPolicy" : ""}
            >
              <th>{name}</th>
              <td>
                {count(r.scored)} / {count(r.n)}
              </td>
              <td>
                {count(r.tp)} / {count(r.marked)}
              </td>
              <td>{count(r.flags - r.tp)}</td>
              <td>{pct(r.recall)}</td>
              <td>{pct(r.precision)}</td>
              <td>
                {pct(
                  r.background_per_100k == null
                    ? null
                    : r.background_per_100k / 100000,
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function ContactStudy({ sample }: { sample: () => void }) {
  const [site, choose] = useState<keyof typeof sites>("managed");
  const [source, pick] = useState<keyof typeof sources>("directory");
  const [first, setFirst] = useState(true);
  const study = signed[site].first;
  const r = study.full;
  const key = first ? "first" : "all";
  const data = external[source];
  const comparison: [string, Result][] = [];
  if ("behavior" in data) comparison.push(["0.8 behavior", data.behavior[key]]);
  if (source === "directory")
    comparison.push(
      ["Recent device only¹", external.directory.diagnostic_recent[key]],
      ["Reuse only¹", external.directory.diagnostic_reuse[key]],
    );
  comparison.push([
    "Public proxy",
    "first" in data.proxy ? data.proxy[key] : data.proxy.all,
  ]);
  return (
    <section className="panel lab coldLab selectLab ctxLab contactLab">
      <div className="line">
        <h2>What can we verify at first contact?</h2>
        <button
          className="default"
          onClick={() =>
            download(
              "first-contact.json",
              JSON.stringify({ signed, external, vectors }, null, 2),
            )
          }
        >
          <Download size={15} /> Export evidence study
        </button>
      </div>
      <div className="ctxBanner">
        <Fingerprint size={28} />
        <div>
          <strong>First login · no account history</strong>
          <p>
            Inspect a revoked enrollment, a team allocation or a recent
            recovery. This replaces the current view with five signed examples.
          </p>
        </div>
        <button className="default" onClick={sample}>
          Replay first contact
        </button>
      </div>
      <div className="line">
        <h3>Signed simulations</h3>
        <select
          aria-label="Signed environment"
          value={site}
          onChange={(e) => choose(e.target.value as typeof site)}
        >
          {Object.entries(sites).map(([k, v]) => (
            <option value={k} key={k}>
              {v}
            </option>
          ))}
        </select>
      </div>
      <p>
        All 2,000 accounts in each environment are new. Four independent
        collector signatures and a separate device key protect each record. This
        is a controlled experiment. No environment met both release targets.
      </p>
      <div className="ctxFacts">
        {[
          ["Linked evidence", pct(study.linked / r.n)],
          ["Marked logins found", pct(r.recall)],
          ["Undecided", count(r.undecided)],
          ["Marked but supported", count(r.supported_marks)],
        ].map(([k, v]) => (
          <div key={k}>
            <span>{k}</span>
            <b>{v}</b>
          </div>
        ))}
      </div>
      <Comparison
        rows={(Object.keys(policies) as (keyof typeof policies)[]).map((k) => [
          policies[k],
          study[k],
        ])}
      />
      <p>
        The two partial checks only flag negative evidence. Recall includes
        undecided logins. “Supported” means the device and grant align. The
        person operating the device can still be unauthorized.
      </p>
      <div className="ctxBanner">
        <div>
          <strong>How much can these signals distinguish?</strong>
          <p>
            {study.oracle.mixed_marks} of {r.marked} marked logins share the
            same evidence pattern with ordinary users. Even with the answers
            available, the best expected recall for these {study.oracle.cells}{" "}
            patterns at 1% background alerts is{" "}
            {pct(study.oracle.optimistic_recall)}. This is an in-sample upper
            bound for this particular summary of the evidence.
          </p>
        </div>
      </div>
      <div className="coveragePlot">
        {(
          [
            ["Review", r.flags],
            ["Supported", r.n - r.flags - r.undecided],
            ["Undecided", r.undecided],
          ] as const
        ).map(([name, n]) => (
          <div key={name}>
            <span>{name}</span>
            <div>
              <i style={{ width: pct(n / r.n) }} />
            </div>
            <b>
              {count(n)} · {pct(n / r.n)}
            </b>
          </div>
        ))}
      </div>
      <details>
        <summary>Decision reasons</summary>
        {Object.entries(r.reasons).map(([reason, n]) => (
          <div className="line" key={reason}>
            <span>{reason}</span>
            <b>{count(n)}</b>
          </div>
        ))}
      </details>
      <hr />
      <div className="line">
        <h3>External data · unsigned</h3>
        <select
          aria-label="First contact publication"
          value={source}
          onChange={(e) => pick(e.target.value as typeof source)}
        >
          {Object.entries(sources).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
        {source !== "baf" && (
          <select
            aria-label="First contact population"
            value={key}
            onChange={(e) => setFirst(e.target.value === "first")}
          >
            <option value="first">First observed</option>
            <option value="all">All records</option>
          </select>
        )}
      </div>
      <p>
        Six synthetic publications lack signed provenance. Native verification
        coverage is zero. These proxy tests have different targets.{" "}
        {notes[source]}
      </p>
      <Comparison rows={comparison} />
      {source === "directory" && (
        <p>
          ¹ Exploratory breakdown after scoring. Missing inventory is undecided
          for the recent-device test. The combined proxy can still use earlier
          device sharing.
        </p>
      )}
      <hr />
      <h3>WebAuthn fixture checks</h3>
      <p>
        Each published sample was checked against its supplied client hash and a
        changed hash. These checks cannot establish manufacturer trust or a live
        user’s identity.
      </p>
      <div className="ctxFacts">
        {Object.entries(vectors).map(([k, v]) => (
          <div key={k}>
            <b>{k}</b>
            <span>{v.verified ? "Original verified" : "Unavailable"}</span>
            <span>
              {"altered_hash_rejected" in v && v.altered_hash_rejected
                ? "Changed hash rejected"
                : "No result"}
            </span>
          </div>
        ))}
      </div>
    </section>
  );
}

export function ContactDetail({ record: r }: { record: ContactRecord }) {
  return (
    <section className="contactDetail">
      <div className="line">
        <h3>First contact</h3>
        <b>{r.decision}</b>
      </div>
      <p>
        {r.first ? "First observed login" : "Returning account"} · {r.reason}
      </p>
      <div className="ctxFacts">
        <div>
          <Fingerprint size={18} />
          <b>Provenance</b>
          <span>
            {r.proof ? "Key possession verified" : "No verified proof"} ·{" "}
            {r.appraisal ?? "unknown"}
          </span>
        </div>
        <div>
          <KeyRound size={18} />
          <b>Enrollment</b>
          <span>{r.binding ?? "Unknown"}</span>
        </div>
        <div>
          <UsersRound size={18} />
          <b>Relationship</b>
          <span>{r.relationship ?? "Unknown"}</span>
        </div>
      </div>
      {r.path && r.path.length > 0 && (
        <div className="grantPath">
          {r.path.map((id, i) => (
            <span key={i}>
              {i > 0 && <ArrowRight size={14} />}
              {id}
            </span>
          ))}
        </div>
      )}
      {r.timeline?.map(({ action, at }) => (
        <div className="line" key={at}>
          <b>{action}</b>
          <small>
            {new Date(at).toISOString().slice(0, 19).replace("T", " ")} UTC
          </small>
        </div>
      ))}
      {r.checks && (
        <details>
          <summary>Signed claims</summary>
          {Object.entries(r.checks).map(([k, v]) => (
            <div className="line" key={k}>
              <span>{k}</span>
              <b>{v}</b>
            </div>
          ))}
        </details>
      )}
      <p>Research only. This result cannot change the case verdict.</p>
    </section>
  );
}
