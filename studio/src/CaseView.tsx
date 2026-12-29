import { IntentDetail } from "./IntentDetail";
import { IdentityGraph } from "./IdentityGraph";
import { Related } from "./Services";
import { Review } from "./Review";
import { useState, useEffect } from "react";
import {
  ChevronRight,
  Download,
  RotateCcw,
  ArrowRight,
  Server,
  Globe,
  ScanLine,
  Database,
  ShieldCheck,
  FileCheck,
  ArrowUpRight,
  ArrowDownLeft,
  Layers,
  ScrollText,
  Check,
  EyeOff,
  Clock3,
} from "lucide-react";
import {
  type Observation,
  type Case,
  type Report,
  tones,
  time,
  kinds,
  send,
  download,
} from "./domain";

const icons: Record<string, typeof Globe> = {
  request: ArrowUpRight,
  response: ArrowDownLeft,
  alert: ScanLine,
  action: Server,
  effect: Database,
  deny: ShieldCheck,
  allow: ShieldCheck,
  block: ShieldCheck,
  clear: FileCheck,
};
export function Status({ text }: { text: string }) {
  return (
    <span className={"status " + tones[text]}>
      <i />
      {text}
    </span>
  );
}
export function EvidenceRow({
  event,
  inspect,
  cited = false,
}: {
  event: Observation;
  inspect: (e: Observation) => void;
  cited?: boolean;
}) {
  const Icon = icons[event.kind] || Globe;
  return (
    <button className="record" onClick={() => inspect(event)}>
      <time>{time(event.at)}</time>
      <span className="rowKind">
        <Icon size={16} />
        {kinds[event.kind]}
      </span>
      <span className="detail">{event.detail}</span>
      <code className={cited ? "cite" : ""}>{event.id}</code>
      <ChevronRight size={14} />
    </button>
  );
}

function Path({
  events,
  proof,
  inspect,
}: {
  events: Observation[];
  proof: string[];
  inspect: (e: Observation) => void;
}) {
  return (
    <div className="map">
      <div className="nodes" style={{ minWidth: events.length * 113 }}>
        {events.map((e, i) => {
          const Icon = icons[e.kind] || Globe;
          return (
            <button
              className={"node " + (proof.includes(e.id) ? "proof" : "")}
              key={e.id}
              onClick={() => inspect(e)}
              title={e.detail}
            >
              {i > 0 && (
                <span className="wire">
                  <ChevronRight size={13} />
                </span>
              )}
              <span className="nodeIcon">
                <Icon size={22} strokeWidth={1.7} />
              </span>
              <strong>{kinds[e.kind]}</strong>
              <time>{time(e.at)}</time>
            </button>
          );
        })}
      </div>
    </div>
  );
}

type Props = {
  openRelated: (id: string) => void;
  item: Case;
  report: Report;
  inspect: (e: Observation) => void;
};
export function CaseView({ item, report, inspect, openRelated }: Props) {
  const [limit, setLimit] = useState(item.events.length);
  const [hidden, setHidden] = useState<string[]>([]);
  const [view, setView] = useState<Case | null>(item);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const sources = [...new Set(item.events.map((e) => e.source))];
  const replay = hidden.length > 0 || limit !== item.events.length;
  useEffect(() => {
    setError("");
    if (!replay) {
      setView(item);
      setLoading(false);
      return;
    }
    const rows = item.events
      .slice(0, limit)
      .filter((e) => !hidden.includes(e.source));
    if (!rows.length) {
      setView(null);
      setLoading(false);
      return;
    }
    const ctrl = new AbortController();
    setLoading(true);
    // A single transaction has no login or prior spend of its own.
    const earlier = item.intent?.length
      ? report.cases
          .filter((c) => c.id !== item.id && c.service === item.service)
          .flatMap((c) => c.events)
          .filter(
            (e) =>
              Date.parse(e.at) <= Date.parse(rows.at(-1)!.at) &&
              !hidden.includes(e.source),
          )
      : [];
    const raw = [...earlier, ...rows]
      .map(({ source, ...rest }) => JSON.stringify(rest))
      .join("\n");
    send<Report>(
      raw,
      false,
      ctrl.signal,
      item.verification.profile === "sample",
    )
      .then((r) => {
        if (!ctrl.signal.aborted)
          setView(r.cases.find((c) => c.id === item.id) ?? null);
      })
      .catch((e) => {
        if (!ctrl.signal.aborted) setError(e.message);
      })
      .finally(() => {
        if (!ctrl.signal.aborted) setLoading(false);
      });
    return () => ctrl.abort();
  }, [limit, hidden, item, replay, report]);
  const reset = () => {
    setLimit(item.events.length);
    setHidden([]);
  };
  function save() {
    download(
      "hellix-case.json",
      JSON.stringify(
        {
          policy: report.policy,
          input_sha256: report.digest,
          excluded_sources: hidden,
          through_event: limit,
          source_trust: view?.verification.profile,
          model_version: report.model.version,
          case: view,
        },
        null,
        2,
      ),
    );
  }
  return (
    <section className="case panel">
      <div className="caseHead">
        <div>
          <div className="eyebrow">
            <span>{item.id}</span>
            <b>/</b> {item.events[0].at.slice(0, 10)} UTC
          </div>
          <h2>{item.service}</h2>
        </div>
        <button
          className="default"
          disabled={loading || !view || !!error}
          onClick={save}
        >
          <Download size={15} />
          Export case
        </button>
      </div>
      <div className="decision" aria-live="polite">
        {loading ? (
          <p>Replaying evidence…</p>
        ) : error ? (
          <p role="alert">{error}</p>
        ) : view ? (
          <>
            <div className="line">
              <Status text={view.verdict} />
              {replay && <span className="replayTag">Replay</span>}
              <div className="proofList">
                {view.support.map((id) => (
                  <button
                    key={id}
                    onClick={() =>
                      inspect(view.events.find((e) => e.id === id)!)
                    }
                  >
                    {id}
                  </button>
                ))}
              </div>
            </div>
            <p>{view.reason}</p>
            <div className="next">
              <ArrowRight size={15} />
              {view.next}
            </div>
          </>
        ) : (
          <p>No observations remain. Restore a source to assess the outcome.</p>
        )}
      </div>
      {!loading &&
        !error &&
        view?.intent?.map((r) => (
          <IntentDetail key={r.id} record={r} jump={openRelated} />
        ))}
      {!loading && !error && view && (
        <Review
          key={limit + ":" + hidden.join(",")}
          view={view}
          model={report.model}
          settings={report.settings}
          inspect={inspect}
        />
      )}
      {!loading && !error && view && (
        <IdentityGraph
          key={limit + ":" + hidden.join(",")}
          view={view}
          inspect={inspect}
          jump={openRelated}
          replay={replay}
        />
      )}
      <div className="sectionTitle">
        <h3>
          <Layers size={17} />
          Evidence path
        </h3>
        <small>
          {loading ? "…" : view?.events.length || 0} of {item.events.length}{" "}
          events
        </small>
      </div>
      {!loading && !error && view && (
        <Path events={view.events} proof={view.support} inspect={inspect} />
      )}
      <div className="controls">
        <div className="slider">
          <label htmlFor="time">
            <Clock3 size={15} />
            Replay
          </label>
          <input
            id="time"
            type="range"
            min={1}
            max={item.events.length}
            disabled={item.events.length === 1}
            value={limit}
            onChange={(e) => setLimit(+e.target.value)}
          />
          <time>{time(item.events[limit - 1].at)}</time>
          <button
            className="subtle"
            title="Reset replay"
            aria-label="Reset replay"
            onClick={reset}
            disabled={!replay}
          >
            <RotateCcw size={15} />
          </button>
        </div>
        <div className="chips">
          {sources.map((s) => {
            const off = hidden.includes(s);
            return (
              <button
                key={s}
                aria-pressed={!off}
                title={(off ? "Show " : "Hide ") + s}
                onClick={() =>
                  setHidden(
                    off ? hidden.filter((x) => x !== s) : [...hidden, s],
                  )
                }
              >
                {off ? <EyeOff size={13} /> : <Check size={13} />}
                {s}
              </button>
            );
          })}
        </div>
      </div>
      <div className="sectionTitle">
        <h3>
          <ScrollText size={17} />
          Event log
        </h3>
        <small>Click a row to inspect</small>
      </div>
      {!loading &&
        !error &&
        view?.events.map((e) => (
          <EvidenceRow
            key={e.id}
            event={e}
            inspect={inspect}
            cited={view.support.includes(e.id)}
          />
        ))}
      {!replay && (
        <Related item={item} items={report.cases} open={openRelated} />
      )}
    </section>
  );
}
