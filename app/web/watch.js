/* what goes wrong in the page is written in the program's log, so it can be found later */
(() => {
  const k = location.hash.slice(1) || sessionStorage.getItem("k") || ""; let left = 8;
  const tell = (what) => { if (left-- > 0) fetch("/api/oops", { method: "POST", headers: { "X-Token": k }, body: JSON.stringify({ what: String(what).slice(0, 900) }) }).catch(() => {}); };
  addEventListener("error", (e) => { if (e.message) tell(`${e.message} ${(e.filename || "").split("/").pop()}:${e.lineno}:${e.colno} ${e.error?.stack || ""}`); });
  addEventListener("unhandledrejection", (e) => tell(`promise: ${e.reason?.message || e.reason} ${e.reason?.stack || ""}`));
})();
