"use strict";
// Benutzerverwaltung, Domänen-Anmeldung, Web-Zugang, Änderungsprotokoll (nur Admin)
(() => {
  let DATA = null;
  const ROLE = {admin: "Admin", bearbeiter: "Bearbeiter", betrachter: "Betrachter"};
  const SRC = {lokal: "lokal", ad: "Domäne"};
  const fmtTs = t => t ? new Date(t * 1000).toLocaleString(DCI18N.locale()) : "–";

  window.loadUsers = async function () {
    DATA = await api("/api/users");
    const vn = Object.fromEntries(DATA.views.map(v => [v.id, v.name]));
    const shared = DATA.views.filter(v => v.shared).length;
    $("#userList").innerHTML = DATA.users.map(u => `<tr>
      <td><b>${esc(u.username)}</b></td><td>${esc(u.display)}</td><td>${ROLE[u.role]}</td><td>${SRC[u.source] || u.source}</td>
      <td>${u.role === "betrachter" ? esc([shared ? `${shared} freigegebene` : "", ...u.views.map(id => vn[id]).filter(Boolean)].filter(Boolean).join(", ") || "keine") : "alle"}</td>
      <td>${fmtTs(u.last_login)}</td><td>${u.enabled ? "✓" : "<span class='verr'>gesperrt</span>"}</td>
      <td class="row"><button data-edit="${u.id}">Bearbeiten</button><button class="danger" data-del="${u.id}">Löschen</button></td></tr>`).join("")
      || `<tr><td colspan="8" class="muted">Noch kein Benutzer. Der erste Benutzer muss ein Admin sein – danach ist die Anmeldung aktiv.</td></tr>`;
    $$("#userList [data-edit]").forEach(b => b.onclick = () => editUser(DATA.users.find(u => u.id === +b.dataset.edit)));
    $$("#userList [data-del]").forEach(b => b.onclick = async () => {
      const u = DATA.users.find(x => x.id === +b.dataset.del);
      if (!confirm(`Benutzer „${u.username}“ löschen?`)) return;
      try { await api(`/api/users/${u.id}`, {method: "DELETE"}); loadUsers(); } catch (e) { alert(e.message); }
    });
    $("#envAdminHint").textContent = DATA.env_admin ? "Notfall-Zugang über WEBUI_USER/WEBUI_PASSWORD ist aktiv (funktioniert immer, auch wenn die Domäne nicht erreichbar ist)." : "";
    loadLdap(); loadWebAccess(); loadAudit();
  };

  function editUser(u) {
    const isNew = !u;
    u = u || {username: "", display: "", role: DATA.users.length ? "betrachter" : "admin", enabled: true, views: [], source: "lokal"};
    const ad = u.source === "ad";
    openDialog(`<h2 class="full">${isNew ? "Neuer Benutzer" : "Benutzer „" + esc(u.username) + "“"}</h2>
      ${isNew ? `<label>Benutzername *<input name="username" required autocomplete="off"></label>` : ""}
      <label>Anzeigename<input name="display" value="${esc(u.display)}"></label>
      <label>Rolle<select name="role"${ad ? " disabled" : ""}>${Object.entries(ROLE).map(([k, t]) => `<option value="${k}"${k === u.role ? " selected" : ""}>${t}</option>`).join("")}</select>
        ${ad ? `<span class="help">kommt aus den AD-Gruppen</span>` : ""}</label>
      ${ad ? "" : `<label>${isNew ? "Passwort *" : "Neues Passwort"}<input name="password" type="password" autocomplete="new-password" minlength="8"${isNew ? " required" : ""} placeholder="${isNew ? "mind. 8 Zeichen" : "leer = unverändert"}"></label>`}
      <label class="inline"><input type="checkbox" name="enabled"${u.enabled ? " checked" : ""}> aktiv</label>
      <div class="full viewsBox"><span class="lbl">Zusätzlich freigegebene Ansichten (für Betrachter; „für alle“ freigegebene sieht jeder)</span>
        <div class="row">${DATA.views.filter(v => !v.shared).map(v => `<label class="inline"><input type="checkbox" name="v" value="${v.id}"${u.views.includes(v.id) ? " checked" : ""}> ${esc(v.name)}</label>`).join("")
          || `<span class="muted">Keine eingeschränkten Ansichten vorhanden (im Reiter Verlauf anlegen).</span>`}</div></div>`,
      async f => {
        const body = {username: isNew ? f.elements.username.value : u.username, display: f.elements.display.value,
          role: f.elements.role.value, enabled: f.elements.enabled.checked, password: f.elements.password ? f.elements.password.value : "",
          views: $$("input[name=v]:checked", f).map(x => +x.value)};
        if (isNew) {
          const r = await api("/api/users", {method: "POST", body});
          if (r.login_required) { location.reload(); return; }
        } else await api(`/api/users/${u.id}`, {method: "PUT", body});
        loadUsers();
      },
      f => { const upd = () => $(".viewsBox", f).classList.toggle("hidden", f.elements.role.value !== "betrachter"); f.elements.role.onchange = upd; upd(); });
  }
  $("#newUser").onclick = () => editUser(null);

  // ---------- Domäne ----------
  const LF = () => $("#ldapForm");
  async function loadLdap() {
    const d = await api("/api/auth/ldap");
    const f = LF();
    for (const [k, v] of Object.entries(d)) {
      const el = f.elements[k];
      if (!el) continue;
      if (el.type === "checkbox") el.checked = !!v; else el.value = v ?? "";
    }
  }
  function readLdap() {
    const f = LF(), out = {};
    for (const el of f.elements) if (el.name) out[el.name] = el.type === "checkbox" ? el.checked : el.value;
    return out;
  }
  LF().onsubmit = async e => {
    e.preventDefault();
    try { await api("/api/auth/ldap", {method: "PUT", body: readLdap()}); $("#ldapResult").textContent = "Gespeichert ✓"; }
    catch (err) { $("#ldapResult").textContent = "Fehler: " + err.message; }
  };
  $("#ldapTestBtn").onclick = async () => {
    $("#ldapResult").textContent = "Prüfe …";
    try {
      const r = await api("/api/auth/ldap/test", {method: "POST", body: {settings: readLdap(), username: $("#ldapTestUser").value, password: $("#ldapTestPw").value}});
      if (!r.ok) { $("#ldapResult").textContent = "✗ " + r.error; return; }
      const gd = Object.entries(r.group_dns).map(([role, dn]) => `  ${ROLE[role]}: ${dn || "(nicht eingetragen oder nicht gefunden)"}`).join("\n");
      $("#ldapResult").textContent = `✓ Anmeldung OK: ${r.display || r.username} (${r.dn})\nRolle: ${r.role ? ROLE[r.role] : "KEINE – Benutzer ist in keiner der Gruppen"}\n`
        + `Gruppen-DNs:\n${gd}\nMitglied in ${r.groups.length} Gruppe(n):\n` + r.groups.map(g => "  " + g).join("\n");
    } catch (err) { $("#ldapResult").textContent = "Fehler: " + err.message; }
  };

  // ---------- Web-Zugang (Windows) ----------
  async function loadWebAccess() {
    const d = await api("/api/web-access");
    $("#webAccessCard").classList.toggle("hidden", !d.windows);
    const f = $("#webAccessForm");
    f.elements.enabled.checked = d.enabled; f.elements.port.value = d.port; f.elements.https.checked = d.https;
    $("#fwCmd").textContent = `netsh advfirewall firewall add rule name="Datencollector" dir=in action=allow protocol=TCP localport=${d.port}`;
  }
  $("#webAccessForm").onsubmit = async e => {
    e.preventDefault();
    const f = e.target;
    try {
      await api("/api/web-access", {method: "PUT", body: {enabled: f.elements.enabled.checked, port: +f.elements.port.value, https: f.elements.https.checked}});
      $("#webAccessResult").textContent = "Gespeichert ✓ – wirksam nach Neustart des Programms (Infobereich → Beenden, neu öffnen) bzw. des Dienstes.";
      loadWebAccess();
    } catch (err) { $("#webAccessResult").textContent = "Fehler: " + err.message; }
  };

  // ---------- Änderungsprotokoll ----------
  async function loadAudit() {
    const rows = await api("/api/audit?limit=300");
    $("#auditList").innerHTML = rows.map(r => `<tr><td>${fmtTs(r.ts)}</td><td>${esc(r.username)}</td><td>${esc(r.action)}</td><td class="muted">${esc(r.detail)}</td></tr>`).join("")
      || `<tr><td colspan="4" class="muted">Noch keine Einträge.</td></tr>`;
  }
  $("#auditReload").onclick = loadAudit;
})();
