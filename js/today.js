// Today page: last run, source status, counts, latest values, biggest moves.

(async function () {
  let data;
  try { data = await loadData(); } catch (err) { return showError(err); }
  const { status, dates } = data;
  const latest = latestWithChange(data);
  const previous = dates.length > 1 ? dates[dates.length - 2] : null;

  document.getElementById("run-line").textContent =
    `Last run: ${fmtTime(status.run_time)} (${status.run_time} UTC).`;

  // Health score for today: average of health_sign × % change since the previous run.
  const signed = latest.filter(r => r.pct != null).map(r => r.health_sign * r.pct);
  const score = mean(signed);
  const okCount = status.sources.filter(s => s.ok).length;
  const tiles = [
    ["Items today", status.items, `of ${status.sources.length} tracked`],
    ["Days with data", status.days_with_success, `since ${status.first_run_date || "—"}`],
    ["Sources OK", `${okCount}/${status.sources.length}`, okCount === status.sources.length ? "all working" : "see status"],
    ["New today", status.new_today.length, status.new_today.join(", ") || "none"],
    ["Gone today", status.gone_today.length, status.gone_today.join(", ") || "none"],
    ["Health score", score == null ? "—" : fmtPct(score), score == null ? "needs 2 days" : "avg. signed change"],
  ];
  document.getElementById("stats").innerHTML = tiles.map(([label, value, sub]) =>
    `<div class="stat"><div class="label">${esc(label)}</div><div class="value ${label === "Health score" ? cls(score) : ""}">${esc(value)}</div><div class="sub">${esc(sub)}</div></div>`
  ).join("");

  // Biggest moves
  const moves = biggestMoves(latest);
  document.getElementById("moves-sub").textContent = previous
    ? `${shortDate(previous)} → ${shortDate(dates[dates.length - 1])}. Ranked by the size of the percent change in close, up or down; top ${TOP_MOVES}.`
    : "Moves appear after the second daily run.";
  document.getElementById("moves").innerHTML = moves.length
    ? `<thead><tr><th>Item</th><th class="num">Old close</th><th class="num">New close</th><th class="num">Change</th></tr></thead><tbody>` +
      moves.map(m => `<tr><td class="item-name">${esc(m.item)}</td><td class="num">${fmtNum(m.old_close)}</td><td class="num">${fmtNum(m.close)}</td><td class="num ${cls(m.pct)}">${fmtPct(m.pct)}</td></tr>`).join("") + `</tbody>`
    : `<tbody><tr><td class="item-sub">No moves to show yet.</td></tr></tbody>`;

  // Sources
  document.getElementById("sources-sub").textContent = `Run date ${status.run_date || "—"} (UTC). Count = rows each source added today.`;
  document.getElementById("sources").innerHTML =
    `<thead><tr><th>Source</th><th>Symbol</th><th>Status</th><th class="num">Count</th></tr></thead><tbody>` +
    status.sources.map(s => `<tr><td>${esc(s.name)}</td><td><span class="pill">${esc(s.symbol || "")}</span></td><td class="${s.ok ? "ok" : "fail"}" title="${esc(s.error || "")}">${s.ok ? "✓ OK" : "✗ Failed"}</td><td class="num">${s.count}</td></tr>`).join("") +
    `</tbody>`;

  // Latest values
  const sorted = [...latest].sort((a, b) => a.item.localeCompare(b.item));
  document.getElementById("latest").innerHTML =
    `<thead><tr><th>Item</th><th>Sector</th><th class="num">Close</th><th class="num">Change</th><th class="num">Change %</th><th>Unit</th><th>Market date</th></tr></thead><tbody>` +
    sorted.map(r => `<tr>
      <td><div class="item-name">${esc(r.item)}</div><div class="item-sub">${esc(r.symbol)}</div></td>
      <td>${esc(r.sector)}</td>
      <td class="num">${fmtNum(r.close)}</td>
      <td class="num ${cls(r.change)}">${r.change == null ? "—" : (r.change > 0 ? "+" : "") + fmtNum(r.change)}</td>
      <td class="num ${cls(r.pct)}">${fmtPct(r.pct)}</td>
      <td class="item-sub">${esc(r.unit)}</td>
      <td>${esc(r.market_date)}</td></tr>`).join("") +
    `</tbody>`;
})();
