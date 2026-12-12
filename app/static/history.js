"use strict";
// Verlauf / Datenbank-Viewer (uPlot)
(() => {
  // validierte Kategorienpalette, feste Reihenfolge (hell / dunkel)
  const PAL_LIGHT = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"];
  const PAL_DARK = ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"];
  const MAX_SERIES = 8;
  const dark = () => matchMedia("(prefers-color-scheme: dark)").matches;
  const css = v => getComputedStyle(document.documentElement).getPropertyValue(v).trim();

  let META = null, RANGE = 86400, SELECTED = [], COLOR = {}, PLOTS = [], LAST = null, TIMER = null, ZOOM = null;
  const key = (c, f) => `${c}\u0000${f}`;

  window.loadHistory = async function () {
    META = await api("/api/history/series");
    const sel = $("#hTarget");
    const prev = sel.value;
    sel.innerHTML = META.targets.map(t => `<option value="${t.id}">${esc(t.name)}</option>`).join("")
      || `<option value="">– keine Datenbank angelegt –</option>`;
    if (prev && META.targets.some(t => String(t.id) === prev)) sel.value = prev;
    renderVars();
    if (SELECTED.length) refresh();
  };

  function renderVars() {
    const q = $("#hFilter").value.toLowerCase();
    $("#hVars").innerHTML = META.connections.map(c => {
      const vars = c.variables.filter(v => !q || (c.connection + " " + v.name).toLowerCase().includes(q));
      if (!vars.length) return "";
      return `<h3>${esc(c.connection)}</h3>` + vars.map(v => {
        const k = key(c.connection, v.name), on = SELECTED.some(s => s.k === k);
        const col = on ? COLOR[k] : "transparent";
        return `<label><input type="checkbox" data-c="${esc(c.connection)}" data-m="${esc(v.measurement)}" data-f="${esc(v.name)}"${on ? " checked" : ""}>
          <span class="sw" style="background:${col}"></span>${esc(v.name)}</label>`;
      }).join("");
    }).join("") || `<p class="muted">Keine Variablen angelegt.</p>`;
    $$("#hVars input").forEach(i => i.onchange = () => {
      const k = key(i.dataset.c, i.dataset.f);
      if (i.checked) {
        if (SELECTED.length >= MAX_SERIES) { i.checked = false; $("#hInfo").textContent = `Maximal ${MAX_SERIES} Variablen gleichzeitig.`; return; }
        // Farbe hängt an der Variable, nicht an der Position: erste freie Farbe vergeben
        const used = new Set(SELECTED.map(s => COLOR[s.k]));
        const pal = dark() ? PAL_DARK : PAL_LIGHT;
        if (!COLOR[k] || used.has(COLOR[k])) COLOR[k] = pal.find(c => !used.has(c));
        SELECTED.push({k, c: i.dataset.c, m: i.dataset.m, f: i.dataset.f});
      } else {
        SELECTED = SELECTED.filter(s => s.k !== k);
      }
      renderVars();
      refresh();
    });
  }

  $("#hFilter").oninput = () => META && renderVars();
  $("#hTarget").onchange = () => refresh();
  $("#hSplit").onchange = () => LAST && draw(LAST);
  $$("#hRanges button").forEach(b => b.onclick = () => {
    $$("#hRanges button").forEach(x => x.classList.toggle("sel", x === b));
    RANGE = +b.dataset.r; ZOOM = null; refresh();
  });
  $("#hAuto").onchange = e => {
    clearInterval(TIMER);
    if (e.target.checked) TIMER = setInterval(() => !$("#view-history").classList.contains("hidden") && !ZOOM && refresh(), 15000);
  };

  async function refresh() {
    const target = +$("#hTarget").value;
    if (!target || !SELECTED.length) { PLOTS.forEach(p => p.destroy()); PLOTS = []; $("#hCharts").innerHTML = ""; LAST = null; return; }
    const end = ZOOM ? ZOOM[1] : Date.now() / 1000, start = ZOOM ? ZOOM[0] : end - RANGE;
    const width = Math.max(300, $("#hCharts").clientWidth || 900);
    $("#hInfo").textContent = "Lade …";
    // pro Verbindung eine Abfrage
    const groups = {};
    SELECTED.forEach(s => (groups[s.c + "\u0000" + s.m] ||= {c: s.c, m: s.m, f: []}).f.push(s.f));
    const series = {};
    let bucket = 0;
    try {
      await Promise.all(Object.values(groups).map(async g => {
        const r = await api("/api/history", {method: "POST", body: {target, connection: g.c, measurement: g.m, fields: g.f, start, end, points: Math.min(2000, Math.round(width / 1.5))}});
        bucket = r.bucket_s;
        for (const [f, pts] of Object.entries(r.series)) series[key(g.c, f)] = pts;
      }));
    } catch (e) { $("#hInfo").textContent = "Fehler: " + e.message; return; }
    LAST = {series, start, end, bucket};
    draw(LAST);
    const n = Object.values(series).reduce((a, p) => a + p.length, 0);
    $("#hInfo").textContent = `${n} Punkte · Mittelwert je ${fmtDur(bucket)} · Bereich mit der Maus aufziehen = Zoom, Doppelklick = zurück`;
  }

  const fmtDur = s => s < 60 ? `${s} s` : s < 3600 ? `${Math.round(s / 60)} min` : s < 86400 ? `${(s / 3600).toFixed(1)} h` : `${(s / 86400).toFixed(1)} Tage`;
  const fmtNum = v => v == null ? "–" : Math.abs(v) >= 1000 ? v.toLocaleString(undefined, {maximumFractionDigits: 1}) : v.toLocaleString(undefined, {maximumFractionDigits: 3});

  // gemeinsame Zeitachse aus allen Serien
  function align(keys, series) {
    const ts = [...new Set(keys.flatMap(k => (series[k] || []).map(p => p[0])))].sort((a, b) => a - b);
    const idx = new Map(ts.map((t, i) => [t, i]));
    const cols = keys.map(k => { const a = new Array(ts.length).fill(null); (series[k] || []).forEach(([t, v]) => a[idx.get(t)] = v); return a; });
    return [ts.map(t => t / 1000), ...cols];
  }

  function draw(d) {
    PLOTS.forEach(p => p.destroy()); PLOTS = [];
    const box = $("#hCharts"); box.innerHTML = "";
    const groups = $("#hSplit").checked ? SELECTED.map(s => [s]) : [SELECTED];
    const width = Math.max(300, box.clientWidth - 30);
    const ink = css("--muted") || "#666", grid = css("--line") || "#e3e6ea";
    groups.forEach(sel => {
      const card = document.createElement("div");
      card.className = "card chart-card";
      if (groups.length > 1 || sel.length === 1) card.innerHTML = `<h3>${esc(sel.map(s => s.c + " · " + s.f).join(", "))}</h3>`;
      box.append(card);
      const data = align(sel.map(s => s.k), d.series);
      const empty = data[0].length === 0;
      if (empty) { card.insertAdjacentHTML("beforeend", `<p class="muted">Keine Daten im gewählten Zeitraum.</p>`); return; }
      const opts = {
        width, height: groups.length > 1 ? 220 : 380,
        cursor: {drag: {x: true, y: false}, points: {size: 8}},
        legend: {show: sel.length > 1 || true, live: true},
        scales: {x: {time: true, min: d.start, max: d.end}},
        axes: [
          {stroke: ink, grid: {stroke: grid, width: 1}, ticks: {stroke: grid}, space: 70,
           values: (u, vals) => { const span = (u.scales.x.max - u.scales.x.min);
             return vals.map(v => { const dt = new Date(v * 1000);
               return span > 2 * 86400 ? dt.toLocaleDateString("de-AT", {day: "2-digit", month: "2-digit"}) + (span < 10 * 86400 ? " " + dt.toLocaleTimeString("de-AT", {hour: "2-digit", minute: "2-digit"}) : "")
                                       : dt.toLocaleTimeString("de-AT", {hour: "2-digit", minute: "2-digit"}); }); }},
          {stroke: ink, grid: {stroke: grid, width: 1}, ticks: {stroke: grid}, size: 60, values: (u, vals) => vals.map(fmtNum)},
        ],
        series: [
          {label: "Zeit", value: (u, v) => v == null ? "–" : new Date(v * 1000).toLocaleString("de-AT")},
          ...sel.map(s => ({label: s.f + (groups.length === 1 && new Set(sel.map(x => x.c)).size > 1 ? ` (${s.c})` : ""),
                            stroke: COLOR[s.k], width: 2, spanGaps: false, points: {show: false},
                            value: (u, v) => fmtNum(v)})),
        ],
        plugins: [tooltip(sel)],
        hooks: {setSelect: [u => {
          if (u.select.width > 5) {
            const a = u.posToVal(u.select.left, "x"), b = u.posToVal(u.select.left + u.select.width, "x");
            ZOOM = [a, b]; u.setSelect({width: 0, height: 0}, false); refresh();
          }
        }]},
      };
      const p = new uPlot(opts, data, card);
      p.over.ondblclick = () => { ZOOM = null; refresh(); };
      PLOTS.push(p);
    });
  }

  // Tooltip beim Überfahren: Zeit + Wert je Serie, folgt dem Cursor
  function tooltip(sel) {
    let tt;
    return {hooks: {
      init: u => {
        tt = document.createElement("div");
        tt.className = "h-tt";
        tt.style.display = "none";
        u.over.append(tt);
        u.over.addEventListener("mouseleave", () => tt.style.display = "none");
        u.over.addEventListener("mouseenter", () => tt.style.display = "");
      },
      setCursor: u => {
        const i = u.cursor.idx, l = u.cursor.left;
        if (i == null || l == null || l < 0) { tt.style.display = "none"; return; }
        const t = u.data[0][i];
        let rows = "";
        sel.forEach((s, j) => {
          const v = u.data[j + 1][i];
          if (!u.series[j + 1].show) return;
          rows += `<div class="r"><span class="sw" style="background:${COLOR[s.k]}"></span><span class="n">${esc(s.f)}</span><b>${fmtNum(v)}</b></div>`;
        });
        tt.innerHTML = `<div class="t">${new Date(t * 1000).toLocaleString("de-AT")}</div>` + rows;
        tt.style.display = "";
        const w = tt.offsetWidth, h = tt.offsetHeight, W = u.over.clientWidth;
        const x = l + 14 + w > W ? l - w - 14 : l + 14;
        const y = Math.max(0, Math.min(u.cursor.top - h / 2, u.over.clientHeight - h));
        tt.style.transform = `translate(${x}px,${y}px)`;
      },
    }};
  }

  $("#hCsv").onclick = () => {
    if (!LAST) return;
    const keys = SELECTED.map(s => s.k);
    const data = align(keys, LAST.series);
    const head = ["zeit", ...SELECTED.map(s => `${s.c}.${s.f}`)];
    const rows = data[0].map((t, i) => [new Date(t * 1000).toISOString(), ...keys.map((_, j) => data[j + 1][i] ?? "")].join(";"));
    const blob = new Blob([head.join(";") + "\n" + rows.join("\n")], {type: "text/csv"});
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob); a.download = "verlauf.csv"; a.click();
  };

  window.addEventListener("resize", () => { if (LAST && !$("#view-history").classList.contains("hidden")) draw(LAST); });
})();
