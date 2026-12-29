import * as T from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";

// A stack of machined optical fins follows a closed parametric knot.
// Broad white soft boxes and narrow highlights give each fin a polished edge.
export function sculpture(
  canvas: HTMLCanvasElement,
  mode: string,
  still = false,
) {
  const gl = canvas.getContext("webgl2", {
    alpha: true,
    antialias: true,
    preserveDrawingBuffer: still,
  });
  if (!gl || gl.isContextLost()) return;
  const renderer = new T.WebGLRenderer({
    canvas,
    context: gl,
    alpha: true,
    antialias: true,
    preserveDrawingBuffer: still,
  });
  const scene = new T.Scene(),
    camera = new T.OrthographicCamera(-3, 3, 2, -2, 0.01, 50);
  camera.position.z = 10;
  const root = new T.Group();
  scene.add(root);
  const live = mode === "live",
    range = mode === "range";
  const colorStops = (
    live
      ? ["#132a82", "#055cea", "#00c2b2", "#7cffe3", "#058ed1", "#132a82"]
      : range
        ? [
            "#3021c4",
            "#9350ff",
            "#ed5f92",
            "#ff9146",
            "#ffd582",
            "#e85acc",
            "#505cff",
            "#2240da",
            "#3021c4",
          ]
        : [
            "#121c87",
            "#2658fd",
            "#45e3f4",
            "#5a83ff",
            "#5e2ed7",
            "#fe76be",
            "#ffa06e",
            "#7461ff",
            "#121c87",
          ]
  ).map((v) => new T.Color(v));
  const colorAt = (p: number) => {
    const s = (p % 1) * (colorStops.length - 1);
    return colorStops[Math.floor(s)]
      .clone()
      .lerp(colorStops[Math.floor(s) + 1], s % 1);
  };
  const mat = new T.ShaderMaterial({
    uniforms: { twist: { value: 0 } },
    vertexShader: `
 uniform float twist;
 varying vec3 N; varying vec3 C; varying vec3 P;
 void main(){ C=instanceColor; P=position;
 float a=cos(twist), b=sin(twist);
 mat2 spin=mat2(a,b,-b,a);
 vec3 p=position; p.xy=spin*p.xy;
 vec3 n=normal; n.xy=spin*n.xy;
 N=normalize(normalMatrix*mat3(instanceMatrix)*n); gl_Position=projectionMatrix*modelViewMatrix*instanceMatrix*vec4(p,1.);}`,
    fragmentShader: `varying vec3 N; varying vec3 C; varying vec3 P;
 void main(){
 vec3 n=normalize(N); vec3 r=reflect(vec3(0.,0.,-1.),n);
 float f=pow(1.-abs(n.z),3.);
 float band=pow(max(dot(r,normalize(vec3(-.45,.65,1.))),0.),8.);
 float stripe=pow(max(1.-abs(r.y+r.x*.33-.34),0.),18.);
 float l=.50+.39*n.y-.16*n.x+.36*P.x;
 vec3 c=C*(.17+1.3*l*l)+vec3(.019,.023,.05)*max(l,0.)+.4*band+stripe*.69+f*(.28+.64*C);
 c+=.10*pow(abs(P.x)*1.95,9.)+.10*pow(abs(P.y)*1.96,9.);
 gl_FragColor=vec4(c,1.);
 #include <colorspace_fragment>
 }`,
  });
  const tau = Math.PI * 2,
    num = range ? 172 : 154;
  const geo = new RoundedBoxGeometry(1, 1, 0.085, 2, 0.04);
  const fins = new T.InstancedMesh(geo, mat, num);
  root.add(fins);
  function point(u: number) {
    const q = range ? 3 : 2,
      rad = 1.23 + 0.26 * Math.cos(q * u);
    return new T.Vector3(
      rad * Math.cos(u) * 1.23,
      rad * Math.sin(u),
      0.63 * Math.sin(q * u),
    );
  }
  const o = new T.Object3D(),
    tangent = new T.Vector3();
  for (let i = 0; i < num; i++) {
    const u = (i / num) * tau;
    o.position.copy(point(u));
    tangent
      .copy(point(u + 0.001))
      .sub(point(u - 0.001))
      .normalize();
    o.up.set(Math.cos(u), Math.sin(u), 0);
    o.lookAt(o.position.clone().add(tangent));
    o.rotateZ(u * (range ? 1.5 : 1) + 0.55);
    o.scale.set(
      0.57 + 0.23 * Math.sin(3 * u),
      1.13 + 0.18 * Math.cos(2 * u),
      0.55,
    );
    o.updateMatrix();
    fins.setMatrixAt(i, o.matrix);
    fins.setColorAt(i, colorAt(i / num));
  }
  const dust = new T.InstancedMesh(
    new T.SphereGeometry(1, 10, 8),
    new T.MeshBasicMaterial(),
    105,
  );
  root.add(dust);
  for (let i = 0; i < 105; i++) {
    const a = i * 2.39996,
      d = 1.7 + 0.94 * (0.5 + 0.5 * Math.cos(i * 36));
    o.position.set(
      d * Math.cos(a) * 1.22,
      d * Math.sin(a),
      0.7 * Math.cos(3 * a),
    );
    o.scale.setScalar(i % 10 === 0 ? 0.038 : 0.006 + 0.009 * Math.sin(i) ** 2);
    o.updateMatrix();
    dust.setMatrixAt(i, o.matrix);
    dust.setColorAt(i, colorAt(i / 105));
  }
  let prev = -100,
    frame = 0,
    px = 0,
    py = 0,
    tx = 0,
    ty = 0;

  const resize = () => {
    const w = canvas.clientWidth,
      h = canvas.clientHeight;
    if (!h || !w) return;
    renderer.setPixelRatio(still ? 1 : Math.min(1.6, devicePixelRatio));
    renderer.setSize(w, h, false);
    camera.top = Math.max(2.17, (2.65 * h) / w);
    camera.bottom = -camera.top;
    camera.right = (camera.top * w) / h;
    camera.left = -camera.right;
    camera.updateProjectionMatrix();
    draw(0);
  };
  function draw(time: number) {
    const t = time * 0.001 * (live ? 1.7 : 1);
    px += (tx - px) * 0.08;
    py += (ty - py) * 0.08;
    mat.uniforms.twist.value = t * 0.63;
    root.rotation.set(
      -0.45 + 0.19 * Math.sin(t * 0.55) + py,
      0.36 + 0.26 * Math.cos(0.43 * t) + px,
      0.44 + 0.3 * Math.sin(t * 0.73),
    );
    root.position.y = Math.sin(t * 1.3) * 0.05;
    dust.rotation.z = t * 0.09;
    renderer.render(scene, camera);
  }
  const pointer = (e: PointerEvent) => {
    tx = (e.clientX / innerWidth - 0.5) * 0.45;
    ty = (e.clientY / innerHeight - 0.5) * 0.4;
  };
  const animate = (t: number) => {
    if (
      !document.hidden &&
      t - prev > 32 &&
      canvas.getBoundingClientRect().bottom > 0
    ) {
      draw(t);
      prev = t;
    }
    frame = requestAnimationFrame(animate);
  };
  resize();
  const observer = new ResizeObserver(resize);
  if (!still) {
    observer.observe(canvas);
    window.addEventListener("pointermove", pointer);
    frame = requestAnimationFrame(animate);
  }
  return () => {
    cancelAnimationFrame(frame);
    window.removeEventListener("pointermove", pointer);
    observer.disconnect();
    fins.dispose();
    dust.dispose();
    geo.dispose();
    dust.geometry.dispose();
    dust.material.dispose();
    mat.dispose();
    renderer.dispose();
    renderer.forceContextLoss();
  };
}
