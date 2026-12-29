import { ContextDetail } from "./ContextStudy";
import { useState } from "react";
import {
  ChevronRight,
  GitFork,
  ArrowUpRight,
  History,
  UserRound,
  Monitor,
  Box,
} from "lucide-react";
import { type Case, type Observation, kinds } from "./domain";
const labels: Record<string, string> = {
  frequency: "Frequency",
  transition: "Markov",
  gru: "GRU",
};
function age(s: number) {
  return s < 60
    ? s + "s"
    : s < 3600
      ? Math.floor(s / 60) + "m"
      : (s / 3600).toFixed(1) + "h";
}
export function IdentityGraph({
  view,
  inspect,
  jump,
  replay,
}: {
  view: Case;
  inspect: (e: Observation) => void;
  jump: (id: string) => void;
  replay: boolean;
}) {
  const { facts, links, sequences } = view.graph;
  const [shown, toggle] = useState(Boolean(sequences.length));
  const [choice, select] = useState(facts[0]?.id);
  const fact = facts.find((f) => f.id === choice);
  if (!fact) return null;
  const event = view.events.find((e) => e.id === fact.id)!;
  const history = view.graph.patterns.find((p) => p.id === fact.id);
  const learned = view.graph.inductive[fact.id];
  const step = sequences.find((s) => s.ids.includes(fact.id));
  const related = links.filter((link) => link.current === fact.id);
  return (
    <section className="identity">
      <button
        className="graphTitle"
        aria-expanded={shown}
        onClick={() => toggle(!shown)}
      >
        <GitFork size={17} />
        Identity graph{" "}
        <small>
          {facts.length} signed · {links.length} prior links
        </small>
        <ChevronRight size={15} />
      </button>
      {shown && (
        <div className="graphArea">
          <div className="line">
            <span className="eyebrow">
              {event.service} · {new Date(event.at).toISOString().slice(11, 19)}{" "}
              UTC
            </span>
            {facts.length > 1 && (
              <select
                aria-label="Graph observation"
                value={choice}
                onChange={(e) => select(e.target.value)}
              >
                {facts.map((f) => (
                  <option key={f.id}>{f.id}</option>
                ))}
              </select>
            )}
          </div>
          <div className="networkMap">
            {Object.entries(fact.entities).map(([name, value], i, list) => {
              const link = related.find((l) => l.via === name);
              const Icon =
                name === "principal"
                  ? UserRound
                  : name === "origin"
                    ? Monitor
                    : Box;
              return (
                <div key={name} className="graphRow">
                  <div className="graphRoot">
                    {i === Math.floor((list.length - 1) / 2) && (
                      <button onClick={() => inspect(event)}>
                        <strong>{fact.id}</strong>
                        <small>{kinds[event.kind]}</small>
                      </button>
                    )}
                  </div>
                  <div
                    className={
                      "branch " +
                      (i === 0 ? "first " : "") +
                      (i === list.length - 1 ? "last" : "")
                    }
                  ></div>
                  <div className="entity">
                    <Icon size={16} />
                    <div>
                      <small>{name}</small>
                      <strong>{value}</strong>
                    </div>
                  </div>
                  <div className={link ? "dashed" : "noLink"}></div>
                  {link ? (
                    <button
                      className="earlier"
                      title={link.relation}
                      onClick={() => jump(link.case)}
                    >
                      <div>
                        <strong>{link.prior}</strong>
                        <small>{age(link.seconds)} earlier</small>
                      </div>
                      <ArrowUpRight size={14} />
                    </button>
                  ) : (
                    <small>No prior link</small>
                  )}
                </div>
              );
            })}
          </div>
          {related
            .filter((l) => l.relation.startsWith("different"))
            .map((l) => (
              <p className="graphHint" key={l.via}>
                <History size={15} />
                Different principals used this {l.via}. Review {l.prior} before
                linking their activity.
              </p>
            ))}
          {view.graph.context?.[fact.id] && (
            <ContextDetail record={view.graph.context[fact.id]} />
          )}
          {history && (
            <details className="historyPath">
              <summary>
                Prior denials at this origin · {history.prior_denials.length}{" "}
                records
              </summary>
              <p>
                Up to five signed denials from distinct transactions in the
                preceding five minutes. An allowance can follow legitimate
                retries or shared device use.
              </p>
              {history.prior_denials.map((d) => (
                <button
                  key={d.case}
                  className="line"
                  onClick={() => jump(d.case)}
                >
                  <code>{d.id}</code>
                  <span>
                    {d.same_principal
                      ? "Same principal"
                      : "Different principal"}
                  </span>
                  <small>{age(d.seconds)} earlier</small>
                  <ArrowUpRight size={14} />
                </button>
              ))}
            </details>
          )}
          {learned && (
            <div className="originStudy">
              <h3>
                Temporal graph <small>Research only</small>
              </h3>
              {learned.context === "no context" ? (
                <p>
                  Abstained. Both endpoints are new and there is no earlier
                  group history.
                </p>
              ) : (
                <>
                  <p>
                    {learned.context === "known origin"
                      ? "First sign-in for this account. Only the origin has history."
                      : learned.context === "cohort"
                        ? "New account and origin. Earlier activity in the signed origin group provides context."
                        : "The account has earlier sign-ins in this snapshot."}
                  </p>
                  <div className="contextScores">
                    <span>
                      Frozen <b>{learned.frozen?.toFixed(3)}</b>
                    </span>
                    <span>
                      Adaptive <b>{learned.adaptive?.toFixed(3)}</b>
                    </span>
                    <small>Surprise · nats</small>
                  </div>
                  <p>
                    Updates use completed blocks of 512 or more observations.
                    The current block cannot train its own predictions.
                  </p>
                </>
              )}
            </div>
          )}
          {step && (
            <div className="seq">
              <h3>
                Sign-in sequence <small>Shadow</small>
              </h3>
              <p>
                {step.cold
                  ? "First observation"
                  : step.gap + " since prior sign-in"}{" "}
                ·{" "}
                {step.cold
                  ? "No baseline"
                  : step.novel
                    ? "New origin"
                    : "Known origin"}{" "}
                ·{" "}
                {step.shared
                  ? "Previously shared"
                  : "No earlier sharing observed"}
              </p>
              {Object.keys(step.scores).length ? (
                <div className="seqGrid">
                  {Object.entries(labels).map(([k, label]) => (
                    <div key={k}>
                      <small>{label}</small>
                      <strong>{step.scores[k].surprise.toFixed(2)}</strong>
                      <small>
                        {step.scores[k].tail ? "Above cutoff" : "Within cutoff"}
                      </small>
                    </div>
                  ))}
                </div>
              ) : (
                <small>
                  Sequence weights unavailable. Only history is shown.
                </small>
              )}
              <p>
                Higher scores mean a less expected observation. Scores measure
                surprise in nats. They cannot establish compromise.
              </p>
              {step.simultaneous > 1 && (
                <small>
                  Grouped {step.simultaneous} simultaneous authorizations.
                </small>
              )}
            </div>
          )}
          <p className="caption">
            {replay
              ? "Replay uses only visible case records. Earlier cases are excluded."
              : "Solid lines show signed fields. Dashed links point to the most recent matching observation within 24 hours at this service. Shared values are leads only."}
          </p>
        </div>
      )}
    </section>
  );
}
