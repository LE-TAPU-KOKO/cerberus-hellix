import { type Coordination } from "./domain";
import { ArrowRight, GitMerge } from "lucide-react";

const names: Record<string, string> = {
  buyer: "Buyer",
  supplier: "Supplier",
  demand: "Requisition",
  standing: "Registry",
  callback: "Callback",
};
const label = (name: string) => names[name] ?? name;

export function CoordinationDetail({
  record: r,
  jump,
}: {
  record: Coordination;
  jump: (id: string) => void;
}) {
  const g = r.graph,
    p = r.panel;
  const links = [...(g.conflicts ?? []), ...(g.dependencies ?? [])];
  return (
    <section className="trustDetail" data-decision={r.decision}>
      <div className="line">
        <strong>Organizational trust</strong>
        <b>
          {r.decision} · {r.reason}
        </b>
      </div>
      {links.map((x) => (
        <div key={x.pair.join("-")} className="controlTrail">
          <div>
            {(x.paths ?? x.pair.map((v) => [v, x.root])).map((path) => (
              <div className="trailArm" key={path[0]}>
                {path.slice(0, -1).map((v) => (
                  <span key={v}>
                    {label(v)} <ArrowRight size={14} />
                  </span>
                ))}
              </div>
            ))}
          </div>
          <GitMerge size={24} />
          <div>
            <small>
              {x.kind === "control" ? "Common controller" : "Shared provider"}
            </small>
            <strong>{x.root}</strong>
          </div>
        </div>
      ))}
      {r.reversals.map((x) => (
        <div className="exchange" key={x.role}>
          <p>
            {x.actor} now supplies the {label(x.role).toLowerCase()} check. The
            current payer previously supplied the{" "}
            {label(x.earlier_role).toLowerCase()} check for that actor on the
            same supplier.
          </p>
          <button className="default" onClick={() => jump(x.prior_case)}>
            Open earlier payment
          </button>
        </div>
      ))}
      <div className="grantPath">
        <span>Control map · {g.state}</span>
        <span>Audit panel · {p.state}</span>
        <span>Role reversals · {r.reversals.length}</span>
      </div>
      <details>
        <summary>Inspect ownership and audit votes</summary>
        {p.reports && (
          <div className="intentGrid">
            <table>
              <thead>
                <tr>
                  <th>Auditor</th>
                  <th>Requisition</th>
                  <th>Registry</th>
                  <th>Callback</th>
                </tr>
              </thead>
              <tbody>
                {p.reports.map((a) => (
                  <tr key={a.issuer}>
                    <th>{a.issuer}</th>
                    {a.grades ? (
                      ["demand", "standing", "callback"].map((role) => {
                        const v = a.grades![role];
                        return (
                          <td key={role} data-alert={v.vote === "adverse"}>
                            {v.vote}
                            <br />
                            {v.errors}/{v.cases} errors
                            <br />
                            {v.recent_errors}/10 recent
                          </td>
                        );
                      })
                    ) : (
                      <td colSpan={3}>{a.status}</td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <small>
          Two of three separate auditors must agree on each witness. Sparse or
          stale evidence cannot establish reliability.
        </small>
        {g.links && (
          <div className="grantPath">
            {g.links.map((link) => (
              <span key={JSON.stringify(link)}>
                {label(link.subject)}{" "}
                {link.kind === "control" ? "controlled by" : "uses"}{" "}
                {link.parent}
              </span>
            ))}
          </div>
        )}
      </details>
      <small>
        {r.new_conflict
          ? "Inspect the relationship independently. This finding does not establish collusion."
          : "A shared supplier or a role reversal alone cannot establish wrongdoing."}
      </small>
    </section>
  );
}
