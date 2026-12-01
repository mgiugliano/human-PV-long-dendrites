// Minimal line plot on a canvas: axes, ticks, labels, series (solid/dashed), vertical cursor, click-to-x.
const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();

function ticks(lo, hi, n = 5) {
  const span = hi - lo || 1, step0 = span / n, mag = 10 ** Math.floor(Math.log10(step0));
  const step = [1, 2, 2.5, 5, 10].map((f) => f * mag).find((s) => span / s <= n) || 10 * mag;
  const out = []; for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) out.push(+v.toFixed(10));
  return out;
}

export function plot(canvas, opt) {
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const W = canvas.clientWidth, H = canvas.clientHeight;
  if (!W || !H) return;
  canvas.width = W * dpr; canvas.height = H * dpr;
  const g = canvas.getContext("2d"); g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, W, H);
  const L = 50, R = 12, T = 10, B = 36, w = W - L - R, h = H - T - B;
  const all = opt.series.flatMap((s) => s.y.filter(Number.isFinite));
  let [x0, x1] = opt.xlim || [Math.min(...opt.series.flatMap((s) => s.x)), Math.max(...opt.series.flatMap((s) => s.x))];
  let [y0, y1] = opt.ylim || [Math.min(0, ...all), Math.max(...all, 1e-3)];
  if (!opt.ylim) { const pad = (y1 - y0) * 0.06; y0 -= y0 < 0 ? pad : 0; y1 += pad; }
  const X = (v) => L + ((v - x0) / (x1 - x0)) * w, Y = (v) => T + h - ((v - y0) / (y1 - y0)) * h;
  g.font = "11px Inter, system-ui, sans-serif"; g.strokeStyle = css("--line"); g.fillStyle = css("--ink2"); g.lineWidth = 1;
  g.textAlign = "center"; g.textBaseline = "top";
  for (const t of ticks(x0, x1)) { g.beginPath(); g.moveTo(X(t), T + h); g.lineTo(X(t), T + h + 4); g.stroke(); g.fillText(t, X(t), T + h + 6); }
  g.textAlign = "right"; g.textBaseline = "middle";
  for (const t of ticks(y0, y1)) {
    g.globalAlpha = 0.6; g.beginPath(); g.moveTo(L, Y(t)); g.lineTo(L + w, Y(t)); g.stroke(); g.globalAlpha = 1;
    g.fillText(t, L - 6, Y(t));
  }
  g.strokeStyle = css("--ink2"); g.beginPath(); g.moveTo(L, T); g.lineTo(L, T + h); g.lineTo(L + w, T + h); g.stroke();
  g.textAlign = "center"; g.textBaseline = "bottom"; g.fillText(opt.xlabel || "", L + w / 2, H - 2);
  g.save(); g.translate(12, T + h / 2); g.rotate(-Math.PI / 2); g.textBaseline = "top"; g.fillText(opt.ylabel || "", 0, -8); g.restore();
  g.save(); g.beginPath(); g.rect(L, T, w, h); g.clip();
  for (const hl of opt.hlines || []) { g.setLineDash([2, 3]); g.strokeStyle = css("--ink2"); g.beginPath(); g.moveTo(L, Y(hl)); g.lineTo(L + w, Y(hl)); g.stroke(); g.setLineDash([]); }
  for (const s of opt.series) {
    g.strokeStyle = s.color; g.lineWidth = s.width || 1.6; g.setLineDash(s.dash ? [5, 4] : []); g.beginPath();
    let pen = false;
    s.x.forEach((xv, i) => { const yv = s.y[i]; if (!Number.isFinite(yv)) { pen = false; return; }
      pen ? g.lineTo(X(xv), Y(yv)) : g.moveTo(X(xv), Y(yv)); pen = true; });
    g.stroke();
    if (s.dots) { g.fillStyle = s.color; s.x.forEach((xv, i) => { if (Number.isFinite(s.y[i])) { g.beginPath(); g.arc(X(xv), Y(s.y[i]), 1.8, 0, 7); g.fill(); } }); }
  }
  g.setLineDash([]);
  if (opt.vline !== undefined) { g.strokeStyle = css("--accent"); g.globalAlpha = 0.5; g.lineWidth = 1.5; g.beginPath(); g.moveTo(X(opt.vline), T); g.lineTo(X(opt.vline), T + h); g.stroke(); g.globalAlpha = 1; }
  g.restore();
  if (opt.legend) {
    g.textAlign = "left"; g.textBaseline = "middle"; let yy = T + 10;
    for (const [label, color, dash] of opt.legend) {
      g.strokeStyle = color; g.lineWidth = 2; g.setLineDash(dash ? [5, 4] : []); g.beginPath(); g.moveTo(L + w - 150, yy); g.lineTo(L + w - 128, yy); g.stroke();
      g.setLineDash([]); g.fillStyle = css("--ink"); g.fillText(label, L + w - 122, yy); yy += 15;
    }
  }
  if (opt.message) { g.fillStyle = css("--ink2"); g.textAlign = "center"; g.font = "13px Inter, system-ui, sans-serif"; g.fillText(opt.message, L + w / 2, T + h / 2); }
  canvas.onclick = opt.onx ? (e) => { const r = canvas.getBoundingClientRect(); opt.onx(x0 + ((e.clientX - r.left - L) / w) * (x1 - x0)); } : null;
}
