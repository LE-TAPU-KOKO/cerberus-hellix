import { type Lineage } from "./domain";
import { ArrowRight } from "lucide-react";

export function LineageDetail({
  record: r,
  jump,
}: {
  record: Lineage;
  jump: (id: string) => void;
}) {
  const p = r.panel;
  return (
    <section className="trustDetail lineageDetail" data-decision={r.decision}>
      <div className="line">
        <strong>Independent provenance</strong>
        <b>
          {r.decision} · {r.reason}
        </b>
      </div>
      {p.conflicts.map((x) => (
        <div className="controlTrail" key={x.pair.join("-") + x.root}>
          <div>
            <small>{x.pair.join(" and ")} share a controller</small>
            <strong>{x.root}</strong>
          </div>
          <b>
            {x.votes} independent {x.votes === 1 ? "vote" : "votes"} · 3
            required
          </b>
        </div>
      ))}
      {r.cycles.map((x) => (
        <div key={x.role}>
          <p>
            {x.actors.length - 1} people form a closed approval chain.{" "}
            {p.adverse[x.role]} independent groups report adverse history for
            the returning {x.role} witness.
          </p>
          <div className="grantPath">
            {x.actors.map((v, i) => (
              <span key={i}>
                {v} {i < x.actors.length - 1 && <ArrowRight size={13} />}
              </span>
            ))}
          </div>
          <div className="line">
            {x.cases.map((id) => (
              <button key={id} className="default" onClick={() => jump(id)}>
                Open {id}
              </button>
            ))}
          </div>
        </div>
      ))}
      {r.truncated && (
        <p>The search reached its limit. Additional relationships may exist.</p>
      )}
      <div className="grantPath">
        <span>
          Usable groups · {p.valid} / {p.groups}
        </span>
        <span>Matching clear maps and audits · {p.matches}</span>
        {p.divided && <span>Conflicting reports</span>}
      </div>
      <details>
        <summary>Inspect sources and shared origins</summary>
        <div className="intentGrid">
          <table>
            <thead>
              <tr>
                <th>Issuer / origin</th>
                <th>Group</th>
                <th>Ownership</th>
                <th>Prior audit findings</th>
              </tr>
            </thead>
            <tbody>
              {p.reports.map((x) => (
                <tr key={x.issuer}>
                  <th>
                    {x.issuer}
                    <br />
                    {x.roots?.join(", ")}
                  </th>
                  <td>{x.group ?? "—"}</td>
                  <td data-alert={x.map === "conflict"}>{x.map ?? x.status}</td>
                  <td>
                    {x.grades
                      ? Object.entries(x.grades).map(([k, v]) => (
                          <div key={k} data-alert={v === "adverse"}>
                            {k} · {v}
                          </div>
                        ))
                      : "Excluded"}
                    {x.as_of && <small>As of {x.as_of.slice(0, 10)}</small>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p>
          Registries sharing an operator or upstream source count together.
          Group names identify the first registered issuer in each group.
        </p>
      </details>
      <small>
        Use the earlier checks below to compare the original account with the
        independent evidence. Review is a request for investigation.
      </small>
    </section>
  );
}
