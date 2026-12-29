import { useState, useEffect, useRef } from "react";
import { SearchCheck, Download } from "lucide-react";
import { send, download, type Report, type Recovery } from "./domain";

type Props = {
  initial: string;
  window: Recovery;
  raw: string;
  digest: string;
  sample: boolean;
  selected: string;
  select: (id: string) => void;
};

export default function RecoveryPanel({
  window: w,
  initial,
  raw,
  digest,
  sample,
  selected,
  select,
}: Props) {
  const [strategy, setStrategy] = useState(initial);
  const [choice, pick] = useState("");
  const [reads, limit] = useState(3);
  const [unanimous, harden] = useState(false);
  const [result, set] = useState<Recovery["check"]>();
  const [busy, wait] = useState(false);
  const [error, fail] = useState("");
  const request = useRef<AbortController | null>(null);
  const item =
    w.items.find((x) => x.id === choice) ??
    w.items.find((x) => x.case === selected) ??
    w.items[0];
  const id = item?.id;
  useEffect(() => {
    pick("");
  }, [selected]);
  useEffect(() => {
    set(undefined);
    fail("");
    wait(false);
    return () => request.current?.abort();
  }, [id, reads, unanimous, strategy]);
  async function verify() {
    const ctrl = new AbortController();
    request.current = ctrl;
    set(undefined);
    fail("");
    wait(true);
    try {
      const data = await send<Report>(
        raw,
        false,
        ctrl.signal,
        sample,
        0,
        false,
        { service: w.service, id, reads, unanimous, strategy },
      );
      const view = data.recovery?.find((x) => x.service === w.service);
      if (
        !view?.check ||
        data.digest !== digest ||
        view.log_head !== w.log_head ||
        JSON.stringify(view.anchors) !== JSON.stringify(w.anchors) ||
        view.check.id !== id ||
        JSON.stringify(view.items) !== JSON.stringify(w.items)
      )
        throw new Error("Inventory changed. Reload the investigation.");
      if (!ctrl.signal.aborted) set(view.check);
    } catch (e) {
      if (!ctrl.signal.aborted) fail(String(e));
    } finally {
      if (!ctrl.signal.aborted) wait(false);
    }
  }
  const gaps = w.items.filter((i) => !i.delivered);
  return (
    <section className="panel recoveryPanel">
      <div className="line">
        <h3>
          <SearchCheck size={18} /> Evidence recovery
        </h3>
        <small>
          {w.service} · {w.verified_sources}/3 verified indexes · {gaps.length}{" "}
          absent from delivery
        </small>
      </div>
      {item ? (
        <>
          <div className="recoveryActions">
            <label>
              Payment or lead
              <select
                value={id}
                onChange={(e) => {
                  const x = w.items.find((v) => v.id === e.target.value)!;
                  pick(x.id);
                  if (x.case) select(x.case);
                }}
              >
                {w.items.map((x) => (
                  <option value={x.id} key={x.id}>
                    {x.case ?? x.id} · {x.state}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Decision policy
              <select
                value={strategy}
                onChange={(e) => {
                  setStrategy(e.target.value);
                  if (["reserve", "batch"].includes(e.target.value))
                    harden(false);
                }}
              >
                <option value="batch">Batch · Few labels</option>
                <option value="recheck">Balanced + review recheck</option>
                <option value="reserve">Reserve · Calibrated</option>
                <option value="legacy">0.16 · Fixed rules</option>
                <option value="balanced">Adaptive · Balanced</option>
                <option value="expensive">Adaptive · Costly reads</option>
                <option value="urgent">Adaptive · Costly delay</option>
                <option value="joint">Joint patterns · Trial</option>
              </select>
            </label>
            <label>
              Read budget
              <select value={reads} onChange={(e) => limit(+e.target.value)}>
                {[0, 1, 2, 3].map((n) => (
                  <option value={n} key={n}>
                    {n} local {n === 1 ? "read" : "reads"}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Review threshold
              <select
                disabled={strategy === "reserve" || strategy === "batch"}
                value={Number(unanimous)}
                onChange={(e) => harden(e.target.value === "1")}
              >
                <option value="0">2 matching conflicts</option>
                <option value="1">3 matching conflicts</option>
              </select>
            </label>
            <button className="primary" disabled={busy} onClick={verify}>
              {busy ? "Checking…" : "Verify evidence"}
            </button>
          </div>
          <small>
            {item.delivered ? "Delivered" : "No delivered action"} ·{" "}
            {item.logged ? "In verified log" : "No verified log entry"} ·{" "}
            {item.sources.join(" + ") || "No independent entry"}
          </small>
          {strategy !== "legacy" && (
            <p className="auditHint">
              {!item.delivered
                ? "Missing actions use signed backup retrieval only."
                : strategy === "batch"
                  ? (sample ? "Simulated · " : "") +
                    "Only unaudited members of a locked batch can move to review. No support is issued."
                  : strategy === "recheck"
                    ? "Run Balanced first. Only deferred cases with two reads left can move to review. A recheck cannot add support. The three-source rule disables the recheck."
                    : strategy === "reserve"
                      ? (sample ? "Simulated · 512 audited cases. " : "") +
                        "Two signed reserve maps must agree. The local error limits are 5% for support and 15% for review."
                      : (sample
                          ? "Uses 48 simulated prior audits. "
                          : "Requires two pinned adjudicators. ") +
                        "Wrong support costs 40 units, false review 8, delay " +
                        (strategy === "urgent" ? "5" : "2") +
                        ". Read prices are " +
                        (strategy === "expensive"
                          ? "0.90 / 1 / 1.20"
                          : "0.03 / 0.05 / 0.08") +
                        "."}
            </p>
          )}
          {result && (
            <div aria-live="polite" className="recoveryResult">
              <div className="line">
                <strong>
                  {result.prior} → {result.decision} · {result.reason}
                </strong>
                <button
                  className="default"
                  onClick={() =>
                    download(
                      "verification.json",
                      JSON.stringify(
                        {
                          service: w.service,
                          sample,
                          digest,
                          anchors: w.anchors,
                          log_head: w.log_head,
                          item,
                          result,
                        },
                        null,
                        2,
                      ),
                    )
                  }
                >
                  <Download size={14} /> Save verification
                </button>
              </div>
              {result.batch && (
                <div className="auditReceipt">
                  <p>
                    <b>{result.batch.size} locked cases</b> ·{" "}
                    {result.batch.audited} labels · {result.batch.targeted}{" "}
                    targeted and {result.batch.background} background
                  </p>
                  <div className="sourceAudit">
                    <div>
                      <small>Remaining review group</small>
                      <b>{result.batch.remaining} cases</b>
                      <span>
                        {result.batch.errors} observed errors in targeted audit
                      </span>
                    </div>
                    <div>
                      <small>Upper error bound · group only</small>
                      <b>
                        {result.batch.upper === null
                          ? "Empty group"
                          : (100 * result.batch.upper).toFixed(2) + "%"}
                      </b>
                      <span>15% limit · one extra error allowed</span>
                    </div>
                    <div>
                      <small>Shared failure checks</small>
                      <b>
                        {result.batch.flags.length
                          ? result.batch.flags.join(" · ")
                          : "No alarm"}
                      </b>
                      <span>
                        {result.batch.similarity.identical} identical signed
                        scores
                      </span>
                    </div>
                  </div>
                  <small>
                    The bound covers this group as a whole. Each member still
                    needs both signed maps.
                  </small>
                </div>
              )}
              {result.resolution && (
                <div className="auditReceipt">
                  <p>
                    <b>{result.resolution.service}</b> ·{" "}
                    {result.resolution.cases} calibration cases ·{" "}
                    {result.resolution.revision}
                    {result.resolution.score !== undefined &&
                      " · Weaker score " + result.resolution.score + "/100"}
                  </p>
                  <div className="sourceAudit">
                    {Object.entries(result.resolution.rules).map(([k, r]) => (
                      <div key={k}>
                        <b>
                          {k === "review" ? "Review" : "Support"} ·{" "}
                          {Math.round(r.limit * 100)}% limit
                        </b>
                        {r.chosen ? (
                          <>
                            <small>
                              {r.chosen.errors} observed errors in {r.chosen.n}{" "}
                              qualifying cases
                            </small>
                            <span>
                              Upper error bound ·{" "}
                              {(r.chosen.upper * 100).toFixed(2)}%
                            </span>
                            <span>
                              Minimum score · {r.chosen.threshold}/100
                            </span>
                          </>
                        ) : (
                          <span>No qualifying threshold</span>
                        )}
                        <small>
                          {result.resolution!.monitor[k].stopped
                            ? "Stopped by audit alarm"
                            : result.resolution!.monitor[k].audited +
                              " monitoring outcomes"}
                        </small>
                      </div>
                    ))}
                  </div>
                </div>
              )}
              {result.assessment && (
                <div className="auditReceipt">
                  <p>
                    <b>
                      {result.assessment.mode === "joint"
                        ? "Joint pattern"
                        : "Source history"}
                    </b>{" "}
                    · {result.assessment.reason} · Primary read cost{" "}
                    {result.assessment.read_cost} · Modeled terminal loss{" "}
                    {result.assessment.terminal_loss}
                  </p>
                  {result.assessment.mode === "joint" ? (
                    result.assessment.pattern && (
                      <small>
                        {result.assessment.pattern[1]} conflicts in{" "}
                        {result.assessment.pattern[0]} matching audits.
                      </small>
                    )
                  ) : (
                    <small>
                      Conflict estimate after omitting up to one report ·{" "}
                      {result.assessment.range
                        .map((x) => (100 * x).toFixed(1) + "%")
                        .join(" – ")}
                      . Model sensitivity only.
                    </small>
                  )}
                  <div className="sourceAudit">
                    {Object.entries(result.sources ?? {}).map(([name, s]) => (
                      <div key={name}>
                        <b>{name}</b>
                        <small>
                          {s.suspended
                            ? result.assessment?.mode === "joint"
                              ? "Flagged · joint check"
                              : "Suspended"
                            : s.positive + s.negative + " audited outcomes"}
                        </small>
                        <span>
                          Detect conflicts · {(s.sensitivity * 100).toFixed(1)}%
                        </span>
                        <span>
                          Recognize clear · {(s.specificity * 100).toFixed(1)}%
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
              {result.archive_recovered.length > 0 && (
                <p>Recovered reports · {result.archive_recovered.join(", ")}</p>
              )}
              {result.original && (
                <p>
                  Recovered authorization · {result.original}. Execution remains
                  unverified.
                </p>
              )}
              <div className="grantPath">
                <span>
                  {result.reads} of {result.budget} reads
                </span>
                {result.steps.map((s) => (
                  <span key={s.source}>
                    {s.source} · {s.original ? "signed copy" : s.outcome}{" "}
                    {s.controllers?.join(", ")}
                  </span>
                ))}
              </div>
              <small>
                Assessment uses the full uploaded trace. The captured trace and
                its earlier decision stay unchanged.
              </small>
            </div>
          )}
          {error && <p role="alert">{error}</p>}
        </>
      ) : (
        <p>No payment entries to reconcile.</p>
      )}
    </section>
  );
}
