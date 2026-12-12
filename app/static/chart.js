"use strict";
// Gemeinsame Diagramm-Bausteine für Verlauf (Hauptseite) und Betrachter-Seite (/ansicht)
window.DCChart = (() => {
  const PAL_LIGHT = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"];
  const PAL_DARK = ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"];
  const dark = () => matchMedia("(prefers-color-scheme: dark)").matches;
  const pal = () => dark() ? PAL_DARK : PAL_LIGHT;
  const css = v => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  const escH = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const fmtDur = s => s < 60 ? `${s} s` : s < 3600 ? `${Math.round(s / 60)} min` : s < 86400 ? `${(s / 3600).toFixed(1)} h` : `${(s / 86400).toFixed(1)} Tage`;
  const fmtNum = v => v == null ? "–" : Math.abs(v) >= 1000 ? v.toLocaleString("de-AT", {maximumFractionDigits: 1}) : v.toLocaleString("de-AT", {maximumFractionDigits: 3});

  // gemeinsame Zeitachse aus allen Serien
  function align(keys, series) {
    const ts = [...new Set(keys.flatMap(k => (series[k] || []).map(p => p[0])))].sort((a, b) => a - b);
    const idx = new Map(ts.map((t, i) => [t, i]));
    const cols = keys.map(k => { const a = new Array(ts.length).fill(null); (series[k] || []).forEach(([t, v]) => a[idx.get(t)] = v); return a; });
    return [ts.map(t => t / 1000), ...cols];
  }

  // Feld neben dem Mauszeiger mit Zeit und Wert je Kurve
  function tooltip(items) {
    let tt;
    return {hooks: {
      init: u => {
        tt = document.createElement("div");
        tt.className = "h-tt";
        tt.style.display = "none";
        u.over.append(tt);
        u.over.addEventListener("mouseleave", () => tt.style.display = "none");
      },
      setCursor: u => {
        const i = u.cursor.idx, l = u.cursor.left;
        if (i == null || l == null || l < 0) { tt.style.display = "none"; return; }
        let rows = "";
        items.forEach((s, j) => {
          if (!u.series[j + 1].show) return;
          rows += `<div class="r"><span class="sw" style="background:${s.color}"></span><span class="n">${escH(s.label)}</span><b>${fmtNum(u.data[j + 1][i])}</b></div>`;
        });
        tt.innerHTML = `<div class="t">${new Date(u.data[0][i] * 1000).toLocaleString("de-AT")}</div>` + rows;
        tt.style.display = "";
        const w = tt.offsetWidth, h = tt.offsetHeight, W = u.over.clientWidth;
        const x = l + 14 + w > W ? l - w - 14 : l + 14;
        const y = Math.max(0, Math.min(u.cursor.top - h / 2, u.over.clientHeight - h));
        tt.style.transform = `translate(${x}px,${y}px)`;
      },
    }};
  }

  /* render(box, {groups, series, start, end, onZoom, onReset, tall})
     groups: [{title, items: [{k, label, color}]}] – eine Karte pro Gruppe
     Rückgabe: Liste der uPlot-Objekte */
  function render(box, o) {
    box.innerHTML = "";
    const plots = [];
    const width = Math.max(300, box.clientWidth - 30);
    const ink = css("--muted") || "#666", grid = css("--line") || "#e3e6ea";
    o.groups.forEach(g => {
      const card = document.createElement("div");
      card.className = "card chart-card";
      if (g.title) card.innerHTML = `<h3>${escH(g.title)}</h3>`;
      box.append(card);
      const data = align(g.items.map(s => s.k), o.series);
      if (!data[0].length) { card.insertAdjacentHTML("beforeend", `<p class="muted">Keine Daten im gewählten Zeitraum.</p>`); return; }
      const opts = {
        width, height: o.groups.length > 1 ? 220 : 380,
        cursor: {drag: {x: true, y: false}, points: {size: 8}},
        legend: {show: true, live: true},
        scales: {x: {time: true, min: o.start, max: o.end}},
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
          ...g.items.map(s => ({label: s.label, stroke: s.color, width: 2, spanGaps: false, points: {show: false},
                                value: (u, v) => fmtNum(v)})),
        ],
        plugins: [tooltip(g.items)],
        hooks: {setSelect: [u => {
          if (u.select.width > 5 && o.onZoom) {
            const a = u.posToVal(u.select.left, "x"), b = u.posToVal(u.select.left + u.select.width, "x");
            u.setSelect({width: 0, height: 0}, false);
            o.onZoom(a, b);
          }
        }]},
      };
      const p = new uPlot(opts, data, card);
      if (o.onReset) p.over.ondblclick = o.onReset;
      plots.push(p);
    });
    return plots;
  }

  function csv(filename, head, keys, series) {
    const data = align(keys, series);
    const rows = data[0].map((t, i) => [new Date(t * 1000).toISOString(), ...keys.map((_, j) => data[j + 1][i] ?? "")].join(";"));
    const blob = new Blob(["﻿" + head.join(";") + "\n" + rows.join("\n")], {type: "text/csv"});
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob); a.download = filename; a.click();
  }

  return {PAL_LIGHT, PAL_DARK, dark, pal, fmtDur, fmtNum, align, render, csv};
})();
