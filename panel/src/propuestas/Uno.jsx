import { useEffect, useRef, useState } from "react";
import { usd } from "../lib/fmt";
import { anima } from "../lib/motor";
import { Avisos, Hacer, Lista, Nav, Nombre, Periodo, cel, desde, leFalta, mes, miles, pasos, quieto, reloj, serie, useHoy, useTam } from "./comun";
import "./uno.css";

/* Relieve de velas: tiempo × estrategia × dinero. Referencia: la curva de tipos en 3D del New York Times */
const VS = `attribute vec3 p;attribute vec3 n;attribute vec4 b;attribute vec4 c;
uniform mat4 vp;uniform float z,crece,alto,sombra,grosor;varying vec4 vc;varying vec3 vn;varying vec3 w;
void main(){float t=clamp(crece*1.6-b.x*.6-.0,0.,1.);t=1.-pow(1.-t,3.);
float g=c.a;vec3 q=vec3(b.x+p.x*b.y*g,mix(b.z,b.w,p.y)*alto*t,z+(p.z-.5)*grosor*g);
if(sombra>.5){q.x+=q.y*.42;q.z-=q.y*.34;q.y=.0015;}
w=q;vn=n;vc=c;gl_Position=vp*vec4(q,1.);}`;
const FS = `precision mediump float;varying vec4 vc;varying vec3 vn;varying vec3 w;uniform vec3 fondo,ojo;uniform float sombra,tenue,marca,paso;
void main(){float lej=smoothstep(.15,2.3,-w.z);
if(sombra>.5){gl_FragColor=vec4(0.,.02,.035,.5*(1.-tenue));return;}
float l=.42+.62*max(dot(vn,normalize(vec3(-.45,.8,.55))),0.)+.12*vn.z;
vec3 v=normalize(ojo-w);vec3 h=normalize(v+normalize(vec3(-.5,.7,.8)));
float e=pow(max(dot(vn,h),0.),28.)*.35;
vec3 k=mix(vc.rgb,vec3(.10,.30,.37),tenue*.8)*l+e*(1.-tenue*.6);
if(marca>-.5&&abs(w.x-marca)<paso)k+=.28;
gl_FragColor=vec4(mix(k,fondo,lej*.86*tenue+.0),1.);}`;
// cubo sin cara de abajo ni de atrás: no se ven nunca
const CUBO = (() => { const o = [], c = (a, b, d, e, n) => [a, b, d, a, d, e].forEach((q) => o.push(...q, ...n));
  c([0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1], [0, 0, 1]); c([0, 1, 1], [1, 1, 1], [1, 1, 0], [0, 1, 0], [0, 1, 0]);
  c([1, 0, 1], [1, 0, 0], [1, 1, 0], [1, 1, 1], [1, 0, 0]); c([0, 0, 0], [0, 0, 1], [0, 1, 1], [0, 1, 0], [-1, 0, 0]); return new Float32Array(o); })();
const mul = (a, b) => { const o = new Float32Array(16); for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) { let s = 0; for (let k = 0; k < 4; k++) s += a[k * 4 + j] * b[i * 4 + k]; o[i * 4 + j] = s; } return o; };
const camara = (yaw, alza, d, cx, cy, cz, fov, asp) => {
  const e = [cx + Math.sin(yaw) * Math.cos(alza) * d, cy + Math.sin(alza) * d, cz + Math.cos(yaw) * Math.cos(alza) * d];
  const z = [e[0] - cx, e[1] - cy, e[2] - cz].map((v) => v / d), l = Math.hypot(z[2], z[0]), x = [z[2] / l, 0, -z[0] / l], y = [z[1] * x[2], z[2] * x[0] - z[0] * x[2], -z[1] * x[0]];
  const V = new Float32Array([x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0, ...[x, y, z].map((q) => -(q[0] * e[0] + q[1] * e[1] + q[2] * e[2])), 1]);
  const f = 1 / Math.tan(fov / 2), P = new Float32Array([f / asp, 0, 0, 0, 0, f, 0, 0, 0, 0, -1.01, -1, 0, 0, -0.101, 0]);
  return [mul(P, V), e];
};

function motor3d(lienzo, etiquetas) {
  const gl = lienzo.getContext("webgl", { antialias: true, alpha: true, premultipliedAlpha: true, powerPreference: "high-performance" });
  const ins = gl?.getExtension("ANGLE_instanced_arrays");
  if (!gl || !ins) return null;
  const pr = gl.createProgram();
  for (const [t, s] of [[gl.VERTEX_SHADER, VS], [gl.FRAGMENT_SHADER, FS]]) { const h = gl.createShader(t); gl.shaderSource(h, s); gl.compileShader(h); gl.attachShader(pr, h); }
  gl.linkProgram(pr); if (!gl.getProgramParameter(pr, gl.LINK_STATUS)) return null;
  gl.useProgram(pr);
  const U = Object.fromEntries(["vp", "z", "crece", "alto", "sombra", "grosor", "fondo", "ojo", "tenue", "marca", "paso"].map((k) => [k, gl.getUniformLocation(pr, k)]));
  const A = Object.fromEntries(["p", "n", "b", "c"].map((k) => [k, gl.getAttribLocation(pr, k)]));
  Object.values(A).forEach((a) => gl.enableVertexAttribArray(a));
  const cubo = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, cubo); gl.bufferData(gl.ARRAY_BUFFER, CUBO, gl.STATIC_DRAW);
  gl.vertexAttribPointer(A.p, 3, gl.FLOAT, false, 24, 0); gl.vertexAttribPointer(A.n, 3, gl.FLOAT, false, 24, 12);
  [A.b, A.c].forEach((a) => ins.vertexAttribDivisorANGLE(a, 1));
  gl.enable(gl.DEPTH_TEST); gl.uniform3f(U.fondo, 0.027, 0.102, 0.129);
  const S = { filas: [], esc: 1, marca: -1, crece: 1, frente: 0, px: 0, sy: 0, W: 1, H: 1, d: 1, paso: 0.01 };
  const caja = (o, x, w, a, b, r, g, bl, fino) => o.push(x, w, Math.min(a, b), Math.max(a, b), r, g, bl, fino);
  return {
    S,
    filas(lista, sel) {
      S.filas.forEach((f) => gl.deleteBuffer(f.buf));
      let k = 0;
      S.filas = lista.map(({ n, c }) => {
        const o = [], N = c.v.length, w = 1 / N, es = n === sel, antes = S.filas.find((f) => f.n === n);
        c.v.forEach(([a, z, h, l], i) => {
          const x = i * w, sube = z >= a, bajo = Math.min(a, z);
          if (bajo > 0) caja(o, x + w * 0.06, w * 0.88, 0, bajo, ...(i >= c.ciego ? [0.10, 0.38, 0.46] : [0.055, 0.25, 0.32]), 1);
          caja(o, x + w * 0.06, w * 0.88, a, z === a ? a + S.esc * 0.002 : z, ...(sube ? [0.024, 0.769, 0.294] : [0.86, 0.86, 0.86]), 1);
          if (es) caja(o, x + w * 0.44, w * 0.12 / 0.3, l, h, 0.55, 0.62, 0.64, 0.3);
        });
        const buf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, buf); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(o), gl.STATIC_DRAW);
        return { n, buf, cuantos: o.length / 8, z1: es ? 0 : -(0.2 + k++ * 0.085), z: antes ? antes.z : es ? 0 : -(0.2 + (k - 1) * 0.085), es, sombra: es ? 1 : 0 };
      });
      S.paso = 0.5 / (lista[0]?.c.v.length || 1);
    },
    // devuelve true mientras algo se mueve
    pinta() {
      let vivo = false;
      for (const f of S.filas) { const d = f.z1 - f.z; if (Math.abs(d) > 0.0006) { f.z += d * 0.16; vivo = true; } else f.z = f.z1; }
      const asp = S.W / S.H, movil = S.W < 820, fr = S.frente;
      const yaw = (movil ? -0.42 : -0.5) * (1 - fr) + S.px * 0.22, alza = 0.3 * (1 - fr) + 0.02 + S.sy * 0.35;
      const ancho = movil ? 1.24 : 1.5, fov = 0.5, d = Math.max(ancho / asp / 2 / Math.tan(fov / 2), 0.62 / 2 / Math.tan(fov / 2)) * (movil ? 1.06 : 0.92) * (1 - 0.04 * fr);
      const [vp, ojo] = camara(yaw, alza, d, movil ? 0.5 : 0.44, movil ? 0.2 : 0.235, -0.12 * (1 - fr), fov, asp);
      gl.viewport(0, 0, lienzo.width, lienzo.height); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      gl.uniformMatrix4fv(U.vp, false, vp); gl.uniform3f(U.ojo, ...ojo); gl.uniform1f(U.alto, 0.44 / S.esc); gl.uniform1f(U.paso, S.paso); gl.uniform1f(U.grosor, 0.055);
      const una = (f, sombra) => {
        gl.bindBuffer(gl.ARRAY_BUFFER, f.buf); gl.vertexAttribPointer(A.b, 4, gl.FLOAT, false, 32, 0); gl.vertexAttribPointer(A.c, 4, gl.FLOAT, false, 32, 16);
        gl.uniform1f(U.z, f.z); gl.uniform1f(U.sombra, sombra); gl.uniform1f(U.tenue, f.es ? 0 : 1); gl.uniform1f(U.crece, f.es ? S.crece : 1); gl.uniform1f(U.marca, f.es ? S.marca : -1);
        ins.drawArraysInstancedANGLE(gl.TRIANGLES, 0, 24, f.cuantos);
      };
      const s = S.filas.find((f) => f.es);
      S.filas.forEach((f) => una(f, 0));
      if (s) { gl.enable(gl.BLEND); gl.blendFuncSeparate(gl.ZERO, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.depthMask(true); una(s, 1); gl.disable(gl.BLEND); }
      etiquetas((x, y, z) => { const q = [0, 1, 3].map((j) => vp[j] * x + vp[4 + j] * y * 0.44 / S.esc + vp[8 + j] * z + vp[12 + j]); return [(q[0] / q[2] + 1) / 2 * S.W, (1 - q[1] / q[2]) / 2 * S.H]; });
      return vivo;
    },
    tam(w, h, d) { S.W = w; S.H = h; lienzo.width = Math.round(w * d); lienzo.height = Math.round(h * d); },
    fin() { gl.getExtension("WEBGL_lose_context"); S.filas.forEach((f) => gl.deleteBuffer(f.buf)); },
  };
}

// si el equipo no tiene WebGL: las mismas velas, dibujadas en plano con una cara de lado
function Plano({ c, i }) {
  const lo = Math.min(0, c.bajo), y = (v) => 100 - ((v - lo) / (c.alto - lo)) * 92, w = 200 / c.v.length;
  return <svg className="plano" viewBox="0 0 200 104" preserveAspectRatio="none">{c.v.map(([a, z], k) => <g key={k} opacity={i == null || i === k ? 1 : 0.75}><rect x={k * w} width={w * 0.86} y={y(Math.max(a, z))} height={Math.max(0.5, Math.abs(y(a) - y(z)))} fill={z >= a ? "#06c54b" : "#dbdbdb"} /><rect x={k * w} width={w * 0.86} y={y(Math.min(a, z))} height={y(0) - y(Math.min(a, z))} fill="#0f4351" /></g>)}</svg>;
}

export default function Uno({ base, M }) {
  const h = useHoy(base, M), { sel, c, ran } = h;
  const [i, setI] = useState(null), [frente, setFrente] = useState(false), [sin3d, setSin] = useState(false);
  const zona = useRef(), lienzo = useRef(), rot = useRef(), m = useRef(), r = useRef(), est = useRef({});
  const tam = useTam(zona);
  est.current = { c, i };
  useEffect(() => {
    const spans = [];
    m.current = motor3d(lienzo.current, (pr) => {
      const { c: q, i: k } = est.current; if (!q || !rot.current) return;
      const ps = [], N = q.v.length, movil = m.current.S.W < 820;
      pasos(0, q.alto, movil ? 3 : 4).filter((v) => v > 0).forEach((v) => ps.push([1.012, v, 0, miles(v), "d"]));
      const sal = N > 40 ? (movil ? 36 : 24) : N > 14 ? 12 : 3;
      q.m.forEach((f, j) => { if (N > 14 ? f % 100 === 1 && (j / 12) % (sal / 12) < 0.01 : j % sal === 0) ps.push([j / N, 0, 0.05, N > 14 ? String(Math.floor(f / 100)) : mes(f).slice(0, 3), "a"]); });
      const vi = k ?? N - 1; ps.push([(vi + 0.5) / N, q.v[vi][2], 0, `${usd(q.v[vi][1])}\n${mes(q.m[vi])}`, "v"]);
      while (spans.length < ps.length) { const s = document.createElement("span"); rot.current.append(s); spans.push(s); }
      spans.forEach((s, j) => { const p = ps[j]; s.hidden = !p; if (!p) return; if (s.t !== p[3]) { s.textContent = p[3]; s.t = p[3]; } if (s.k !== p[4]) { s.className = p[4]; s.k = p[4]; } const [x, y] = pr(p[0], p[1], p[2]); s.style.transform = `translate(${x.toFixed(1)}px,${y.toFixed(1)}px)`; });
    });
    if (!m.current) { setSin(true); return; }
    r.current = reloj(() => m.current.pinta());
    const S = m.current.S, f = () => { S.sy = Math.min(1, scrollY / innerHeight); r.current.pide(); };
    addEventListener("scroll", f, { passive: true });
    return () => { removeEventListener("scroll", f); r.current.para(); };
  }, []);
  useEffect(() => {
    if (!m.current) return;
    const S = m.current.S; S.esc = c.alto; S.marca = -1; setI(null);
    m.current.filas(h.grupos.flatMap((g) => g.xs).map((x) => ({ n: x.n, c: serie(M, x.n, ran) })), sel.n);
    if (quieto()) { S.crece = 1; r.current.pide(); return; }
    S.crece = 0; return anima(1300, (t) => { S.crece = t; r.current.pide(); }, null, true);
  }, [sel, ran]); // eslint-disable-line
  useEffect(() => { if (tam && m.current) { m.current.tam(tam.w, tam.h, Math.min(devicePixelRatio, cel() ? 2 : 1.75)); r.current.pide(); } }, [tam]);
  useEffect(() => { if (!m.current) return; const S = m.current.S, a = S.frente, b = frente ? 1 : 0; if (a === b) return; if (quieto()) { S.frente = b; r.current.pide(); return; } return anima(800, (t) => { S.frente = a + (b - a) * t; r.current.pide(); }); }, [frente]);
  const mueve = (e) => {
    const b = zona.current.getBoundingClientRect(), x = (e.clientX - b.left) / b.width, izq = cel() ? 0.05 : 0.17, N = c.v.length;
    const k = Math.max(0, Math.min(N - 1, Math.floor(((x - izq) / (cel() ? 0.82 : 0.66)) * N)));
    if (m.current) { const S = m.current.S; S.marca = (k + 0.5) / N; if (e.pointerType === "mouse" && !quieto()) S.px = x - 0.5; r.current.pide(); }
    est.current.i = k; if (k !== i) setI(k);
  };
  const sale = () => { setI(null); est.current.i = null; if (m.current) { m.current.S.marca = -1; r.current.pide(); } };
  const caida = M.dd[sel.n];
  return (
    <div className="uno">
      <Nav />
      <header><h1>{h.titulo}</h1></header>
      <div className="relieve" ref={zona} onPointerMove={mueve} onPointerDown={mueve} onPointerLeave={sale} onPointerCancel={sale}>
        {sin3d ? <Plano c={c} i={i} /> : <canvas ref={lienzo} role="img" aria-label={`Curva de capital de ${sel.t} en velas de un mes, con las demás estrategias detrás`} />}
        <div className="rot" ref={rot} aria-hidden="true" />
      </div>
      <div className="mando"><Periodo h={h} />{!sin3d && <button className="ver" onClick={() => setFrente(!frente)}>{frente ? "Ver en relieve" : "Ver de frente"}</button>}</div>
      <section className="elegida">
        <Nombre x={sel} />
        <p className="cifra"><strong>{usd(c.fin, { signo: true })}</strong> {desde(ran, c)}</p>
        <Hacer x={sel} />
        <p className="cuenta">Cada columna es un mes. Verde si sumó, blanca si restó; las más claras son de 2024 en adelante, meses que el minero no usó para crearla. Su peor caída fue de {usd(caida)}. {sel.ops ? `En papel lleva ${usd(sel.pap, { signo: true })} en ${sel.ops} operaciones. ` : ""}{leFalta(sel)}</p>
      </section>
      <h2 className="tras">Las que van detrás en el relieve</h2>
      <Lista h={h} dibujo={(x) => <Perfil v={M.e[x.n]} />} />
      <Avisos h={h} />
    </div>
  );
}
// perfil macizo de cada una, como vista desde el costado
function Perfil({ v }) {
  const p = v.filter((_, k) => k % 3 === 2).map((q) => q[0]), a = Math.max(...p, 1), n = p.length;
  return <svg viewBox="0 0 120 34" aria-hidden="true">{p.map((q, k) => <rect key={k} x={(k * 120) / n} width={120 / n - 0.5} y={33 - (Math.max(0, q) / a) * 32} height={Math.max(1, (Math.max(0, q) / a) * 32)} fill={q >= (p[k - 1] ?? 0) ? "#2b7f8c" : "#cfe0e3"} />)}</svg>;
}
