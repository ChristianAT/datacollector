"use strict";
const f = document.getElementById("setupForm");
f.onsubmit = async e => {
  e.preventDefault();
  const err = document.getElementById("setupErr");
  err.textContent = "";
  if (f.password.value !== f.password2.value) { err.textContent = "Die Passwörter stimmen nicht überein."; return; }
  const r = await fetch("/api/setup", {method: "POST", headers: {"Content-Type": "application/json", "X-DC": "1"},
    body: JSON.stringify({code: f.code.value, username: f.username.value, display: f.display.value, password: f.password.value})});
  const d = await r.json().catch(() => ({}));
  if (!r.ok) { err.textContent = d.detail || "Fehler"; return; }
  location.href = "/";
};
