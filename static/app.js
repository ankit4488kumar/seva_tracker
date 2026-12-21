// Auto-insert dashes so the date password reads YYYY-MM-DD as you type.
document.querySelectorAll("[data-date-mask]").forEach(function (el) {
  el.addEventListener("input", function (e) {
    if (e.inputType && e.inputType.startsWith("delete")) return;
    var d = el.value.replace(/\D/g, "").slice(0, 8);
    var out = d.slice(0, 4);
    if (d.length > 4) out += "-" + d.slice(4, 6);
    if (d.length > 6) out += "-" + d.slice(6, 8);
    el.value = out;
  });
});

// Live seva clock.
var timer = document.getElementById("timer");
if (timer) {
  var s = timer.dataset.start;
  var start = new Date(s.replace(" ", "T"));
  var pad = function (n) { return String(n).padStart(2, "0"); };
  var tick = function () {
    var secs = Math.max(0, Math.floor((Date.now() - start.getTime()) / 1000));
    var h = Math.floor(secs / 3600), m = Math.floor((secs % 3600) / 60), x = secs % 60;
    timer.textContent = h + ":" + pad(m) + ":" + pad(x);
  };
  tick();
  setInterval(tick, 1000);
}
