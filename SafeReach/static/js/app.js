/* app.js - citizen side: languages, voice, offline storage (IndexedDB), shelter map. */

// ---------- 1. Interface text in three languages ----------
const I18N = {
  en: {nav_alerts:"Alerts", nav_map:"Shelter Map", active_alerts:"Active Alerts", no_alerts:"No active alerts right now.",
    listen:"🔊 Listen", stop:"Stop", details:"Details", safety_title:"Safety Instructions", last_sync:"Last synchronized",
    never:"never", offline:"Offline – showing saved data", online:"Online", refresh:"Refresh", expires:"Expires",
    sev_Low:"Low", sev_Medium:"Medium", sev_High:"High", sev_Critical:"Critical", back:"← Back", capacity:"Capacity",
    facilities:"Facilities", contact:"Contact", distance:"Distance", available:"Available", full:"Full",
    map_title:"Nearby Emergency Shelters", no_voice:"No voice for this language on your device.",
    not_found:"Alert not found in saved data.", no_shelters:"No shelters saved yet.",
    offline_note:"You are offline. New alerts cannot arrive until you reconnect.",
    nav_history:"History", history_title:"Alert History", nearest_shelter:"Nearest shelter"},
  kn: {nav_alerts:"ಎಚ್ಚರಿಕೆಗಳು", nav_map:"ಆಶ್ರಯ ನಕ್ಷೆ", active_alerts:"ಸಕ್ರಿಯ ಎಚ್ಚರಿಕೆಗಳು", no_alerts:"ಈಗ ಯಾವುದೇ ಸಕ್ರಿಯ ಎಚ್ಚರಿಕೆಗಳಿಲ್ಲ.",
    listen:"🔊 ಕೇಳಿ", stop:"ನಿಲ್ಲಿಸಿ", details:"ವಿವರಗಳು", safety_title:"ಸುರಕ್ಷತಾ ಸೂಚನೆಗಳು", last_sync:"ಕೊನೆಯ ಸಿಂಕ್",
    never:"ಇಲ್ಲ", offline:"ಆಫ್‌ಲೈನ್ – ಉಳಿಸಿದ ಮಾಹಿತಿ ತೋರಿಸಲಾಗುತ್ತಿದೆ", online:"ಆನ್‌ಲೈನ್", refresh:"ನವೀಕರಿಸಿ", expires:"ಮುಕ್ತಾಯ",
    sev_Low:"ಕಡಿಮೆ", sev_Medium:"ಮಧ್ಯಮ", sev_High:"ಹೆಚ್ಚು", sev_Critical:"ಗಂಭೀರ", back:"← ಹಿಂದೆ", capacity:"ಸಾಮರ್ಥ್ಯ",
    facilities:"ಸೌಲಭ್ಯಗಳು", contact:"ಸಂಪರ್ಕ", distance:"ದೂರ", available:"ಲಭ್ಯ", full:"ತುಂಬಿದೆ",
    map_title:"ಹತ್ತಿರದ ತುರ್ತು ಆಶ್ರಯ ಕೇಂದ್ರಗಳು", no_voice:"ನಿಮ್ಮ ಸಾಧನದಲ್ಲಿ ಈ ಭಾಷೆಗೆ ಧ್ವನಿ ಲಭ್ಯವಿಲ್ಲ.",
    not_found:"ಉಳಿಸಿದ ಮಾಹಿತಿಯಲ್ಲಿ ಎಚ್ಚರಿಕೆ ಸಿಗಲಿಲ್ಲ.", no_shelters:"ಇನ್ನೂ ಯಾವುದೇ ಆಶ್ರಯ ಕೇಂದ್ರ ಉಳಿಸಿಲ್ಲ.",
    offline_note:"ನೀವು ಆಫ್‌ಲೈನ್‌ನಲ್ಲಿದ್ದೀರಿ. ಮರುಸಂಪರ್ಕವಾಗುವವರೆಗೆ ಹೊಸ ಎಚ್ಚರಿಕೆಗಳು ಬರುವುದಿಲ್ಲ.",
    nav_history:"ಇತಿಹಾಸ", history_title:"ಎಚ್ಚರಿಕೆಗಳ ಇತಿಹಾಸ", nearest_shelter:"ಹತ್ತಿರದ ಆಶ್ರಯ ಕೇಂದ್ರ"},
  hi: {nav_alerts:"चेतावनियाँ", nav_map:"आश्रय मानचित्र", active_alerts:"सक्रिय चेतावनियाँ", no_alerts:"अभी कोई सक्रिय चेतावनी नहीं है।",
    listen:"🔊 सुनें", stop:"रोकें", details:"विवरण", safety_title:"सुरक्षा निर्देश", last_sync:"अंतिम सिंक",
    never:"कभी नहीं", offline:"ऑफ़लाइन – सहेजी गई जानकारी दिखाई जा रही है", online:"ऑनलाइन", refresh:"रीफ़्रेश", expires:"समाप्ति",
    sev_Low:"कम", sev_Medium:"मध्यम", sev_High:"उच्च", sev_Critical:"गंभीर", back:"← वापस", capacity:"क्षमता",
    facilities:"सुविधाएँ", contact:"संपर्क", distance:"दूरी", available:"उपलब्ध", full:"भरा हुआ",
    map_title:"नज़दीकी आपातकालीन आश्रय स्थल", no_voice:"आपके डिवाइस पर इस भाषा की आवाज़ उपलब्ध नहीं है।",
    not_found:"सहेजी गई जानकारी में चेतावनी नहीं मिली।", no_shelters:"अभी कोई आश्रय स्थल सहेजा नहीं गया है।",
    offline_note:"आप ऑफ़लाइन हैं। दोबारा कनेक्ट होने तक नई चेतावनियाँ नहीं आ सकतीं।",
    nav_history:"इतिहास", history_title:"चेतावनियों का इतिहास", nearest_shelter:"नज़दीकी आश्रय स्थल"}
};
const VOICE_LANG = {en: "en-IN", kn: "kn-IN", hi: "hi-IN"};

let lang = localStorage.getItem("lang") || "en";
// A logged-in citizen's preferred language is applied once (they can still change it with the picker).
const prefLang = document.body.dataset.prefLang, prefKey = document.body.dataset.userId + ":" + prefLang;
if (prefLang && I18N[prefLang] && localStorage.getItem("lang_pref_key") !== prefKey) {
  lang = prefLang;
  localStorage.setItem("lang", lang);
  localStorage.setItem("lang_pref_key", prefKey);
}
let state = {alerts: [], shelters: [], safety: {}, syncedAt: null};
let isOnline = navigator.onLine;
let userPos = null;
let cachedVoices = [];
let toastTimer = null;

const t = key => (I18N[lang] && I18N[lang][key]) || I18N.en[key] || key;
const el = id => document.getElementById(id);
const parseDate = s => new Date(String(s).replace(" ", "T"));
const showTime = s => parseDate(s).toLocaleString();
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));

function toast(msg) {
  const box = el("toast");
  if (!box) return;
  box.textContent = msg;
  box.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { box.hidden = true; }, 3500);
}

// ---------- 2. IndexedDB: the phone's saved copy of alerts and shelters ----------
function openDB() {
  return new Promise((resolve, reject) => {
    if (!("indexedDB" in window)) { reject(new Error("IndexedDB unavailable")); return; }
    const req = indexedDB.open("safereach", 1);
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains("alerts")) db.createObjectStore("alerts", {keyPath: "id"});
      if (!db.objectStoreNames.contains("shelters")) db.createObjectStore("shelters", {keyPath: "id"});
      if (!db.objectStoreNames.contains("meta")) db.createObjectStore("meta", {keyPath: "key"});
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}
const wrap = req => new Promise((resolve, reject) => { req.onsuccess = () => resolve(req.result); req.onerror = () => reject(req.error); });

async function saveAll(data) {
  const db = await openDB();
  const tx = db.transaction(["alerts", "shelters", "meta"], "readwrite");
  tx.objectStore("alerts").clear();
  tx.objectStore("shelters").clear();
  data.alerts.forEach(a => tx.objectStore("alerts").put(a));
  data.shelters.forEach(s => tx.objectStore("shelters").put(s));
  tx.objectStore("meta").put({key: "safety", value: data.safety});
  tx.objectStore("meta").put({key: "synced_at", value: data.synced_at});
  return new Promise((resolve, reject) => { tx.oncomplete = resolve; tx.onerror = () => reject(tx.error); });
}

async function loadAll() {
  try {
    const db = await openDB();
    const all = name => wrap(db.transaction(name).objectStore(name).getAll());
    const meta = key => wrap(db.transaction("meta").objectStore("meta").get(key));
    const [alerts, shelters, safety, synced] = await Promise.all([all("alerts"), all("shelters"), meta("safety"), meta("synced_at")]);
    return {alerts, shelters, safety: safety ? safety.value : {}, syncedAt: synced ? synced.value : null};
  } catch (err) {
    return state;
  }
}

// Download fresh data from the server and save it. Returns true if it worked.
async function syncNow() {
  try {
    const res = await fetch("/api/sync", {cache: "no-store"});
    if (!res.ok) throw new Error("bad response");
    const data = await res.json();
    state = {alerts: data.alerts || [], shelters: data.shelters || [], safety: data.safety || {}, syncedAt: data.synced_at || null};
    try { await saveAll(data); } catch (dbErr) { /* Private mode / quota: keep live state in memory */ }
    return true;
  } catch (err) {
    return false;   // offline or server down: keep using the saved copy
  }
}

async function refreshData() {
  isOnline = await syncNow();
  if (!isOnline) state = await loadAll();
  render();
}

// ---------- 3. Voice alerts (browser Speech Synthesis) ----------
function loadVoices() {
  if ("speechSynthesis" in window) {
    cachedVoices = speechSynthesis.getVoices();
  }
}
if ("speechSynthesis" in window) {
  loadVoices();
  speechSynthesis.addEventListener("voiceschanged", loadVoices);
}

function speak(text, l) {
  if (!("speechSynthesis" in window)) { toast("Speech is not supported in this browser."); return; }
  speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.lang = VOICE_LANG[l] || "en-IN";
  const voices = cachedVoices.length ? cachedVoices : speechSynthesis.getVoices();
  const voice = voices.find(v => v.lang.replace("_", "-").toLowerCase().startsWith(l));
  if (voice) u.voice = voice;
  else if (l !== "en") toast(t("no_voice"));
  speechSynthesis.speak(u);
}

// ---------- 4. Drawing the pages ----------
function activeAlerts() {
  const now = new Date();
  return state.alerts.filter(a => parseDate(a.expires_at) > now);   // hide expired alerts, even offline
}

// Use the chosen language if the alert has it, otherwise fall back to English.
function pick(a) {
  const trs = a.translations || {};
  const l = trs[lang] ? lang : (trs.en ? "en" : Object.keys(trs)[0]);
  if (!l || !trs[l]) return {l: "en", title: a.disaster_type, message: "", safety: []};
  return {l, ...trs[l]};
}

function alertCard(a, full) {
  const tr = pick(a);
  return `<article class="card sev-${a.severity.toLowerCase()}">
    <div class="row"><span class="badge sev-${a.severity.toLowerCase()}">${esc(t("sev_" + a.severity))}</span>
      <small class="muted">${t("expires")}: ${esc(showTime(a.expires_at))}</small></div>
    <h3>${esc(tr.title)}</h3>
    <p class="muted">📍 ${esc(a.location)}</p>
    <p>${esc(tr.message)}</p>
    ${a.nearest_shelter ? `<p class="shelter-line">🏠 ${t("nearest_shelter")}: ${esc(a.nearest_shelter)}</p>` : ""}
    ${full && tr.safety && tr.safety.length ? `<ul>${tr.safety.map(x => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}
    <div class="actions">
      <button class="btn btn-red" data-speak="${a.id}">${t("listen")}</button>
      <button class="btn btn-outline" data-stop>${t("stop")}</button>
      ${full ? "" : `<a class="btn btn-outline" href="/alert?id=${a.id}">${t("details")}</a>`}
    </div></article>`;
}

function renderSafety() {
  const box = el("safety");
  if (!box) return;
  box.innerHTML = Object.values(state.safety).map(s =>
    `<details class="card"><summary>${esc(s.titles[lang] || s.titles.en)}</summary><ul>` +
    (s.tips[lang] || s.tips.en).map(x => `<li>${esc(x)}</li>`).join("") + `</ul></details>`).join("");
}

function renderHome() {
  const list = activeAlerts();
  el("alerts").innerHTML = list.length ? list.map(a => alertCard(a, false)).join("") : `<p class="card">${t("no_alerts")}</p>`;
  renderSafety();
}

function renderDetail() {
  const id = Number(new URLSearchParams(location.search).get("id"));
  const a = activeAlerts().find(x => x.id === id);
  el("alert-detail").innerHTML = a ? alertCard(a, true) : `<p class="card">${t("not_found")}</p>`;
  renderSafety();
}

// Distance in km between two latitude/longitude points (haversine formula).
function km(lat1, lon1, lat2, lon2) {
  const rad = d => d * Math.PI / 180, R = 6371;
  const a = Math.sin(rad(lat2 - lat1) / 2) ** 2 + Math.cos(rad(lat1)) * Math.cos(rad(lat2)) * Math.sin(rad(lon2 - lon1) / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(a));
}

let map = null, markerLayer = null;
function renderMap() {
  let shelters = state.shelters.map(s => ({...s, dist: userPos ? km(userPos[0], userPos[1], s.latitude, s.longitude) : null}));
  if (userPos) shelters.sort((a, b) => a.dist - b.dist);

  el("shelter-list").innerHTML = shelters.length ? shelters.map(s => `
    <div class="card shelter ${s.status}">
      <strong>${esc(s.name)}</strong>
      <span class="badge ${s.status === "available" ? "ok" : "sev-high"}">${t(s.status)}</span>
      <div class="muted">${esc(s.address)}</div>
      ${s.dist !== null ? `<div class="dist">${t("distance")}: ${s.dist.toFixed(1)} km</div>` : ""}
      <div>${t("capacity")}: ${esc(s.capacity)}</div>
      <div>${t("facilities")}: ${esc(s.facilities)}</div>
      <div>${t("contact")}: ${esc(s.contact)}</div>
    </div>`).join("") : `<p class="card">${t("no_shelters")}</p>`;

  if (typeof L === "undefined") {   // Leaflet not loaded (offline and never cached)
    el("map").innerHTML = "<p class='card'>Map library not available. The list below still works.</p>";
    return;
  }
  if (!map) {
    map = L.map("map").setView([12.9716, 77.5946], 11);   // Bengaluru
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png",
      {maxZoom: 19, attribution: "© OpenStreetMap contributors"}).addTo(map);
    markerLayer = L.layerGroup().addTo(map);
  }
  markerLayer.clearLayers();
  shelters.forEach(s => {
    const colour = s.status === "available" ? "#2e7d32" : "#7b8494";   // green = available
    L.circleMarker([s.latitude, s.longitude], {radius: 10, color: colour, fillColor: colour, fillOpacity: .85})
      .bindPopup(`<strong>${esc(s.name)}</strong><br>${esc(s.address)}<br>${t("capacity")}: ${esc(s.capacity)}` +
                 `<br>${t("contact")}: ${esc(s.contact)}` + (s.dist !== null ? `<br>${t("distance")}: ${s.dist.toFixed(1)} km` : ""))
      .addTo(markerLayer);
  });
  if (userPos) L.circleMarker(userPos, {radius: 8, color: "#1565c0", fillColor: "#1565c0", fillOpacity: 1})
    .bindPopup("You").addTo(markerLayer);
}

function renderStatus() {
  const badge = el("net-badge");
  if (!badge) return;
  badge.textContent = isOnline ? t("online") : t("offline");
  badge.className = "badge net " + (isOnline ? "online" : "offline");
  el("sync-info").textContent = t("last_sync") + ": " + (state.syncedAt ? showTime(state.syncedAt) : t("never"));
  el("offline-note").hidden = isOnline;
  el("offline-note").textContent = t("offline_note");
}

function applyTexts() {
  document.documentElement.lang = lang;
  document.querySelectorAll("[data-i18n]").forEach(n => { n.textContent = t(n.dataset.i18n); });
}

function render() {
  applyTexts();
  const page = document.body.dataset.page;
  if (!["home", "detail", "map"].includes(page)) return;
  renderStatus();
  if (page === "home") renderHome();
  if (page === "detail") renderDetail();
  if (page === "map") renderMap();
}

// ---------- 5. Start-up ----------
document.addEventListener("click", e => {
  const speakBtn = e.target.closest("[data-speak]");
  if (speakBtn) {
    const a = state.alerts.find(x => x.id === Number(speakBtn.dataset.speak));
    if (a) { const tr = pick(a); speak(tr.title + ". " + tr.message, tr.l); }
  }
  if (e.target.closest("[data-stop]") && "speechSynthesis" in window) speechSynthesis.cancel();
});

async function init() {
  if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});
  applyTexts();
  const page = document.body.dataset.page;
  if (!["home", "detail", "map"].includes(page)) return;

  const picker = el("lang");
  picker.value = lang;
  picker.addEventListener("change", () => { lang = picker.value; localStorage.setItem("lang", lang); render(); });
  el("refresh-btn").addEventListener("click", refreshData);
  window.addEventListener("online", refreshData);
  window.addEventListener("offline", () => { isOnline = false; renderStatus(); });

  state = await loadAll();          // show the saved copy immediately
  render();
  if (navigator.onLine) await refreshData();   // then try to update it
  else { isOnline = false; renderStatus(); }

  if (page === "map" && navigator.geolocation) {
    navigator.geolocation.getCurrentPosition(p => { userPos = [p.coords.latitude, p.coords.longitude]; renderMap(); },
      () => {}, {timeout: 8000});
  }
}
init();
