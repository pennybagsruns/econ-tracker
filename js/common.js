// Shared code for all three pages: loading the data files, the move rule,
// number formatting, and small SVG charts. Every number on the site is
// computed here in the browser from data/history.csv and data/status.json.

const NUMERIC = ["open", "high", "low", "close", "prev_close", "volume"];
const LABELS = {
  open: "Open", high: "High", low: "Low", close: "Close",
  prev_close: "Prev. close", volume: "Volume", pct: "Change %",
};
const PALETTE = [
  "#1f4e79", "#d1495b", "#edae49", "#00798c", "#6a4c93",
  "#30a14e", "#8c564b", "#e07a1f", "#4d4d4d", "#c51b7d",
];
const TOP_MOVES = 5;

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

function parseCSV(text) {
  const rows = [];
  let row = [], field = "", quoted = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) {
      if (c === '"' && text[i + 1] === '"') { field += '"'; i++; }
      else if (c === '"') quoted = false;
      else field += c;
    } else if (c === '"') quoted = true;
    else if (c === ",") { row.push(field); field = ""; }
    else if (c === "\n" || c === "\r") {
      if (c === "\r" && text[i + 1] === "\n") i++;
      row.push(field); rows.push(row); row = []; field = "";
    } else field += c;
  }
  if (field !== "" || row.length) { row.push(field); rows.push(row); }
  const [header, ...body] = rows.filter(r => r.length > 1 || r[0] !== "");
  return body.map(r => {
    const o = {};
    header.forEach((h, i) => { o[h] = r[i] ?? ""; });
    for (const k of NUMERIC.concat(["health_sign"])) o[k] = o[k] === "" || o[k] == null ? null : Number(o[k]);
    return o;
  });
}

async function loadData() {
  const [hist, stat] = await Promise.all([
    fetch("data/history.csv", { cache: "no-cache" }),
    fetch("data/status.json", { cache: "no-cache" }),
  ]);
  if (!hist.ok || !stat.ok) throw new Error("The data files are not there yet. They appear after the first daily run.");
  const rows = parseCSV(await hist.text());
  const status = await stat.json();
  const dates = [...new Set(rows.map(r => r.date))].sort();
  const itemIds = [...new Set(rows.map(r => r.item_id))].sort();
  const color = {};
  itemIds.forEach((id, i) => { color[id] = PALETTE[i % PALETTE.length]; });
  return { rows, status, dates, itemIds, color };
}

function pctChange(oldV, newV) {
  if (oldV == null || newV == null || oldV === 0) return null;
  return (newV - oldV) / oldV * 100;
}

// Latest value of every item, with its change in close since the previous run
// date in the history (the same move rule the pipeline uses for the Issue).
function latestWithChange(data) {
  const { rows, dates } = data;
  const latest = dates[dates.length - 1];
  const previous = dates.length > 1 ? dates[dates.length - 2] : null;
  const before = new Map(rows.filter(r => r.date === previous).map(r => [r.item_id, r]));
  return rows.filter(r => r.date === latest).map(r => {
    const old = before.get(r.item_id);
    const pct = old ? pctChange(old.close, r.close) : null;
    return { ...r, old_close: old ? old.close : null, change: pct == null ? null : r.close - old.close, pct };
  });
}

function biggestMoves(latest, n = TOP_MOVES) {
  return latest.filter(r => r.pct != null)
    .sort((a, b) => Math.abs(b.pct) - Math.abs(a.pct) || a.item_id.localeCompare(b.item_id))
    .slice(0, n);
}

function fmtNum(v, digits) {
  if (v == null || Number.isNaN(v)) return "—";
  if (digits == null) digits = Math.abs(v) >= 100 ? 2 : Math.abs(v) >= 10 ? 2 : 3;
  return v.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits });
}
function fmtInt(v) { return v == null ? "—" : Math.round(v).toLocaleString("en-US"); }
function fmtPct(v, digits = 2) {
  if (v == null || Number.isNaN(v)) return "—";
  return (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v).toFixed(digits) + "%";
}
function fmtVal(col, v) { return col === "volume" ? fmtInt(v) : col === "pct" ? fmtPct(v) : fmtNum(v); }
function cls(v) { return v == null ? "" : v > 0 ? "up" : v < 0 ? "down" : "flat"; }
function fmtTime(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  return d.toLocaleString("en-US", { dateStyle: "medium", timeStyle: "short" });
}
function mean(xs) { return xs.length ? xs.reduce((a, b) => a + b, 0) / xs.length : null; }
function median(xs) {
  if (!xs.length) return null;
  const s = [...xs].sort((a, b) => a - b), m = Math.floor(s.length / 2);
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
}
function stdev(xs) {
  if (xs.length < 2) return null;
  const m = mean(xs);
  return Math.sqrt(xs.reduce((a, x) => a + (x - m) ** 2, 0) / (xs.length - 1));
}

// ---------- SVG charts ----------

function niceTicks(min, max, count = 5) {
  if (min === max) { const pad = Math.abs(min) * 0.05 || 1; min -= pad; max += pad; }
  const span = max - min;
  const step0 = span / count;
  const mag = 10 ** Math.floor(Math.log10(step0));
  const step = [1, 2, 2.5, 5, 10].map(m => m * mag).find(s => span / s <= count) || 10 * mag;
  const lo = Math.floor(min / step) * step, hi = Math.ceil(max / step) * step;
  const ticks = [];
  for (let v = lo; v <= hi + step / 2; v += step) ticks.push(+v.toFixed(10));
  return ticks;
}

function shortDate(d) {
  const [y, m, day] = d.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, day)).toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
}

// series: [{ name, color, points: [{ x: "YYYY-MM-DD", y }] }]
function lineChart(el, series, opts = {}) {
  const W = 760, H = opts.height || 300, L = 62, R = 16, T = 12, B = 34;
  const xs = [...new Set(series.flatMap(s => s.points.map(p => p.x)))].sort();
  const ys = series.flatMap(s => s.points.map(p => p.y)).filter(v => v != null);
  if (!xs.length || !ys.length) {
    el.innerHTML = `<svg viewBox="0 0 ${W} 80"><text class="empty" x="${W / 2}" y="44" text-anchor="middle">No data to chart yet.</text></svg>`;
    return;
  }
  const ticks = niceTicks(Math.min(...ys, opts.zero ? 0 : Infinity), Math.max(...ys, opts.zero ? 0 : -Infinity));
  const yMin = ticks[0], yMax = ticks[ticks.length - 1];
  const x = i => xs.length === 1 ? L + (W - L - R) / 2 : L + i * (W - L - R) / (xs.length - 1);
  const y = v => T + (yMax - v) / (yMax - yMin || 1) * (H - T - B);
  const yFmt = opts.yFmt || (v => fmtNum(v));
  let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(opts.label || "line chart")}">`;
  s += `<g class="grid">` + ticks.map(t => `<line x1="${L}" x2="${W - R}" y1="${y(t)}" y2="${y(t)}"/><text x="${L - 8}" y="${y(t) + 4}" text-anchor="end">${esc(yFmt(t))}</text>`).join("") + `</g>`;
  if (opts.zero && yMin < 0 && yMax > 0) s += `<line class="zero" x1="${L}" x2="${W - R}" y1="${y(0)}" y2="${y(0)}"/>`;
  const every = Math.max(1, Math.ceil(xs.length / 8));
  s += xs.map((d, i) => (i % every === 0 || i === xs.length - 1) ? `<text x="${x(i)}" y="${H - 10}" text-anchor="middle">${shortDate(d)}</text>` : "").join("");
  const idx = new Map(xs.map((d, i) => [d, i]));
  for (const ser of series) {
    const pts = ser.points.filter(p => p.y != null).sort((a, b) => a.x.localeCompare(b.x));
    if (!pts.length) continue;
    const d = pts.map((p, i) => `${i ? "L" : "M"}${x(idx.get(p.x)).toFixed(1)},${y(p.y).toFixed(1)}`).join("");
    s += `<path d="${d}" fill="none" stroke="${ser.color}" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round"/>`;
    s += pts.map(p => `<circle cx="${x(idx.get(p.x)).toFixed(1)}" cy="${y(p.y).toFixed(1)}" r="${xs.length > 40 ? 1.5 : 3}" fill="${ser.color}"><title>${esc(ser.name)} · ${p.x}: ${esc(yFmt(p.y))}</title></circle>`).join("");
  }
  el.innerHTML = s + `</svg>`;
}

// bars: [{ label, value, color? }] drawn horizontally around a zero line.
function barChart(el, bars, opts = {}) {
  const W = 760, rowH = 26, L = opts.labelWidth || 190, R = 70, T = 6;
  const H = T * 2 + Math.max(1, bars.length) * rowH;
  const vals = bars.map(b => b.value).filter(v => v != null);
  if (!vals.length) {
    el.innerHTML = `<svg viewBox="0 0 ${W} 80"><text class="empty" x="${W / 2}" y="44" text-anchor="middle">${esc(opts.empty || "Not enough history yet.")}</text></svg>`;
    return;
  }
  const lo = Math.min(0, ...vals), hi = Math.max(0, ...vals);
  const span = hi - lo || 1;
  const plotL = L + (lo < 0 ? 64 : 0);  // room for labels on negative bars
  const x = v => plotL + (v - lo) / span * (W - plotL - R);
  const fmt = opts.fmt || (v => fmtNum(v));
  let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(opts.label || "bar chart")}">`;
  s += `<line class="zero" x1="${x(0)}" x2="${x(0)}" y1="0" y2="${H}"/>`;
  bars.forEach((b, i) => {
    const yy = T + i * rowH;
    s += `<text x="${L - 10}" y="${yy + rowH / 2 + 4}" text-anchor="end">${esc(b.label)}</text>`;
    if (b.value == null) return;
    const x0 = x(Math.min(0, b.value)), x1 = x(Math.max(0, b.value));
    const color = b.color || (b.value >= 0 ? "var(--up)" : "var(--down)");
    s += `<rect x="${x0.toFixed(1)}" y="${yy + 4}" width="${Math.max(1, x1 - x0).toFixed(1)}" height="${rowH - 8}" rx="3" fill="${color}"><title>${esc(b.label)}: ${esc(fmt(b.value))}</title></rect>`;
    const right = b.value >= 0;
    s += `<text x="${(right ? x1 + 6 : x0 - 6).toFixed(1)}" y="${yy + rowH / 2 + 4}" text-anchor="${right ? "start" : "end"}">${esc(fmt(b.value))}</text>`;
  });
  el.innerHTML = s + `</svg>`;
}

function showError(err) {
  const box = document.getElementById("notice");
  if (box) box.textContent = err.message || String(err);
  console.error(err);
}

if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("sw.js").catch(err => console.warn("service worker:", err));
  });
}
