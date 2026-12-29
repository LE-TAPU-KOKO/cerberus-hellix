import extra from "../../docs/domain-extra.json";
import historyTest from "../../docs/domain-history.json";
import { useState } from "react";
import { Download, ShieldAlert } from "lucide-react";
import { download } from "./domain";
import report from "../../docs/domain-results.json";
import reset from "../../docs/domain-reset.json";
import audit from "../../docs/domain-verification.json";

const count = (value: number) => value.toLocaleString("en-US");
const rate = (v: number | null) =>
  v == null ? "—" : (v * 100).toFixed(2) + "%";
const sources = {
  risk: "Identity Risk",
  ato: "ATO Risk Scoring",
  intrux: "IntruX",
};
const methods = {
  rarity: "Place rarity",
  erm: "Balanced ERM",
  dro: "Group DRO",
  paired: "Paired views",
  joint: "Joint model",
};
const models = Object.keys(methods) as (keyof typeof methods)[];
const checks = {
  prior: "No check",
  fixed: "Fixed quality",
  guarded: "Audit gate",
};
const treatments = {
  clock: "Shift clock by −5 h",
  device: "Hide device",
  both: "Change both",
};
const cohorts = {
  all: "All logins",
  first: "First observed",
  reset: "First after reset",
};
const scenarios = {
  stable: "Stable verifier",
  reversal: "Quality reversal",
  outage: "No replies",
};
const phases = {
  before: "First half",
  after: "Second half",
  lag: "First 50 after midpoint",
};

function Picker<T extends string>({
  title,
  options,
  value,
  onPick,
}: {
  title: string;
  options: Record<T, string>;
  value: T;
  onPick: (key: T) => void;
}) {
  return (
    <select
      aria-label={title}
      value={value}
      onChange={(e) => onPick(e.target.value as T)}
    >
      {(Object.keys(options) as T[]).map((k) => (
        <option key={k} value={k}>
          {options[k]}
        </option>
      ))}
    </select>
  );
}

function Followup() {
  const [source, select] = useState<"soc" | "game">("soc");
  const [slice, scope] = useState<"first" | "all">("first");
  const data = extra[source];
  const row = data.pooled.joint[slice];
  const variant = historyTest.sites[source].specialist;
  const names = { ...methods, rank: "Joint · online rank" };
  return (
    <>
      <div className="line">
        <h3>Two further holdouts</h3>
        <Picker
          title="Additional publication"
          options={{ soc: "SOC · 25 sites", game: "Game administration" }}
          value={source}
          onPick={select}
        />
        <Picker
          title="Additional cohort"
          options={{ first: "First observed", all: "All logins" }}
          value={slice}
          onPick={scope}
        />
      </div>
      <p>
        {source === "soc"
          ? "These 25 simulated sites share one generator. The label identifies membership in an attack chain."
          : "This simulation marks game administrators’ actions. We retained logins only."}{" "}
        {count(row.n)} observations · {count(row.marked)} marked. No method met
        the release criteria at any site. The online rank uses only earlier
        scores within each site and account-history group.
      </p>
      <div className="table">
        <table>
          <thead>
            <tr>
              {[
                "Model",
                "Found",
                "False alerts",
                "Recall",
                "Average precision",
                "Background flagged",
              ].map((x) => (
                <th key={x}>{x}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {(Object.keys(names) as (keyof typeof names)[]).map((k) => {
              const r = data.pooled[k][slice];
              return (
                <tr className={k === "joint" ? "focusPolicy" : ""} key={k}>
                  <th>{names[k]}</th>
                  <td>
                    {r.tp} / {r.marked}
                  </td>
                  <td>{count(r.flags - r.tp)}</td>
                  <td>{rate(r.recall)}</td>
                  <td>{rate(r.ap)}</td>
                  <td>{rate(r.background_per_100k / 100000)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {slice === "first" && (
        <p>
          Exploratory retraining with account history hidden found {variant.tp}{" "}
          of {variant.marked} marked first logins with{" "}
          {variant.flags - variant.tp} false alerts. These outcomes were already
          known when we designed this test.
        </p>
      )}
    </>
  );
}

export function DomainStudy({ sample }: { sample: () => void }) {
  const [site, setSite] = useState<keyof typeof sources>("ato");
  const [scope, setScope] = useState<keyof typeof cohorts>("all");
  const [view, setView] = useState<keyof typeof treatments>("both");
  const [scenario, setScenario] = useState<keyof typeof scenarios>("reversal");
  const [phase, setPhase] = useState<keyof typeof phases>("after");
  const row = (m: keyof typeof methods) =>
    scope === "reset" ? reset.sites[site][m] : report.sites[site][m][scope];
  const joint = row("joint");
  const study = audit[scenario][phase];
  return (
    <section className="panel lab coldLab selectLab ctxLab domainLab">
      <div className="line">
        <h2>How well does detection travel?</h2>
        <button
          className="default"
          onClick={() =>
            download(
              "domain-study.json",
              JSON.stringify(
                { report, reset, audit, extra, historyTest },
                null,
                2,
              ),
            )
          }
        >
          <Download size={15} /> Export results
        </button>
      </div>
      <div className="ctxBanner">
        <ShieldAlert size={24} />
        <div>
          <strong>Release blocked · shadow only</strong>
          <p>
            Three unseen synthetic login datasets. The joint model missed the
            target of 80% recall with at most 1% background alerts across all
            sites. No production site has been validated.
          </p>
        </div>
      </div>
      <div className="line">
        <h3>Frozen model comparison</h3>
        <Picker
          title="Test environment"
          options={sources}
          value={site}
          onPick={setSite}
        />
        <Picker
          title="Transfer cohort"
          options={cohorts}
          value={scope}
          onPick={setScope}
        />
      </div>
      <div className="ctxFacts">
        <div>
          <span>Logins</span>
          <b>{count(joint.n)}</b>
        </div>
        <div>
          <span>Joint model detections</span>
          <b>
            {count(joint.tp)} / {count(joint.marked)}
          </b>
        </div>
        <div>
          <span>Recall</span>
          <b>{rate(joint.recall)}</b>
        </div>
        <div>
          <span>Background flagged</span>
          <b>{rate(joint.background_per_100k / 100000)}</b>
        </div>
      </div>
      <p>
        {scope === "first"
          ? "No marked first observations. Recall cannot be estimated."
          : scope === "reset"
            ? "Exploratory replay. We erased history at the midpoint and scored each account’s first observed second from there."
            : "Each model uses its own cutoff fixed on five development sources. The joint model combines group reweighting and paired training."}
      </p>
      <div className="table">
        <table>
          <thead>
            <tr>
              {[
                "Model",
                "Found",
                "False alerts",
                "Recall",
                "Precision",
                "Average precision",
                "Background flagged",
              ].map((x) => (
                <th key={x}>{x}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {models.map((m) => {
              const r = row(m);
              return (
                <tr key={m} className={m === "joint" ? "focusPolicy" : ""}>
                  <th>{methods[m]}</th>
                  <td>{r.tp}</td>
                  <td>{count(r.flags - r.tp)}</td>
                  <td>{rate(r.recall)}</td>
                  <td>{rate(r.precision)}</td>
                  <td>{rate(r.ap)}</td>
                  <td>{rate(r.background_per_100k / 100000)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <div className="line">
        <h3>Same events, different telemetry</h3>
        <Picker
          title="Measurement intervention"
          options={treatments}
          value={view}
          onPick={setView}
        />
      </div>
      <p>
        Mean absolute change on a 0–1 score scale. A flip means the same event
        crossed the threshold. A stable score can still be wrong.
      </p>
      <div className="coveragePlot">
        {models.map((m) => {
          const v = row(m).changes[view];
          return (
            <div key={m}>
              <span>{methods[m]}</span>
              <div>
                <i style={{ width: rate(v.delta) }} />
              </div>
              <b>
                {v.delta.toFixed(4)} · {count(v.flips)} flips
              </b>
            </div>
          );
        })}
      </div>
      <hr />
      <Followup />
      <hr />
      <div className="line">
        <h3>Verifier reliability</h3>
        <Picker
          title="Reliability scenario"
          options={scenarios}
          value={scenario}
          onPick={setScenario}
        />
        <Picker
          title="Replay period"
          options={phases}
          value={phase}
          onPick={setPhase}
        />
      </div>
      <p>
        {count(study.fixed.n)} simulated first logins · {count(study.requests)}{" "}
        signed checks per verification policy · independent labels delayed by 50
        events.{" "}
        {scenario === "reversal"
          ? "At midpoint, the verifier begins reporting conflicts mostly on ordinary logins."
          : scenario === "stable"
            ? "The response mechanism stays the same throughout."
            : "Every requested check reports unavailable."}
      </p>
      <div className="table">
        <table>
          <thead>
            <tr>
              {[
                "Policy",
                "Replies used",
                "Detected",
                "False alerts",
                "Undecided",
                "Recall",
                "Brier loss",
              ].map((x) => (
                <th key={x}>{x}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {(Object.keys(checks) as (keyof typeof checks)[]).map((k) => {
              const r = study[k];
              return (
                <tr key={k} className={k === "guarded" ? "focusPolicy" : ""}>
                  <th>{checks[k]}</th>
                  <td>{r.applied}</td>
                  <td>
                    {r.tp} / {r.marked}
                  </td>
                  <td>{r.flags - r.tp}</td>
                  <td>{r.undecided}</td>
                  <td>{rate(r.recall)}</td>
                  <td>{r.brier.toFixed(4)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p>
        Recall counts every marked login. Brier loss covers{" "}
        {count(study.guarded.scored)} scored logins. Lower loss indicates better
        probability estimates.
      </p>
      <details>
        <summary>Why replies were used or withheld</summary>
        {Object.entries(study.guarded.states).map(([k, v]) => (
          <div key={k} className="line">
            <span>{k}</span>
            <b>{count(v)}</b>
          </div>
        ))}
      </details>
      <div className="ctxBanner">
        <div>
          <strong>See a signed reply with no audit history</strong>
          <p>
            The replay replaces your current view and leaves case verdicts
            unchanged.
          </p>
        </div>
        <button className="default" onClick={sample}>
          Inspect signed example
        </button>
      </div>
    </section>
  );
}
