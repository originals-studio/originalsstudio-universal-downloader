"use strict";
/* ---- the song bar by bar: which chord each bar holds, a loop of whole bars, and markers on its beats.
   Loaded before app.js; everything here is called from there. */
const CHORD = { "": [0, 4, 7], m: [0, 3, 7], 7: [0, 4, 7, 10], maj7: [0, 4, 7, 11], m7: [0, 3, 7, 10], dim: [0, 3, 6], sus4: [0, 5, 7], aug: [0, 4, 8] };
const mod12 = (n) => ((n % 12) + 12) % 12;
const noteOf = (k, n) => (k ? NOTE_IN(k, mod12(n)) : NOTE[mod12(n)]);
const plainly = (s) => s.replace(/♯/g, "#").replace(/♭/g, "b");
const ringChord = ([root, kind]) => ring([48 + root, ...CHORD[kind].map((n) => 60 + root + n)], 0, 1.8, 0.24);
/** The key as it will sound in the file that comes out. */
const keyNow = (d) => { const { key } = songBase(d), s = canChange() ? song.shift || 0 : 0; return key && [mod12(key[0] + s), key[1]]; };

/** The beats and bars of a song at the tempo that was chosen, with the one where it was put: {beats: [[second, 1 to 4]], bars: [{t, end, full, chords: [[place 0 to 1, root, kind]]}], used: [[root, kind]]}. */
function songGrid(d) {
  const f = d.song, bpm = songBase(d).bpm; if (!(f?.beats?.length > 8) || !bpm) return null;
  const one = song.one || 0, key = bpm + "/" + one; if (d.grid?.key === key) return d.grid;
  const T = f.beats, gaps = T.slice(1).map((t, i) => t - T[i]).sort((a, b) => a - b), r = (bpm * gaps[gaps.length >> 1]) / 60; let at;
  const first = Math.max(0, f.place.indexOf(1));
  if (Math.abs(r - 1) < 0.06) at = T.map((t, i) => [t, f.place[i]]);
  else if (Math.abs(r - 2) < 0.12) at = T.flatMap((t, i) => { const p = ((f.place[i] - 1) * 2) % 4; return [[t, p + 1], ...(i + 1 < T.length ? [[(t + T[i + 1]) / 2, p + 2]] : [])]; });
  else if (Math.abs(r - 0.5) < 0.03) { at = []; for (let i = first % 2; i < T.length; i += 2) at.push([T[i], ((((i - first) / 2) % 4) + 4) % 4 + 1]); }
  else {  // another tempo altogether: even steps from the first one that was heard
    const step = 60 / bpm, t0 = T[first], back = Math.floor((t0 + 0.01) / step); at = [];
    for (let i = -back; t0 + i * step < Math.min(d.duration, T[T.length - 1] + 0.5); i++) at.push([Math.max(0, t0 + i * step), ((i % 4) + 4) % 4 + 1]);
  }
  if (one) at = at.map(([t, p]) => [t, ((p - 1 - one + 8) % 4) + 1]);
  const turns = f.chords.map(([i, root, kind], n) => [n ? T[i] : -1, root, kind]), bars = [], step = 60 / bpm;
  at.forEach(([t, p], i) => { if (p === 1 || !bars.length) bars.push({ t, n: 0, beats: 0 }); bars[bars.length - 1].beats++; });
  let no = 0, c = 0; const spent = new Map();
  bars.forEach((b, i) => {
    b.end = i + 1 < bars.length ? bars[i + 1].t : Math.min(d.duration, b.t + 4 * step); b.full = b.beats === 4; b.n = i || b.full ? ++no : 0; b.chords = [];
    while (c + 1 < turns.length && turns[c + 1][0] <= b.t + step * 0.3) c++;
    for (let j = c; j < turns.length && (j === c || turns[j][0] < b.end - step * 0.3); j++) {
      const from = j === c ? b.t : turns[j][0], to = Math.min(b.end, turns[j + 1]?.[0] ?? b.end); if (turns[j][1] < 0) { if (j === c) b.chords.push([0, -1, ""]); continue; }
      b.chords.push([(from - b.t) / (b.end - b.t), turns[j][1], turns[j][2]]); const k = turns[j][1] + "," + turns[j][2]; spent.set(k, (spent.get(k) || 0) + Math.max(0, to - from));
    }
  });
  const used = [...spent].sort((a, b) => b[1] - a[1]).filter(([, s]) => s > step * 1.5).map(([k]) => { const [root, kind] = k.split(","); return [Number(root), kind]; });
  return (d.grid = { key, beats: at, bars, used, step, turns });
}
const barAt = (g, t) => { let a = 0, z = g.bars.length - 1; while (a < z) { const m = (a + z + 1) >> 1; if (g.bars[m].t <= t + 0.02) a = m; else z = m - 1; } return a; };
const chordAt = (g, t) => { let c = g.turns[0]; for (const x of g.turns) { if (x[0] > t + 0.05) break; c = x; } return c && c[1] >= 0 ? [c[1], c[2]] : null; };

/* ---- the key for Auto-Tune, said so that it can be set without knowing any theory */
const SAME_KEY = { "C♯": "D♭", "D♯": "E♭", "F♯": "G♭", "G♯": "A♭", "A♯": "B♭" }, TWIN = { ...SAME_KEY, ...Object.fromEntries(Object.entries(SAME_KEY).map(([a, b]) => [b, a])) };
function autoTune(d) {
  const k = keyNow(d), f = d.song; if (!k) return null;
  const name = (k[1] ? MIN : MAJ)[k[0]], sib = k[1] ? [mod12(k[0] + 3), false] : [mod12(k[0] + 9), true], sibling = `${(sib[1] ? MIN : MAJ)[sib[0]]} ${sib[1] ? "Minor" : "Major"}`, doubt = f && !f.none && !f.sure && !song.key && !d.told?.key;
  return h("div.tune", { "data-k": "tune", role: "group", "aria-label": `ตั้ง Auto-Tune เป็น Key ${name} Scale ${k[1] ? "Minor" : "Major"}` }, icon("mic"), h("b", {}, "ตั้ง Auto-Tune"),
    h("span", {}, h("small", {}, "Key"), h("strong", {}, name), TWIN[name] && h("small", { title: "โน้ตเดียวกัน บางปลั๊กอินเขียนแบบนี้" }, "หรือ " + TWIN[name])), h("span", {}, h("small", {}, "Scale"), h("strong", {}, k[1] ? "Minor" : "Major")),
    h("p", {}, doubt ? "ยังไม่แน่ใจคีย์นี้ ลองร้องทับดูก่อน" : `หรือ ${sibling} ได้โน้ตชุดเดียวกัน`));
}

/* ---- the lane: bars that pass under a needle while the song plays */
const BAR = 104;
let laneId = 0, heard = { t: 0, at: 0 }, shownAt = 0, laneDrag = null, laneNow = "";
/** Where the play is right now. YouTube tells it four times a second; between those it is worked out. */
function playTime() {
  const v = $("player"); if (v?.nodeName === "VIDEO") return v.currentTime;
  return cued != null ? cued : heard.t + Math.min(0.7, (performance.now() - heard.at) / 1000);
}
function laneHeard(t) { heard = { t, at: performance.now() }; laneRun(); }
function laneRun() { if (!laneId && playing && !resting) laneId = requestAnimationFrame(laneStep); }
function laneStep() {
  laneId = 0; const d = single(); if (!d || !playing || resting || now === null) return;
  const t = playTime(), off = t - shownAt; shownAt = Math.abs(off) > 0.3 || $("player")?.nodeName === "VIDEO" ? t : Math.max(shownAt, shownAt + 1 / 60 + (off - 1 / 60) * 0.12);
  if (song.loop && looped(d) && cued == null && shownAt >= trim[1] - 0.015 && shownAt < trim[1] + 1) { goTo(trim[0]); shownAt = trim[0]; }
  if (cued == null) flag(shownAt); laneShow(shownAt); laneId = requestAnimationFrame(laneStep);
}
/** Put the bar that holds second t under the needle, and light what sounds there. */
function laneShow(t) {
  const d = single(), run = $("reel")?.firstChild, g = run && d && songGrid(d); if (!g) return;
  const i = barAt(g, t), b = g.bars[i], part = Math.min(1, Math.max(0, (t - b.t) / (b.end - b.t || 1))), x = calm.matches ? i : i + part;
  run.style.transform = `translate3d(${(-x * BAR).toFixed(2)}px,0,0)`;
  let j = 0; b.chords.forEach((c, n) => { if (c[0] <= part + 0.01) j = n; }); const tag = i + ":" + j; if (tag === laneNow) return; laneNow = tag;
  run.querySelectorAll(".on").forEach((e) => e.classList.remove("on")); const cell = run.children[i], c = b.chords[j]; cell?.classList.add("on"); cell?.querySelectorAll("b")[j]?.classList.add("on");
  const k = keyNow(d), s = canChange() ? song.shift || 0 : 0, name = c && c[1] >= 0 ? noteOf(k, c[1] + s) + c[2] : "", reel = $("reel"); reel.setAttribute("aria-valuenow", String(b.n)); reel.setAttribute("aria-valuetext", `ห้อง ${b.n} ${name ? "คอร์ด " + name : "ไม่มีคอร์ด"}`);
  $("chordNow").replaceChildren(h("b", {}, name ? [noteOf(k, c[1] + s), c[2] && h("small", {}, c[2])] : "–"), h("span", {}, b.n ? `ห้อง ${b.n}` : "ก่อนห้อง 1"));
  const on = c && c[1] >= 0 ? CHORD[c[2]].map((n) => mod12(c[1] + s + n)) : []; document.querySelectorAll(".piano button").forEach((e) => e.classList.toggle("now", on.includes(mod12(Number(e.dataset.k.slice(1))))));
}
const laneRest = (t) => { shownAt = t; laneNow = ""; laneShow(t); };
function drawLane() {
  const el = $("lane"), d = single(); if (!el || !d) return; const g = songGrid(d), wait = !d.song && d.finding, k = keyNow(d), s = canChange() ? song.shift || 0 : 0;
  el.hidden = !g && !wait; $("loops")?.replaceWith(loopSeg(d)); if (el.hidden) return; el.classList.toggle("wait", !g);
  if (!g) return el.replaceChildren(h("div.now", {}, h("b.shiny", {}, "กำลังฟังคอร์ด")), h("div.bar"));
  const sign = [g.key, s, k, song.loop && trim, d.song.clear].join("|"); if (el.dataset.sign === sign) return; el.dataset.sign = sign;
  const inside = song.loop && looped(d) ? (b) => b.t > trim[0] - 0.05 && b.end < trim[1] + 0.05 : () => false; let was = "";
  const cells = g.bars.map((b, i) => h("div.cell" + (inside(b) ? ".in" : "") + (b.chords.length > 2 ? ".many" : ""), { "data-i": i }, h("i", {}, b.n || ""), b.chords.map(([at, root, kind]) => { const name = root < 0 ? "–" : noteOf(k, root + s), same = name + kind === was; was = name + kind; return h("b" + (same ? ".same" : ""), { style: { left: at * 100 + "%" } }, name, kind && h("small", {}, kind)); })));
  const go1 = (t, start) => { goTo(Math.max(0, t)); laneRest(t); if (start && !playing) playOrPause(); };
  const spot = (x) => { const i = Math.min(g.bars.length - 1, Math.max(0, Math.floor(x))), b = g.bars[i]; return b.t + Math.min(1, Math.max(0, x - i)) * (b.end - b.t); };
  const pos = (t) => { const i = barAt(g, t), b = g.bars[i]; return i + Math.min(1, Math.max(0, (t - b.t) / (b.end - b.t || 1))); };
  let rolled = 0;
  const reel = h("div.reel", { id: "reel", tabindex: "0", role: "slider", "aria-label": "คอร์ดทีละห้อง", "aria-valuemin": "0", "aria-valuemax": String(g.bars[g.bars.length - 1].n), title: "กดที่ห้องเพื่อฟังจากตรงนั้น ลากเพื่อเลื่อนดู",
    onpointerdown: (e) => { if (e.button) return; e.currentTarget.setPointerCapture(e.pointerId); laneDrag = { x: e.clientX, from: pos(shownAt), cell: e.target.closest(".cell"), moved: false, at: shownAt }; if (!playing || resting) return; },
    onpointermove: (e) => { if (!laneDrag) return; const by = e.clientX - laneDrag.x; if (Math.abs(by) > 4) laneDrag.moved = true; if (!laneDrag.moved) return; cancelAnimationFrame(laneId); laneId = 0; laneDrag.at = spot(Math.min(g.bars.length - 0.01, Math.max(0, laneDrag.from - by / BAR))); laneNow = ""; shownAt = laneDrag.at; laneShow(shownAt); flag(shownAt); },
    onpointerup: () => { const w = laneDrag; laneDrag = null; if (!w) return; if (w.moved) return go1(w.at); if (w.cell) go1(g.bars[w.cell.dataset.i].t, true); }, onpointercancel: () => { laneDrag = null; laneRun(); },
    onkeydown: (e) => { const by = { ArrowLeft: -1, ArrowDown: -1, ArrowRight: 1, ArrowUp: 1, PageDown: -4, PageUp: 4, Home: -1e9, End: 1e9 }[e.key]; if (e.key === "Enter") { e.preventDefault(); return go1(g.bars[barAt(g, shownAt)].t, true); } if (!by || e.ctrlKey || e.metaKey) return; e.preventDefault(); go1(g.bars[Math.min(g.bars.length - 1, Math.max(0, barAt(g, shownAt) + by))].t); } }, h("div.run", {}, cells), h("div.needle"));
  reel.addEventListener("wheel", (e) => { e.preventDefault(); const t = spot(Math.min(g.bars.length - 0.01, Math.max(0, pos(shownAt) + (e.deltaY + e.deltaX) / (BAR * 2.5)))); laneRest(t); clearTimeout(rolled); rolled = setTimeout(() => goTo(t), 140); }, { passive: false });
  el.replaceChildren(h("div.now", { id: "chordNow" }), reel, h("div.sides", {}, h("button.soft", { title: "ถ้าห้องเริ่มผิดจังหวะ กดเพื่อเลื่อนบีตแรกของห้องไปหนึ่งบีต", onclick: () => { song.one = ((song.one || 0) + 1) % 4; if (song.loop) loopTo(song.loop); drawSong(); } }, "ย้ายบีต 1"), !d.song.clear && h("small", { title: "เพลงนี้ฟังคอร์ดได้ไม่ชัด เช่น มีเสียงพูดหรือกลองเยอะ" }, "คอร์ดอาจคลาดเคลื่อน")));
  laneNow = ""; const t = cued ?? (playing ? shownAt : null) ?? trim?.[0] ?? 0; laneRest(t);
}

/* ---- a loop: so many whole bars, cut where they begin and joined to go round without a seam */
const LOOPS = [4, 8, 16], LOSSLESS = ["wav", "aiff", "flac", "alac"];
const looped = (d) => !!song.loop && !!trim && songOpen(d) && !!songGrid(d);
const runsOf = (g, n) => g.bars.map((b, i) => i).filter((i) => i + n <= g.bars.length && g.bars.slice(i, i + n).every((b) => b.full));
/** Where a loop of n bars begins when nothing was pointed at: the first part that is as loud as the song gets, on a phrase of four. */
function loopFrom(d, g, n) {
  const can = runsOf(g, n), P = d.peaks?.[2]; if (!can.length) return -1;
  const here1 = song.loop && trim ? trim[0] : cued ?? (playing && now !== null ? now : null);
  if (here1 != null) { const i = barAt(g, here1 + 0.05); return can.reduce((a, b) => (Math.abs(b - i) < Math.abs(a - i) ? b : a)); }
  const four = can.filter((i) => (i - can[0]) % 4 === 0); if (!P?.length) return four[0];
  const loud = four.map((i) => { const a = Math.floor((g.bars[i].t / d.duration) * P.length), z = Math.max(a + 1, Math.floor((g.bars[i + n - 1].end / d.duration) * P.length)); let sum = 0; for (let j = a; j < z; j++) sum += P[j] || 0; return sum / (z - a); }), top = Math.max(...loud);
  return four[loud.findIndex((v) => v >= top * 0.9)];
}
function loopTo(n) {
  const d = single(), g = d && songGrid(d); if (!g) return;
  if (!n) { song.loop = 0; trim = null; }
  else {
    const i = loopFrom(d, g, n); if (i < 0) return toast(`เพลงนี้ไม่มี ${n} ห้องติดกัน`);
    trim = [g.bars[i].t, g.bars[i + n - 1].end]; song.loop = n; if (cued != null && (cued < trim[0] || cued >= trim[1])) cued = null;
    if (!LOSSLESS.includes(spec.format)) { const was = spec.format; choose("wav"); toast("เปลี่ยนเป็น WAV เพื่อให้ลูปต่อกันสนิท", `ใช้ ${label(was)}`, () => choose(was)); }
    if (playing && now !== null && (now < trim[0] || now >= trim[1])) goTo(trim[0]); else if (!playing) laneRest(trim[0]);
  }
  placeTrim(); drawSong(); drawWill();
}
/** The chosen part is a loop and was pushed along: it goes by whole bars. */
function loopSlide(d, t) {
  const g = songGrid(d), can = runsOf(g, song.loop); let best = can[0]; for (const i of can) if (Math.abs(g.bars[i].t - t) < Math.abs(g.bars[best].t - t)) best = i;
  return [g.bars[best].t, g.bars[best + song.loop - 1].end];
}
function loopSeg(d) {
  const g = songOpen(d) && songGrid(d); if (!g || !canChange() && spec.format !== "orig") return h("div", { id: "loops", hidden: true });
  const on = looped(d) ? song.loop : 0, box = seg("loops", [["0", "ปิด"], ...LOOPS.filter((n) => runsOf(g, n).length).map((n) => [String(n), String(n)])], String(on), (v) => Number(v) !== on && loopTo(Number(v)), "ทำลูปกี่ห้อง");
  return h("div.loops", { id: "loops", title: "ตัดตรงจังหวะ ได้ไฟล์ที่เล่นวนต่อกันสนิท ตัวอย่างในนี้อาจสะดุดนิดหน่อยตอนวน แต่ไฟล์จริงไม่สะดุด" }, h("span", {}, "ลูป"), box, h("span", {}, "ห้อง"));
}

/* ---- markers on the beats, for cutting pictures to the song */
const EVERY = [["beat", "ทุกบีต"], ["bar", "ทุกห้อง"], ["bars4", "ทุก 4 ห้อง"], ["chord", "ทุกครั้งที่เปลี่ยนคอร์ด"]], FRAMES = ["23.976", "24", "25", "29.97", "30", "50", "59.94", "60"];
const HOW = { premiere: "ใน Premiere: File > Import เลือกไฟล์ .xml แล้วเปิดซีเควนซ์ที่ได้ มีมาร์กเกอร์พร้อมเพลง", resolve: "ใน DaVinci: คลิกขวาที่ไทม์ไลน์ใน Media Pool > Timelines > Import > Timeline Markers from EDL ไทม์ไลน์ต้องเริ่มที่ 01:00:00:00" };
/** What the markers are made from: every beat of the song, and each chord where it begins. own: the song as it is, whatever is being changed here. */
function marksWant(d, own) {
  const g = songGrid(d); if (!g) return null; const k = own ? songBase(d).key : keyNow(d), s = own || !canChange() ? 0 : song.shift || 0; let was = null;
  const at = g.beats.map(([t, p]) => { const c = chordAt(g, t), name = c ? plainly(noteOf(k, c[0] + s) + c[1]) : ""; const fresh = name && name !== was; was = name || was; return fresh ? [t, p, name] : [t, p]; });
  return { ...S.settings.marks, at };
}
async function onlyMarks(d) {
  const b = $("onlyMarks"); if (b) b.disabled = true; const r = await run("marks", { url: d.url, title: d.title, want: marksWant(d, true), duration: d.duration }); if ($("onlyMarks")) $("onlyMarks").disabled = false;
  if (!r.error) toast(r.files.length > 1 ? `ได้มาร์กเกอร์ ${r.files.length} ไฟล์` : "ได้ไฟล์มาร์กเกอร์แล้ว", "เปิดโฟลเดอร์", () => run("reveal", { path: r.files[0].path }));
}
function marksBox(d) {
  const m = S.settings.marks, put = async (x) => { await save({ marks: { ...m, ...x } }); drawSong(); }, pick = (name, key, opts) => h("select", { "data-k": key, "aria-label": name, title: name, onchange: (e) => put({ [key]: e.target.value }) }, opts.map(([v, t]) => h("option", { value: v, selected: m[key] === v }, t)));
  return h("div.marks", { "data-k": "marks" }, seg("to", [["premiere", "Premiere"], ["resolve", "DaVinci"]], m.to, (v) => put({ to: v }), "โปรแกรมตัดต่อ"), h("div", {}, pick("มาร์กตรงไหน", "every", EVERY), pick("เฟรมเรตของไทม์ไลน์", "fps", FRAMES.map((f) => [f, f + " fps"]))),
    h("p.dim", {}, HOW[m.to]), h("button.soft", { id: "onlyMarks", title: "ของทั้งเพลงตามต้นฉบับ", onclick: () => onlyMarks(d) }, "เอาแค่มาร์กเกอร์ ไม่โหลดเพลง".replace("โหลดเพลง", d.local ? "แปลงไฟล์" : "โหลดเพลง")));
}
