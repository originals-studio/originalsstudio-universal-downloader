"use strict";
/* ---- a long clip taken apart into its shots. Loaded before app.js; everything here is called from there. */
const freshShot = () => ({ on: false, level: 50, pick: {}, out: ["clips"] });
let shot = freshShot(), shotAt = -1;
const canShot = (d) => !!d && d.duration > 0 && kindOf(spec.format) === "video" && tray.length === 1 && (d.local ? d.kind === "video" : d.qualities.length > 0);
const shotsOpen = (d) => shot.on && canShot(d);
const ratio = (r) => { const [a, b] = String(r).split("/").map(Number); return a / (b || 1); };
/** How sure a cut has to be: all to the left only the plainest, all to the right every doubtful one. */
const sureOf = (level) => 0.94 - (level / 100) * 0.84;
const OUTS = { clips: ["video", "คลิปทีละช็อต", "ไฟล์ละช็อต ตัดตรงเฟรม"], stills: ["still", "ภาพนิ่ง", "JPG ช็อตละภาพ"], board: ["board", "Moodboard", "ทุกช็อตในภาพเดียว"], list: ["cut", "ไทม์ไลน์", "Premiere และ DaVinci"] };

/** The shots as they stand: [{a, b: frames, pic, dark, on}], inside the part that was chosen. */
function shotList(d) {
  const r = d.shots; if (!r?.cuts) return null; const key = [shot.level, trim].join("|");
  if (r.key !== key) {
    const fps = ratio(r.fps), from = trim ? Math.round(trim[0] * fps) : 0, to = trim ? Math.round(trim[1] * fps) : r.frames, sure = sureOf(shot.level), all = [], edges = [0, ...r.cuts.map((c) => c[0]), r.frames]; let now1 = null;
    for (let i = 0; i + 1 < edges.length; i++) {  // the pieces between all cuts, joined again where a cut is not sure enough
      if (!i || r.cuts[i - 1][1] >= sure) { now1 = { a: edges[i], b: edges[i + 1], pic: i, most: 0 }; all.push(now1); } now1.b = edges[i + 1];
      if (edges[i + 1] - edges[i] > now1.most) { now1.most = edges[i + 1] - edges[i]; now1.pic = i; }
    }
    r.list = all.map((s) => ({ ...s, a: Math.max(s.a, from), b: Math.min(s.b, to) })).filter((s) => s.b - s.a >= Math.min(3, r.frames)).map((s) => ({ ...s, t: s.a / fps, end: s.b / fps, dark: r.dark.reduce((n, [x, y]) => n + Math.max(0, Math.min(s.b, y) - Math.max(s.a, x)), 0) / (s.b - s.a) >= 0.8 })); r.key = key;
  }
  for (const s of r.list) s.on = shot.pick[s.a] ?? !s.dark;
  return r.list;
}
const shotsChosen = (d) => (shotList(d) || []).filter((s) => s.on);
/** What the download is told; nothing when it cannot be done yet. */
function shotSpec(d) {
  if (!shot.out.length) return void toast("เลือกก่อนว่าอยากได้ไฟล์แบบไหน");
  if (d.shots?.none) return { auto: true, out: shot.out };
  const cut = shotsChosen(d).map((s) => [s.a, s.b]); return cut.length ? { cut, fps: d.shots.fps.includes("/") ? d.shots.fps : d.shots.fps + "/1", out: shot.out } : void toast("เลือกอย่างน้อยหนึ่งช็อต");
}
function shotsButton(d) { return h("button.soft.cutter", { id: "cutter", hidden: !canShot(d), "aria-pressed": String(!!shot.on), title: "หาจุดเปลี่ยนช็อตให้เอง แล้วแยกเป็นคลิป ภาพนิ่ง หรือ Moodboard", onclick: () => openShots(!shot.on) }, icon("board"), h("span", {}, "แบ่งเป็นช็อต")); }
function openShots(on) { if (!on) stopShots(); shot.on = on; drawStage(); drawMake(); if (on) { findShots(single()); play($("shots"), [{ opacity: 0, transform: "translateY(10px)" }, { opacity: 1, transform: "none" }], { duration: 320 }); } }
function stopShots() { const d = single(); if (d?.cutting) { d.cutting = null; api("shots", { url: d.url, stop: true }); } }
async function findShots(d) {
  if (!d || d.shots || d.cutting) return; const mine = (d.cutting = { pct: 0 }); d.cutFail = ""; drawShots();
  let r; do { r = await api("shots", { url: d.url }); if (r?.busy) await new Promise((ok) => setTimeout(ok, 700)); } while (r?.busy && d.cutting === mine);
  if (d.cutting !== mine) return; d.cutting = null; if (r.error) d.cutFail = r.error.msg; else d.shots = r;
  if (r.sheet && !d.boards?.length) d.boards = [{ ...r.sheet, urls: [own(r.pics)], from: [0, ...r.cuts.map((c) => c[0] / ratio(r.fps))] }];  // the site gave no pictures of the clip: now there are
  if (single() !== d) return; drawShots(); drawWill(); filmAgain(); placeTrim(); if (d.shots?.cuts) arrive(document.querySelectorAll(".shotbox .tile"), 16, 8);
}
function shotsGo({ url, pct }) { const d = single(); if (!d?.cutting || d.url !== url) return; d.cutting.pct = Math.max(d.cutting.pct, pct); const m = $("shotsPct"); if (m) { m.style.transform = `scaleX(${d.cutting.pct / 100})`; $("shotsSay").textContent = shotsSay(d); } }
const shotsSay = (d) => (d.cutting.pct > 0 ? `กำลังหาจุดเปลี่ยนช็อต ${Math.floor(d.cutting.pct)}%` : "กำลังเปิดดูคลิป");

/** The play has come to t: the shot on screen is lit. */
function shotHeard(t) {
  const el = $("tiles"), d = single(); if (!el || !d) return; const list = shotList(d); if (!list) return; const i = list.findIndex((s) => t >= s.t - 0.02 && t < s.end - 0.02); if (i === shotAt) return;
  el.children[shotAt]?.classList.remove("on"); shotAt = i; el.children[i]?.classList.add("on"); if (i >= 0 && !resting && !el.matches(":hover")) el.children[i].scrollIntoView({ block: "nearest", behavior: calm.matches ? "auto" : "smooth" });
}
function drawShots() {
  const el = $("shots"), d = single(); if (!el || !d) return; shotAt = -1;
  const head = (...kids) => h("header", {}, kids, h("button.icon", { "aria-label": "เลิกแบ่งเป็นช็อต", title: "เลิกแบ่งเป็นช็อต", onclick: () => openShots(false) }, icon("x")));
  const flip = (k) => { shot.out = Object.keys(OUTS).filter((x) => shot.out.includes(x) !== (x === k)); drawShots(); drawWill(); };
  const outs = h("div.outs", { "data-k": "outs", role: "group", "aria-label": "อยากได้ไฟล์แบบไหน เลือกได้หลายอย่าง" }, Object.entries(OUTS).map(([k, [ic, name, more]]) => h("button", { "data-k": k, "aria-pressed": String(shot.out.includes(k)), onclick: () => flip(k) }, icon(ic), h("b", {}, name), h("span", {}, more))));
  if (d.cutFail) return swap(el, head(h("h2", {}, "หาช็อตไม่สำเร็จ")), h("div.wait1", { "data-k": "bad" }, h("p", {}, d.cutFail), h("button.soft", { onclick: () => findShots(d) }, "ลองใหม่")));
  if (!d.shots) return swap(el, head(h("h2", {}, "แบ่งเป็นช็อต")), h("div.wait1", { "data-k": "wait", role: "status" }, h("p", { id: "shotsSay" }, d.cutting ? shotsSay(d) : ""), h("div.meter1", {}, h("i", { id: "shotsPct", style: { transform: `scaleX(${(d.cutting?.pct || 0) / 100})` } }))));
  if (d.shots.none) return swap(el, head(h("h2", {}, "แบ่งเป็นช็อต")), h("div.wait1", { "data-k": "auto" }, h("p", {}, "คลิปนี้ดูล่วงหน้าไม่ได้ โปรแกรมจะหาจุดเปลี่ยนช็อตและแบ่งให้ตอนโหลด")), outs);
  const list = shotList(d), n = list.filter((s) => s.on).length, sheet1 = d.shots.sheet, pics = d.shots.pics && own(d.shots.pics), all = n === list.length;
  const tile = (s, i) => {
    const look = sheet1 && pics ? { backgroundImage: `url("${pics}")`, backgroundSize: `${sheet1.cols * 100}% ${sheet1.rows * 100}%`, backgroundPosition: `${sheet1.cols > 1 ? ((s.pic % sheet1.cols) / (sheet1.cols - 1)) * 100 : 0}% ${sheet1.rows > 1 ? (Math.floor(s.pic / sheet1.cols) / (sheet1.rows - 1)) * 100 : 0}%`, aspectRatio: `${sheet1.w} / ${sheet1.h}` } : { aspectRatio: "16 / 9" };
    return h("div.tile" + (s.on ? "" : ".off"), { "data-k": "s" + s.a },
      h("button.still", { style: look, "aria-label": `ช็อต ${i + 1} เริ่ม ${clockX(s.t)} ยาว ${clockX(s.end - s.t)} กดเพื่อดู`, title: "กดเพื่อดูช็อตนี้", onclick: () => { goTo(s.t + 0.01); if (!playing) playOrPause(); } }, h("span", {}, (s.end - s.t).toFixed(1) + "s")),
      h("input", { type: "checkbox", checked: s.on, "aria-label": `เอาช็อต ${i + 1}`, onchange: (e) => { shot.pick[s.a] = e.target.checked; drawShots(); drawWill(); drawRules(d); } }));
  };
  swap(el, head(h("h2", {}, `${list.length} ช็อต`), h("button.link", { "data-k": "all", onclick: () => { for (const s of list) shot.pick[s.a] = !all; drawShots(); drawWill(); drawRules(d); } }, all ? "ไม่เลือกเลย" : "เลือกทั้งหมด"), n < list.length && h("span.dim", {}, `เลือก ${n}`)),
    h("label.level", {}, h("span", {}, "แบ่งน้อย"), h("input", { id: "level", type: "range", min: "0", max: "100", step: "5", value: String(shot.level), "aria-label": "แบ่งละเอียดแค่ไหน", oninput: (e) => { shot.level = Number(e.target.value); drawShots(); drawWill(); drawRules(d); } }), h("span", {}, "แบ่งละเอียด")),
    h("div.tiles", { id: "tiles" }, list.map(tile)), outs);
  if (playing && now !== null) shotHeard(now);
}
/** What will come out of the shots. */
function shotWill(d, p) {
  const list = shotsChosen(d), auto = d.shots?.none, sum = list.reduce((n, s) => n + s.end - s.t, 0), names = { clips: label(spec.format), stills: "ภาพนิ่ง", board: "Moodboard", list: "ไทม์ไลน์" }, o = shot.out;
  return { n: list.length, ready: !!auto || (list.length > 0 && !d.cutting), size: auto ? 0 : o.includes("clips") || o.includes("list") ? p.size * ((o.includes("clips") ? Math.min(1, sum / d.duration) : 0) + (o.includes("list") && !d.local ? 1 : 0)) : 0,
    line: !o.length ? "ยังไม่ได้เลือกแบบไฟล์" : (auto ? "ทุกช็อต" : list.length ? `${list.length} ช็อต` : "") + (auto || list.length ? " " + (o.length > 2 ? `${o.length} แบบ` : o.map((k) => names[k]).join(" + ")) : ""), note: d.cutting ? "รอหาจุดเปลี่ยนช็อตก่อน" : o.includes("list") ? "ไทม์ไลน์ตัดไว้ทุกช็อตแล้ว เปิดใน Premiere หรือ DaVinci" : "" };
}
/** Lines on the strip: where the shots change, or the bars of the loop. */
function drawRules(d) {
  const cv = $("rules"); if (!cv) return; const k = devicePixelRatio || 1, W = Math.round(cv.clientWidth * k), H = Math.round(cv.clientHeight * k); if (!W || !H) return; cv.width = W; cv.height = H;
  const c = cv.getContext("2d"), x = (t) => (t / d.duration) * W, css = getComputedStyle(cv);
  if (shotsOpen(d) && d.shots?.cuts) {
    const list = shotList(d); c.fillStyle = css.getPropertyValue("--bed"); c.globalAlpha = 0.72; for (const s of list) if (!s.on) c.fillRect(x(s.t), 0, x(s.end - s.t), H);
    c.globalAlpha = 1; const tight = list.length > W / k / 10, w = Math.round((tight ? 1 : 2) * k) || 1, top = tight ? H - 9 * k : 0;  // so many that they would hide the picture: only at its foot
    if (tight) { c.fillRect(0, top, W, H - top); c.fillStyle = css.color; } for (const s of list.slice(1)) c.fillRect(Math.round(x(s.t) - w / 2), top, w, H - top);
  } else if (looped(d)) {
    const g = songGrid(d); c.fillStyle = css.color; for (const b of g.bars) if (b.t > trim[0] + 0.05 && b.t < trim[1] - 0.05) { c.globalAlpha = 0.5; c.fillRect(Math.round(x(b.t)), 0, Math.max(1, Math.round(k)), H); }
  }
}
