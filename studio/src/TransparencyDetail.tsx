import { type Transparency } from "./domain";
import { Archive, FileQuestion, FileCheck2 } from "lucide-react";

export function TransparencyDetail({ record: r }: { record: Transparency }) {
  return (
    <section
      className="trustDetail logDetail"
      data-decision={r.alert ? "review" : r.decision}
    >
      <div className="line">
        <strong>Evidence completeness</strong>
        <b>
          {r.decision} · {r.reason}
        </b>
      </div>
      {r.issuers && (
        <>
          <div className="grantPath">
            <span>Expected · 5</span>
            <span>Registered · {r.registered}</span>
            <span>Delivered · {r.present}</span>
            <span>{r.loss}</span>
          </div>
          <div className="logSlots">
            {r.issuers.map((id) => {
              const absent = r.absent?.includes(id),
                lost = r.lost?.includes(id),
                changed = r.changed?.includes(id),
                late = r.late?.includes(id);
              const state = late
                ? "Unlogged"
                : absent
                  ? "Not logged"
                  : lost
                    ? "Missing"
                    : changed
                      ? "Changed"
                      : "Matched";
              const Icon = state === "Matched" ? FileCheck2 : FileQuestion;
              return (
                <div key={id} data-gap={state !== "Matched"}>
                  <strong>{id}</strong>
                  <span>
                    <Archive size={14} />
                    {absent
                      ? "Absent"
                      : r.adverse?.includes(id)
                        ? "Adverse"
                        : "Recorded"}
                  </span>
                  <span>
                    <Icon size={14} />
                    {state}
                  </span>
                </div>
              );
            })}
          </div>
        </>
      )}
      {r.loss === "dissent missing" && (
        <p>
          Only the reports raising concerns are absent. Random loss can produce
          the same pattern. Request the original delivery records.
        </p>
      )}
      {r.alert && (
        <small>Investigate the evidence gap separately from the payment.</small>
      )}
      {r.log.state === "verified" ? (
        <details>
          <summary>Inspect the witnessed checkpoint</summary>
          <p>
            Position {r.sequence ?? "unknown"} in a log of {r.log.entries}{" "}
            payments. The pinned terminal head matches.
          </p>
          <p>Witnesses · {r.witnesses?.join(", ") ?? "No entry"}</p>
          <small>Entry digest</small>
          <code>{r.head ?? "Unavailable"}</code>
          <small>Terminal head</small>
          <code>{r.log.head}</code>
        </details>
      ) : (
        <p>
          Log history or trusted head unavailable. The earlier checks below are
          independent of the archive.
        </p>
      )}
    </section>
  );
}
