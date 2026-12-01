import { Cell3D } from "./cell3d.js";
import { plot } from "./plot.js";

const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
const $ = (id) => document.getElementById(id);
const hex = (c) => { const n = parseInt(c.replace("#", ""), 16); return [(n >> 16 & 255) / 255, (n >> 8 & 255) / 255, (n & 255) / 255]; };
const PROFILE_COLOR = { uniform: "#2a78d6", increasing: "#1baf7a" };
const ELECTRODE_COLORS = ["#eb6834", "#1baf7a", "#d6338a", "#e0a800"];
const INFERNO = ["#000004", "#1b0c41", "#4a0c6b", "#781c6d", "#a52c60", "#cf4446", "#ed6925", "#fb9b06", "#f7d13d", "#fcffa4"].map(hex);
const CA_MAP = ["#fde7b0", "#f59e2b", "#d6420f"].map(hex);

function ramp(stops, t) {
  t = Math.min(1, Math.max(0, t)); const x = t * (stops.length - 1), i = Math.min(Math.floor(x), stops.length - 2), f = x - i;
  return [0, 1, 2].map((k) => stops[i][k] + (stops[i + 1][k] - stops[i][k]) * f);
}

// ---------------------------------------------------------------- data
const DATA = "data/";
let M, GEOM = {};
const simCache = new Map();
const state = { morph: "long", profile: "uniform", g: "2.5", shift: "-15", siteIdx: 29, tab: "morph", frame: 0, playing: false,
  speed: 0.5, range: 20, electrodes: [] };

function condKey(s = state) {
  if (s.morph === "short") return "short_none";
  return s.profile === "none" ? "long_none" : `long_${s.profile}_g${s.g}_s${s.shift}`;
}
const cond = (key = condKey()) => M.conditions.find((c) => c.key === key);
const sites = () => cond().sites;
const site = () => sites()[Math.min(state.siteIdx, sites().length - 1)];

function decode(buf, nseg) {
  const nh = Math.round((M.window_ms[1] - M.window_ms[0]) / M.hires_ms) + 1;
  const hi = new Float32Array(buf, 0, 3 * nh);
  const frames = Math.round((M.window_ms[1] - M.window_ms[0]) / M.frame_ms) + 1;
  const raw = new Uint8Array(buf, 3 * nh * 4, frames * nseg);
  const lut = new Float32Array(256);
  for (let b = 0; b < 256; b++) { const y = b / 127.5 - 1; lut[b] = Math.sign(y) * ((1 + M.mu) ** Math.abs(y) - 1) / M.mu * M.vmax; }
  const dv = new Float32Array(raw.length); for (let i = 0; i < raw.length; i++) dv[i] = lut[raw[i]];
  const rel = (k) => Array.from(hi.subarray(k * nh, (k + 1) * nh), (v, i, a) => v - hi[k * nh]);
  const tHi = Array.from({ length: nh }, (_, i) => M.window_ms[0] + i * M.hires_ms);
  const tFr = Array.from({ length: frames }, (_, i) => M.window_ms[0] + i * M.frame_ms);
  return { soma: rel(0), syn: rel(1), tip: rel(2), tHi, tFr, frames, nseg, dv,
    comp: (k) => Array.from({ length: frames }, (_, f) => dv[f * nseg + k]) };
}

function loadSim(key, siteUm) {
  const id = `${key}_${Math.round(siteUm)}`;
  if (!simCache.has(id)) {
    const nseg = GEOM[cond(key).morph].nseg;
    simCache.set(id, fetch(`${DATA}sims/${id}.bin`).then((r) => r.arrayBuffer()).then((b) => decode(b, nseg)));
  }
  return simCache.get(id);
}

// ---------------------------------------------------------------- 3D views
const views = {};
function baseColors(geom, { ca = null } = {}) {
  const col = new Float32Array(geom.nseg * 3), grey = hex(css("--passive")), orig = hex(css("--orig")), grown = hex(css("--grown"));
  for (const s of geom.sections) for (let i = 0; i < s.nseg; i++) {
    const k = s.seg0 + i; let c = grey;
    if (s.target) c = s.dist[i] <= 100.8 ? orig : grown;
    if (s.kind === "soma") c = hex(css("--ink2"));
    col.set(c, k * 3);
  }
  if (ca) { const c = cond(); const gmax = Math.max(...c.gbar_target, 1e-9);
    c.target_segs.forEach((k, j) => col.set(ramp(CA_MAP, c.gbar_target[j] / gmax), k * 3)); }
  return col;
}

function drawMorph() {
  const v = views.morph, geom = GEOM[state.morph];
  if (v.geom !== geom) v.setGeometry(geom);
  const caOn = state.morph === "long" && state.profile !== "none";
  v.colorComps(baseColors(geom, { ca: caOn }));
  v.setMarkers([{ comp: site().syn_seg, color: css("--accent"), size: 7 }]);
  const c = cond(), gmax = caOn ? Math.max(...c.gbar_target) : 0;
  $("legend-morph").innerHTML = (caOn
    ? `<span><i style="background:linear-gradient(90deg,#fde7b0,#f59e2b,#d6420f)"></i>Ca<sub>LVA</sub> density 0–${gmax.toFixed(1)} mS/cm²</span>`
    : `<span><i style="background:var(--orig)"></i>original dendrite</span>` + (state.morph === "long" ? `<span><i style="background:var(--grown)"></i>grown extension</span>` : ""))
    + `<span><i style="background:var(--accent);height:10px;width:10px;border-radius:50%"></i>synapse at ${site().site} µm</span>`
    + `<span style="margin-left:auto">Drag to rotate · scroll to zoom · right-drag to pan</span>`;
}

// ---------------------------------------------------------------- experiments tab
async function drawExperiments() {
  const c = cond(), pas = cond(state.morph === "short" ? "short_none" : "long_none"), shortC = cond("short_none");
  const caOn = state.morph === "long" && state.profile !== "none";
  const col = caOn ? PROFILE_COLOR[state.profile] : css("--ink");
  const x = (cc) => cc.sites.map((s) => s.site), pick = (cc, k) => cc.sites.map((s) => s[k]);
  const onx = (xv) => { const arr = sites().map((s) => Math.abs(s.site - xv)); setSite(arr.indexOf(Math.min(...arr))); };
  const base = { xlabel: "Synapse distance from soma (µm)", xlim: [0, 405], vline: site().site, onx };
  const grey = css("--passive");
  const ser = (k) => [
    { x: x(shortC), y: pick(shortC, k), color: grey, dash: true },
    ...(state.morph === "long" ? [{ x: x(cond("long_none")), y: pick(cond("long_none"), k), color: caOn ? grey : col, dots: !caOn }] : []),
    ...(caOn ? [{ x: x(c), y: pick(c, k), color: col, dots: true, width: 2 }] : [])];
  plot($("p-soma"), { ...base, ylabel: "Somatic EPSP (mV)", series: ser("peak_soma") });
  plot($("p-syn"), { ...base, ylabel: "Local EPSP (mV)", series: ser("peak_syn") });
  if (caOn) {
    const p = cond("long_none");
    plot($("p-boost"), { ...base, ylabel: "Ca_LVA boost (mV)", hlines: [10],
      series: [{ x: x(c), y: c.sites.map((s, i) => s.peak_syn - p.sites[i].peak_syn), color: col, dots: true, width: 2 },
               { x: x(c), y: c.sites.map((s, i) => s.peak_tip - p.sites[i].peak_tip), color: col, dash: true }],
      legend: [["at the synapse", col], ["at the tip", col, true]] });
  } else plot($("p-boost"), { ...base, series: [], ylim: [0, 1], message: "Switch dendritic Ca_LVA on to see its boost" });
  const now = await loadSim(condKey(), site().site);
  const ser2 = [{ x: now.tHi, y: now.soma, color: col, width: 2 }, { x: now.tHi, y: now.syn, color: col, dash: true }];
  if (caOn) { const ref = await loadSim("long_none", site().site);
    ser2.unshift({ x: ref.tHi, y: ref.soma, color: grey, width: 1.6 }, { x: ref.tHi, y: ref.syn, color: grey, dash: true }); }
  plot($("p-tr"), { xlabel: "Time from input (ms)", ylabel: "ΔV (mV)", xlim: [-5, 100], series: ser2,
    legend: [["soma", css("--ink")], ["synapse", css("--ink"), true]] });
}

// ---------------------------------------------------------------- electrophysiology tab
async function drawEphys() {
  const v = views.ephys, geom = GEOM[state.morph];
  if (v.geom !== geom) { v.setGeometry(geom); state.electrodes = []; }
  v.colorComps(baseColors(geom));
  v.setMarkers([{ comp: site().syn_seg, color: css("--accent"), size: 7 },
    ...state.electrodes.map((k, i) => ({ comp: k, color: ELECTRODE_COLORS[i], size: 6 }))]);
  const d = await loadSim(condKey(), site().site);
  const series = [{ x: d.tHi, y: d.soma, color: css("--ink"), width: 2 }, { x: d.tHi, y: d.syn, color: css("--accent"), width: 1.6 }];
  const legend = [["soma", css("--ink")], [`synapse (${site().site} µm)`, css("--accent")]];
  state.electrodes.forEach((k, i) => { series.push({ x: d.tFr, y: d.comp(k), color: ELECTRODE_COLORS[i], width: 1.6 });
    legend.push([`electrode ${i + 1} (${compDist(geom, k)} µm)`, ELECTRODE_COLORS[i]]); });
  plot($("p-ephys"), { xlabel: "Time from input (ms)", ylabel: "ΔV (mV)", xlim: [-5, 100], series, legend });
  $("electrodes").innerHTML = state.electrodes.map((k, i) =>
    `<span class="chip"><i style="background:${ELECTRODE_COLORS[i]}"></i>${compLabel(geom, k)}<button data-i="${i}" aria-label="Remove">×</button></span>`).join("");
  $("electrodes").querySelectorAll("button").forEach((b) => (b.onclick = () => { state.electrodes.splice(+b.dataset.i, 1); drawEphys(); }));
}
function compSection(geom, k) { return geom.sections.find((s) => k >= s.seg0 && k < s.seg0 + s.nseg); }
function compDist(geom, k) { const s = compSection(geom, k); return Math.round(s.dist[k - s.seg0]); }
function compLabel(geom, k) { const s = compSection(geom, k); return `${s.kind === "soma" ? "soma" : s.name}, ${compDist(geom, k)} µm`; }

// ---------------------------------------------------------------- voltage imaging tab
let vsdData = null;
async function drawVSD() {
  const v = views.vsd, geom = GEOM[state.morph];
  if (v.geom !== geom) v.setGeometry(geom);
  vsdData = await loadSim(condKey(), site().site);
  $("frame").max = vsdData.frames - 1;
  v.setMarkers([{ comp: site().syn_seg, color: "#ffffff", size: 5 }]);
  renderFrame();
  const stops = INFERNO.map((c, i) => `rgb(${c.map((x) => Math.round(x * 255)).join(",")}) ${(i / (INFERNO.length - 1)) * 100}%`).join(",");
  $("colorbar").innerHTML = `ΔV from rest (mV)<div class="bar" style="background:linear-gradient(90deg,${stops})"></div>
    <div class="ticks"><span>0</span><span>${state.range / 2}</span><span>≥ ${state.range}</span></div>`;
}
function renderFrame() {
  if (!vsdData) return;
  const f = state.frame, n = vsdData.nseg, col = new Float32Array(n * 3);
  for (let k = 0; k < n; k++) col.set(ramp(INFERNO, Math.sqrt(Math.max(0, vsdData.dv[f * n + k]) / state.range)), k * 3);
  views.vsd.colorComps(col);
  const t = vsdData.tFr[f]; $("timeOut").textContent = `${t >= 0 ? "+" : "−"}${Math.abs(t).toFixed(1)} ms`; $("frame").value = f;
  plot($("p-vsd"), { xlabel: "Time from input (ms)", ylabel: "ΔV (mV)", xlim: [-5, 100], vline: t,
    series: [{ x: vsdData.tHi, y: vsdData.soma, color: css("--ink"), width: 1.8 }, { x: vsdData.tHi, y: vsdData.syn, color: css("--accent") }],
    legend: [["soma", css("--ink")], ["synapse", css("--accent")]] });
}
let last = 0;
function tick(ts) {
  if (state.playing) {
    const msPerSec = 20 * state.speed, dt = last ? (ts - last) / 1000 : 0;
    state._acc = (state._acc || 0) + dt * msPerSec / M.frame_ms;
    if (state._acc >= 1) { const adv = Math.floor(state._acc); state._acc -= adv;
      state.frame = (state.frame + adv) % vsdData.frames; renderFrame(); }
  }
  last = ts; requestAnimationFrame(tick);
}

// ---------------------------------------------------------------- readout and controls
function readout() {
  const s = site(), caOn = state.morph === "long" && state.profile !== "none";
  let event = "";
  if (caOn) { const p = cond("long_none").sites[state.siteIdx];
    const boost = Math.max(s.peak_syn - p.peak_syn, s.peak_tip - p.peak_tip);
    event = `<span class="badge ${boost > 10 ? "yes" : "no"}">${boost > 10 ? "Ca<sub>LVA</sub> event" : "no Ca<sub>LVA</sub> event"} (boost ${boost.toFixed(1)} mV)</span>`; }
  $("readout").innerHTML = `<h2>This simulation</h2><dl>
    <dt>Somatic EPSP</dt><dd>${s.peak_soma.toFixed(2)} mV</dd>
    <dt>Local EPSP</dt><dd>${s.peak_syn.toFixed(1)} mV</dd>
    <dt>At the tip</dt><dd>${s.peak_tip.toFixed(1)} mV</dd>
    <dt>Resting potential</dt><dd>${s.rest.toFixed(1)} mV</dd></dl>${event}`;
}

function setSite(i) { state.siteIdx = i; $("site").value = i; refresh(); }

function syncControls() {
  const short = state.morph === "short";
  $("site").max = sites().length - 1; if (state.siteIdx > sites().length - 1) state.siteIdx = sites().length - 1;
  $("site").value = state.siteIdx; $("siteOut").textContent = `${site().site} µm`;
  for (const id of ["profile", "g", "shift"]) $(id).querySelectorAll("button").forEach((b) => (b.disabled = short || (id !== "profile" && state.profile === "none")));
  $("morphHint").textContent = short ? "Original reconstruction: the target dendrite ends at 100.8 µm (no dendritic Ca_LVA)."
    : "The same dendrite grown to 400 µm.";
  for (const [id, key] of [["morph", "morph"], ["profile", "profile"], ["g", "g"], ["shift", "shift"]])
    $(id).querySelectorAll("button").forEach((b) => b.classList.toggle("on", b.dataset.v === state[key]));
}

async function refresh() {
  syncControls(); readout();
  if (state.tab === "morph") drawMorph();
  if (state.tab === "exp") await drawExperiments();
  if (state.tab === "ephys") await drawEphys();
  if (state.tab === "vsd") await drawVSD();
}

function wire() {
  for (const id of ["morph", "profile", "g", "shift"])
    $(id).querySelectorAll("button").forEach((b) => (b.onclick = () => { state[id] = b.dataset.v; vsdData = null; refresh(); }));
  $("site").oninput = (e) => setSite(+e.target.value);
  document.querySelectorAll(".tabs button").forEach((b) => (b.onclick = () => {
    state.tab = b.dataset.tab;
    document.querySelectorAll(".tabs button").forEach((x) => x.classList.toggle("active", x === b));
    document.querySelectorAll(".view").forEach((v) => (v.hidden = v.dataset.view !== state.tab));
    requestAnimationFrame(refresh);
  }));
  $("play").onclick = () => { state.playing = !state.playing; $("play").textContent = state.playing ? "❚❚" : "▶"; };
  $("frame").oninput = (e) => { state.frame = +e.target.value; renderFrame(); };
  $("speed").onchange = (e) => (state.speed = +e.target.value);
  $("range").onchange = (e) => { state.range = +e.target.value; drawVSD(); };
  views.ephys.onPick = (k) => { if (state.electrodes.length >= 4) state.electrodes.shift(); state.electrodes.push(k); drawEphys(); };
  window.addEventListener("resize", () => refresh());
}

async function main() {
  M = await (await fetch(`${DATA}manifest.json`)).json();
  for (const m of ["short", "long"]) GEOM[m] = await (await fetch(`${DATA}geometry_${m}.json`)).json();
  views.morph = new Cell3D($("c3d-morph")); views.ephys = new Cell3D($("c3d-ephys")); views.vsd = new Cell3D($("c3d-vsd"));
  wire(); await refresh(); requestAnimationFrame(tick);
}
main();
