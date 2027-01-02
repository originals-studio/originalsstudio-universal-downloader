"use strict";
/* ------------------------------------------------------------ basics */
const $ = (s) => document.getElementById(s);
const TOKEN = location.hash.slice(1) || sessionStorage.getItem("k") || "";
sessionStorage.setItem("k", TOKEN);
history.replaceState(null, "", "/");

const ICON = {
  folder: '<path d="M3 7.500A1.500 1.500 0 0 1 4.500 6h4.200l2 2h8.800A1.500 1.500 0 0 1 21 9.500v8a1.500 1.500 0 0 1-1.500 1.500h-15A1.500 1.500 0 0 1 3 17.500z"/>',
  gear: '<path d="M4 7.500h9.500M18.500 7.500H20M4 16.500h1.500M10.500 16.500H20"/><circle cx="16" cy="7.500" r="2.500"/><circle cx="8" cy="16.500" r="2.500"/>',
  cut: '<circle cx="6" cy="6.500" r="2.500"/><circle cx="6" cy="17.500" r="2.500"/><path d="M8.200 7.800L20 16.500M8.200 16.200L20 7.500"/>', to: '<path d="M5 12h14M13.500 6.500L19 12l-5.500 5.500"/>', play: '<path d="M8 5.500v13l11-6.500z" fill="currentColor"/>', pause: '<path d="M9 6v12M15 6v12"/>', x: '<path d="M6.500 6.500l11 11M17.500 6.500l-11 11"/>',
  retry: '<path d="M19 12a7 7 0 1 1-2.200-5.100M19 3.500V8h-4.500"/>', next: '<path d="M9.500 6.500L15 12l-5.500 5.500"/>',
  song: '<path d="M4 10v4M8 6.500v11M12 4v16M16 7.500v9M20 10.500v3"/>', split: '<path d="M4.500 9v6" style="stroke:var(--c1)"/><path d="M9.500 5v14" style="stroke:var(--c2)"/><path d="M14.500 7.500v9" style="stroke:var(--c3)"/><path d="M19.500 4v16" style="stroke:var(--c4)"/>',
  music: '<path d="M9 17.500V6.500l10-2v11"/><circle cx="6.500" cy="17.500" r="2.500"/><circle cx="16.500" cy="15.500" r="2.500"/>', mic: '<rect x="9" y="3.500" width="6" height="11" rx="3"/><path d="M5.500 11.500a6.500 6.500 0 0 0 13 0M12 18v2.500"/>',
  bass: '<path d="M11.300 11.800a4.800 4.800 0 1 0 1.700 1.600L19 6.500"/><path d="M17 4.200l3 3"/><circle cx="8.700" cy="16" r="1"/>', drum: '<ellipse cx="12" cy="11" rx="8" ry="3.200"/><path d="M4 11v5.500c0 1.800 3.600 3.200 8 3.200s8-1.400 8-3.200V11M10 8L5 3.500M14 8l5-4.500"/>', keys: '<rect x="3.500" y="5" width="17" height="14" rx="2.500"/><path d="M9.200 13v6M14.800 13v6M9.200 5v8M14.800 5v8"/>', warn: '<circle cx="12" cy="12" r="8.500"/><path d="M12 7.800v5M12 16v.1"/>',
  link: '<path d="M10 14a4 4 0 0 0 5.700 0l3-3A4 4 0 0 0 13 5.300l-1 1M14 10a4 4 0 0 0-5.700 0l-3 3A4 4 0 0 0 11 18.700l1-1"/>',
  down: '<path d="M12 4v11M7.500 10.800L12 15.300l4.500-4.500M5 19.500h14"/>', done: '<circle cx="12" cy="12" r="8.500"/><path d="M8.300 12.200l2.600 2.600 4.900-5.300"/>', all: '<path d="M8.500 6.500H20M8.500 12H20M8.500 17.500H20M4.200 6.500h.1M4.200 12h.1M4.200 17.500h.1"/>',
  check: '<path d="M5.500 12.500l4.300 4.300 8.700-9.500" stroke-width="2.400"/>', dots: '<path d="M6 12h.01M12 12h.01M18 12h.01" stroke-width="2.600"/>', find: '<circle cx="11" cy="11" r="6"/><path d="M15.500 15.500L20 20"/>',
  video: '<rect x="3.500" y="5.500" width="17" height="13" rx="2"/><path d="M10.300 9.300v5.400l4.500-2.700z" fill="currentColor"/>', audio: '<path d="M9 17.500V6.500l10-2v11"/><circle cx="6.500" cy="17.500" r="2.500"/><circle cx="16.500" cy="15.500" r="2.500"/>',
  still: '<rect x="3.500" y="5" width="17" height="14" rx="2"/><circle cx="9" cy="10" r="1.600"/><path d="M4 17l5-4 3.500 2.800L16 12.500l4.500 4"/>', plus: '<path d="M12 5.500v13M5.500 12h13"/>', up: '<path d="M6.500 14.500L12 9l5.500 5.500"/>', low: '<path d="M6.500 9.500L12 15l5.500-5.500"/>',
  board: '<rect x="3.500" y="4" width="10" height="9" rx="1.800"/><rect x="16.500" y="4" width="4" height="9" rx="1.500"/><rect x="3.500" y="16" width="5" height="4" rx="1.400"/><rect x="11.500" y="16" width="9" height="4" rx="1.400"/>',
  extra: '<rect x="3.500" y="5.500" width="17" height="13" rx="2"/><path d="M7 11.500h4M14 11.500h3M7 15h7"/>',
};
const icon = (n) => { const i = document.createElement("i"); i.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.700" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICON[n]}</svg>`; return i; };
document.querySelectorAll("i[data-i]").forEach((e) => e.replaceWith(icon(e.dataset.i)));

/** h("button.quiet", {onclick}, "text", child) — text is always inserted as text, never as markup. */
function h(sel, props, ...kids) {
  const [tag, ...cls] = sel.split(".");
  const e = document.createElement(tag || "div");
  if (cls.length) e.className = cls.join(" ");
  for (const [k, v] of Object.entries(props || {})) {
    if (v == null || v === false) continue;
    if (k.startsWith("on")) e[k] = v;
    else if (k === "style") for (const p in v) p[0] === "-" ? e.style.setProperty(p, v[p]) : (e.style[p] = v[p]);
    else if (k in e && typeof v !== "string") e[k] = v;
    else e.setAttribute(k, v === true ? "" : v);
  }
  for (const c of kids.flat(9)) if (c != null && c !== false) e.append(c);
  return e;
}
async function api(name, body) {
  try {
    const r = await fetch("/api/" + name, { method: "POST", headers: { "X-Token": TOKEN }, body: JSON.stringify(body || {}) });
    if (!r.ok) throw 0;
    return await r.json();
  } catch { return { error: { code: "app", off: true, msg: "โปรแกรมหยุดทำงาน ปิดแล้วเปิดใหม่อีกครั้ง" } }; }
}
function toast(msg, name, fn) {
  const box = $("toasts"); box.replaceChildren();  // one message at a time
  const t = h("div.toast", {}, msg, name && h("button.link", { onclick: () => { fn(); t.remove(); } }, name));
  if (box.showPopover) { if (box.matches(":popover-open")) box.hidePopover(); box.showPopover(); }  // over an open dialog too
  box.append(t);
  setTimeout(() => { t.classList.add("out"); setTimeout(() => t.remove(), 220); }, name ? 7000 : 4200);
}
/** Bring what is on screen up to date with a fresh copy, touching only what differs. Nothing flashes or loses its place,
    and a colour or a sliding marker moves on from where it is. */
const HANDLERS = ["onclick", "ondblclick", "oncontextmenu", "onchange", "oninput", "onkeydown", "onpointerdown", "onblur", "onsubmit", "onerror"];
const alike = (a, b) => a.nodeName === b.nodeName && (a.nodeType === 3 || (a.dataset.k === b.dataset.k && a.id === b.id && a.classList[0] === b.classList[0]));
function morph(a, b) {
  if (a.nodeType === 3) { if (a.data !== b.data) a.data = b.data; return; }
  if (b.dataset.own) return;  // looks after itself
  for (const { name, value } of b.attributes) if (a.getAttribute(name) !== value) a.setAttribute(name, value);
  for (const { name } of [...a.attributes]) if (!b.hasAttribute(name)) a.removeAttribute(name);
  for (const k of HANDLERS) a[k] = b[k];
  if (a.nodeName !== "svg") morphKids(a, b); else if (a.innerHTML !== b.innerHTML) a.innerHTML = b.innerHTML;
  if (a.nodeName === "INPUT") { a.checked = b.checked; if (a !== document.activeElement && a.value !== b.value) a.value = b.value; }
  if (a.nodeName === "SELECT" && a.value !== b.value) a.value = b.value;
}
function morphKids(a, b) {
  let at = a.firstChild;
  for (const n of [...b.childNodes]) {
    let o = at; while (o && !alike(o, n)) o = o.nextSibling;
    if (!o) { a.insertBefore(n, at); continue; }
    while (at !== o) { const gone = at; at = at.nextSibling; gone.remove(); }
    morph(o, n); at = o.nextSibling;
  }
  while (at) { const gone = at; at = at.nextSibling; gone.remove(); }
}
const swap = (el, ...kids) => morphKids(el, h("div", {}, kids));
/** Two or three choices side by side, with a marker that slides. */
function seg(id, items, chosen, onpick, name) {
  return h("div.seg", { role: "group", "aria-label": name, style: { "--n": items.length, "--at": Math.max(0, items.findIndex(([k]) => k === chosen)) } },
    items.map(([k, ...t]) => h("button", { type: "button", "data-k": k, "aria-pressed": String(k === chosen), onclick: () => onpick(k) }, t)));
}
const run = async (name, body) => { const r = await api(name, body); if (r.error) toast(r.error.msg); return r; };

const clock = (s) => { s = Math.max(0, s || 0); const f = Math.floor, p = (n) => String(n).padStart(2, "0"), H = f(s / 3600); return (H ? H + ":" : "") + p(f(s / 60) % 60) + ":" + p(f(s) % 60); };
const clockX = (s) => clock(s) + (s % 1 > 0.04 ? "." + Math.floor((s % 1) * 10 + 1e-6) : "");
const unclock = (t) => { const p = String(t).trim().split(":").map(Number); return p.length && p.every((n) => isFinite(n) && n >= 0) ? p.reduce((a, b) => a * 60 + b, 0) : null; };
const bytes = (n) => !n ? "" : n >= 1e9 ? (n / 1e9).toFixed(n < 1e10 ? 1 : 0) + " GB" : n >= 1e6 ? Math.round(n / 1e6) + " MB" : Math.max(1, Math.round(n / 1e3)) + " KB";
const qName = (q) => ({ 4320: "8K", 2160: "4K", 1440: "2K" }[q] || q + "p");
const CODEC = { h264: "H.264", hevc: "HEVC", vp9: "VP9", vp8: "VP8", av1: "AV1", aac: "AAC", opus: "Opus", mp3: "MP3", flac: "FLAC", vorbis: "Vorbis", pcm: "PCM", alac: "ALAC", prores: "ProRes", dnxhd: "DNxHD", mpeg2video: "MPEG-2", mpeg4: "MPEG-4", mjpeg: "JPG", webp: "WebP", gif: "GIF" };
const cname = (c) => CODEC[c] || (/^pcm/.test(c) ? "PCM" : /^wma/.test(c) ? "WMA" : (c || "").toUpperCase());
const noImg = (e) => { e.target.replaceWith(h("div.pic")); };
/** Pictures of files on this computer are only for this window. */
const own = (u) => u?.startsWith("/media/") ? u + "?k=" + encodeURIComponent(TOKEN) : u;
const pic = (src) => src ? h("img.pic", { src: own(src), alt: "", loading: "lazy", referrerpolicy: "no-referrer", onerror: noImg }) : h("div.pic");

/** A menu at the pointer or under a button. Items: [name, action], or null for a divider. */
let shut = null;
function menu(x, y, items) {
  shut?.(); const from = document.activeElement;
  const el = h("div.menu", { role: "menu" }, items.filter((i) => i !== false).map((i) => i ? h("button", { role: "menuitem", onclick: () => { shut(); i[1](); } }, i[0]) : h("hr")));
  const away = (e) => { if (!el.contains(e.target)) { shut(); } };
  const keys = (e) => { const all = [...el.querySelectorAll("button")], at = all.indexOf(document.activeElement); e.stopPropagation();
    if (e.key === "Escape" || e.key === "Tab") { e.preventDefault(); shut(); } if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); all[(at + (e.key === "ArrowDown" ? 1 : all.length - 1)) % all.length].focus(); } };
  shut = () => { el.remove(); removeEventListener("pointerdown", away, true); removeEventListener("blur", shut); shut = null; from?.isConnected && from.focus({ preventScroll: true }); };
  document.body.append(el); el.onkeydown = keys;
  el.style.left = Math.max(8, Math.min(x, innerWidth - el.offsetWidth - 8)) + "px"; el.style.top = Math.max(8, Math.min(y, innerHeight - el.offsetHeight - 8)) + "px";
  addEventListener("pointerdown", away, true); addEventListener("blur", shut); el.querySelector("button").focus({ preventScroll: true });
}
const under = (e, items) => { const r = e.currentTarget.getBoundingClientRect(); menu(r.right - 190, r.bottom + 4, items); };

/* ------------------------------------------------------------ state */
const FMT = {
  video: { mp4: "เปิดได้ทุกเครื่อง ทุกแอป", mov: "เข้าโปรแกรมตัดต่อได้เลย", prores: "ตัดต่อลื่นที่สุด", mkv: "ต้นฉบับ ไม่แปลงเลย", webm: "ต้นฉบับแบบเว็บ" },
  audio: { mp3: "ฟังได้ทุกเครื่อง", wav: "ไม่บีบอัด ใช้ในงานตัดต่อ", flac: "ไม่เสียคุณภาพ เล็กกว่า WAV", m4a: "AAC สำหรับมือถือ", aiff: "ไม่บีบอัด แบบ Mac", alac: "Lossless ของ Apple", orig: "ไฟล์เดิมจากเว็บ", opus: "ไฟล์เล็ก เสียงดี", ogg: "Vorbis" },
  extra: { srt: "ซับพร้อมเวลา", txt: "ถอดเสียงเป็นข้อความ", jpg: "ภาพปกเต็มขนาด" },
};
const KINDS = [["video", "วิดีโอ"], ["audio", "เสียง"], ["extra", "ซับและปก"]], SHOWN = 4;
/** What a file on this computer can become. */
const INTO = {
  video: { mp4: "เปิดได้ทุกที่ ส่งงาน ลงโซเชียล", hevc: "เล็กกว่า MP4 ราวครึ่งหนึ่ง", prores: "ตัดต่อลื่นที่สุด", proxy: "ไฟล์เบา ใช้ตัดต่อแทนตัวจริง", mov: "H.264 กับเสียงไม่บีบอัด", mkv: "ย้ายกล่อง ไม่แปลงภาพ", webm: "สำหรับเว็บ เก็บพื้นใสได้" },
  audio: { ...FMT.audio, orig: "ดึงเสียงเดิมออกมา ไม่แปลง" },
  still: { gif: "ภาพเคลื่อนไหวสั้นๆ", jpg: "ภาพนิ่ง เปิดได้ทุกที่", png: "คมที่สุด เก็บพื้นใสได้", webp: "ไฟล์เล็ก สำหรับเว็บ" },
};
const INTO_KINDS = [["video", "วิดีโอ"], ["audio", "เสียง"], ["still", "ภาพ"]];
const JOBS = [
  { name: "Reels / TikTok", spec: { format: "mp4", quality: 1080, shape: "9:16", fit: "crop", loud: -14 } },
  { name: "YouTube", spec: { format: "mp4", quality: 0, loud: -14 } },
  { name: "ส่งลูกค้าดู", spec: { format: "mp4", quality: 1080, size: "small" } },
  { name: "ตัดต่อ", spec: { format: "prores", quality: 0 } },
];
const LABEL = { orig: "ต้นฉบับ", prores: "ProRes", proxy: "Proxy", hevc: "HEVC", webm: "WebM", webp: "WebP", srt: "SRT", txt: "TXT", jpg: "JPG", opus: "Opus" };
const label = (f) => LABEL[f] || f.toUpperCase();
const kindIn = (all, f) => Object.keys(all).find((k) => f in all[k]), kindOf = (f) => kindIn(here === "conv" ? INTO : FMT, f);
const PRESETS = [
  { name: "ตัดต่อ", spec: { format: "mov", quality: 0 } },
  { name: "ส่งลูกค้าดู", spec: { format: "mp4", quality: 1080 } },
  { name: "เสียงทำงาน", spec: { format: "wav", depth: 24 } },
  { name: "เพลงอ้างอิง", spec: { format: "mp3", abit: 320 } },
];
const LANG = { th: "ไทย", en: "อังกฤษ", ja: "ญี่ปุ่น", ko: "เกาหลี", zh: "จีน", "zh-Hans": "จีน (ย่อ)", "zh-Hant": "จีน (เต็ม)", lo: "ลาว", vi: "เวียดนาม", id: "อินโดนีเซีย", fr: "ฝรั่งเศส", de: "เยอรมัน", es: "สเปน" };

let S = { settings: {}, jobs: [], engine: {} };   // from the app
let tray = [];                                    // links being prepared
let trayTitle = "";
let trim = null;                                  // [start, end] of the single clip
let tags = {};
let found = null;                                 // clips found by name: { q, items } or the wait for them
let song = {};                                    // the music helper: what is known, and what to change
let spec = { format: "mp4", quality: 0 };
let perKind = { video: "mp4", audio: "mp3", extra: "srt" };
let page = "clip", nav = "all", cur = null, more = 0;       // "clip", "conv" or "list"; which part of the list; the row in hand
let fine = false, allFormats = false, query = "", lastClip = "", playing = false;
let held = null, reading = 0;                     // of several files: the one opened to be trimmed; files being read
/** Two desks, one for links and one for files, each left as it was when the other is used. Everything above belongs to the desk in front. */
let here = "clip";
const desks = { conv: { tray: [], trayTitle: "", trim: null, tags: {}, found: null, song: {}, shot: freshShot(), spec: { format: "mp4" }, perKind: { video: "mp4", audio: "mp3", still: "jpg" }, fine: false, allFormats: false, playing: false, held: null } };
function desk(to) {
  if (to === here) return; desks[here] = { tray, trayTitle, trim, tags, found, song, shot, spec, perKind, fine, allFormats, playing, held }; here = to;
  ({ tray, trayTitle, trim, tags, found, song, shot, spec, perKind, fine, allFormats, playing, held } = desks[to]); now = null;
}
/** Go to one of the three places. */
function turn(to) { if (to !== "list") { if (to !== here) { hush(); playing = false; } desk(to); } else { playing = false; now = null; } page = to; }
/** Finish something on the desk it was begun on, even if the other is in front by now. */
function at(name, fn) { const was = here; desk(name); fn(); desk(was); }
const inHand = () => tray.length === 1 ? tray[0] : held;
const single = () => { const t = inHand(); return t && t.data && !t.stub ? t.data : null; };
const picked = () => tray.filter((t) => t.on && !t.error);

/* ------------------------------------------------------------ getting links in */
const findLinks = (t) => [...new Set((t.match(/https?:\/\/[^\s"'<>]+/gi) || []).map((u) => u.replace(/[),.;\]]+$/, "")))];

/* ------------------------------------------------------------ light: every colour in the window comes from the cover in view */
/* the moving backgrounds need the graphics card. Whatever it does, the program itself opens */
const art = (make, box, none) => { try { return make(box); } catch (e) { box.replaceChildren(); reportError(e); return none; } };
const silk = art(window.Silk, $("silk"), { colours() {}, stir() {} }), heat = art(window.Heat, $("heat"), { show() {}, light() {} }), hues = new Map(); let lit = "none", beam = [], coat = [];
/** A colour of this hue with exactly this much light (WCAG luminance), so words on it are always readable. */
function tone([h, s], y) {
  const f = (n, l) => { const k = (n + h / 30) % 12, a = s * Math.min(l, 1 - l); return l - a * Math.max(-1, Math.min(k - 3, 9 - k, 1)); }, rgb = (l) => [f(0, l), f(8, l), f(4, l)];
  const lum = (c) => c.reduce((t, v, i) => t + (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4) * [0.2126, 0.7152, 0.0722][i], 0);
  let a = 0, b = 1; for (let i = 0; i < 18; i++) { const m = (a + b) / 2; lum(rgb(m)) < y ? (a = m) : (b = m); } return rgb(a);
}
/* The colours of the controls are taken from the cover itself, the way Apple Music dresses an album: a light colour that is really in the picture (a dark one on white), as quiet as it is there.
   When the picture has none that can be read, white or black with a breath of its main colour; never a strong colour made up from a hue. */
const labOf = (c) => { const [r, g, b] = c.map((v) => v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4), q = [[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566], [0.0883024619, 0.2817188376, 0.6299787005]].map((m) => Math.cbrt(m[0] * r + m[1] * g + m[2] * b)); return [[0.2104542553, 0.793617785, -0.0040720468], [1.9779984951, -2.428592205, 0.4505937099], [0.0259040371, 0.7827717662, -0.808675766]].map((m) => m[0] * q[0] + m[1] * q[1] + m[2] * q[2]); };
const rgbOf = ([L, a, b]) => { const q = [L + 0.3963377774 * a + 0.2158037573 * b, L - 0.1055613458 * a - 0.0638541728 * b, L - 0.0894841775 * a - 1.291485548 * b].map((v) => v ** 3); return [[4.0767416621, -3.3077115913, 0.2309699292], [-1.2684380046, 2.6097574011, -0.3413193965], [-0.0041960863, -0.7034186147, 1.707614701]].map((m) => m[0] * q[0] + m[1] * q[1] + m[2] * q[2]).map((v) => Math.min(1, Math.max(0, v <= 0.0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - 0.055))); };
const strong = ([, a, b]) => Math.hypot(a, b), soften = ([L, a, b], light, most, least = 0) => { const c = Math.hypot(a, b) || 1e-6, k = Math.min(most, Math.max(least, c)) / c; return [light, a * k, b * k]; };
const onScreen = ([L, a, b]) => { let k = 1; const fits = () => { const c = rgbOf([L, a * k, b * k]), back = labOf(c); return Math.hypot(back[1] - a * k, back[2] - b * k) < 0.012; }; while (k > 0.1 && !fits()) k -= 0.05; return rgbOf([L, a * k, b * k]); };   // as strong as a screen can show at this lightness, without turning into another hue
const best = (list, worth) => list.reduce((x, c) => !x || worth(c) > worth(x) ? c : x, null), mainOf = (paints) => best(paints, (c) => c[3] ** 0.6 * (0.02 + strong(c)));
function dress(paints, dark) {
  const main = mainOf(paints), vivid = best(paints, (c) => c[3] ** 0.35 * strong(c)),
    mine = best(paints.filter((c) => c[3] >= 0.01 && (dark ? c[0] >= 0.68 : c[0] <= 0.52 && c[0] >= 0.16)), (c) => Math.sqrt(c[3]) * (0.25 + 7 * strong(c)));
  const accent = mine && strong(mine) > 0.025 ? soften(mine, dark ? Math.max(strong(mine) < 0.095 ? 0.85 : 0.79, mine[0]) : Math.min(0.48, Math.max(0.3, mine[0])), dark ? 0.13 : 0.16) : soften(main, dark ? 0.93 : 0.27, dark ? 0.035 : 0.05);
  return { accent, panel: soften(main, 0.208, 0.016), lit: strong(vivid) > 0.03 ? soften(vivid, Math.min(0.84, Math.max(0.64, vivid[0])), 0.19, 0.07) : [0.78, 0, 0] };
}
/** The hues behind the window, led by the colour that fills the cover rather than by its loudest spot. */
function lead(beam, paints) {
  const main = paints.length && mainOf(paints); if (!main || strong(main) < 0.035) return beam;
  const [r, g, b] = rgbOf(main), top = Math.max(r, g, b), d = top - Math.min(r, g, b), h = (60 * (top === r ? (g - b) / d : top === g ? 2 + (b - r) / d : 4 + (r - g) / d) + 360) % 360, off = (c) => Math.abs(((c[0] - h + 540) % 360) - 180);
  const own = beam.find((c) => off(c) < 32) || [h, d / top]; return [own, ...beam.filter((c) => c !== own)];
}
/** A dark yellow looks green, so gold and straw go to amber when they are dark. */
const amber = (h) => h > 40 && h < 95 ? (h < 66 ? 40 + (h - 40) * 0.15 : 43.9 + (h - 66) * 1.762) : h;
function shine() {
  const dark = document.documentElement.dataset.theme !== "light", main = beam[0], turn = (h) => ((h - main[0] + 540) % 360) - 180, near = (h) => main[0] + Math.max(-16, Math.min(16, turn(h))),
    base = main ? [main[0], near(beam[1]?.[0] ?? main[0] + 14), near(beam[2]?.[0] ?? main[0] - 14)].map((h) => [dark ? amber((h + 360) % 360) : (h + 360) % 360, Math.min(0.8, Math.max(0.4, main[1]))]) : [[230, 0.025]], at = (i) => base[i % base.length],  // one family of colour, never a rainbow
    css = (c) => `rgb(${c.map((v) => Math.round(v * 255)).join()})`;
  silk.colours(dark ? [tone(at(0), 0.008), tone(at(0), 0.045), tone(at(1), beam.length ? 0.1 : 0.12), tone(at(2), 0.02)] : [tone(at(0), 0.9), tone(at(0), 0.7), tone(at(1), 0.62), tone(at(2), 0.82)]);
  top1 = tone(at(0), dark ? 0.03 : 0.74).map((v) => Math.round(v * 255)); rim();
  const root = document.documentElement.style, put = (name, v) => v ? root.setProperty(name, css(v)) : root.removeProperty(name), own = coat.length ? dress(coat, dark) : null;
  put("--ground", beam.length && tone([at(0)[0], 0.45], dark ? 0.035 : 0.76)); put("--accent", own && onScreen(own.accent)); put("--lit", own && onScreen(own.lit)); put("--panel", own && dark && onScreen(own.panel));
}
/** The system draws its own bar above ours. Both are given one colour here, and change together, so the window is one surface. */
let top1 = [11, 11, 13], edge = null, edgeTo = "", edgeId = 0, taken = true;
async function rim(again) {
  const dark = document.documentElement.dataset.theme !== "light", ground = dark ? [11, 11, 13] : [241, 241, 243], plain = !taken && S.platform === "win";  // Windows 10 has a black bar or a white one, so there our edge goes to meet it
  const work = document.body.dataset.view === "work", under = !!document.querySelector("dialog[open]"), full = !work ? ground : plain ? (dark ? [0, 0, 0] : [255, 255, 255]) : top1, to = full.map((v) => under && !plain ? Math.round(v * 0.4) : v), key = to.join() + dark;
  if (key === edgeTo && !again) return; edgeTo = key;
  const id = ++edgeId, from = edge || to, t0 = performance.now(), long = calm.matches || !edge ? 0 : 260;
  for (let k = 0; k < 1 && id === edgeId;) {
    k = long ? Math.min(1, (performance.now() - t0) / long) : 1; const e = 1 - (1 - k) ** 3; edge = from.map((v, i) => Math.round(v + (to[i] - v) * e));
    if (work) document.documentElement.style.setProperty("--bar", `rgb(${(under ? full : edge).join()})`);  // under a dialog the page is dimmed for us
    if (S.native) { const r = await api("frame", { colour: "#" + edge.map((v) => v.toString(16).padStart(2, "0")).join(""), dark }); if (!r.error && r.taken !== taken) { taken = r.taken; return rim(true); } }
    if (k < 1) await new Promise((r) => setTimeout(r, 16));
  }
}
/** On Windows the page reaches the top of the window, so its buttons, its edge and the empty parts to drag it by are ours.
    They work by where they are, not by what is on top, so the window can still be moved and closed while a dialog is open. */
const GLYPH = { min: "M.5 5.500h9", max: "M1.500 1.500h7v7h-7z", back: "M1.500 3.500h5v5h-5zM3.500 3.500v-2h5v5h-2", close: "M1 1l8 8M9 1l-8 8" };
function drawFrame() {
  const f = S.frame, page = document.documentElement; page.toggleAttribute("data-frame", !!f); page.toggleAttribute("data-big", !!f?.big); $("frame").hidden = !f; $("edge").hidden = !f || f.big; if (!f) return;
  $("frame").replaceChildren(...[["min", "min", "ย่อ"], ["max", f.big ? "back" : "max", f.big ? "คืนขนาดเดิม" : "ขยายเต็มจอ"], ["close", "close", "ปิด"]].map(([what, shape, name]) => { const b = h("button", { type: "button", tabindex: "-1", "data-do": what, "aria-label": name, title: name }); b.innerHTML = `<svg viewBox="0 0 10 10" width="10" height="10" fill="none" stroke="currentColor" aria-hidden="true"><path d="${GLYPH[shape]}"/></svg>`; return b; }));
}
function frameAt(e) {
  if (!S.frame || !e.target.closest) return ""; if (!e.detail && e.type === "click") return e.target.closest("#frame button")?.dataset.do || "";  // pressed without a pointer
  const { clientX: x, clientY: y } = e, on = (el) => { const r = el.getBoundingClientRect(); return x >= r.left && x < r.right && y >= r.top && y < r.bottom; }, dlg = document.querySelector("dialog[open]");
  if (dlg ? on(dlg) : e.target.closest(".menu")) return "";
  if (!S.frame.big && y < 5) return x < 12 ? "topleft" : x >= innerWidth - 12 ? "topright" : "top";
  const b = [...$("frame").children].find(on); if (b) return b.dataset.do;
  return on(document.querySelector(".top")) && (dlg || !e.target.closest("button, input, .omni, #tabs")) ? "move" : "";
}
const holds = (what) => what === "move" || what.startsWith("top"), tell = (what) => api("frame_do", { what });
addEventListener("pointerdown", (e) => { const what = !e.button && frameAt(e); if (what && holds(what)) { e.preventDefault(); e.stopPropagation(); tell(what); } }, true);
addEventListener("click", (e) => { const what = frameAt(e); if (!what) return; e.preventDefault(); e.stopPropagation(); if (!holds(what)) tell(what); }, true);
addEventListener("dblclick", (e) => { if (frameAt(e) === "move") tell("max"); }, true);
for (const [is, away] of [["blur", true], ["focus", false]]) addEventListener(is, () => document.documentElement.toggleAttribute("data-away", away));
document.addEventListener("close", () => rim(), true); { const open = HTMLDialogElement.prototype.showModal; HTMLDialogElement.prototype.showModal = function () { open.call(this); rim(); }; }
async function light(url) {
  if (url === lit) return; lit = url;
  if (url && !hues.has(url)) { const r = await api("tint", { url }); hues.set(url, r); }
  if (lit === url) { const r = (url && hues.get(url)) || {}; coat = r.paints || []; beam = lead(r.colours || [], coat); shine(); filmAgain(); }
}
const OUT = "cubic-bezier(.16,1,.3,1)";
const play = (el, frames, o) => !calm.matches && el?.animate ? el.animate(frames, { easing: OUT, duration: 420, fill: "backwards", ...o }) : null;
/** Things arrive one after the other, a short way up. */
const arrive = (els, step = 28, y = 14) => [...els].slice(0, 14).forEach((e, i) => play(e, [{ opacity: 0, transform: `translateY(${y}px)` }, { opacity: 1, transform: "none" }], { delay: i * step }));
/** Digits that turn, as on a counter. */
function roll(el, text) {
  if (el.dataset.v === text) return; el.dataset.v = text; el.setAttribute("aria-label", text); const kids = [...el.children];
  [...text].forEach((c, i) => { const num = c >= "0" && c <= "9"; let k = kids[i];
    if (!k || k.classList.contains("dg") !== num) { const n = num ? h("span.dg", { "aria-hidden": "true" }, h("span", {}, [..."0123456789"].map((x) => h("b", {}, x)))) : h("span", { "aria-hidden": "true" }); k ? k.replaceWith(n) : el.append(n); k = n; }
    if (num) k.firstChild.style.transform = `translateY(${-c * 10}%)`; else k.textContent = c; });
  kids.slice(text.length).forEach((k) => k.remove());
}

/** What the middle of the window holds: the clip in hand, the list, or how to begin. */
const calm = matchMedia("(prefers-reduced-motion: reduce)");
const viewNow = () => page === "list" ? "home" : tray.length || found?.open ? "work" : here === "conv" ? "drop" : "empty";
let shown = "";
/** The two first screens are one place: the same box, the same line of words above it. Going between them the box grows or shrinks where
    it stands and the words ride on it, together with the waves behind; nothing leaves and nothing flies in. */
const begins = (v) => v === "empty" || v === "drop", field = (v) => v === "drop" ? document.querySelector(".dropbox") : $("paste"), RIDE = 460;
function settle(v, was, first, old) {
  const fade = (el, o) => play(el, [{ opacity: 0 }, { opacity: 1 }], { duration: 240, easing: "ease-out", ...o }), rise = (el, y, o) => play(el, [{ opacity: 0, transform: `translateY(${y}px)` }, { opacity: 1, transform: "none" }], { duration: 340, ...o });
  if (!begins(v)) { if (!first && (begins(was) || (was === "home") !== (v === "home"))) rise($(v === "home" ? "finder" : here === "conv" ? "picker" : "paste"), 6); return; }
  const parts = [...$("stage").querySelectorAll(".start > *")], head = parts[0], box = field(v);
  if (first) return parts.forEach((e, i) => play(e, [{ opacity: 0, filter: "blur(14px)", transform: "translateY(18px)" }, { opacity: 1, filter: "blur(0)", transform: "none" }], { duration: 800, delay: 60 + i * 110 }));
  if (!old?.at || !old.box?.width) return [...new Set([head, box, ...parts])].forEach((e, i) => rise(e, 10, { delay: i * 35 }));
  const by = `translateY(${old.at.top - head.getBoundingClientRect().top}px)`, end = box.getBoundingClientRect(), round = (k) => k === "drop" ? "28px" : "31px", ride = [{ transform: by }, { transform: "none" }];
  play(box, [{ height: old.box.height + "px", borderRadius: round(was) }, { height: end.height + "px", borderRadius: round(v) }], { duration: RIDE });
  play(head, ride, { duration: RIDE }); fade(head); [...box.children].forEach((e) => fade(e)); parts.filter((e) => e !== head && e !== box).forEach((e) => fade(e));
  if (calm.matches) return; const gone = old.head; gone.setAttribute("aria-hidden", "true"); head.parentNode.append(gone); gone.getAnimations().forEach((a) => a.cancel());
  play(gone, ride, { duration: RIDE }); play(gone, [{ opacity: 1 }, { opacity: 0 }], { duration: 150, easing: "ease-out", fill: "both" }).finished.then(() => gone.remove(), () => gone.remove());
}
function show() {
  const v = viewNow(), was = document.body.dataset.view, old = begins(was) && { box: field(was)?.getBoundingClientRect(), head: document.querySelector(".start h1") }; if (old?.head) old.at = old.head.getBoundingClientRect(); $("paste").getAnimations().forEach((a) => a.cancel());
  document.body.dataset.view = v; document.body.dataset.desk = here; $("clearBtn").hidden = v !== "work"; $("pasteBtn").textContent = "วางลิงก์"; heat.show(v === "empty" || v === "drop"); rim(); drawPicker(); drawStage(); drawMake(); drawList(); filmAgain();
  const key = v === "work" ? "work " + here + (held ? held.url : "") + (found?.open ? "? " + found.q : "") + tray.map((t) => t.url).join() : v + nav; if (key === shown) return; const start = !shown; shown = key;
  settle(v, was, start, old);
  if (v === "home" && was !== "home") arrive($("list").children);
  if (v === "work") { arrive($("stage").children, 60); if (was !== "work") arrive($("make").querySelectorAll("section, .go"), 45); }
}
const go = (to) => { page = "list"; nav = to; more = 0; show(); };
/** Clips by name. Only what was typed is ever searched, never what lies on the clipboard. */
async function search(q, apple) {
  q = q.trim().replace(/\s+/g, " "); if (!q) return; turn("clip"); clearTray(true); $("links").value = q; hideOffer(); const mine = found = { q, open: true, wait: true, items: [], apple }; show();
  const r = await api("search", { q }); mine.wait = false; if (r.error) mine.error = r.error; else mine.items = r.items; if (found === mine && page === "clip") { drawStage(); arrive($("stage").querySelectorAll(".row")); light(mine.items[0]?.thumb || ""); }
}
const pickFound = (d) => { const f = found; take(d.url, f.apple); found = { ...f, open: false }; soon(); };
const backToFound = () => { const f = found; clearTray(true); found = { ...f, open: true }; $("links").value = f.q; show(); };
function drawFound(el) {
  const f = found; if (f.error) return el.replaceChildren(h("div.begin.fail", { role: "alert" }, icon("warn"), h("h1", {}, f.error.msg), h("div", {}, h("button.main", { onclick: () => search(f.q, f.apple) }, "ลองใหม่"), h("button.soft", { onclick: () => clearTray() }, "กลับหน้าแรก"))));
  el.replaceChildren(h("header.what", { role: "status" }, h("h1.cut2" + (f.wait ? ".shiny" : ""), {}, f.q), h("p", {}, f.wait ? "กำลังค้นหาใน YouTube" : f.apple ? "เลือกคลิปที่ใช่ ชื่อเพลงและปกจะยังมาจาก Apple Music" : "ผลค้นหาจาก YouTube เลือกคลิปที่ต้องการ")),
    h("div.rows.picks", {}, f.wait ? Array.from({ length: 7 }, () => h("div.row.ghost", {}, h("div.bar"), h("div.bar"))) : f.items.map((d) => h("button.row", { onclick: () => pickFound(d) }, pic(d.thumb), h("div", { style: { minWidth: 0 } }, h("div.cut1", {}, d.title), h("div.dim.cut1", {}, [d.channel, doneBefore(d) && "เคยโหลดแล้ว"].filter(Boolean).join(" · "))), h("span.time.dim", {}, d.duration ? clock(d.duration) : "")))));
}
async function take(text, apple) {
  const urls = findLinks(text);
  if (!urls.length) { if (text.trim()) toast("ไม่พบลิงก์ในข้อความที่วาง ลิงก์ต้องขึ้นต้นด้วย https://"); return; }
  turn("clip"); $("links").value = urls.join("  "); hideOffer(); lastClip = urls.join("\n");
  trim = null; cued = null; tags = {}; trayTitle = ""; playing = false; sheets.clear(); song = {}; found = null; $("make").querySelector(".scroll")?.scrollTo(0, 0);
  delete spec.vid; delete spec.aid;
  tray = urls.map((url) => ({ url, on: true, loading: true, apple }));
  const mine = tray;
  show();
  await Promise.all(mine.map(async (t) => { await probe(t); if (tray === mine) soon(); }));
  if (tray === mine && S.settings.instant && !mine.some((t) => t.error) && picked().length <= 50) startDownload();
}
let soonId = 0;
const face = () => (inHand()?.data || tray.find((t) => t.data?.thumb)?.data)?.thumb || "";  // whose colours the window takes
const soon = () => { if (!soonId) soonId = setTimeout(() => { soonId = 0; if (here !== page && page !== "list") return; drawStage(); drawMake(); drawNav(); light(face()); }, 16); };
async function probe(t, playlist, fresh) {
  const home = tray; Object.assign(t, { loading: true, error: null });
  const r = await api("probe", { url: t.url, playlist: !!playlist, fresh: !!fresh, apple: t.apple });
  t.loading = false;
  if (r.error) { t.error = r.error; return; }
  if (r.type === "playlist") {
    const rows = r.items.map((d, i) => ({ url: d.url, on: true, stub: true, data: d, index: i + 1, folder: r.title }));
    const i = home.indexOf(t);
    if (i < 0) return;
    if (home.length === 1) at("clip", () => { if (tray === home) trayTitle = r.title; });
    home.splice(i, 1, ...rows);  // same array: the caller is still looking at it
  } else {
    t.data = r; at("clip", () => { if (tray !== home) return; if (tray.length === 1 && !r.qualities.length && kindOf(spec.format) === "video") setSpec({ format: perKind.audio, vcodec: undefined });  // sound only
    if (r.apple && tray.length === 1 && kindOf(spec.format) !== "audio") setSpec({ format: perKind.audio, vcodec: undefined });
    tags = { title: r.track || r.title, artist: r.artist || r.channel.replace(/ - Topic$/, ""), album: r.album }; });
  }
}
const inPlaylist = (u) => /[?&]list=(?!RD|LL|WL)[\w-]+/.test(u) && /[?&]v=|youtu\.be\//.test(u);

async function clipboard() {
  try { const t = await navigator.clipboard.readText(); if (t) return t; } catch { /* the app window asks the system instead */ }
  return (await api("clipboard")).text || "";
}
const typedName = () => { const t = $("links").value.trim(); return t && !findLinks(t).length && t !== found?.q && !/^https?:/i.test(t) ? t : ""; };
$("links").oninput = () => { $("pasteBtn").textContent = typedName() ? "ค้นหา" : "วางลิงก์"; };
$("pasteBtn").onclick = async () => { if (typedName()) return search(typedName()); const typed = $("links").value, t = findLinks(typed).length && !tray.length ? typed : await clipboard(); t ? take(t) : toast("คลิปบอร์ดว่าง คัดลอกลิงก์ก่อน แล้วกดวางลิงก์"); };
$("paste").onsubmit = (e) => { e.preventDefault(); const t = $("links").value; findLinks(t).length || /^https?:/i.test(t.trim()) ? take(t) : search(t, t.trim() === found?.q ? found?.apple : undefined); };
$("links").onfocus = (e) => e.target.select();
$("clearBtn").onclick = () => { clearTray(); $("links").focus(); };
document.addEventListener("paste", (e) => {
  const t = e.clipboardData.getData("text"), field = e.target.closest?.("input,textarea");
  if (field && field.id !== "links" && field.id !== "search") return;
  if (findLinks(t).length) { e.preventDefault(); take(t); }
});
document.addEventListener("dragover", (e) => { e.preventDefault(); document.body.classList.add("dragging"); document.body.classList.toggle("files-in", [...e.dataTransfer.types].includes("Files")); });
document.addEventListener("dragleave", (e) => { if (!e.relatedTarget) document.body.classList.remove("dragging", "files-in"); });
document.addEventListener("drop", (e) => { e.preventDefault(); document.body.classList.remove("dragging", "files-in");
  if (e.dataTransfer.files.length) { if (!S.native) toast("หน้าต่างแบบนี้รับไฟล์ที่ลากมาไม่ได้ กดเลือกไฟล์แทน"); return; }  // the app itself sees where they are, and tells us below
  take(e.dataTransfer.getData("text/uri-list") || e.dataTransfer.getData("text")); });

/* Coming back to the window with a new link copied: offer it, never grab it silently. */
window.addEventListener("focus", async () => {
  if (!S.settings.watchClipboard || page === "conv" || document.querySelector("dialog[open]")) return;
  const t = (await api("clipboard")).text || "", urls = findLinks(t), key = urls.join("\n");
  if (!urls.length || t.length > 6000 || key === lastClip || urls.every((u) => tray.some((x) => x.url === u))) return;
  lastClip = key;
  if (S.settings.instant) return take(t);
  $("offer").replaceChildren(h("span.cut1", {}, urls.length > 1 ? `คัดลอกไว้ ${urls.length} ลิงก์` : "คัดลอกไว้ " + urls[0].replace(/^https?:\/\/(www\.)?/, "")),
    h("button.main", { type: "button", onclick: () => take(t) }, "ใช้ลิงก์นี้"), h("button.icon", { type: "button", "aria-label": "ไม่ใช้", onclick: hideOffer }, icon("x")));
  $(page === "list" ? "finder" : "paste").append($("offer")); $("offer").hidden = false;
});
const hideOffer = () => { $("offer").hidden = true; };

/* ------------------------------------------------------------ stage */
/* the sites' own marks, one ink (drawings from Simple Icons, CC0) */
const SITES = [["YouTube", "M23.498 6.186a3.016 3.016 0 0 0-2.122-2.136C19.505 3.545 12 3.545 12 3.545s-7.505 0-9.377.505A3.017 3.017 0 0 0 .502 6.186C0 8.07 0 12 0 12s0 3.93.502 5.814a3.016 3.016 0 0 0 2.122 2.136c1.871.505 9.376.505 9.376.505s7.505 0 9.377-.505a3.015 3.015 0 0 0 2.122-2.136C24 15.93 24 12 24 12s0-3.93-.502-5.814zM9.545 15.568V8.432L15.818 12l-6.273 3.568z"], ["TikTok", "M12.525.02c1.31-.02 2.61-.01 3.91-.02.08 1.53.63 3.09 1.75 4.17 1.12 1.11 2.7 1.62 4.24 1.79v4.03c-1.44-.05-2.89-.35-4.2-.97-.57-.26-1.1-.59-1.62-.93-.01 2.92.01 5.84-.02 8.75-.08 1.4-.54 2.79-1.35 3.94-1.31 1.92-3.58 3.17-5.91 3.21-1.43.08-2.86-.31-4.08-1.03-2.02-1.19-3.44-3.37-3.65-5.71-.02-.5-.03-1-.01-1.49.18-1.9 1.12-3.72 2.58-4.96 1.66-1.44 3.98-2.13 6.15-1.72.02 1.48-.04 2.96-.04 4.44-.99-.32-2.15-.23-3.02.37-.63.41-1.11 1.04-1.36 1.75-.21.51-.15 1.07-.14 1.61.24 1.64 1.82 3.02 3.5 2.87 1.12-.01 2.19-.66 2.77-1.61.19-.33.4-.67.41-1.06.1-1.79.06-3.57.07-5.36.01-4.03-.01-8.05.02-12.07z"], ["Instagram", "M7.0301.084c-1.2768.0602-2.1487.264-2.911.5634-.7888.3075-1.4575.72-2.1228 1.3877-.6652.6677-1.075 1.3368-1.3802 2.127-.2954.7638-.4956 1.6365-.552 2.914-.0564 1.2775-.0689 1.6882-.0626 4.947.0062 3.2586.0206 3.6671.0825 4.9473.061 1.2765.264 2.1482.5635 2.9107.308.7889.72 1.4573 1.388 2.1228.6679.6655 1.3365 1.0743 2.1285 1.38.7632.295 1.6361.4961 2.9134.552 1.2773.056 1.6884.069 4.9462.0627 3.2578-.0062 3.668-.0207 4.9478-.0814 1.28-.0607 2.147-.2652 2.9098-.5633.7889-.3086 1.4578-.72 2.1228-1.3881.665-.6682 1.0745-1.3378 1.3795-2.1284.2957-.7632.4966-1.636.552-2.9124.056-1.2809.0692-1.6898.063-4.948-.0063-3.2583-.021-3.6668-.0817-4.9465-.0607-1.2797-.264-2.1487-.5633-2.9117-.3084-.7889-.72-1.4568-1.3876-2.1228C21.2982 1.33 20.628.9208 19.8378.6165 19.074.321 18.2017.1197 16.9244.0645 15.6471.0093 15.236-.005 11.977.0014 8.718.0076 8.31.0215 7.0301.0839m.1402 21.6932c-1.17-.0509-1.8053-.2453-2.2287-.408-.5606-.216-.96-.4771-1.3819-.895-.422-.4178-.6811-.8186-.9-1.378-.1644-.4234-.3624-1.058-.4171-2.228-.0595-1.2645-.072-1.6442-.079-4.848-.007-3.2037.0053-3.583.0607-4.848.05-1.169.2456-1.805.408-2.2282.216-.5613.4762-.96.895-1.3816.4188-.4217.8184-.6814 1.3783-.9003.423-.1651 1.0575-.3614 2.227-.4171 1.2655-.06 1.6447-.072 4.848-.079 3.2033-.007 3.5835.005 4.8495.0608 1.169.0508 1.8053.2445 2.228.408.5608.216.96.4754 1.3816.895.4217.4194.6816.8176.9005 1.3787.1653.4217.3617 1.056.4169 2.2263.0602 1.2655.0739 1.645.0796 4.848.0058 3.203-.0055 3.5834-.061 4.848-.051 1.17-.245 1.8055-.408 2.2294-.216.5604-.4763.96-.8954 1.3814-.419.4215-.8181.6811-1.3783.9-.4224.1649-1.0577.3617-2.2262.4174-1.2656.0595-1.6448.072-4.8493.079-3.2045.007-3.5825-.006-4.848-.0608M16.953 5.5864A1.44 1.44 0 1 0 18.39 4.144a1.44 1.44 0 0 0-1.437 1.4424M5.8385 12.012c.0067 3.4032 2.7706 6.1557 6.173 6.1493 3.4026-.0065 6.157-2.7701 6.1506-6.1733-.0065-3.4032-2.771-6.1565-6.174-6.1498-3.403.0067-6.156 2.771-6.1496 6.1738M8 12.0077a4 4 0 1 1 4.008 3.9921A3.9996 3.9996 0 0 1 8 12.0077"], ["Facebook", "M9.101 23.691v-7.98H6.627v-3.667h2.474v-1.58c0-4.085 1.848-5.978 5.858-5.978.401 0 .955.042 1.468.103a8.68 8.68 0 0 1 1.141.195v3.325a8.623 8.623 0 0 0-.653-.036 26.805 26.805 0 0 0-.733-.009c-.707 0-1.259.096-1.675.309a1.686 1.686 0 0 0-.679.622c-.258.42-.374.995-.374 1.752v1.297h3.919l-.386 2.103-.287 1.564h-3.246v8.245C19.396 23.238 24 18.179 24 12.044c0-6.627-5.373-12-12-12s-12 5.373-12 12c0 5.628 3.874 10.35 9.101 11.647Z"], ["X", "M14.234 10.162 22.977 0h-2.072l-7.591 8.824L7.251 0H.258l9.168 13.343L.258 24H2.33l8.016-9.318L16.749 24h6.993zm-2.837 3.299-.929-1.329L3.076 1.56h3.182l5.965 8.532.929 1.329 7.754 11.09h-3.182z"], ["Apple Music", "M23.994 6.124a9.23 9.23 0 00-.24-2.19c-.317-1.31-1.062-2.31-2.18-3.043a5.022 5.022 0 00-1.877-.726 10.496 10.496 0 00-1.564-.15c-.04-.003-.083-.01-.124-.013H5.986c-.152.01-.303.017-.455.026-.747.043-1.49.123-2.193.4-1.336.53-2.3 1.452-2.865 2.78-.192.448-.292.925-.363 1.408-.056.392-.088.785-.1 1.18 0 .032-.007.062-.01.093v12.223c.01.14.017.283.027.424.05.815.154 1.624.497 2.373.65 1.42 1.738 2.353 3.234 2.801.42.127.856.187 1.293.228.555.053 1.11.06 1.667.06h11.03a12.5 12.5 0 001.57-.1c.822-.106 1.596-.35 2.295-.81a5.046 5.046 0 001.88-2.207c.186-.42.293-.87.37-1.324.113-.675.138-1.358.137-2.04-.002-3.8 0-7.595-.003-11.393zm-6.423 3.99v5.712c0 .417-.058.827-.244 1.206-.29.59-.76.962-1.388 1.14-.35.1-.706.157-1.07.173-.95.045-1.773-.6-1.943-1.536a1.88 1.88 0 011.038-2.022c.323-.16.67-.25 1.018-.324.378-.082.758-.153 1.134-.24.274-.063.457-.23.51-.516a.904.904 0 00.02-.193c0-1.815 0-3.63-.002-5.443a.725.725 0 00-.026-.185c-.04-.15-.15-.243-.304-.234-.16.01-.318.035-.475.066-.76.15-1.52.303-2.28.456l-2.325.47-1.374.278c-.016.003-.032.01-.048.013-.277.077-.377.203-.39.49-.002.042 0 .086 0 .13-.002 2.602 0 5.204-.003 7.805 0 .42-.047.836-.215 1.227-.278.64-.77 1.04-1.434 1.233-.35.1-.71.16-1.075.172-.96.036-1.755-.6-1.92-1.544-.14-.812.23-1.685 1.154-2.075.357-.15.73-.232 1.108-.31.287-.06.575-.116.86-.177.383-.083.583-.323.6-.714v-.15c0-2.96 0-5.922.002-8.882 0-.123.013-.25.042-.37.07-.285.273-.448.546-.518.255-.066.515-.112.774-.165.733-.15 1.466-.296 2.2-.444l2.27-.46c.67-.134 1.34-.27 2.01-.403.22-.043.442-.088.663-.106.31-.025.523.17.554.482.008.073.012.148.012.223.002 1.91.002 3.822 0 5.732z"], ["SoundCloud", "M23.999 14.165c-.052 1.796-1.612 3.169-3.4 3.169h-8.18a.68.68 0 0 1-.675-.683V7.862a.747.747 0 0 1 .452-.724s.75-.513 2.333-.513a5.364 5.364 0 0 1 2.763.755 5.433 5.433 0 0 1 2.57 3.54c.282-.08.574-.121.868-.12.884 0 1.73.358 2.347.992s.948 1.49.922 2.373ZM10.721 8.421c.247 2.98.427 5.697 0 8.672a.264.264 0 0 1-.53 0c-.395-2.946-.22-5.718 0-8.672a.264.264 0 0 1 .53 0ZM9.072 9.448c.285 2.659.37 4.986-.006 7.655a.277.277 0 0 1-.55 0c-.331-2.63-.256-5.02 0-7.655a.277.277 0 0 1 .556 0Zm-1.663-.257c.27 2.726.39 5.171 0 7.904a.266.266 0 0 1-.532 0c-.38-2.69-.257-5.21 0-7.904a.266.266 0 0 1 .532 0Zm-1.647.77a26.108 26.108 0 0 1-.008 7.147.272.272 0 0 1-.542 0 27.955 27.955 0 0 1 0-7.147.275.275 0 0 1 .55 0Zm-1.67 1.769c.421 1.865.228 3.5-.029 5.388a.257.257 0 0 1-.514 0c-.21-1.858-.398-3.549 0-5.389a.272.272 0 0 1 .543 0Zm-1.655-.273c.388 1.897.26 3.508-.01 5.412-.026.28-.514.283-.54 0-.244-1.878-.347-3.54-.01-5.412a.283.283 0 0 1 .56 0Zm-1.668.911c.4 1.268.257 2.292-.026 3.572a.257.257 0 0 1-.514 0c-.241-1.262-.354-2.312-.023-3.572a.283.283 0 0 1 .563 0Z"], ["Vimeo", "M23.9765 6.4168c-.105 2.338-1.739 5.5429-4.894 9.6088-3.2679 4.247-6.0258 6.3699-8.2898 6.3699-1.409 0-2.578-1.294-3.553-3.881l-1.9179-7.1138c-.719-2.584-1.488-3.878-2.312-3.878-.179 0-.806.378-1.8809 1.132l-1.129-1.457a315.06 315.06 0 003.501-3.1279c1.579-1.368 2.765-2.085 3.5539-2.159 1.867-.18 3.016 1.1 3.447 3.838.465 2.953.789 4.789.971 5.5069.5389 2.45 1.1309 3.674 1.7759 3.674.502 0 1.256-.796 2.265-2.385 1.004-1.589 1.54-2.797 1.612-3.628.144-1.371-.395-2.061-1.614-2.061-.574 0-1.167.121-1.777.391 1.186-3.8679 3.434-5.7568 6.7619-5.6368 2.4729.06 3.6279 1.664 3.4929 4.7969z"], ["Twitch", "M11.571 4.714h1.715v5.143H11.57zm4.715 0H18v5.143h-1.714zM6 0L1.714 4.286v15.428h5.143V24l4.286-4.286h3.428L22.286 12V0zm14.571 11.143l-3.428 3.428h-3.429l-3 3v-3H6.857V1.714h13.714Z"]];
function drawStage() {
  const el = $("stage"), d = single(), view = viewNow(); el.className = "stage"; document.body.classList.toggle("many", view === "work" && !d && tray.length > 1);
  if (view === "home") return el.replaceChildren();
  if (view === "drop") return drawDrop(el);
  if (view === "empty") return el.replaceChildren(h("div.start", {}, h("h1", {}, "โหลดคลิปไหนดี"), h("div.sites", { role: "img", "aria-label": "ใช้ได้กับ " + SITES.map(([n]) => n).join(", ") + " และอีกกว่า 1,000 เว็บ" }, SITES.map(([n, d]) => { const i = h("i", { title: n }); i.innerHTML = `<svg viewBox="0 0 24 24" fill="currentColor"><path d="${d}"/></svg>`; return i; }), h("span", {}, "และอีกกว่า 1,000 เว็บ"))));
  if (found?.open) return drawFound(el);
  if (tray.length === 1 && tray[0].loading) { el.classList.add("wait"); return el.replaceChildren(h("div.viewer", {}, screen(16 / 9)), h("header.what", { role: "status" }, h("h1.shiny", {}, "กำลังอ่านลิงก์"), h("p.cut1", {}, tray[0].url)), h("div.trim", {}, h("div.bar"))); }
  if (tray.length === 1 && tray[0].error) return el.replaceChildren(failBox(tray[0]));
  if (d) return drawOne(el, d);
  here === "conv" ? drawFiles(el) : drawMany(el);
}
function screen(ar, ...kids) { const s = h("div.screen", {}, kids); s.style.setProperty("--ar", ar); return s; }
function failBox(t) {
  const again = async () => { const mine = tray, p = probe(t, false, true); drawStage(); await p; if (tray === mine) soon(); };
  const [why, todo] = t.error.msg.split("\n"), code = t.error.code;
  /* what would help stands first: asking again changes nothing while the site wants a login, or the engine is behind */
  const cure = LOGIN.includes(code) ? signer(t.url) || ["เลือกเบราว์เซอร์ที่ล็อกอินไว้", () => openSettings("account")] : ["blocked", "engine"].includes(code) ? ["อัปเดต Engine แล้วลองใหม่", async () => { await updateEngine(); again(); }] : null;
  return h("div.begin.fail", { role: "alert" }, icon("warn"), h("h1", {}, why), todo && h("p.todo", {}, cure?.[2] ? `ล็อกอินในหน้าต่างที่เปิดขึ้น แล้วคลิปนี้จะขึ้นมาเอง` : todo), !LOGIN.includes(code) && t.error.detail && h("p", {}, t.error.detail.replace(/^ERROR:\s*/, "").slice(0, 160)),
    h("div", {}, cure && h("button.main", { onclick: cure[1], disabled: !!cure[2] }, cure[0]), !cure?.[2] && h(cure ? "button.soft" : "button.main", { onclick: again }, "ลองใหม่"), h("button.soft", { onclick: () => clearTray() }, "เอาลิงก์ออก")));
}
const LOGIN = ["bot", "age", "members", "private", "login", "cookies"];
/* signing in to a site: once, in a window of the computer's own browser. Clips that wait for it go on by themselves */
const siteOf = (url) => { let host = ""; try { host = new URL(url).hostname; } catch {} return Object.keys(S.login.sites).find((k) => S.login.sites[k].hosts.some((x) => host === x || host.endsWith("." + x))); };
const signIn = (site) => run("login", { site });
function signer(url) {
  const k = siteOf(url), L = S.login, name = k && L.sites[k].name; if (!k || !L.can) return null;
  return L.busy === k ? ["กำลังรอล็อกอิน", null, true] : [L.have[k] ? `ล็อกอิน ${name} ใหม่` : `ล็อกอิน ${name}`, () => signIn(k)];
}
function heardLogin(L) {
  const was = S.login, fresh = Object.keys(L.have).filter((k) => L.have[k] > (was.have[k] || 0)); S.login = L;
  if (L.wrong && L.wrong !== was.wrong) toast(L.wrong);
  for (const k of fresh) toast(`ล็อกอิน ${L.sites[k].name} แล้ว ครั้งต่อไปไม่ต้องล็อกอินอีก`);
  if ($("settings").open) drawSettings();
  const stuck = tray.filter((t) => LOGIN.includes(t.error?.code)), on = stuck.filter((t) => fresh.includes(siteOf(t.url)));
  on.forEach(async (t) => { const mine = tray, p = probe(t, false, true); await p; if (tray === mine) soon(); });
  if (stuck.length) drawStage();
  later();
}
function clearTray(quiet) { stopShots(); found = null; held = null; tray = []; trim = null; cued = null; song = {}; shot = freshShot(); hush(); playing = false; $("links").value = ""; if (!quiet) show(); }
const doneBefore = (d) => S.jobs.find((j) => j.status === "done" && (j.url === d.url || (d.id && j.url.includes(d.id) && d.id.length > 7)));

/** The largest still there is. A missing YouTube still arrives as a tiny grey picture, so size is checked too. */
function still(d) {
  const all = [...(d.posters || []), d.thumb].filter(Boolean); if (!all.length) return null;
  const next = () => { all.length > 1 ? (all.shift(), (e.src = own(all[0]))) : e.remove(); };
  const e = h("img", { src: own(all[0]), alt: "", referrerpolicy: "no-referrer", onerror: () => next(), onload: () => (e.naturalWidth <= 120 && all.length > 1 ? next() : e.classList.add("ok")) });
  return e;
}
function drawOne(el, d) {
  const best = d.qualities[0], yt = d.site === "Youtube" && d.id, tall = best && best.w && best.h && best.w < best.h, cover = d.apple && !playing;
  const box = d.local ? localScreen(d) : screen(cover ? 1 : tall ? best.w / best.h : 16 / 9, playing ? h("iframe", { id: "player", title: "ตัวอย่างคลิป", allow: "autoplay; encrypted-media; fullscreen", referrerpolicy: "strict-origin-when-cross-origin", onload: hello,
    src: `https://www.youtube-nocookie.com/embed/${encodeURIComponent(d.id)}?enablejsapi=1&autoplay=${now && resting ? 0 : 1}&start=${Math.floor(now ?? begin)}&origin=${encodeURIComponent(location.origin)}` }) : still(d), h("canvas", { id: "scrub" }),
    !playing && yt && h("button.play", { "aria-label": "เล่นตัวอย่าง", title: "เล่น (Space)", onclick: playOrPause }, icon("play")),
    !playing && d.duration > 0 && h("span.at.time", { id: "at" }, clock(d.duration)));
  box.id = "screen"; if (d.beat || song.on) findSong(d);
  const help = songOpen(d), cutting = !help && shotsOpen(d); el.classList.toggle("music", help); el.classList.toggle("cutting", cutting); if (!help) hush();
  el.replaceChildren(...(help || cutting ? [h("div.pair", {}, h("div.left", {}, h("div.viewer", {}, box), heading(d)), help ? h("section.song", { id: "song", "aria-label": "ช่วยทำเพลง" }) : h("section.shotbox", { id: "shots", "aria-label": "แบ่งเป็นช็อต" })), help && h("div.lane", { id: "lane", "data-own": "1", hidden: true })].filter(Boolean) : [h("div.viewer", {}, box), heading(d)]), d.duration > 0 && (d.local || spec.format !== "jpg") ? trimmer(d) : "");
  el.classList.toggle("sound", !!d.local && !d.thumb && !help && !cutting); if (help) drawSong(); if (cutting) drawShots(); if (d.local && playing) $("player")?.play()?.catch(() => {});
  if ($("film")) film(d);
  placeTrim();
}
async function wholeList() { const t = tray[0], mine = tray, p = probe(t, true); drawStage(); await p; if (tray === mine) soon(); }

/* ---- frames of the clip itself, from the preview sheets the site publishes */
const sheets = new Map();
function sheet(url, then) {
  let s = sheets.get(url);
  if (!s) { s = { img: new Image(), ok: false, wait: new Set() }; sheets.set(url, s); s.img.referrerPolicy = "no-referrer"; s.img.onload = () => { s.ok = true; s.wait.forEach((f) => f()); s.wait.clear(); }; s.img.src = url; }
  if (!s.ok) s.wait.add(then);
  return s.ok && s.img;
}
function paintFrame(c, b, t, x, y, w, hh, then) {
  const per = b.cols * b.rows, i = Math.min(b.count - 1, Math.max(0, b.from ? b.from.findLastIndex((x) => t >= x - 0.01) : Math.floor(t * b.fps))), im = sheet(b.urls[Math.min(b.urls.length - 1, Math.floor(i / per))], then); if (!im) return false;
  const k = i % per, r = w / hh, sw = Math.min(b.w, b.h * r), sh = sw / r;
  c.drawImage(im, (k % b.cols) * b.w + (b.w - sw) / 2, Math.floor(k / b.cols) * b.h + (b.h - sh) / 2, sw, sh, x, y, w, hh); return true;
}
/** The sound as a row of bars, each as tall as that moment is loud: the song's own shape. up: 0 a row of dots, 1 the whole of it. */
function paintWave(c, [low, high, loud], W, H, k, up) {
  const n = Math.min(300, Math.max(8, Math.round(W / (5 * k)))), step = W / n, wide = step - 1.4 * k, room = H * 0.8, top = Math.max(...loud) || 1, tall = [];
  for (let i = 0; i < n; i++) {  // mostly how loud it is, with a little of its peak, so a drum still stands out
    let sum = 0, peak = 0; const a = Math.floor((i / n) * loud.length), z = Math.max(a + 1, Math.floor(((i + 1) / n) * loud.length)); for (let j = a; j < z; j++) { sum += loud[j]; peak = Math.max(peak, low[j], high[j]); }
    tall.push(0.72 * (sum / (z - a) / top) + 0.28 * (peak / 250));
  }
  const most = Math.max(...tall) || 1; c.beginPath();
  tall.forEach((v, i) => { const wave = Math.min(1, Math.max(0, up * 1.6 - (i / n) * 0.6)), t = Math.max(2.5 * k, (v / most) ** 0.85 * room * wave); c.roundRect(i * step + 0.7 * k, (H - t) / 2, wide, t, Math.min(2 * k, wide / 2)); }); c.fill();
}
/* what is taken decides what the strip shows: the picture for a video, the sound itself for sound */
const asWave = (d) => kindOf(spec.format) === "audio" || (!!d.wave && !d.boards.length && !(d.local && d.qualities.length));
let growing = 0;
function film(d) {
  const cv = $("film"); if (!cv || single() !== d) return;
  const k = devicePixelRatio || 1, W = Math.round(cv.clientWidth * k), H = Math.round(cv.clientHeight * k); if (!W || !H) return;
  cv.width = W; cv.height = H; const c = cv.getContext("2d"), heard = asWave(d), chosen = () => { const o = $("film2"); if (!o) return; o.width = W; o.height = H; o.getContext("2d").drawImage(cv, 0, 0); }, b = d.boards?.find((x) => x.h >= H * 0.9) || d.boards?.[d.boards.length - 1]; cancelAnimationFrame(growing);
  if (d.strip !== heard) { d.strip = heard; d.grown = 0; }
  if (d.local && !d.boards.length && d.qualities.length && !d.asked) { d.asked = true; const look = (exact) => api("frames", { id: d.id, exact }).then((r) => { if (r.sheet) { d.boards = [{ ...r.sheet, urls: [own(`/media/${d.id}/sheet.jpg`) + (exact ? "&exact" : "")] }]; filmAgain(); peekAgain(); if (r.more) look(true); } }); look(false); }
  const ask = heard && d.wave && !d.peaks; if (ask) { d.peaks = []; d.hearing = true; api("wave", { url: d.url }).then((r) => { d.peaks = r.peaks || []; d.hearing = false; filmAgain(); }); }
  $("track").classList.toggle("hearing", heard && !!d.hearing); $("track").classList.toggle("shots", !!b && !heard); chosen(); ruler(d);
  if (b && !heard) { const cw = H * (b.w / b.h), n = Math.max(1, Math.round(W / cw)), w = W / n, again = filmAgain; for (let i = 0; i < n; i++) paintFrame(c, b, ((i + 0.5) / n) * d.duration, i * w, 0, w - (i < n - 1 ? 2 * k : 0), H, again); return chosen(); }
  if (heard && d.hearing) return;
  if (heard && d.peaks?.length) {
    c.fillStyle = getComputedStyle(cv).color; if (matchMedia("(prefers-reduced-motion: reduce)").matches) d.grown = 1;
    if (d.grown === 1) { paintWave(c, d.peaks, W, H, k, 1); return chosen(); }
    const from = performance.now(), step = (t) => { d.grown = Math.min(1, Math.max(0, t - from) / 520); c.clearRect(0, 0, W, H); paintWave(c, d.peaks, W, H, k, 1 - (1 - d.grown) ** 4); chosen(); if (d.grown < 1) growing = requestAnimationFrame(step); };
    return void (growing = requestAnimationFrame(step));
  }
  // neither pictures nor sound: an even row of dots, not made-up frames or a made-up wave
  c.fillStyle = getComputedStyle(cv).color; const step = 9 * k; for (let x = step / 2; x < W; x += step) { c.beginPath(); c.arc(x, H / 2, 1.5 * k, 0, 7); c.fill(); } chosen();
}
/** The times above the strip. */
function ruler(d) {
  const el = $("ruler"), w = el.clientWidth, key = w + "/" + d.duration; if (!w || el.dataset.key === key) return; el.dataset.key = key;
  const room = Math.max(3, Math.min(12, w / 90)), gap = [0.5, 1, 2, 5, 10, 15, 20, 30, 60, 120, 300, 600, 900, 1800, 3600].find((v) => v >= d.duration / room) || Math.ceil(d.duration / room / 3600) * 3600, all = [];
  for (let i = 0; (i * gap) / 5 <= d.duration + 1e-6; i++) all.push(h("i", { style: { left: ((i * gap) / 5 / d.duration) * 100 + "%" } }, i % 5 ? "" : h("b", {}, gap < 1 ? clockX((i * gap) / 5) : clock((i * gap) / 5))));
  el.replaceChildren(...all);
}
const filmAgain = () => { const d = single(); if (d) film(d); };
let filmId = 0; window.addEventListener("resize", () => { cancelAnimationFrame(filmId); filmId = requestAnimationFrame(filmAgain); });
let peekAt = null;
let peekHeld = false; const peekAgain = () => { if (peekAt != null) peek(peekAt, peekHeld); };
/** Show the moment under the pointer, large. */
function peek(t, held) {
  const d = single(), cv = $("scrub"), box = $("screen"), head = $("at1"); if (!d || !cv) return; peekAt = t; peekHeld = !!held;
  const b = d.boards?.[d.boards.length - 1], at = $("at");
  head.classList.toggle("on", t != null); if (t != null) head.style.left = (t / d.duration) * 100 + "%";
  if (at) at.textContent = clock(t == null ? d.duration : t);
  if (t == null || !b || (playing && !held)) { cv.classList.remove("on"); box.classList.remove("scrub"); return; }
  const w = d.local ? b.w : Math.round(box.clientWidth), hh = d.local ? b.h : Math.round(box.clientHeight); if (cv.width !== w || cv.height !== hh) { cv.width = w; cv.height = hh; }
  const c = cv.getContext("2d"); c.imageSmoothingQuality = "high"; if (paintFrame(c, b, t, 0, 0, w, hh, peekAgain)) { cv.classList.add("on"); box.classList.add("scrub"); }
}

/* ---- trim: an in and an out point on the clip, as in an editor */
let now = null;
const hello = () => { const w = $("player")?.contentWindow; w && w.postMessage(JSON.stringify({ event: "listening", id: 1, channel: "widget" }), "*"); };
window.addEventListener("message", (e) => {
  if (!/^https:\/\/www\.youtube(-nocookie)?\.com$/.test(e.origin)) return;
  try { const m = JSON.parse(e.data), st = m.info?.playerState; if (typeof st === "number") rest(st !== 1 && st !== 3); if (m.info && typeof m.info.currentTime === "number") { const first = now === null; now = m.info.currentTime; if (first) showLive(); heardAt(now); } } catch { /* not ours */ }
});
/* the clip can be played, stopped and moved from here too: with Space, with the button above the strip, or by a click on the strip */
let resting = false, cued = null, begin = 0, before = 0;     // cued: where a click set the play; begin: where this play started
const tube = (func, ...args) => $("player")?.contentWindow?.postMessage(JSON.stringify({ event: "command", func, args }), "*");
const canPlay = (d) => !!d && d.duration > 0 && (d.local ? !d.noPlay : d.site === "Youtube" && !!d.id);
/* one shape that turns from play into pause and back: every number of the one path has its place in the other */
const SHAPES = { play: ["M5 4Q5 2 7 3L11 5.5Q11 5.5 11 5.5L11 14.5Q11 14.5 11 14.5L7 17Q5 18 5 16Z", "M10.5 5.2Q10.5 5.2 10.5 5.2L16.5 9Q18 10 16.5 11L16.5 11Q16.5 11 16.5 11L10.5 14.8Q10.5 14.8 10.5 14.8Z"],
  pause: ["M4 4Q4 3 5 3L7 3Q8 3 8 4L8 16Q8 17 7 17L5 17Q4 17 4 16Z", "M12 4Q12 3 13 3L15 3Q16 3 16 4L16 16Q16 17 15 17L13 17Q12 17 12 16Z"] };
let turned = 0, turning = 0;  // 0 play, 1 pause
function shape(v) { const n = (s) => s.match(/[\d.]+/g).map(Number); document.querySelectorAll("#hold path").forEach((p, i) => { const a = n(SHAPES.play[i]), z = n(SHAPES.pause[i]); let j = 0; p.setAttribute("d", SHAPES.play[i].replace(/[\d.]+/g, () => (a[j] + (z[j++] - a[j - 1]) * v).toFixed(2))); }); }
function holdFace() {
  const b = $("hold"), to = playing && !resting ? 1 : 0; if (!b) return; const name = to ? "หยุด" : playing ? "เล่นต่อ" : trim ? "เล่นช่วงที่เลือก" : "เล่น"; b.title = name + " (Space)"; b.setAttribute("aria-label", name);
  cancelAnimationFrame(turning); if (matchMedia("(prefers-reduced-motion: reduce)").matches) turned = to; if (turned === to) return shape(to);
  const from = turned, t0 = performance.now(), step = (t) => { const x = Math.min(1, Math.max(0, t - t0) / 170); turned = from + (to - from) * (1 - (1 - x) ** 3); shape(turned); if (x < 1) turning = requestAnimationFrame(step); }; shape(from); turning = requestAnimationFrame(step);
}
const showLive = () => { document.querySelectorAll(".points .live").forEach((b) => (b.hidden = false)); if ($("thint")) $("thint").hidden = true; };
function rest(on) { resting = on; holdFace(); laneRun(); }
/** The flag on the strip stands at t; null takes it away. */
function flag(t) { const d = single(), el = $("head"); if (!d || !el) return; el.classList.toggle("on", t != null); if (t != null) el.style.left = Math.min(100, (t / d.duration) * 100) + "%"; }
/** The play has come to t. It ends where the chosen part ends, ready to be played again. */
function heardAt(t) {
  const v = $("player"), was = before; before = t; if (cued != null && Math.abs(t - cued) < 1.5) cued = null; flag(cued ?? t); laneHeard(t); shotHeard(t);
  if (trim && !resting && was < trim[1] && t >= trim[1] && t - was < 1.5) { if (looped(single())) return goTo(trim[0]); v.nodeName === "VIDEO" ? v.pause() : tube("pauseVideo"); rest(true); goTo(trim[0]); }
}
function playOrPause() {
  const v = $("player");
  if (!playing || !v) { if (!canPlay(single())) return; begin = cued ?? trim?.[0] ?? 0; before = begin; playing = true; now = null; resting = false; return drawStage(); }
  if (v.nodeName === "VIDEO") return v.paused ? v.play() : v.pause();
  tube(resting ? "playVideo" : "pauseVideo"); rest(!resting);
}
function goTo(t) { const v = $("player"); if (!canPlay(single())) return; cued = before = t; flag(t); laneRest(t); if (!playing || !v) return; v.nodeName === "VIDEO" ? (v.currentTime = t) : tube("seekTo", t, true); }
let trimSet = null;
/* The strip after TrimRange of React Bits: the edges are dragged, the chosen part slides as one, a click inside it sets where to play from. */
function trimmer(d) {
  const all = () => trim || [0, d.duration], least = Math.min(0.2, d.duration), whole = (t) => (t[0] <= 0.05 && t[1] >= d.duration - 0.05 ? null : t);
  const take = (t) => { trim = whole(t); placeTrim(); drawWill(); }, unloop = () => { if (!song.loop) return; song.loop = 0; drawSong(); };
  const set = (i, v) => { unloop(); const t = [...all()]; t[i] = i ? Math.min(d.duration, Math.max(t[0] + least, v)) : Math.max(0, Math.min(t[1] - least, v)); take(t); return t[i]; };
  const slide = (from, by) => { const m = Math.min(d.duration - from[1], Math.max(-from[0], by)); if (!looped(d)) return take([from[0] + m, from[1] + m]); trim = loopSlide(d, from[0] + m); placeTrim(); drawLane(); drawWill(); };
  trimSet = set;
  const field = (i, name) => h("input.time", { id: "t" + i, "aria-label": name, onkeydown: (e) => { if (e.key === "Enter") e.target.blur(); }, onchange: (e) => { const v = unclock(e.target.value); v == null ? placeTrim() : set(i, v); } });
  const where = (e) => { const r = $("track").getBoundingClientRect(); return ((e.clientX - r.left) / r.width) * d.duration; }, when = (e) => Math.min(d.duration, Math.max(0, where(e)));
  const grip = (i, name) => h("button.grip." + (i ? "b" : "a"), { id: "g" + i, role: "slider", "aria-label": name, "aria-valuemin": "0", "aria-valuemax": String(Math.round(d.duration)), onblur: (e) => { e.target.classList.remove("byhand"); peek(null); },
    onkeydown: (e) => { e.currentTarget.classList.remove("byhand"); const s = { ArrowLeft: -1, ArrowDown: -1, ArrowRight: 1, ArrowUp: 1, PageDown: -10, PageUp: 10, Home: -d.duration, End: d.duration }[e.key]; if (!s) return; e.preventDefault(); if (e.shiftKey) slide(all(), s); else set(i, all()[i] + s); peek(all()[i], true); } }, h("span", {}, h("i")));
  let drag = null;
  const down = (e) => {
    if (e.button || !e.isPrimary || drag) return; const t = where(e), g = e.target.closest(".grip"), [a, b] = all(), el = $("track");
    const part = g ? (g.id === "g1" ? 1 : 0) : t >= a && t <= b ? "all" : t < (a + b) / 2 ? 0 : 1;
    e.preventDefault(); el.setPointerCapture(e.pointerId); if (!g && part !== "all") set(part, t);
    drag = { part, x: e.clientX, from: [...all()], moved: false }; el.dataset.held = part === "all" ? "all" : "g" + part; $("trim").classList.add("held");
    if (part !== "all") { $("g" + part).classList.add("byhand"); $("g" + part).focus({ preventScroll: true }); peek(all()[part], true); }
  };
  const move = (e) => {
    if (!drag) return e.pointerType === "touch" ? undefined : peek(e.target.closest(".grip") ? null : when(e));
    if (Math.abs(e.clientX - drag.x) > 2) drag.moved = true; if (!drag.moved) return;
    const by = ((e.clientX - drag.x) / $("track").getBoundingClientRect().width) * d.duration;
    if (drag.part === "all") { if (whole(drag.from)) { slide(drag.from, by); peek(all()[0], true); } else peek(when(e)); } else peek(set(drag.part, drag.from[drag.part] + by), true);
  };
  const up = (e) => { if (!drag) return; const was = drag; drag = null; delete $("track").dataset.held; $("trim").classList.remove("held"); peek(null); if (e.type === "pointerup" && was.part === "all" && (!was.moved || !whole(was.from))) goTo(when(e)); };
  const ch = d.chapters.length > 1, live = (b) => ({ hidden: now === null, ...b });
  return h("div.trim", { id: "trim" },
    h("div.points", {}, canPlay(d) && h("button.hold", { id: "hold", onclick: playOrPause }, (() => { const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"); s.setAttribute("viewBox", "0 0 20 20"); s.setAttribute("aria-hidden", "true"); for (let i = 0; i < 2; i++) s.append(document.createElementNS(s.namespaceURI, "path")); return s; })()),
      h("div.stamps", {}, field(0, "เวลาเริ่ม"), icon("to"), field(1, "เวลาจบ")), h("span.dim.cut1", { id: "thint" }, "ลากขอบเพื่อเลือกช่วง"), loopSeg(d), shotsButton(d),
      h("button.soft.live", live({ title: "ปุ่มลัด I", onclick: () => set(0, now) }), "เริ่มตรงที่เล่น"), h("button.soft.live", live({ title: "ปุ่มลัด O", onclick: () => set(1, now) }), "จบตรงที่เล่น"),
      ch ? h("select", { id: "tch", "aria-label": "เลือกตอน", onchange: (e) => { unloop(); const c = d.chapters[e.target.value]; trim = c ? [c.start, Math.min(c.end, d.duration)] : null; placeTrim(); drawWill(); } }, h("option", { value: "" }, "ทั้งคลิป"), h("option", { value: "x", hidden: true }, "เลือกช่วงเอง"), d.chapters.map((c, i) => h("option", { value: String(i) }, `${clock(c.start)}  ${c.title}`)))
        : h("button.soft", { id: "treset", onclick: () => { trim = null; placeTrim(); drawWill(); } }, "ใช้ทั้งคลิป"),
      h("span.long", { title: "ความยาวที่จะได้" }, icon("cut"), h("span", { id: "tlen" }))),
    h("div.bed", {}, h("div.ruler", { id: "ruler", "aria-hidden": "true" }),
      h("div.track", { id: "track", onpointerdown: down, onpointermove: move, onpointerup: up, onpointercancel: up, onlostpointercapture: up, onpointerleave: () => { if (!drag) peek(null); } }, h("canvas", { id: "film" }), h("canvas", { id: "film2" }), h("canvas", { id: "rules" }),
        d.chapters.slice(1).map((c) => h("div.tick", { style: { left: (c.start / d.duration) * 100 + "%" } })), h("div.sel", { id: "sel" }), h("div.at1", { id: "at1" }), grip(0, "จุดเริ่ม"), grip(1, "จุดจบ"), h("div.head", { id: "head" }))));
}
function placeTrim() {
  const d = single(); if (!d || !$("sel")) return;
  const [a, b] = trim || [0, d.duration], p = (v) => (v / d.duration) * 100 + "%"; if (cued != null && (cued < a || cued >= b)) cued = null;
  $("t0").value = clockX(a); $("t1").value = clockX(b); $("g0").style.left = $("sel").style.left = p(a); $("g1").style.left = p(b); $("sel").style.width = p(b - a); $("film2").style.clipPath = `inset(0 ${p(d.duration - b)} 0 ${p(a)})`;
  [a, b].forEach((v, i) => { $("g" + i).setAttribute("aria-valuenow", Math.round(v)); $("g" + i).setAttribute("aria-valuetext", clockX(v)); });
  $("track").classList.toggle("part", !!trim); $("tlen").textContent = clockX(b - a); $("thint").hidden = !!trim || now !== null; if ($("treset")) $("treset").hidden = !trim;
  if (!playing || resting) flag(cued ?? (playing ? now : null)); holdFace();
  drawRules(d);
  if ($("tch")) { const i = trim ? d.chapters.findIndex((c) => Math.abs(c.start - a) < 0.05 && Math.abs(Math.min(c.end, d.duration) - b) < 0.05) : -1; $("tch").value = !trim ? "" : i < 0 ? "x" : String(i); }
}
const mod = (e) => (S.platform === "mac" ? e.metaKey : e.ctrlKey) && !e.altKey;
document.addEventListener("keydown", (e) => {
  const open = document.querySelector("dialog[open]"), typing = e.target.closest?.("input:not([type=checkbox]),textarea");
  if (e.key === "Escape" && !open && page === "list") { if (query) return find(""); turn(here); return show(); }
  if (e.key === "Escape" && !open && held) return hold(null);
  if (mod(e) && !open) {
    const go = { Enter: () => tray.length && !$("goBtn")?.disabled && $("goBtn").click(), KeyO: () => pickFiles(), Comma: () => openSettings(), KeyF: () => { page = "list"; show(); $("search").focus(); $("search").select(); },
      KeyL: () => { turn("clip"); show(); $("links").focus(); $("links").select(); }, KeyZ: () => !typing && !e.shiftKey && undo() }[e.code === "NumpadEnter" ? "Enter" : e.code];
    if (go && !(e.code === "KeyZ" && typing)) { e.preventDefault(); return go(); }
  }
  if (e.target.closest?.("input,textarea,select,dialog") || e.ctrlKey || e.metaKey) return;
  if (e.code === "Space" && page !== "list" && !open && !e.target.closest?.("button") && canPlay(single())) { e.preventDefault(); return playOrPause(); }
  if (now !== null && playing && trimSet) { if (e.code === "KeyI") trimSet(0, now); if (e.code === "KeyO") trimSet(1, now); }
});

function drawMany(el) {
  const ok = tray.filter((t) => !t.error), count = () => { const all = ok.every((t) => t.on); $("many").textContent = `เลือก ${picked().length} จาก ${tray.length}`; $("allBtn").textContent = all ? "ไม่เลือกเลย" : "เลือกทั้งหมด"; };
  swap(el, h("header.what", {}, h("h1.cut2", {}, trayTitle || `${tray.length} ลิงก์`), h("div.facts", {}, h("span", { id: "many" }), h("button.link", { id: "allBtn", onclick: () => { const all = ok.every((t) => t.on); ok.forEach((t) => (t.on = !all)); el.querySelectorAll(".row input:not(:disabled)").forEach((i) => (i.checked = !all)); count(); drawWill(); } }))),
    h("div.rows", {}, tray.map((t) => { const d = t.data || {}, old = t.data && doneBefore(t.data);
      return h("label.row" + (t.error ? ".err" : ""), {}, h("input", { type: "checkbox", "aria-label": d.title || t.url, checked: t.on && !t.error, disabled: !!t.error, onchange: (e) => { t.on = e.target.checked; count(); drawWill(); } }), pic(d.thumb),
        h("div", { style: { minWidth: 0 } }, h("div.cut1", {}, d.title || t.url), h("div.dim", {}, t.error ? t.error.msg : t.loading ? "กำลังอ่านลิงก์" : [d.channel, old && "เคยโหลดแล้ว"].filter(Boolean).join(" · "))),
        h("span.time.dim", {}, d.duration ? clock(d.duration) : ""), h("button.icon", { type: "button", "aria-label": "เอาออก", title: "เอาออก", onclick: (e) => { e.preventDefault(); tray.splice(tray.indexOf(t), 1); show(); } }, icon("x"))); })));
  count();
}

/* ------------------------------------------------------------ output settings */
function setSpec(patch) { Object.assign(spec, patch); for (const k in spec) if (spec[k] === undefined) delete spec[k]; perKind[kindOf(spec.format)] = spec.format; drawMake(); const d = single(); if (d && $("film") && d.strip !== asWave(d)) film(d); }
function choose(f) {
  const was = spec.format, open = single() && songOpen(single()), cutWas = shotsOpen(single()); if (f === was) return;
  setSpec({ format: f, vcodec: undefined, acodec: undefined, vid: undefined, aid: undefined, abit: undefined, split: kindOf(f) === "extra" ? undefined : spec.split });
  if (single() && ((f === "jpg") !== (was === "jpg") || open !== songOpen(single()) || cutWas !== shotsOpen(single()))) drawStage(); else if (open) drawSong();
}
const applyPreset = (p) => { const { stem, best } = spec; spec = { ...(stem && kindOf(p.spec.format) === "audio" ? { stem, best } : {}), ...p.spec }; setSpec({}); };

/** The clip's name and the few facts that help someone choose. */
function heading(d) {
  if (d.local) return localHeading(d);
  const best = d.qualities[0], old = doneBefore(d);
  return h("header.what", {}, h("h1.cut2", { title: d.title }, d.apple ? d.apple.name : d.title), h("p", {}, [d.apple ? [d.apple.artist, d.apple.album].filter(Boolean).join(" · ") : d.channel, !d.apple && best && qName(best.q) + (best.fps > 30 ? " " + best.fps + "fps" : "") + (best.hdr ? " HDR" : ""), /creative commons/i.test(d.license) && "Creative Commons", old && `เคยโหลดเป็น ${label(old.spec.format)} แล้ว`].filter(Boolean).join(" · "),
    songNote(d), d.apple && h("button.link", { title: `เสียงจาก YouTube: ${d.apple.found}`, onclick: () => search(`${d.apple.artist} ${d.apple.name}`, d.apple) }, d.apple.sure ? "ไม่ใช่เพลงนี้?" : "อาจไม่ใช่เวอร์ชันนี้ เลือกเอง"),
    found && !d.apple && h("button.link", { onclick: backToFound }, "ผลค้นหาอื่น"),
    inPlaylist(tray[0].url) && h("button.link", { onclick: wholeList }, "โหลดทั้งเพลย์ลิสต์")));
}
function drawMake() {
  if (here !== page && page !== "list") return;
  if (here === "conv") return drawInto();
  const el = $("make"), fmt = spec.format, kind = kindOf(fmt), d = single();
  el.hidden = viewNow() !== "work" || !!found?.open || (tray.length === 1 && !!tray[0].error); document.body.classList.toggle("solo", el.hidden);
  if (el.hidden) return el.replaceChildren();
  const press = (on) => String(!!on), sets = [];
  // the formats, each with what it is for and what it will weigh
  const names = Object.keys(FMT[kind]), few = names.slice(0, SHOWN), list = allFormats || !few.includes(fmt) ? names : few;
  sets.push(h("section", {}, seg("kind", KINDS, kind, (k) => choose(perKind[k]), "ประเภทไฟล์"), kind === "audio" && apart(setSpec),
    h("div.formats", { "data-k": kind, role: "group", "aria-label": "แบบไฟล์", style: { "--at": list.indexOf(fmt) } }, h("div.mark"), list.map((f) => { const size = d && kind !== "extra" ? plan(f === fmt ? spec : { format: f, quality: spec.quality, stem: spec.stem }).size : 0;
      return h("button", { "data-k": f, "aria-pressed": press(f === fmt), onclick: () => choose(f) }, icon("check"), h("b", {}, label(f)), h("span", {}, FMT[kind][f]), h("small", {}, bytes(size))); }),
      list.length < names.length && h("button.rest", { "data-k": "rest", onclick: () => { allFormats = true; drawMake(); } }, `แบบอื่นอีก ${names.length - list.length} แบบ`))));
  const tick = (name, on, fn, tip) => h("label.tick", { "data-k": name, title: tip }, h("input", { type: "checkbox", checked: !!on, onchange: fn }), name);
  const langs = d ? [...new Set([...d.subs, ...d.autoSubs])].slice(0, 8) : ["th", "en"], subOn = (l) => (spec.subs || []).includes(l), flip = (l) => setSpec({ subs: subOn(l) ? spec.subs.filter((x) => x !== l) : [...(spec.subs || []), l] });
  const subs = fmt === "jpg" ? [] : langs.map((l) => tick((kind === "extra" ? "" : "ซับ") + (LANG[l] || l), subOn(l), () => flip(l), d && !d.subs.includes(l) ? "ซับที่เว็บสร้างให้อัตโนมัติ" : ""));
  const rows = [];
  if (kind === "video") {
    const qs = (d ? d.qualities.map((q) => q.q) : [2160, 1440, 1080, 720]).filter((q, i) => q >= 360 || !i).slice(0, 7);
    const all = spec.quality && !qs.slice(d ? 1 : 0).includes(spec.quality) ? [...qs, spec.quality].sort((a, b) => b - a) : qs, top = d ? all[0] : 0;
    sets.push(h("section", { "data-k": "res" }, h("h2", {}, "ความละเอียด"), h("div.chips", { id: "quality", role: "group", "aria-label": "ความละเอียด" }, [0, ...all.filter((q) => q !== top)].map((q) => h("button", { "data-k": "q" + q, "aria-pressed": press((spec.quality || 0) === q), onclick: () => setSpec({ quality: q, vid: undefined }) }, q ? qName(q) : d && top ? qName(top) : "ชัดสุด")))));
  }
  rows.push(h("label", {}, h("h2", {}, "โปรเจกต์"), h("input", { id: "project", list: "projects", placeholder: "ตั้งชื่อเพื่อแยกโฟลเดอร์", autocomplete: "off", spellcheck: "false", maxlength: "80", value: S.settings.project || "", onchange: (e) => save({ project: e.target.value }), onkeydown: (e) => { if (e.key === "Enter") e.target.blur(); } })), h("datalist", { id: "projects" }, (S.settings.projects || []).map((p) => h("option", { value: p }))));
  sets.push(h("section.name", {}, rows));
  const more = kind === "extra" ? subs : [kind === "audio" && !d && tick("BPM และคีย์", songOnMany()?.on ?? picked().some((t) => t.data?.beat), () => { song.many = !(song.many ?? picked().some((t) => t.data?.beat)); drawMake(); }, "หา BPM และคีย์ของทุกเพลง แล้วใส่ในชื่อไฟล์"), subs, tick("ภาพปก", spec.cover, () => setSpec({ cover: spec.cover ? undefined : true })), d && d.chapters.length > 1 && tick(`แยก ${d.chapters.length} ตอน`, spec.split, () => setSpec({ split: spec.split ? undefined : true }), "ได้หนึ่งไฟล์ต่อหนึ่งตอน")];
  if (more.flat().some(Boolean)) sets.push(h("section", { "data-k": "more" }, h("h2", {}, kind === "extra" ? "ภาษา" : "เก็บไปด้วย"), h("div.ticks", {}, more)));
  if (fmt !== "jpg" && kind !== "extra") {
    const all = [...PRESETS, ...(S.settings.presets || [])], hit = all.findIndex((p) => ["format", "quality", "vcodec", "acodec", "abit", "depth", "rate", "fps"].every((k) => (p.spec[k] || 0) === (spec[k] || 0)));
    sets.push(h("section", { "data-k": "fine" }, h("button.more", { "aria-expanded": press(fine), onclick: () => { fine = !fine; drawMake(); if (fine) $("fine")?.scrollIntoView({ block: "nearest", behavior: calm.matches ? "auto" : "smooth" }); } }, "ขั้นสูง", icon("next")),
      fine && h("div.fine", { id: "fine" }, h("div.lines", {}, h("label", {}, "ชุดที่ใช้บ่อย", h("select", { onchange: (e) => { const v = e.target.value; if (v === "+") { e.target.value = String(hit); return savePreset(); } applyPreset(all[v]); } }, h("option", { value: "-1", hidden: true, selected: hit < 0 }, "กำหนดเอง"), all.map((p, i) => h("option", { value: String(i), selected: i === hit }, p.name)), h("option", { value: "+" }, "บันทึกชุดนี้ไว้ใช้")))),
        finePanel(kind, d))));
  }
  const before = el.querySelector(".formats")?.dataset.k; swap(el, h("div.scroll", {}, sets), h("div.go", {}, h("div.will", { id: "will", "data-own": "1", "aria-live": "polite" }), h("button.main", { id: "goBtn", title: S.platform === "mac" ? "⌘ Return" : "Ctrl + Enter", onclick: startDownload })));
  if (before && before !== kind) arrive(el.querySelectorAll(".formats > button"), 32, 10);
  drawWill();
}

function finePanel(kind, d) {
  const f = spec.format;
  const pick = (name, key, opts, num) => h("label", {}, name, h("select", { onchange: (e) => setSpec({ [key]: e.target.value === "" ? undefined : num ? Number(e.target.value) : e.target.value }) },
    opts.map(([v, t]) => h("option", { value: String(v), selected: String(spec[key] ?? "") === String(v) }, t))));
  const out = [], extra = [];
  if (kind === "video") {
    const vc = { mp4: [["", "H.264 (แนะนำ)"], ["copy", "ต้นฉบับ ไม่แปลง"], ["hevc", "HEVC / H.265"], ["vp9", "VP9"], ["av1", "AV1"]], mov: [["", "H.264 (แนะนำ)"], ["hevc", "HEVC / H.265"]],
      mkv: [["", "ต้นฉบับ ไม่แปลง"], ["h264", "H.264"], ["hevc", "HEVC / H.265"], ["vp9", "VP9"], ["av1", "AV1"]] }[f];
    if (vc) out.push(pick("Codec ภาพ", "vcodec", vc));
    out.push(pick("เฟรมเรต", "fps", [["", "ตามต้นฉบับ"], [60, "ไม่เกิน 60"], [30, "ไม่เกิน 30"], [25, "25"], [24, "24"]], true));
    const enc = f !== "prores" && (["h264", "hevc"].includes(spec.vcodec) || (["mp4", "mov"].includes(f) && !spec.vcodec));
    if (enc) out.push(pick("Bitrate ภาพ", "vbit", [["", "อัตโนมัติ คุณภาพสูง"], [80, "80 Mbps"], [50, "50 Mbps"], [30, "30 Mbps"], [16, "16 Mbps"], [8, "8 Mbps"], [4, "4 Mbps"]], true));
    const ac = { mp4: [["", spec.vcodec === "copy" ? "ต้นฉบับ ไม่แปลง" : "AAC"], ["copy", "ต้นฉบับ ไม่แปลง"], ["aac", "AAC"]], mov: [["", "PCM ไม่บีบอัด"], ["aac", "AAC"]], prores: [["", "PCM ไม่บีบอัด"], ["aac", "AAC"]],
      mkv: [["", "ต้นฉบับ ไม่แปลง"], ["flac", "FLAC"], ["pcm", "PCM"], ["aac", "AAC"], ["opus", "Opus"]] }[f];
    if (ac) out.push(pick("Codec เสียง", "acodec", ac));
    if (d && d.qualities.some((q) => q.hdr) && (["mkv", "webm"].includes(f) || ["hevc", "copy", "vp9", "av1"].includes(spec.vcodec))) out.push(pick("สี", "hdr", [["", "SDR ปกติ"], [1, "HDR"]], true));
  }
  const am = kind === "video" ? spec.acodec || { mp4: spec.vcodec === "copy" ? "copy" : "aac", mov: "pcm", prores: "pcm" }[f] || "copy" : { wav: "pcm", aiff: "pcm", flac: "flac", alac: "flac", mp3: "mp3", m4a: "aac", opus: "opus" }[f];
  if (["mp3", "aac"].includes(am)) out.push(pick("Bitrate เสียง", "abit", [["", "สูงสุด (320k)"], [256, "256k"], [192, "192k"], [128, "128k"]], true));
  if (am === "opus") out.push(pick("Bitrate เสียง", "abit", [["", "ต้นฉบับ / 192k"], [160, "160k"], [128, "128k"], [96, "96k"]], true));
  if (["pcm", "flac"].includes(am)) {
    out.push(pick("Bit depth", "depth", [["", "24-bit"], [16, "16-bit"], ...(am === "pcm" ? [[32, f === "aiff" ? "32-bit" : "32-bit float"]] : [])], true));
    out.push(pick("Sample rate", "rate", [["", "ตามต้นฉบับ"], [44100, "44.1 kHz"], [48000, "48 kHz"], [96000, "96 kHz"]], true));
  }
  if (d) {
    const field = (n, k) => h("label", {}, n, h("input", { value: tags[k] || "", maxlength: "200", oninput: (e) => { tags[k] = e.target.value; tags.edited = true; } }));
    out.push(field(kind === "audio" ? "ชื่อเพลง" : "ชื่อคลิป", "title"), field("ศิลปิน", "artist"), field("อัลบั้ม", "album"));
    const list = d.streams.filter((s) => (kind === "video" ? s.v || s.a : s.a && !s.v));
    if (list.length) extra.push(h("div", {}, h("h2", {}, "เลือกสตรีมเอง", h("span", {}, "ไม่เลือก = ดีที่สุด")), h("div.streams", {}, list.map((s) => { const key = s.v ? "vid" : "aid", on = spec[key] === s.id;
      return h("button", { "data-k": s.id, "aria-pressed": String(on), onclick: () => setSpec({ [key]: on ? undefined : s.id }) }, h("span", {}, s.v ? `${s.w || "?"}×${s.h || "?"} ${s.fps ? s.fps + "fps" : ""}${s.hdr ? " HDR" : ""}` : "เสียง" + (s.lang ? " " + s.lang : "")), h("span.time", {}, bytes(s.size)), h("small", {}, [cname(s.vc), cname(s.ac)].filter(Boolean).join(" + ")), h("small.time", {}, s.br ? s.br + "k" : "")); }))));
  }
  const own = S.settings.presets || [];
  if (own.length) extra.push(h("div", {}, own.map((p) => h("button.link", { style: { marginRight: "14px" }, onclick: async () => { const r = await run("settings", { presets: own.filter((x) => x.name !== p.name) }); if (!r.error) { S.settings = r; drawMake(); } } }, `ลบชุด “${p.name}”`))));
  return [h("div.lines", {}, out), extra];
}
/** Ask for a name, then do something with it. */
function nameIt(hint, done) {
  const box = h("input", { "aria-label": "ชื่อชุด", placeholder: hint, maxlength: "24" });
  const dlg = h("dialog.sheet.ask", { onclose: () => dlg.remove() }, h("form", { onsubmit: async (e) => { e.preventDefault(); const name = box.value.trim(); if (!name) return box.focus(); if (await done(name)) dlg.close(); } },
    h("h2", {}, "บันทึกไว้ใช้ครั้งต่อไป"), box, h("div", {}, h("button.soft", { type: "button", onclick: () => dlg.close() }, "ยกเลิก"), h("button.main", {}, "บันทึก"))));
  document.body.append(dlg); dlg.showModal(); box.focus();
}
const savePreset = () => nameIt("ชื่อชุด เช่น ลง Reels", async (name) => { const { vid, aid, tags: _t, section, ...rest } = spec, r = await run("settings", { presets: [...(S.settings.presets || []).filter((p) => p.name !== name), { name, spec: rest }].slice(-6) }); if (r.error) return false; S.settings = r; drawMake(); toast(`บันทึกชุด “${name}” แล้ว`); return true; });

/* ---- the music helper: tempo, key, the notes that fit, and a copy in another key or speed */
const NOTE = ["C", "C♯", "D", "D♯", "E", "F", "F♯", "G", "G♯", "A", "A♯", "B"], MAJ = ["C", "D♭", "D", "E♭", "E", "F", "F♯", "G", "A♭", "A", "B♭", "B"], MIN = ["C", "C♯", "D", "E♭", "E", "F", "F♯", "G", "G♯", "A", "B♭", "B"];
const keyOf = (s) => { const m = /^([A-G])([#b♯♭]?)(m?)$/.exec(s || ""); return m ? [("C D EF G A B".indexOf(m[1]) + ({ "#": 1, "♯": 1, b: 11, "♭": 11 }[m[2]] || 0)) % 12, !!m[3]] : null; };
const keyText = ([pc, minor]) => (minor ? MIN : MAJ)[((pc % 12) + 12) % 12] + (minor ? "m" : ""), keyWord = (k) => (k[1] ? MIN : MAJ)[k[0]] + (k[1] ? " minor" : " major"), plainKey = (k) => keyText(k).replace("♯", "#").replace("♭", "b");
const scaleOf = ([pc, minor]) => (minor ? [0, 2, 3, 5, 7, 8, 10] : [0, 2, 4, 5, 7, 9, 11]).map((n) => (pc + n) % 12);
/** The seven chords built on the scale: [root, quality]. */
const chordsOf = (k) => scaleOf(k).map((n, i) => [n, (k[1] ? ["m", "°", "", "m", "m", "", ""] : ["", "m", "m", "", "", "m", "°"])[i]]).filter((c) => c[1] !== "°");
const canChange = () => spec.format !== "orig" && !spec.split, canAlign = () => ["wav", "aiff", "flac", "alac", "mp3"].includes(spec.format) && !spec.split;
const songOpen = (d) => kindOf(spec.format) === "audio" && (song.on ?? !!d.beat), songOnMany = () => song.many === undefined ? null : { on: song.many };
const songBase = (d) => ({ bpm: song.bpm ?? d.song?.bpm ?? d.told?.bpm ?? null, key: keyOf(song.key ?? d.song?.key ?? d.told?.key) });
const songSpeed = (d) => { const { bpm } = songBase(d); return songOpen(d) && canChange() && bpm && song.to ? Math.min(2, Math.max(0.5, song.to / bpm)) : 1; };
async function findSong(d) {
  if (d.song || d.finding) return; d.finding = true; const r = await api("song", { url: d.url }); d.finding = false; d.song = r.error || r.none ? { none: true } : r;
  if (single() !== d) return; if ($("song")) drawSong(); const old = document.querySelector(".what"); if (old) old.replaceWith(heading(d)); drawWill();
}
const wantSong = () => { song.on = true; if (kindOf(spec.format) !== "audio") choose(perKind.audio); else drawStage(); };
function songNote(d) {
  if (!d.hasAudio || songOpen(d)) return null; const b = songBase(d), t = [b.bpm && b.bpm + " BPM", b.key && keyText(b.key)].filter(Boolean).join(" · ");
  return d.beat ? h("button.link", { title: "เปิดตัวช่วยทำเพลง", onclick: wantSong }, t || "ช่วยทำเพลง") : kindOf(spec.format) === "audio" && h("button.link", { onclick: wantSong }, "หา BPM และคีย์");
}
function songSpec(d) {
  if (!songOpen(d)) return song.on === false ? { on: false } : null;
  const b = songBase(d), f = d.song && !d.song.none ? d.song : null, half = f && b.bpm && f.bpm ? b.bpm / f.bpm : 1, steady = !!f?.steady && [0.5, 1, 2].includes(half);
  return { on: true, name: song.name !== false, shift: canChange() ? song.shift || 0 : 0, speed: songSpeed(d), align: canAlign() && !!song.align && !looped(d), loop: looped(d) ? song.loop : undefined, marks: song.marks ? marksWant(d) || undefined : undefined,
    know: b.bpm || b.key ? { bpm: b.bpm, key: b.key ? plainKey(b.key) : null, steady, first: f?.first || 0, start: f?.start || 0 } : undefined };
}
/* sound: a soft tone for the notes and chords, a tick for the tempo */
let ears = null, beatId = 0;
const hear = () => { ears ??= new (window.AudioContext || window.webkitAudioContext)(); if (ears.state === "suspended") ears.resume(); return ears; };
function ring(midis, at = 0, len = 1.1, vol = 0.16, type = "triangle") {
  const a = hear(), t = a.currentTime + at; for (const m of midis) { const o = a.createOscillator(), g = a.createGain(); o.type = type; o.frequency.value = 440 * 2 ** ((m - 69) / 12); g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(vol / Math.sqrt(midis.length), t + 0.008); g.gain.exponentialRampToValueAtTime(0.0008, t + len); o.connect(g).connect(a.destination); o.start(t); o.stop(t + len + 0.02); }
}
function hush() { if (!beatId) return; clearInterval(beatId); beatId = 0; $("tick")?.setAttribute("aria-pressed", "false"); }
function tickTock() {
  if (beatId) return hush(); const a = hear(); let next = a.currentTime + 0.08, n = 0;
  const run = () => { const d = single(), b = d && songBase(d).bpm; if (!b) return hush(); const bpm = b * songSpeed(d); while (next < a.currentTime + 0.25) { ring([n % 4 ? 84 : 91], next - a.currentTime, 0.05, 0.3, "square"); const led = $("tick"), wait = (next - a.currentTime) * 1000; if (led) setTimeout(() => play(led, [{ transform: "scale(1.07)" }, { transform: "none" }], { duration: 160 }), wait); next += 60 / bpm; n++; } };
  run(); beatId = setInterval(run, 60); $("tick")?.setAttribute("aria-pressed", "true");
}
const PIANO = [0, 2, 4, 5, 7, 9, 11], BLACK = [[1, 0.9], [3, 2.1], [6, 3.88], [8, 5], [10, 6.12]]  /* where a real piano has them */;
function drawSong() {
  const el = $("song"), d = single(); if (!el || !d) return; const f = d.song, b = songBase(d), wait = !f && d.finding, change = canChange(), shift = change ? song.shift || 0 : 0;
  const set = (patch) => { Object.assign(song, patch); drawSong(); drawWill(); }, k = b.key && [(b.key[0] + shift + 24) % 12, b.key[1]], notes = k ? scaleOf(k) : [], speed = songSpeed(d), out = b.bpm && Math.round(b.bpm * speed * 10) / 10;
  const from = (mine, told) => mine ? "แก้เอง" : told ? "ช่องเขียนไว้" : "";
  const alt = f?.heard && b.key && !song.key ? [f.heard.key, f.heard.next].map(keyOf).find((x) => x && plainKey(x) !== plainKey(b.key)) : null;
  const facts = h("div.big", { "aria-live": "polite", "aria-busy": String(wait) },
    h("div", { "data-k": "bpm" }, h("label", { for: "bpm" }, "BPM", h("small", {}, from(song.bpm, d.told?.bpm))), h("input", { id: "bpm", inputmode: "decimal", autocomplete: "off", placeholder: wait ? "กำลังฟัง" : "ไม่รู้", value: b.bpm ? String(b.bpm) : "", onkeydown: (e) => { if (e.key === "Enter") e.target.blur(); }, onchange: (e) => { const v = Number(e.target.value.replace(",", ".")); set({ bpm: v >= 30 && v <= 300 ? Math.round(v * 10) / 10 : undefined, to: undefined }); } }),
      h("div.mini", {}, h("button.soft", { disabled: !b.bpm || b.bpm < 60, title: "นับช้าลงครึ่งหนึ่ง", "aria-label": "ครึ่งหนึ่ง", onclick: () => set({ bpm: b.bpm / 2, to: undefined }) }, "½"), h("button.soft", { disabled: !b.bpm || b.bpm > 150, title: "นับเร็วขึ้นสองเท่า", "aria-label": "สองเท่า", onclick: () => set({ bpm: b.bpm * 2, to: undefined }) }, "×2"), h("button.soft", { id: "tick", disabled: !b.bpm, "aria-pressed": String(!!beatId), title: "เปิดเสียงเคาะตาม BPM นี้", onclick: tickTock }, "เคาะจังหวะ"))),
    h("div", { "data-k": "key" }, h("label", { for: "keySel" }, "คีย์", h("small", {}, from(song.key, d.told?.key) || (f && !f.none && b.key && !f.sure ? "ไม่ค่อยแน่ใจ" : ""))), h("select", { id: "keySel", onchange: (e) => set({ key: e.target.value || undefined, shift: 0 }) }, h("option", { value: "", hidden: true, selected: !b.key }, wait ? "กำลังฟัง" : "เลือก"), [true, false].map((m) => h("optgroup", { label: m ? "Minor" : "Major" }, NOTE.map((_, i) => h("option", { value: plainKey([i, m]), selected: !!b.key && b.key[0] === i && b.key[1] === m }, (m ? MIN : MAJ)[i] + (m ? " minor" : " major")))))),
      h("div.mini", {}, alt ? h("button.soft", { title: "อีกคีย์ที่เป็นไปได้", onclick: () => set({ key: plainKey(alt), shift: 0 }) }, "หรือ " + keyWord(alt)) : null)));
  const press = (n) => (e) => { e.preventDefault(); ring([n]); };
  const pianoKey = (n, cls, style) => h("button." + cls + (notes.includes(mod12(n)) ? ".in" : "") + (k && mod12(n) === k[0] ? ".root" : ""), { "data-k": "n" + n, style, tabindex: "-1", "aria-label": NOTE[mod12(n)], onpointerdown: press(60 + n) }, notes.includes(mod12(n)) ? h("span", {}, NOTE[mod12(n)]) : "");
  const piano = h("div.piano", { role: "group", "aria-label": k ? "โน้ตที่ร้องได้ในคีย์ " + keyWord(k) : "เปียโน" }, h("div.keybed", {}, [-12, 0, 12, 24].map((o) => h("div.oct", { "data-k": "o" + o }, PIANO.map((n, i) => pianoKey(n + o, "w", { left: (i / 7) * 100 + "%", "--x": (i / 6) * 100 + "%" })), BLACK.map(([n, at]) => pianoKey(n + o, "b", { left: (at / 7) * 100 - 4.5 + "%", "--x": (((at / 7) * 100 - 4.5) / 91) * 100 + "%" }))))));
  const g = songGrid(d), mine = g?.used.length ? g.used.slice(0, 8).map(([n, q]) => [mod12(n + shift), q]) : k && chordsOf(k);
  const chords = h("div.chords", { role: "group", "aria-label": g?.used.length ? "คอร์ดในเพลงนี้" : "คอร์ดที่เข้ากับคีย์นี้" }, mine ? [h("span.dim", {}, g?.used.length ? "คอร์ดในเพลง" : "คอร์ดที่เข้ากัน"), mine.map(([n, q]) => h("button.soft", { "data-k": "c" + n + q, title: "ฟังคอร์ด", onclick: () => ringChord([n, q]) }, noteOf(k, n) + q))] : h("span.dim", {}, wait ? "กำลังฟังเพลงเพื่อหาคีย์และ BPM" : "เลือกคีย์เพื่อดูโน้ตและคอร์ดที่เข้ากัน"));
  const step = (name, text, sub, less, more, lo, hi) => h("div.step", {}, h("b", {}, name), h("div", {}, h("button.soft", { "aria-label": name + " ลด", disabled: lo, onclick: less }, "−"), h("span", { "aria-live": "polite" }, text, h("small", {}, sub)), h("button.soft", { "aria-label": name + " เพิ่ม", disabled: hi, onclick: more }, "+")));
  const to = (v) => set({ to: Math.abs(v - b.bpm) < 0.05 ? undefined : v });
  swap(el, facts, autoTune(d), piano, chords,
    change && h("div.steps", {}, step("เปลี่ยนคีย์", shift ? (shift > 0 ? "+" : "−") + Math.abs(shift) + (k ? " " + keyText(k) : "") : "เดิม", "", () => set({ shift: shift - 1 }), () => set({ shift: shift + 1 }), shift <= -12, shift >= 12),
      step("ความเร็ว", speed === 1 ? "เดิม" : out + " BPM", "", () => to(Math.ceil(b.bpm * speed) - 1), () => to(Math.floor(b.bpm * speed) + 1), !b.bpm || speed <= 0.5, !b.bpm || speed >= 2)),
    h("div.keep", {}, h("label.tick", { title: "เช่น 128 BPM F#m ต่อท้ายชื่อ และฝังไว้ในไฟล์ให้โปรแกรมทำเพลงอ่าน" }, h("input", { type: "checkbox", checked: song.name !== false, onchange: () => set({ name: song.name === false }) }), "ใส่ในชื่อไฟล์"),
      canAlign() && h("label.tick", { title: f?.steady ? "ไฟล์เริ่มตรงจังหวะพอดี วางต้นโปรเจกต์แล้วลงเส้นตารางเลย" : "ใช้ได้เมื่อเพลงมีจังหวะคงที่" }, h("input", { type: "checkbox", disabled: !songSpec(d)?.know?.steady || looped(d), checked: !!song.align && !looped(d) && !!songSpec(d)?.know?.steady, onchange: () => set({ align: !song.align }) }), "เริ่มไฟล์ตรงจังหวะ"),
      g && h("label.tick", { title: "ได้ไฟล์ที่เปิดใน Premiere หรือ DaVinci แล้วมีมาร์กเกอร์ตรงทุกจังหวะ" }, h("input", { type: "checkbox", checked: !!song.marks, onchange: () => { set({ marks: !song.marks }); document.querySelector(".marks")?.scrollIntoView({ block: "end", behavior: calm.matches ? "auto" : "smooth" }); } }), "มาร์กเกอร์ตามจังหวะ")), g && song.marks && marksBox(d));
  drawLane(); laneNow = ""; laneShow(shownAt); placeTrim();
}
const NOTE_IN = (k, n) => (/♭/.test(keyText(k)) || ["F", "Dm", "Gm", "Cm", "Fm"].includes(keyText(k)) ? MAJ : NOTE)[n].replace("F♯", /♭/.test(keyText(k)) || ["Cm", "Fm"].includes(keyText(k)) ? "G♭" : "F♯");

/** What will come out, worked out before anything is downloaded: its size, what is in it, and why. */
/* ---- a song taken apart: any of its parts, each a file of its own */
const STEMS = { music: "Instrumental", voice: "Vocals", bass: "Bass", drums: "Drums", other: "Other" }, PURE = ["wav", "aiff", "flac", "alac", "orig"];
const stemsIn = (stem) => { const said = (stem || "").replace("both", "music+voice").split("+"); return Object.keys(STEMS).filter((k) => said.includes(k)); };
const stemOf = (sp) => (kindOf(sp.format) === "audio" && !S.separator?.no && !(here === "conv" && joins()) ? stemsIn(sp.stem) : []);
/** What this computer would do for these parts: the music is what the voice leaves, the other instruments what all three leave. */
const stemPlan = (sp) => { const k = stemsIn(sp.stem), need = ["voice", "bass", "drums"].filter((x) => k.includes(x) || k.includes("other") || (x === "voice" && k.includes("music"))); return S.separator?.plans?.[(sp.best && !S.separator.best ? "best:" : "") + need.join("+")] || {}; };
const SOUND = { music: ["music", 1, "ดนตรีทั้งหมดรวมเบสกับกลอง ไม่มีเสียงร้อง"], voice: ["mic", 3, "เสียงร้องอย่างเดียว"], bass: ["bass", 2, "เบสอย่างเดียว"], drums: ["drum", 4, "กลองอย่างเดียว"], other: ["keys", 5, "เครื่องดนตรีที่เหลือ เช่น คีย์บอร์ด กีตาร์ ซินธ์ ไม่มีร้อง เบส กลอง"] };
const KIT = "voice+bass+drums+other";  // laid together they are the song again
let stemWas = "music+voice", kitWas = { stem: stemWas };  // what was chosen the last time the separator was on
/** The sound of each part as a line that runs on for ever: two equal halves, slid along by half. Strands of React Bits is the idea; drawn once here, so nothing is worked out while it moves. */
const strand = (() => {
  const wave = { bass: (u) => 0.85 * Math.sin(4 * Math.PI * u), music: (u) => 0.5 * Math.sin(6 * Math.PI * u + 1) + 0.32 * Math.sin(14 * Math.PI * u), voice: (u) => Math.sin(26 * Math.PI * u) * (0.12 + 0.78 * Math.sin(2 * Math.PI * u) ** 2), drums: (u) => { const t = (u * 6) % 1; return 1.15 * Math.exp(-5.5 * t) * Math.sin(9 * Math.PI * t) * (Math.floor(u * 6) % 2 ? 0.6 : 1); }, other: (u) => 0.46 * Math.sin(10 * Math.PI * u + 2) + 0.36 * Math.sin(22 * Math.PI * u) * Math.cos(2 * Math.PI * u) }, made = {};
  return (k) => { if (!made[k]) { let d = ""; for (let i = 0; i <= 480; i++) d += (i ? "L" : "M") + (i * 1.25).toFixed(1) + " " + (24 - 19 * wave[k]((i % 240) / 240)).toFixed(1); made[k] = `<svg viewBox="0 0 600 48" preserveAspectRatio="none" fill="none" stroke="currentColor" stroke-linejoin="round"><path d="${d}" stroke-width="7" opacity=".16"/><path d="${d}" stroke-width="1.800"/></svg>`; } const i = document.createElement("i"); i.dataset.k = k; i.innerHTML = made[k]; return i; };
})();
const strands = (shown, all) => h("div.strands", { "aria-hidden": "true" }, Object.keys(STEMS).filter((k) => all || shown.includes(k)).map((k) => { const s = strand(k); s.className = shown.includes(k) ? "s on" : "s"; s.style.setProperty("--c", `var(--c${SOUND[k][1]})`); return s; }));
/** The whole song, or the song in its parts. */
const apart = (set) => {
  if (S.separator?.no) return false;
  const on = stemsIn(spec.stem), open = on.length > 0, shown = open ? on : stemsIn(stemWas), why = S.separator?.best, verb = here === "conv" ? "แปลงปกติ" : "โหลดปกติ";
  const flip = (k) => { const next = Object.keys(STEMS).filter((x) => on.includes(x) !== (x === k)); next.length ? set({ stem: next.join("+") }) : toast("เลือกไว้อย่างน้อยหนึ่งเสียง"); }, colour = (k) => ({ "--c": `var(--c${SOUND[k][1]})` });
  const way = (split, n, name, more) => h("button", { "data-k": split ? "split" : "whole", "aria-pressed": String(split === open), "aria-expanded": split && String(open), onclick: () => { if (split === open) return; if (open) stemWas = spec.stem; set({ stem: split ? stemWas : undefined }); } }, icon(n), h("b", {}, name), h("span", {}, more));
  return h("div.apart" + (open ? ".on" : ""), { "data-k": "stem" }, h("div.ways", { role: "group", "aria-label": "โหลดทั้งเพลงหรือแยกเสียง" }, way(false, "song", verb, "ครบทั้งเพลง"), way(true, "split", "แยกเสียง", "เลือกเฉพาะเสียง")),
    h("div.fold", {}, h("div.in", {}, h("div.split", {}, h("div.halo"), strands(shown, true),
      h("div.parts", { id: "stem", role: "group", "aria-label": "เสียงที่ต้องการ เลือกได้หลายอย่าง" }, Object.entries(STEMS).map(([k, name]) => h("button", { "data-k": "s-" + k, "aria-pressed": String(shown.includes(k)), title: SOUND[k][2], style: colour(k), onclick: () => flip(k) }, icon(SOUND[k][0]), name)),
        h("button.kit", { "data-k": "kit", "aria-pressed": String(shown.join("+") === KIT), title: "Vocals, Bass, Drums, Other ไฟล์ละชิ้น วางซ้อนกันแล้วได้เพลงเดิม", onclick: () => { const full = on.join("+") === KIT, far = S.separator.plans?.["best:voice+bass+drums"]; if (!full) kitWas = { stem: spec.stem, best: spec.best }; set(full ? kitWas : { stem: KIT, best: spec.best || (!why && far && !far.need) || undefined }); } }, icon("split"), h("b", {}, "Stem ครบทุกชิ้น"), h("span", {}, "4 ไฟล์"))),
      seg("best", [["", "คุณภาพปกติ"], ["1", "คุณภาพสูงสุด"]], spec.best && !why ? "1" : "", (v) => v && why ? toast(`คุณภาพสูงสุด${why}`) : set({ best: v ? true : undefined }), "คุณภาพการแยก"), (why || (!spec.best && shown.some((k) => k !== "music" && k !== "voice"))) && h("p.dim.why", {}, `คุณภาพสูงสุด${why || "แยกเบสกับกลองได้คมกว่า"}`)))));
};
/** Border Glow of React Bits: the edge of the card lights up where the pointer is near it. */
let glowing = null;
addEventListener("pointermove", (e) => {
  const el = e.target.closest?.(".split")?.firstChild; if (glowing && glowing !== el) glowing.style.setProperty("--near", 0);
  glowing = el; if (!el || calm.matches) return;
  const r = el.getBoundingClientRect(), x = e.clientX - r.left - r.width / 2, y = e.clientY - r.top - r.height / 2;  // on the light alone, so nothing else in the card is worked out again
  el.style.setProperty("--turn", (Math.atan2(y, x) * 180 / Math.PI + 90).toFixed(1) + "deg"); el.style.setProperty("--near", Math.max(0, (Math.max(Math.abs(x / r.width), Math.abs(y / r.height)) * 2 - .35) / .6).toFixed(2));
}, { passive: true });
/** What a separated sound weighs: always made anew. */
const stemSize = (sp, len) => len * ({ wav: 6 * 48000, aiff: 6 * 48000, flac: 3.6 * 48000, alac: 3.7 * 48000, orig: 8 * 48000 }[sp.format] ?? (sp.abit || (sp.format === "opus" ? 192 : sp.format === "ogg" ? 256 : 320)) * 125) * stemsIn(sp.stem).length * (sp.depth && ["wav", "aiff", "flac", "alac"].includes(sp.format) ? sp.depth / 24 : 1) * (sp.rate ? sp.rate / 48000 : 1);
const stemName = (stem) => { const k = stemsIn(stem).map((x) => STEMS[x]); return k.length > 2 ? `เสียงแยก ${k.length} ไฟล์` : k.join(" + "); };
/** The line under the size: how long it takes here, or what comes with the first one. */
function stemNote(sp, seconds, set) {
  const p = stemPlan(sp), m = Math.round(seconds * p.pace / 60), cpu = p.way === "cpu";
  if (p.need) return [`${S.separator.drive}ว่าง ${bytes(S.separator.free) || "0 MB"} แต่ตัวแยกเสียงต้องใช้ ${bytes(p.need)} `.replace(/(\d) /g, "$1\u00a0"), h("button.link", { onclick: moveStems }, "ย้ายไดรฟ์")];
  const first = p.size > 0 && (p.less ? `${S.separator.drive}เหลือน้อย จะใช้ตัวแยกเสียงขนาดเล็กลง ` : "") + `ครั้งแรกโหลดตัวแยกเสียงเพิ่ม ${bytes(p.size)}` + (cpu ? " เครื่องนี้แยกด้วยซีพียู อาจต้องรอนาน" : ""), long = p.ready && seconds > 0 && (m < 1 ? "แยกเสียงไม่ถึงนาที" : m < 60 ? `แยกเสียงราว ${m} นาที` : `แยกเสียงราว ${Math.round(m / 6) / 10} ชั่วโมง`);
  return [first || long || "แยกเสียงจากต้นฉบับ", !PURE.includes(sp.format) && " ", !PURE.includes(sp.format) && h("button.link", { onclick: () => set({ format: "wav", abit: undefined }) }, "เอาไปทำเพลงต่อ ใช้ WAV")];
}
/** The big files go to a drive with space; what waited for it goes on by itself. */
async function moveStems() {
  toast("เลือกไดรฟ์หรือโฟลเดอร์ที่มีที่ว่าง"); const r = await run("separator", { move: true }); if (r.error || r.kept) return;
  if (r.native === false) return toast("ย้ายได้จากหน้าต่างโปรแกรมเท่านั้น");
  haveStems(r); toast(r.place ? "ย้ายตัวแยกเสียงแล้ว" : "ตัวแยกเสียงอยู่กับโปรแกรมแล้ว");
}
function haveStems(s) { S.separator = s; if (stemOf(spec).length) { drawMake(); drawWill(); } if ($("settings").open) drawSettings(); }
addEventListener("focus", async () => { if (Object.values(S?.separator?.plans || {}).some((p) => p.need || p.less)) { const s = await api("separator"); if (!s.error) haveStems(s); } });  // somebody may have made space meanwhile
/** The separator's line in the settings. */
function stemState() {
  const s = S.separator || {}, say = (p) => (p ? (p.need ? `ต้องมีที่ว่าง ${bytes(p.need)} ตอนนี้${s.drive}ว่าง ${bytes(s.free) || "0 MB"}` : p.ready ? `พร้อมใช้ ทำงานด้วย${{ card: "การ์ดจอ", mlx: "ชิป Apple" }[p.way] || "ซีพียู"}` : p.size ? `โหลดเองครั้งแรกที่ใช้ ${bytes(p.size)}` : "โหลดไว้แล้ว") : "");
  return [`คุณภาพปกติ ${say(s.plans?.voice)}`, h("br"), `คุณภาพสูงสุด ${s.best || say(s.plans?.["best:voice"])}`, s.place && h("br"), s.place && `อยู่ที่ ${s.place}`];
}

function plan(sp, d = single(), cut = trim) {
  const kind = kindOf(sp.format); let line = "", note = "", quick = false, size = 0, bad = false;
  if (kind === "extra") { line = { srt: "ไฟล์ซับพร้อมเวลา", txt: "ข้อความล้วน", jpg: "ภาพปกขนาดใหญ่ที่สุด" }[sp.format]; if (sp.format !== "jpg") note = (sp.subs || []).length ? "" : "ไม่เลือกภาษา จะใช้ไทยและอังกฤษ"; }
  else if (!d) { line = kind === "video" ? (sp.quality ? `ไม่เกิน ${qName(sp.quality)}` : "ชัดที่สุดของแต่ละคลิป") : "เสียงที่ดีที่สุดของแต่ละคลิป"; note = kind === "video" && ["mp4", "mov"].includes(sp.format) && !sp.vcodec && (!sp.quality || sp.quality > 1080) ? "คลิปที่เกิน 1080p มักต้องแปลงเป็น H.264 ใช้เวลาเพิ่ม" : ""; }
  else {
    const len = (cut ? cut[1] - cut[0] : d.duration) / (kind === "audio" && d === single() ? songSpeed(d) : 1), part = d.duration ? len / d.duration : 1, a = d.audio || { codec: "", size: 0 };
    if (kind === "audio") {
      const depth = sp.depth || 24, rate = sp.rate || 48000, pcm = (len * rate * Math.min(2, a.ch || 2) * depth) / 8;
      size = { wav: pcm, aiff: pcm, flac: pcm * 0.6, alac: pcm * 0.62, mp3: (len * (sp.abit || 320)) * 125, m4a: a.codec === "aac" && !sp.abit ? a.size * part : len * (sp.abit || 320) * 125 }[sp.format] ?? a.size * part;
      const bits = depth === 32 && sp.format === "wav" ? "32-bit float" : depth + "-bit", khz = sp.rate ? sp.rate / 1000 + " kHz" : "";
      line = { wav: `PCM ${bits}`, aiff: `PCM ${bits}`, flac: `FLAC ${bits}`, alac: `ALAC ${bits}`, mp3: `MP3 ${sp.abit || 320}k`, m4a: a.codec === "aac" && !sp.abit ? "AAC ต้นฉบับ" : `AAC ${sp.abit || 320}k`, opus: a.codec === "opus" && !sp.abit ? "Opus ต้นฉบับ" : "Opus", ogg: "Vorbis", orig: `${cname(a.codec)} ต้นฉบับ ไม่แปลง` }[sp.format] + (["wav", "aiff", "flac", "alac"].includes(sp.format) && khz ? " " + khz : "");
      if (["wav", "aiff", "flac", "alac"].includes(sp.format)) note = a.lossless ? "ต้นฉบับเป็น Lossless" : `จากต้นฉบับ ${cname(a.codec)}${a.abr ? " " + a.abr + "k" : ""} ซึ่งดีที่สุดของคลิปนี้`;
    } else {
      const v = sp.vid && d.streams.find((s) => s.id === sp.vid), q = d.qualities.find((x) => !sp.quality || x.q <= sp.quality) || d.qualities[d.qualities.length - 1];
      if (!q) { line = "คลิปนี้มีแต่เสียง"; note = "เลือก “เสียง” แทน"; bad = true; }
      else {
        const f = sp.format, mode = f === "prores" ? "prores" : f === "webm" ? "copy" : sp.vcodec || (f === "mkv" ? "copy" : "h264");
        const has = v ? [v.vc] : q.codecs, w = v ? v.w : q.w, hh = v ? v.h : q.h, tooFast = sp.fps && q.fps > sp.fps + 1;
        const copy = !["prores"].includes(mode) && !(trim && ["h264", "hevc"].includes(mode)) && !sp.vbit && (["copy", "vp9", "av1"].includes(mode) || (has.includes(mode) && !tooFast));
        const src = mode === "copy" || (["vp9", "av1"].includes(mode) && !has.includes(mode)) ? (v ? v.vc : q.codec) : mode;
        const px = (w || 1920) * (hh || 1080), fps = Math.min(q.fps || 30, sp.fps || 999);
        const aSize = f === "mov" || f === "prores" ? len * 288000 : a.size * part;
        size = mode === "prores" ? (px * fps * 3.5 / 8) * len + aSize : copy ? (mode === "h264" ? q.sizeH264 : v ? v.size + a.size : q.size) * part : (sp.vbit ? sp.vbit * 125000 : (px / 1e6) * (mode === "hevc" ? 4 : 8) * 125000 * Math.max(1, fps / 40)) * len + aSize;
        line = `${mode === "prores" ? "ProRes 422 HQ" : cname(src)} ${w}×${hh}`;
        note = mode === "prores" ? "แปลงเป็น ProRes สำหรับตัดต่อ" : copy ? (trim ? "ตัดโดยไม่แปลงภาพ จุดเริ่มอาจเร็วขึ้นไม่เกิน 5 วินาที" : "รวมไฟล์แบบ lossless ภาพไม่ถูกแปลง") : trim ? "แปลงใหม่คุณภาพสูง เพื่อตัดตรงเฟรม" : `ต้องแปลงเป็น ${cname(mode)}${has.includes(mode) ? "" : ` เพราะ ${qName(q.q)} มีแค่ ${has.map(cname).join("/")}`} ใช้เวลาเพิ่ม`;
        if (!copy && !trim && f === "mp4" && !sp.vcodec && !sp.vbit && !sp.fps) quick = true;
      }
    }
    if (sp.split && d.chapters.length > 1 && !trim) note = `แยกเป็น ${d.chapters.length} ไฟล์ตามตอน`;
  }
  if (stemOf(sp).length && d) { size = stemSize(sp, (cut ? cut[1] - cut[0] : d.duration) / (d === single() ? songSpeed(d) : 1)); line = ({ orig: "WAV 32-bit float", m4a: `AAC ${sp.abit || 320}k`, opus: `Opus ${sp.abit || 192}k` }[sp.format] || line) + (stemOf(sp).length > 1 ? ` ${stemOf(sp).length} ไฟล์` : ""); }
  if (kind === "audio" && d && songOpen(d) && canChange()) { const s = songSpec(d), t = [s.shift && "เปลี่ยนคีย์", s.speed !== 1 && "เปลี่ยนความเร็ว"].filter(Boolean).join("และ"); if (t) note = t + "จากต้นฉบับ"; if (looped(d) && cut === trim) note = `ลูป ${song.loop} ห้อง เล่นวนต่อกันสนิท` + (song.name !== false ? " มี BPM และคีย์ในชื่อไฟล์" : ""); }
  return { size, line, note, quick, bad };
}
function drawWill() {
  const tool = $("cutter"); if (tool && tool.hidden === !!canShot(single())) tool.replaceWith(shotsButton(single()));
  const will = $("will"), btn = $("goBtn"); if (!will) return; btn.parentElement.classList.toggle("apart", stemOf(spec).length > 0);
  if (here === "conv") return drawIntoWill(will, btn);
  const n = picked().length, loading = tray.some((t) => t.loading); btn.disabled = !n || loading;
  btn.replaceChildren(loading ? "กำลังอ่านลิงก์" : stemOf(spec).length && !(tray.length > 1) ? `ดาวน์โหลด ${stemName(spec.stem)}`.replace("ด เ", "ดเ") : `ดาวน์โหลด ${label(spec.format)}` + (tray.length > 1 ? ` ${n} ไฟล์` : ""));
  if (loading && !single() && tray.length === 1) return will.replaceChildren();
  const p = plan(spec); if (p.bad) btn.disabled = true;
  if (shotsOpen(single())) { const w = shotWill(single(), p); Object.assign(p, { size: w.size, line: w.line, note: w.note || (shot.out.includes("clips") ? "โหลดต้นฉบับครั้งเดียว แล้วตัดทุกช็อตให้ตรงเฟรม" : ""), quick: false }); btn.disabled ||= !w.ready || !shot.out.length; btn.replaceChildren(w.n ? `ดาวน์โหลด ${w.n} ช็อต` : "ดาวน์โหลดทุกช็อต"); }
  const now = $("make").querySelector(".formats [aria-pressed=true] small"); if (now) now.textContent = bytes(p.size);
  const had = will.querySelector(".size"), size = had || h("span.size", { role: "img" }); roll(size, p.size > 0 ? bytes(p.size) : ""); will.replaceChildren(h("div", {}, h("b.cut1", {}, p.line), size), h("p", {}, stemOf(spec).length ? stemNote(spec, picked().reduce((n, t) => n + (t.data ? (single() && trim ? trim[1] - trim[0] : t.data.duration) || 0 : 0), 0), setSpec) : p.note, p.quick ? " " : "", p.quick && h("button.link", { onclick: () => setSpec({ vcodec: "copy" }) }, "ไม่แปลง เร็วกว่า")));
}

async function undo() { const r = await run("undo"); if (r.count) toast(r.count > 1 ? `คืน ${r.count} รายการแล้ว` : "คืนรายการแล้ว"); }
let sending = false;
async function startDownload() {
  const rows = picked(), d = single(); if (!rows.length) return;
  const s = { ...spec }; if (!d) { delete s.vid; delete s.aid; }
  const cutUp = d && shotsOpen(d); if (d && trim && !cutUp) s.section = trim; if (cutUp) { s.shots = shotSpec(d); if (!s.shots) return; }
  if (kindOf(s.format) === "audio") { const g = d ? songSpec(d) : songOnMany(); if (g) s.song = g; }
  if (d && tags.edited) s.tags = { title: tags.title, artist: tags.artist, album: tags.album };
  const items = rows.map((t) => ({ url: t.data?.url || t.url, title: t.data?.title, channel: t.data?.channel, thumb: t.data?.thumb, duration: t.data?.duration, index: t.index, folder: t.folder, apple: t.data?.apple }));
  if (sending) return; sending = true;  // a double click is one download
  const r = await run("add", { items, spec: s }); sending = false; if (r.error) return;
  if (S.settings.instant || tray.length > 1) { nav = "all"; page = "list"; clearTray(); }
  const b = $("goBtn"); if (b && tray.length) { b.replaceChildren("เริ่มโหลดแล้ว"); setTimeout(drawWill, 1400); setTimeout(fly, 60); }
  $("list").scrollTo({ top: 0, behavior: calm.matches ? "auto" : "smooth" });
}

/** The cover travels from the clip to its place among the files, so it is plain where the download went. */
function fly() {
  const a = $("screen")?.querySelector("img"), to = cards.get(S.jobs.at(-1)?.id)?.el.querySelector(".thumb"); if (!a || !to || calm.matches) return;
  const f = a.getBoundingClientRect(), t = to.getBoundingClientRect(), g = h("img.fly", { src: a.currentSrc || a.src, alt: "", referrerpolicy: "no-referrer" }); if (!t.width) return;
  Object.assign(g.style, { left: t.left + "px", top: t.top + "px", width: t.width + "px", height: t.height + "px" }); document.body.append(g);
  const k = f.width / t.width, m = `translate(${f.left - t.left}px, ${f.top - t.top}px) scale(${k}, ${f.height / t.height})`;
  g.animate([{ transform: m, opacity: 0.95 }, { transform: "none", opacity: 1 }], { duration: 640, easing: "cubic-bezier(.65,0,.2,1)" }).onfinish = () => { g.remove(); play(to, [{ transform: "scale(1.12)" }, { transform: "none" }], { duration: 360 }); };
}
/* ------------------------------------------------------------ files on this computer, and what to turn them into */
const asked = () => prompt("พิมพ์ที่อยู่ไฟล์หรือโฟลเดอร์");
async function pickFiles(folder) {
  let r = await run("pick", { what: folder ? "media-folder" : "files" }); if (r.error) return;
  if (r.native === false) { const p = asked(); if (!p) return; r = await run("local", { paths: [p] }); if (r.error) return; } else if (!r.files.length) return;
  addFiles(r.files);
}
async function fromJob(j, made) { const r = await run("local", { job: j.id, made: !!made }); if (!r.error) { turn("conv"); clearTray(true); addFiles(r.files); } }
/** What was set for one file (its cut, its place in the frame, its tags) stays with that file. */
const keep = () => { const t = inHand(); if (t) Object.assign(t, { trim, tags, song, shot }); };
const lay = (t) => { trim = t?.trim || null; cued = null; song = t?.song || {}; shot = t?.shot || freshShot(); tags = t?.tags || (t?.data ? { title: t.data.track || "", artist: t.data.artist || "", album: t.data.album || "" } : {}); playing = false; now = null; hush(); };
function hold(t) { keep(); held = tray.length > 1 ? t : null; lay(inHand()); show(); }
function addFiles(files) {
  reading = 0; turn("conv"); const good = files.filter((f) => !f.error && !tray.some((t) => t.url === f.url)), bad = files.filter((f) => f.error);
  keep(); tray = [...tray, ...good.map((d) => ({ url: d.url, on: true, data: d }))]; held = null; lay(inHand());
  if (good.length) { const can = kindsHere(), kind = kindOf(spec.format); if (!can.includes(kind)) { const f = perKind[can[0]]; spec = { format: f }; } if (spec.format === "gif" && tray.every((t) => t.data.kind === "image")) spec.format = "jpg"; }
  show(); if (bad.length) toast(bad.length === 1 ? `${bad[0].name}: ${bad[0].error.msg}` : `อ่านไม่ได้ ${bad.length} ไฟล์ เช่น ${bad[0].name}`); else if (!files.length) toast("ไม่พบไฟล์วิดีโอ เสียง หรือภาพในที่ที่เลือก");
}
const kindsHere = () => { const d = tray.map((t) => t.data); return [d.some((x) => x.kind === "video") && "video", d.some((x) => x.hasAudio) && "audio", d.some((x) => x.kind !== "audio" || x.thumb) && "still"].filter(Boolean); };
/** Whether this file has what the chosen form needs. */
const suits = (d, f = spec.format) => ({ video: d.kind === "video", audio: d.hasAudio, still: (d.kind !== "audio" || !!d.thumb) && (f !== "gif" || d.kind === "video") })[kindOf(f)];
const able = () => picked().filter((t) => suits(t.data));
const joins = () => !!spec.join && able().length > 1 && kindOf(spec.format) !== "still";

function drawPicker() {
  if (here !== "conv") return; const n = tray.length;
  swap($("picker"), icon("folder"), h("span.cut1", { "data-k": "say" }, reading ? "กำลังอ่านไฟล์" : n > 1 ? `${n} ไฟล์` : n ? tray[0].data.name : "ลากไฟล์มาวางตรงไหนก็ได้"),
    n > 0 && h("button.icon", { "data-k": "x", "aria-label": "เอาไฟล์ออกทั้งหมด", title: "เอาไฟล์ออกทั้งหมด", onclick: () => { clearTray(); } }, icon("x")), h("button.main", { "data-k": "add", title: S.platform === "mac" ? "⌘ O" : "Ctrl + O", onclick: () => pickFiles() }, n ? "เพิ่มไฟล์" : "เลือกไฟล์"));
}
function drawDrop(el) {
  el.replaceChildren(h("div.start", {}, h("h1", {}, "แปลงไฟล์ไหนดี"), h("div.dropbox", { role: reading ? "status" : null }, reading ? h("p.shiny", {}, reading > 1 ? `กำลังอ่าน ${reading} รายการ` : "กำลังอ่านไฟล์") : [h("p", {}, S.native ? "ลากไฟล์หรือโฟลเดอร์มาวางตรงนี้" : "เลือกไฟล์จากเครื่องนี้"),
    h("div", {}, h("button.main", { id: "pickBtn", onclick: () => pickFiles() }, "เลือกไฟล์"), h("button.soft", { onclick: () => pickFiles(true) }, "เลือกโฟลเดอร์"))]),
    h("div.sites", {}, h("span", {}, "วิดีโอ เสียง และภาพ จากกล้อง มือถือ หรือโปรแกรมตัดต่อ ไฟล์เดิมไม่ถูกแก้"))));
}
const facts = (d) => { const q = d.qualities[0], a = d.audio; return [q && (d.kind === "image" ? `${q.w}×${q.h}` : qName(q.q) + (q.fps ? ` ${q.fps}fps` : "") + (q.hdr ? " HDR" : "")), q && cname(q.codec), !q && a && cname(a.codec) + (a.lossless ? "" : a.abr ? ` ${a.abr}k` : ""), bytes(d.bytes)].filter(Boolean); };
function localHeading(d) {
  return h("header.what", {}, h("h1.cut2", { title: d.name }, d.title), h("p", {}, facts(d).join(" · "), songNote(d), tray.length > 1 && h("button.link", { onclick: () => hold(null) }, `กลับไปทั้ง ${tray.length} ไฟล์`)));
}
/** The picture as it will come out: in its new shape, and dragged to where it should be. */
function localScreen(d) {
  const q = d.qualities[0], t = inHand(), own16 = q ? q.w / q.h : d.thumb ? 1 : 16 / 9, form = kindOf(spec.format) !== "audio" && q && spec.shape ? spec.shape.split(":").map(Number) : null, fit = form ? spec.fit || "crop" : "";
  const old = playing && $("player")?.nodeName === "VIDEO" && $("player").dataset.id === d.id ? $("player") : null, stop = () => { playing = false; now = null; drawStage(); };
  const player = playing && (old || h("video", { id: "player", "data-id": d.id, src: own(`/media/${d.id}/file`), autoplay: true, playsinline: true, onplay: () => rest(false), onpause: () => rest(true), onclick: playOrPause, onended: stop, onloadedmetadata: (e) => { if (begin) e.target.currentTime = begin; },
    onerror: () => { stop(); d.noPlay = true; drawStage(); toast("ตัวอย่างเล่นไฟล์แบบนี้ไม่ได้ แต่เลื่อนดูภาพและแปลงได้ปกติ"); },
    ontimeupdate: (e) => { const first = now === null; now = e.target.currentTime; if (first) showLive(); heardAt(now); } }));
  const box = screen(form ? form[0] / form[1] : own16, fit === "blur" && h("img.behind", { src: own(d.thumb), alt: "" }), d.thumb ? still(d) : h("div.note", {}, icon("audio")), player, h("canvas", { id: "scrub" }),
    !playing && d.duration > 0 && !d.noPlay && h("button.play", { "aria-label": "เล่นตัวอย่าง", title: "เล่น (Space)", onclick: playOrPause }, icon("play")), !playing && d.duration > 0 && h("span.at.time", { id: "at" }, clock(d.duration)));
  if (fit) box.classList.add("fit-" + fit);
  const place = () => { const [x, y] = t.at || [0.5, 0.5]; box.style.setProperty("--x", x * 100 + "%"); box.style.setProperty("--y", y * 100 + "%"); }; place();
  if (fit === "crop" && Math.abs(own16 - form[0] / form[1]) > 0.01) {
    box.classList.add("movable"); box.append(h("span.hint", {}, "ลากภาพเพื่อจัดตำแหน่ง"));
    box.onpointerdown = (e) => { if (e.button || e.target.closest("button")) return; e.preventDefault(); box.setPointerCapture(e.pointerId); const r = box.getBoundingClientRect(), a = t.at || [0.5, 0.5], ar = form[0] / form[1], over = [Math.max(0, own16 / ar - 1) * r.width, Math.max(0, ar / own16 - 1) * r.height], x = e.clientX, y = e.clientY;
      box.classList.add("moving"); box.onpointermove = (m) => { t.at = [[m.clientX - x, over[0], a[0]], [m.clientY - y, over[1], a[1]]].map(([by, room, was]) => room ? Math.min(1, Math.max(0, was - by / room)) : 0.5); place(); };
      box.onpointerup = box.onpointercancel = (u) => { box.onpointermove = box.onpointerup = box.onpointercancel = null; box.classList.remove("moving"); if (playing && u.type === "pointerup" && Math.hypot(u.clientX - x, u.clientY - y) < 4) playOrPause(); }; };
  }
  return box;
}

function drawFiles(el) {
  const join = joins(), order = (i, by) => { const [t] = tray.splice(i, 1); tray.splice(i + by, 0, t); drawStage(); }, count = () => { $("many").textContent = `เลือก ${picked().length} จาก ${tray.length}`; $("allBtn").textContent = tray.every((t) => t.on) ? "ไม่เลือกเลย" : "เลือกทั้งหมด"; };
  swap(el, h("header.what", {}, h("h1.cut2", {}, `${tray.length} ไฟล์`), h("div.facts", {}, h("span", { id: "many" }), h("button.link", { id: "allBtn", onclick: () => { const all = tray.every((t) => t.on); tray.forEach((t) => (t.on = !all)); drawStage(); drawMake(); } }), h("span", {}, join ? "รวมตามลำดับนี้ จากบนลงล่าง" : "กดที่ชื่อเพื่อดูและตัดทีละไฟล์"))),
    h("div.rows.files" + (join ? ".joined" : ""), {}, tray.map((t, i) => { const d = t.data;
      return h("div.row", { "data-k": t.url }, h("input", { type: "checkbox", "aria-label": d.title, checked: t.on, onchange: (e) => { t.on = e.target.checked; count(); drawMake(); } }),
        h("button.name1", { title: "ดูและตัดไฟล์นี้", onclick: () => hold(t) }, d.thumb ? pic(d.thumb) : h("div.pic.none1", {}, icon(d.kind)), h("div", { style: { minWidth: 0 } }, h("div.cut1", {}, d.title), h("div.dim.cut1", {}, suits(d) ? [...facts(d), t.trim && `ตัด ${clock(t.trim[0])}-${clock(t.trim[1])}`].filter(Boolean).join(" · ") : `แปลงเป็น ${label(spec.format)} ไม่ได้ จะข้ามไฟล์นี้`))),
        h("span.time.dim", {}, d.duration ? clock(d.duration) : ""),
        join ? h("span.order", {}, h("button.icon", { "aria-label": "เลื่อนขึ้น", title: "เลื่อนขึ้น", disabled: !i, onclick: () => order(i, -1) }, icon("up")), h("button.icon", { "aria-label": "เลื่อนลง", title: "เลื่อนลง", disabled: i === tray.length - 1, onclick: () => order(i, 1) }, icon("low"))) : "",
        h("button.icon", { "aria-label": "เอาออก", title: "เอาออก", onclick: () => { tray.splice(i, 1); lay(inHand()); show(); } }, icon("x"))); })));
  count();
}

/* ---- the panel */
const SAME = ["format", "quality", "shape", "fit", "size", "mb", "loud", "mute", "vcodec", "acodec", "vbit", "abit", "depth", "rate", "fps", "lut", "hdr"];
const setInto = (patch) => { const was = JSON.stringify([spec.shape, spec.fit, spec.join, kindOf(spec.format), spec.format === "gif"]); setSpec(patch); if (was !== JSON.stringify([spec.shape, spec.fit, spec.join, kindOf(spec.format), spec.format === "gif"])) { keep(); drawStage(); } else if (!single()) drawStage(); else if (songOpen(single())) drawSong(); };
function chooseInto(f) { if (f === spec.format) return; setInto({ format: f, vcodec: undefined, acodec: undefined, abit: undefined, vbit: undefined, size: ["mp4", "hevc"].includes(f) || (f === "webm" && spec.size === "small") ? spec.size : undefined, fps: f === "gif" ? undefined : spec.fps, quality: f === "gif" ? undefined : spec.quality }); }
function drawInto() {
  const el = $("make"), fmt = spec.format, kind = kindOf(fmt), d = single(); el.hidden = viewNow() !== "work"; document.body.classList.toggle("solo", el.hidden); if (el.hidden) return el.replaceChildren();
  const press = (on) => String(!!on), sets = [], can = kindsHere(), rows = able(), chip = (key, name, on, fn, title) => h("button", { "data-k": key, "aria-pressed": press(on), title, onclick: fn }, name), images = tray.every((t) => t.data.kind === "image");
  const mine = [...JOBS, ...(S.settings.convPresets || [])], same = (p) => SAME.every((k) => (p.spec[k] || 0) === (spec[k] || 0));
  if (can.includes("video")) sets.push(h("section", { "data-k": "jobs" }, h("h2", {}, "เอาไปทำอะไร"), h("div.chips.even", { role: "group", "aria-label": "เอาไปทำอะไร", style: { "--n": 2 } }, mine.map((p) => chip(p.name, p.name, same(p), () => { const { join } = spec, next = { ...p.spec, join }; for (const k in spec) if (!(k in next)) next[k] = undefined; setInto(next); })))));
  const names = Object.keys(INTO[kind]).filter((f) => !(images && f === "gif")), few = names.slice(0, SHOWN), list = allFormats || !few.includes(fmt) ? names : few;
  sets.push(h("section", {}, can.length > 1 && seg("kind", INTO_KINDS.filter(([k]) => can.includes(k)), kind, (k) => chooseInto(images && perKind[k] === "gif" ? "jpg" : perKind[k]), "ประเภทไฟล์"), kind === "audio" && !joins() && apart(setInto),
    h("div.formats", { "data-k": kind, role: "group", "aria-label": "แบบไฟล์", style: { "--at": list.indexOf(fmt) } }, h("div.mark"), list.map((f) => h("button", { "data-k": f, "aria-pressed": press(f === fmt), onclick: () => chooseInto(f) }, icon("check"), h("b", {}, label(f)), h("span", {}, INTO[kind][f]), h("small", {}, bytes(whole(f === fmt ? spec : { format: f, quality: spec.quality, shape: spec.shape, stem: spec.stem }).size)))),
      list.length < names.length && h("button.rest", { "data-k": "rest", onclick: () => { allFormats = true; drawMake(); } }, `แบบอื่นอีก ${names.length - list.length} แบบ`))));
  if (kind !== "audio") {
    const top = Math.max(0, ...rows.map((t) => t.data.qualities[0]?.q || 0)), usual = fmt === "gif" ? 480 : 0, all = [2160, 1440, 1080, 720, 480, 360].filter((q) => q < top || q === spec.quality), qs = all.slice(0, 4), same = fmt !== "gif" && fmt !== "proxy";
    if (spec.quality && !qs.includes(spec.quality)) qs.splice(-1, 1, spec.quality);
    sets.push(h("section", { "data-k": "res" }, h("h2", {}, "ความละเอียด"), h("div.chips.even", { id: "quality", role: "group", "aria-label": "ความละเอียด", style: { "--n": qs.length + same } }, same && chip("q0", "เท่าเดิม", !spec.quality, () => setInto({ quality: undefined })), qs.map((q) => chip("q" + q, qName(q), (spec.quality || usual || (fmt === "proxy" ? 720 : 0)) === q, () => setInto({ quality: q }))))));
    sets.push(h("section", { "data-k": "shape" }, h("h2", {}, "สัดส่วนภาพ"), h("div.chips.even", { id: "shape", role: "group", "aria-label": "สัดส่วนภาพ", style: { "--n": 5 } }, chip("own", "เดิม", !spec.shape, () => setInto({ shape: undefined, fit: undefined })), ["16:9", "9:16", "1:1", "4:5"].map((x) => h("button", { "data-k": x, "aria-pressed": press(spec.shape === x), onclick: () => setInto({ shape: x, fit: spec.fit || "crop" }) }, x))),
      spec.shape && seg("fit", [["crop", "ครอปเต็มจอ"], ["blur", "ขอบเบลอ"], ["bars", "ขอบดำ"]], spec.fit || "crop", (v) => setInto({ fit: v }), "ส่วนที่ไม่พอดี")));
  }
  if (["mp4", "hevc", "webm"].includes(fmt)) sets.push(h("section", { "data-k": "size" }, h("h2", {}, "คุณภาพ"), h("div.chips.even", { id: "size", role: "group", "aria-label": "คุณภาพ", style: { "--n": fmt === "webm" ? 2 : 3 } }, chip("best", "ชัดที่สุด", !spec.size, () => setInto({ size: undefined, mb: undefined })), chip("small", "ไฟล์เล็กลง", spec.size === "small", () => setInto({ size: "small", mb: undefined, vbit: undefined })), fmt !== "webm" && chip("mb", "กำหนดขนาด", spec.size === "mb", () => { setInto({ size: "mb", mb: spec.mb || 25, vbit: undefined }); $("mb")?.select(); })),
    spec.size === "mb" && h("label.unit", {}, "ไม่เกิน", h("input", { id: "mb", inputmode: "decimal", autocomplete: "off", value: String(spec.mb || 25), onkeydown: (e) => { if (e.key === "Enter") e.target.blur(); }, onchange: (e) => { const v = Number(e.target.value.replace(",", ".")); setInto({ mb: v > 0 && v < 1e6 ? v : spec.mb }); } }), rows.length > 1 && !joins() ? "MB ต่อไฟล์" : "MB")));
  const tick = (name, on, fn, tip) => h("label.tick", { "data-k": name, title: tip }, h("input", { type: "checkbox", checked: !!on, onchange: fn }), name), heard = rows.some((t) => t.data.hasAudio);
  const more = [kind !== "still" && heard && tick("ปรับเสียงให้ดังพอดี", spec.loud, () => setInto({ loud: spec.loud ? undefined : -14, mute: undefined }), "ทุกไฟล์ดังเท่ากันตามมาตรฐาน YouTube, TikTok และ Spotify โดยไม่บีบเสียง"), kind === "video" && heard && tick("ตัดเสียงออก", spec.mute, () => setInto({ mute: spec.mute ? undefined : true, loud: undefined })), kind !== "still" && tray.length > 1 && tick("รวมเป็นไฟล์เดียว", spec.join, () => setInto({ join: spec.join ? undefined : true }), "ต่อกันตามลำดับในรายการ")].filter(Boolean);
  if (more.length) sets.push(h("section.wide", { "data-k": "more" }, h("h2", {}, kind === "video" ? "เสียงและการรวม" : "เสียง"), h("div.ticks", {}, more)));
  sets.push(h("section", { "data-k": "where" }, h("h2", {}, "เก็บไว้ที่"), seg("beside", [["beside", "ข้างไฟล์เดิม"], ["folder", "โฟลเดอร์ปลายทาง"]], S.settings.beside ? "beside" : "folder", async (v) => { await save({ beside: v === "beside" }); drawMake(); }, "เก็บไว้ที่")));
  if (!(kind === "still" && images)) sets.push(h("section", { "data-k": "fine" }, h("button.more", { "aria-expanded": press(fine), onclick: () => { fine = !fine; drawMake(); if (fine) $("fine")?.scrollIntoView({ block: "nearest", behavior: calm.matches ? "auto" : "smooth" }); } }, "ขั้นสูง", icon("next")), fine && h("div.fine", { id: "fine" }, intoFine(kind, d, rows))));
  const before = el.querySelector(".formats")?.dataset.k; swap(el, h("div.scroll", {}, sets), h("div.go", {}, h("div.will", { id: "will", "data-own": "1", "aria-live": "polite" }), h("button.main", { id: "goBtn", title: S.platform === "mac" ? "⌘ Return" : "Ctrl + Enter", onclick: startConvert })));
  if (before && before !== kind) arrive(el.querySelectorAll(".formats > button"), 32, 10);
  drawWill();
}
function intoFine(kind, d, rows) {
  const f = spec.format, out = [], pick = (name, key, opts, num) => h("label", {}, name, h("select", { onchange: (e) => setInto({ [key]: e.target.value === "" ? undefined : num ? Number(e.target.value) : e.target.value }) }, opts.map(([v, t]) => h("option", { value: String(v), selected: String(spec[key] ?? "") === String(v) }, t))));
  const mode = spec.vcodec || { mp4: "h264", mov: "h264", hevc: "hevc" }[f];
  if (kind === "video") {
    if (["mov", "mkv"].includes(f)) out.push(pick("Codec ภาพ", "vcodec", f === "mov" ? [["", "H.264"], ["hevc", "HEVC / H.265"], ["copy", "ไม่แปลงภาพ"]] : [["", "ไม่แปลงภาพ"], ["h264", "H.264"], ["hevc", "HEVC / H.265"], ["vp9", "VP9"]]));
    out.push(pick("เฟรมเรต", "fps", [["", "ตามต้นฉบับ"], [60, "ไม่เกิน 60"], [30, "ไม่เกิน 30"], [25, "25"], [24, "24"]], true));
    if (["h264", "hevc"].includes(mode) && !spec.size) out.push(pick("Bitrate ภาพ", "vbit", [["", "อัตโนมัติ คุณภาพสูง"], [80, "80 Mbps"], [50, "50 Mbps"], [30, "30 Mbps"], [16, "16 Mbps"], [8, "8 Mbps"], [4, "4 Mbps"]], true));
    if (rows.some((t) => t.data.qualities[0]?.hdr) && mode === "hevc") out.push(h("label", {}, "สี", h("select", { onchange: (e) => setInto({ hdr: e.target.value === "sdr" ? false : undefined }) }, h("option", { value: "" }, "คง HDR ไว้"), h("option", { value: "sdr", selected: spec.hdr === false }, "แปลงเป็น SDR"))));
    if (["mp4", "hevc", "mov", "prores", "proxy", "mkv"].includes(f) && !spec.mute) out.push(pick("Codec เสียง", "acodec", { mp4: [["", "AAC"], ["copy", "ไม่แปลงเสียง"]], hevc: [["", "AAC"], ["copy", "ไม่แปลงเสียง"]], mkv: [["", "ไม่แปลงเสียง"], ["flac", "FLAC"], ["pcm", "PCM"], ["aac", "AAC"]] }[f] || [["", "PCM ไม่บีบอัด"], ["aac", "AAC"]]));
  }
  if (f === "gif") out.push(pick("เฟรมต่อวินาที", "fps", [["", "15"], [10, "10"], [12, "12"], [24, "24"], [30, "30"]], true));
  if (kind !== "audio") out.push(h("label", {}, "LUT สี", h("div.lut", {}, h("button.soft.cut1", { type: "button", title: spec.lut || "ไฟล์ .cube", onclick: pickLut }, spec.lutName || "เลือกไฟล์ .cube"), spec.lut && h("button.icon", { type: "button", "aria-label": "เอา LUT ออก", title: "เอา LUT ออก", onclick: () => setInto({ lut: undefined, lutName: undefined }) }, icon("x")))));
  if (kind !== "still" && !spec.mute) {
    if (spec.loud) out.push(pick("ความดัง", "loud", [[-14, "−14 LUFS (ออนไลน์)"], [-16, "−16 LUFS (พอดแคสต์)"], [-23, "−23 LUFS (ทีวี)"], [-9, "−9 LUFS (ดังมาก)"]], true));
    const am = kind === "video" ? spec.acodec || { mp4: "aac", hevc: "aac", mov: "pcm", prores: "pcm", proxy: "pcm", webm: "opus" }[f] : { wav: "pcm", aiff: "pcm", flac: "flac", alac: "flac", mp3: "mp3", m4a: "aac", opus: "opus" }[f];
    if (["mp3", "aac"].includes(am)) out.push(pick("Bitrate เสียง", "abit", [["", "สูงสุด (320k)"], [256, "256k"], [192, "192k"], [128, "128k"]], true));
    if (["pcm", "flac"].includes(am)) out.push(pick("Bit depth", "depth", [["", "ตามต้นฉบับ"], [16, "16-bit"], [24, "24-bit"], ...(am === "pcm" && f !== "aiff" ? [[32, "32-bit float"]] : [])], true), pick("Sample rate", "rate", [["", "ตามต้นฉบับ"], [44100, "44.1 kHz"], [48000, "48 kHz"], [96000, "96 kHz"]], true));
  }
  if (d && kind !== "still") { const field = (n, k) => h("label", {}, n, h("input", { value: tags[k] || "", maxlength: "200", placeholder: "ตามไฟล์เดิม", oninput: (e) => { tags[k] = e.target.value; tags.edited = true; } })); out.push(field(kind === "audio" ? "ชื่อเพลง" : "ชื่อคลิป", "title"), field("ศิลปิน", "artist")); if (kind === "audio") out.push(field("อัลบั้ม", "album")); }
  const own = S.settings.convPresets || [], drop1 = (p) => async () => { const r = await run("settings", { convPresets: own.filter((x) => x.name !== p.name) }); if (!r.error) { S.settings = r; drawMake(); } };
  return [h("div.lines", {}, out), h("div", {}, h("button.link", { onclick: saveInto }, "บันทึกค่านี้ไว้ใช้"), own.map((p) => h("button.link", { style: { marginLeft: "14px" }, onclick: drop1(p) }, `ลบ “${p.name}”`)))];
}
async function pickLut() { const r = await run("pick", { what: "lut" }); if (r.path) setInto({ lut: r.path, lutName: r.path.split(/[\\/]/).pop() }); else if (r.native === false) toast("เลือก LUT ได้เฉพาะในหน้าต่างของโปรแกรม"); }
function saveInto() { nameIt("ชื่อ เช่น ลง LINE OA", async (name) => { const { join: _j, lut: _l, lutName: _n, ...rest } = spec, r = await run("settings", { convPresets: [...(S.settings.convPresets || []).filter((p) => p.name !== name), { name, spec: rest }].slice(-6) }); if (r.error) return false; S.settings = r; drawMake(); toast(`บันทึก “${name}” แล้ว อยู่ใน “เอาไปทำอะไร”`); return true; }); }

/** What one file will be: how large, what is in it, and whether its picture has to be made anew. */
function into(sp, t) {
  const d = t.data, kind = kindOf(sp.format), cut = t === inHand() ? trim : t.trim, q = d.qualities[0], a = d.audio || { size: 0 }, len = Math.max(0, (cut ? cut[1] - cut[0] : d.duration)), part = d.duration ? len / d.duration : 1;
  if (kind === "audio") return { ...plan({ ...sp, depth: sp.depth || (a.lossless && a.depth ? Math.min(a.depth, sp.format === "wav" ? 32 : 24) : 24), rate: sp.rate || a.rate }, d, cut), copy: sp.format === "orig" };
  let w = q?.w || 0, hh = q?.h || 0; const short = sp.quality || (sp.format === "proxy" ? 720 : sp.format === "gif" ? 480 : 0);
  if (sp.shape) { const [x, y] = sp.shape.split(":").map(Number), side = Math.min(w, hh, short || 1e5); [w, hh] = x >= y ? [side * x / y, side] : [side, side * y / x]; }
  else if (short && short < q.q) { const k = short / (Math.max(w, hh) * 9 >= Math.min(w, hh) * 16 ? q.q : Math.min(w, hh)); w *= k; hh *= k; }
  w = Math.round(w / 2) * 2; hh = Math.round(hh / 2) * 2;
  if (kind === "still") return { size: sp.format === "gif" ? w * hh * (sp.fps || 15) * len * 0.5 : 0, line: `${label(sp.format)} ${w}×${hh}`, w, h: hh };
  const mode = sp.vcodec || { mp4: "h264", mov: "h264", hevc: "hevc", mkv: "copy", webm: "vp9", prores: "prores", proxy: "proxy" }[sp.format], fps = Math.min(q.fps || 30, sp.fps || 999), changed = sp.shape || sp.lut || (short && short < q.q) || (sp.fps && q.fps > sp.fps + 1) || sp.vbit || sp.size;
  const fitsMb = sp.size === "mb" && d.bytes <= sp.mb * 1e6 && !cut && !sp.shape && !sp.quality && (mode === "h264" ? q.h264 : q.codec === mode), copy = fitsMb || (!changed && (mode === "copy" || (!cut && (mode === "h264" ? q.h264 : mode === "vp9" ? ["vp8", "vp9", "av1"].includes(q.codec) : q.codec === mode)))), px = w * hh, name = copy ? q.codec : mode === "copy" ? "h264" : mode;
  const rate = { prores: px * fps * 3.5, proxy: px * fps * 1.1, vp9: px * (sp.size ? 1.6 : 3) }[name] ?? px * (name === "hevc" ? 4 : 8) * (sp.size ? 0.4 : 1) * Math.max(1, fps / 40), sound = sp.mute ? 0 : { mov: 288000, prores: 288000, proxy: 288000 }[sp.format] * len || a.size * part;
  const size = sp.size === "mb" && !copy ? Math.min(sp.mb * 1e6, len * px * 1.5) : copy ? d.bytes * part : (sp.vbit ? sp.vbit * 125000 : ["prores", "proxy"].includes(name) ? rate / 8 : Math.min(rate / 8, (d.vbr / 8) * (sp.size ? 0.8 : 2.2) * (name === "hevc" ? 0.65 : 1) * Math.min(1, px / (q.w * q.h)) ** 0.75 || 1e12)) * len + sound;
  return { size, line: `${{ prores: d.alpha ? "ProRes 4444" : "ProRes 422 HQ", proxy: "ProRes Proxy" }[name] || cname(name)} ${w}×${hh}`, copy, mode, hdr: q.hdr && !copy && name !== "hevc" && !["prores", "proxy", "vp9"].includes(name) };
}
const whole = (sp) => { const all = picked().filter((t) => suits(t.data, sp.format)).map((t) => into(sp, t)); return { all, size: all.reduce((n, p) => n + (p.size || 0), 0) }; };
function drawIntoWill(will, btn) {
  const rows = able(), { all, size } = whole(spec), join = joins(), kind = kindOf(spec.format), n = rows.length, p = all[0], skipped = picked().length - n, a = rows[0]?.data.audio; btn.disabled = !n;
  btn.replaceChildren(join ? `รวม ${n} ไฟล์เป็น ${label(spec.format)}` : n && stemOf(spec).length && tray.length === 1 ? `แยก ${stemName(spec.stem)}`.replace("แยก เสียงแยก", "แยกเสียง") : `แปลงเป็น ${label(spec.format)}` + (tray.length > 1 ? ` ${n} ไฟล์` : ""));
  const note = !n ? (picked().length ? "ไฟล์ที่เลือกแปลงเป็นแบบนี้ไม่ได้" : "ยังไม่ได้เลือกไฟล์") : skipped ? `ข้าม ${skipped} ไฟล์ที่แปลงเป็นแบบนี้ไม่ได้` : join ? "ขนาดภาพตามไฟล์แรก" : kind === "still" ? (spec.format === "gif" ? "" : rows.some((t) => t.data.kind === "video") ? "จากภาพตรงจุดเริ่มที่เลือก" : "")
    : kind === "audio" ? (spec.format === "orig" ? "" : ["wav", "aiff", "flac", "alac"].includes(spec.format) && a && !a.lossless ? `ต้นฉบับเป็น ${cname(a.codec)} แปลงแล้วไม่ชัดกว่าเดิม` : "") : all.every((x) => x.copy) ? "ไม่ต้องแปลงภาพ เสร็จเร็วและคมเท่าเดิม" : all.some((x) => x.hdr) ? "ปรับสี HDR ให้ดูถูกต้องบนจอทั่วไป" : spec.size === "mb" ? "แปลงสองรอบเพื่อให้พอดีขนาด" : ["prores", "proxy"].includes(spec.format) ? "เก็บ timecode และเสียงทุกแทร็กไว้" : "";
  if (single() && shotsOpen(single())) { const w = shotWill(single(), { size }); btn.disabled = !w.ready || !shot.out.length; btn.replaceChildren(w.n ? `แยก ${w.n} ช็อต` : "แบ่งเป็นช็อต"); const had = will.querySelector(".size"), box = had || h("span.size", { role: "img" }); roll(box, w.size > 0 ? bytes(w.size) : ""); will.replaceChildren(h("div", {}, h("b.cut1", {}, w.line), box), h("p", {}, w.note || "ตัดตรงเฟรม ไฟล์เดิมไม่ถูกแก้")); return; }
  const line = !n ? "" : n > 1 && !join ? `${n} ไฟล์ ${kind === "video" ? p.line.split(" ").slice(0, -1).join(" ") : p.line.split(" ")[0]}` : p.line;
  const had = will.querySelector(".size"), box = had || h("span.size", { role: "img" }); roll(box, size > 0 ? bytes(size) : ""); will.replaceChildren(h("div", {}, h("b.cut1", {}, line), box), h("p", {}, n && stemOf(spec).length ? stemNote(spec, rows.reduce((m, t) => m + (t.trim ? t.trim[1] - t.trim[0] : t.data.duration || 0), 0), setInto) : note));
  const now1 = $("make").querySelector(".formats [aria-pressed=true] small"); if (now1) now1.textContent = bytes(size);
}
/** What was set for a file that is not in view. */
const asSet = (t) => { const was = [song, trim]; [song, trim] = [t.song, t.trim || null]; try { return songSpec(t.data) || undefined; } finally { [song, trim] = was; } };
async function startConvert() {
  if (sending) return; keep(); const rows = able(); if (!rows.length) return; const kind = kindOf(spec.format), { join, lutName: _n, ...s } = spec, d = single();
  const items = rows.map((t) => ({ id: t.data.id, section: t.trim || undefined, at: t.at, tags: t.tags?.edited ? { title: t.tags.title, artist: t.tags.artist, album: t.tags.album } : undefined, song: kind !== "audio" ? undefined : t.data === d ? songSpec(d) || undefined : t.song && Object.keys(t.song).length ? asSet(t) : undefined }));
  if (d && shotsOpen(d)) { s.shots = shotSpec(d); if (!s.shots) return; delete items[0].section; }
  sending = true; const r = await run("convert", { items, spec: s, join: joins() }); sending = false; if (r.error) return;
  const b = $("goBtn"); if (b) { b.replaceChildren("เริ่มแปลงแล้ว"); setTimeout(drawWill, 1400); if (d) setTimeout(fly, 60); }
  $("list").scrollTo({ left: 0, behavior: calm.matches ? "auto" : "smooth" });
}
/* ------------------------------------------------------------ downloads */
const STAGE = { prepare: "เตรียม", download: "โหลด", both: "โหลดและแปลง", section: "โหลดช่วง", convert: "แปลง", finish: "เก็บไฟล์", song: "หา BPM และคีย์", heal: "อัปเดต Engine", line: "รอคิวแยกเสียง", tools: "โหลดตัวแยกเสียง", try: "เช็กเครื่อง", stems: "แยกเสียง", shots: "แบ่งช็อต" };
let dragged = false;
const cards = new Map(), LIVE = ["running", "queued"];
const isQ = (j) => ["queued", "running", "paused", "error"].includes(j.status);
const PART = { all: () => true, queue: (j) => ["queued", "running", "paused"].includes(j.status), done: (j) => j.status === "done", bad: (j) => j.status === "error" };
const part = (key) => PART[key] || ((j) => "p:" + j.project === key);

const isLive = (j) => LIVE.includes(j.status);
/** Two places, always in view: the clip being fetched, and the files that came of it. */
function drawNav() {
  const live = S.jobs.filter(isLive), pct = live.length ? live.reduce((a, j) => a + (j.pct || 0), 0) / live.length : 0, n = (key) => S.jobs.filter(part(key)).length;
  swap($("tabs"), seg("tabs", [["clip", "โหลด"], ["conv", "แปลง"], ["list", "ไฟล์", live.length ? h("span.ring", { style: { "--p": pct + "%" }, role: "img", "aria-label": `กำลังทำ ${live.length} ไฟล์` }) : S.jobs.length ? h("small", {}, String(S.jobs.length)) : ""]], page, (k) => { turn(k); show(); }, "หน้า"));
  const chip = (key, name) => (key === "all" || key === nav || n(key) > 0) && h("button", { "data-k": key, "aria-pressed": String(nav === key), onclick: () => go(nav === key ? "all" : key) }, h("span.cut1", {}, name), h("small", {}, String(n(key))));
  const projects = [...new Set(S.jobs.map((j) => j.project).filter(Boolean))].sort((a, b) => a.localeCompare(b, "th")), room = innerWidth > 1700 ? 8 : 3, first = projects.slice(0, room), rest = projects.slice(room), other = nav.startsWith("p:") && rest.includes(nav.slice(2));
  swap($("nav"), chip("all", "ทั้งหมด"), chip("queue", "กำลังทำ"), chip("done", "เสร็จแล้ว"), chip("bad", "ไม่สำเร็จ"), projects.length > 0 && h("span.gap", {}, "โปรเจกต์"), first.map((p) => chip("p:" + p, p)),
    rest.length > 0 && h("button", { "data-k": "rest", "aria-pressed": String(other), onclick: (e) => under(e, rest.map((p) => [`${p} (${n("p:" + p)})`, () => go("p:" + p)])) }, h("span.cut1", {}, other ? nav.slice(2) : `อีก ${rest.length} โปรเจกต์`)));
}
const heads = new Map(), days = new Map();
/** The day a file arrived, worked out once a day for each file. */
function dayOf(j) { const today = new Date().toDateString(), key = j.finished + today; if (!days.has(key)) { const t = when(j.finished); days.set(key, t.includes(":") ? "วันนี้" : t || "ก่อนหน้านี้"); } return days.get(key); }
/** Rows under the day they arrived, what needs attention first. */
function sorted(rows) {
  const out = [], seen = new Set(), day = (j) => LIVE.includes(j.status) || j.status === "paused" ? "กำลังทำ" : j.status === "error" ? "ไม่สำเร็จ" : dayOf(j);
  for (const j of rows) { const d = day(j); if (!seen.has(d)) { seen.add(d); if (!heads.has(d)) heads.set(d, h("div.day", { role: "row" }, h("span", { role: "rowheader" }, d))); out.push(heads.get(d)); } out.push(cards.get(j.id).el); }
  for (const [d, el] of heads) if (!seen.has(d)) { el.remove(); heads.delete(d); }
  return out;
}
function drawList() {
  if (document.body.dataset.view !== viewNow()) return show();
  const home = viewNow() === "home"; if (home && nav !== "all" && nav !== "queue" && nav !== "done" && !S.jobs.some(part(nav))) nav = "all";
  const rank = (j) => ["running", "queued", "paused", "error"].indexOf(j.status), q = S.jobs.filter(isQ).sort((a, b) => rank(a) - rank(b)), done = S.jobs.filter((j) => j.status === "done").sort((a, b) => (b.finished || 0) - (a.finished || 0));
  $("downs").hidden = !home && !S.jobs.length; $("downs").setAttribute("role", home ? "main" : "region");
  let rows = [...q, ...done]; if (home) rows = rows.filter(part(nav)); const total = rows.length;
  if (home && query) rows = rows.filter((j) => { const text = [j.title, j.channel, j.project, j.spec.format, label(j.spec.format), ...j.files.map((f) => f.key)].join(" ").toLowerCase(); return query.split(/\s+/).every((w) => text.includes(w)); });
  $("hits").textContent = home && query ? `พบ ${rows.length} ไฟล์` : ""; const hidden = home ? Math.max(0, rows.length - 400 - more) : 0; rows = rows.slice(0, home ? 400 + more : 8);
  const list = $("list"), keep = new Set(rows.map((j) => j.id));
  for (const [id, c] of cards) if (!keep.has(id)) { c.el.remove(); cards.delete(id); }
  if (!keep.has(cur)) cur = null;
  const bare = home && !S.jobs.length, told = bare && list.querySelector(".none.bare"); document.body.toggleAttribute("data-bare", bare);
  if (!told) list.querySelector(".none")?.remove(); list.querySelector(".further")?.remove();
  if (bare) told || list.append(h("div.none.bare", { role: "row" }, h("div.begin", { role: "gridcell" }, h("h2", {}, "ยังไม่มีไฟล์"), h("p", {}, "ไฟล์ที่โหลดและแปลงจะมาอยู่ที่นี่"), h("div", {}, h("button.main", { onclick: () => { turn("clip"); show(); } }, "โหลดคลิป"), h("button.soft", { onclick: () => { turn("conv"); show(); } }, "แปลงไฟล์")))));
  else if (!rows.length && home) list.append(h("div.none", { role: "row" }, h("span", { role: "gridcell" }, query ? findLinks($("search").value).length ? "นี่คือลิงก์ กด Enter เพื่อโหลด" : `ไม่พบ “${$("search").value.trim()}” ลองพิมพ์แค่บางคำ` : nav === "queue" ? "ไม่มีไฟล์ที่กำลังทำ" : "ยังไม่มีไฟล์ที่เสร็จ")));
  rows.forEach(drawCard); if (!home) { heads.forEach((el) => el.remove()); heads.clear(); }
  (home ? sorted(rows) : rows.map((j) => cards.get(j.id).el)).forEach((el, i) => { if (list.children[i] !== el) list.insertBefore(el, list.children[i] || null); });
  if (hidden) list.append(h("div.further", { role: "row" }, h("button.soft", { role: "gridcell", onclick: () => { more += 400; drawList(); } }, `ดูเพิ่มอีก ${hidden} ไฟล์`)));
  if (home) drawHead(total, q, done); drawNav();
  if (home || !tray.some((t) => t.loading)) light(home ? "" : face());  // among many files no single one sets the colour
}
async function wipe() { await api("clear"); toast("ล้างรายการแล้ว ไฟล์จริงยังอยู่ครบ", "เลิกทำ", undo); }
async function credits() { const r = await run("export"); if (r.path) toast("บันทึกรายชื่อแหล่งที่มาแล้ว", "เปิดไฟล์", () => run("reveal", { path: r.path })); }
function drawHead(total, q, done) {
  const of = (st) => q.filter((j) => st.includes(j.status)), paused = of(["paused"]), bad = of(["error"]), live = of(LIVE), speed = live.reduce((a, j) => a + (j.speed || 0), 0);
  const sum = done.filter(part(nav)).reduce((a, j) => a + j.files.reduce((x, f) => x + f.size, 0), 0);
  const word = live.every((j) => j.srcs) ? "กำลังแปลง" : live.some((j) => j.srcs) ? "กำลังทำ" : "กำลังโหลด", say = [live.length ? `${word} ${live.length} ไฟล์` : total ? `${total} ไฟล์` : "", live.length ? speed && `${bytes(speed)}/วินาที` : sum && bytes(sum)].filter(Boolean).join(" · ");
  const each = (list, act) => async () => { for (const j of list) await api("job", { id: j.id, do: act }); };
  swap($("downhead"), h("h1.cut1", {}, nav.startsWith("p:") ? nav.slice(2) : "ไฟล์ทั้งหมด"), h("span", { id: "say" }, say), done.length > 0 && h("button.icon", { "data-k": "dots", "aria-label": "เพิ่มเติม", title: "เพิ่มเติม", onclick: (e) => under(e, [["ส่งออกรายชื่อแหล่งที่มา (CSV)", credits], null, ["ล้างรายการที่เสร็จแล้ว", wipe]]) }, icon("dots")), bad.length > 0 && h("button.soft", { "data-k": "again", onclick: each(bad, "retry") }, "ลองใหม่ทั้งหมด"), paused.length > 0 && h("button.soft", { "data-k": "on", onclick: each(paused, "retry") }, "ทำต่อทั้งหมด"), live.length > 1 && h("button.soft", { "data-k": "hold", onclick: each([...live].reverse(), "pause") }, "พักทั้งหมด"),
    h(S.jobs.length ? "button.main" : "button.soft", { "data-k": "folder", onclick: () => run("reveal") }, "เปิดโฟลเดอร์"));
}
/** The field at the top belongs to the page in view: a link, a file, and here the files themselves. */
function find(text) { if ($("search").value !== text) $("search").value = text; query = text.trim().toLowerCase(); $("unfind").hidden = !text; $("list").scrollTop = 0; more = 0; drawList(); }
$("search").oninput = (e) => find(e.target.value);
$("unfind").onclick = () => { find(""); $("search").focus(); };
const toList = () => { const first = $("list").querySelector(".clip"); if (first) { $("list").focus(); select(first.dataset.id); } };
$("search").onkeydown = (e) => { if (e.key === "ArrowDown") { e.preventDefault(); toList(); } };
$("finder").onsubmit = (e) => { e.preventDefault(); const t = $("search").value; if (findLinks(t).length) { find(""); take(t); } else toList(); };

const DAY = 864e5, when = (t) => { if (!t) return ""; const d = new Date(t * 1000), n = new Date(), days = Math.round((new Date(n).setHours(0, 0, 0, 0) - new Date(d).setHours(0, 0, 0, 0)) / DAY);
  return days < 1 ? d.toLocaleTimeString("th-TH", { hour: "2-digit", minute: "2-digit" }) : days === 1 ? "เมื่อวาน" : d.toLocaleDateString("th-TH", { day: "numeric", month: "short", ...(d.getFullYear() !== n.getFullYear() && { year: "2-digit" }) }); };
const act = (j, what) => api("job", { id: j.id, do: what });
const drop = async (j) => { const over = ["done", "error"].includes(j.status); await act(j, over ? "remove" : "cancel"); toast(over ? "เอาออกจากรายการแล้ว" + (j.status === "done" ? " ไฟล์ยังอยู่" : "") : "ยกเลิกแล้ว", "เลิกทำ", undo); };
const openFile = (j) => j.status === "done" && run("open", { path: j.files[0].path });
const goOn = (j) => j.srcs ? "เริ่มแปลงใหม่" : "โหลดต่อ", canTurn = (j) => !["srt", "txt"].includes(j.spec.format);
const choices = (j) => [j.status === "done" && ["เปิดไฟล์", () => openFile(j)], j.status === "done" && ["เปิดโฟลเดอร์", () => run("reveal", { path: j.files[0].path })], LIVE.includes(j.status) && [j.srcs ? "หยุดไว้" : "พัก", () => act(j, "pause")], ["paused", "error"].includes(j.status) && [j.status === "paused" ? goOn(j) : "ลองใหม่", () => act(j, "retry")], null,
  j.status === "done" && canTurn(j) && ["แปลงไฟล์นี้", () => fromJob(j, true)], j.srcs ? ["แปลงต้นฉบับเป็นแบบอื่น", () => fromJob(j)] : ["โหลดเป็นแบบอื่น", () => take(j.url)], j.status === "done" && [j.srcs ? "แปลงอีกครั้ง" : "โหลดอีกครั้ง", () => act(j, "retry")], !j.srcs && ["คัดลอกลิงก์", async () => { try { lastClip = j.url; await navigator.clipboard.writeText(j.url); toast("คัดลอกลิงก์แล้ว"); } catch { toast("คัดลอกไม่ได้ ลองอีกครั้ง"); } }], null, [LIVE.includes(j.status) || j.status === "paused" ? "ยกเลิก" : "เอาออกจากรายการ", () => drop(j)]];
function select(id) { cur = id; $("list").setAttribute("aria-activedescendant", id ? "c-" + id : ""); for (const [k, c] of cards) c.el.setAttribute("aria-selected", String(k === id)); cards.get(id)?.el.scrollIntoView({ block: "nearest" }); }
$("list").onfocus = () => { if (!cur && $("list").matches(":focus-visible")) toList(); };  // coming by keyboard: show where one is
$("list").onkeydown = (e) => {
  if (e.target !== $("list")) return; const ids = [...$("list").querySelectorAll(".clip")].map((c) => c.dataset.id), at = ids.indexOf(cur), j = S.jobs.find((x) => x.id === cur);
  /* up and down go to the nearest card in the next line, whatever day it stands under */
  const near = (way) => { if (at < 0) return 0; const box = (id) => cards.get(id).el.getBoundingClientRect(), a = box(ids[at]); let best = at, far = Infinity;
    ids.forEach((id, i) => { const b = box(id), dy = (b.top - a.top) * way; if (dy < 5) return; const d = dy * 4 + Math.abs(b.left - a.left); if (d < far) { far = d; best = i; } }); return best; };
  const to = { ArrowRight: () => Math.min(ids.length - 1, at + 1), ArrowLeft: () => Math.max(0, at - 1), ArrowDown: () => near(1), ArrowUp: () => near(-1), Home: () => 0, End: () => ids.length - 1 }[e.key]?.();
  if (to !== undefined && ids.length) { e.preventDefault(); return select(ids[to]); }
  if (!j) return; if (e.key === "Enter") openFile(j);
  if (e.key === "Delete" || e.key === "Backspace") { e.preventDefault(); drop(j); cur = ids[at + 1] || ids[at - 1] || null; }
  if (e.key === "ContextMenu" || (e.key === "F10" && e.shiftKey)) { e.preventDefault(); const r = cards.get(cur).el.getBoundingClientRect(); menu(r.left + 80, r.bottom - 6, choices(j)); }
};
/** What a row says under its name while it is not finished. */
function doing(j) {
  if (j.status !== "running") return { queued: { retry: "รอลองใหม่", offline: "เน็ตหลุด กลับมาแล้วโหลดต่อเอง" }[j.stage] || "รอคิว", paused: j.srcs ? "หยุดไว้" : "พักไว้" + (j.pct ? ` ที่ ${Math.floor(j.pct)}%` : "") }[j.status] || "";
  return [(STAGE[j.stage] || "เตรียม") + (j.pct ? ` ${Math.floor(j.pct)}%` : ""), ["download", "both"].includes(j.stage) && j.speed && bytes(j.speed) + "/วินาที", j.eta > 1 && "เหลือ " + clock(j.eta)].filter(Boolean).join(" · ");
}
function drawCard(j) {
  let c = cards.get(j.id); const sig = [j.status, j.stage === "stems" && j.status === "running", j.title, j.thumb, j.error?.msg, j.files.length, j.tries, j.project].join("|");
  if (!c || c.sig !== sig) {
    let el = card(j); if (c) { morph(c.el, el); el = c.el; }
    c = { el, sig, meter: el.querySelector(".meter"), text: el.querySelector(".doing") }; cards.set(j.id, c);
  }
  if (c.text) { const t = doing(j); if (c.text.textContent !== t) c.text.textContent = t; }
  if (c.meter) { const p = Math.min(100, j.pct || 0); c.meter.firstChild.style.transform = `scaleX(${p / 100})`; c.meter.setAttribute("aria-valuenow", Math.floor(p)); }
}
function card(j) {
  const st = j.status, main = j.files[0], sec = j.spec.section, size = j.files.reduce((a, f) => a + f.size, 0), code = j.error?.code, now = () => S.jobs.find((x) => x.id === j.id) || j;
  const btn = (n, name, fn) => h("button.icon", { "data-k": n, "aria-label": name, title: name, onclick: (e) => { e.stopPropagation(); fn(e); } }, icon(n)), link = (name, fn) => h("button.link", { onclick: fn }, name);
  const blank = icon(kindIn(j.srcs ? INTO : FMT, j.spec.format) || "video"), thumb = h("div.thumb", { role: "gridcell" }, blank, j.thumb && h("img", { src: own(j.thumb), alt: "", loading: "lazy", draggable: "false", referrerpolicy: "no-referrer", onerror: (e) => e.target.remove() }));
  const detail = j.files.length > 1 ? `${j.files.length} ไฟล์` : (main?.spec || []).map((x, i) => (i ? x : x.replace(new RegExp("^" + label(j.spec.format) + " ", "i"), ""))).slice(0, 2).join(" "), tune = [main?.bpm && main.bpm + " BPM", main?.key].filter(Boolean).join(" ");
  const warn = (j.warnings || []).join(" · "), kind = h("b", {}, label(j.spec.format) + (j.spec.stem ? " " + stemName(j.spec.stem) : ""));
  const sub = st === "error" && LOGIN.includes(code) && signer(j.url)?.[2] ? h("div.m", { role: "gridcell" }, h("span.cut1", {}, "กำลังรอล็อกอิน")) : st === "error" ? h("div.m.bad", { role: "gridcell" }, h("span.cut1", { title: j.error.msg }, j.error.msg), h("span.brief", {}, "ไม่สำเร็จ"), LOGIN.includes(code) && (signer(j.url) ? link("ล็อกอิน", signer(j.url)[1]) : link("เลือกเบราว์เซอร์", () => openSettings("account"))), ["blocked", "engine"].includes(code) && link("อัปเดต yt-dlp", updateEngine), ["disk", "perm"].includes(code) && link("เปลี่ยนโฟลเดอร์", () => openSettings("files")), code === "room" && link("ย้ายไดรฟ์", moveStems), code === "room" && link(j.srcs ? "แปลงแบบไม่แยก" : "โหลดแบบไม่แยก", () => act(j, "whole")))
    : st === "done" ? h("div.m", { role: "gridcell" }, kind, h("span.cut1", { title: [tune, bytes(size), detail, j.channel, warn].filter(Boolean).join(" · ") }, h("span.size1", {}, tune || bytes(size)), h("span.rest1", {}, [detail, sec && `ช่วง ${clock(sec[0])}-${clock(sec[1])}`, warn].filter(Boolean).map((x) => " · " + x).join("")))) : h("div.m", { role: "gridcell" }, kind, h("span.doing.cut1"));
  const more = btn("dots", "เพิ่มเติม", (e) => { select(j.id); under(e, choices(now())); });
  const acts = st === "done" ? [btn("folder", "เปิดโฟลเดอร์", () => run("reveal", { path: main.path })), more] : [LIVE.includes(st) ? btn("pause", j.srcs ? "หยุดไว้" : "พัก", () => act(j, "pause")) : btn(st === "paused" && !j.srcs ? "play" : "retry", st === "paused" ? goOn(j) : "ลองใหม่", () => act(j, "retry")), btn("x", st === "error" ? "เอาออกจากรายการ" : "ยกเลิก", () => drop(now()))];
  const grab = S.native && st === "done" ? (e) => { dragged = false; if (e.button || e.target.closest(".acts")) return; const x = e.clientX, y = e.clientY, off = () => { removeEventListener("pointermove", mv); removeEventListener("pointerup", off); };
    const mv = (m) => { if (Math.hypot(m.clientX - x, m.clientY - y) > 7) { off(); dragged = true; api("drag", { id: j.id }).then(() => dispatchEvent(new PointerEvent("pointerup"))); } }; addEventListener("pointermove", mv); addEventListener("pointerup", off); } : null, tip = S.native ? "เปิดไฟล์ หรือลากไปวางในโปรแกรมอื่น" : "เปิดไฟล์";
  if (st === "running" && j.stage === "stems") thumb.append(strands(stemsIn(j.spec.stem)));
  const face = [...thumb.childNodes], meter = ["running", "paused"].includes(st) && h("div.at1", { role: "gridcell" }, h("div.meter", { role: "progressbar", "aria-label": j.title, "aria-valuemin": "0", "aria-valuemax": "100" }, h("div")));
  return h("div.clip." + st + (j.spec.stem ? ".parted" : ""), { role: "row", id: "c-" + j.id, "data-id": j.id, "aria-selected": String(cur === j.id), onpointerdown: grab, onclick: (e) => { if (!e.target.closest("button")) { select(j.id); $("list").focus({ preventScroll: true }); } }, ondblclick: (e) => { if (!e.target.closest("button")) openFile(now()); },
    oncontextmenu: (e) => { e.preventDefault(); select(j.id); menu(e.clientX, e.clientY, choices(now())); } },
    st === "done" ? h("button.thumb", { role: "gridcell", "aria-label": `${tip} ${j.title}`, title: tip, tabindex: "-1", onclick: (e) => (!dragged || !e.detail) && openFile(now()) }, face, h("span.go1", {}, icon("play"))) : thumb, meter,
    h("div.t.cut1", { role: "gridcell", title: j.title }, j.title), sub, h("div.acts", { role: "gridcell" }, acts));
}

/* ------------------------------------------------------------ settings */
const short = (p) => (p || "").split(/[\\/]/).filter(Boolean).slice(-1)[0] || p;
async function save(patch) { const r = await run("settings", patch); if (!r.error) applySettings(r); }
function applySettings(s) {
  const moved = s.cookies !== S.settings.cookies; S.settings = s;
  const light = s.theme === "light" || (s.theme === "system" && matchMedia("(prefers-color-scheme: light)").matches);
  document.documentElement.dataset.theme = light ? "light" : "dark"; document.documentElement.dataset.os = S.platform; heat.light(light); edgeTo = ""; shine();
  if ($("project") && document.activeElement !== $("project")) $("project").value = s.project; $("projects")?.replaceChildren(...s.projects.map((p) => h("option", { value: p })));
  filmAgain();
  if ($("settings").open) drawSettings();
  if (moved && tray.some((t) => t.error)) tray.filter((t) => t.error).forEach(async (t) => { await probe(t, false, true); soon(); });
}
matchMedia("(prefers-color-scheme: light)").addEventListener("change", () => S.settings.theme && applySettings(S.settings));
$("openSettings").onclick = () => openSettings();
let pane = "files";
function openSettings(to) { if (to) pane = to; drawSettings(); if (!$("settings").open) $("settings").showModal(); }
$("settings").onclick = (e) => { if (e.target === $("settings")) $("settings").close(); };

async function pickPath(what, key) {
  const r = await run("pick", { what });
  if (r.path) return save(key === "cookieFile" ? { cookieFile: r.path, cookies: "file" } : { [key]: r.path });
  if (r.native === false) { const p = prompt(what === "folder" ? "พิมพ์ที่อยู่โฟลเดอร์ปลายทาง" : "พิมพ์ที่อยู่ไฟล์ cookies.txt", S.settings[key]); if (p) save({ [key]: p.trim(), ...(key === "cookieFile" ? { cookies: "file" } : {}) }); }
}
/* ---- the program's own next version: fetched by itself, taken into use when the program opens */
async function reopen() { const r = await run("update_restart"); if (!r.error) toast("กำลังเปิดใหม่"); }
async function lookForNew() { const { state } = await run("update_check"); if (state && !state.ready) toast(state.error || "เป็นเวอร์ชันล่าสุดแล้ว"); }
function drawSelf(was) {
  const P = S.self, b = $("openSettings"), name = P.ready ? `ตั้งค่า (เวอร์ชัน ${P.ready} พร้อมแล้ว)` : "ตั้งค่า";
  b.classList.toggle("newer", !!P.ready); b.title = name; b.setAttribute("aria-label", name);
  if (P.ready && was !== undefined && was !== P.ready && !$("settings").open) toast(`เวอร์ชัน ${P.ready} พร้อมแล้ว`, "เปิดใหม่ตอนนี้", reopen);
  if ($("settings").open) drawSettings();
}
const stamp = (t) => new Date(t * 1000).toLocaleString("th-TH", { dateStyle: "medium", timeStyle: "short" });
function programRows(row, on) {
  const P = S.self, news = (of) => P.notes.length > 0 && h("div.news", {}, h("b", {}, `มีอะไรใหม่ใน ${of}`), h("ul", {}, P.notes.map((n) => h("li", {}, n))));
  if (!P.on) return [row(`Universal Downloader ${S.version}`)];
  const about = P.ready ? `เวอร์ชัน ${P.ready} พร้อมแล้ว จะเปลี่ยนให้เองตอนเปิดโปรแกรมครั้งต่อไป` : P.coming ? `กำลังเตรียมเวอร์ชัน ${P.coming}` + (P.pct ? ` ${P.pct}%` : "") : P.busy ? "กำลังเช็กเวอร์ชันใหม่" : P.error || (P.back ? `เวอร์ชัน ${P.back} เปิดไม่ขึ้น จึงกลับมาใช้เวอร์ชันนี้ให้` : P.checked ? "เป็นเวอร์ชันล่าสุด เช็กเมื่อ " + stamp(P.checked) : "เช็กเวอร์ชันใหม่ให้เอง");
  return [row(`Universal Downloader ${S.version}`, about, P.ready ? h("button.main", { onclick: reopen }, "เปิดใหม่ตอนนี้") : h("button.soft", { disabled: P.busy, onclick: lookForNew }, P.busy ? "กำลังเช็ก" : "เช็กเวอร์ชันใหม่")),
    news(P.ready || S.version), on("selfUpdate", "อัปเดตโปรแกรมเอง", "โหลดเตรียมไว้เงียบๆ ไม่ขัดงานที่ทำอยู่")];
}
async function updateEngine() { toast("กำลังอัปเดต Engine"); const r = await run("update_engine"); if (!r.error) toast(r.changed ? `อัปเดตเป็นเวอร์ชัน ${r.version} แล้ว` : `เป็นเวอร์ชันล่าสุดแล้ว (${r.version})`); }
function drawSettings() {
  const s = S.settings, E = S.engine, el = $("settings");
  const row = (name, about, ...ctl) => h("div.set", {}, h("div", {}, name, about && h("small", {}, about)), h("div.ctl", {}, ctl));
  const sel = (key, name, opts, num) => h("select", { "aria-label": name, onchange: (e) => save({ [key]: num ? Number(e.target.value) : e.target.value }) }, opts.map(([v, t]) => h("option", { value: String(v), selected: s[key] === v }, t)));
  const sw = (key, name) => h("input.switch", { type: "checkbox", role: "switch", "aria-label": name, checked: s[key], onchange: (e) => save({ [key]: e.target.checked }) });
  const on = (key, name, about) => row(name, about, sw(key, name));
  const browsers = S.platform === "win" ? [["firefox", "Firefox"], ["edge", "Edge"], ["chrome", "Chrome"], ["brave", "Brave"]] : [["chrome", "Chrome"], ["safari", "Safari"], ["firefox", "Firefox"], ["edge", "Edge"], ["brave", "Brave"]];
  const panes = {
    files: ["ไฟล์", () => [
      row("โฟลเดอร์ปลายทาง", "ใส่ชื่อโปรเจกต์ตอนโหลด แล้วจะแยกโฟลเดอร์ย่อยให้", h("span.path.cut1", { title: s.outdir }, "\u200e" + s.outdir), h("button.soft", { onclick: () => pickPath("folder", "outdir") }, "เปลี่ยน")),
      row("ไฟล์ที่แปลงเก็บไว้ที่", "ไม่ทับไฟล์เดิมทุกกรณี", seg("beside", [["beside", "ข้างไฟล์เดิม"], ["folder", "โฟลเดอร์ปลายทาง"]], s.beside ? "beside" : "folder", (v) => save({ beside: v === "beside" }), "ไฟล์ที่แปลงเก็บไว้ที่")),
      row("ชื่อไฟล์ที่โหลด", "", sel("template", "ชื่อไฟล์", [["title", "ชื่อคลิป"], ["channel-title", "ช่อง - ชื่อคลิป"], ["date-title", "วันที่ ชื่อคลิป"]])),
      on("openWhenDone", "เปิดโฟลเดอร์เมื่อเสร็จครบ")]],
    work: ["การใช้งาน", () => [
      row("หน้าตา", "", seg("theme", [["system", "ตามเครื่อง"], ["dark", "มืด"], ["light", "สว่าง"]], s.theme, (v) => save({ theme: v }), "หน้าตา")),
      on("watchClipboard", "เสนอลิงก์ที่คัดลอกไว้", "เมื่อกลับมาที่หน้าต่างนี้"), on("instant", "วางแล้วโหลดเลย", "ใช้ฟอร์แมตล่าสุด ไม่ต้องกดปุ่มโหลด"), on("notify", "แจ้งเตือนเมื่อเสร็จครบ")]],
    speed: ["ความเร็วและคุณภาพ", () => [
      row("ท่อโหลดต่อไฟล์", "มากขึ้นเร็วขึ้น ถ้าเน็ตไม่นิ่งให้ลดลง", sel("threads", "ท่อโหลดต่อไฟล์", [[16, "16 ท่อ"], [8, "8 ท่อ (แนะนำ)"], [4, "4 ท่อ"], [1, "1 ท่อ"]], true)),
      row("โหลดพร้อมกัน", "", sel("concurrency", "โหลดพร้อมกัน", [1, 2, 3, 4, 5].map((n) => [n, `${n} ไฟล์`]), true)),
      row("ตัวแปลงวิดีโอ", "อัตโนมัติใช้การ์ดจอกับวิดีโอเกิน 1080p และ HEVC ถ้าเครื่องมี", sel("encoder", "ตัวแปลงวิดีโอ", [["auto", "อัตโนมัติ (แนะนำ)"], ["cpu", "CPU ละเอียดที่สุด"], ["gpu", "การ์ดจอทุกครั้ง"]]))]],
    account: ["บัญชีเว็บ", () => [
      ...Object.entries(S.login.sites).filter(([k]) => S.login.can && (k === "youtube" || S.login.have[k] || S.login.busy === k)).map(([k, { name }]) => S.login.have[k]
        ? row(name, `ล็อกอินไว้แล้วเมื่อ ${stamp(S.login.have[k])} ใช้เฉพาะกับคลิปที่ต้องล็อกอิน`, h("button.soft", { onclick: () => run("login", { site: k, out: true }) }, "ลบการล็อกอิน"))
        : row(name, "ไม่ต้องล็อกอินไว้ก่อน ถ้าเจอคลิปจำกัดอายุ หน้าต่างล็อกอินจะขึ้นให้เอง", h("button.soft", { disabled: !!S.login.busy, onclick: () => signIn(k) }, S.login.busy === k ? "กำลังรอล็อกอิน" : "ล็อกอิน"))),
      row(S.login.can ? "หรือใช้การล็อกอินจากที่อื่น" : "ใช้การล็อกอินจาก", S.login.can ? "ปกติไม่ต้องเปลี่ยน" : "สำหรับคลิปจำกัดอายุ เฉพาะสมาชิก หรือเมื่อเว็บถามว่าเป็นบอทไหม", sel("cookies", "ใช้การล็อกอินจาก", [["none", "ไม่ใช้"], ...browsers, ["file", "ไฟล์ cookies.txt"]])),
      s.cookies === "file" && row("ไฟล์ cookies.txt", "", h("span.path.cut1", { title: s.cookieFile }, "\u200e" + (s.cookieFile || "ยังไม่ได้เลือก")), h("button.soft", { onclick: () => pickPath("file", "cookieFile") }, "เลือกไฟล์"))]],
    engine: ["Engine", () => [
      ...programRows(row, on),
      row("yt-dlp " + (E.version || ""), E.busy ? "กำลังอัปเดต" : E.error || "อัปเดตเองวันละครั้ง" + (E.checked ? " เช็กล่าสุด " + stamp(E.checked) : ""), h("button.soft", { disabled: E.busy, onclick: updateEngine }, E.busy ? "กำลังอัปเดต" : "อัปเดต Engine")),
      row("FFmpeg", E.ffmpeg === false ? `กำลังติดตั้ง ${E.ffmpegPct || 0}%` : "ติดตั้งและซ่อมให้อัตโนมัติ"),
      !S.separator?.no && row("ตัวแยกเสียง", stemState(), S.native && h("button.soft", { onclick: moveStems }, "ย้ายไดรฟ์")),
      row("บันทึกปัญหา", "ส่งไฟล์นี้ให้คนดูแลเมื่อมีอะไรผิดปกติ", h("button.soft", { onclick: () => api("log") }, "เปิดบันทึก")),
      h("p.dim.foot", {}, "ใช้ภายใน Originals Studio โหลดเฉพาะงานที่มีสิทธิ์ใช้")]],
  };
  swap(el, h("div.two", {}, h("nav", { "aria-label": "หมวดตั้งค่า" }, h("h2", { id: "setTitle" }, "ตั้งค่า"), Object.entries(panes).map(([k, [name]]) => h("button", { "aria-current": String(k === pane), onclick: () => { pane = k; drawSettings(); $("settings").querySelector(".pane").scrollTop = 0; } }, name))),
    h("div.pane", {}, h("button.icon.close", { "aria-label": "ปิดตั้งค่า", title: "ปิด (Esc)", onclick: () => el.close() }, icon("x")), h("h3", {}, panes[pane][0]), panes[pane][1]())));
}
function drawBanner() {
  const E = S.engine, b = $("banner"), msg = E.ffmpeg === false ? E.error || `กำลังติดตั้ง FFmpeg ${E.ffmpegPct || 0}% โหลดได้ทันทีเมื่อเสร็จ` : E.busy ? "กำลังอัปเดต Engine คิวจะเดินต่อเองเมื่อเสร็จ" : "";
  b.hidden = !msg; b.classList.toggle("bad", E.ffmpeg === false && !!E.error); b.textContent = msg;
}

/* ------------------------------------------------------------ live updates */
let frame = 0;
const later = () => { if (!frame) frame = requestAnimationFrame(() => { frame = 0; drawList(); }); };
function listen() {
  const es = new EventSource("/events?k=" + encodeURIComponent(TOKEN)); let lost = false;
  es.onopen = async () => { if (lost) { lost = false; const s = await api("state"); if (!s.error) { S = s; drawFrame(); drawList(); drawBanner(); drawSelf(); } } };
  es.onerror = () => { lost = true; };
  es.onmessage = (e) => {
    const { kind, value } = JSON.parse(e.data);
    if (kind === "job") {
      const i = S.jobs.findIndex((j) => j.id === value.id), was = i >= 0 && S.jobs[i].status;
      if (i < 0) S.jobs.push(value); else { S.jobs[i] = value; if (was !== value.status && value.status === "queued") S.jobs.push(S.jobs.splice(i, 1)[0]); }
      later();
    } else if (kind === "gone") { S.jobs = S.jobs.filter((j) => j.id !== value); later(); }
    else if (kind === "engine") { S.engine = value; drawBanner(); drawNav(); if ($("settings").open) drawSettings(); }
    else if (kind === "separator") { haveStems(value); }
    else if (kind === "login") heardLogin(value);
    else if (kind === "looking") shotsGo(value);
    else if (kind === "self") { const was = S.self.ready; S.self = value; drawSelf(was); }
    else if (kind === "settings") applySettings(value);
    else if (kind === "frame") { S.frame = value; drawFrame(); }
    else if (kind === "reading") { reading = value; turn("conv"); show(); }
    else if (kind === "files") addFiles(value);
  };
}
(async () => {
  const logo = async (left) => { try { const r = await fetch("logo.svg"); if (!r.ok) throw 0; $("logo").innerHTML = await r.text(); } catch { if (left) setTimeout(logo, 400, left - 1); } };
  logo(5);
  for (let left = 5; (S = await api("state")).error?.off && left; left--) await new Promise((r) => setTimeout(r, 400));  // one lost answer must not leave an empty window
  if (S.error) { document.body.textContent = ""; document.body.append(h("div.begin", {}, h("h1", {}, "เปิดจากไอคอน Universal Downloader"), h("p", {}, "หน้านี้ใช้ได้เฉพาะเมื่อเปิดผ่านโปรแกรม"))); return; }
  spec = { format: "mp4", quality: 0, ...S.settings.last }; delete spec.kind; if (!kindOf(spec.format)) spec.format = "mp4"; perKind[kindOf(spec.format)] = spec.format;
  const last = S.settings.convLast || {}, kind = kindIn(INTO, last.format); if (kind) { desks.conv.spec = { ...last }; desks.conv.perKind[kind] = last.format; }
  drawFrame(); applySettings(S.settings); show(); drawBanner(); drawSelf(); if (S.self.fresh) toast(`อัปเดตเป็นเวอร์ชัน ${S.version} แล้ว`, S.self.notes.length ? "ดูว่ามีอะไรใหม่" : "", () => openSettings("engine")); else if (S.self.back) toast(`เวอร์ชัน ${S.self.back} เปิดไม่ขึ้น จึงกลับมาใช้เวอร์ชันเดิมให้`); listen(); $("links").focus();
})();