import { memo, useEffect, useRef, useState } from "react";
import { Pause, Play } from "lucide-react";
import { projectedLoop } from "./projectedLoop";

const motionKey = "hellix.hero.motion";
function initialMotion() {
  try {
    const choice = localStorage.getItem(motionKey);
    if (choice === "play" || choice === "pause") return choice === "play";
  } catch {
    /* Storage can be disabled in a private window. */
  }
  return !matchMedia("(prefers-reduced-motion: reduce)").matches;
}

export default memo(function Orb({
  live = false,
  range = false,
}: {
  live?: boolean;
  range?: boolean;
}) {
  const mode = range ? "range" : live ? "live" : "ready";
  const [playing, setPlaying] = useState(initialMotion);
  const [lite, setLite] = useState(false);
  const [ready, setReady] = useState("");
  const ref = useRef<HTMLCanvasElement>(null);
  const play = (next: boolean) => {
    setPlaying(next);
    try {
      localStorage.setItem(motionKey, next ? "play" : "pause");
    } catch {
      /* Session only. */
    }
  };
  useEffect(() => {
    const m = matchMedia("(prefers-reduced-motion: reduce)");
    const changed = () => {
      try {
        localStorage.removeItem(motionKey);
      } catch {
        /* Session only. */
      }
      setPlaying(!m.matches);
    };
    m.addEventListener("change", changed);
    return () => m.removeEventListener("change", changed);
  }, []);
  useEffect(() => {
    setReady("");
    const canvas = ref.current;
    if (!playing || !canvas) return;
    let cancelled = false;
    let clean: (() => void) | undefined;
    const fail = () => {
      if (cancelled) return;
      setReady("");
      if (!lite) setLite(true);
      else setPlaying(false);
    };
    canvas.addEventListener("webglcontextlost", fail);
    const init = async () => {
      const render = lite
        ? projectedLoop
        : (await import("./sculpture")).sculpture;
      if (cancelled) return;
      clean = render(canvas, mode);
      if (clean) setReady(mode);
      else fail();
    };
    void init().catch(fail);
    return () => {
      cancelled = true;
      canvas.removeEventListener("webglcontextlost", fail);
      clean?.();
    };
  }, [mode, playing, lite]);
  const active = playing && ready === mode;
  const label = playing ? "Pause 3D" : "Play 3D";
  return (
    <>
      <div
        className="artifact"
        aria-hidden="true"
        data-motion={
          active ? (lite ? "canvas" : "webgl") : playing ? "loading" : "paused"
        }
      >
        <img
          src={"/art/" + mode + ".webp"}
          alt=""
          style={{ opacity: active ? 0 : 1 }}
        />
        {playing && (
          <canvas
            key={mode + lite}
            ref={ref}
            style={{ opacity: active ? 1 : 0 }}
          />
        )}
      </div>
      <button
        type="button"
        className="motionSwitch"
        title={label + " animation" + (lite ? " · lightweight mode" : "")}
        onClick={() => play(!playing)}
      >
        {playing ? (
          <Pause size={13} fill="currentColor" aria-hidden />
        ) : (
          <Play size={13} fill="currentColor" aria-hidden />
        )}
        {label}
      </button>
    </>
  );
});
