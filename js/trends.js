// Trends page: an explorer chart plus findings, all computed from history.csv.

// ---- Calculations (pure functions of the history rows) ----

function byItem(rows) {
  const m = new Map();
  for (const r of rows) {
    if (!m.has(r.item_id)) m.set(r.item_id, []);
    m.get(r.item_id).push(r);
  }
  for (const list of m.values()) list.sort((a, b) => a.date.localeCompare(b.date));
  return m;
}

// % change in close from each item's first date in the history to the latest date.
function sinceFirst(data) {
  const latest = data.dates[data.dates.length - 1];
  const out = [];
  for (const [id, list] of byItem(data.rows)) {
    const withClose = list.filter(r => r.close != null);
    const first = withClose[0], last = withClose[withClose.length - 1];
    if (!first || last.date !== latest) continue;
    out.push({ item_id: id, item: last.item, from: first.date, first: first.close, last: last.close, pct: pctChange(first.close, last.close) });
  }
  return out.sort((a, b) => b.pct - a.pct || a.item_id.localeCompare(b.item_id));
}

// For each pair of consecutive run dates: every item's % change in close.
function dailyChanges(data) {
  const index = new Map(data.rows.map(r => [`${r.date}|${r.item_id}`, r]));
  const out = [];
  for (let i = 1; i < data.dates.length; i++) {
    const prev = data.dates[i - 1], d = data.dates[i];
    for (const id of data.itemIds) {
      const a = index.get(`${prev}|${id}`), b = index.get(`${d}|${id}`);
      if (!a || !b) continue;
      const pct = pctChange(a.close, b.close);
      if (pct != null) out.push({ date: d, prev, item_id: id, item: b.item, old: a.close, new: b.close, pct });
    }
  }
  return out;
}

// Health score per date: mean over items of health_sign × % change in close since the item's first date.
function healthScores(data) {
  const firsts = new Map();
  for (const [id, list] of byItem(data.rows)) {
    const f = list.find(r => r.close != null);
    if (f) firsts.set(id, f.close);
  }
  return data.dates.map(d => {
    const parts = data.rows.filter(r => r.date === d && r.close != null && firsts.has(r.item_id))
      .map(r => r.health_sign * pctChange(firsts.get(r.item_id), r.close))
      .filter(v => v != null);
    return { date: d, score: mean(parts), n: parts.length };
  });
}

// ---- Rendering ----

function section(id, heading, paragraphs, how) {
  return `<section class="card finding" id="${id}">
    <h2>${heading}</h2>
    ${paragraphs.map(p => `<p>${p}</p>`).join("")}
    <p class="how"><strong>How it is computed:</strong> ${how}</p>
    <div class="chart" id="${id}-chart"></div>
  </section>`;
}

const b = s => `<strong>${esc(s)}</strong>`;

(async function () {
  let data;
  try { data = await loadData(); } catch (err) { return showError(err); }
  const { dates, rows, itemIds, color } = data;
  const first = dates[0], last = dates[dates.length - 1];
  const names = new Map(rows.map(r => [r.item_id, r.item]));
  const $ = id => document.getElementById(id);

  $("intro").insertAdjacentHTML("beforeend",
    ` The history holds ${b(rows.length + " rows")} for ${b(itemIds.length + " items")} over ${b(dates.length + (dates.length === 1 ? " run date" : " run dates"))}, from ${esc(first)} to ${esc(last)}.`);
  if (dates.length < 2) $("notice").textContent = "Only one day of history so far. The findings fill in as more daily runs are added.";

  // ---- Explorer ----
  const metrics = { indexed: "Close, indexed to 100 at first run", close: "Close", open: "Open", high: "High", low: "Low", prev_close: "Previous close", volume: "Volume" };
  Object.entries(metrics).forEach(([k, v]) => $("metric").insertAdjacentHTML("beforeend", `<option value="${k}">${v}</option>`));
  $("picker").innerHTML = itemIds.map(id =>
    `<label><input type="checkbox" value="${esc(id)}" checked><span class="swatch" style="background:${color[id]}"></span>${esc(names.get(id))}</label>`).join("");
  const groups = byItem(rows);

  function drawExplorer() {
    const metric = $("metric").value;
    const chosen = [...$("picker").querySelectorAll("input:checked")].map(i => i.value);
    const series = chosen.map(id => {
      const list = groups.get(id) || [];
      const base = list.find(r => r.close != null)?.close;
      return {
        name: names.get(id), color: color[id],
        points: list.map(r => ({ x: r.date, y: metric === "indexed" ? (base ? r.close / base * 100 : null) : r[metric] })),
      };
    });
    lineChart($("explorer"), series, {
      label: metrics[metric],
      yFmt: metric === "volume" ? (v => v >= 1e6 ? (v / 1e6).toFixed(1) + "M" : v >= 1e3 ? (v / 1e3).toFixed(0) + "k" : String(v)) : (v => fmtNum(v, metric === "indexed" ? 1 : undefined)),
    });
    $("explorer-how").textContent = metric === "indexed"
      ? "Each line is the item's close on each run date divided by its close on its first run date, times 100, so items with very different prices share one scale. 105 means 5% above where it started."
      : `Each point is the ${metrics[metric].toLowerCase()} column of history.csv for that item and run date. Items have different units (see Browse), so pick a few similar items to compare.`;
  }
  $("metric").addEventListener("change", drawExplorer);
  $("picker").addEventListener("change", drawExplorer);
  $("all").addEventListener("click", () => { $("picker").querySelectorAll("input").forEach(i => { i.checked = true; }); drawExplorer(); });
  $("none").addEventListener("click", () => { $("picker").querySelectorAll("input").forEach(i => { i.checked = false; }); drawExplorer(); });
  drawExplorer();

  // ---- Findings ----
  const html = [];
  const enough = dates.length >= 2;

  // 1. Biggest riser and faller since the first run
  const since = sinceFirst(data);
  const top = since[0], bottom = since[since.length - 1];
  html.push(section("f-since",
    enough && top ? `${esc(top.item)} gained the most since ${esc(top.from)}; ${esc(bottom.item)} did the worst` : "Who rose and who fell since the first run",
    enough && top ? [
      `${b(top.item)} moved from ${fmtNum(top.first)} to ${fmtNum(top.last)}, a change of ${b(fmtPct(top.pct))}. ` +
      `${b(bottom.item)} moved from ${fmtNum(bottom.first)} to ${fmtNum(bottom.last)}, ${b(fmtPct(bottom.pct))}. ` +
      `${since.filter(s => s.pct > 0).length} of ${since.length} items are above where they started and ${since.filter(s => s.pct < 0).length} are below.`,
    ] : ["This finding needs at least two run dates."],
    "for each item, the percent change in <code>close</code> from the item's first date in history.csv to the latest date: (latest − first) ÷ first × 100. The chart ranks every item."));

  // 2. Day with the biggest moves
  const changes = dailyChanges(data);
  const perDay = dates.slice(1).map(d => {
    const day = changes.filter(c => c.date === d);
    return { date: d, avg: mean(day.map(c => Math.abs(c.pct))), n: day.length, biggest: day.sort((a, b2) => Math.abs(b2.pct) - Math.abs(a.pct))[0] };
  }).filter(d => d.avg != null);
  const maxDay = [...perDay].sort((a, b2) => b2.avg - a.avg)[0];
  html.push(section("f-day",
    maxDay ? `${shortDate(maxDay.date)} was the biggest day for moves` : "The day with the biggest moves",
    maxDay ? [
      `On ${b(maxDay.date)} the ${maxDay.n} items moved ${b(fmtPct(maxDay.avg).replace("+", ""))} on average (up or down) compared with the run on ${esc(changes.find(c => c.date === maxDay.date).prev)}. ` +
      `The largest single move that day was ${b(maxDay.biggest.item)} at ${b(fmtPct(maxDay.biggest.pct))}. ` +
      `Across all ${perDay.length} run-to-run comparisons the average move was ${fmtPct(mean(perDay.map(d => d.avg))).replace("+", "")}. Weekend runs repeat Friday's market prices, so they show 0%.`,
    ] : ["This finding needs at least two run dates."],
    "for each run date after the first, take every item's percent change in <code>close</code> from the previous run date, drop the sign, and average them. The chart shows that average for every run date."));

  // 3. Health score
  const scores = healthScores(data);
  const lastScore = scores[scores.length - 1]?.score;
  const best = [...scores].filter(s => s.score != null).sort((a, b2) => b2.score - a.score)[0];
  const worst = [...scores].filter(s => s.score != null).sort((a, b2) => a.score - b2.score)[0];
  html.push(section("f-health",
    enough && lastScore != null ? `On paper, the economy looks ${lastScore > 0.05 ? "healthier" : lastScore < -0.05 ? "weaker" : "about the same as"} ${Math.abs(lastScore) <= 0.05 ? "" : "than "}on ${esc(first)}` : "The economy health score",
    enough && lastScore != null ? [
      `The health score on ${esc(last)} is ${b(fmtPct(lastScore))}. Its best reading so far was ${fmtPct(best.score)} on ${esc(best.date)} and its worst was ${fmtPct(worst.score)} on ${esc(worst.date)}. ` +
      `Seven items count as good news when they rise (oil, copper, lumber, cattle, retail, healthcare and bank stocks); three count as stress when they rise (diesel costs, the 10-year Treasury yield and gold).`,
    ] : ["The score starts at 0% on the first run and fills in from the second run."],
    "for each run date, take each item's percent change in <code>close</code> since its first date in history.csv, multiply by the item's <code>health_sign</code> column (+1 or −1), and average across items. A positive score means the signed changes lean healthy."));

  // 4. Volatility
  const vol = itemIds.map(id => {
    const pcts = changes.filter(c => c.item_id === id).map(c => c.pct);
    return { item_id: id, item: names.get(id), sd: stdev(pcts), n: pcts.length };
  }).filter(v => v.sd != null).sort((a, b2) => b2.sd - a.sd);
  html.push(section("f-vol",
    vol.length ? `${esc(vol[0].item)} is the most volatile item; ${esc(vol[vol.length - 1].item)} is the calmest` : "Which items swing the most",
    vol.length ? [
      `${b(vol[0].item)}'s run-to-run changes have a standard deviation of ${b(vol[0].sd.toFixed(2) + " percentage points")} over ${vol[0].n} changes, ` +
      `against ${b(vol[vol.length - 1].sd.toFixed(2))} for ${b(vol[vol.length - 1].item)}. ` +
      `The median item swings by ${median(vol.map(v => v.sd)).toFixed(2)} points.`,
    ] : ["This finding needs at least three run dates (two changes per item)."],
    "for each item, the sample standard deviation of its percent changes in <code>close</code> from one run date to the next in history.csv. Higher means bigger, less predictable daily moves."));

  // 5. Breadth
  const breadth = dates.slice(1).map(d => {
    const day = changes.filter(c => c.date === d);
    return { date: d, up: day.filter(c => c.pct > 0).length, down: day.filter(c => c.pct < 0).length, n: day.length };
  }).filter(x => x.n);
  const lb = breadth[breadth.length - 1];
  html.push(section("f-breadth",
    lb ? `${lb.up} of ${lb.n} items rose on the latest run` : "How many items rise together",
    lb ? [
      `On ${b(lb.date)}, ${b(lb.up + " items")} rose, ${b(lb.down + " fell")} and ${lb.n - lb.up - lb.down} were unchanged. ` +
      `Across all ${breadth.length} comparisons, the net count (rises minus falls) averaged ${mean(breadth.map(x => x.up - x.down)).toFixed(1)}. ` +
      `When most items move the same way on the same day, the move is broad rather than one sector's story.`,
    ] : ["This finding needs at least two run dates."],
    "for each run date after the first, count the items whose <code>close</code> rose and fell since the previous run date in history.csv. The chart shows rises minus falls."));

  $("findings").innerHTML = html.join("");

  barChart($("f-since-chart"), since.map(s => ({ label: s.item, value: s.pct })), { fmt: v => fmtPct(v), label: "percent change since first run" });
  barChart($("f-day-chart"), perDay.map(d => ({ label: d.date, value: d.avg, color: "var(--accent)" })), { fmt: v => fmtPct(v).replace("+", ""), labelWidth: 110, label: "average absolute move per day" });
  lineChart($("f-health-chart"), [{ name: "Health score", color: "#1f4e79", points: scores.map(s => ({ x: s.date, y: s.score })) }], { zero: true, yFmt: v => fmtPct(v, 1), label: "health score over time", height: 240 });
  barChart($("f-vol-chart"), vol.map(v => ({ label: v.item, value: v.sd, color: color[v.item_id] })), { fmt: v => v.toFixed(2) + " pts", label: "volatility by item", empty: "Needs at least three run dates." });
  barChart($("f-breadth-chart"), breadth.map(x => ({ label: x.date, value: x.up - x.down })), { fmt: v => (v > 0 ? "+" : "") + v, labelWidth: 110, label: "rises minus falls per day" });
})();
