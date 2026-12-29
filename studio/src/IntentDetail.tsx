import { type IntentRecord } from "./domain";
import { TransparencyDetail } from "./TransparencyDetail";
import { LineageDetail } from "./LineageDetail";
import { CoordinationDetail } from "./CoordinationDetail";
import { ListChecks } from "lucide-react";

const fields = [
  "verb",
  "resource",
  "recipient",
  "purpose",
  "quantity",
  "unit",
] as const;
const show = (v?: string | number) =>
  typeof v === "number" ? v.toLocaleString("en-US") : (v ?? "—");

export function IntentDetail({
  record: r,
  jump,
}: {
  record: IntentRecord;
  jump: (id: string) => void;
}) {
  const receipt = r.receipt;
  const b = r.business;
  const l = r.legitimacy;
  return (
    <section className="contactDetail intentDetail">
      <div className="line">
        <ListChecks size={20} />
        <strong>
          Action intent · {r.first ? "first action" : "continuing session"}
        </strong>
        <b data-alert={r.decision === "review"}>
          {b ? "Action check · " : ""}
          {r.decision} · {r.reason}
        </b>
      </div>
      {r.transparency && <TransparencyDetail record={r.transparency} />}
      {r.lineage?.panel.state === "missing" && (
        <p>
          Independent provenance · undecided. No signed registry reports were
          supplied.
        </p>
      )}
      {r.lineage &&
        l?.decision === "supported" &&
        r.lineage.panel.state !== "missing" && (
          <LineageDetail record={r.lineage} jump={jump} />
        )}
      {r.coordination && l?.decision === "supported" && (
        <CoordinationDetail record={r.coordination} jump={jump} />
      )}
      {b?.decision === "supported" && l && (
        <div
          className="businessDetail legitimacyDetail"
          data-state={l.decision}
        >
          <div className="line">
            <strong>Purchase legitimacy</strong>
            <b>
              {l.decision} · {l.reason}
            </b>
          </div>
          <div className="businessFacts">
            <div>
              <small>Prior requisition</small>
              <strong>{l.checks.demand}</strong>
              {l.requisition && <small>{l.requisition}</small>}
            </div>
            <div>
              <small>Supplier standing</small>
              <strong>{l.checks.standing}</strong>
            </div>
            <div>
              <small>Known contact</small>
              <strong>{l.checks.callback}</strong>
            </div>
          </div>
          {l.overlap.map(([a, b]) => (
            <p key={a + b}>
              {a} and {b} rely on the same actor or source.
            </p>
          ))}
          {Object.values(l.conflicts)
            .filter((c) => c !== l.reason)
            .map((c) => (
              <p key={c}>{c}</p>
            ))}
          {l.signals.length > 0 && (
            <p>
              Communication cues ·{" "}
              {l.signals.map((x) => x.replaceAll("_", " ")).join(" · ")}
            </p>
          )}
          <small>
            {l.possible_deception
              ? "Independent evidence conflicts with an approved payment. Confirm the purchase through an established channel before proceeding."
              : l.decision === "supported"
                ? "All three sources agree. Coordination between them can still conceal deception."
                : "Resolve the uncertainty with a separately verified source. Communication cues alone cannot prove fraud."}
          </small>
        </div>
      )}
      {b && !b.order && (
        <p>
          Business check ·{" "}
          {r.decision === "supported"
            ? "undecided, no independent instruction supplied"
            : "requires a supported action"}
        </p>
      )}
      {b?.order && (
        <div className="businessDetail" data-state={b.decision}>
          <div className="line">
            <strong>
              {b.possible_misled
                ? "Possible payment deception"
                : "Business intent"}
            </strong>
            <b>
              {b.decision} · {b.reason}
            </b>
          </div>
          {b.order && (
            <>
              <div className="businessFacts">
                <div>
                  <small>Independent order</small>
                  <strong>
                    {b.order} · {b.mandate}
                  </strong>
                  {b.issued && (
                    <small>
                      Revision {b.revision} · {b.issued.slice(0, 10)}
                    </small>
                  )}
                </div>
                <div>
                  <small>Expected supplier</small>
                  <strong>{show(b.expected_supplier)}</strong>
                  <small>Declared · {show(b.supplier)}</small>
                </div>
                <div>
                  <small>Account holder</small>
                  <strong>{show(b.holder)}</strong>
                  <small>{b.owner}</small>
                </div>
              </div>
              {b.conflicts.slice(1).map((s) => (
                <p key={s}>{s}</p>
              ))}
            </>
          )}
          <small>
            {b.possible_misled
              ? "A confirmed payment conflicts with independent evidence. Verify through a known business contact. Deception remains unproven."
              : b.decision === "supported"
                ? "A legitimate account holder can still mislead the payer."
                : "Resolve missing evidence or obtain the current instruction before relying on this payment."}
          </small>
        </div>
      )}
      {r.checks && (
        <div className="grantPath">
          <span>
            Session {r.login} / {show(r.sequence)} · {r.checks.continuity}
          </span>
          <span>Confirmation · {r.consent ?? r.checks.consent}</span>
          <span>Policy · {r.permission ?? r.checks.permission}</span>
        </div>
      )}
      {(r.requested || receipt.executed) && (
        <div className="intentGrid">
          <table>
            <thead>
              <tr>
                <th>Terms</th>
                {b?.order && <th>Prior order</th>}
                <th>Confirmation</th>
                <th>Requested</th>
                <th>Executed</th>
              </tr>
            </thead>
            <tbody>
              {fields.map((k) => (
                <tr key={k}>
                  <th>{k}</th>
                  {b?.order && (
                    <td data-alert={b.delta?.includes(k)}>
                      {show(b.expected?.[k])}
                    </td>
                  )}
                  <td>{show(r.confirmed?.[k])}</td>
                  <td
                    data-alert={
                      r.consent_delta?.includes(k) ||
                      r.policy_delta?.includes(k)
                    }
                  >
                    {show(r.requested?.[k])}
                  </td>
                  <td data-alert={receipt.fields?.includes(k)}>
                    {show(receipt.executed?.[k])}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {r.policy && (
        <p>
          {r.policy} · {show(r.maximum)} per action · {show(r.spent)} of{" "}
          {show(r.limit)} {r.requested?.unit} previously authorized
          {r.policy_delta?.length
            ? " · Scope differs on " + r.policy_delta.join(", ")
            : ""}
        </p>
      )}
      <p data-alert={receipt.state === "changed"}>
        <strong>Execution receipt · {receipt.state}</strong>{" "}
        {receipt.fields?.join(", ")}
      </p>
      <small>
        Receipt compared against the request after authorization. This replay
        cannot approve or block an action.
      </small>
    </section>
  );
}
