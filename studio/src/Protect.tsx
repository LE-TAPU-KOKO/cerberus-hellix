import {
  useState,
  useRef,
  useEffect,
  type ReactNode,
  type FormEvent,
} from "react";
import {
  Activity,
  ArrowRight,
  ArrowUpRight,
  CircleHelp,
  ChevronRight,
  Clock3,
  Database,
  Download,
  FlaskConical,
  History,
  LayoutGrid,
  LockKeyhole,
  Monitor,
  Play,
  RefreshCw,
  Settings2,
  ShieldCheck,
  Sparkles,
  Square,
  Trash2,
  Wifi,
  X,
  ArrowUp,
  ArrowLeft,
  CircleAlert,
  FileText,
  Check,
  Layers3,
  MessageCircle,
  Radar,
} from "lucide-react";
import { read } from "./Workspace";
import { download, type Observation } from "./domain";
import {
  streamRun,
  Architecture,
  ReportExport,
  type Phase,
  type ToolRun,
} from "./Ecosystem";
import Orb from "./Orb";
import "./protect.css";
import "./finish.css";

type Sensor = { key: string; mode: string; label: string };
type Group = {
  service: string;
  case: string;
  protocol: string;
  port: number;
  bytes: number;
  count: number;
  review: string;
  last: number;
  event: string;
};
import Range, { LessonDetails, type Lesson } from "./Range";
import Campus, { type Finding } from "./Campus";
type Summary = {
  portal?: Finding;
  exercise?: { room: string; focus: string; omit: string[] };
  id: string;
  mode: string;
  status: string;
  label: string;
  started: number;
  seconds: number;
  minutes: number;
  count: number;
  bytes: number;
  reviews: number;
  excluded: number;
  dropped: number | null;
};
type Active = Summary & { groups: Group[]; total: number; series: number[] };
type Decision = {
  id: string;
  verdict: string;
  reason: string;
  next: string;
  support: string[];
  service: string;
};
type Result = ToolRun & {
  lesson?: Lesson;
  case: string;
  outcome: string;
  digest: string;
  decisions: Decision[];
  warnings: string[];
  elapsed_ms: number;
  planner: { status: string };
  agent: {
    summary: string;
    citations: string[];
    changes: { source: string; outcome: string; ids: string[] }[];
  };
};
type Session = Summary & { groups: Group[]; raw: string; result?: Result };
type Model = { active: Active | null; sessions: Summary[]; sensors: Sensor[] };
type Reply = {
  question: string;
  answer: string;
  citations: string[];
  engine: string;
};
const post = <T,>(name: string, data: object = {}) =>
  read<T>("protect/" + name, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Hellix": "protect" },
    body: JSON.stringify(data),
  });
const elapsed = (n: number) =>
  [Math.floor(n / 3600), Math.floor(n / 60) % 60, n % 60]
    .map((v) => String(v).padStart(2, "0"))
    .join(":");
const amount = (n: number) =>
  n >= 1e6
    ? (n / 1e6).toFixed(1) + " MB"
    : n >= 1000
      ? (n / 1000).toFixed(1) + " kB"
      : n + " B";
const date = (n: number) =>
  new Date(n * 1000).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
const units = (s: Summary) =>
  s.mode === "packets"
    ? "packets"
    : s.mode === "demo" || s.mode === "portal"
      ? "events"
      : "connections";
const label = (s: Summary) =>
  s.mode === "demo" || s.mode === "portal"
    ? s.label
    : s.mode === "packets"
      ? s.label + " capture"
      : "TCP snapshot session";
const status = (s: Summary) =>
  s.mode === "portal"
    ? s.reviews
      ? "Intrusion alert"
      : "No alert"
    : s.mode === "demo"
      ? "Simulation"
      : s.status === "interrupted"
        ? "Interrupted"
        : s.status === "limit"
          ? "Time limit"
          : s.count
            ? s.reviews
              ? s.reviews + " to review"
              : "Captured"
            : "Empty";
function Shell({
  title,
  onClose,
  children,
}: {
  title: string;
  onClose: () => void;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    ref.current?.showModal();
  }, []);
  return (
    <dialog
      className="pDialog"
      ref={ref}
      aria-label={title}
      onCancel={onClose}
      onClick={(e) => {
        if (e.target === ref.current) onClose();
      }}
    >
      <div>
        <div className="pRow">
          <h2>{title}</h2>
          <button aria-label="Close" onClick={onClose}>
            <X size={20} />
          </button>
        </div>
        {children}
      </div>
    </dialog>
  );
}
function Sessions({
  items,
  remove,
  short = false,
  demo,
  busy,
}: {
  items: Summary[];
  remove: (s: Summary) => void;
  short?: boolean;
  demo: () => void;
  busy: boolean;
}) {
  return (
    <section className="pCard pSessions">
      <div className="pRow">
        <h2>
          <History size={20} />
          {short ? "Recent sessions" : "Session history"}
        </h2>
        {short ? (
          <a href="#history">
            View all <ArrowRight size={15} />
          </a>
        ) : (
          <span>{items.length} saved</span>
        )}
      </div>
      {!items.length ? (
        <div className="pEmpty">
          <div className="pStack">
            <span />
            <span />
            <span>
              <Activity size={26} />
            </span>
          </div>
          <strong>No sessions yet</strong>
          <p>Completed investigations will appear here.</p>
          <button disabled={busy} onClick={demo}>
            <FlaskConical size={15} />
            Explore a sample report <ArrowRight size={14} />
          </button>
        </div>
      ) : (
        items.slice(0, short ? 3 : items.length).map((s) => (
          <div className="pSession" key={s.id}>
            <a href={"#report/" + s.id}>
              <i>
                {s.mode === "demo" ? (
                  <FlaskConical size={19} />
                ) : (
                  <Wifi size={19} />
                )}
              </i>
              <div>
                <strong>{label(s)}</strong>
                <small>
                  {date(s.started)} · {s.count.toLocaleString()} {units(s)}
                </small>
              </div>
              <span
                className={
                  "pTag " +
                  (s.reviews || s.status === "interrupted" ? "amber" : "")
                }
              >
                {status(s)}
              </span>
              <ChevronRight size={16} />
            </a>
            {!short && (
              <button
                aria-label={"Delete " + label(s)}
                disabled={busy}
                onClick={() => remove(s)}
              >
                <Trash2 size={17} />
              </button>
            )}
          </div>
        ))
      )}
      {!short && (
        <p>
          This computer keeps the latest 25 sessions and 25 Range exercises
          separately. Deleting a session removes its saved observations and
          report. Separate exports and Studio snapshots stay where you saved
          them.
        </p>
      )}
    </section>
  );
}

function Chat({
  doc,
  provider,
  inspect,
  full = false,
}: {
  doc?: Session;
  provider: string;
  inspect: (k: string) => void;
  full?: boolean;
}) {
  const [input, setInput] = useState(""),
    [messages, setMessages] = useState<Reply[]>([]),
    [thinking, setThinking] = useState(false);
  const log = useRef<HTMLDivElement>(null);
  const result = doc?.result;
  useEffect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [messages, thinking]);
  async function ask(q: string) {
    if (!q.trim() || thinking) return;
    setInput("");
    setThinking(true);
    try {
      const reply = await post<Reply>("ask", {
        id: doc?.id,
        digest: result?.digest,
        provider,
        question: q,
      });
      setMessages((m) => [...m, { ...reply, question: q }]);
    } catch (e) {
      setMessages((m) => [
        ...m,
        {
          question: q,
          answer: String(e),
          citations: [],
          engine: "Unavailable",
        },
      ]);
    } finally {
      setThinking(false);
    }
  }
  const prompts = result
    ? [
        "What happened?",
        "Explain simply",
        "What should I do next?",
        "What evidence is missing?",
        doc?.portal
          ? "Why did the rule fire?"
          : doc?.mode === "demo"
            ? "What rules matched?"
            : "How many packets?",
      ]
    : [
        "What can Protect see?",
        "Is my data private?",
        "How do I start monitoring?",
      ];
  function submit(e: FormEvent) {
    e.preventDefault();
    void ask(input);
  }
  return (
    <section className={"pCard pChat" + (full ? " pFull" : "")}>
      <div className="pRow">
        <h2>
          <span className="pStar">
            <Sparkles size={19} />
          </span>
          Hellix AI
        </h2>
        <span className="pMode">
          {provider === "offline" ? (
            <>
              <LockKeyhole size={12} /> On device
            </>
          ) : provider === "openrouter" ? (
            "GLM 5.3 Free"
          ) : (
            provider
          )}
        </span>
      </div>
      <p>
        {result
          ? (doc?.mode === "demo" ? "Simulation" : "Session") +
            " · " +
            result.case
          : "Ask about monitoring, privacy or your next step."}
      </p>
      {messages.length > 0 || thinking ? (
        <div className="pMessages" ref={log} role="log">
          {messages.map((m, i) => (
            <div key={i}>
              <b>{m.question}</b>
              <p>{m.answer}</p>
              <div className="pChips">
                {m.citations.map((id) => (
                  <button key={id} onClick={() => inspect(id)}>
                    {id}
                  </button>
                ))}
              </div>
              <small>
                {m.engine === "offline" ? "Local intent model" : m.engine}
              </small>
            </div>
          ))}
          {thinking && <p>Checking your question…</p>}
        </div>
      ) : null}
      <div className="pChips">
        {prompts.slice(0, full || result ? 5 : 2).map((q) => (
          <button key={q} disabled={thinking} onClick={() => ask(q)}>
            {q}
          </button>
        ))}
      </div>
      <form onSubmit={submit}>
        <input
          placeholder="Ask about your session…"
          aria-label="Ask Hellix"
          maxLength={500}
          value={input}
          onChange={(e) => setInput(e.target.value)}
        />
        <button aria-label="Send question" disabled={thinking || !input.trim()}>
          <ArrowUp size={19} />
        </button>
      </form>
      {["cloud", "openrouter"].includes(provider) && (
        <small>
          Online routing sends your question to the configured provider. Omit
          private details.
        </small>
      )}
      {full && (
        <small>
          Answers use supported topics and the selected evidence. Chats clear
          when you leave this view.
        </small>
      )}
    </section>
  );
}

function ActivityPanel({ s }: { s: Active }) {
  const max = Math.max(1, ...s.series);
  return (
    <section className="pCard pLive">
      <div className="pRow">
        <h2>
          <Activity size={20} />
          Live activity
        </h2>
        <span>
          {s.label} · {s.minutes} min limit
        </span>
      </div>
      <div className="pNumbers">
        {[
          [s.count.toLocaleString(), units(s)],
          [s.total, "traffic groups"],
          [s.mode === "packets" ? amount(s.bytes) : "—", "observed data"],
          [s.reviews, "to review"],
        ].map(([n, k]) => (
          <div key={k}>
            <b>{n}</b>
            <small>{k}</small>
          </div>
        ))}
      </div>
      <div
        className="pGraph"
        role="img"
        aria-label={"Up to 60 seconds of " + units(s) + " per second"}
      >
        {[...Array(60 - s.series.length).fill(0), ...s.series].map((v, i) => (
          <i
            key={i}
            title={v + " " + units(s)}
            style={{
              height: Math.max(2, (100 * v) / max) + "%",
              opacity: v ? 1 : 0.2,
            }}
          />
        ))}
      </div>
      <div className="pRow">
        <small>Last 60 seconds · {units(s)} per second</small>
        <small>
          Dropped {s.dropped ?? "unknown"} · Excluded {s.excluded}
        </small>
      </div>
      <h3>Latest activity</h3>
      {!s.groups.length && (
        <p>
          Waiting for supported traffic on this sensor. Use your device
          normally.
        </p>
      )}
      {s.groups.map((g) => (
        <div className="pActivity" key={g.case}>
          <div>
            <strong>
              {g.protocol} · Port {g.port}
            </strong>
            <small>{g.service}</small>
          </div>
          {g.review && <span className="pTag amber">Review</span>}
          <span>
            {g.count.toLocaleString()} {units(s)}
          </span>
          <small>{new Date(g.last * 1000).toLocaleTimeString()}</small>
        </div>
      ))}
    </section>
  );
}

function Review({
  doc,
  provider,
  inspect,
  analyze,
  busy,
}: {
  doc: Session;
  provider: string;
  inspect: (k: string) => void;
  analyze: (doc: Session, focus?: string) => void;
  busy: boolean;
}) {
  const r = doc.result,
    demo = doc.mode === "demo" || !!doc.portal;
  const [expanded, expand] = useState(false);
  const [filter, setFilter] = useState("");
  const group = doc.groups.find((g) => g.case === r?.case);
  const desk = "#studio/" + doc.id + "/" + r?.case;
  const timeline: Observation[] = doc.raw
    .split("\n")
    .filter(Boolean)
    .map((l) => JSON.parse(l))
    .filter((v) => !!doc.portal || v.transaction === r?.case);
  const groups = new Map(doc.groups.map((g) => [g.case, g]));
  const ports = new Map<string, number>();
  for (const g of doc.groups) {
    const name = g.protocol + " · " + g.port;
    ports.set(name, (ports.get(name) || 0) + g.count);
  }
  const list = [...(r?.decisions || [])]
    .sort(
      (a, b) =>
        Number(!!groups.get(b.id)?.review) - Number(!!groups.get(a.id)?.review),
    )
    .filter((d) =>
      [d.id, d.service, d.verdict, groups.get(d.id)?.port]
        .join(" ")
        .toLowerCase()
        .includes(filter.toLowerCase()),
    );
  return (
    <>
      <div className="pRow pReportTop">
        <a href="#history">
          <ArrowLeft size={16} />
          All sessions
        </a>
        <span>
          {date(doc.started)} · {label(doc)}
        </span>
      </div>
      {doc.status === "interrupted" && (
        <div className="pNotice">
          Monitoring was interrupted. This is a partial record up to the last
          checkpoint.
        </div>
      )}
      {doc.status === "limit" && (
        <div className="pNotice">
          Monitoring stopped at the selected time limit.
        </div>
      )}
      {!demo && (
        <div className="pStrip">
          <span>{elapsed(doc.seconds)}</span>
          {doc.mode === "packets" && <span>{amount(doc.bytes)}</span>}
          <span>
            {doc.count.toLocaleString()} {units(doc)}
          </span>
          <span>{doc.groups.length} groups</span>
          <span>{doc.reviews} to review</span>
          <span>
            Dropped {doc.dropped ?? "unknown"} · Excluded {doc.excluded}
          </span>
        </div>
      )}
      {!doc.count ? (
        <section className="pCard">
          <h2>No activity recorded</h2>
          <p>
            This session gives no indication of device safety. Check the
            adapter, use your device during capture or try TCP connections.
          </p>
          <a href="#settings">
            Check capture settings <ArrowRight size={15} />
          </a>
        </section>
      ) : !r ? (
        <section className="pCard">
          <h2>Session ready for investigation</h2>
          <p>
            Your observations are saved locally. Run the checks to see a report.
          </p>
          <button
            className="pSolid"
            disabled={busy}
            onClick={() => analyze(doc)}
          >
            Investigate session
          </button>
        </section>
      ) : (
        <>
          <div className="pColumns pReport">
            <div className="pColumn">
              {doc.exercise && r.lesson && (
                <section className="pCard rxSaved">
                  <div className="pRow">
                    <span className="pTag">Range simulation</span>
                    <a href={"#range/" + doc.exercise.room + "/tour/" + doc.id}>
                      Back to Range <ArrowUpRight size={16} />
                    </a>
                  </div>
                  <h2>
                    {doc.label} · {r.lesson.headline}
                  </h2>
                  <p>{r.lesson.reason}</p>
                  {!!doc.exercise.omit.length && (
                    <p>Withheld · {doc.exercise.omit.join(", ")}</p>
                  )}
                  <LessonDetails lesson={r.lesson} />
                </section>
              )}
              <section className="pCard pFinding">
                <div className="pRow">
                  <span className="pTag">
                    {doc.portal
                      ? "Local portal · IDS-01"
                      : demo
                        ? "Simulation · Signed sample"
                        : "Live session · Metadata only"}
                  </span>
                  <small>
                    {r.elapsed_ms} ms · {r.planner.status}
                  </small>
                </div>
                <h1>
                  {doc.portal
                    ? doc.portal.title || "No IDS-01 alert"
                    : demo
                      ? r.outcome
                      : doc.reviews
                        ? doc.reviews +
                          " traffic " +
                          (doc.reviews === 1 ? "group" : "groups") +
                          " to review"
                        : "No port or volume flags"}
                </h1>
                <p>
                  {doc.portal ? (
                    <>
                      <strong>Outcome · {r.outcome}. </strong>
                      {doc.portal.why ||
                        "The rule threshold was not reached."}{" "}
                      No successful access is established.
                    </>
                  ) : demo ? (
                    r.agent.summary
                  ) : (
                    "Network metadata cannot confirm or rule out a compromise. Encrypted content and application outcomes are outside this capture."
                  )}
                </p>
                {group && (
                  <div className="pCallout">
                    <strong>
                      {group.protocol} · Port {group.port} · {group.count}{" "}
                      {units(doc)}
                    </strong>
                    <p>
                      {group.review ||
                        "This group did not trigger a port or volume check."}{" "}
                      Outcome remains {r.outcome.toLowerCase()}.
                    </p>
                  </div>
                )}
                <h3>What to do next</h3>
                <p>
                  {doc.portal
                    ? doc.portal.title
                      ? "Check account permissions and review successful access logs. Ask whether the links were shown by mistake."
                      : "Inspect the recorded responses for unexpected refusals."
                    : demo
                      ? r.decisions.find((d) => d.id === r.case)?.next
                      : "Compare this traffic with apps you used. For unfamiliar activity, review your account logs and collect application or gateway evidence."}
                </p>
                <div className="pActions">
                  <a className="pSolid" href={desk + "/desk"}>
                    Open in Studio <ArrowUpRight size={16} />
                  </a>
                  <button
                    className="pOutline"
                    onClick={() =>
                      download(
                        "hellix-session-" + doc.id.slice(0, 8) + ".json",
                        JSON.stringify(doc, null, 2),
                      )
                    }
                  >
                    <Download size={16} />
                    Export session
                  </button>
                </div>
              </section>
              <section className="pCard">
                <div className="pRow">
                  <h2>
                    <FileText size={19} />
                    Evidence
                  </h2>
                  <a href={desk}>
                    Full timeline <ArrowUpRight size={15} />
                  </a>
                </div>
                <p>
                  {doc.portal
                    ? "Portal session · " +
                      doc.reviews +
                      (doc.reviews === 1 ? " IDS alert" : " IDS alerts")
                    : r.case +
                      " · " +
                      r.ecosystem.matches.length +
                      " local rule matches"}
                </p>
                {timeline.map((e) => (
                  <button
                    className="pEvidence"
                    key={e.id}
                    onClick={() => inspect(e.id)}
                  >
                    <div>
                      <small>
                        {e.id} · {e.kind}{" "}
                        {r.agent.citations.includes(e.id) ? "· Cited" : ""}
                      </small>
                      <strong>{e.detail}</strong>
                    </div>
                    <ChevronRight size={17} />
                  </button>
                ))}
                {r.agent.changes.length > 0 && (
                  <>
                    <h3>What if a record were missing?</h3>
                    {r.agent.changes.map((c) => (
                      <button
                        className="pEvidence"
                        key={c.source}
                        onClick={() => inspect(c.ids[0])}
                      >
                        Without {c.source}
                        <strong>{c.outcome}</strong>
                      </button>
                    ))}
                  </>
                )}
                {r.ecosystem.matches.length > 0 && (
                  <details>
                    <summary>
                      Inspect {r.ecosystem.matches.length} rule matches
                    </summary>
                    {r.ecosystem.matches.map((m) => (
                      <div key={m.rule}>
                        <h3>{m.title}</h3>
                        <p>{m.recommendation}</p>
                        <div className="pChips">
                          {m.events.map((v) => (
                            <button onClick={() => inspect(v)} key={v}>
                              {v}
                            </button>
                          ))}
                        </div>
                      </div>
                    ))}
                  </details>
                )}
              </section>
            </div>
            <div className="pColumn">
              <Chat
                key={r.digest + provider}
                doc={doc}
                inspect={inspect}
                provider={provider}
              />
              {!demo && (
                <section className="pCard">
                  <h2>
                    <Activity size={19} />
                    Most active ports
                  </h2>
                  <p>Share of recorded {units(doc)} across this session.</p>
                  {Array.from(ports)
                    .sort((a, b) => b[1] - a[1])
                    .slice(0, 5)
                    .map(([port, n]) => (
                      <div className="pPort" key={port}>
                        <span>{port}</span>
                        <div>
                          <i style={{ width: (100 * n) / doc.count + "%" }} />
                        </div>
                        <span>{((100 * n) / doc.count).toFixed(1)}%</span>
                      </div>
                    ))}
                </section>
              )}
              <section className="pCard">
                <h2>
                  <Layers3 size={19} />
                  Investigation details
                </h2>
                <p>
                  Checks apply to the selected{" "}
                  {demo ? "transaction" : "traffic group"}. Session totals
                  include all groups.
                </p>
                {r.warnings.map((w) => (
                  <p key={w}>{w}</p>
                ))}
                <div className="pActions">
                  <button
                    className="pOutline"
                    onClick={() => expand(!expanded)}
                  >
                    {expanded ? "Hide map" : "Pipeline map"}
                  </button>
                  <a href={desk + "/lab"}>
                    Research lab <ArrowUpRight size={15} />
                  </a>
                </div>
                {expanded && <Architecture rows={r.stages} />}
              </section>
            </div>
          </div>
          {!doc.portal && (
            <section className="pCard pList">
              <div className="pRow">
                <h2>
                  {demo ? "Transactions" : "Traffic groups"} ·{" "}
                  {r.decisions.length}
                </h2>
                <input
                  type="search"
                  aria-label="Filter results"
                  placeholder="Filter results"
                  value={filter}
                  onChange={(e) => setFilter(e.target.value)}
                />
              </div>
              <p>
                Select a row to investigate that{" "}
                {demo ? "transaction" : "group"} and update the explanation.
              </p>
              {!list.length && <p>No matching records.</p>}
              {list.map((d) => {
                const g = groups.get(d.id);
                return (
                  <button
                    key={d.id}
                    className="pEvidence"
                    aria-pressed={d.id === r.case}
                    disabled={busy}
                    onClick={() => analyze(doc, d.id)}
                  >
                    <div>
                      <strong>
                        {g
                          ? g.protocol +
                            " · Port " +
                            g.port +
                            " · " +
                            g.count +
                            " " +
                            units(doc)
                          : d.id}{" "}
                        {g?.review ? " · Review" : ""}
                      </strong>
                      <small>{d.service}</small>
                    </div>
                    <span>{d.verdict}</span>
                    {d.id === r.case ? (
                      <Check size={17} />
                    ) : (
                      <ChevronRight size={17} />
                    )}
                  </button>
                );
              })}
            </section>
          )}
          <section className="pCard pPrint">
            <h2>Share a review draft</h2>
            <p>
              Print a session summary and the selected finding, or save that
              finding as JSON. Full session exports contain identifiers. Keep
              them private.
            </p>
            <ReportExport run={r}>
              <h2>
                {doc.portal
                  ? "Campus portal"
                  : demo
                    ? "Simulation"
                    : "Local capture"}{" "}
                · Session summary
              </h2>
              <p>
                {doc.count.toLocaleString()} {units(doc)} · {r.decisions.length}{" "}
                {demo ? "transactions" : "traffic groups"}
              </p>
              {!demo && (
                <p>
                  Duration {elapsed(doc.seconds)} · {doc.reviews} for review ·{" "}
                  {doc.dropped ?? "Unknown"} driver drops · {doc.excluded}{" "}
                  excluded observations.
                  {doc.status === "interrupted" ? " Partial session." : ""}{" "}
                  Network metadata cannot verify an account change or establish
                  device safety.
                </p>
              )}
              <p>
                {Array.from(new Set(r.decisions.map((d) => d.verdict)))
                  .map(
                    (v) =>
                      v +
                      " × " +
                      r.decisions.filter((d) => d.verdict === v).length,
                  )
                  .join(" · ")}
              </p>
              {doc.groups
                .filter((g) => g.review)
                .map((g) => (
                  <p key={g.case}>
                    {g.protocol} port {g.port} · {g.count} {units(doc)}.{" "}
                    {g.review}
                  </p>
                ))}
              {r.warnings.map((w) => (
                <p key={w}>{w}</p>
              ))}
              {r.lesson && (
                <>
                  <h3>
                    {doc.label} · {r.lesson.headline}
                  </h3>
                  <p>{r.lesson.reason}</p>
                  <p>{r.lesson.refs.join(" · ")}</p>
                  {!!doc.exercise?.omit.length && (
                    <p>Withheld · {doc.exercise.omit.join(", ")}</p>
                  )}
                </>
              )}
              <h3>Selected finding</h3>
            </ReportExport>
          </section>
        </>
      )}
    </>
  );
}

export default function Protect({ route }: { route: string }) {
  const [page, id] = route.slice(1).split("/");
  const [model, setModel] = useState<Model>(),
    [doc, setDoc] = useState<Session>(),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  const [choice, choose] = useState(
      localStorage.getItem("protect.sensor") || "",
    ),
    [minutes, setMinutes] = useState(
      Number(localStorage.getItem("protect.limit")) || 30,
    );
  const [glm, setGlm] = useState({ available: false, environment: false });
  const [linking, setLinking] = useState(false);
  async function connectGlm(disconnect = false) {
    setLinking(true);
    try {
      const r = await read<{
        url: string;
        available: boolean;
        environment: boolean;
      }>("glm/" + (disconnect ? "forget" : "connect"), {
        method: "POST",
        headers: { "X-Hellix": "protect", "Content-Type": "application/json" },
        body: "{}",
      });
      if (disconnect) {
        setGlm(r);
        setProvider("offline");
      } else location.assign(r.url);
    } catch (e) {
      setError(String(e));
    } finally {
      setLinking(false);
    }
  }
  const [provider, setProvider] = useState("offline"),
    [providers, setProviders] = useState(["offline"]);
  const [progress, setProgress] = useState<Phase[]>([]),
    [evidence, show] = useState<Observation>(),
    [confirm, setConfirm] = useState<Summary>();
  const [assistantId, setAssistantId] = useState(""),
    [loading, setLoading] = useState(false);
  const [pollError, setPollError] = useState(false);
  const active = model?.active;
  const sensor =
    model?.sensors.find((s) => s.key === choice) || model?.sensors[0];
  const running = useRef(false),
    seq = useRef(0);
  const selected =
    page === "assistant" ? assistantId : page === "report" ? id : "";
  useEffect(() => {
    if (page === "report" && doc?.id === id && doc?.result)
      setAssistantId(doc.id);
  }, [page, id, doc]);
  async function refresh() {
    const n = ++seq.current;
    const m = await read<Model>("protect");
    if (n === seq.current) {
      setModel(m);
      setPollError(false);
    }
  }
  useEffect(() => {
    document.title = "Hellix Protect";
    read<typeof glm>("glm/status")
      .then((value) => {
        setGlm(value);
        if (value.available && route === "#settings/linked")
          setProvider("openrouter");
      })
      .catch(() => {});
    void refresh().catch((e) => setError(String(e)));
    read<{ providers: string[] }>("pipeline")
      .then((x) => setProviders(x.providers))
      .catch(() => {});
  }, []);
  useEffect(() => {
    let cancelled = false;
    setLoading(false);
    show(undefined);
    setConfirm(undefined);
    if (!selected) {
      setDoc(undefined);
      return;
    }
    if (doc?.id === selected) return;
    setLoading(true);
    setDoc(undefined);
    read<Session>("protect/" + encodeURIComponent(selected))
      .then((s) => {
        if (!cancelled) setDoc(s);
      })
      .catch((e) => {
        if (!cancelled) setError(String(e));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selected]);
  useEffect(() => {
    let disposed = false,
      fetching = false;
    const poll = async () => {
      if (fetching || running.current) return;
      fetching = true;
      const n = seq.current;
      try {
        const response = await read<{ active: Active | null }>("protect/live");
        if (disposed || n !== seq.current || running.current) return;
        setPollError(false);
        if (active && !response.active) {
          const session = await read<Session>("protect/" + active.id).catch(
            () => undefined,
          );
          if (disposed || running.current) return;
          if ((!page || page === "protect") && session) {
            if (session.status === "limit" && session.count) {
              void guard(async () => {
                await refresh();
                await run(session);
              });
              return;
            }
            location.hash = "report/" + active.id;
          }
          await refresh();
        } else if (response.active)
          setModel((m) => m && { ...m, active: response.active });
      } catch {
        if (!disposed) setPollError(true);
      } finally {
        fetching = false;
      }
    };
    const t = setInterval(poll, active ? 900 : 5000);
    return () => {
      disposed = true;
      clearInterval(t);
    };
  }, [active?.id, page]);
  async function guard(work: () => Promise<void>) {
    if (running.current) return;
    running.current = true;
    seq.current++;
    setBusy(true);
    setError("");
    try {
      await work();
    } catch (e) {
      setError(String(e));
      await refresh().catch(() => setPollError(true));
    } finally {
      setBusy(false);
      running.current = false;
      setProgress([]);
    }
  }
  function start() {
    if (!sensor) return;
    void guard(async () => {
      const live = await post<Active>("start", {
        sensor: sensor!.key,
        minutes,
        consent: true,
      });
      setModel((m) => m && { ...m, active: live });
      location.hash = "protect";
    });
  }
  async function run(session: Session, focus?: string) {
    setAssistantId(session.id);
    setDoc(session);
    location.hash = "report/" + session.id;
    if (!session.count) return;
    const result = await streamRun<Result>(
      {
        id: session.id,
        provider: provider === "openrouter" ? "offline" : provider,
        focus,
      },
      new AbortController().signal,
      setProgress,
      true,
    );
    if (location.hash === "#report/" + session.id)
      setDoc({ ...session, result });
    window.scrollTo(0, 0);
  }
  function finish(demo = false) {
    void guard(async () => {
      const session = await post<Session>(
        demo ? "demo" : "stop",
        demo ? {} : { id: active?.id },
      );
      await refresh();
      await run(session);
    });
  }
  function erase() {
    if (!confirm) return;
    void guard(async () => {
      await post(confirm.status === "active" ? "discard" : "delete", {
        id: confirm.id,
      });
      if (assistantId === confirm.id) setAssistantId("");
      setConfirm(undefined);
      await refresh();
    });
  }
  function inspect(key: string) {
    if (!doc) return;
    const row = doc.raw
      .split("\n")
      .filter(Boolean)
      .map((l) => JSON.parse(l))
      .find((e) => e.id === key);
    show(row);
  }
  const home = ![
    "campus",
    "assistant",
    "report",
    "history",
    "range",
    "settings",
  ].includes(page);
  const demoBusy = busy || !!active;
  return (
    <div className="protect">
      <div className="pHeader">
        <div className="pWrap">
          <a href="#protect" className="pLogo">
            <img src="/mark.svg" width="37" alt="" />
            <b>Hellix</b> {page === "range" ? "Range" : "Protect"}
          </a>
          <div className="pNav">
            {(
              [
                ["protect", "Overview", LayoutGrid],
                ["range", "Range", FlaskConical],
                ["history", "History", History],
                ["assistant", "AI assistant", Sparkles],
              ] as const
            ).map(([href, title, Icon]) => (
              <a
                key={href}
                href={"#" + href}
                aria-current={
                  (href === "protect" ? home : page === href)
                    ? "page"
                    : undefined
                }
              >
                {title}
              </a>
            ))}
          </div>
          <div className="pActions">
            <a href="#settings" className="pGear" aria-label="Settings">
              <Settings2 size={20} />
            </a>
            <a
              className="pStudio"
              href={
                doc?.result
                  ? "#studio/" + doc.id + "/" + doc.result.case + "/desk"
                  : "#studio"
              }
            >
              Studio <ArrowUpRight size={15} />
            </a>
          </div>
        </div>
      </div>
      <div className="pWrap pBody">
        {active && !home && (
          <a className="pNotice" href="#protect">
            <Activity size={16} />
            Monitoring · {elapsed(active.seconds)} · Return to controls{" "}
            <ArrowRight size={15} />
          </a>
        )}
        {(error || pollError) && (
          <div className="pNotice" role="alert">
            <CircleAlert size={18} />
            {pollError
              ? "Connection lost. Monitoring may still be active until the time limit. Reconnect to check."
              : error}
            <button
              onClick={() => {
                setError("");
                void refresh().catch(() => setPollError(true));
              }}
            >
              Refresh
            </button>
          </div>
        )}
        {!model && !error ? <p role="status">Checking local sensors…</p> : null}
        {page === "range" && model && (
          <Range
            route={route}
            active={!!active}
            onSaved={() => {
              void refresh().catch(() => setPollError(true));
            }}
          />
        )}
        {page === "campus" && (
          <Campus
            finish={(token) =>
              void guard(async () => {
                const session = await post<Session>("campus/finish", { token });
                await refresh();
                await run(session);
              })
            }
          />
        )}
        {home && model && (
          <>
            <div className="pIntro pRow">
              <h1>Device overview</h1>
              {!active && (
                <a
                  href="#campus"
                  style={{ color: "#1745c7", fontWeight: 750, fontSize: 16 }}
                >
                  <ShieldCheck size={19} /> Intrusion detection lab{" "}
                  <ArrowUpRight size={17} />
                </a>
              )}
              <a href="#settings">
                <Monitor size={16} /> This device <span>·</span>{" "}
                {active?.label || sensor?.label} <ChevronRight size={14} />
              </a>
            </div>
            <section className={"pHero" + (active ? " pOn" : "")}>
              <Orb live={!!active} />
              <div className="pCopy">
                <div className="pIndicator">
                  <i />
                  {active
                    ? "MONITORING LIVE"
                    : sensor?.mode === "packets"
                      ? "PACKET MONITOR"
                      : "CONNECTION MONITOR"}
                </div>
                <h1>{active ? elapsed(active.seconds) : "Ready to monitor"}</h1>
                <p>
                  {active
                    ? "Use your device as usual. Stop when you’re ready for a report."
                    : sensor?.mode === "packets"
                      ? "See which connections deserve a closer look. Stop the session for a report on this device."
                      : "Observe established TCP connections on this device and get a local activity report."}
                </p>
                <div className="pActions">
                  {active ? (
                    <>
                      <button
                        className="pGo"
                        disabled={busy}
                        onClick={() => finish()}
                      >
                        <Square size={15} fill="currentColor" />
                        Stop & investigate
                      </button>
                      <button
                        className="pGhost"
                        disabled={busy}
                        onClick={() => setConfirm(active)}
                      >
                        <Trash2 size={16} />
                        Discard
                      </button>
                    </>
                  ) : (
                    <>
                      <button
                        className="pGo"
                        disabled={busy || !sensor}
                        onClick={start}
                      >
                        <Play size={17} fill="currentColor" />
                        Start protection
                      </button>
                      <button
                        className="pGhost"
                        disabled={busy}
                        onClick={() => finish(true)}
                      >
                        <FlaskConical size={17} />
                        Try a demo
                      </button>
                    </>
                  )}
                </div>
              </div>
              <div className="pBand">
                <span>
                  <LockKeyhole size={15} />
                  Saved locally
                </span>
                <span>
                  <ShieldCheck size={16} />
                  No content stored
                </span>
                <span>
                  <Clock3 size={15} />
                  {active?.minutes || minutes} min limit
                </span>
              </div>
            </section>
            <div className="pConsent">
              <span>
                {active
                  ? "Monitoring continues if this tab closes."
                  : "Start only on a device you’re authorized to monitor."}{" "}
                {active?.mode === "sockets" ||
                (!active && sensor?.mode === "sockets")
                  ? "Sampled TCP connections only."
                  : "TCP and UDP headers only."}
              </span>
              <a href="#settings">
                Capture details <CircleHelp size={14} />
              </a>
            </div>
            {active ? (
              <ActivityPanel s={active} />
            ) : (
              <div className="pColumns">
                <Sessions
                  items={model.sessions}
                  remove={setConfirm}
                  short
                  demo={() => finish(true)}
                  busy={demoBusy}
                />
                <Chat inspect={inspect} provider={provider} key={provider} />
              </div>
            )}
          </>
        )}
        {page === "history" && model && (
          <Sessions
            items={model.sessions}
            remove={setConfirm}
            demo={() => finish(true)}
            busy={demoBusy}
          />
        )}
        {loading && <p role="status">Opening session…</p>}
        {page === "report" &&
          (busy ? (
            <section className="pCard" aria-live="polite">
              <h2>
                <Radar size={22} />
                Investigating your session…
              </h2>
              <Architecture rows={progress} />
            </section>
          ) : doc && doc.id === id ? (
            <Review
              key={doc.id}
              doc={doc}
              provider={provider}
              busy={busy}
              inspect={inspect}
              analyze={(d, f) => guard(() => run(d, f))}
            />
          ) : (
            !loading && (
              <a href="#history">
                Choose a saved session <ArrowRight size={15} />
              </a>
            )
          ))}
        {page === "assistant" && (
          <div className="pNarrow">
            <h1>AI assistant</h1>
            <label>
              Conversation context
              <select
                value={assistantId}
                onChange={(e) => setAssistantId(e.target.value)}
              >
                <option value="">General questions</option>
                {model?.sessions.map((s) => (
                  <option value={s.id} key={s.id}>
                    {label(s)} · {date(s.started)}
                  </option>
                ))}
              </select>
            </label>
            {assistantId && (
              <a href={"#report/" + assistantId}>
                View session <ArrowRight size={14} />
              </a>
            )}
            {!loading && (
              <Chat
                key={assistantId + provider + doc?.id}
                doc={doc?.id === assistantId ? doc : undefined}
                provider={provider}
                inspect={inspect}
                full
              />
            )}
          </div>
        )}
        {page === "settings" && model && (
          <div className="pNarrow">
            <div className="pRow">
              <h1>Settings</h1>
              <a href="#protect">
                Done <Check size={16} />
              </a>
            </div>
            <section className="pCard">
              <div className="pRow">
                <h2>
                  <Wifi size={19} />
                  Live capture
                </h2>
                <button onClick={() => guard(refresh)}>
                  <RefreshCw size={15} />
                  Refresh
                </button>
              </div>
              <label>
                Sensor
                <select
                  aria-label="Sensor"
                  disabled={!!active}
                  value={sensor?.key}
                  onChange={(e) => {
                    choose(e.target.value);
                    localStorage.setItem("protect.sensor", e.target.value);
                  }}
                >
                  {model.sensors.map((s) => (
                    <option key={s.key} value={s.key}>
                      {s.label} ·{" "}
                      {s.mode === "packets" ? "Npcap" : "Socket samples"}
                    </option>
                  ))}
                </select>
              </label>
              <p>
                {sensor?.mode === "packets"
                  ? "Reads a short header slice on one adapter without promiscuous mode. Counts outbound TCP and UDP groups and corresponding incoming traffic. Fragments, unsupported frames and short-lived changes to the adapter can be missed."
                  : "Samples established TCP connections about once a second across adapters. Includes existing connections and may miss short ones. No packet, byte or UDP visibility."}
              </p>
              <label>
                Automatic stop
                <select
                  disabled={!!active}
                  value={minutes}
                  onChange={(e) => {
                    setMinutes(+e.target.value);
                    localStorage.setItem("protect.limit", e.target.value);
                  }}
                >
                  {[5, 15, 30, 60].map((n) => (
                    <option key={n} value={n}>
                      {n} minutes
                    </option>
                  ))}
                </select>
              </label>
              <p>
                Monitoring continues if you close the tab. Return here to stop
                or discard. The sensor observes traffic and cannot block an
                attack.
              </p>
            </section>
            <section className="pCard">
              <h2>
                <Database size={19} />
                Privacy and storage
              </h2>
              <p>
                Starting saves session metadata on this computer. Records
                include adapter name, timing, counts, ports and temporary peer
                labels. Packet contents and raw IP addresses are omitted. Up to
                25 sessions and 25 Range exercises stay in History. Delete them
                at any time.
              </p>
            </section>
            <section className="pCard">
              <h2>
                <MessageCircle size={19} />
                Assistant and planner
              </h2>
              <label>
                Routing for this visit
                <select
                  value={provider}
                  onChange={(e) => setProvider(e.target.value)}
                >
                  {glm.available && (
                    <option value="openrouter">
                      OpenRouter · GLM 5.3 Free
                    </option>
                  )}
                  {providers.map((p) => (
                    <option key={p} value={p}>
                      {p === "offline"
                        ? "Offline · Local intent model"
                        : p === "ollama"
                          ? "Ollama · Local model"
                          : "Cloud · Sends question text"}
                    </option>
                  ))}
                </select>
              </label>
              <p>
                Offline by default. Optional configured models choose the
                question topic and next check. Cloud mode sends the question
                text and bounded planning choices to an external service.
                Evidence and conclusions stay local. Answers are limited to
                supported topics.
              </p>
              <h3>OpenRouter · GLM 5.3 Free</h3>
              <p>
                Only your question and the topic list go to the model. Leave out
                private details. Verification runs locally. If the free model is
                unavailable, the assistant switches to the offline model.
              </p>
              <p>
                {glm.environment
                  ? "Connected by local environment."
                  : glm.available
                    ? "Connected for this server session. Forgetting removes the local connection. Revoke the key in OpenRouter to invalidate it."
                    : "Connect for this server session. The login form requests a one-day key with a $0.01 cap. Hellix permits only zero-priced inference."}
              </p>
              {route === "#settings/unavailable" && (
                <p role="alert">
                  Sign-in did not finish. Offline mode is available.
                </p>
              )}
              {!glm.environment && (
                <button
                  className="pOutline"
                  disabled={linking}
                  onClick={() => void connectGlm(glm.available)}
                >
                  {glm.available ? "Forget connection" : "Connect OpenRouter"}
                </button>
              )}
            </section>
          </div>
        )}
        <div className="pFoot">
          <span>Hellix Protect · 0.25</span>
          <a href="#settings">
            <LockKeyhole size={13} />
            {["cloud", "openrouter"].includes(provider)
              ? "Online routing enabled"
              : "Local processing"}
          </a>
        </div>
      </div>
      {confirm && (
        <Shell
          title={
            confirm.status === "active" ? "Discard capture?" : "Delete session?"
          }
          onClose={() => setConfirm(undefined)}
        >
          <p>
            {label(confirm)} · {date(confirm.started)}
          </p>
          <p>
            This removes the session and report from this computer’s history.
            This cannot be undone.
          </p>
          <div className="pActions">
            <button className="pSolid" onClick={erase} disabled={busy}>
              {confirm.status === "active"
                ? "Stop and discard"
                : "Delete permanently"}
            </button>
            <button onClick={() => setConfirm(undefined)}>Cancel</button>
          </div>
        </Shell>
      )}
      {evidence && (
        <Shell title="Evidence record" onClose={() => show(undefined)}>
          <p>{evidence.detail}</p>
          <dl>
            {[
              ["Record", evidence.id],
              ["Type", evidence.kind],
              ["Service", evidence.service],
              ["Time", new Date(evidence.at).toLocaleString()],
              ["Transaction", evidence.transaction],
            ].map(([k, v]) => (
              <div key={k}>
                <dt>{k}</dt>
                <dd>{v}</dd>
              </div>
            ))}
          </dl>
          <a
            className="pSolid"
            href={"#studio/" + doc?.id + "/" + evidence.transaction}
          >
            Inspect in Studio <ArrowUpRight size={16} />
          </a>
        </Shell>
      )}
    </div>
  );
}
