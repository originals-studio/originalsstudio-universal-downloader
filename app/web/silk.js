/* The moving colour behind the clip. The two shaders are Grainient from React Bits (c) 2026 David Haz, MIT + Commons Clause,
   see LICENSE-ReactBits.md. Around them: colours that ease from one cover to the next, and a rest whenever nobody is looking. */
"use strict";
window.Silk = (box) => {
  const VERTEX = `#version 300 es
out vec2 vUv;
void main() {
  vec2 p = vec2(float((gl_VertexID << 1) & 2), float(gl_VertexID & 2));
  vUv = p;
  gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0);
}`;
  const FIELD = `#version 300 es
precision highp float;
precision highp int;
uniform float uAspect;
uniform float uTime;
uniform vec3 uRamp[8];
uniform int uCount;
uniform int uType;
uniform vec2 uDir;
uniform float uExtent;
uniform float uBands;
uniform float uSoftness;
uniform float uFlow;
uniform float uScale;
uniform float uSilk;
uniform vec4 uStir[12];
uniform float uStirWeight[12];
uniform vec2 uSeed;
uniform float uContrast;
uniform float uSaturation;
uniform float uSettle;
uniform float uReveal;
in vec2 vUv;
out vec4 outColor;

vec2 hash2(vec2 p) {
  vec3 q = fract(vec3(p.xyx) * vec3(0.1031, 0.103, 0.0973));
  q += dot(q, q.yzx + 33.33);
  return fract((q.xx + q.yz) * q.zy) * 2.0 - 1.0;
}

float noise(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  vec2 u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
  float a = dot(hash2(i), f);
  float b = dot(hash2(i + vec2(1.0, 0.0)), f - vec2(1.0, 0.0));
  float c = dot(hash2(i + vec2(0.0, 1.0)), f - vec2(0.0, 1.0));
  float d = dot(hash2(i + vec2(1.0, 1.0)), f - vec2(1.0, 1.0));
  return 0.5 + 0.5 * mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

vec2 drift(vec2 p, float t) {
  vec2 w1 = vec2(
    noise(p * 0.85 + vec2(t * 0.11, t * 0.07)),
    noise(p * 0.85 + vec2(4.1, 1.7) - vec2(t * 0.08, t * 0.12))
  );
  vec2 w2 = vec2(
    noise(p * 1.55 + w1 * 1.8 + vec2(1.3, 7.1) + t * 0.05),
    noise(p * 1.55 + w1 * 1.8 + vec2(6.4, 2.2) - t * 0.06)
  );
  return (w1 - 0.5) * 1.1 + (w2 - 0.5) * 0.55;
}

vec2 warp(vec2 p) {
  vec2 q = p / uScale;
  if (uType == 1) {
    float turn = uTime * 0.35;
    q = mat2(cos(turn), sin(turn), -sin(turn), cos(turn)) * q;
  } else {
    q += vec2(-uDir.y, uDir.x) * uTime * 0.45;
  }
  return p + drift(q + uSeed, uTime) * uFlow * uScale * uSettle;
}

float coord(vec2 p) {
  vec2 w = warp(p);
  return uType == 1 ? 1.0 - length(w) * 1.1 : dot(w, uDir) / uExtent + 0.5;
}

vec3 labToRgb(vec3 lab) {
  float l = lab.x + 0.3963377774 * lab.y + 0.2158037573 * lab.z;
  float m = lab.x - 0.1055613458 * lab.y - 0.0638541728 * lab.z;
  float s = lab.x - 0.0894841775 * lab.y - 1.2914855480 * lab.z;
  l = l * l * l;
  m = m * m * m;
  s = s * s * s;
  return vec3(
    4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
    -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
    -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s
  );
}

vec3 encode(vec3 c) {
  c = clamp(c, 0.0, 1.0);
  return mix(c * 12.92, 1.055 * pow(c, vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c));
}

void main() {
  vec2 p = (vUv - 0.5) * vec2(uAspect, 1.0);
  for (int i = 0; i < 12; i++) {
    float w = uStirWeight[i];
    if (w <= 0.0) continue;
    vec2 d = p - uStir[i].xy;
    p -= uStir[i].zw * w * exp(-dot(d, d) / 0.045);
  }
  float raw = coord(p);
  float s = raw;
  if (uBands > 1.0) {
    s *= uBands;
    float cycle = floor(s);
    s = fract(s);
    if (mod(cycle, 2.0) > 0.5) s = 1.0 - s;
  }
  s = clamp(s, 0.0, 1.0);
  float scaled = s * float(uCount - 1);
  int index = int(min(floor(scaled), float(uCount - 2)));
  float f = scaled - float(index);
  float edge = max(uSoftness * 0.5, fwidth(scaled) * 0.75);
  float shaped = smoothstep(0.5 - edge, 0.5 + edge, f);
  vec3 from = uRamp[0];
  vec3 to = uRamp[1];
  for (int i = 0; i < 7; i++) {
    if (i == index) {
      from = uRamp[i];
      to = uRamp[i + 1];
    }
  }
  vec3 lab = mix(from, to, shaped);
  if (uSilk > 0.0) {
    vec2 grad = vec2(coord(p + vec2(0.004, 0.0)) - raw, coord(p + vec2(0.0, 0.004)) - raw) / 0.004;
    vec2 slope = grad * sin(3.14159265 * clamp(raw, 0.0, 1.0) * uBands) * uSilk * 4.0;
    vec3 normal = normalize(vec3(-slope, 1.0));
    vec3 light = normalize(vec3(-uDir.y, uDir.x, 1.2));
    float diffuse = dot(normal, light) - light.z;
    lab = uRamp[0] + (lab - uRamp[0]) * (1.0 + (diffuse * 0.35 + max(diffuse, 0.0) * diffuse * 0.6) * uSilk);
  }
  lab = mix(uRamp[0], lab, smoothstep(0.0, 1.0, uReveal * 1.5 - length(vUv - 0.5) * 0.6));
  lab.x = (lab.x - 0.55) * uContrast + 0.55;
  lab.yz *= uSaturation;
  outColor = vec4(encode(labToRgb(lab)), 1.0);
}`;
  const COMPOSITE = `#version 300 es
precision highp float;
uniform sampler2D uField;
uniform float uGrain;
uniform float uGrainSize;
uniform float uFrame;
in vec2 vUv;
out vec4 outColor;

float hash(vec2 p) {
  vec3 q = fract(vec3(p.xyx) * 0.1031);
  q += dot(q, q.yzx + 33.33);
  return fract((q.x + q.y) * q.z);
}

float clump(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), u.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x), u.y);
}

void main() {
  vec3 color = texture(uField, vUv).rgb;
  vec2 pixel = gl_FragCoord.xy + uFrame * vec2(17.0, 59.0);
  float fine = hash(pixel) + hash(pixel + 7.13) - 1.0;
  float coarse = (clump(pixel / max(uGrainSize, 1.0)) - 0.5) * 2.0;
  float grain = mix(fine, coarse, clamp(uGrainSize - 1.0, 0.0, 1.0) * 0.8);
  float luma = dot(color, vec3(0.2126, 0.7152, 0.0722));
  color += grain * uGrain * (0.45 + 2.2 * luma * (1.0 - luma));
  outColor = vec4(clamp(color, 0.0, 1.0), 1.0);
}`;
  const canvas = box.appendChild(document.createElement("canvas")), gl = canvas.getContext("webgl2", { alpha: false, antialias: false, depth: false, stencil: false, powerPreference: "low-power" });
  const none = { colours() {}, stir() {} }; canvas.setAttribute("aria-hidden", "true"); if (!gl) { canvas.remove(); return none; }
  const shader = (type, code) => { const s = gl.createShader(type); gl.shaderSource(s, code); gl.compileShader(s); return s; };
  const link = (code) => {
    const p = gl.createProgram(); gl.attachShader(p, shader(gl.VERTEX_SHADER, VERTEX)); gl.attachShader(p, shader(gl.FRAGMENT_SHADER, code)); gl.linkProgram(p); if (!gl.getProgramParameter(p, gl.LINK_STATUS)) return null;
    const u = {}; for (let i = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS) - 1; i >= 0; i--) { const n = gl.getActiveUniform(p, i).name.replace(/\[0\]$/, ""); u[n] = gl.getUniformLocation(p, n); } return { p, u };
  };
  const field = link(FIELD), comp = link(COMPOSITE); if (!field || !comp) { canvas.remove(); return none; }
  const vao = gl.createVertexArray(), tex = gl.createTexture(), fb = gl.createFramebuffer(); gl.bindTexture(gl.TEXTURE_2D, tex);
  for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
  const lin = (v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
  const lab = ([r, g, b]) => { [r, g, b] = [lin(r), lin(g), lin(b)]; const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b), m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b), s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
    return [0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s, 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s, 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s]; };
  const N = 4, ramp = new Float32Array(24), goal = new Float32Array(24), stirs = new Float32Array(48), weights = new Float32Array(12), still = matchMedia("(prefers-reduced-motion: reduce)");
  let w = 1, hh = 1, time = 4, raf = 0, last = 0, seed = 0, first = true, easing = false, playful = false, slow = 0, tired = false, trail = [], at = null;
  const draw = () => {
    const f = field.u, c = comp.u, a = w / hh, r = (Math.PI * 55) / 180;
    gl.bindVertexArray(vao); gl.bindFramebuffer(gl.FRAMEBUFFER, fb); gl.viewport(0, 0, Math.ceil(w / 5), Math.ceil(hh / 5)); gl.useProgram(field.p);
    gl.uniform1f(f.uAspect, a); gl.uniform1f(f.uTime, time); gl.uniform3fv(f.uRamp, ramp); gl.uniform1i(f.uCount, N); gl.uniform1i(f.uType, 0); gl.uniform2f(f.uDir, Math.sin(r), Math.cos(r)); gl.uniform1f(f.uExtent, a * Math.sin(r) + Math.cos(r));
    gl.uniform1f(f.uBands, 1); gl.uniform1f(f.uSoftness, 1); gl.uniform1f(f.uFlow, 0.95); gl.uniform1f(f.uScale, 1.1); gl.uniform1f(f.uSilk, 0.35); gl.uniform4fv(f.uStir, stirs); gl.uniform1fv(f.uStirWeight, weights); gl.uniform2f(f.uSeed, 0, 0);
    gl.uniform1f(f.uContrast, 1); gl.uniform1f(f.uSaturation, 1); gl.uniform1f(f.uSettle, 1); gl.uniform1f(f.uReveal, 1); gl.drawArrays(gl.TRIANGLES, 0, 3);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, w, hh); gl.useProgram(comp.p); gl.bindTexture(gl.TEXTURE_2D, tex); gl.uniform1i(c.uField, 0); gl.uniform1f(c.uGrain, 0.035); gl.uniform1f(c.uGrainSize, 1.2); gl.uniform1f(c.uFrame, seed); gl.drawArrays(gl.TRIANGLES, 0, 3);
  };
  let held = false; addEventListener("pointerdown", () => { held = true; }, true); for (const n of ["pointerup", "pointercancel", "blur"]) addEventListener(n, () => { held = false; last = 0; wake(); }, true);  // the hand always goes first
  const resting = () => held || document.hidden || !document.hasFocus() || still.matches || tired;
  const frame = (t) => {
    raf = 0; const gap = last ? t - last : 50; if (last && gap < 48) return wake();  // twenty a second is plenty for something this slow
    const dt = Math.min(gap / 1000, 0.07); last = t; if (!resting()) time += dt * 0.16;
    if (easing) { const k = still.matches || tired ? 1 : 1 - Math.exp(-dt / 0.28); let left = 0; for (let i = 0; i < N * 3; i++) { ramp[i] += (goal[i] - ramp[i]) * k; left = Math.max(left, Math.abs(goal[i] - ramp[i])); } if (left < 0.002) { ramp.set(goal); easing = false; } }
    trail = trail.filter((s) => (s.age += dt) < 1.3); weights.fill(0); trail.slice(0, 12).forEach((s, i) => { stirs.set([s.x, s.y, s.vx, s.vy], i * 4); weights[i] = (1 - s.age / 1.3) ** 2 * 0.05; });
    seed = (seed + 1) % 97; draw();
    if (!resting()) { slow = gap > 95 ? slow + 1 : Math.max(0, slow - 1); if (slow > 24) tired = true; }  // a computer that cannot keep up gets a still picture
    if (easing || !resting()) wake(); else last = 0;
  };
  const wake = () => { if (!raf && !document.hidden && box.clientWidth) raf = requestAnimationFrame(frame); };
  new ResizeObserver(() => { const W = box.clientWidth, H = box.clientHeight; if (!W || !H) return; if (W === w && H === hh) return wake(); [w, hh] = [W, H]; canvas.width = w; canvas.height = hh;
    gl.bindTexture(gl.TEXTURE_2D, tex); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, Math.ceil(w / 5), Math.ceil(hh / 5), 0, gl.RGBA, gl.UNSIGNED_BYTE, null); gl.bindFramebuffer(gl.FRAMEBUFFER, fb); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0); draw(); wake(); }).observe(box);
  addEventListener("focus", () => { last = 0; wake(); }); document.addEventListener("visibilitychange", () => { last = 0; wake(); });
  addEventListener("pointermove", (e) => { if (!playful || resting()) { at = null; return; } const r = box.getBoundingClientRect(), x = ((e.clientX - r.left) / r.width - 0.5) * (r.width / r.height), y = 0.5 - (e.clientY - r.top) / r.height, t = performance.now();
    if (at && t - at.t > 40) { const d = (t - at.t) / 1000, vx = (x - at.x) / d, vy = (y - at.y) / d, k = Math.min(1, 2.2 / Math.max(Math.hypot(vx, vy), 0.001)); trail.unshift({ x, y, vx: vx * k, vy: vy * k, age: 0 }); trail.length = Math.min(trail.length, 12); at = { x, y, t }; } else if (!at) at = { x, y, t }; }, { passive: true });
  return { colours(list) { list.forEach((c, i) => goal.set(lab(c), i * 3)); if (first) { ramp.set(goal); first = false; } easing = true; wake(); }, stir(on) { playful = on; }, get tired() { return tired; } };
};
