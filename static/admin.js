// Admin dashboard charts - plain SVG, no libraries.
(function () {
  var data = JSON.parse(document.getElementById("chart-data").textContent);
  var NS = "http://www.w3.org/2000/svg";
  var SERIES = [
    { key: "home", label: "Seva at Home", color: "var(--home)" },
    { key: "sh", label: "SH (Satsang Hall)", color: "var(--sh)" }
  ];
  var GAP = 2;      // surface gap between stacked segments / bars
  var RADIUS = 4;   // rounded data-end

  function el(name, attrs, parent) {
    var n = document.createElementNS(NS, name);
    for (var k in attrs) n.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(n);
    return n;
  }
  function hm(h) {
    var m = Math.round(h * 60), hh = Math.floor(m / 60), mm = m % 60;
    return hh + "h " + String(mm).padStart(2, "0") + "m";
  }
  function niceMax(v) {
    if (v <= 0) return 1;
    var p = Math.pow(10, Math.floor(Math.log10(v))), n = v / p;
    return (n <= 1 ? 1 : n <= 2 ? 2 : n <= 5 ? 5 : 10) * p;
  }
  // Rect with only the data-end rounded (top for columns, right for bars).
  function endRoundedPath(x, y, w, h, end) {
    var r = Math.min(RADIUS, end === "top" ? h : w, end === "top" ? w / 2 : h / 2);
    if (end === "top") {
      return "M" + x + "," + (y + h) + "V" + (y + r) + "Q" + x + "," + y + " " + (x + r) + "," + y +
        "H" + (x + w - r) + "Q" + (x + w) + "," + y + " " + (x + w) + "," + (y + r) + "V" + (y + h) + "Z";
    }
    return "M" + x + "," + y + "H" + (x + w - r) + "Q" + (x + w) + "," + y + " " + (x + w) + "," + (y + r) +
      "V" + (y + h - r) + "Q" + (x + w) + "," + (y + h) + " " + (x + w - r) + "," + (y + h) + "H" + x + "Z";
  }
  function segments(d) { return SERIES.filter(function (s) { return d[s.key] > 0; }); }

  function tooltip(host) {
    var tip = document.createElement("div");
    tip.className = "tip"; tip.hidden = true;
    host.appendChild(tip);
    return {
      show: function (title, d, evt) {
        var html = "<strong>" + title + "</strong>";
        SERIES.forEach(function (s) {
          html += '<div class="row"><span><span class="sw" style="background:' + s.color + '"></span>' +
            s.label + "</span><span>" + hm(d[s.key]) + "</span></div>";
        });
        html += '<div class="row"><span>Total</span><span><strong style="display:inline">' + hm(d.home + d.sh) + "</strong></span></div>";
        tip.innerHTML = html; tip.hidden = false;
        var box = host.getBoundingClientRect();
        var x = evt.clientX - box.left + 14, y = evt.clientY - box.top + 14;
        if (x + tip.offsetWidth > box.width) x = evt.clientX - box.left - tip.offsetWidth - 14;
        tip.style.left = Math.max(0, x) + "px"; tip.style.top = y + "px";
      },
      hide: function () { tip.hidden = true; }
    };
  }

  // ---------- Hours per day: stacked columns
  function drawDays(host, rows) {
    var total = rows.reduce(function (a, d) { return a + d.home + d.sh; }, 0);
    if (!total) { host.innerHTML = '<p class="viz-empty">No seva recorded in this range.</p>'; return; }
    var W = Math.max(300, host.clientWidth || 620), H = 260, m = { t: 10, r: 8, b: 26, l: 44 };
    var iw = W - m.l - m.r, ih = H - m.t - m.b;
    var max = niceMax(Math.max.apply(null, rows.map(function (d) { return d.home + d.sh; })));
    var band = iw / rows.length, bw = Math.min(24, Math.max(2, band - GAP));
    var svg = el("svg", { viewBox: "0 0 " + W + " " + H }, host);
    var tip = tooltip(host);

    for (var i = 0; i <= 4; i++) {
      var v = max * i / 4, y = m.t + ih - ih * i / 4;
      el("line", { x1: m.l, x2: W - m.r, y1: y, y2: y, "class": "grid" }, svg);
      el("text", { x: m.l - 8, y: y + 4, "text-anchor": "end" }, svg).textContent = v < 1 && v > 0 ? Math.round(v * 60) + "m" : (+v.toFixed(1)) + "h";
    }
    var every = Math.ceil(rows.length / 8);
    rows.forEach(function (d, i) {
      var x0 = m.l + band * i, cx = x0 + band / 2;
      if (i % every === 0 || i === rows.length - 1 && rows.length <= 8) {
        var dt = new Date(d.date + "T00:00:00");
        el("text", { x: cx, y: H - 8, "text-anchor": "middle" }, svg).textContent =
          dt.toLocaleDateString(undefined, { day: "numeric", month: "short" });
      }
      var hl = el("rect", { x: x0, y: m.t, width: band, height: ih, "class": "band-on", style: "opacity:0" }, svg);
      var base = m.t + ih, segs = segments(d);
      segs.forEach(function (s, k) {
        var h = ih * d[s.key] / max;
        var top = k === segs.length - 1;
        var gap = k > 0 ? GAP : 0;
        if (h - gap <= 0) return;
        el("path", { d: endRoundedPath(cx - bw / 2, base - h, bw, h - gap, top ? "top" : "none"), fill: s.color }, svg);
        base -= h;
      });
      var hit = el("rect", { x: x0, y: m.t, width: band, height: ih, "class": "hit" }, svg);
      var title = new Date(d.date + "T00:00:00").toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short", year: "numeric" });
      hit.addEventListener("mousemove", function (e) { hl.style.opacity = 1; tip.show(title, d, e); });
      hit.addEventListener("mouseleave", function () { hl.style.opacity = 0; tip.hide(); });
    });
  }

  // ---------- Hours by satsangi: horizontal stacked bars, value at the tip
  function drawPeople(host, rows) {
    if (!rows.length) { host.innerHTML = '<p class="viz-empty">No seva recorded in this range.</p>'; return; }
    rows = rows.slice(0, 15);
    var rowH = 30, bh = 18;
    var W = Math.max(280, host.clientWidth || 420), m = { t: 4, r: 64, b: 4, l: 112 };
    var H = m.t + m.b + rows.length * rowH, iw = W - m.l - m.r;
    var max = Math.max.apply(null, rows.map(function (d) { return d.home + d.sh; }));
    var svg = el("svg", { viewBox: "0 0 " + W + " " + H }, host);
    var tip = tooltip(host);
    el("line", { x1: m.l, x2: m.l, y1: m.t, y2: H - m.b, "class": "grid" }, svg);
    rows.forEach(function (d, i) {
      var y = m.t + i * rowH, cy = y + rowH / 2;
      var hl = el("rect", { x: 0, y: y, width: W, height: rowH, "class": "band-on", style: "opacity:0" }, svg);
      var name = d.name.length > 16 ? d.name.slice(0, 15) + "…" : d.name;
      el("text", { x: m.l - 8, y: cy + 4, "text-anchor": "end" }, svg).textContent = name;
      var x = m.l, segs = segments(d);
      segs.forEach(function (s, k) {
        var w = iw * d[s.key] / max, gap = k > 0 ? GAP : 0;
        if (w - gap > 0) {
          el("path", { d: endRoundedPath(x + gap, cy - bh / 2, w - gap, bh, k === segs.length - 1 ? "right" : "none"), fill: s.color }, svg);
        }
        x += w;
      });
      el("text", { x: x + 6, y: cy + 4, "class": "val" }, svg).textContent = hm(d.home + d.sh);
      var hit = el("rect", { x: 0, y: y, width: W, height: rowH, "class": "hit" }, svg);
      hit.addEventListener("mousemove", function (e) { hl.style.opacity = 1; tip.show(d.name, d, e); });
      hit.addEventListener("mouseleave", function () { hl.style.opacity = 0; tip.hide(); });
    });
    if (data.people.length > 15) {
      var p = document.createElement("p");
      p.className = "card-sub"; p.textContent = "Top 15 shown — see the table for everyone.";
      host.appendChild(p);
    }
  }

  function drawAll() {
    var a = document.getElementById("chart-days"), b = document.getElementById("chart-people");
    a.innerHTML = ""; b.innerHTML = "";
    drawDays(a, data.timeline);
    drawPeople(b, data.people);
  }
  drawAll();
  var t; window.addEventListener("resize", function () { clearTimeout(t); t = setTimeout(drawAll, 150); });
})();
