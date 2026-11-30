// Browse page: filters, search, sort by any numeric column, and a starred shortlist.

const STAR_KEY = "econ-tracker-shortlist";
const SORTABLE = ["close", "pct", "open", "high", "low", "prev_close", "volume"];

function loadStars() {
  try { return new Set(JSON.parse(localStorage.getItem(STAR_KEY) || "[]")); }
  catch { return new Set(); }
}
function saveStars(stars) {
  try { localStorage.setItem(STAR_KEY, JSON.stringify([...stars])); } catch { /* storage unavailable */ }
}

(async function () {
  let data;
  try { data = await loadData(); } catch (err) { return showError(err); }
  const latest = latestWithChange(data);
  const stars = loadStars();
  const $ = id => document.getElementById(id);

  const fill = (sel, values) => values.forEach(v => sel.insertAdjacentHTML("beforeend", `<option>${esc(v)}</option>`));
  fill($("f-sector"), [...new Set(latest.map(r => r.sector))].sort());
  fill($("f-type"), [...new Set(latest.map(r => r.asset_type).filter(Boolean))].sort());
  SORTABLE.forEach(c => $("sort-col").insertAdjacentHTML("beforeend", `<option value="${c}">${LABELS[c]}</option>`));
  $("sort-col").value = "pct";

  function render() {
    const q = $("search").value.trim().toLowerCase();
    const sector = $("f-sector").value, type = $("f-type").value, dir = $("f-dir").value;
    const col = $("sort-col").value, asc = $("sort-dir").value === "asc";
    let rows = latest.filter(r =>
      (!q || r.item.toLowerCase().includes(q)) &&
      (!sector || r.sector === sector) &&
      (!type || r.asset_type === type) &&
      (!dir || cls(r.pct) === dir) &&
      (!$("only-starred").checked || stars.has(r.item_id)));
    rows.sort((a, b) => {
      const av = a[col], bv = b[col];
      if (av == null && bv == null) return a.item.localeCompare(b.item);
      if (av == null) return 1;   // empty values always last
      if (bv == null) return -1;
      return (asc ? av - bv : bv - av) || a.item.localeCompare(b.item);
    });

    const head = c => {
      const arrow = c === col ? (asc ? "▲" : "▼") : "";
      return `<th class="num sortable" data-col="${c}">${LABELS[c]} <span class="arrow">${arrow}</span></th>`;
    };
    $("table").innerHTML =
      `<thead><tr><th>★</th><th>Item</th><th>Sector</th><th>Type</th>${SORTABLE.map(head).join("")}<th>Unit</th><th>Market date</th></tr></thead><tbody>` +
      (rows.length ? rows.map(r => `<tr>
        <td><button class="star ${stars.has(r.item_id) ? "on" : ""}" data-id="${esc(r.item_id)}" aria-label="Star ${esc(r.item)}" title="Add to shortlist">${stars.has(r.item_id) ? "★" : "☆"}</button></td>
        <td><div class="item-name">${esc(r.item)}</div><div class="item-sub">${esc(r.symbol)}</div></td>
        <td>${esc(r.sector)}</td>
        <td><span class="pill">${esc(r.asset_type || "—")}</span></td>
        ${SORTABLE.map(c => `<td class="num ${c === "pct" ? cls(r.pct) : ""}">${fmtVal(c, r[c])}</td>`).join("")}
        <td class="item-sub">${esc(r.unit)}</td>
        <td>${esc(r.market_date)}</td></tr>`).join("")
        : `<tr><td colspan="13" class="item-sub">No items match these filters.</td></tr>`) +
      `</tbody>`;
    $("count").textContent = `Showing ${rows.length} of ${latest.length} items · ${stars.size} on your shortlist · data for ${data.dates[data.dates.length - 1] || "—"}`;
  }

  ["search", "f-sector", "f-type", "f-dir", "sort-col", "sort-dir", "only-starred"].forEach(id =>
    $(id).addEventListener(id === "search" ? "input" : "change", render));
  $("reset").addEventListener("click", () => {
    $("search").value = ""; $("f-sector").value = ""; $("f-type").value = ""; $("f-dir").value = "";
    $("sort-col").value = "pct"; $("sort-dir").value = "desc"; $("only-starred").checked = false;
    render();
  });
  $("table").addEventListener("click", e => {
    const star = e.target.closest(".star");
    if (star) {
      const id = star.dataset.id;
      stars.has(id) ? stars.delete(id) : stars.add(id);
      saveStars(stars);
      return render();
    }
    const th = e.target.closest("th.sortable");
    if (th) {
      if ($("sort-col").value === th.dataset.col) $("sort-dir").value = $("sort-dir").value === "asc" ? "desc" : "asc";
      else { $("sort-col").value = th.dataset.col; $("sort-dir").value = "desc"; }
      render();
    }
  });
  render();
})();
