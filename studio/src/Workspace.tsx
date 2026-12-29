import { useState, useEffect } from "react";
import { Radio, Trash2, ArrowUpRight, Bookmark, Download } from "lucide-react";
import { type Case, download } from "./domain";

type Feed = {
  stream: string;
  count: number;
  revision: number;
  received: string;
};
type Saved = {
  id: string;
  txn: string;
  status: string;
  note: string;
  saved: string;
  service: string;
  outcome: string;
  sample: number;
};
export type Snapshot = {
  raw: string;
  sample: boolean;
  revision?: number;
  report?: { outcome?: string; budget: number; require_chain: boolean };
};
export async function read<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch("/api/" + url, init);
  if (!response.ok)
    throw Error((await response.json()).detail || "Unavailable");
  return response.json();
}
export function SaveCase({
  view,
  strict,
  budget,
}: {
  view: Case;
  strict: boolean;
  budget: number;
}) {
  const [note, setNote] = useState("");
  const [status, setStatus] = useState("Open");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  async function save() {
    setBusy(true);
    const raw = view.events
      .map(({ source, ...e }) => JSON.stringify(e))
      .join("\n");
    try {
      await read("memory", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          raw,
          sample: view.verification.profile === "sample",
          note,
          budget,
          require_chain: strict,
          status,
        }),
      });
      setMessage("Saved in Workspace · Investigation memory");
    } catch (e) {
      setMessage(String(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <details className="saveCase">
      <summary>Save investigation</summary>
      <p>
        Stores this evidence view, a new run with the selected settings and your
        note in local SQLite. Notes stay outside the evidence and planner.
      </p>
      <textarea
        aria-label="Review note"
        maxLength={1200}
        placeholder="What should the next reviewer check?"
        value={note}
        onChange={(e) => {
          setMessage("");
          setNote(e.target.value);
        }}
      />
      <div className="line">
        <select
          aria-label="Review status"
          value={status}
          onChange={(e) => {
            setMessage("");
            setStatus(e.target.value);
          }}
        >
          {["Open", "Escalated", "Reviewed"].map((s) => (
            <option key={s}>{s}</option>
          ))}
        </select>
        <button className="default" disabled={busy} onClick={save}>
          <Bookmark size={15} />
          Save snapshot
        </button>
      </div>
      {message && <p role="status">{message}</p>}
    </details>
  );
}
export function Workspace({
  open,
}: {
  open: (item: Snapshot, name: string, feed?: string) => Promise<void>;
}) {
  const [feeds, setFeeds] = useState<Feed[]>([]);
  const [saved, setSaved] = useState<Saved[]>([]);
  const [paused, pause] = useState(false);
  const [q, search] = useState("");
  const [error, fail] = useState("");
  const [stale, setStale] = useState(false);
  const [pending, setPending] = useState("");
  useEffect(() => {
    let gone = false;
    async function tick() {
      try {
        const f = await read<Feed[]>("live");
        if (!gone) {
          setFeeds(f);
          setStale(false);
        }
      } catch {
        if (!gone) setStale(true);
      }
    }
    if (!paused) void tick();
    const id = paused ? undefined : setInterval(tick, 3000);
    return () => {
      gone = true;
      clearInterval(id);
    };
  }, [paused]);
  useEffect(() => {
    read<Saved[]>("memory")
      .then(setSaved)
      .catch((e) => fail(String(e)));
  }, []);
  async function act(path: string, what: string, name: string, feed?: string) {
    fail("");
    setPending(path);
    try {
      if (what === "remove") {
        if (
          !confirm(
            "Permanently remove this local " +
              (feed ? "stream" : "snapshot") +
              "?",
          )
        )
          return;
        await read(path, { method: "DELETE" });
        setFeeds(await read("live"));
        setSaved(await read("memory"));
        return;
      }
      const item = await read<Snapshot>(path);
      if (what === "export")
        download(
          feed ? "stream.jsonl" : "investigation.json",
          feed ? item.raw : JSON.stringify(item, null, 2),
        );
      else await open(item, name, feed);
    } catch (e) {
      fail(String(e));
    } finally {
      setPending("");
    }
  }
  const matches = saved.filter((m) =>
    [m.service, m.txn, m.note, m.status, m.outcome]
      .join(" ")
      .toLowerCase()
      .includes(q.toLowerCase().trim()),
  );
  return (
    <div className="shelf">
      <section className="panel">
        <div className="line">
          <h2>
            <Radio size={19} />
            Live feeds
          </h2>
          <button className="default" onClick={() => pause(!paused)}>
            {paused ? "Resume" : "Pause updates"}
          </button>
        </div>
        <p>
          {stale
            ? "Connection lost. Showing the last update."
            : paused
              ? "Updates paused. Forwarding continues."
              : "Checking every 3 seconds."}{" "}
          Open a snapshot to investigate a stable set of records.
        </p>
        {feeds.map((f) => (
          <article key={f.stream}>
            <div className="line">
              <strong>{f.stream}</strong>
              <small>{f.count.toLocaleString()} events</small>
            </div>
            <small>Received {new Date(f.received).toLocaleString()}</small>
            <div className="line">
              <button
                disabled={!!pending}
                className="default"
                onClick={() =>
                  act("live/" + f.stream, "open", f.stream, f.stream)
                }
              >
                Open feed <ArrowUpRight size={14} />
              </button>
              <button
                aria-label={"Export " + f.stream}
                onClick={() =>
                  act("live/" + f.stream, "export", f.stream, f.stream)
                }
              >
                <Download size={16} />
              </button>
              <button
                aria-label={"Remove " + f.stream}
                onClick={() =>
                  act(
                    "live/" + f.stream + "?revision=" + f.revision,
                    "remove",
                    f.stream,
                    f.stream,
                  )
                }
              >
                <Trash2 size={16} />
              </button>
            </div>
          </article>
        ))}
        <div className="well">
          <strong>
            {feeds.length ? "Add another feed" : "Connect a local JSONL export"}
          </strong>
          <p>
            From the repository with the virtual environment active, replace the
            file name with your Zeek, EVE or Hellix export.
          </p>
          <code>python -m hellix.forward edge http.jsonl --follow</code>
        </div>
        <p>
          Single-user storage on this device. Streams stop accepting new events
          at 10,000 observations or 5 MiB. Export before removal.
        </p>
      </section>
      <section className="panel">
        <div className="line">
          <h2>
            <Bookmark size={18} />
            Investigation memory
          </h2>
          <small>{saved.length} saved</small>
        </div>
        <p>
          Reopen to verify evidence with today's collector keys. The original
          report stays in the export.
        </p>
        <input
          type="search"
          aria-label="Find snapshots"
          value={q}
          placeholder="Find a service, note, case or status"
          onChange={(e) => search(e.target.value)}
        />
        {!matches.length && (
          <div className="well">
            {saved.length
              ? "No matches."
              : "Open Investigator in a case and choose Save investigation to keep a snapshot here."}
          </div>
        )}
        {matches.map((m) => (
          <article key={m.id}>
            <div className="line">
              <strong>
                {m.service} · {m.txn}
              </strong>
              <span className="eyebrow">{m.status}</span>
            </div>
            <small>
              {m.sample ? "Sample" : "Local"} ·{" "}
              {new Date(m.saved).toLocaleString()} · {m.outcome}
            </small>
            {m.note && <p className="note">{m.note}</p>}
            <div className="line">
              <button
                className="default"
                disabled={!!pending}
                onClick={() => act("memory/" + m.id, "open", m.txn)}
              >
                Reopen <ArrowUpRight size={14} />
              </button>
              <button
                aria-label={"Export " + m.txn}
                onClick={() => act("memory/" + m.id, "export", m.txn)}
              >
                <Download size={16} />
              </button>
              <button
                aria-label={"Remove " + m.txn}
                onClick={() => act("memory/" + m.id, "remove", m.txn)}
              >
                <Trash2 size={16} />
              </button>
            </div>
          </article>
        ))}
      </section>
      {error && <p role="alert">{error}</p>}
    </div>
  );
}
export function Updates({
  feed,
  revision,
  open,
}: {
  feed: string;
  revision: number;
  open: (item: Snapshot, name: string, feed?: string) => Promise<void>;
}) {
  const [state, set] = useState("Checking feed…");
  const [error, fail] = useState("");
  useEffect(() => {
    let gone = false;
    async function check() {
      try {
        const feeds = await read<Feed[]>("live");
        const current = feeds.find((x) => x.stream === feed);
        if (!gone)
          set(
            !current
              ? "Feed removed"
              : current.revision !== revision
                ? "New events available"
                : "Up to date",
          );
      } catch {
        if (!gone) set("Feed unavailable");
      }
    }
    void check();
    const id = setInterval(check, 3000);
    return () => {
      gone = true;
      clearInterval(id);
    };
  }, [feed, revision]);
  return (
    <button
      className="default"
      onClick={() => {
        fail("");
        read<Snapshot>("live/" + feed)
          .then((item) => open(item, feed, feed))
          .catch((e) => fail(String(e)));
      }}
    >
      <Radio size={14} />
      {error || state} · Refresh
    </button>
  );
}
