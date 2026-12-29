import { useState } from "react";
import {
  ArrowUpRight,
  ShieldCheck,
  Activity,
  ArrowLeft,
  LockKeyhole,
  CircleAlert,
} from "lucide-react";
import "./campus.css";
export type Finding = {
  title: string | null;
  why: string | null;
  refs: string[];
  seconds: number | null;
  rule: string;
};
type Run = Finding & {
  token: string;
  rows: { label: string; status: number; when: number; id: string }[];
  message: string;
};
export default function Campus({
  finish,
}: {
  finish: (token: string) => void;
}) {
  const [data, set] = useState<Run>(),
    [pending, setPending] = useState(false),
    [error, fail] = useState("");
  async function open(key: string) {
    if (pending) return;
    setPending(true);
    fail("");
    try {
      const r = await fetch("/api/protect/campus/" + key, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Hellix": "protect" },
        body: JSON.stringify(data ? { token: data.token } : {}),
      });
      const v = await r.json();
      if (!v.rows) throw Error(v.detail || "Session unavailable");
      set(v);
    } catch (e) {
      fail(String(e));
    } finally {
      setPending(false);
    }
  }
  const last = data?.rows.at(-1);
  return (
    <div className="camp">
      <a href="#protect">
        <ArrowLeft size={16} /> Overview
      </a>
      <div className="campHeading">
        <div>
          <h1>Intrusion detection</h1>
          <p>Local training portal · Student account · No real student data</p>
        </div>
        {data ? (
          <button
            className="pSolid"
            disabled={pending || !last}
            onClick={() => finish(data.token)}
          >
            Stop & investigate <ArrowUpRight size={18} />
          </button>
        ) : (
          <button
            className="pGo"
            disabled={pending}
            onClick={() => open("begin")}
          >
            Start monitoring
          </button>
        )}
      </div>
      {error && (
        <p role="alert">{error} · Return to Overview and start again.</p>
      )}
      <div className="campCols">
        <section className="pCard">
          <h2>
            <ShieldCheck size={21} /> College portal
          </h2>
          <p>
            Open a page as a student. The portal checks access on every request.
          </p>
          {["Student pages", "Staff only"].map((name, i) => (
            <div key={name}>
              <h3>{name}</h3>
              {(i
                ? [
                    ["marks", "Grade editor"],
                    ["exams", "Exam papers"],
                    ["records", "Student records"],
                  ]
                : [
                    ["timetable", "My timetable"],
                    ["library", "My library"],
                  ]
              ).map(([key, label]) => (
                <button
                  key={key}
                  className="campLink"
                  disabled={!data || pending || data.rows.length >= 32}
                  onClick={() => open(key)}
                >
                  {label}
                  {i ? <LockKeyhole size={16} /> : <ArrowUpRight size={17} />}
                </button>
              ))}
            </div>
          ))}
          {last && (
            <div
              key={last.id}
              className={"campMsg " + (last.status === 403 ? "refused" : "")}
            >
              {data?.message}
            </div>
          )}
        </section>
        <section className="pCard">
          <h2>
            <Activity size={21} /> Hellix monitor
          </h2>
          <div
            aria-live="polite"
            key={data?.title || "ok"}
            className={"campStatus " + (data?.title ? "alarm" : "")}
          >
            <small>
              {data?.title ? <CircleAlert size={17} /> : <i />}{" "}
              {data?.title ? "INTRUSION ALERT" : data ? "MONITORING" : "READY"}{" "}
              · IDS-01
            </small>
            <h2>
              {data?.title ||
                (data ? "No alert yet" : "Watch for restricted access")}
            </h2>
            <p>
              {data?.title
                ? "Three different staff pages denied in " +
                  data.seconds +
                  " seconds. The portal refused access."
                : "Alert when this session receives denials for three different staff pages within 60 seconds."}
            </p>
          </div>
          <h3>Server responses · {data?.rows.length || 0}</h3>
          <div className="campRows">
            {!last ? (
              <p>
                {data
                  ? "Try My timetable first."
                  : "Start monitoring to record the portal responses."}
              </p>
            ) : (
              data?.rows
                .slice()
                .reverse()
                .map((r) => (
                  <div className="campRow" key={r.id}>
                    <time>
                      {new Date(r.when * 1000).toTimeString().slice(0, 8)}
                    </time>
                    <span>{r.label}</span>
                    <b className={r.status === 403 ? "refused" : ""}>
                      {r.status === 403 ? "403 Denied" : "200 Allowed"}
                    </b>
                  </div>
                ))
            )}
          </div>
          <p className="campNote">
            Only this portal is monitored. Stop to save your report.
          </p>
        </section>
      </div>
    </div>
  );
}
