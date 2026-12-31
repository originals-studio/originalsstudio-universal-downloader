// The installer's pictures, drawn from the app's own start screen: node art.js OUT URL-OF-A-RUNNING-APP
const { chromium } = require("playwright"), fs = require("fs"), path = require("path"), [out, url] = process.argv.slice(2);
const logo = fs.readFileSync(path.join(__dirname, "../../app/web/logo.svg"), "utf8");
// the name stays where it is on every page; only the line under it and what is below change
const PAGES = {
  start: ["โหลดและแปลงวิดีโอ เพลง และภาพ ในไฟล์ที่ชัดที่สุด", "ติดตั้ง", "ไม่ต้องต่อเน็ตระหว่างติดตั้ง"],
  work: ["กำลังติดตั้ง รอสักครู่", "", ""],
  done: ["พร้อมใช้แล้ว เปิดครั้งต่อไปจาก Desktop หรือเมนู Start", "เปิดโปรแกรม", ""],
};
(async () => {
  const b = await chromium.launch();
  for (const s of [100, 125, 150, 175, 200]) {
    const c = await b.newContext({ viewport: { width: 720, height: 440 }, deviceScaleFactor: s / 100, reducedMotion: "reduce", colorScheme: "dark" }), p = await c.newPage();
    await p.goto(url); await p.waitForTimeout(1200);
    await p.addStyleTag({ content: `body > :not(.heat):not(#art) { visibility: hidden !important; } :root { --base: 26px !important; --ask: 40px !important; } .heat::after { display: none; }
      #art { position: fixed; inset: 0; z-index: 99; text-align: center; } #art > * { position: absolute; left: 0; right: 0; margin: 0; }
      #art div { top: 0; bottom: 0; background: radial-gradient(ellipse 330px 150px at 50% 47%, rgba(6,5,14,.78) 30%, transparent 100%), linear-gradient(transparent 48%, #0a0a0c 78%); }
      #art svg { width: 330px; height: auto; left: 195px; right: auto; top: 128px; color: #fff; } #art h1 { top: 229px; font: 500 30px/1.4 "Google Sans"; color: #fff; white-space: nowrap; }
      #art p { top: 284px; font-size: 15px; line-height: 24px; color: #c4c4cd; } #art small { bottom: 18px; font-size: 13px; color: #8f8f99; }
      #art b { left: 270px; right: auto; top: 332px; width: 180px; height: 46px; border-radius: 23px; background: #fff; color: #0b0b0d; font: 600 16px/46px "Google Sans"; } #art b.on { background: #d9d9e2; }
      #art i { left: 195px; right: 195px; top: 350px; height: 6px; background: #2c2c34; }` });
    await p.evaluate((logo) => { const a = document.createElement("div"); a.id = "art"; document.body.append(a); window.draw = ([t, go, foot], on) => { a.innerHTML = `<div></div>${logo}<h1>Universal Downloader</h1><p>${t}</p>${go ? `<b class="${on ? "on" : ""}">${go}</b>` : `<i></i>`}<small>${foot}</small>`;
        // the program's name is set as wide as the logo above it
        const h = a.querySelector("h1"), r = document.createRange(); r.selectNodeContents(h); h.style.letterSpacing = "0px"; const n = h.textContent.length - 1; h.style.letterSpacing = (330 - r.getBoundingClientRect().width) / n + "px"; h.style.textIndent = (330 - r.getBoundingClientRect().width) / n + "px"; }; }, logo);
    await p.evaluate(() => { window.draw(["ก A", "ข", "ค"]); return document.fonts.ready; }); await p.waitForTimeout(300);
    for (const [k, v] of Object.entries(PAGES)) {
      await p.evaluate(([v]) => window.draw(v), [v]); await p.waitForTimeout(150); await p.screenshot({ path: `${out}/${k}-${s}.png` });
      if (v[1]) { await p.evaluate(([v]) => window.draw(v, true), [v]); await p.waitForTimeout(150); await p.screenshot({ path: `${out}/${k}-on-${s}.png` }); }
    }
    await c.close();
  }
  await b.close();
})();
