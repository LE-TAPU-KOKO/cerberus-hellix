import { useState } from "react";
import { Download, Radar } from "lucide-react";
import { download } from "./domain";
import zero from "../../docs/rare-unlabeled.json";
import study from "../../docs/rare-results.json";
import repeats from "../../docs/rare-sensitivity.json";
import "./rare.css";

const sites = {
  sdn: "InSDN",
  iot: "IoTID20",
  lab: "LabFlow",
  lu: "LUFlow",
  lit: "LITNET-2020",
};
const modes = {
  prior: "0.19 baseline",
  random: "Random labels",
  raw: "No encoder",
  fixed: "No local scaling",
  active: "Full model",
};
type Method = keyof typeof modes;
type Site = keyof typeof sites;
type Metric = {
  found: number;
  labeled_positive: number;
  ap: number;
  expected_hits: number;
  expected_false: number;
  expected_recall: number;
  expected_rare: number | null;
  audit_labels: number;
  issued: number;
  reviews: number;
  false_reviews: number;
};
const f = (x: number) =>
  x.toLocaleString("en-US", { maximumFractionDigits: 2 });
const pct = (x: number | null) => (x === null ? "—" : f(x * 100) + "%");
const keys = <T extends object>(x: T) => Object.keys(x) as (keyof T)[];
type Answer = { assignment: string; labels: Record<string, boolean> };
type Receipt = {
  stage: string;
  trained: number;
  hits: number;
  requested?: string[];
  assignment?: string;
  reasons?: string[];
  candidates?: number;
  hypotheses?: { id: string; score: number; views: number[] }[];
  assessment?: {
    errors: number;
    audited: number;
    upper: number | null;
    flags: string[];
  };
  review?: string[];
  deferred?: number;
};
function example() {
  let state = 20;
  const number = (n: number) => {
    state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
    return Math.floor((n * state) / 2 ** 32);
  };
  const labels: Record<string, boolean> = {};
  const rows = Array.from({ length: 1024 }, (_, i) => {
    const id = "F-" + (1000 + i);
    const hit = number(100) < 12;
    labels[id] = hit;
    return {
      id,
      ms: hit ? 1 + number(15) : 40 + number(1800),
      sent: hit ? 10000 + number(20000) : 100 + number(900),
      received: hit ? number(50) : 100 + number(4000),
      packets: hit ? 60 + number(100) : 4 + number(15),
    };
  });
  return { population: { rows, pilot: 16 }, labels };
}
const { population, labels } = example();
function Demo() {
  const [session, setSession] = useState<{
    rounds: Answer[];
    reply: Receipt;
  } | null>(null);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const reply = session?.reply;
  const stage = reply?.stage;
  const done = stage === "advisory only";
  async function step() {
    setBusy(true);
    setFailed(false);
    try {
      const rounds = [...(session?.rounds ?? [])];
      const answer = reply?.requested
        ? {
            assignment: reply.assignment!,
            labels: Object.fromEntries(
              reply.requested.map((id) => [id, labels[id]]),
            ),
          }
        : undefined;
      if (stage === "query" && answer) rounds.push(answer);
      const result = await fetch("/api/rare", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          population,
          seed: "a".repeat(64),
          rounds,
          audit_seed:
            stage === "lock candidates" || stage === "audit"
              ? "b".repeat(64)
              : undefined,
          audit: stage === "audit" ? answer : undefined,
        }),
      });
      if (!result.ok) throw Error();
      setSession({ rounds, reply: await result.json() });
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="rareDemo">
      <div className="ctxBanner">
        <Radar size={26} />
        <div>
          <strong>Practice a four-flow round</strong>
          <p>
            Simulated labels · 512 flows to learn from, 512 held back. Only
            requested labels reach the model. This example is separate from the
            study.
          </p>
        </div>
        {!done && (
          <button className="default" disabled={busy} onClick={step}>
            {busy
              ? "Computing…"
              : stage === "query"
                ? "Reveal four labels"
                : stage === "lock candidates"
                  ? "Draw audit sample"
                  : stage === "audit"
                    ? "Finish audit"
                    : "Start practice"}
          </button>
        )}
        {session && (
          <button
            className="default"
            disabled={busy}
            onClick={() => {
              setSession(null);
              setFailed(false);
            }}
          >
            Reset
          </button>
        )}
      </div>
      {failed && (
        <p role="alert">
          Session unavailable. Check the local workstation and retry.
        </p>
      )}
      {reply && (
        <div aria-live="polite">
          <div className="line">
            <strong>
              {reply.trained} / 16 labeled · {reply.hits} positive
            </strong>
            {reply.candidates !== undefined && (
              <span>
                {reply.candidates} candidates ·{" "}
                {done
                  ? reply.review!.length + " sent to review"
                  : "audit pending"}
              </span>
            )}
          </div>
          {session?.rounds.map((r, i) => (
            <div className="rareRound" key={r.assignment}>
              Round {i + 1}{" "}
              {Object.entries(r.labels).map(([id, y]) => (
                <span className={y ? "positive" : ""} key={id}>
                  {id} {y ? "positive" : "benign"}
                </span>
              ))}
            </div>
          ))}
          {stage === "query" && (
            <div className="table">
              <table>
                <thead>
                  <tr>
                    <th>Next flow</th>
                    <th>Why selected</th>
                    <th>Duration (ms)</th>
                    <th>Bytes sent</th>
                    <th>Bytes received</th>
                    <th>Packets</th>
                  </tr>
                </thead>
                <tbody>
                  {reply.requested!.map((id, i) => {
                    const row = population.rows.find((r) => r.id === id)!;
                    return (
                      <tr key={id}>
                        <td>{id}</td>
                        <td>{reply.reasons![i]}</td>
                        <td>{row.ms}</td>
                        <td>{row.sent}</td>
                        <td>{row.received}</td>
                        <td>{row.packets}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
          {stage === "audit" && (
            <p>
              {reply.requested!.length} candidate labels requested for
              independent checking. The learner cannot use these answers.
            </p>
          )}
          {reply.assessment && (
            <p>
              {reply.assessment.errors} errors in {reply.assessment.audited}{" "}
              checks · upper error bound {pct(reply.assessment.upper)} ·{" "}
              {reply.deferred} deferred. {reply.assessment.flags.join(" · ")}
            </p>
          )}
          {reply.hypotheses && (
            <details>
              <summary>Top 20 hypotheses · scores are for ranking only</summary>
              <div className="table">
                <table>
                  <thead>
                    <tr>
                      <th>Flow</th>
                      <th>Rank score</th>
                      <th>Two signed scores</th>
                    </tr>
                  </thead>
                  <tbody>
                    {reply.hypotheses.map((r) => (
                      <tr key={r.id}>
                        <td>{r.id}</td>
                        <td>{r.score}</td>
                        <td>{r.views.join(" / ")}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </details>
          )}
          {done && (
            <button
              className="default"
              onClick={() =>
                download(
                  "practice-receipt.json",
                  JSON.stringify({ synthetic: true, ...session }, null, 2),
                )
              }
            >
              Save practice receipt
            </button>
          )}
        </div>
      )}
    </div>
  );
}

export default function RareStudy() {
  const [site, setSite] = useState<Site | "all">("all");
  const [kind, setKind] = useState<"scarce" | "natural" | "repeat">("scarce");
  const [budget, setBudget] = useState<"8" | "16" | "32">("16");
  const selected = site === "all" ? keys(sites) : [site];
  const split = kind === "repeat";
  const read = (s: Site, m: Method): Metric =>
    kind === "repeat"
      ? repeats[s].mean[m]
      : study.targets[s][kind].methods[m][budget];
  const mean = (m: Method, k: keyof Metric) => {
    const values = selected.map((s) => read(s, m)[k]).filter((x) => x !== null);
    return values.length
      ? values.reduce((x, y) => x + y, 0) / values.length
      : null;
  };
  const isolation = (field: "ap" | "expected_hits") =>
    kind === "repeat"
      ? null
      : selected.reduce((sum, s) => sum + zero.targets[s][kind][field], 0) /
        selected.length;
  const batch =
    site === "all" || kind === "repeat" ? null : study.targets[site][kind];
  return (
    <section className="panel lab coldLab selectLab ctxLab contactLab adaptiveLab rareLab">
      <div className="line">
        <h2>Finding rare attacks</h2>
        <button
          className="default"
          onClick={() =>
            download(
              "rare-attacks.json",
              JSON.stringify({ study, repeats, zero }, null, 2),
            )
          }
        >
          <Download size={15} />
          Export rare study
        </button>
      </div>
      <Demo />
      <div className="line">
        <h3>Unseen collections</h3>
        <select
          aria-label="Rare collection"
          value={site}
          onChange={(e) => setSite(e.target.value as typeof site)}
        >
          <option value="all">Five-site mean</option>
          {keys(sites).map((k) => (
            <option key={k} value={k}>
              {sites[k]}
            </option>
          ))}
        </select>
        <select
          aria-label="Evaluation sample"
          value={kind}
          onChange={(e) => setKind(e.target.value as typeof kind)}
        >
          <option value="scarce">1% attacks · fixed split</option>
          <option value="repeat">1% attacks · 10 more splits</option>
          <option value="natural">Original mix · distinct flows</option>
        </select>
        <select
          aria-label="Training labels"
          value={split ? "16" : budget}
          disabled={split}
          onChange={(e) => setBudget(e.target.value as typeof budget)}
        >
          {[8, 16, 32].map((x) => (
            <option key={x} value={x}>
              {x} labels
            </option>
          ))}
        </select>
      </div>
      <p>
        {split
          ? "50 runs per collection across ten reshuffled splits."
          : "20 labeling runs per collection on a fixed split."}{" "}
        {batch
          ? batch.positive +
            " positives among " +
            f(batch.test) +
            " held-out flows."
          : site === "all"
            ? "Each collection counts equally."
            : ""}{" "}
        The first four labels are random. Each new round checks relevance,
        uncertainty, isolation and coverage.
      </p>
      <div className="rareBars">
        {selected.map((s) => (
          <div key={s}>
            <strong>{sites[s]}</strong>
            <div>
              {(["random", "active"] as Method[]).map((m) => (
                <div key={m}>
                  <meter
                    min={0}
                    max={1}
                    value={read(s, m).found}
                    aria-label={sites[s] + " " + m}
                  />
                  {pct(read(s, m).found)}
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
      <p>
        Runs finding at least one positive during labeling · <b>Random</b>{" "}
        above, <b className="positive">full model</b> below.
      </p>
      <div className="table">
        <table>
          <thead>
            <tr>
              <th>Method</th>
              <th>Found one</th>
              <th>Positives labeled</th>
              <th>Avg. precision</th>
              <th>Hits / 20</th>
              <th>False / 20</th>
              <th>Recall / 20</th>
              <th>Rare recall</th>
            </tr>
          </thead>
          <tbody>
            {keys(modes).map((m) => (
              <tr key={m}>
                <td>{modes[m]}</td>
                <td>{pct(mean(m, "found"))}</td>
                <td>{f(mean(m, "labeled_positive")!)}</td>
                <td>{pct(mean(m, "ap"))}</td>
                <td>{f(mean(m, "expected_hits")!)}</td>
                <td>{f(mean(m, "expected_false")!)}</td>
                <td>{pct(mean(m, "expected_recall"))}</td>
                <td>{pct(mean(m, "expected_rare"))}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p>
        Hits measure the top 20 on separate held-out flows, averaging ties
        fairly. Rare recall averages named families with 1–20 positives. A dash
        means no eligible family.
      </p>
      {!split && (
        <p>
          <strong>Without local labels</strong> · Ranking by isolation alone
          finds {f(isolation("expected_hits")!)} of 20 on average, with{" "}
          {pct(isolation("ap"))} average precision. This additional check uses
          the same split.
        </p>
      )}
      <h3>What passed the audit?</h3>
      <div className="ctxFacts">
        {(
          [
            ["audit_labels", "Extra labels"],
            ["issued", "Runs with reviews"],
            ["reviews", "Reviews"],
            ["false_reviews", "False reviews"],
          ] as const
        ).map(([key, title]) => (
          <div key={key}>
            <span>{title}</span>
            <strong>
              {key === "issued"
                ? pct(mean("active", key))
                : f(mean("active", key)!)}
            </strong>
          </div>
        ))}
      </div>
      <p>
        Full model averages per run. Up to 32 additional labels check a frozen
        group. Reviews require an upper error bound of 15% or less and no shared
        failure warning. Deferred flows stay unresolved.
      </p>
    </section>
  );
}
