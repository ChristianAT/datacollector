"use strict";
const f = document.getElementById("loginForm");
f.onsubmit = async e => {
  e.preventDefault();
  const err = document.getElementById("loginErr");
  err.textContent = "";
  const r = await fetch("/api/login", {method: "POST", headers: {"Content-Type": "application/json", "X-DC": "1"},
    body: JSON.stringify({username: f.username.value, password: f.password.value})});
  const d = await r.json().catch(() => ({}));
  if (!r.ok) { err.textContent = d.detail || "Anmeldung fehlgeschlagen"; f.password.select(); return; }
  const next = new URLSearchParams(location.search).get("next");
  location.href = next && /^\/(?![\/\\])/.test(next) && d.role !== "betrachter" ? next : d.home;
};
fetch("/api/login-info").then(r => r.json()).then(d => { document.getElementById("ldapHint").hidden = !d.ldap; }).catch(() => {});
fetch("/api/me").then(async r => {
  if (r.ok) { const d = await r.json(); location.href = d.role === "betrachter" ? "/ansicht" : "/"; return; }
  const d = await r.json().catch(() => ({}));
  if (d.setup) location.href = "/einrichtung";
}).catch(() => {});
