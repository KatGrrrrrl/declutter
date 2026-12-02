#!/usr/bin/env python3
"""Build site/index.html for 3d.ktdesigns.tech from app.html.

app.html is the tracker page exactly as it is published as a Claude artifact.
Inside Claude it gets its storage from window.claude.use("db"). This script wraps
the same page for the open web: it adds a passcode screen and a small adapter
that offers the same window.claude.use("db") interface on top of the filament_*
functions in Supabase (see sql/). Run it after every change to app.html:

    python3 filament-shelf/build.py
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
app = (HERE / "app.html").read_text(encoding="utf8")
cut = app.index('<div class="page"')
head, body = app[:cut], app[cut:]

SHELL_HEAD = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="robots" content="noindex,nofollow">
<link rel="icon" type="image/svg+xml" href="favicon.svg">
<link rel="icon" type="image/png" sizes="32x32" href="favicon-32.png">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<meta name="apple-mobile-web-app-title" content="Filament Shelf">
<meta name="theme-color" content="#0e9a42">
<style>
:root{color-scheme:light;padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}
body{margin:0;font:14px system-ui,sans-serif}img{max-width:100%}[hidden]{display:none!important}
</style>
"""

GATE = """
<style>
#gate { position: fixed; inset: 0; z-index: 100; background: var(--bg); display: flex; align-items: center; justify-content: center;
  padding: 24px max(16px, env(safe-area-inset-right, 0px)) 24px max(16px, env(safe-area-inset-left, 0px)); }
#gate .box { width: min(380px, 100%); display: flex; flex-direction: column; gap: 14px; }
#gate h1 { font-size: 28px; }
#gate p { color: var(--muted); }
#gate #gate-msg { color: var(--bad); min-height: 1.5em; }
#gate form { display: flex; flex-direction: column; gap: 10px; }
.site-foot { max-width: 1080px; margin: 0 auto; padding: 0 max(16px, env(safe-area-inset-right, 0px)) 40px max(16px, env(safe-area-inset-left, 0px));
  display: flex; flex-wrap: wrap; gap: 8px; align-items: center; color: var(--muted); font-size: 13px; }
.site-foot .grow { flex: 1 1 auto; }
</style>
<div id="gate">
  <div class="box">
    <h1>Filament Shelf</h1>
    <p id="gate-lede">Opening your shelf…</p>
    <form id="gate-form" hidden novalidate>
      <label class="field s6"><span>Passcode</span>
        <input id="gate-pass" type="password" autocomplete="current-password" autocapitalize="off" spellcheck="false"></label>
      <button class="btn primary" type="submit" id="gate-go">Unlock</button>
    </form>
    <button class="btn" type="button" id="gate-retry" hidden>Try again</button>
    <p id="gate-msg" role="alert"></p>
  </div>
</div>
<footer class="site-foot" id="site-foot" hidden>
  <span class="grow">Saved to your private database. This device stays unlocked for 180 days.</span>
  <button class="btn small" type="button" id="foot-pass">Change passcode</button>
  <button class="btn small" type="button" id="foot-lock">Lock this device</button>
</footer>
<dialog id="dlg-pass" class="narrow" aria-labelledby="pw-title">
  <form id="form-pass" novalidate>
    <div class="dlg-head"><h2 id="pw-title">Change passcode</h2><p class="muted">Your other devices will be locked and need the new passcode.</p></div>
    <div class="dlg-body">
      <label class="field s6"><span>New passcode (at least 8 characters)</span>
        <input id="pw-new" type="password" autocomplete="new-password" autocapitalize="off" spellcheck="false"></label>
      <label class="field s6"><span>Type it again</span>
        <input id="pw-again" type="password" autocomplete="new-password" autocapitalize="off" spellcheck="false"></label>
      <p id="pw-msg" role="alert" style="color: var(--bad); min-height: 1.5em"></p>
    </div>
    <div class="dlg-foot">
      <button class="btn" type="button" id="pw-cancel">Cancel</button>
      <button class="btn primary" type="submit" id="pw-save">Save passcode</button>
    </div>
  </form>
</dialog>
<script>
(function () {
  "use strict";
  var el = function (id) { return document.getElementById(id); };
  var site = window.filamentSite;
  function showForm(msg) {
    el("gate").hidden = false;
    el("gate-lede").textContent = "Enter your passcode to open your spools and orders.";
    el("gate-form").hidden = false; el("gate-retry").hidden = true;
    el("gate-msg").textContent = msg || "";
    el("gate-pass").focus();
  }
  function showRetry(msg) {
    el("gate").hidden = false;
    el("gate-lede").textContent = "Your shelf could not be opened.";
    el("gate-form").hidden = true; el("gate-retry").hidden = false;
    el("gate-msg").textContent = msg;
  }
  function opened() { el("gate").hidden = true; el("site-foot").hidden = false; el("gate-pass").value = ""; }
  var OFFLINE = "Can't reach your saved data. Check your connection, then try again.";
  async function resume() {
    el("gate-lede").textContent = "Opening your shelf…";
    el("gate-form").hidden = true; el("gate-retry").hidden = true; el("gate-msg").textContent = "";
    var r = await site.resume();
    if (r === "ok") opened(); else if (r === "offline") showRetry(OFFLINE); else showForm("");
  }
  el("gate-retry").addEventListener("click", resume);
  el("gate-form").addEventListener("submit", async function (ev) {
    ev.preventDefault();
    var pass = el("gate-pass").value;
    if (!pass.trim()) { el("gate-msg").textContent = "Enter your passcode."; return; }
    el("gate-go").disabled = true; el("gate-msg").textContent = "";
    var r = await site.unlock(pass);
    el("gate-go").disabled = false;
    if (r === "ok") opened();
    else el("gate-msg").textContent = {
      wrong: "That passcode is not right.",
      wait: "Too many wrong tries. Wait 15 minutes, then try again.",
      unset: "No passcode has been set for this shelf yet.",
      offline: OFFLINE
    }[r] || "That did not work. Try again.";
  });
  el("foot-lock").addEventListener("click", function () { site.lock(); });
  el("foot-pass").addEventListener("click", function () { el("pw-new").value = ""; el("pw-again").value = ""; el("pw-msg").textContent = ""; el("dlg-pass").showModal(); });
  el("pw-cancel").addEventListener("click", function () { el("dlg-pass").close(); });
  el("form-pass").addEventListener("submit", async function (ev) {
    ev.preventDefault();
    var a = el("pw-new").value.trim(), b = el("pw-again").value.trim();
    if (a.length < 8) { el("pw-msg").textContent = "Use at least 8 characters."; return; }
    if (a !== b) { el("pw-msg").textContent = "The two entries do not match."; return; }
    el("pw-save").disabled = true;
    var r = await site.setPasscode(a);
    el("pw-save").disabled = false;
    if (r === "ok") { el("dlg-pass").close(); }
    else el("pw-msg").textContent = r === "offline" ? OFFLINE : "The passcode was not changed. Try again.";
  });
  resume();
})();
</script>
"""

ADAPTER = """<script>
/* Storage adapter for the open web. Gives the page the same window.claude.use("db")
   it has inside Claude, backed by the filament_* functions in Supabase. */
(function () {
  "use strict";
  var API = "https://xkzuoogmcfrxicmoybzp.supabase.co/rest/v1/rpc/";
  var KEY = "sb_publishable_jvgjfZky19YKaFVrH29OWw_6srBfiP1"; // public by design; the passcode is the lock
  var TOKEN_KEY = "filament-shelf-token";
  var token = null;
  try { token = localStorage.getItem(TOKEN_KEY); } catch (e) { token = null; }
  var cache = { spools: null, orders: null };
  var subs = { spools: [], orders: [] };
  var unlocked = false, lastSync = 0, resolveDb;
  var dbReady = new Promise(function (r) { resolveDb = r; });

  function fail(code) { var e = new Error(code); e.code = code; return e; }
  function forget() { token = null; try { localStorage.removeItem(TOKEN_KEY); } catch (e) { /* nothing kept */ } }
  async function rpc(name, args) {
    var res, out;
    try {
      res = await fetch(API + name, { method: "POST", headers: { apikey: KEY, Authorization: "Bearer " + KEY, "Content-Type": "application/json" }, body: JSON.stringify(args) });
    } catch (e) { throw fail("unavailable"); }
    if (!res.ok) throw fail(res.status >= 500 || res.status === 429 ? "unavailable" : "invalid_argument");
    try { out = await res.json(); } catch (e) { throw fail("unavailable"); }
    out = out || {};
    if (out.status === "expired") { forget(); if (unlocked) location.reload(); throw fail("revoked"); }
    return out;
  }
  function check(out) {
    if (out.status === "ok") return out;
    throw fail(out.status === "big" || out.status === "full" ? "quota_exceeded" : out.status === "bad" || out.status === "missing" ? "invalid_argument" : "unavailable");
  }
  function snap(name) {
    var m = cache[name] || {};
    var docs = Object.keys(m).sort().map(function (id) { var d = m[id]; return { id: id, exists: true, data: function () { return d; }, metadata: { fromCache: false, hasPendingWrites: false } }; });
    return { docs: docs, size: docs.length, empty: !docs.length, docChanges: function () { return []; }, metadata: { fromCache: false, hasPendingWrites: false } };
  }
  function emit(name) { var s = snap(name); subs[name].slice().forEach(function (x) { x.next(s); }); }
  async function sync() {
    var out = check(await rpc("filament_load", { p_token: token }));
    cache.spools = out.spools || {}; cache.orders = out.orders || {};
    lastSync = Date.now();
    emit("spools"); emit("orders");
  }
  function newId() {
    var a = new Uint8Array(12); crypto.getRandomValues(a);
    return Array.prototype.map.call(a, function (b) { return ("0" + b.toString(16)).slice(-2); }).join("");
  }
  async function save(name, id, data, merge) {
    var out = check(await rpc("filament_save", { p_token: token, p_coll: name, p_id: id, p_data: data, p_merge: merge }));
    if (!cache[name]) cache[name] = {};
    cache[name][id] = out.data; emit(name);
  }
  async function remove(name, id) {
    check(await rpc("filament_remove", { p_token: token, p_coll: name, p_id: id }));
    if (cache[name]) { delete cache[name][id]; emit(name); }
  }
  function docRef(name, id) {
    if (!subs[name]) throw new TypeError("Unknown collection: " + name);
    return {
      id: id, path: name + "/" + id,
      get: function () { var d = cache[name] && cache[name][id]; return Promise.resolve({ id: id, exists: !!d, data: function () { return d; } }); },
      set: function (data) { return save(name, id, data, false); },
      update: function (data) { return save(name, id, data, true); },
      delete: function () { return remove(name, id); }
    };
  }
  var db = {
    collection: function (name) {
      if (!subs[name]) throw new TypeError("Unknown collection: " + name);
      return {
        path: name,
        doc: function (id) { return docRef(name, id || newId()); },
        add: async function (data) { var id = newId(); await save(name, id, data, false); return docRef(name, id); },
        onSnapshot: function (next, error) {
          var x = { next: next, error: error }; subs[name].push(x);
          if (cache[name]) setTimeout(function () { if (subs[name].indexOf(x) !== -1) next(snap(name)); }, 0);
          return function () { var i = subs[name].indexOf(x); if (i !== -1) subs[name].splice(i, 1); };
        }
      };
    },
    doc: function (path) {
      var p = String(path).split("/");
      if (p.length !== 2) throw new TypeError("A document path has two parts: " + path);
      return docRef(p[0], p[1]);
    }
  };
  function open() { unlocked = true; resolveDb(db); }

  window.filamentSite = {
    resume: async function () {
      if (!token) return "locked";
      try { await sync(); open(); return "ok"; }
      catch (e) { return e.code === "revoked" ? "locked" : "offline"; }
    },
    unlock: async function (passcode) {
      var out;
      try { out = await rpc("filament_unlock", { p_passcode: passcode }); } catch (e) { return "offline"; }
      if (out.status !== "ok" || !out.token) return out.status || "offline";
      token = out.token;
      try { localStorage.setItem(TOKEN_KEY, token); } catch (e) { /* stays unlocked until the tab closes */ }
      try { await sync(); } catch (e) { return "offline"; }
      open(); return "ok";
    },
    lock: async function () {
      var t = token; forget();
      try { await rpc("filament_lock", { p_token: t }); } catch (e) { /* locked on this device either way */ }
      location.reload();
    },
    setPasscode: async function (next) {
      try { return (await rpc("filament_set_passcode", { p_token: token, p_new: next })).status || "offline"; }
      catch (e) { return "offline"; }
    }
  };
  window.claude = {
    use: function (name) {
      if (name === "db") return dbReady;
      if (name === "user") return Promise.resolve({ can: function () { return Promise.resolve(true); } });
      return Promise.resolve(null);
    }
  };
  // Pick up changes made on another device when this tab comes back into view.
  document.addEventListener("visibilitychange", function () {
    if (!document.hidden && unlocked && Date.now() - lastSync > 20000) sync().catch(function () { /* keep what is shown */ });
  });
})();
</script>
"""

out = SHELL_HEAD + head + "</head>\n<body>\n" + ADAPTER + body + GATE + "</body>\n</html>\n"
(HERE / "site" / "index.html").write_text(out, encoding="utf8")
print("wrote site/index.html", len(out), "bytes")
