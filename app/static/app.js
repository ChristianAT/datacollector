"use strict";
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));

async function api(path, opts = {}) {
  const r = await fetch(path, {headers: {"Content-Type": "application/json"}, ...opts,
    body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined});
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.detail ? (typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail)) : r.statusText);
  return data;
}

let PLUGINS = {}, CONNS = [], STATUS = {}, SEL = null;

// ---------- Tabs ----------
$$(".tab").forEach(b => b.onclick = () => {
  $$(".tab").forEach(x => x.classList.toggle("active", x === b));
  $$(".view").forEach(v => v.classList.toggle("hidden", v.id !== "view-" + b.dataset.view));
  if (b.dataset.view === "influx") loadInflux();
});

// ---------- Formularfelder aus Plugin-Schema ----------
function fieldHtml(f, value) {
  const v = value ?? f.default ?? "";
  const help = f.help ? `<span class="help">${esc(f.help)}</span>` : "";
  const req = f.required ? " required" : "";
  let input;
  if (f.type === "select") {
    input = `<select name="${f.key}">${f.options.map(o => `<option${o == v ? " selected" : ""}>${esc(o)}</option>`).join("")}</select>`;
  } else if (f.type === "bool") {
    input = `<input type="checkbox" name="${f.key}"${v ? " checked" : ""}>`;
  } else {
    const t = f.type === "number" ? "number\" step=\"any" : f.type === "password" ? "password" : "text";
    input = `<input type="${t}" name="${f.key}" value="${esc(v)}"${req} autocomplete="off">`;
  }
  return `<label>${esc(f.label)}${f.required ? " *" : ""}${input}${help}</label>`;
}

function readFields(form, fields) {
  const out = {};
  for (const f of fields) {
    const el = form.elements[f.key];
    if (!el) continue;
    if (f.type === "bool") out[f.key] = el.checked;
    else if (f.type === "number") out[f.key] = el.value === "" ? null : Number(el.value);
    else out[f.key] = el.value;
  }
  return out;
}

const tagsToStr = t => Object.entries(t || {}).map(([k, v]) => `${k}=${v}`).join(", ");
const strToTags = s => Object.fromEntries(s.split(",").map(x => x.trim()).filter(Boolean).map(x => x.split("=").map(y => y.trim())).filter(p => p.length === 2 && p[0]));

function commonConnFields(c) {
  return `
  <label>Name *<input name="_name" value="${esc(c.name)}" required></label>
  <label>Abfrageintervall (s)<input name="_interval" type="number" step="0.1" min="0.1" value="${c.interval_s ?? 5}"></label>
  <label>Measurement<input name="_measurement" value="${esc(c.measurement)}" placeholder="Standard: Verbindungsname"><span class="help">Name der Messreihe in InfluxDB</span></label>
  <label>Tags<input name="_tags" value="${esc(tagsToStr(c.tags))}" placeholder="standort=keller, anlage=pv"></label>`;
}

// ---------- Verbindungen ----------
async function loadAll() {
  const [plugins, conns] = await Promise.all([api("/api/plugins"), api("/api/connections")]);
  PLUGINS = Object.fromEntries(plugins.map(p => [p.type_id, p]));
  CONNS = conns;
  renderList();
  if (SEL) renderDetail();
}

function stateBadge(st) {
  if (!st || !st.running) return ["gestoppt", ""];
  if (st.state === "verbunden" && !st.error) return ["verbunden", "ok"];
  if (st.state === "verbunden") return ["Warnung", "warn"];
  if (st.state === "fehler") return ["Fehler", "err"];
  return [st.state, "warn"];
}

function renderList() {
  $("#connList").innerHTML = CONNS.map(c => {
    const [txt, cls] = stateBadge(STATUS[c.id]);
    return `<li data-id="${c.id}" class="${c.id === SEL ? "sel" : ""}"><span>${esc(c.name)}<br><small>${esc(PLUGINS[c.type]?.label || c.type)}</small></span><span class="badge ${cls}">${txt}</span></li>`;
  }).join("") || `<li class="muted">Noch keine Verbindungen</li>`;
  $$("#connList li[data-id]").forEach(li => li.onclick = () => { SEL = +li.dataset.id; renderList(); renderDetail(); });
}

$("#newConn").onclick = () => {
  const types = Object.values(PLUGINS);
  openDialog(`<h2 class="full">Neue Verbindung</h2>
    <label class="full">Verbindungstyp<select name="_type">${types.map(p => `<option value="${p.type_id}">${esc(p.label)}</option>`).join("")}</select>
    <span class="help" id="typeDesc"></span></label>
    ${commonConnFields({})}
    <div id="typeFields" class="full grid"></div>`,
    async form => {
      const p = PLUGINS[form.elements._type.value];
      const res = await api("/api/connections", {method: "POST", body: {
        name: form.elements._name.value, type: p.type_id, enabled: false,
        interval_s: Number(form.elements._interval.value || 5), measurement: form.elements._measurement.value,
        tags: strToTags(form.elements._tags.value), params: readFields(form, p.connection_fields)}});
      SEL = res.id;
      await loadAll();
    },
    form => {
      const upd = () => {
        const p = PLUGINS[form.elements._type.value];
        $("#typeDesc").textContent = p.description;
        $("#typeFields").innerHTML = p.connection_fields.map(f => fieldHtml(f)).join("");
      };
      form.elements._type.onchange = upd; upd();
    });
};

function renderDetail() {
  const c = CONNS.find(x => x.id === SEL);
  const box = $("#connDetail");
  if (!c) { box.innerHTML = `<p class="muted">Verbindung links auswählen oder neu anlegen.</p>`; return; }
  const p = PLUGINS[c.type] || {connection_fields: [], variable_fields: []};
  box.innerHTML = "";
  box.append($("#tplConn").content.cloneNode(true));
  $(".cname", box).textContent = `${c.name} – ${p.label || c.type}`;
  const form = $(".connForm", box);
  form.innerHTML = commonConnFields(c) + p.connection_fields.map(f => fieldHtml(f, c.params[f.key])).join("") +
    `<div class="full row"><button class="primary">Einstellungen speichern</button></div>`;
  form.onsubmit = async e => {
    e.preventDefault();
    try {
      await api(`/api/connections/${c.id}`, {method: "PUT", body: {
        name: form.elements._name.value, type: c.type, enabled: c.enabled,
        interval_s: Number(form.elements._interval.value || 5), measurement: form.elements._measurement.value,
        tags: strToTags(form.elements._tags.value), params: readFields(form, p.connection_fields)}});
      await loadAll(); flash(box, "Gespeichert.");
    } catch (err) { flash(box, "Fehler: " + err.message); }
  };
  if (!c.variables.length) $(".settings", box).open = true;
  $(".browseBtn", box).classList.toggle("hidden", !p.supports_browse);
  $(".startBtn", box).onclick = async () => { await api(`/api/connections/${c.id}/start`, {method: "POST"}); await refreshStatus(); await loadAll(); };
  $(".stopBtn", box).onclick = async () => { await api(`/api/connections/${c.id}/stop`, {method: "POST"}); await refreshStatus(); await loadAll(); };
  $(".delBtn", box).onclick = async () => {
    if (!confirm(`Verbindung "${c.name}" mit allen Variablen löschen?`)) return;
    await api(`/api/connections/${c.id}`, {method: "DELETE"}); SEL = null; await loadAll();
  };
  $(".testBtn", box).onclick = async e => {
    e.target.disabled = true; flash(box, "Verbinde und lese …");
    const r = await api(`/api/connections/${c.id}/test`, {method: "POST"}).catch(err => ({ok: false, error: err.message}));
    e.target.disabled = false;
    if (!r.ok) return flash(box, "Test fehlgeschlagen: " + r.error);
    const lines = c.variables.filter(v => v.enabled).map(v => {
      const x = r.values[v.id]; return `${v.name}: ${x ? (x.error ? "FEHLER " + x.error : JSON.stringify(x.value)) : "–"}`;
    });
    flash(box, `OK in ${r.ms} ms\n${Object.entries(r.info || {}).map(([k, v]) => `${k}: ${v}`).join("\n")}\n\n${lines.join("\n")}`);
  };
  $(".browseBtn", box).onclick = e => doBrowse(c, box, e.target);
  $(".addVar", box).onclick = () => editVar(c);
  renderVars(c, box);
  updateDetailStatus();
}

function varDesc(v, p) {
  return p.variable_fields.map(f => v.params[f.key] !== undefined && v.params[f.key] !== "" ? (f.key === "address" ? esc(v.params[f.key]) : `<span class="muted">${esc(f.key)}=${esc(v.params[f.key])}</span>`) : "").filter(Boolean).join(" ");
}

function renderVars(c, box) {
  const p = PLUGINS[c.type] || {variable_fields: []};
  $(".vars tbody", box).innerHTML = c.variables.map(v => `<tr data-vid="${v.id}">
    <td><input type="checkbox" class="venable"${v.enabled ? " checked" : ""}></td>
    <td>${esc(v.name)}${v.scale !== 1 || v.offset !== 0 ? `<br><span class="help">×${v.scale} + ${v.offset}</span>` : ""}</td>
    <td>${varDesc(v, p)}</td><td class="val">–</td><td class="ts muted">–</td>
    <td><button class="vedit">Bearbeiten</button> <button class="vdel danger">✕</button></td></tr>`).join("")
    || `<tr><td colspan="6" class="muted">Noch keine Variablen. „+ Variable“ oder „Variablen suchen“.</td></tr>`;
  $$("tr[data-vid]", box).forEach(tr => {
    const v = c.variables.find(x => x.id === +tr.dataset.vid);
    $(".vedit", tr).onclick = () => editVar(c, v);
    $(".vdel", tr).onclick = async () => { if (confirm(`Variable "${v.name}" löschen?`)) { await api(`/api/variables/${v.id}`, {method: "DELETE"}); await loadAll(); } };
    $(".venable", tr).onchange = async e => { await api(`/api/variables/${v.id}`, {method: "PUT", body: {...v, enabled: e.target.checked}}); await loadAll(); };
  });
}

function editVar(c, v) {
  const p = PLUGINS[c.type];
  v = v || {name: "", enabled: true, measurement: "", tags: {}, scale: 1, offset: 0, params: {}};
  openDialog(`<h2 class="full">${v.id ? "Variable bearbeiten" : "Neue Variable"}</h2>
    <label>Name (Feldname in InfluxDB) *<input name="_name" value="${esc(v.name)}" required></label>
    ${p.variable_fields.map(f => fieldHtml(f, v.params[f.key])).join("")}
    <label>Faktor<input name="_scale" type="number" step="any" value="${v.scale}"></label>
    <label>Offset<input name="_offset" type="number" step="any" value="${v.offset}"></label>
    <label>Measurement (optional)<input name="_measurement" value="${esc(v.measurement)}" placeholder="wie Verbindung"></label>
    <label>Zusätzliche Tags<input name="_tags" value="${esc(tagsToStr(v.tags))}"></label>`,
    async form => {
      const body = {name: form.elements._name.value, enabled: v.enabled, measurement: form.elements._measurement.value,
        tags: strToTags(form.elements._tags.value), scale: Number(form.elements._scale.value || 1),
        offset: Number(form.elements._offset.value || 0), params: readFields(form, p.variable_fields)};
      if (v.id) await api(`/api/variables/${v.id}`, {method: "PUT", body});
      else await api(`/api/connections/${c.id}/variables`, {method: "POST", body});
      await loadAll();
    });
}

async function doBrowse(c, box, btn) {
  btn.disabled = true; flash(box, "Suche Variablen im Gerät …");
  const r = await api(`/api/connections/${c.id}/browse`, {method: "POST"}).catch(err => ({ok: false, error: err.message}));
  btn.disabled = false;
  if (!r.ok) return flash(box, "Suchen fehlgeschlagen: " + r.error);
  flash(box, `${r.items.length} Variablen gefunden.`);
  const card = $(".browse", box); card.classList.remove("hidden");
  const key = it => JSON.stringify(it.params);
  const pkeys = Object.keys(r.items[0]?.params || {});
  const have = new Set(c.variables.map(v => key({params: Object.fromEntries(pkeys.map(k => [k, v.params[k] ?? (k === "datatype" ? "auto" : "")]))})));
  const render = () => {
    const q = $(".browseFilter", card).value.toLowerCase();
    $(".browseList", card).innerHTML = r.items.map((i, n) => [i, n]).filter(([i]) => !q || i.label.toLowerCase().includes(q)).slice(0, 3000).map(([i, n]) =>
      `<label><input type="checkbox" value="${n}"${have.has(key(i)) ? " disabled" : ""}> ${esc(i.label)} <span class="muted">${esc(i.info)}</span></label>`).join("");
  };
  $(".browseFilter", card).oninput = render; render();
  $(".browseAdd", card).onclick = async () => {
    const sel = $$(".browseList input:checked", card).map(i => r.items[+i.value]);
    if (!sel.length) return;
    const items = sel.map(i => ({name: i.name.replace(/[^\w.\[\]-]/g, "_"), enabled: true, measurement: "", tags: {}, scale: 1, offset: 0, params: i.params}));
    const res = await api(`/api/connections/${c.id}/variables/bulk`, {method: "POST", body: items});
    card.classList.add("hidden");
    await loadAll(); flash($("#connDetail"), `${res.created} Variablen übernommen.` + (res.skipped.length ? ` Übersprungen: ${res.skipped.join(", ")}` : ""));
  };
}

function flash(box, msg) { const el = $(".result", box); if (el) el.textContent = msg; }

// ---------- Dialog ----------
function openDialog(html, onSubmit, onOpen) {
  const dlg = $("#dlg"), form = $("#dlgForm");
  form.innerHTML = html + `<p class="error full" id="dlgErr"></p><div class="full row"><button value="ok" class="primary">Speichern</button><button value="cancel" formnovalidate>Abbrechen</button></div>`;
  form.onsubmit = async e => {
    if (e.submitter?.value === "cancel") return;
    e.preventDefault();
    try { await onSubmit(form); dlg.close(); } catch (err) { $("#dlgErr").textContent = err.message; }
  };
  onOpen && onOpen(form);
  dlg.showModal();
}

// ---------- Status ----------
function fmtVal(x) {
  if (!x) return "–";
  if (x.error) return `<span class="verr" title="${esc(x.error)}">Fehler</span>`;
  const v = x.value;
  if (typeof v === "number") return Number.isInteger(v) ? v : v.toFixed(3);
  return esc(typeof v === "object" ? JSON.stringify(v) : v);
}

async function refreshStatus() {
  try {
    const s = await api("/api/status");
    STATUS = s.connections;
    const i = s.influx;
    const b = $("#influxBadge");
    b.className = "badge " + (i.ok === true ? "ok" : i.ok === false ? "err" : "");
    b.textContent = `InfluxDB: ${i.ok === true ? "OK" : i.ok === false ? "Fehler" : "nicht konfiguriert"} · ${i.written} geschrieben · Puffer ${i.buffered}`;
    b.title = i.last_error || "";
    renderList();
    updateDetailStatus();
  } catch (e) { /* ignore */ }
}

function updateDetailStatus() {
  const box = $("#connDetail"), st = STATUS[SEL];
  if (!st || !$(".state", box)) return;
  const [txt, cls] = stateBadge(st);
  const sb = $(".state", box); sb.className = "state badge " + cls;
  sb.textContent = txt + (st.read_ms != null && st.running ? ` · ${st.read_ms} ms` : "");
  $(".error", box).textContent = st.running ? (st.error || "") : "";
  $(".startBtn", box).classList.toggle("hidden", st.running);
  $(".stopBtn", box).classList.toggle("hidden", !st.running);
  $$("tr[data-vid]", box).forEach(tr => {
    const x = st.values?.[tr.dataset.vid];
    $(".val", tr).innerHTML = fmtVal(x);
    $(".ts", tr).textContent = x ? new Date(x.ts * 1000).toLocaleTimeString() : "–";
  });
}

// ---------- InfluxDB ----------
async function loadInflux() {
  const cfg = await api("/api/settings/influx");
  const f = $("#influxForm");
  for (const k of ["url", "org", "bucket", "token", "flush_interval_s"]) if (cfg[k] !== undefined) f.elements[k].value = cfg[k];
}
const influxBody = () => { const f = $("#influxForm"); return {url: f.elements.url.value.trim(), org: f.elements.org.value.trim(), bucket: f.elements.bucket.value.trim(), token: f.elements.token.value, flush_interval_s: Number(f.elements.flush_interval_s.value || 2)}; };
$("#influxForm").onsubmit = async e => {
  e.preventDefault();
  try { await api("/api/settings/influx", {method: "PUT", body: influxBody()}); $("#influxResult").textContent = "Gespeichert."; }
  catch (err) { $("#influxResult").textContent = "Fehler: " + err.message; }
};
$("#influxTest").onclick = async () => {
  $("#influxResult").textContent = "Teste …";
  const r = await api("/api/settings/influx/test", {method: "POST", body: influxBody()}).catch(err => ({ok: false, error: err.message}));
  $("#influxResult").textContent = r.ok ? `OK – InfluxDB ${r.version}, Testpunkt in Measurement "datacollector_selftest" geschrieben.` : "Fehler: " + r.error;
};

// ---------- Import ----------
$("#importBtn").onclick = async () => {
  const file = $("#importFile").files[0];
  if (!file) return;
  try {
    const data = JSON.parse(await file.text());
    await api(`/api/import?replace=${$("#importReplace").checked}`, {method: "POST", body: data});
    $("#importResult").textContent = "Import erfolgreich.";
    await loadAll();
  } catch (e) { $("#importResult").textContent = "Fehler: " + e.message; }
};

loadAll().then(refreshStatus);
setInterval(refreshStatus, 2000);
