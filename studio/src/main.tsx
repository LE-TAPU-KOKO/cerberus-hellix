import RecoveryPanel from "./RecoveryPanel";
import {
  Suspense,
  lazy,
  useState,
  useEffect,
  useRef,
  type ReactNode,
} from "react";
import { createRoot } from "react-dom/client";
import {
  FolderOpen,
  Workflow,
  Radio,
  Server,
  Search,
  Upload,
  FlaskConical,
  Sun,
  Moon,
  Shield,
  FileJson,
  Download,
  ScanSearch,
  ChevronRight,
  X,
  RotateCcw,
  ArrowUpRight,
} from "lucide-react";
import {
  type Report,
  type Observation,
  type Trial,
  send,
  time,
  tones,
  download,
} from "./domain";
import { Workspace, Updates, type Snapshot } from "./Workspace";
import { ContactStudy } from "./ContactStudy";
const examples = {
  general: ["/api/demo", "Sample dataset"],
  identity: ["/api/identity-demo", "Identity sample"],
  cold: ["/api/identity-demo", "Cold-start sample"],
  context: ["/api/context-demo", "Verified context sample"],
  verify: ["/api/select-demo", "Selective verification sample"],
  contact: ["/api/contact-demo", "First contact sample"],
  intent: ["/api/intent-demo", "Action intent sample"],
  limited: ["/api/recovery-demo", "Few-label sample"],
  resolution: ["/api/recovery-demo", "Decision recovery sample"],
  adaptive: ["/api/recovery-demo", "Adaptive trust sample"],
  recovery: ["/api/recovery-demo", "Recovery sample"],
  transparency: ["/api/transparency-demo", "Transparency sample"],
  lineage: ["/api/lineage-demo", "Provenance sample"],
  coordination: ["/api/coordination-demo", "Coordination sample"],
  legitimacy: ["/api/legitimacy-demo", "Purchase legitimacy sample"],
  business: ["/api/business-demo", "Business intent sample"],
} as const;
const Pipeline = lazy(() => import("./Pipeline"));
const RareStudy = lazy(() => import("./RareStudy"));
const LimitedStudy = lazy(() => import("./LimitedStudy"));
const ResolutionStudy = lazy(() => import("./ResolutionStudy"));
const AdaptiveStudy = lazy(() => import("./AdaptiveStudy"));
const RecoveryStudy = lazy(() => import("./RecoveryStudy"));
const TransparencyStudy = lazy(() => import("./TransparencyStudy"));
const LineageStudy = lazy(() => import("./LineageStudy"));
const CoordinationStudy = lazy(() => import("./CoordinationStudy"));
const LegitimacyStudy = lazy(() => import("./LegitimacyStudy"));
const BusinessStudy = lazy(() => import("./BusinessStudy"));
const IntentStudy = lazy(() => import("./IntentStudy"));
const DomainStudy = lazy(() =>
  import("./DomainStudy").then((m) => ({ default: m.DomainStudy })),
);
import { SelectStudy } from "./SelectStudy";
import { ContextStudy } from "./ContextStudy";
import { ColdStudy } from "./ColdStudy";
import { BehaviorStudy } from "./BehaviorStudy";
import { Transfer } from "./Transfer";
import { Services } from "./Services";
import { ModelLab } from "./Review";
import { Experiment } from "./Experiment";
import { CaseView, EvidenceRow, Status } from "./CaseView";
import "@fontsource-variable/manrope";
import "@fontsource/ibm-plex-mono/latin-400.css";
import "./style.css";

function Modal({
  title,
  children,
  close,
}: {
  title: string;
  children: ReactNode;
  close: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    ref.current?.showModal();
  }, []);
  return (
    <dialog
      ref={ref}
      onCancel={close}
      onClick={(e) => {
        if (e.target === ref.current) close();
      }}
      aria-label={title}
    >
      <div className="modal">
        <div className="line">
          <h2>{title}</h2>
          <button className="default" aria-label="Close" onClick={close}>
            <X size={16} />
          </button>
        </div>
        {children}
      </div>
    </dialog>
  );
}
import { rangeStudy } from "./rangeStudy";
function Lab({
  initial,
  limited,
  resolution,
  adaptive,
  recovery,
  transparency,
  lineage,
  coordination,
  legitimacy,
  business,
  intent,
  contact,
  verify,
  context,
  cold,
  identity,
  raw,
  sample,
  report,
}: {
  raw: string;
  sample: boolean;
  report: Report;
  initial: string;
  limited: () => void;
  resolution: () => void;
  adaptive: () => void;
  recovery: () => void;
  transparency: () => void;
  lineage: () => void;
  coordination: () => void;
  legitimacy: () => void;
  business: () => void;
  intent: () => void;
  contact: () => void;
  verify: () => void;
  context: () => void;
  cold: () => void;
  identity: () => void;
}) {
  const [mode, setMode] = useState(initial);
  return (
    <>
      <div className="modes">
        {[
          "Source removal",
          "Detection models",
          "URL experiment",
          "Transfer study",
          "Behavior",
          "Cold start",
          "Verified context",
          "Selective verification",
          "Domain shift",
          "First contact",
          "Action intent",
          "Business intent",
          "Legitimacy",
          "Coordination",
          "Provenance",
          "Transparency",
          "Recovery",
          "Adaptive trust",
          "Decision recovery",
          "Few labels",
          "Rare attacks",
        ].map((k) => (
          <button
            className="default"
            key={k}
            aria-pressed={mode === k}
            onClick={() => setMode(k)}
          >
            {k}
          </button>
        ))}
      </div>
      {mode === "Source removal" ? (
        <Sensitivity raw={raw} sample={sample} />
      ) : mode === "Detection models" ? (
        <ModelLab model={report.model} />
      ) : mode === "Transfer study" ? (
        <Transfer />
      ) : mode === "Behavior" ? (
        <BehaviorStudy load={identity} />
      ) : mode === "Cold start" ? (
        <ColdStudy sample={cold} />
      ) : mode === "Verified context" ? (
        <ContextStudy sample={context} />
      ) : mode === "Selective verification" ? (
        <SelectStudy sample={verify} />
      ) : mode === "Domain shift" ? (
        <Suspense fallback={<p>Loading transfer results…</p>}>
          <DomainStudy sample={verify} />
        </Suspense>
      ) : mode === "First contact" ? (
        <ContactStudy sample={contact} />
      ) : mode === "Rare attacks" ? (
        <Suspense fallback={<p>Loading label experiments...</p>}>
          <RareStudy />
        </Suspense>
      ) : mode === "Few labels" ? (
        <Suspense fallback={<p>Loading flow studies...</p>}>
          <LimitedStudy sample={limited} />
        </Suspense>
      ) : mode === "Decision recovery" ? (
        <Suspense fallback={<p>Loading calibration...</p>}>
          <ResolutionStudy sample={resolution} />
        </Suspense>
      ) : mode === "Adaptive trust" ? (
        <Suspense fallback={<p>Loading source audits...</p>}>
          <AdaptiveStudy sample={adaptive} />
        </Suspense>
      ) : mode === "Recovery" ? (
        <Suspense fallback={<p>Loading recovery study…</p>}>
          <RecoveryStudy sample={recovery} />
        </Suspense>
      ) : mode === "Transparency" ? (
        <Suspense fallback={<p>Loading log checks…</p>}>
          <TransparencyStudy sample={transparency} />
        </Suspense>
      ) : mode === "Provenance" ? (
        <Suspense fallback={<p>Loading authority checks…</p>}>
          <LineageStudy sample={lineage} />
        </Suspense>
      ) : mode === "Coordination" ? (
        <Suspense fallback={<p>Loading trust networks…</p>}>
          <CoordinationStudy sample={coordination} />
        </Suspense>
      ) : mode === "Legitimacy" ? (
        <Suspense fallback={<p>Loading corroboration study…</p>}>
          <LegitimacyStudy sample={legitimacy} />
        </Suspense>
      ) : mode === "Business intent" ? (
        <Suspense fallback={<p>Loading business checks…</p>}>
          <BusinessStudy sample={business} />
        </Suspense>
      ) : mode === "Action intent" ? (
        <Suspense fallback={<p>Loading action results…</p>}>
          <IntentStudy sample={intent} />
        </Suspense>
      ) : (
        <Experiment />
      )}
    </>
  );
}
function Sensitivity({ raw, sample }: { raw: string; sample: boolean }) {
  const [result, setResult] = useState<{
    trials: Trial[];
    digest: string;
    policy: string;
  }>();
  const [error, setError] = useState("");
  useEffect(() => {
    const ctrl = new AbortController();
    send<{ trials: Trial[]; digest: string; policy: string }>(
      raw,
      true,
      ctrl.signal,
      sample,
    )
      .then(setResult)
      .catch((e) => {
        if (!ctrl.signal.aborted) setError(e.message);
      });
    return () => ctrl.abort();
  }, [raw, sample]);
  if (!result) return <p>{error || "Running source comparisons…"}</p>;
  return (
    <section className="panel lab">
      <div className="line">
        <h2>Source removal experiment</h2>
        <button
          className="default"
          onClick={() =>
            download("hellix-trials.json", JSON.stringify(result, null, 2))
          }
        >
          <Download size={16} />
          Export results
        </button>
      </div>
      <p>
        Each row reruns the same policy on this dataset. Changed counts
        decisions that differ among remaining cases. Absent counts cases with no
        visible evidence.
      </p>
      <div className="table">
        <table>
          <thead>
            <tr>
              <th>Evidence available</th>
              {Object.keys(tones).map((k) => (
                <th key={k}>{k}</th>
              ))}
              <th>Changed</th>
              <th>Absent</th>
            </tr>
          </thead>
          <tbody>
            {result.trials.map((t) => (
              <tr key={t.name}>
                <th>{t.name}</th>
                {Object.keys(tones).map((k) => (
                  <td key={k} className={t.counts[k] ? tones[k] : ""}>
                    {t.counts[k]}
                  </td>
                ))}
                <td>{t.changed}</td>
                <td>{t.absent}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p>
        This experiment measures sensitivity to missing evidence. Accuracy
        requires independently verified outcomes.
      </p>
      <div className="eyebrow">
        {result.policy} · SHA-256 {result.digest}
      </div>
    </section>
  );
}
const Protect = lazy(() => import("./Protect"));
function LiveBanner() {
  const [running, setRunning] = useState(false);
  useEffect(() => {
    let closed = false;
    const check = async () => {
      try {
        const res = await fetch("/api/protect/live");
        if (res.ok) {
          const live = await res.json();
          if (!closed) setRunning(!!live.active);
        }
      } catch {
        /* Keep the last known state while offline. */
      }
    };
    void check();
    const timer = setInterval(check, 4000);
    return () => {
      closed = true;
      clearInterval(timer);
    };
  }, []);
  return running ? (
    <a href="#protect" className="protectNotice">
      <Radio size={17} />
      Protect is monitoring this device · Return to capture controls
      <ChevronRight size={15} />
    </a>
  ) : null;
}
function App() {
  const [, protectID, focus, desk] = location.hash.split("/");
  const [light, setLight] = useState(false);
  const [page, setPage] = useState("Investigations");
  const [data, setData] = useState<{
    exercise?: { choice: string; room: string; focus: string; omit: string[] };
    artifacts?: import("./Ecosystem").Attachment[];
    flows?: object;
    report: Report;
    raw: string;
    name: string;
    feed?: string;
    revision?: number;
    sample: boolean;
  }>();
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState("");
  const [service, setService] = useState("");
  const [selected, setSelected] = useState("");
  const [modal, setModal] = useState<"import" | Observation | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [shown, setShown] = useState(50);
  const file = useRef<HTMLInputElement>(null);
  function clear() {
    setQuery("");
    setFilter("");
    setService("");
    setShown(50);
  }
  async function reopen(item: Snapshot, name: string, feed?: string) {
    setBusy(true);
    try {
      const report = await send<Report>(
        item.raw,
        false,
        undefined,
        item.sample,
      );
      report.settings = item.report;
      const index =
        feed && feed === data?.feed
          ? report.cases.findIndex((c) => c.id === selected)
          : -1;
      setData({
        report,
        raw: item.raw,
        sample: item.sample,
        name: (feed ? "Feed · " : "Saved · ") + name,
        feed,
        revision: item.revision,
      });
      setSelected(report.cases[Math.max(index, 0)].id);
      clear();
      setShown(Math.max(50, index + 1));
      setError(
        item.report?.outcome && item.report.outcome !== report.cases[0].verdict
          ? "Verification changed since this snapshot. Saved outcome · " +
              item.report.outcome
          : "",
      );
      setPage("Investigations");
    } finally {
      setBusy(false);
    }
  }
  async function load(
    input?: File[],
    sample: keyof typeof examples = "general",
  ) {
    const cold = sample === "cold";
    const [url, title] = examples[sample];
    setBusy(true);
    setError("");
    try {
      if (
        input &&
        (input.length > 32 ||
          input.reduce((n, f) => n + f.size, 0) > 5 * 1024 * 1024)
      )
        throw Error("Import up to 32 files totaling 5 MiB.");
      let raw = input
        ? (
            await Promise.all(
              input.map(async (f) => {
                if (/\.har$/i.test(f.name)) {
                  if (input.length !== 1)
                    throw Error("Open one HAR file at a time.");
                  const converted = await fetch("/api/har", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: f,
                  });
                  const result = await converted.json();
                  if (!converted.ok)
                    throw Error(result.detail || "Unable to import HAR.");
                  return result.raw as string;
                }
                const text = new TextDecoder("utf8", { fatal: true }).decode(
                  await f.arrayBuffer(),
                );
                if (input.length > 1) {
                  const lines = text.split(/\r?\n/).filter((s) => s.trim());
                  if (!lines.length) throw Error("An input file is empty.");
                  for (const line of lines) {
                    let row;
                    try {
                      row = JSON.parse(line);
                    } catch {
                      throw Error("A file has invalid JSON Lines.");
                    }
                    if (!row?.kind || !row.transaction)
                      throw Error(
                        "Multi-file imports require native Hellix records in one transaction namespace.",
                      );
                  }
                }
                return text;
              }),
            )
          ).join("\n")
        : await (await fetch(url)).text();
      if (cold)
        raw = raw
          .trim()
          .split(/\r?\n/)
          .filter((line) => {
            const e = JSON.parse(line);
            return e.principal !== "sam" || e.id === "I-118";
          })
          .join("\n");
      const report = await send<Report>(raw, false, undefined, !input);
      setData({
        raw,
        report,
        name: input
          ? input.length === 1
            ? input[0].name
            : input.length + " native files"
          : title,
        sample: !input,
      });
      setSelected(
        sample === "resolution" || sample === "limited"
          ? "STEP-Y-3-1"
          : sample === "recovery" || sample === "adaptive"
            ? "STEP-Y-0-1"
            : sample === "transparency"
              ? "STEP-Z-0-1"
              : sample === "lineage"
                ? "STEP-N-0-1"
                : sample === "coordination"
                  ? "STEP-O-1-1"
                  : sample === "legitimacy"
                    ? "STEP-L-1-1"
                    : sample === "business"
                      ? "STEP-B-1-1"
                      : sample === "intent"
                        ? "STEP-T-1-2"
                        : sample !== "general"
                          ? report.cases.at(-1)!.id
                          : report.cases[0].id,
      );
      clear();
      setPage("Investigations");
      setModal(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unable to load evidence.");
    } finally {
      setBusy(false);
    }
  }
  useEffect(() => {
    document.title = "Cerberus Hellix · Studio";
    if (!protectID) {
      void load();
      return;
    }
    async function fromProtect() {
      try {
        const response = await fetch(
          "/api/protect/" + encodeURIComponent(protectID),
        );
        if (!response.ok)
          throw Error(
            "Session unavailable. Return to Protect to select another.",
          );
        const doc = await response.json();
        const sample = doc.mode === "demo";
        const report = await send<Report>(doc.raw, false, undefined, sample);
        if (doc.result && report.digest !== doc.result.snapshot)
          throw Error("Session digest changed.");
        setData({
          report,
          raw: doc.raw,
          exercise: doc.exercise,
          artifacts: doc.artifacts,
          flows: doc.flows,
          sample,
          name: doc.exercise
            ? "Protect · Simulation · " + doc.label
            : sample
              ? "Protect · Simulation"
              : "Protect · " + doc.label,
        });
        setSelected(focus || doc.result?.case || report.cases[0].id);
        setShown(report.cases.length);
        if (desk === "desk") setPage("AI desk");
        if (desk === "lab") setPage("Research lab");
      } catch (e) {
        setError(String(e));
      }
    }
    void fromProtect();
  }, []);
  const all = data?.report.cases || [];
  const matches = (value: string) =>
    value.toLowerCase().includes(query.toLowerCase().trim());
  const cases = all.filter(
    (c) =>
      (!service || c.events.some((e) => e.service === service)) &&
      (!filter || c.verdict === filter) &&
      (matches(c.id + " " + c.service) ||
        c.events.some((e) => matches(e.id + " " + e.detail))),
  );
  const active = cases.find((c) => c.id === selected) || cases[0];
  useEffect(() => {
    if (page === "Investigations")
      document
        .querySelector('.caseItem[aria-pressed="true"]')
        ?.scrollIntoView({ block: "nearest", inline: "nearest" });
  }, [active?.id, page]);
  const explorer = page === "Evidence";
  const events = explorer
    ? all
        .flatMap((c) => c.events)
        .filter((e) =>
          matches(
            [
              e.id,
              e.service,
              e.transaction,
              e.kind,
              e.source,
              e.detail,
              e.trace,
              e.principal,
              e.origin,
              e.operation,
              e.resource,
            ].join(" "),
          ),
        )
        .sort((a, b) => a.at.localeCompare(b.at))
    : [];
  const total = all.reduce((n, c) => n + c.events.length, 0);
  const search = (
    <label className="search">
      <Search size={16} />
      <input
        aria-label="Search"
        type="search"
        value={query}
        placeholder={
          explorer ? "Search events, principals and origins" : "Search cases"
        }
        onChange={(e) => {
          setQuery(e.target.value);
          setShown(50);
        }}
      />
    </label>
  );
  return (
    <div className={light ? "app light" : "app"}>
      <header>
        <div className="bar">
          <div className="brand">
            <img src="/mark.svg" alt="" />
            Hellix <span>Studio</span>
          </div>
          <nav>
            {(
              [
                ["Investigations", FolderOpen],
                ["AI desk", Workflow],
                ["Evidence", ScanSearch],
                ["Services", Server],
                ["Research lab", FlaskConical],
                ["Workspace", Radio],
              ] as const
            ).map(([name, I]) => (
              <button
                key={name}
                aria-current={page === name ? "page" : undefined}
                onClick={() => {
                  clear();
                  setPage(name);
                }}
              >
                <I size={17} />
                {name}
              </button>
            ))}
          </nav>
          <div className="tools">
            <a className="toProtect" href="#range">
              Range
            </a>
            <a
              className="toProtect"
              href={protectID ? "#report/" + protectID : "#protect"}
            >
              <Shield size={15} />
              Protect
            </a>
            <button
              className="subtle"
              aria-label="Switch theme"
              onClick={() => setLight(!light)}
            >
              {light ? <Moon size={18} /> : <Sun size={18} />}
            </button>
          </div>
        </div>
      </header>
      <LiveBanner />
      <main>
        <div className="top">
          <div>
            <h1>{page}</h1>
            <div className="meta">
              <span className={data?.sample ? "sample" : ""}>{data?.name}</span>{" "}
              · {all.length.toLocaleString()} cases · {total.toLocaleString()}{" "}
              events
            </div>
          </div>
          <button
            className="primary"
            disabled={busy}
            onClick={() => {
              setError("");
              setModal("import");
            }}
          >
            <Upload size={16} />
            Import evidence
          </button>
        </div>
        {data?.feed && data.revision && page !== "Workspace" && (
          <div className="feedRefresh">
            <Updates feed={data.feed} revision={data.revision} open={reopen} />
          </div>
        )}
        {data?.report.transparency?.map((t) =>
          t.state !== "verified" ||
          t.missing_actions ||
          t.unlogged_actions ||
          t.binding_mismatches ? (
            <p role="alert" key={t.service}>
              {t.service} ·{" "}
              {t.state !== "verified"
                ? "The log could not be verified."
                : t.missing_actions +
                  " logged payments absent from this view, " +
                  t.unlogged_actions +
                  " payments outside the log, " +
                  t.binding_mismatches +
                  " changed payment records."}
            </p>
          ) : null,
        )}
        {page === "Investigations" &&
          data &&
          data.report.recovery?.map((window) => (
            <RecoveryPanel
              initial={
                data.name === "Few-label sample"
                  ? "batch"
                  : data.name === "Decision recovery sample"
                    ? "reserve"
                    : data.name === "Adaptive trust sample"
                      ? "balanced"
                      : "legacy"
              }
              digest={data.report.digest}
              window={window}
              key={data.report.digest + window.service + data.name}
              sample={data.sample}
              raw={data.raw}
              selected={selected}
              select={setSelected}
            />
          ))}
        {error && !modal && <p role="alert">{error}</p>}
        {!data && busy && <p>Loading workspace…</p>}
        {data &&
          (page === "Workspace" ? (
            <Workspace open={reopen} />
          ) : page === "AI desk" ? (
            <Suspense fallback={<p>Loading investigation tools…</p>}>
              <Pipeline
                autoRun={data.name.startsWith("Protect · ")}
                key={JSON.stringify([
                  data.report.digest,
                  data.feed,
                  data.revision,
                  data.sample,
                ])}
                data={data}
                initial={active?.id}
                inspect={setModal}
                open={(id) => {
                  clear();
                  setSelected(id);
                  setShown(Math.max(50, all.findIndex((c) => c.id === id) + 1));
                  setPage("Investigations");
                }}
              />
            </Suspense>
          ) : page === "Services" ? (
            <Services
              items={all}
              behavior={data.report.behavior}
              activity={data.report.activity}
              inspect={(lead) => {
                clear();
                setSelected(lead.case);
                setShown(
                  Math.max(50, all.findIndex((c) => c.id === lead.case) + 1),
                );
                setPage("Investigations");
                setModal(
                  all
                    .find((c) => c.id === lead.case)
                    ?.events.find((e) => e.id === lead.id) ?? null,
                );
              }}
              open={(name) => {
                clear();
                setSelected("");
                setService(name);
                setPage("Investigations");
              }}
            />
          ) : page === "Research lab" ? (
            <Lab
              initial={rangeStudy(data.exercise)}
              limited={() => load(undefined, "limited")}
              resolution={() => load(undefined, "resolution")}
              adaptive={() => load(undefined, "adaptive")}
              recovery={() => load(undefined, "recovery")}
              transparency={() => load(undefined, "transparency")}
              lineage={() => load(undefined, "lineage")}
              coordination={() => load(undefined, "coordination")}
              legitimacy={() => load(undefined, "legitimacy")}
              business={() => load(undefined, "business")}
              intent={() => load(undefined, "intent")}
              contact={() => load(undefined, "contact")}
              verify={() => load(undefined, "verify")}
              context={() => load(undefined, "context")}
              cold={() => load(undefined, "cold")}
              identity={() => load(undefined, "identity")}
              raw={data.raw}
              sample={data.sample}
              report={data.report}
            />
          ) : explorer ? (
            <section className="panel explore">
              <div className="line">
                {search}
                <small>{events.length} matching events · UTC</small>
              </div>
              {events.slice(0, shown).map((e) => (
                <EvidenceRow key={e.id} event={e} inspect={setModal} />
              ))}
              {shown < events.length && (
                <button
                  className="default load"
                  onClick={() => setShown(shown + 50)}
                >
                  Show more
                </button>
              )}
            </section>
          ) : (
            <div className="work">
              <aside className="panel">
                <div className="filters">
                  {service && (
                    <button
                      className="default scope"
                      onClick={() => setService("")}
                    >
                      {service}
                      <X size={14} />
                    </button>
                  )}
                  <div className="line">
                    <h3>
                      Case queue <span className="count">{cases.length}</span>
                    </h3>
                    <select
                      aria-label="Filter verdict"
                      value={filter}
                      onChange={(e) => {
                        setFilter(e.target.value);
                        setShown(50);
                      }}
                    >
                      <option value="">All verdicts</option>
                      {Object.keys(tones).map((k) => (
                        <option key={k}>{k}</option>
                      ))}
                    </select>
                  </div>
                  {search}
                </div>
                <div className="list">
                  {cases.slice(0, shown).map((c) => (
                    <button
                      key={c.id}
                      aria-pressed={active?.id === c.id}
                      className="caseItem"
                      onClick={() => setSelected(c.id)}
                    >
                      <span className="line">
                        <code>{c.id}</code>
                        <time>{time(c.events[0].at)}</time>
                      </span>
                      <strong>{c.service}</strong>
                      <div className="line">
                        <Status text={c.verdict} />
                        <small>
                          {c.events.length} event
                          {c.events.length === 1 ? "" : "s"}
                        </small>
                      </div>
                    </button>
                  ))}
                  {shown < cases.length && (
                    <button
                      className="default load"
                      onClick={() => setShown(shown + 50)}
                    >
                      Show more
                    </button>
                  )}
                </div>
              </aside>
              {active ? (
                <CaseView
                  key={data.report.digest + active.id}
                  item={active}
                  openRelated={(id) => {
                    clear();
                    setSelected(id);
                    setShown(
                      Math.max(50, all.findIndex((c) => c.id === id) + 1),
                    );
                  }}
                  report={data.report}
                  inspect={setModal}
                />
              ) : (
                <div className="empty">
                  No matching cases.
                  <button className="default" onClick={clear}>
                    Clear filters
                  </button>
                </div>
              )}
            </div>
          ))}
        <footer>
          <span>
            {data?.report.policy} ·{" "}
            {data?.sample
              ? "Synthetic sample · Demo keys only"
              : "Local collector keys · Inspect verification for provenance"}
          </span>
          <span>Studio 0.25 · Feeds, snapshots and receipts stay local</span>
        </footer>
      </main>
      {modal === "import" ? (
        <Modal title="Import evidence" close={() => setModal(null)}>
          <p>
            Open one sensor export or multiple native files from the same
            environment. HAR import retains the hostname, method, numeric shape
            and status. It removes credentials, bodies and paths. The data stays
            in this local session. A successful import replaces the current
            view.
          </p>
          <input
            type="file"
            multiple
            accept=".jsonl,.ndjson,.log,.json,.txt,.har"
            ref={file}
            hidden
            onChange={(e) => {
              const files = Array.from(e.target.files ?? []);
              if (files.length) void load(files);
              e.target.value = "";
            }}
          />
          <button
            className="drop"
            disabled={busy}
            onClick={() => file.current?.click()}
          >
            <FileJson size={29} />
            {busy ? "Reading observations…" : "Choose JSON Lines or HAR"}
            <small>Hellix · HAR 1.2 · Zeek HTTP · Suricata EVE</small>
            <small>Up to 5 MiB and 10,000 events</small>
          </button>
          {error && <p role="alert">{error}</p>}
          <p>
            For PCAP files, run the local converter first. See the repository
            guide for supported formats.
          </p>
          <div className="line">
            <button className="default" disabled={busy} onClick={() => load()}>
              <RotateCcw size={14} />
              Load sample
            </button>
            <button
              className="default"
              disabled={busy}
              onClick={() => load(undefined, "identity")}
            >
              Identity sample
            </button>
            <a href="/api/demo" download="demo.jsonl">
              Sample JSONL <ArrowUpRight size={14} />
            </a>
          </div>
        </Modal>
      ) : modal ? (
        <Modal title="Evidence detail" close={() => setModal(null)}>
          <dl>
            {Object.entries(modal).map(([k, v]) => (
              <div key={k}>
                <dt>{k}</dt>
                <dd>
                  {typeof v === "object" && v
                    ? JSON.stringify(v)
                    : v || "Unavailable"}
                </dd>
              </div>
            ))}
          </dl>
          <button
            className="default"
            onClick={() => {
              clear();
              setSelected(modal.transaction);
              setShown(
                Math.max(
                  50,
                  all.findIndex((c) => c.id === modal.transaction) + 1,
                ),
              );
              setPage("Investigations");
              setModal(null);
            }}
          >
            View case <ChevronRight size={15} />
          </button>
        </Modal>
      ) : null}
    </div>
  );
}
function Root() {
  const [route, set] = useState(location.hash);
  useEffect(() => {
    const change = () => {
      set(location.hash);
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", change);
    return () => window.removeEventListener("hashchange", change);
  }, []);
  const oldVersion = Number.parseInt(
    new URLSearchParams(location.search).get("v")?.split(".")[1] || "",
  );
  return route.startsWith("#studio") || (!route && oldVersion <= 22) ? (
    <App key={route} />
  ) : (
    <Suspense fallback={<div style={{ padding: 40 }}>Opening Protect…</div>}>
      <Protect route={route} />
    </Suspense>
  );
}
createRoot(document.getElementById("root")!).render(<Root />);
