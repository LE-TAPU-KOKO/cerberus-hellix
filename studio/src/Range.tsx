import { useEffect, useRef, useState, type CSSProperties } from "react";
import {
  ArrowLeft,
  ArrowRight,
  ArrowUpRight,
  Check,
  CheckCheck,
  ChevronDown,
  CircleHelp,
  Clock3,
  FileCheck2,
  FlaskConical,
  GraduationCap,
  LockKeyhole,
  Monitor,
  Pause,
  Play,
  Radio,
  RotateCcw,
  ShieldCheck,
  ShoppingBag,
  SkipForward,
  Square,
  Trash2,
  UserRound,
  Workflow,
} from "lucide-react";
import { rooms, order, Illustration, type Room } from "./RangeRooms";
import { Architecture, streamRun, type Phase, type ToolRun } from "./Ecosystem";
import { read } from "./Workspace";
import { rangeStudy } from "./rangeStudy";
import Orb from "./Orb";
import "./range.css";

type Line = {
  operation: string | null;
  id: string;
  kind: string;
  source: string;
  detail: string;
  at: string;
  verification: string;
  principal: string;
  domain: string | null;
};
type Preview = {
  events: Line[];
  prior: number;
  attachments: number;
  snapshot: string;
};
type Flow = {
  id: string;
  sent: number;
  received: number;
  ms: number;
  packets: number;
  reason: string;
};
export type Lesson = {
  headline: string;
  reason: string;
  refs: string[];
  checks: Record<string, boolean>;
  conflicts: string[];
  contact?: {
    binding: string;
    path?: string[];
    age_seconds: number;
    timeline: { at: string; action: string }[];
    checks: Record<string, string>;
  };
  steps?: { check: string; decision: string; reason: string }[];
  graph?: {
    links?: { subject: string; parent: string }[];
    conflicts?: { pair: string[]; root: string }[];
  };
  score?: {
    correct: number;
    answers: { id: string; label: boolean; expected: boolean }[];
    held: number;
    review: number;
    candidates: number;
    audit: number;
    release: boolean;
  };
};
type Outcome = ToolRun & {
  case: string;
  snapshot: string;
  outcome: string;
  lesson: Lesson;
  agent: { citations: string[]; summary: string };
  warnings: string[];
};
type Receipt = { id: string; report: Outcome };
type Config = {
  room: Room;
  choice: string;
  amount: number;
  labels: boolean[];
  omit: string[];
};

function call<T>(endpoint: string, data: object) {
  return read<T>("range/" + endpoint, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Hellix": "protect" },
    body: JSON.stringify(data),
  });
}
const money = (amount: number) => "₹" + amount.toLocaleString("en-IN");
const theme = (key: Room) => ({ "--room": rooms[key].color }) as CSSProperties;
const stages = ["Set up", "Take action", "Review evidence", "Explain"];
const choices: Record<Room, string[]> = {
  bank: [
    "Benign",
    "Blocked",
    "Attempted",
    "Impact suspected",
    "Impact confirmed",
    "Inconclusive",
  ],
  shop: ["Benign", "Blocked", "Attempted", "Inconclusive"],
  files: ["File linked", "Marker only", "No marker"],
  office: ["Supported", "Undecided", "Review"],
  access: ["Supported", "Undecided", "Review"],
  lab: [],
};
function Lobby() {
  return (
    <div className="rxLobby">
      <div className="rxBanner">
        <div>
          <div className="rxKicker">
            <i /> INTERACTIVE SIMULATIONS
          </div>
          <h1>Hellix Range</h1>
          <p>
            Investigate a transfer, trace a file or teach a model. Choose an
            exercise to put the evidence to the test.
          </p>
          <a className="pSolid" href="#range/bank/tour">
            <Play size={16} fill="currentColor" />
            Start guided tour
          </a>
        </div>
        <Orb range />
      </div>
      <div className="pRow rxIntro">
        <h2>Choose an environment</h2>
        <span>
          <LockKeyhole size={14} />
          Offline · No device capture
        </span>
      </div>
      <div className="rxRooms">
        {order.map((key, i) => {
          const room = rooms[key];
          return (
            <a key={key} href={"#range/" + key} style={theme(key)}>
              <div className="rxIllustration">
                <span>0{i + 1}</span>
                <Illustration room={key} />
              </div>
              <div className="rxInfo">
                <div className="pRow">
                  <strong>{room.name}</strong>
                  <ArrowUpRight size={18} />
                </div>
                <p>{room.intro}</p>
                <small>
                  <Clock3 size={13} />
                  {room.time} <b>·</b>{" "}
                  {key === "lab"
                    ? "2 labeling rounds"
                    : room.options.length + " variations"}
                </small>
              </div>
            </a>
          );
        })}
      </div>
    </div>
  );
}

function Scenario({
  config,
  choose,
  setAmount,
  done,
}: {
  config: Config;
  choose: (v: string) => void;
  setAmount: (n: number) => void;
  done: boolean;
}) {
  const { room: key, choice: c, amount } = config;
  const room = rooms[key];
  const paid = done && c !== "stopped";
  const person = ["known", "team", "recent", "gap", "revoked"].indexOf(c) + 1;
  const team = ["parent", "mutual", "dependent"].includes(c);
  return (
    <div className="rxApp">
      <div className="rxBar">
        <img width="54" height="42" alt="" src={"/art/" + key + ".webp"} />
        {room.name}
        <small>FICTIONAL APP</small>
      </div>
      <div className="rxScreen">
        {key === "bank" && (
          <>
            <div className="rxBalance">
              <span>Available balance</span>
              <strong>{money(50000 - (paid ? amount : 0))}</strong>
              <small>EVERYDAY ACCOUNT · •• 1042</small>
            </div>
            <div className="rxData">
              <span>Transfer to</span>
              <strong>
                {c === "regular" ? "River Studio" : "Valley Trading"}
              </strong>
            </div>
            <label>
              Amount
              <div className="rxAmounts">
                {[1000, 10000].map((n) => (
                  <button
                    key={n}
                    disabled={done}
                    aria-pressed={amount === n}
                    onClick={() => setAmount(n)}
                  >
                    {money(n)}
                  </button>
                ))}
              </div>
            </label>
          </>
        )}
        {key === "shop" && (
          <>
            <div className="rxProduct">
              <div>
                <ShoppingBag size={47} />
              </div>
              <section>
                <small>ORBIT ORIGINALS</small>
                <strong>Everyday tote</strong>
                <span>Forest · 1 item · ₹849</span>
              </section>
            </div>
            <div className="rxData">
              <span>Order review</span>
              <strong>
                {c === "browse"
                  ? "Browsing"
                  : c === "receipt"
                    ? "Completed"
                    : "Skipped"}
              </strong>
            </div>
            <div className="rxData">
              <span>Order total</span>
              <strong>{c === "browse" ? "—" : "₹849"}</strong>
            </div>
          </>
        )}
        {key === "files" && (
          <>
            <div className="rxProduct">
              <div>
                <FileCheck2 size={42} />
              </div>
              <section>
                <small>TRAINING FILE</small>
                <strong>{c === "note" ? "notes.txt" : "training.txt"}</strong>
                <span>Plain text · Never executed</span>
              </section>
            </div>
            <div className="rxData">
              <span>Contents</span>
              <code>
                {c === "note"
                  ? "Parcel training notes"
                  : "HELLIX_SAFE_TRAINING_ARTIFACT"}
              </code>
            </div>
            <div className="rxData">
              <span>Inventory</span>
              <strong>
                {["match", "different"].includes(c)
                  ? "Attached"
                  : "Unavailable"}
              </strong>
            </div>
          </>
        )}
        {key === "access" && (
          <>
            <div className="rxProduct">
              <div>
                <UserRound size={41} />
              </div>
              <section>
                <small>FIRST SIGN-IN</small>
                <strong>Operator {person}</strong>
                <span>New to this environment</span>
              </section>
            </div>
            <div className="rxData">
              <span>Device</span>
              <strong>
                <Monitor size={16} />
                workstation-{person}
              </strong>
            </div>
            <div className="rxData">
              <span>Session</span>
              <strong>First contact</strong>
            </div>
          </>
        )}
        {key === "office" && (
          <>
            <div className="rxInvoice">
              <small>SCHEDULED PAYMENT</small>
              <strong>{money(team ? 1200 : 1000)}</strong>
              <span>Payee · team-7</span>
            </div>
            <div className="rxData">
              <span>Approver</span>
              <strong>operator-1</strong>
            </div>
            <div className="rxData">
              <span>Business check</span>
              <strong>{team ? "Ownership graph" : "Purchase mandate"}</strong>
            </div>
          </>
        )}
        <label>
          Scenario
          <select
            aria-label="Scenario"
            disabled={done}
            value={c}
            onChange={(e) => choose(e.target.value)}
          >
            {room.options.map(([v, name]) => (
              <option key={v} value={v}>
                {name}
              </option>
            ))}
          </select>
        </label>
      </div>
    </div>
  );
}

function Round({
  batch,
  labels,
  submit,
  busy,
}: {
  batch: Flow[];
  labels: boolean[];
  submit: (v: boolean[]) => void;
  busy: boolean;
}) {
  const [marks, set] = useState<Record<string, boolean>>({});
  return (
    <div className="rxBatch">
      <div className="pRow">
        <h2>Label traffic</h2>
        <b>Round {labels.length ? 2 : 1} / 2</b>
      </div>
      <p>
        Mark each row as ordinary or rare. Short bursts sending over 10,000
        bytes are rare in this fictional population.
      </p>
      {batch.map((v) => (
        <div key={v.id} className="rxFlow">
          <div className="pRow">
            <b>{v.id}</b>
            <small>
              Selected for{" "}
              {v.reason === "random" ? "initial sampling" : v.reason}
            </small>
          </div>
          <p>
            {v.sent.toLocaleString()} B sent · {v.received} B received ·{" "}
            {v.packets} packets · {Math.round(v.ms)} ms
          </p>
          <div className="rxAmounts">
            {[false, true].map((val) => (
              <button
                key={String(val)}
                disabled={busy}
                aria-pressed={marks[v.id] === val}
                onClick={() => set({ ...marks, [v.id]: val })}
              >
                {val ? "Rare" : "Ordinary"}
              </button>
            ))}
          </div>
        </div>
      ))}
      <button
        className="pSolid"
        disabled={
          busy || batch.length !== 4 || !batch.every((v) => v.id in marks)
        }
        onClick={() => submit(labels.concat(batch.map((v) => marks[v.id])))}
      >
        {labels.length ? "Lock labels" : "Submit first round"}
        <ArrowRight size={16} />
      </button>
    </div>
  );
}

export function LessonDetails({ lesson: l }: { lesson: Lesson }) {
  return (
    <div className="rxDetails">
      {l.contact && (
        <>
          <h3>Device relationship</h3>
          <div className="rxPath">
            {l.contact.path?.map((k, i) => (
              <span key={i}>
                {i > 0 && <ArrowRight size={14} />}
                {k}
              </span>
            )) ?? "Relationship unresolved"}
          </div>
          <p>
            Binding · {l.contact.binding} · Last change{" "}
            {Math.round(l.contact.age_seconds / 60)} minutes before sign-in
          </p>
          {l.contact.timeline.map((row, i) => (
            <div key={i} className="rxData">
              <span>{row.action}</span>
              <code>{row.at.slice(0, 16).replace("T", " ")} UTC</code>
            </div>
          ))}
          {Object.entries(l.contact.checks).map(([k, v]) => (
            <div key={k} className="rxData">
              <span>{k}</span>
              <strong>{v}</strong>
            </div>
          ))}
        </>
      )}
      {l.steps && (
        <>
          <h3>Approval checks</h3>
          {l.steps.map((s) => (
            <div className="rxData" key={s.check}>
              <span>
                {s.check}
                <small>{s.reason}</small>
              </span>
              <strong>{s.decision}</strong>
            </div>
          ))}
        </>
      )}
      {l.graph?.links?.length ? (
        <details open>
          <summary>Organization links</summary>
          {l.graph.links.map((v, i) => (
            <div className="rxData" key={i}>
              <span>{v.subject}</span>
              <ArrowRight size={14} />
              <strong>{v.parent}</strong>
            </div>
          ))}
        </details>
      ) : null}
      {l.score && (
        <>
          <h3>Independent audit</h3>
          <p>
            {l.score.held} held out · {l.score.candidates} candidates ·{" "}
            {l.score.audit} audited · {l.score.review} released for review
          </p>
          <p>
            {l.score.release
              ? "The audit permitted advisory review."
              : "The audit withheld review suggestions."}{" "}
            This exercise cannot confirm an attack.
          </p>
          {l.score.answers.map((a) => (
            <div key={a.id} className="rxData">
              <code>{a.id}</code>
              <span>{a.label ? "Rare" : "Ordinary"}</span>
              <strong>
                {a.label === a.expected
                  ? "Correct"
                  : "Expected " + (a.expected ? "rare" : "ordinary")}
              </strong>
            </div>
          ))}
        </>
      )}
      {l.conflicts.map((c) => (
        <p key={c}>{c}</p>
      ))}
    </div>
  );
}
function Verdict({
  config,
  receipt,
  pick,
  first,
}: {
  config: Config;
  receipt: Receipt;
  pick: string;
  first?: string;
}) {
  const r = receipt.report,
    l = r.lesson;
  return (
    <section className="rxResult pCard" aria-live="polite">
      <div className="pRow">
        <small>SIMULATION RESULT</small>
        {pick && (
          <span className="pTag">
            {pick === l.headline ? "Prediction matched" : "You chose " + pick}
          </span>
        )}
      </div>
      <h2>{l.headline}</h2>
      <p>{l.reason}</p>
      {l.headline !== r.outcome && (
        <p>
          <strong>Attack outcome · {r.outcome}.</strong> {r.agent.summary}
        </p>
      )}
      {first && (
        <p className="rxChange">
          First result · {first} <ArrowRight size={15} /> {l.headline}
        </p>
      )}
      <div className="rxPath">
        {l.refs.map((id) => (
          <code key={id}>{id}</code>
        ))}
      </div>
      <LessonDetails lesson={l} />
      {l.headline === "Impact confirmed" && (
        <details open>
          <summary>Verification checks</summary>
          {Object.entries(l.checks).map(([k, v]) => (
            <div key={k} className="rxData">
              <span>{k}</span>
              <strong>{v ? "Passed" : "Missing"}</strong>
            </div>
          ))}
        </details>
      )}
      {r.ecosystem.imports.length > 0 && (
        <div>
          <h3>File analysis</h3>
          <p>
            {r.ecosystem.shared_files.length} shared file digests ·{" "}
            {r.ecosystem.matches.length} local rule matches
          </p>
          {r.ecosystem.imports.map((row) => (
            <div className="rxData" key={row.slot}>
              <span>{row.tool}</span>
              <strong>{row.state}</strong>
            </div>
          ))}
          {r.ecosystem.matches.map((h) => (
            <p key={h.rule}>{h.title}</p>
          ))}
        </div>
      )}
      {r.warnings.map((w) => (
        <p key={w}>{w}</p>
      ))}
      <div className="pActions">
        <a href={"#report/" + receipt.id} className="pSolid">
          Open in Protect <ArrowRight size={15} />
        </a>
        <a href={"#studio/" + receipt.id + "/" + r.case + "/desk"}>
          Inspect in Studio <ArrowUpRight size={16} />
        </a>
        <a href={"#studio/" + receipt.id + "/" + r.case + "/lab"}>
          <FlaskConical size={16} />
          Research lab · {rangeStudy(config)}
          <ArrowUpRight size={15} />
        </a>
      </div>
      <details>
        <summary>Pipeline map · {r.stages.length} stages</summary>
        <Architecture rows={r.stages} />
      </details>
    </section>
  );
}

function Exercise({
  room: key,
  saved,
  tour,
  active,
  onSaved,
}: {
  room: Room;
  saved?: string;
  tour: boolean;
  active: boolean;
  onSaved: () => void;
}) {
  const room = rooms[key];
  const [config, set] = useState<Config>({
    room: key,
    choice: room.options[0][0],
    amount: 10000,
    labels: [],
    omit: [],
  });
  const [armed, arm] = useState(false),
    [batch, setBatch] = useState<Flow[]>([]);
  const [preview, show] = useState<Preview>(),
    [count, reveal] = useState(0),
    [playing, play] = useState(false);
  const [receipt, finish] = useState<Receipt>(),
    [pick, predict] = useState(""),
    [baseline, remember] = useState("");
  const [busy, wait] = useState(false),
    [error, fail] = useState("");
  const [phases, track] = useState<Phase[]>([]);
  const [explain, teach] = useState(true);
  const path = "#range/" + key + (tour ? "/tour" : "/play");
  const abort = useRef(new AbortController());
  useEffect(() => {
    if (!saved) return;
    wait(true);
    call<{
      config: Config;
      preview: Preview;
      receipt: Receipt;
      baseline: string;
    }>("resume", { id: saved })
      .then((res) => {
        if (abort.current.signal.aborted) return;
        if (res.config.room !== key)
          throw Error("This simulation belongs to another environment.");
        set(res.config);
        arm(true);
        show(res.preview);
        reveal(res.preview.events.length);
        remember(res.baseline);
        finish(res.receipt);
      })
      .catch((e) => fail(String(e)))
      .finally(() => wait(false));
  }, [saved, key]);
  useEffect(() => () => abort.current.abort(), []);
  useEffect(() => {
    if (!preview || !playing) return;
    if (count >= preview.events.length) {
      play(false);
      return;
    }
    const timer = setTimeout(() => reveal((n) => n + 1), 650);
    return () => clearTimeout(timer);
  }, [preview, count, playing]);
  const stage = receipt ? 3 : preview ? 2 : armed ? 1 : 0;
  const complete = preview && count === preview.events.length;
  const next = order[order.indexOf(key) + 1];
  const disabled = busy || active;
  const action =
    key === "shop" && config.choice === "browse"
      ? "View catalogue"
      : room.action;
  async function guard(fn: () => Promise<void>) {
    if (disabled) return;
    wait(true);
    fail("");
    try {
      await fn();
    } catch (e) {
      if (!abort.current.signal.aborted) fail(String(e));
    } finally {
      wait(false);
    }
  }
  async function labels(v: boolean[]) {
    const res = await call<{ batch: Flow[] }>("labels", { labels: v });
    setBatch(res.batch);
    set({ ...config, labels: v });
  }
  function start() {
    void guard(async () => {
      if (key === "lab") await labels([]);
      arm(true);
    });
  }
  function collect(v: Config) {
    void guard(async () => {
      if (key === "lab" && v.labels.length === 4) {
        await labels(v.labels);
        return;
      }
      const data = await call<Preview>("preview", v);
      set(v);
      show(data);
      reveal(
        window.matchMedia("(prefers-reduced-motion: reduce)").matches
          ? data.events.length
          : 1,
      );
      play(true);
    });
  }
  function analyze(omit: string[]) {
    void guard(async () => {
      track([]);
      const entry = { ...config, omit };
      const result = await streamRun<Receipt>(
        entry,
        abort.current.signal,
        track,
        "range",
      );
      if (!omit.length && result.report.snapshot !== preview?.snapshot)
        throw Error("The evidence changed. Reset this exercise.");
      if (!baseline) remember(result.report.lesson.headline);
      set(entry);
      finish(result);
      history.replaceState(null, "", path + "/" + result.id);
      onSaved();
      if (window.innerWidth < 800)
        document
          .querySelector(".rxWorkbench")
          ?.scrollIntoView({ block: "start" });
    });
  }
  function reset() {
    history.replaceState(null, "", path);
    set({
      room: key,
      choice: room.options[0][0],
      amount: 10000,
      labels: [],
      omit: [],
    });
    play(false);
    arm(false);
    setBatch([]);
    show(undefined);
    reveal(0);
    finish(undefined);
    predict("");
    remember("");
    track([]);
    fail("");
    teach(true);
  }
  const guide =
    stage === 0
      ? key === "lab"
        ? "Start the simulation, then label two sets of four flows."
        : "Choose a variation below, then start the simulation. Only fictional records will be used."
      : stage === 1
        ? key === "lab"
          ? "Select a label for every flow. The next four examples depend on your first four choices."
          : "Use the fictional app. Watch the signed records arrive in order."
        : stage === 2
          ? "Read the timeline. Predict the result or skip the prediction, then stop and investigate."
          : room.lesson;
  return (
    <div className="rxPlay" style={theme(key)}>
      <div className="pRow rxCrumb">
        <a href="#range">
          <ArrowLeft size={15} />
          All environments
        </a>
        <div className="pActions">
          <button onClick={() => teach(!explain)}>
            <GraduationCap size={18} />
            {explain ? "Hide guide" : "Show guide"}
          </button>
          <button disabled={busy} onClick={reset}>
            <RotateCcw size={15} />
            Reset
          </button>
        </div>
      </div>
      <div className="pRow rxTitle">
        <h1>{room.title}</h1>
        <span className="pTag">
          {tour ? "Guide " + (order.indexOf(key) + 1) + " / 6 · " : ""}
          Simulation only
        </span>
      </div>
      <ol className="rxSteps">
        {stages.map((s, i) => (
          <li
            key={s}
            aria-current={stage === i ? "step" : undefined}
            data-past={stage > i}
          >
            <i>{stage > i ? <Check size={15} /> : i + 1}</i>
            {s}
          </li>
        ))}
      </ol>
      {explain && (
        <div className="rxGuide">
          <CircleHelp size={19} />
          <div>
            <strong>
              {stage === 3 ? "Explain it to the evaluator" : "Your next step"}
            </strong>
            <p>{guide}</p>
          </div>
        </div>
      )}
      {active && (
        <p className="pNotice">
          Stop live monitoring before starting a simulation.
        </p>
      )}
      {error && (
        <p className="pNotice" role="alert">
          {error}
        </p>
      )}
      <div className="rxWorkbench">
        <div className="rxColumn">
          {busy && phases.length > 0 ? (
            <section className="pCard">
              <h2>
                <Workflow size={18} />
                Investigating…
              </h2>
              <Architecture rows={phases} />
            </section>
          ) : receipt ? (
            <Verdict
              config={config}
              receipt={receipt}
              pick={config.omit.length ? "" : pick}
              first={config.omit.length ? baseline : undefined}
            />
          ) : (
            <section className="rxDevice">
              {key === "lab" ? (
                armed && !preview ? (
                  <Round
                    key={batch[0]?.id}
                    labels={config.labels}
                    batch={batch}
                    submit={(v) => collect({ ...config, labels: v })}
                    busy={disabled}
                  />
                ) : (
                  <div className="rxLab">
                    <Illustration room="lab" />
                    <h2>
                      {preview
                        ? "Eight labels locked"
                        : "A new traffic population"}
                    </h2>
                    <p>512 synthetic flows · 256 held out · 8 pilot labels</p>
                    <p>
                      {preview
                        ? "Check the activity record, then run the independent audit."
                        : "Choose two batches of labels for a local learning model. No examples are taken from your device."}
                    </p>
                  </div>
                )
              ) : (
                <Scenario
                  config={config}
                  done={!!preview || busy}
                  choose={(choice) => set({ ...config, choice })}
                  setAmount={(amount) => set({ ...config, amount })}
                />
              )}
              {!armed ? (
                <button
                  className="rxAction"
                  disabled={disabled}
                  onClick={start}
                >
                  <Play size={17} fill="currentColor" />
                  Start simulation
                </button>
              ) : !preview && key !== "lab" ? (
                <button
                  className="rxAction"
                  disabled={disabled}
                  onClick={() => collect(config)}
                >
                  {action}
                  <ArrowRight size={16} />
                </button>
              ) : preview ? (
                <div className="rxDone">
                  <CheckCheck size={18} />
                  Action recorded · Fictional environment
                </div>
              ) : null}
            </section>
          )}
          {armed && !receipt && (
            <button className="rxDiscard" disabled={busy} onClick={reset}>
              <Trash2 size={15} />
              Discard simulation
            </button>
          )}
          {receipt && (
            <div className="pRow rxAfter">
              <button
                className="pOutline"
                disabled={busy}
                onClick={() => {
                  reset();
                  set({ ...config, labels: [], omit: [] });
                }}
              >
                Replay variation
              </button>
              <a
                href={
                  next ? "#range/" + next + (tour ? "/tour" : "") : "#range"
                }
              >
                {next ? "Next · " + rooms[next].name : "Finish tour"}
                <ArrowRight size={17} />
              </a>
            </div>
          )}
        </div>
        <section className="pCard rxLog">
          <div className="pRow">
            <h2>
              <Radio size={20} />
              Evidence timeline
            </h2>
            <span className="pTag">
              {receipt
                ? "Frozen"
                : preview
                  ? count + " / " + preview.events.length
                  : armed
                    ? "Listening"
                    : "Standby"}
            </span>
          </div>
          {!preview ? (
            <div className="rxWaiting">
              <div>
                <Radio size={35} />
              </div>
              <strong>
                {armed ? "Waiting for your action" : "Ready for a replay"}
              </strong>
              <p>
                {armed
                  ? "Complete the action in the fictional app to receive its evidence."
                  : "The timeline will show what each source recorded and whether its signature verifies."}
              </p>
            </div>
          ) : (
            <>
              {preview.prior > 0 && (
                <p>
                  {preview.prior} earlier records provide signed session
                  history. Studio includes those records.
                </p>
              )}
              {preview.attachments > 0 && (
                <p>
                  {preview.attachments} linked reports or local file checks in
                  the original replay.
                </p>
              )}
              {!complete && (
                <div className="pActions rxControls">
                  <button onClick={() => play(!playing)}>
                    {playing ? <Pause size={15} /> : <Play size={15} />}
                    {playing ? "Pause" : "Play"}
                  </button>
                  <button
                    onClick={() => {
                      play(false);
                      reveal((v) => Math.min(v + 1, preview.events.length));
                    }}
                  >
                    Step
                  </button>
                  <button
                    onClick={() => {
                      play(false);
                      reveal(preview.events.length);
                    }}
                  >
                    <SkipForward size={15} />
                    Show all
                  </button>
                </div>
              )}
              <div className="rxRecords" aria-live="polite">
                {preview.events.slice(0, count).map((e) => {
                  const removed = config.omit.includes(e.id);
                  return (
                    <div
                      key={e.id}
                      className={"rxRecord" + (removed ? " removed" : "")}
                    >
                      <details>
                        <summary>
                          <div>
                            <div className="rxMeta">
                              <span>{e.source}</span>
                              <code>{e.at.slice(11, 19)}</code>
                              {removed ? (
                                <b>Withheld</b>
                              ) : (
                                <b>
                                  <ShieldCheck size={13} />
                                  {e.verification}
                                </b>
                              )}
                            </div>
                            <p>{e.detail}</p>
                            <small>
                              {e.id}{" "}
                              {receipt?.report.lesson.refs.includes(e.id)
                                ? "· Cited"
                                : ""}
                            </small>
                          </div>
                          <ChevronDown size={14} />
                        </summary>
                        <div className="rxFacts">
                          Signing domain · {e.domain || "Unknown"}
                          <br />
                          Actor · {e.principal || "Unspecified"}
                          <br />
                          Action · {e.operation || e.kind}
                        </div>
                      </details>
                      {receipt && preview.events.length > 1 && (
                        <button
                          className="rxToggle"
                          disabled={
                            disabled ||
                            (!removed &&
                              config.omit.length >= preview.events.length - 1)
                          }
                          aria-label={
                            (removed ? "Restore " : "Withhold ") + e.id
                          }
                          onClick={() =>
                            analyze(
                              removed
                                ? config.omit.filter((id) => id !== e.id)
                                : [...config.omit, e.id],
                            )
                          }
                        >
                          {removed ? "Restore" : "Withhold"}
                        </button>
                      )}
                    </div>
                  );
                })}
              </div>
              {complete && !receipt && (
                <>
                  {key !== "lab" && (
                    <label>
                      Predict the finding · Optional
                      <select
                        aria-label="Prediction"
                        value={pick}
                        onChange={(e) => predict(e.target.value)}
                      >
                        <option value="">Skip prediction</option>
                        {choices[key].map((v) => (
                          <option key={v}>{v}</option>
                        ))}
                      </select>
                    </label>
                  )}
                  <button
                    className="rxAction"
                    disabled={disabled}
                    onClick={() => analyze([])}
                  >
                    <Square size={14} fill="currentColor" />
                    {busy ? "Investigating…" : "Stop & investigate"}
                  </button>
                </>
              )}
              {receipt && preview.events.length > 1 && (
                <div className="rxChallenge">
                  <h3>Change the evidence</h3>
                  <p>
                    Withhold a record to run the verifier again. The original
                    simulation stays in History.
                  </p>
                  {config.omit.length > 0 && (
                    <button
                      className="pOutline"
                      disabled={disabled}
                      onClick={() => analyze([])}
                    >
                      Restore all records
                    </button>
                  )}
                </div>
              )}
            </>
          )}
          <div className="rxPrivacy">
            <LockKeyhole size={14} />
            Offline simulation. Completed runs are saved in local History. Reset
            clears this exercise.
          </div>
        </section>
      </div>
    </div>
  );
}

export default function Range({
  route,
  active,
  onSaved,
}: {
  route: string;
  active: boolean;
  onSaved: () => void;
}) {
  const [, slug, tour, saved] = route.split("/");
  const key = order.find((k) => k === slug);
  useEffect(() => {
    document.title =
      "Hellix Range · " + (key ? rooms[key].name : "Simulations");
    return () => {
      document.title = "Hellix Protect";
    };
  }, [key]);
  return key ? (
    <Exercise
      room={key}
      key={route}
      saved={saved}
      tour={tour === "tour"}
      active={active}
      onSaved={onSaved}
    />
  ) : (
    <Lobby />
  );
}
