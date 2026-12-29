// Software projection for browsers with disabled WebGL. Rotate each cross-section
// around the moving curve's tangent, then paint the furthest facets first.
export function projectedLoop(canvas: HTMLCanvasElement, mode: string) {
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  const count = 116,
    lobes = mode === "range" ? 3 : 2;
  const palette =
    mode === "live"
      ? [218, 177, 154, 215]
      : mode === "range"
        ? [251, 326, 25, 326, 235]
        : [236, 190, 257, 326, 230];
  let frame = 0,
    prev = -100,
    w = 0,
    h = 0;
  const { sin, cos, PI } = Math;
  function draw(clock: number) {
    if (!w || !h) return;
    const t = clock * 0.001 * (mode === "live" ? 1.45 : 1);
    const scale = Math.min(w / 5.4, h / 4.55);
    const pitch = 0.46 + 0.2 * sin(0.8 * t),
      roll = 0.35 + 0.28 * cos(0.65 * t);
    function point(a: number, v: number, r: number) {
      const twist = a * lobes * 0.5 + 0.59 * t;
      const radius =
        1.24 + 0.225 * cos(lobes * a) + v * cos(twist) - r * sin(twist);
      const x = 1.19 * radius * cos(a),
        y = radius * sin(a),
        z = 0.61 * sin(lobes * a) + v * sin(twist) + r * cos(twist);
      const yy = y * cos(pitch) - z * sin(pitch),
        zz = y * sin(pitch) + z * cos(pitch);
      return [
        w * 0.5 + scale * (x * cos(roll) - yy * sin(roll)),
        h * 0.5 + scale * (x * sin(roll) + yy * cos(roll)),
        zz,
      ];
    }
    ctx!.clearRect(0, 0, w, h);
    const fins = Array.from({ length: count }, (_, i) => {
      const a = (2 * PI * i) / count,
        depth = point(a, 0, 0)[2];
      const p = (i / count) * (palette.length - 1),
        k = Math.floor(p),
        delta = palette[k + 1] - palette[k];
      const hue = palette[k] + (((delta + 540) % 360) - 180) * (p - k);
      const b = 0.49 + 0.08 * cos(2 * a),
        d = 0.24 + 0.07 * sin(3 * a);
      return {
        depth,
        hue,
        pts: [
          point(a, -b, -d),
          point(a, b, -d),
          point(a, b, d),
          point(a, -b, d),
        ],
      };
    });
    for (const { depth, hue, pts } of fins.sort((a, b) => a.depth - b.depth)) {
      const [x, y] = pts[0],
        light = 48 + depth * 12;
      const grad = ctx!.createLinearGradient(x, y, pts[2][0], pts[2][1]);
      grad.addColorStop(0, `hsl(${hue} 86% ${light + 16}%)`);
      grad.addColorStop(0.48, `hsl(${hue} 79% ${light - 9}%)`);
      grad.addColorStop(1, `hsl(${hue} 95% ${light + 23}%)`);
      ctx!.beginPath();
      ctx!.moveTo(x, y);
      for (let i = 1; i < pts.length; i++) ctx!.lineTo(pts[i][0], pts[i][1]);
      ctx!.closePath();
      ctx!.fillStyle = grad;
      ctx!.fill();
      ctx!.strokeStyle = "rgba(255,255,255,.55)";
      ctx!.lineWidth = 0.8;
      ctx!.stroke();
    }
  }
  function animate(now: number) {
    if (
      !document.hidden &&
      now - prev >= 38 &&
      canvas.getBoundingClientRect().bottom > 0
    ) {
      draw(now);
      prev = now;
    }
    frame = requestAnimationFrame(animate);
  }
  function resize() {
    w = canvas.clientWidth;
    h = canvas.clientHeight;
    const density = Math.min(2, devicePixelRatio);
    canvas.width = Math.round(w * density);
    canvas.height = Math.round(h * density);
    ctx!.setTransform(density, 0, 0, density, 0, 0);
  }
  const observer = new ResizeObserver(resize);
  observer.observe(canvas);
  resize();
  frame = requestAnimationFrame(animate);
  return () => {
    cancelAnimationFrame(frame);
    observer.disconnect();
  };
}
