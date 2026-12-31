/* The first screen's background: Heatwave from React Bits (c) 2026 David Haz, MIT + Commons Clause, see LICENSE-ReactBits.md.
   Shaders and movement as published, without React. The waves rise from just above the question, so the words below stay on calm ground.
   Added here: a light set of colours, thirty frames a second, and a rest
   whenever another screen is open, the window is not in use, or the computer cannot keep up. */
"use strict";
window.Heat = (box) => {
  const VERTEX = `#version 300 es
void main() {
  vec2 p = vec2(float((gl_VertexID << 1) & 2), float(gl_VertexID & 2));
  gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0);
}`;
  const FRAGMENT = `#version 300 es
precision highp float;

uniform vec2 uRes;
uniform float uTime;
uniform vec3 uColors[8];
uniform float uColorCount;
uniform vec4 uBackground;
uniform vec2 uOrigin;
uniform float uScale;
uniform float uAngle;
uniform float uSpacing;
uniform float uSpread;
uniform float uStretch;
uniform float uSharpness;
uniform float uHeat;
uniform float uFill;
uniform float uHaze;
uniform float uGrain;
uniform float uSeed;
uniform float uShimmer;
uniform float uFlow;
uniform vec4 uCursor;
uniform vec2 uDrag;
uniform vec2 uWaves[3];
uniform vec2 uIntro;
uniform float uFade;
uniform float uOpacity;
out vec4 outColor;

uint hashu(uint x) {
  x ^= x >> 16u; x *= 0x7feb352du;
  x ^= x >> 15u; x *= 0x846ca68bu;
  x ^= x >> 16u; return x;
}
float hash12(vec2 p) {
  ivec2 c = ivec2(floor(p));
  uint h = hashu(uint(c.x) * 0x9e3779b9u ^ hashu(uint(c.y) + 0x7f4a7c15u));
  return float(h) / 4294967295.0;
}
float speckle(vec2 p) {
  ivec2 c = ivec2(floor(p));
  uint h = hashu(uint(c.x) * 0x9e3779b9u ^ hashu(uint(c.y) + 0x7f4a7c15u + uint(uSeed) * 0x632be5abu));
  return float(h) / 4294967295.0;
}

float noise(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  f = f * f * (3.0 - 2.0 * f);
  float a = hash12(i);
  float b = hash12(i + vec2(1.0, 0.0));
  float c = hash12(i + vec2(0.0, 1.0));
  float d = hash12(i + vec2(1.0, 1.0));
  return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}

vec4 ramp(float v) {
  float x = clamp(v, 0.0, 1.0) * uColorCount;
  vec3 c = vec3(0.0);
  float keep = 1.0;
  for (int i = 0; i < 8; i++) {
    if (float(i) >= uColorCount) break;
    float w = smoothstep(float(i), float(i) + 1.0, x);
    c = mix(c, uColors[i], w);
    keep *= 1.0 - w;
  }
  return vec4(c, 1.0 - keep);
}

float feather(float x, float w) {
  if (w <= 0.0) return 1.0;
  float t = clamp(min(x, 1.0 - x) / w, 0.0, 1.0);
  return t * t * t * (t * (t * 6.0 - 15.0) + 10.0);
}

void main() {
  vec2 R  = max(uRes, vec2(1.0));
  vec2 uv = gl_FragCoord.xy / R;
  float t = uTime;

  vec2 P = (uv - uOrigin) * vec2(R.x / R.y, 1.0) * uScale;
  vec2 toCursor = P - uCursor.xy;
  float spot = dot(toCursor, toCursor);
  float near = exp(-spot / 0.035);
  P -= toCursor * uCursor.w * near + uDrag * exp(-spot / 0.07);
  if (uShimmer > 0.0) {
    vec2 drift = vec2(0.0, -uFlow);
    float n1 = noise(P * vec2(6.0, 4.0) + drift) + 0.5 * noise(P * vec2(13.0, 9.0) + drift * 1.7 + 17.0);
    float n2 = noise(P * vec2(5.0, 7.0) + drift * 1.3 + 31.0);
    P += uShimmer * vec2(0.02 * (n1 - 0.75), 0.01 * (n2 - 0.5));
  }
  float ca = cos(uAngle);
  float sa = sin(uAngle);
  P = vec2(ca * P.x - sa * P.y, sa * P.x + ca * P.y);
  vec2 Q = P * vec2(uStretch, 1.0);
  float r  = length(Q);
  float th = atan(Q.x, Q.y);

  float rise = pow(max(r, 1e-4), 0.65) * 6.5;
  float u = rise / uSpacing - t * 0.15;
  float f = fract(u);

  float sp = f < 0.6 ? 0.5 * f / 0.6 : 0.5 + 0.5 * (f - 0.6) / 0.4;

  float ang  = exp(-pow(abs(th) / (0.68 * uSpread), 2.4));
  float wave = pow(sin(3.14159265 * sp), (1.6 + 2.6 * (1.0 - ang)) * uSharpness);

  float amp = 0.55 + 0.10 * smoothstep(0.14, 0.28, r)
                   + 0.10 * smoothstep(0.28, 0.43, r)
                   + 0.13 * smoothstep(0.43, 0.63, r)
                   + 0.12 * smoothstep(0.63, 0.85, r);
  float core = smoothstep(0.02, 0.12, r);
  amp *= core;

  float floorv = uFill * smoothstep(0.45, 0.85, r);
  float v = amp * ang * mix(wave, 1.0, floorv);
  v += uHaze * exp(-pow(th / uSpread, 2.0)) * smoothstep(0.03, 0.3, r);
  v *= uHeat;

  for (int k = 0; k < 3; k++) {
    vec2 pulse = uWaves[k];
    if (pulse.y <= 0.0) continue;
    float band = rise - pulse.x;
    v += pulse.y * exp(-band * band / 0.2) * ang * core * mix(0.35, 1.0, wave);
  }
  v *= 1.0 + uCursor.z * near;
  v += uCursor.z * near * 0.05 * ang;
  v *= 1.0 - smoothstep(uIntro.x - 1.1, uIntro.x, rise);
  v += uIntro.y * exp(-pow((rise - uIntro.x + 0.45) / 0.4, 2.0)) * ang * core * mix(0.3, 1.0, wave) * 0.5;

  vec4 ink = ramp(v);
  ink *= feather(uv.x, uFade * 0.34) * feather(uv.y, uFade * 0.44);
  float speck = (speckle(gl_FragCoord.xy) - 0.5) * uGrain + (hash12(gl_FragCoord.xy) - 0.5) / 255.0;
  if (uBackground.a > 0.5) {
    vec3 col = ink.rgb + uBackground.rgb * (1.0 - ink.a) + speck;
    outColor = vec4(clamp(col, 0.0, 1.0), 1.0) * uOpacity;
    return;
  }
  vec3 col = ink.rgb + speck * ink.a;
  outColor = vec4(clamp(col, 0.0, ink.a), ink.a) * uOpacity;
}`;
  const INTRO = 3.4, WAVE = 2.8, still = matchMedia("(prefers-reduced-motion: reduce)"), none = { show() {}, light() {} };
  const canvas = box.appendChild(document.createElement("canvas")), gl = canvas.getContext("webgl2", { alpha: true, premultipliedAlpha: true, antialias: false, depth: false, stencil: false });
  canvas.setAttribute("aria-hidden", "true"); if (!gl) { canvas.remove(); return none; }
  const prog = gl.createProgram(); for (const [type, code] of [[gl.VERTEX_SHADER, VERTEX], [gl.FRAGMENT_SHADER, FRAGMENT]]) { const s = gl.createShader(type); gl.shaderSource(s, code); gl.compileShader(s); gl.attachShader(prog, s); }
  gl.linkProgram(prog); if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) { canvas.remove(); return none; }
  const U = new Proxy({}, { get: (m, n) => (n in m ? m[n] : (m[n] = gl.getUniformLocation(prog, n))) }), vao = gl.createVertexArray(), waves = new Float32Array(6), colours = new Float32Array(24);
  const DARK = ["#4a3a9c", "#8eb2ea", "#6e8c3c", "#d6f2ef", "#f2d48c"], LIGHT = ["#dcd7fb", "#a9bdf3", "#6f8fe8", "#5b4bd1", "#f0a13a"];  // the component's own two sets
  let oy = 0.4, ride = null, fine = 1, on = false, air = [0.3, 0.25], w = 1, hh = 1, raf = 0, last = 0, slow = 0, tired = false, lost = false, time = 0, flow = 0, clock = 0, seed = 0, surge = 0, intro = still.matches ? INTRO + 1 : 0, pulses = [];
  const hand = { x: 0, y: 0, inside: false, placed: false }, cur = { x: 0.5, y: 0.5, glow: 0, energy: 0 }, trail = { x: 0.5, y: 0.5 }, drag = { x: 0, y: 0 };
  const paint = (set) => set.forEach((c, i) => colours.set([1, 3, 5].map((k) => parseInt(c.slice(k, k + 2), 16) / 255), i * 3));
  const draw = () => {
    if (lost || !on) return; const a = w / hh, scale = 0.92 / (1 - oy);
    gl.viewport(0, 0, canvas.width, canvas.height); gl.disable(gl.SCISSOR_TEST); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT); gl.enable(gl.SCISSOR_TEST); gl.scissor(0, Math.floor(oy * canvas.height), canvas.width, canvas.height);  // nothing shows below the source
    gl.useProgram(prog); gl.bindVertexArray(vao);
    gl.uniform2f(U.uRes, canvas.width, canvas.height); gl.uniform1f(U.uTime, time); gl.uniform3fv(U.uColors, colours); gl.uniform1f(U.uColorCount, 5); gl.uniform4f(U.uBackground, 0, 0, 0, 0);
    gl.uniform2f(U.uOrigin, 0.5, oy); gl.uniform1f(U.uScale, scale); gl.uniform1f(U.uAngle, 0); gl.uniform1f(U.uSpacing, 1); gl.uniform1f(U.uSpread, 1); gl.uniform1f(U.uStretch, 0.68); gl.uniform1f(U.uSharpness, 1); gl.uniform1f(U.uHeat, 1);
    gl.uniform1f(U.uFill, air[0]); gl.uniform1f(U.uHaze, air[1] * 0.1); gl.uniform1f(U.uGrain, 0.12); gl.uniform1f(U.uSeed, seed); gl.uniform1f(U.uShimmer, 0); gl.uniform1f(U.uFlow, flow);
    gl.uniform4f(U.uCursor, (cur.x - 0.5) * a * scale, (cur.y - oy) * scale, cur.glow * (0.28 + 0.5 * cur.energy), cur.glow * 0.1); gl.uniform2f(U.uDrag, drag.x * a * scale, drag.y * scale);
    waves.fill(0); pulses.forEach((s, i) => { const age = clock - s; waves[i * 2] = -0.4 + age * 3.8; waves[i * 2 + 1] = 0.7 * Math.max(0, 1 - age / WAVE) ** 1.6; }); gl.uniform2fv(U.uWaves, waves);
    const k = Math.min(1, intro / INTRO), e = 1 - (1 - k) * (1 - k); gl.uniform2f(U.uIntro, k >= 1 ? 1000 : -0.6 + e * 10.6, k >= 1 ? 0 : 1 - e); gl.uniform1f(U.uFade, 0); gl.uniform1f(U.uOpacity, 1);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  };
  const goal = () => Math.min(0.62, parseFloat(getComputedStyle(box, "::before").height) / hh || 0.4);  // where the source sits: just above the words
  const resting = () => !on || document.hidden || !document.hasFocus() || still.matches || tired || lost;
  const frame = (t) => {
    raf = 0; if (resting()) { if (ride) { oy = ride.to; ride = null; } last = 0; if (tired || still.matches) intro = INTRO + 1; return draw(); }
    const gap = last ? t - last : 33; if (last && gap < 30 && !ride) return wake();
    if (ride) { ride.at ??= t; const k = Math.min(1, (t - ride.at) / 460); oy = ride.to + (ride.from - ride.to) * (k >= 1 ? 0 : 2 ** (-10 * k)); if (k >= 1) ride = null; }  /* in step with the words */
    last = t; const dt = Math.min(gap / 1000, 0.05), a = w / hh;
    clock += dt; seed = (seed + 1) % 4096; intro += dt; surge *= Math.exp(-dt / 0.6); time += dt * (1 + surge * 2.5); flow += dt; pulses = pulses.filter((s) => clock - s < WAVE);
    if (hand.inside) { const f = 1 - Math.exp(-dt / 0.06), sx = (hand.x / w - cur.x) * f, sy = (1 - hand.y / hh - cur.y) * f; cur.x += sx; cur.y += sy; cur.energy += (Math.min(1, (Math.hypot(sx * a, sy) / dt) * 0.8) - cur.energy) * (1 - Math.exp(-dt / 0.25)); } else cur.energy *= Math.exp(-dt / 0.4);
    const lag = 1 - Math.exp(-dt / 0.22); trail.x += (cur.x - trail.x) * lag; trail.y += (cur.y - trail.y) * lag;
    const px = (cur.x - trail.x) * 0.7, py = (cur.y - trail.y) * 0.7, pull = Math.hypot(px * a, py), limit = 0.035 * cur.glow, k = pull > limit ? limit / pull : 1; drag.x = px * k; drag.y = py * k; cur.glow += ((hand.inside ? 1 : 0) - cur.glow) * (1 - Math.exp(-dt / (hand.inside ? 0.3 : 0.55)));
    draw(); slow = gap > (fine === 1 ? 45 : 95) ? slow + 1 : Math.max(0, slow - 1); if (slow > 14) { slow = 0; if (fine === 1) { fine = 0.55; size(); } else tired = true; } wake();  // a slow computer gets a coarser picture first, then a still one
  };
  const wake = () => { if (!raf && on && !document.hidden) raf = requestAnimationFrame(frame); };
  const size = () => {
    if (!box.clientWidth) return; w = box.clientWidth; hh = Math.max(1, box.clientHeight); oy = goal(); ride = null;
    const r = Math.min(1, 1400 / Math.max(w, hh)) * fine; canvas.width = Math.round(w * r); canvas.height = Math.round(hh * r); draw(); wake();
  };
  new ResizeObserver(size).observe(box);
  addEventListener("pointermove", (e) => { if (!on) return; if (!hand.placed && cur.glow < 0.05) { cur.x = trail.x = e.clientX / w; cur.y = trail.y = 1 - e.clientY / hh; } hand.x = e.clientX; hand.y = e.clientY; hand.inside = hand.placed = true; }, { passive: true });
  addEventListener("pointerdown", (e) => { if (resting() || e.button || e.target.closest?.("a, button, input, select, label, dialog, .clip")) return; surge = Math.min(1.5, surge + 1); pulses = [...pulses, clock].slice(-3); });
  document.documentElement.addEventListener("pointerleave", () => { hand.inside = hand.placed = false; });
  for (const n of ["focus", "blur"]) addEventListener(n, () => { last = 0; wake(); }); document.addEventListener("visibilitychange", () => { last = 0; wake(); });
  canvas.addEventListener("webglcontextlost", () => { lost = true; box.hidden = true; });
  paint(DARK);
  return { show(v) { if (v && box.clientHeight) { const to = goal(); if (!on) { oy = to; ride = null; } else if (Math.abs((ride?.to ?? oy) - to) > 0.001) ride = { from: oy, to }; wake(); } if (v === on) return; on = v; last = 0; wake(); }, light(v) { paint(v ? LIGHT : DARK); air = v ? [0.15, 0.15] : [0.3, 0.25]; draw(); wake(); }, get tired() { return tired; } };
};
