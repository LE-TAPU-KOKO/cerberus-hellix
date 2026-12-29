import { useState } from "react";
import { ChevronRight, Search, Server } from "lucide-react";
import type { Case, Report } from "./domain";

const sources = [
  "Network",
  "Detection",
  "Gateway",
  "Authorization",
  "Application",
  "Audit",
  "Review",
];
export function Services({
  items,
  behavior,
  activity,
  inspect,
  open,
}: {
  items: Case[];
  behavior: Report["behavior"];
  activity: Report["activity"];
  inspect: (lead: Report["activity"][number]) => void;
  open: (name: string) => void;
}) {
  const [filter, setFilter] = useState("");
  const [count, setCount] = useState(50);
  const groups = new Map<string, Case[]>();
  for (const item of items) {
    const names = new Set(item.events.map((e) => e.service));
    for (const name of names) {
      if (!groups.has(name)) groups.set(name, []);
      groups.get(name)!.push(item);
    }
  }
  const services = [...groups]
    .filter(([name]) =>
      name.toLowerCase().includes(filter.trim().toLowerCase()),
    )
    .sort((a, b) => b[1].length - a[1].length);
  return (
    <div className="panel lab services">
      <div className="line">
        <h2>Evidence coverage</h2>
        <label className="search">
          <Search size={15} />
          <input
            type="search"
            aria-label="Find service"
            placeholder="Find service"
            value={filter}
            onChange={(e) => {
              setFilter(e.target.value);
              setCount(50);
            }}
          />
        </label>
      </div>
      <p>
        {groups.size} services · Each column counts transactions with an
        observation from that source. A missing source does not establish a safe
        outcome. Select a service to open its cases.
      </p>
      <div className="seqGrid cohort">
        <div>
          <small>Signed entity records</small>
          <strong>{behavior.facts}</strong>
        </div>
        <div>
          <small>Prior links</small>
          <strong>{behavior.links}</strong>
        </div>
        <div>
          <small>Sign-in steps</small>
          <strong>{behavior.steps}</strong>
        </div>
      </div>
      <p>
        Identity model · {behavior.state} {behavior.version} ·{" "}
        {behavior.ambiguous} ambiguous links omitted
      </p>
      <details open={activity.length > 0}>
        <summary>Repeated signed denials · {activity.length} leads</summary>
        <p>
          Peak five-minute windows with at least five distinct transactions per
          service, principal and operation. Retried operations can be
          legitimate. Inspect the last denial before escalating.
        </p>
        {!!activity.length && (
          <div className="table">
            <table>
              <thead>
                <tr>
                  <th>Service</th>
                  <th>Principal</th>
                  <th>Operation</th>
                  <th>Transactions</th>
                  <th>Window end · UTC</th>
                  <th>Evidence</th>
                </tr>
              </thead>
              <tbody>
                {activity.map((lead) => (
                  <tr key={lead.id}>
                    <th>{lead.service}</th>
                    <td>{lead.principal}</td>
                    <td>{lead.operation}</td>
                    <td>{lead.count}</td>
                    <td>{lead.last}</td>
                    <td>
                      <button className="default" onClick={() => inspect(lead)}>
                        {lead.id}
                        <ChevronRight size={14} />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </details>
      <div className="table">
        <table>
          <thead>
            <tr>
              <th>Service</th>
              <th>Cases</th>
              {sources.map((s) => (
                <th key={s}>{s}</th>
              ))}
              <th>Verified impact</th>
            </tr>
          </thead>
          <tbody>
            {services.slice(0, count).map(([name, cases]) => {
              const seen = cases.map(
                (c) =>
                  new Set(
                    c.events
                      .filter((e) => e.service === name)
                      .map((e) => e.source),
                  ),
              );
              return (
                <tr key={name}>
                  <th>
                    <button className="service" onClick={() => open(name)}>
                      <Server size={16} />
                      {name}
                      <ChevronRight size={15} />
                    </button>
                  </th>
                  <td>{cases.length}</td>
                  {sources.map((s) => {
                    const n = seen.filter((set) => set.has(s)).length;
                    return (
                      <td key={s} className={n ? "pass" : ""}>
                        <div>{n || "—"}</div>
                        <div className="meter">
                          <div
                            style={{ width: (100 * n) / cases.length + "%" }}
                          />
                        </div>
                      </td>
                    );
                  })}
                  <td>
                    {
                      cases.filter((c) => c.verdict === "Impact confirmed")
                        .length
                    }
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {!services.length && <p>No matching service.</p>}
      {services.length > count && (
        <button className="default load" onClick={() => setCount(count + 50)}>
          Show more
        </button>
      )}
    </div>
  );
}

export function Related({
  item,
  items,
  open,
}: {
  item: Case;
  items: Case[];
  open: (id: string) => void;
}) {
  const links = new Map<string, { other: Case; via: string }>();
  const times = item.events.map((e) => Date.parse(e.at));
  const start = Math.min(...times) - 300000,
    end = Math.max(...times) + 300000;
  for (const field of ["trace", "change_id", "resource"] as const) {
    const ids = new Set(item.events.map((e) => e[field]).filter(Boolean));
    if (!ids.size) continue;
    for (const other of items) {
      if (other.id === item.id || links.has(other.id)) continue;
      const match = other.events.find(
        (e) =>
          ids.has(e[field]) &&
          Date.parse(e.at) >= start &&
          Date.parse(e.at) <= end,
      );
      if (match) links.set(other.id, { other, via: field.replace("_", " ") });
    }
  }
  if (!links.size) return null;
  return (
    <section className="related">
      <h3>Related transactions · {links.size}</h3>
      <p>
        Shared identifiers within five minutes are investigation leads. They do
        not contribute to the verdict.
      </p>
      {[...links.values()].slice(0, 8).map(({ other, via }) => (
        <button
          key={other.id}
          className="line trust"
          onClick={() => open(other.id)}
        >
          <code>{other.id}</code>
          {other.service}
          <span>Shared {via}</span>
          <ChevronRight size={14} />
        </button>
      ))}
    </section>
  );
}
