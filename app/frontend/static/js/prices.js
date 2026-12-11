// Price data for the product page and the "Followed prices" block (prices module, Emile H.).
//
// The numbers come from the prices API:
//   GET /api/prices/offers?product_id=          every reading, oldest first (the history)
//   GET /api/prices/offers/stats?product_id=    current lowest, 30-day min / max / average, % change
// priceSummary() returns one shape for the pages:
//   { product_id, currency, lowest: offer | null, min_30d, max_30d, avg_30d, change_30d_pct, history: [{ date, price }] }
// If the stats endpoint is missing, the same numbers are worked out from the offers.

import { escapeHTML, getJSON } from "./api.js";

export const DAY = 86400000;

// Once the stats endpoint answers "not built", later calls on this page skip it.
let statsMissing = false;

// offersReq: an offers request the caller already started, so the same URL is not fetched twice.
export async function priceSummary(productId, offersReq) {
  const offers = await (offersReq || getJSON(`/api/prices/offers?product_id=${productId}`));
  if (offers.state !== "data") return offers;
  const summary = fromOffers(productId, offers.data);

  if (!statsMissing) {
    const stats = await getJSON(`/api/prices/offers/stats?product_id=${productId}`);
    if (stats.state === "off") statsMissing = true;
    if (stats.state === "data") {
      const st = stats.data;
      // The best price over time (cheapest store at each moment), so "Good time to buy"
      // compares the price now with the same kind of price, not with every store's average.
      const best = st.lowest_average !== undefined;
      Object.assign(summary, {
        min_30d: Number(best ? st.lowest_min : st.min),
        max_30d: Number(best ? st.lowest_max : st.max),
        avg_30d: Number(best ? st.lowest_average : st.average),
        change_30d_pct: Number(st.change_percent),
      });
    }
  }
  return { state: "data", data: summary };
}

// Latest offer of each store, cheapest first.
export function latestPerStore(offers) {
  const byStore = new Map();
  for (const o of offers) {
    const prev = byStore.get(o.store_id);
    if (!prev || new Date(o.observed_at) > new Date(prev.observed_at)) byStore.set(o.store_id, o);
  }
  return [...byStore.values()].sort((a, b) => Number(a.price) - Number(b.price));
}

function fromOffers(productId, offers) {
  const latest = latestPerStore(offers);
  const lowest = latest[0] || null;

  // History: the best price at the end of each day with a reading. A store's price stays
  // valid until its next reading, so this is the cheapest price a shopper could pay that day.
  const sorted = [...offers].sort((a, b) => new Date(a.observed_at) - new Date(b.observed_at));
  const current = new Map(); // store_id -> its latest price so far
  const days = new Map();
  for (const o of sorted) {
    current.set(o.store_id, Number(o.price));
    const d = new Date(o.observed_at);
    const key = Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate());
    let best = null;
    for (const [store_id, price] of current) if (!best || price < best.price) best = { price, store_id };
    days.set(key, best); // the last reading of the day wins
  }
  const history = [...days.entries()]
    .sort((a, b) => a[0] - b[0])
    .map(([t, v]) => ({ date: new Date(t), price: v.price, store_id: v.store_id }));

  // The 30-day window ends at the newest reading, so older example data still shows numbers.
  const end = history.length ? history[history.length - 1].date.getTime() : Date.now();
  const since = end - 30 * DAY;
  const window = history.filter((h) => h.date.getTime() >= since);
  const prices = window.map((h) => h.price);
  const first = window[0]?.price;
  const now = lowest ? Number(lowest.price) : null;

  return {
    product_id: productId,
    currency: lowest?.currency || "EUR",
    lowest,
    min_30d: prices.length ? Math.min(...prices) : null,
    max_30d: prices.length ? Math.max(...prices) : null,
    avg_30d: prices.length ? prices.reduce((a, b) => a + b, 0) / prices.length : null,
    change_30d_pct: first && now !== null && window.length > 1 ? ((now - first) / first) * 100 : null,
    history,
  };
}

// "▼ 4.3% 30d" in green when the price went down, red when it went up.
export function changeHTML(pct, suffix = "30d") {
  if (pct === null || pct === undefined) return `<span class="s">No change data</span>`;
  const n = Number(pct);
  if (Math.abs(n) < 0.05) return `<span>0.0% ${suffix}</span>`;
  const down = n < 0;
  return `<span class="${down ? "down" : "up"}">${down ? "&#9660;" : "&#9650;"} ${Math.abs(n).toFixed(1)}% ${suffix}</span>`;
}

// Small line for list rows. Green if the price went down over the period, red if up.
export function sparkline(history) {
  const v = history.slice(-30).map((h) => h.price);
  if (v.length < 2) return `<svg class="spark" aria-hidden="true"></svg>`;
  const w = 84, h = 28, lo = Math.min(...v), hi = Math.max(...v), span = hi - lo || 1;
  const pts = v.map((y, i) => `${((i / (v.length - 1)) * w).toFixed(1)},${(h - 3 - ((y - lo) / span) * (h - 6)).toFixed(1)}`).join(" ");
  const colour = v[v.length - 1] <= v[0] ? "var(--down)" : "var(--up)";
  return `<svg class="spark" viewBox="0 0 ${w} ${h}" aria-hidden="true"><polyline points="${pts}" fill="none" stroke="${colour}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
}

// "3h ago", "2d ago", or a date for old readings. Uses Intl.RelativeTimeFormat.
const rtf = new Intl.RelativeTimeFormat("en", { numeric: "auto", style: "narrow" });
export function relativeTime(iso) {
  const t = new Date(iso).getTime();
  if (Number.isNaN(t)) return "";
  const diff = Date.now() - t;
  if (diff < 60000) return "just now";
  const mins = Math.round(diff / 60000);
  if (mins < 60) return rtf.format(-mins, "minute");
  const hours = Math.round(mins / 60);
  if (hours < 24) return rtf.format(-hours, "hour");
  const days = Math.round(hours / 24);
  if (days < 45) return rtf.format(-days, "day");
  return new Date(t).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
}

const RANGES = { "7D": 7, "30D": 30, "90D": 90, All: Infinity };
const RANGE_NAME = { "7D": "7 days", "30D": "30 days", "90D": "90 days", All: "all time" };

// History points inside a range, counted back from the newest reading.
export function pointsInRange(history, range) {
  if (!history.length) return [];
  const end = history[history.length - 1].date.getTime();
  const from = RANGES[range] === Infinity ? -Infinity : end - RANGES[range] * DAY;
  return history.filter((h) => h.date.getTime() >= from);
}

let chartId = 0;

// Price history chart: one line, 3 quiet grid lines, crosshair + tooltip on hover or arrow keys,
// and a "Show as table" toggle with the same numbers. opts: { money, range, storeName(id) }.
export function drawChart(box, history, { money, range, storeName }) {
  const pts = pointsInRange(history, range);
  if (pts.length < 2) {
    box.innerHTML = `<div class="state">Not enough price history for this range yet.</div>`;
    return;
  }

  const id = ++chartId;
  const W = box.clientWidth || 600, H = W < 480 ? 200 : 240, padR = W < 480 ? 72 : 80, padT = 28, padB = 24;
  const lo = Math.min(...pts.map((p) => p.price)), hi = Math.max(...pts.map((p) => p.price));
  const pad = (hi - lo || hi * 0.05 || 1) * 0.15;
  const y0 = lo - pad, y1 = hi + pad;
  const t0 = pts[0].date.getTime(), t1 = pts[pts.length - 1].date.getTime();
  const x = (t) => ((t - t0) / (t1 - t0 || 1)) * (W - padR);
  const y = (p) => padT + (1 - (p - y0) / (y1 - y0)) * (H - padT - padB);
  const fmtDate = (d) => d.toLocaleDateString("en-GB", { day: "numeric", month: "short" });
  const fmtLong = (d) => d.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
  const who = (p) => (p.store_id != null && storeName ? storeName(p.store_id) : "");

  const line = pts.map((p) => `${x(p.date.getTime()).toFixed(1)},${y(p.price).toFixed(1)}`).join(" ");
  const area = `0,${H - padB} ${line} ${x(t1).toFixed(1)},${H - padB}`;
  const grid = [lo, (lo + hi) / 2, hi]
    .map((g) => `<line x1="0" x2="${W - padR}" y1="${y(g)}" y2="${y(g)}" stroke="var(--line)" stroke-width="1"/>
      <text x="${W}" y="${y(g) + 4}" fill="var(--faint)" font-size="11.5" text-anchor="end">${money(g)}</text>`)
    .join("");

  const first = pts[0], last = pts[pts.length - 1];
  const summary = `Price history, ${RANGE_NAME[range]}, from ${money(first.price)} to ${money(last.price)}. Lowest ${money(lo)}, highest ${money(hi)}. Use the arrow keys to move between days.`;
  const rows = [...pts].reverse()
    .map((p) => `<tr><th scope="row">${fmtLong(p.date)}</th><td>${money(p.price)}</td><td>${escapeHTML(who(p) || "–")}</td></tr>`)
    .join("");
  const tableOpen = box.dataset.table === "1";

  box.innerHTML = `
    <div class="chart-plot" style="height:${H}px">
      <svg viewBox="0 0 ${W} ${H}" tabindex="0" role="slider" aria-label="${escapeHTML(summary)}"
        aria-orientation="horizontal" aria-valuemin="1" aria-valuemax="${pts.length}" aria-valuenow="${pts.length}"
        aria-valuetext="${fmtDate(last.date)}: ${money(last.price)}">
        <defs><linearGradient id="pd-fill-${id}" x1="0" x2="0" y1="0" y2="1">
          <stop offset="0" stop-color="var(--accent)" stop-opacity="0.18"/><stop offset="1" stop-color="var(--accent)" stop-opacity="0"/>
        </linearGradient></defs>
        ${grid}
        <polygon points="${area}" fill="url(#pd-fill-${id})"/>
        <polyline class="line" points="${line}" fill="none" stroke="var(--accent)" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>
        <text x="0" y="${H - 4}" fill="var(--faint)" font-size="11.5">${fmtDate(first.date)}</text>
        <text x="${W - padR}" y="${H - 4}" fill="var(--faint)" font-size="11.5" text-anchor="end">${fmtDate(last.date)}</text>
        <g class="cross" opacity="0">
          <line y1="${padT - 6}" y2="${H - padB}" stroke="var(--muted)" stroke-width="1" stroke-dasharray="3 3"/>
          <circle r="5" fill="var(--accent)" stroke="var(--card)" stroke-width="2"/>
        </g>
        <rect width="${W - padR}" height="${H}" fill="transparent" class="hit"/>
      </svg>
      <div class="chart-tip" aria-hidden="true"></div>
    </div>
    <button class="table-toggle" type="button" aria-expanded="${tableOpen}" aria-controls="pd-table-${id}">${tableOpen ? "Hide table" : "Show as table"}</button>
    <div class="table-wrap" id="pd-table-${id}" role="region" tabindex="0" aria-label="Daily lowest prices, newest first" ${tableOpen ? "" : "hidden"}>
      <table class="price-table">
        <thead><tr><th scope="col">Date</th><th scope="col">Lowest price</th><th scope="col">Store</th></tr></thead>
        <tbody>${rows}</tbody>
      </table>
    </div>`;

  const svg = box.querySelector("svg"), cross = box.querySelector(".cross"), tip = box.querySelector(".chart-tip");
  const hit = box.querySelector(".hit"), plot = box.querySelector(".chart-plot");
  let index = pts.length - 1;

  const show = (i) => {
    index = Math.max(0, Math.min(pts.length - 1, i));
    const p = pts[index];
    const px = x(p.date.getTime()), py = y(p.price), r = plot.getBoundingClientRect();
    cross.setAttribute("opacity", "1");
    cross.querySelector("line").setAttribute("x1", px);
    cross.querySelector("line").setAttribute("x2", px);
    cross.querySelector("circle").setAttribute("cx", px);
    cross.querySelector("circle").setAttribute("cy", py);
    const store = who(p);
    tip.innerHTML = `<b>${money(p.price)}</b>${fmtDate(p.date)}${store ? ` · ${escapeHTML(store)}` : ""}`;
    tip.style.left = `${Math.min(Math.max((px / W) * 100, 12), 82)}%`;
    tip.style.top = `${Math.max((py / H) * r.height - 62, -8)}px`;
    tip.style.opacity = "1";
    svg.setAttribute("aria-valuenow", index + 1);
    svg.setAttribute("aria-valuetext", `${fmtDate(p.date)}: ${money(p.price)}${store ? `, ${store}` : ""}`);
  };
  const hide = () => {
    cross.setAttribute("opacity", "0");
    tip.style.opacity = "0";
  };
  const nearest = (e) => {
    const r = svg.getBoundingClientRect();
    const mx = ((e.clientX - r.left) / r.width) * W;
    let best = 0;
    pts.forEach((p, i) => {
      if (Math.abs(x(p.date.getTime()) - mx) < Math.abs(x(pts[best].date.getTime()) - mx)) best = i;
    });
    return best;
  };

  hit.addEventListener("pointermove", (e) => show(nearest(e)));
  hit.addEventListener("pointerdown", (e) => show(nearest(e)));
  hit.addEventListener("pointerleave", () => {
    if (document.activeElement !== svg) hide();
  });
  svg.addEventListener("focus", () => show(index));
  svg.addEventListener("blur", hide);
  svg.addEventListener("keydown", (e) => {
    const step = { ArrowLeft: -1, ArrowDown: -1, ArrowRight: 1, ArrowUp: 1 }[e.key];
    if (step) show(index + step);
    else if (e.key === "Home") show(0);
    else if (e.key === "End") show(pts.length - 1);
    else return;
    e.preventDefault();
  });

  const toggle = box.querySelector(".table-toggle"), wrap = box.querySelector(".table-wrap");
  toggle.addEventListener("click", () => {
    const open = wrap.hasAttribute("hidden");
    wrap.toggleAttribute("hidden", !open);
    box.dataset.table = open ? "1" : "0";
    toggle.setAttribute("aria-expanded", String(open));
    toggle.textContent = open ? "Hide table" : "Show as table";
  });
}
