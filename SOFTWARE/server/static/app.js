/* WAHHECG viewer: looks up a recording by sample ID and draws it on ECG paper.
   Plain JavaScript, no libraries. All server text goes into the page with textContent. */
"use strict";

const $ = (id) => document.getElementById(id);
const CLASS_NAMES = { N: "Normal", S: "Supraventricular", V: "Ventricular", F: "Fusion", Q: "Unknown" };
const LABELS = {
  NORMAL:        { tone: "ok",   title: "Normal rhythm",
                   text: "Regular beats at a rate between 50 and 100 BPM." },
  BRADYCARDIA:   { tone: "bad",  title: "Slow heart rate",
                   text: "The average rate in this recording was below 50 BPM." },
  TACHYCARDIA:   { tone: "bad",  title: "Fast heart rate",
                   text: "The average rate in this recording was above 100 BPM." },
  IRREGULAR:     { tone: "bad",  title: "Irregular rhythm",
                   text: "The time between beats varied by more than 20 % of the average." },
  ECTOPIC_BEATS: { tone: "bad",  title: "Ectopic beats",
                   text: "The CNN marked at least one beat as shaped like a ventricular or fusion beat." },
  POOR_SIGNAL:   { tone: "warn", title: "Poor signal, record again",
                   text: "The signal was too flat, clipped or noisy to analyse. Re-seat the electrodes and sit still." },
};
const MIN_SPAN = 0.25;          // seconds

const state = {
  rec: null,
  yRange: {},
  mode: "filtered",             // "filtered" or "raw"
  t0: 0, span: 3,               // visible window in seconds
  selected: -1,                 // selected beat index
  hover: null,                  // {x, y} in CSS pixels
  beats: [],                    // [{i, t, cls, p, pEct, ectopic}]
};

/* ------------------------------------------------------------------ helpers */
function css(name) { return getComputedStyle(document.documentElement).getPropertyValue(name).trim(); }
function clamp(v, lo, hi) { return Math.min(hi, Math.max(lo, v)); }
function duration() { return state.rec ? state.rec.samples.length / state.rec.fs : 3; }

function toast(msg) {
  const t = $("toast");
  t.textContent = msg;
  t.hidden = false;
  t.style.animation = "none"; void t.offsetWidth; t.style.animation = "";
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => { t.hidden = true; }, 2200);
}

function setMessage(text, isError) {
  const m = $("message");
  m.textContent = text || "";
  m.classList.toggle("error", !!isError);
}

function download(name, type, text) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = document.createElement("a");
  a.href = url; a.download = name;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/* ------------------------------------------------------------------ theme */
$("theme").addEventListener("click", () => {
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = next;
  try { localStorage.setItem("wahhecg.theme", next); } catch (e) { /* ignore */ }
  draw();
});

/* ------------------------------------------------------------------ server status */
async function checkHealth() {
  const el = $("status"), txt = $("status-text");
  try {
    const r = await fetch("/api/health", { cache: "no-store" });
    const j = await r.json();
    el.dataset.state = j.cnn ? "ok" : "rules";
    txt.textContent = j.cnn ? "Server online · CNN loaded" : "Server online · rules only";
  } catch (e) {
    el.dataset.state = "down";
    txt.textContent = "Server unreachable";
  }
}
checkHealth();
setInterval(() => { if (!document.hidden) checkHealth(); }, 20000);

/* ------------------------------------------------------------------ recordings list (public) */
const list = { items: [], filter: "all", newestSeen: null, first: true };
const SHORT_LABEL = {
  NORMAL: "Normal", BRADYCARDIA: "Slow rate", TACHYCARDIA: "Fast rate", IRREGULAR: "Irregular",
  ECTOPIC_BEATS: "Ectopic beats", POOR_SIGNAL: "Poor signal",
};

function toneOf(code) { return code === 0 ? "ok" : code === 1 ? "bad" : "warn"; }

function timeAgo(iso) {
  const s = (Date.now() - new Date(iso).getTime()) / 1000;
  if (!isFinite(s)) return iso;
  if (s < 60) return "just now";
  if (s < 3600) return Math.floor(s / 60) + " min ago";
  if (s < 86400) return Math.floor(s / 3600) + " h ago";
  return new Date(iso).toLocaleDateString(undefined, { dateStyle: "medium" });
}

async function loadList() {
  try {
    const r = await fetch("/api/records?limit=100", { cache: "no-store" });
    if (!r.ok) throw new Error("HTTP " + r.status);
    const j = await r.json();
    list.items = j.records;
    $("list-count").textContent = j.total ? j.total + " in total." : "";
    if (list.first) setMessage("");
    renderList();
    const newest = list.items.find((x) => list.filter === "all" || !x.simulated);
    const isNew = newest && newest.id !== list.newestSeen;
    if (newest) list.newestSeen = newest.id;
    if (isNew && $("follow").checked && (!list.first || !state.rec)) openRecord(newest.id, "replace");
    list.first = false;
  } catch (err) {
    setMessage("Couldn't load the recordings (" + err.message + "). Is the server running?", true);
  }
}

function renderList() {
  const ul = $("list");
  ul.replaceChildren();
  const items = list.items.filter((x) => list.filter === "all" || !x.simulated);
  $("welcome").hidden = items.length > 0 || !!state.rec;
  if (!items.length) {
    const li = document.createElement("li");
    li.className = "rec-empty muted";
    li.textContent = "No recordings yet. Press the record button on the device.";
    ul.appendChild(li);
    return;
  }
  items.forEach((x) => {
    const li = document.createElement("li");
    const b = document.createElement("button");
    b.type = "button";
    b.className = "rec-row" + (state.rec && state.rec.id === x.id ? " active" : "");
    b.dataset.tone = toneOf(x.code);
    const dot = document.createElement("i"); dot.className = "rec-dot";
    const label = document.createElement("span"); label.className = "rec-label";
    label.textContent = SHORT_LABEL[x.label] || x.label;
    const bpm = document.createElement("span"); bpm.className = "rec-bpm";
    bpm.textContent = x.bpm == null ? "– BPM" : Math.round(x.bpm) + " BPM";
    const when = document.createElement("span"); when.className = "rec-time muted";
    when.textContent = timeAgo(x.created_at);
    when.title = new Date(x.created_at).toLocaleString();
    b.append(dot, label, bpm, when);
    if (x.simulated) {
      const s = document.createElement("span"); s.className = "badge-sim"; s.textContent = "Simulated";
      b.appendChild(s);
    }
    b.addEventListener("click", () => {
      if (list.items[0] && x.id !== list.items[0].id) $("follow").checked = false;  // user picked an older one
      openRecord(x.id, true);
    });
    li.appendChild(b);
    ul.appendChild(li);
  });
}

document.querySelectorAll("[data-filter]").forEach((b) => b.addEventListener("click", () => {
  list.filter = b.dataset.filter;
  document.querySelectorAll("[data-filter]").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
  list.newestSeen = null;
  renderList();
}));
$("follow").addEventListener("change", () => { if ($("follow").checked) { list.newestSeen = null; loadList(); } });

async function openRecord(id, push) {
  try {
    const r = await fetch("/api/records/" + id, { cache: "no-store" });
    if (r.status === 404) { setMessage("Recording " + id + " no longer exists.", true); return; }
    if (!r.ok) throw new Error("HTTP " + r.status);
    const rec = await r.json();
    setMessage("");
    if (push === "replace") history.replaceState({ id }, "", "?id=" + id);
    else if (push) history.pushState({ id }, "", "?id=" + id);
    document.title = "Recording " + id + " · WAHHECG viewer";
    showRecord(rec);
    renderList();
  } catch (err) {
    setMessage("Couldn't reach the server (" + err.message + "). Is the API running?", true);
  }
}

loadList();
setInterval(() => { if (!document.hidden) loadList(); }, 10000);

window.addEventListener("popstate", () => {
  const id = new URLSearchParams(location.search).get("id");
  if (id && /^\d{4}$/.test(id)) openRecord(+id, false);
  else { $("record").hidden = true; state.rec = null; renderList(); document.title = "WAHHECG viewer"; }
});

/* ------------------------------------------------------------------ render a record */
function buildBeats(rec) {
  const cnn = rec.details && typeof rec.details.cnn === "object" ? rec.details.cnn : null;
  const cnnBeats = cnn && Array.isArray(cnn.beats) ? cnn.beats : [];
  const thr = cnn && typeof cnn.threshold === "number" ? cnn.threshold : null;
  return rec.peaks.map((i, k) => {
    const t = i / rec.fs;
    let b = cnnBeats.length === rec.peaks.length ? cnnBeats[k] : null;
    if (!b) b = cnnBeats.find((x) => Math.abs(x.t - t) < 0.05) || null;
    return {
      i, t,
      cls: b ? b.class : null,
      p: b ? b.p : null,
      pEct: b ? b.p_ectopic : null,
      ectopic: !!(b && thr !== null && b.p_ectopic >= thr),
    };
  });
}

function showRecord(rec) {
  state.rec = rec;
  state.beats = buildBeats(rec);
  state.selected = -1;
  state.mode = rec.filtered_mv ? "filtered" : "raw";
  state.t0 = 0; state.span = duration();
  state.yRange = {};

  const d = rec.details || {};
  const info = LABELS[rec.label] || { tone: rec.abnormal ? "bad" : "warn", title: rec.label, text: "" };
  $("verdict").dataset.tone = info.tone;
  $("v-id").textContent = rec.id;
  $("v-title").textContent = info.title;
  $("v-text").textContent = info.text;
  $("v-sim").hidden = !rec.simulated;
  const notes = [];
  if (d.reason) notes.push("Reason: " + d.reason + ".");
  if (rec.simulated) notes.push("Simulated demo data generated by the server, not a measurement from the device.");
  $("v-reason").hidden = notes.length === 0;
  $("v-reason").textContent = notes.join(" ");
  $("v-bpm").textContent = rec.bpm == null ? "–" : Math.round(rec.bpm);

  $("s-dev").textContent = rec.bpm_device ? rec.bpm_device + " BPM" : "no beats";
  $("s-beats").textContent = rec.peaks.length;
  $("s-irr").textContent = typeof d.irregularity === "number" ? Math.round(d.irregularity * 100) + " %" : "–";
  const cnn = typeof d.cnn === "object" && d.cnn ? d.cnn : null;
  $("s-ect").textContent = cnn && typeof cnn.ectopic_beats === "number" ? cnn.ectopic_beats : "–";
  const when = new Date(rec.created_at);
  $("s-time").textContent = isNaN(when) ? rec.created_at
    : when.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
  $("s-device").textContent = rec.device_id;

  // Signal toggle: raw only when the filtered trace isn't available (unusable signal)
  document.querySelectorAll("[data-mode]").forEach((b) => {
    b.setAttribute("aria-pressed", String(b.dataset.mode === state.mode));
    b.disabled = b.dataset.mode === "filtered" && !rec.filtered_mv;
  });

  renderBeats(cnn);
  renderRR(d.rr_s);
  $("raw-json").textContent = JSON.stringify(d, null, 2);
  $("share").hidden = !navigator.share;

  $("welcome").hidden = true;
  const sec = $("record");
  sec.hidden = false;
  sec.classList.remove("enter"); void sec.offsetWidth; sec.classList.add("enter");
  resizeCanvases();
}

function renderBeats(cnn) {
  const body = $("beats-body");
  body.replaceChildren();
  const empty = $("beats-empty");
  $("cnn-model").textContent = cnn && cnn.model
    ? cnn.model + (typeof cnn.threshold === "number" ? " · threshold " + cnn.threshold.toFixed(2) : "") : "";
  if (!state.beats.length) {
    empty.hidden = false;
    empty.textContent = "No R peaks were found in this recording.";
    return;
  }
  empty.hidden = !!cnn && !cnn.error;
  empty.textContent = cnn && cnn.error ? "The CNN failed on this recording; the result comes from the rules only."
    : "The CNN wasn't used for this recording, so beats have no class.";
  state.beats.forEach((b, k) => {
    const tr = document.createElement("tr");
    tr.dataset.k = k;
    const cells = [String(k + 1), b.t.toFixed(2) + " s"];
    cells.forEach((c) => { const td = document.createElement("td"); td.textContent = c; tr.appendChild(td); });

    const tdC = document.createElement("td");
    if (b.cls) {
      const span = document.createElement("span"); span.className = "cls";
      const dot = document.createElement("i"); dot.className = "dot c-" + b.cls.toLowerCase();
      const name = document.createElement("span"); name.className = "name"; name.textContent = CLASS_NAMES[b.cls] || "";
      span.append(dot, document.createTextNode(b.cls + " "), name);
      tdC.appendChild(span);
    } else tdC.textContent = "–";
    tr.appendChild(tdC);

    const tdP = document.createElement("td");
    if (b.p != null) {
      const bar = document.createElement("span"); bar.className = "bar";
      const fill = document.createElement("i");
      fill.style.transform = "scaleX(" + clamp(b.p, 0, 1) + ")";
      fill.style.background = css("--c-" + b.cls.toLowerCase()) || "";
      bar.appendChild(fill);
      tdP.append(bar, document.createTextNode(Math.round(b.p * 100) + " %"));
    } else tdP.textContent = "–";
    tr.appendChild(tdP);

    const tdE = document.createElement("td");
    tdE.textContent = b.pEct == null ? "–" : b.pEct.toFixed(2);
    if (b.ectopic) tdE.className = "flag";
    tr.appendChild(tdE);

    tr.addEventListener("click", () => selectBeat(k));
    body.appendChild(tr);
  });
}

function renderRR(rr) {
  const box = $("rr");
  box.replaceChildren();
  const ok = Array.isArray(rr) && rr.length > 0;
  $("rr-empty").hidden = ok;
  $("rr-mean").textContent = "";
  if (!ok) return;
  const max = Math.max(...rr), mean = rr.reduce((a, b) => a + b, 0) / rr.length;
  $("rr-mean").textContent = "mean " + Math.round(mean * 1000) + " ms";
  rr.forEach((v, k) => {
    const row = document.createElement("div"); row.className = "rr-row";
    const a = document.createElement("span"); a.className = "muted"; a.textContent = (k + 1) + " → " + (k + 2);
    const track = document.createElement("div"); track.className = "rr-track";
    const fill = document.createElement("i"); fill.style.transform = "scaleX(" + (v / max) + ")";
    track.appendChild(fill);
    const val = document.createElement("span"); val.textContent = Math.round(v * 1000) + " ms";
    row.append(a, track, val);
    box.appendChild(row);
  });
}

function selectBeat(k) {
  state.selected = k;
  document.querySelectorAll("#beats-body tr").forEach((tr) => tr.classList.toggle("active", +tr.dataset.k === k));
  const span = Math.min(1, duration());
  setView(state.beats[k].t - span / 2, span);
  $("ecg").scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "center" });
}

/* ------------------------------------------------------------------ chart data */
function series() {
  const rec = state.rec;
  if (state.mode === "filtered" && rec.filtered_mv) return rec.filtered_mv;
  if (!series.raw || series.raw.rec !== rec) {
    const v = rec.samples.map((c) => (c - rec.baseline) * rec.mv_per_count);
    series.raw = { rec, v };
  }
  return series.raw.v;
}

function yRange() {
  // Fixed per recording and mode, so scrolling doesn't make the trace jump
  const key = state.mode;
  if (state.yRange[key]) return state.yRange[key];
  const y = series();
  let lo = Math.min(...y), hi = Math.max(...y);
  const mid = (lo + hi) / 2, half = Math.max((hi - lo) / 2 * 1.15, 0.6);
  lo = Math.floor((mid - half) * 2) / 2; hi = Math.ceil((mid + half) * 2) / 2;
  return (state.yRange[key] = [lo, hi]);
}

function setView(t0, span) {
  const dur = duration();
  span = clamp(span, Math.min(MIN_SPAN, dur), dur);
  state.span = span;
  state.t0 = clamp(t0, 0, dur - span);
  document.querySelectorAll("[data-span]").forEach((b) => {
    const s = b.dataset.span === "all" ? dur : +b.dataset.span;
    b.setAttribute("aria-pressed", String(Math.abs(s - span) < 0.01));
  });
  $("span-label").textContent = span.toFixed(span < 1 ? 2 : 1) + " s";
  draw();
}

/* ------------------------------------------------------------------ drawing */
const ecg = $("ecg"), ov = $("overview");
const PAD = { l: 46, r: 12, t: 14, b: 26 };

function resizeCanvases() {
  const dpr = window.devicePixelRatio || 1;
  [ecg, ov].forEach((c) => {
    const r = c.getBoundingClientRect();
    c.width = Math.max(1, Math.round(r.width * dpr));
    c.height = Math.max(1, Math.round(r.height * dpr));
  });
  setView(state.t0, state.span);
}
new ResizeObserver(() => { if (state.rec) resizeCanvases(); }).observe(ecg);

let frame = 0;
function draw() {
  if (!state.rec || frame) return;
  frame = requestAnimationFrame(() => { frame = 0; drawMain(); drawOverview(); });
}

function geom() {
  const dpr = window.devicePixelRatio || 1;
  const w = ecg.width / dpr, h = ecg.height / dpr;
  const [lo, hi] = yRange();
  const pw = w - PAD.l - PAD.r, ph = h - PAD.t - PAD.b;
  return {
    dpr, w, h, lo, hi, pw, ph,
    x: (t) => PAD.l + (t - state.t0) / state.span * pw,
    y: (v) => PAD.t + (hi - v) / (hi - lo) * ph,
    t: (x) => state.t0 + (x - PAD.l) / pw * state.span,
  };
}

function drawMain() {
  const g = geom(), ctx = ecg.getContext("2d");
  const rec = state.rec, y = series(), fs = rec.fs;
  ctx.setTransform(g.dpr, 0, 0, g.dpr, 0, 0);
  ctx.clearRect(0, 0, g.w, g.h);

  // ECG paper: minor 0.04 s x 0.1 mV, major 0.2 s x 0.5 mV
  const gridLine = (pos, vertical, color) => {
    ctx.strokeStyle = color; ctx.beginPath();
    if (vertical) { ctx.moveTo(pos, PAD.t); ctx.lineTo(pos, PAD.t + g.ph); }
    else { ctx.moveTo(PAD.l, pos); ctx.lineTo(PAD.l + g.pw, pos); }
    ctx.stroke();
  };
  ctx.lineWidth = 1;
  const minorX = g.pw / state.span * 0.04, minorY = g.ph / (g.hi - g.lo) * 0.1;
  const tStart = Math.floor(state.t0 / 0.04) * 0.04;
  for (let t = tStart; t <= state.t0 + state.span + 1e-9; t += 0.04) {
    const major = Math.abs(t / 0.2 - Math.round(t / 0.2)) < 1e-6;
    if (!major && minorX < 4) continue;
    gridLine(Math.round(g.x(t)) + 0.5, true, css(major ? "--grid-major" : "--grid-minor"));
  }
  for (let k = Math.ceil(g.lo * 10); k <= Math.floor(g.hi * 10); k++) {
    const major = k % 5 === 0;
    if (!major && minorY < 4) continue;
    gridLine(Math.round(g.y(k / 10)) + 0.5, false, css(major ? "--grid-major" : "--grid-minor"));
  }

  // Axis labels
  ctx.fillStyle = css("--muted");
  ctx.font = "11px " + css("--mono");
  ctx.textAlign = "right"; ctx.textBaseline = "middle";
  for (let v = Math.ceil(g.lo * 2) / 2; v <= g.hi + 1e-9; v += 0.5) {
    if (Math.abs(v * 2 - Math.round(v * 2)) > 1e-6) continue;
    if (g.ph / (g.hi - g.lo) * 0.5 < 14 && Math.round(v * 2) % 2) continue;
    ctx.fillText(v.toFixed(1), PAD.l - 8, g.y(v));
  }
  ctx.save(); ctx.translate(11, PAD.t + g.ph / 2); ctx.rotate(-Math.PI / 2);
  ctx.textAlign = "center"; ctx.fillText("mV", 0, 0); ctx.restore();
  ctx.textAlign = "center"; ctx.textBaseline = "top";
  const step = state.span > 2 ? 0.5 : state.span > 1 ? 0.2 : state.span > 0.5 ? 0.1 : 0.05;
  for (let t = Math.ceil(state.t0 / step) * step; t <= state.t0 + state.span + 1e-9; t += step) {
    ctx.fillText(t.toFixed(step < 0.1 ? 2 : 1) + "s", g.x(t), PAD.t + g.ph + 8);
  }

  // Trace
  ctx.save();
  ctx.beginPath(); ctx.rect(PAD.l, PAD.t - 6, g.pw, g.ph + 12); ctx.clip();
  const i0 = Math.max(0, Math.floor(state.t0 * fs) - 1);
  const i1 = Math.min(y.length - 1, Math.ceil((state.t0 + state.span) * fs) + 1);
  ctx.strokeStyle = css("--trace"); ctx.lineWidth = state.span <= 1 ? 2 : 1.6;
  ctx.lineJoin = "round"; ctx.lineCap = "round";
  ctx.beginPath();
  for (let i = i0; i <= i1; i++) {
    const px = g.x(i / fs), py = g.y(y[i]);
    i === i0 ? ctx.moveTo(px, py) : ctx.lineTo(px, py);
  }
  ctx.stroke();

  // R peaks, coloured by CNN class
  state.beats.forEach((b, k) => {
    if (b.t < state.t0 - 0.05 || b.t > state.t0 + state.span + 0.05) return;
    const px = g.x(b.t), py = g.y(y[b.i]);
    const color = b.cls ? css("--c-" + b.cls.toLowerCase()) : css("--accent");
    ctx.strokeStyle = color; ctx.globalAlpha = 0.35; ctx.setLineDash([3, 4]); ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(px, PAD.t + 16); ctx.lineTo(px, PAD.t + g.ph); ctx.stroke();
    ctx.setLineDash([]); ctx.globalAlpha = 1;
    ctx.fillStyle = color;
    ctx.beginPath(); ctx.arc(px, py, k === state.selected ? 5.5 : 4, 0, Math.PI * 2); ctx.fill();
    if (k === state.selected) {
      ctx.strokeStyle = color; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(px, py, 10, 0, Math.PI * 2); ctx.stroke();
    }
    // Class badge at the top
    const label = b.cls || "R";
    ctx.font = "700 11px " + css("--font");
    const bw = 18, bh = 16, bx = px - bw / 2, by = PAD.t - 2;
    ctx.beginPath(); ctx.roundRect ? ctx.roundRect(bx, by, bw, bh, 5) : ctx.rect(bx, by, bw, bh); ctx.fill();
    ctx.fillStyle = "#fff"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
    ctx.fillText(label, px, by + bh / 2 + 0.5);
  });
  ctx.restore();

  // Hover crosshair
  const tip = $("tip");
  if (state.hover && state.hover.x >= PAD.l && state.hover.x <= PAD.l + g.pw) {
    const i = clamp(Math.round(g.t(state.hover.x) * fs), 0, y.length - 1);
    const px = g.x(i / fs), py = g.y(y[i]);
    ctx.strokeStyle = css("--muted"); ctx.globalAlpha = 0.6; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(Math.round(px) + 0.5, PAD.t); ctx.lineTo(Math.round(px) + 0.5, PAD.t + g.ph); ctx.stroke();
    ctx.globalAlpha = 1;
    ctx.fillStyle = css("--surface"); ctx.strokeStyle = css("--trace"); ctx.lineWidth = 2;
    ctx.beginPath(); ctx.arc(px, py, 4, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    tip.hidden = false;
    tip.textContent = (i / fs).toFixed(3) + " s · " + y[i].toFixed(2) + " mV";
    tip.style.left = clamp(px, 70, g.w - 70) + "px";
    tip.style.top = Math.max(py, 40) + "px";
  } else tip.hidden = true;
}

function drawOverview() {
  const dpr = window.devicePixelRatio || 1;
  const w = ov.width / dpr, h = ov.height / dpr, ctx = ov.getContext("2d");
  const y = series(), [lo, hi] = yRange(), dur = duration(), n = y.length;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);
  ctx.strokeStyle = css("--muted"); ctx.lineWidth = 1; ctx.globalAlpha = 0.8;
  ctx.beginPath();
  for (let i = 0; i < n; i++) {
    const px = i / (n - 1) * w, py = 4 + (hi - y[i]) / (hi - lo) * (h - 8);
    i ? ctx.lineTo(px, py) : ctx.moveTo(px, py);
  }
  ctx.stroke(); ctx.globalAlpha = 1;
  const x0 = state.t0 / dur * w, x1 = (state.t0 + state.span) / dur * w;
  ctx.fillStyle = css("--accent"); ctx.globalAlpha = 0.12;
  ctx.fillRect(x0, 0, x1 - x0, h);
  ctx.globalAlpha = 1; ctx.strokeStyle = css("--accent"); ctx.lineWidth = 1.5;
  ctx.strokeRect(x0 + 0.75, 0.75, Math.max(2, x1 - x0 - 1.5), h - 1.5);
}

/* ------------------------------------------------------------------ chart interaction */
const pointers = new Map();
let drag = null, pinch = null;

function localX(e) { return e.clientX - ecg.getBoundingClientRect().left; }

ecg.addEventListener("pointerdown", (e) => {
  if (!state.rec) return;
  ecg.setPointerCapture(e.pointerId);
  pointers.set(e.pointerId, localX(e));
  if (pointers.size === 1) { drag = { x: localX(e), t0: state.t0 }; ecg.classList.add("dragging"); }
  if (pointers.size === 2) {
    const [a, b] = [...pointers.values()];
    const g = geom();
    pinch = { d: Math.abs(a - b) || 1, span: state.span, tMid: g.t((a + b) / 2) };
    drag = null;
  }
});
ecg.addEventListener("pointermove", (e) => {
  if (!state.rec) return;
  const x = localX(e);
  if (e.pointerType === "mouse") state.hover = { x };
  if (pointers.has(e.pointerId)) pointers.set(e.pointerId, x);
  if (pinch && pointers.size === 2) {
    const [a, b] = [...pointers.values()];
    const span = pinch.span * pinch.d / (Math.abs(a - b) || 1);
    const g = geom(), frac = ((a + b) / 2 - PAD.l) / g.pw;
    setView(pinch.tMid - frac * clamp(span, MIN_SPAN, duration()), span);
  } else if (drag) {
    const g = geom();
    setView(drag.t0 - (x - drag.x) / g.pw * state.span, state.span);
  } else draw();
});
function endPointer(e) {
  pointers.delete(e.pointerId);
  if (pointers.size < 2) pinch = null;
  if (pointers.size === 0) { drag = null; ecg.classList.remove("dragging"); }
}
ecg.addEventListener("pointerup", endPointer);
ecg.addEventListener("pointercancel", endPointer);
ecg.addEventListener("pointerleave", () => { state.hover = null; draw(); });

// Ctrl + wheel (and trackpad pinch, which browsers report as Ctrl + wheel) zooms; sideways wheel scrolls.
ecg.addEventListener("wheel", (e) => {
  if (!state.rec) return;
  const g = geom();
  if (e.ctrlKey || e.metaKey) {
    e.preventDefault();
    const tAt = g.t(localX(e)), frac = (localX(e) - PAD.l) / g.pw;
    const span = clamp(state.span * Math.exp(e.deltaY * 0.01), MIN_SPAN, duration());
    setView(tAt - frac * span, span);
  } else if (Math.abs(e.deltaX) > Math.abs(e.deltaY)) {
    e.preventDefault();
    setView(state.t0 + e.deltaX / g.pw * state.span, state.span);
  }
}, { passive: false });

ecg.addEventListener("keydown", (e) => {
  if (!state.rec) return;
  const mid = state.t0 + state.span / 2;
  const actions = {
    ArrowLeft: () => setView(state.t0 - state.span * 0.2, state.span),
    ArrowRight: () => setView(state.t0 + state.span * 0.2, state.span),
    "+": () => setView(mid - state.span / 4, state.span / 2),
    "=": () => setView(mid - state.span / 4, state.span / 2),
    "-": () => setView(mid - state.span, state.span * 2),
    "0": () => setView(0, duration()),
    Home: () => setView(0, state.span),
    End: () => setView(duration(), state.span),
  };
  if (actions[e.key]) { e.preventDefault(); actions[e.key](); }
});

// Overview: click or drag to move the visible window
let ovDrag = false;
function ovMove(e) {
  const r = ov.getBoundingClientRect();
  const t = (e.clientX - r.left) / r.width * duration();
  setView(t - state.span / 2, state.span);
}
ov.addEventListener("pointerdown", (e) => { if (!state.rec) return; ovDrag = true; ov.setPointerCapture(e.pointerId); ovMove(e); });
ov.addEventListener("pointermove", (e) => { if (ovDrag) ovMove(e); });
ov.addEventListener("pointerup", () => { ovDrag = false; });
ov.addEventListener("pointercancel", () => { ovDrag = false; });

document.querySelectorAll("[data-span]").forEach((b) => b.addEventListener("click", () => {
  const span = b.dataset.span === "all" ? duration() : +b.dataset.span;
  const mid = state.selected >= 0 ? state.beats[state.selected].t : state.t0 + state.span / 2;
  setView(mid - span / 2, span);
}));
document.querySelectorAll("[data-mode]").forEach((b) => b.addEventListener("click", () => {
  if (b.disabled) return;
  state.mode = b.dataset.mode;
  document.querySelectorAll("[data-mode]").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
  draw();
}));

/* ------------------------------------------------------------------ actions */
async function copyText(text) {
  if (navigator.clipboard && window.isSecureContext) return navigator.clipboard.writeText(text);
  const ta = document.createElement("textarea");  // plain-HTTP fallback
  ta.value = text; ta.setAttribute("readonly", ""); ta.style.position = "fixed"; ta.style.opacity = "0";
  document.body.appendChild(ta); ta.select();
  const ok = document.execCommand("copy");
  ta.remove();
  if (!ok) throw new Error("copy failed");
}
$("copy").addEventListener("click", () => {
  copyText(location.href).then(() => toast("Link copied"), () => toast("Couldn't copy. Copy the address bar instead."));
});
$("share").addEventListener("click", () => {
  navigator.share({ title: "WAHHECG sample " + state.rec.id, url: location.href }).catch(() => {});
});
$("csv").addEventListener("click", () => {
  const r = state.rec, lines = ["time_s,counts,raw_mv,filtered_mv"];
  r.samples.forEach((c, i) => {
    lines.push([(i / r.fs).toFixed(3), c, ((c - r.baseline) * r.mv_per_count).toFixed(4),
                r.filtered_mv ? r.filtered_mv[i].toFixed(4) : ""].join(","));
  });
  download("wahhecg-" + r.id + ".csv", "text/csv", lines.join("\n") + "\n");
});
$("json").addEventListener("click", () => {
  download("wahhecg-" + state.rec.id + ".json", "application/json", JSON.stringify(state.rec, null, 2));
});
$("print").addEventListener("click", () => window.print());

/* ------------------------------------------------------------------ start */
const startId = new URLSearchParams(location.search).get("id");
if (startId && /^\d{4}$/.test(startId)) { $("follow").checked = false; openRecord(+startId, false); }
