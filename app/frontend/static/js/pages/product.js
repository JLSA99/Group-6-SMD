// Product page: price comparison and history. Owner: Emile H. (prices).
// The answer to a search (README "Theme": product, stores, best deal, timing).
// Reads products (Jose Luis S.), prices (Emile H.) and stores (Sara F.) through their API.
// The three action buttons are slots: each opens a file in ../slots/ that its owner builds.

import { bigMoney, escapeHTML, getJSON, money } from "../api.js";
import { OWNERS, emptyState, errorState, icon, initials, mountShell, notConnected, svg } from "../shell.js";
import { offerLink, productImage } from "../media.js";
import { changeHTML, drawChart, latestPerStore, pointsInRange, priceSummary, relativeTime } from "../prices.js";
import { openAlert } from "../slots/alert-button.js";
import { openAddToList } from "../slots/list-button.js";
import { openAddPurchase } from "../slots/purchase-button.js";

const main = mountShell("search");
const productId = Number(location.pathname.split("/").pop());
const $ = (id) => document.getElementById(id);
const RANGE_LIST = ["7D", "30D", "90D", "All"];

const chevron = svg('<path d="m15 5-7 7 7 7"/>');

// Back goes to the search the visitor came from, else to /search.
function cameFromSearch() {
  try {
    const r = new URL(document.referrer);
    return r.origin === location.origin && r.pathname.startsWith("/search");
  } catch {
    return false;
  }
}
const backLink = () => `<a class="back" href="/search" id="back">${chevron}<span>Back to search</span></a>`;

function loadingHTML() {
  return `${backLink()}
    <div class="pdp" aria-busy="true" aria-label="Loading product">
      <div class="pdp-photo sk-block"></div>
      <div class="pdp-info">
        <i class="sk-line" style="width:90px"></i><i class="sk-line lg" style="width:70%"></i>
        <i class="sk-line xl" style="width:46%"></i><i class="sk-line" style="width:60%"></i>
        <div class="btn-row"><i class="sk-pill"></i><i class="sk-pill"></i><i class="sk-pill"></i></div>
      </div>
    </div>
    <div class="pdp-grid" aria-hidden="true">
      <div class="pdp-col"><div class="card sk-card"></div><div class="card sk-card tall"></div></div>
      <div class="pdp-col"><div class="card sk-card"></div><div class="card sk-card"></div></div>
    </div>`;
}

main.innerHTML = loadingHTML();
wireBack();

function wireBack() {
  const back = $("back");
  if (back && cameFromSearch() && history.length > 1) {
    back.addEventListener("click", (e) => {
      e.preventDefault();
      history.back();
    });
  }
}

async function load() {
  const offersReq = getJSON(`/api/prices/offers?product_id=${productId}`);
  const [products, summary, offers, stores] = await Promise.all([
    getJSON("/api/products"),
    priceSummary(productId, offersReq),
    offersReq,
    getJSON("/api/stores"),
  ]);

  // Until the products module is merged, the page still shows the prices of this id.
  if (products.state === "error") return (main.innerHTML = errorState(products.message));
  const product =
    products.state === "off" ? { id: productId, name: `Product ${productId}` } : (products.data || []).find((p) => p.id === productId);
  if (!product) {
    main.innerHTML = `${backLink()}${emptyState("This product does not exist.", '<a class="btn" href="/search">Search</a>')}`;
    wireBack();
    return;
  }

  document.title = `${product.name} · Shopping Detective`;
  const s = summary.state === "data" ? summary.data : null;
  const storeById = new Map((stores.data || []).map((st) => [st.id, st]));
  const storeName = (id) => storeById.get(id)?.name || `Store ${id}`;
  const cur = s?.currency || "EUR";
  const fmt = (v) => money(v, cur);

  // One row per store: latest reading, with shipping when the stores module knows it.
  const rows = offers.state === "data"
    ? latestPerStore(offers.data)
        .map((o) => {
          const st = storeById.get(o.store_id);
          const ship = st && st.shipping_cost !== undefined && st.shipping_cost !== null ? Number(st.shipping_cost) : null;
          const free = st && st.free_shipping_threshold != null && Number(o.price) >= Number(st.free_shipping_threshold);
          const shipping = ship === null ? null : free ? 0 : ship;
          return { o, st, shipping, total: Number(o.price) + (shipping || 0) };
        })
        .sort((a, b) => a.total - b.total)
    : [];

  const storeCount = rows.length;
  const lowestStore = s?.lowest ? storeName(s.lowest.store_id) : "";

  main.innerHTML = `
    ${backLink()}
    <section class="pdp fade-in" aria-labelledby="pdp-title">
      <div class="pdp-photo">${productImage(product.name, product.image_url, "lg")}</div>
      <div class="pdp-info">
        <div class="pdp-brand">${escapeHTML([product.brand, product.category].filter(Boolean).join(" · ") || "Product")}</div>
        <h1 id="pdp-title">${escapeHTML(product.name)}</h1>
        <p class="pg-owner"><code>prices</code> · by ${OWNERS.emile}</p>
        <div class="pdp-price">
          <div class="s">Lowest now${lowestStore ? ` at ${escapeHTML(lowestStore)}` : ""}</div>
          <div class="price-line">
            <div class="amount">${s?.lowest ? bigMoney(s.lowest.price, cur) : "–"}</div>
            ${s ? `<span class="change-badge">${changeHTML(s.change_30d_pct)}</span>` : ""}
          </div>
          <div class="s">${storeCount ? `Sold by ${storeCount} ${storeCount === 1 ? "store" : "stores"}` : "No store sells this yet"}</div>
        </div>
        <div class="btn-row pdp-actions">
          <button class="btn primary pressable" type="button" id="set-alert">${icon("alerts")}Set alert</button>
          <button class="btn pressable" type="button" id="add-list">${icon("plus")}Add to list</button>
          <button class="btn pressable" type="button" id="add-purchase">${icon("purchases")}Add purchase</button>
        </div>
      </div>
    </section>

    <div class="pdp-grid fade-in">
      <div class="pdp-col">
        <section class="card" aria-labelledby="stores-title">
          <div class="card-head"><h2 id="stores-title">Compare stores</h2><span class="s">Cheapest first</span></div>
          <div id="store-rows"></div>
        </section>

        <section class="card chart-card" aria-labelledby="chart-title">
          <div class="chart-top">
            <h2 id="chart-title">Price history</h2>
            <div class="tabs" role="group" aria-label="Range" id="tabs">
              <span class="pill" aria-hidden="true"></span>
              ${RANGE_LIST.map((r) => `<button class="tab" type="button" aria-pressed="false" data-range="${r}">${r}</button>`).join("")}
            </div>
          </div>
          <div class="chart" id="chart"></div>
        </section>
      </div>

      <div class="pdp-col">
        <section class="card" aria-labelledby="timing">
          <div class="card-head"><h2 id="timing">Good time to buy?</h2></div>
          <div id="verdict"></div>
        </section>

        <section class="card" aria-labelledby="bars-title">
          <div class="card-head"><h2 id="bars-title">Price by store</h2><span class="s">Latest price</span></div>
          <div id="bars"></div>
        </section>
      </div>
    </div>`;
  wireBack();

  renderStores($("store-rows"), rows, offers, product, fmt);
  renderBars($("bars"), rows, offers, fmt);
  renderChart(s, summary, storeName, fmt);
  renderVerdict($("verdict"), s, fmt);

  $("set-alert").addEventListener("click", () => openAlert(product, s));
  $("add-list").addEventListener("click", () => openAddToList(product));
  $("add-purchase").addEventListener("click", () => openAddPurchase(product, s));
}

// ---------- compare stores ----------
function renderStores(box, rows, offers, product, fmt) {
  if (offers.state === "off") return (box.innerHTML = notConnected("Prices", OWNERS.emile));
  if (offers.state === "error") return (box.innerHTML = errorState(offers.message));
  if (!rows.length) return (box.innerHTML = emptyState("No store sells this product yet."));

  const best = rows[0].total;
  box.innerHTML = rows
    .map(({ o, st, shipping, total }, i) => {
      const name = st?.name || `Store ${o.store_id}`;
      const link = offerLink(o, st, product.name);
      const verb = link?.exact ? "View product" : "Search at store";
      const label = link
        ? `${link.exact ? "View" : "Search for"} ${product.name} at ${name}, ${fmt(total)} (opens in a new tab)`
        : "";
      const ship = shipping === null ? `<span class="quiet">Shipping not listed</span>` : shipping === 0 ? "Free shipping" : `+ ${fmt(shipping)} shipping`;
      const diff = i === 0 ? "" : `<small class="diff">+${fmt(total - best)}</small>`;
      const inner = `
        <span class="store-tile" aria-hidden="true">${escapeHTML(initials(name))}</span>
        <span class="offer-main">
          <span class="offer-name">${escapeHTML(name)}${i === 0 ? '<span class="best">Best deal</span>' : ""}</span>
          <span class="offer-meta">Updated ${escapeHTML(relativeTime(o.observed_at))} · ${ship}</span>
        </span>
        <span class="offer-price"><b>${fmt(total)}</b>${diff}</span>
        ${link ? `<span class="offer-go"><span class="go-text">${verb}</span>${icon("out")}</span>` : `<span class="offer-go none">No link</span>`}`;
      return link
        ? `<a class="offer pressable" href="${escapeHTML(link.href)}" target="_blank" rel="noopener noreferrer" aria-label="${escapeHTML(label)}">${inner}</a>`
        : `<div class="offer">${inner}</div>`;
    })
    .join("");
}

// ---------- price by store: shared scale, best one in the accent ----------
// Bars start just under the lowest price, not at 0: from 0, 959 € and 1089 € look the same.
// The start sits below the lowest by half the spread, and by at least 5% of the lowest price,
// so the cheapest bar always shows and a few cents of difference still look like a few cents.
function barScale(prices) {
  const lo = Math.min(...prices), hi = Math.max(...prices);
  if (!(hi > lo)) return () => 1; // one store, or all the same price
  const start = Math.max(0, lo - Math.max((hi - lo) / 2, lo * 0.05));
  return (price) => (price - start) / (hi - start);
}

function renderBars(box, rows, offers, fmt) {
  if (offers.state === "off") return (box.innerHTML = notConnected("Prices", OWNERS.emile));
  if (offers.state === "error") return (box.innerHTML = errorState(offers.message));
  if (!rows.length) return (box.innerHTML = emptyState("No prices to compare yet."));

  const byPrice = [...rows].sort((a, b) => Number(a.o.price) - Number(b.o.price));
  const scale = barScale(byPrice.map((r) => Number(r.o.price)));
  box.innerHTML = `<ul class="bars" role="list">${byPrice
    .map(({ o, st }, i) => {
      const pct = Math.min(Math.max(scale(Number(o.price)), 0.04), 1);
      return `<li class="bar-row">
        <span class="bar-name">${escapeHTML(st?.name || `Store ${o.store_id}`)}</span>
        <span class="bar-track" aria-hidden="true"><i class="${i === 0 ? "best-bar" : ""}" style="--w:${pct.toFixed(4)}"></i></span>
        <span class="bar-val">${fmt(o.price)}</span>
      </li>`;
    })
    .join("")}</ul>`;
  requestAnimationFrame(() => requestAnimationFrame(() => box.querySelector(".bars")?.classList.add("in")));
}

// ---------- chart with range pill ----------
function renderChart(s, summary, storeName, fmt) {
  const chartBox = $("chart"), tabs = $("tabs");
  if (!s) {
    chartBox.innerHTML =
      summary.state === "off"
        ? notConnected("Prices", OWNERS.emile)
        : summary.state === "error"
          ? errorState(summary.message || "Prices are not available.")
          : emptyState("No prices recorded yet.");
    tabs.hidden = true;
    return;
  }
  if (!s.history.length) {
    chartBox.innerHTML = emptyState("No prices recorded yet.");
    tabs.hidden = true;
    return;
  }

  // Start on the first range that has enough points to draw a line.
  let range = ["30D", "90D", "All"].find((r) => pointsInRange(s.history, r).length >= 2) || "30D";
  const buttons = [...tabs.querySelectorAll(".tab")];
  const pill = tabs.querySelector(".pill");
  const sync = () => {
    buttons.forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.range === range)));
    pill.style.transform = `translateX(${RANGE_LIST.indexOf(range) * 100}%)`;
  };
  const draw = () => drawChart(chartBox, s.history, { money: fmt, range, storeName });

  sync();
  pill.style.transition = "none";
  requestAnimationFrame(() => (pill.style.transition = ""));
  draw();

  let lastWidth = chartBox.clientWidth;
  new ResizeObserver(() => {
    if (chartBox.clientWidth === lastWidth) return;
    lastWidth = chartBox.clientWidth;
    draw();
  }).observe(chartBox);

  buttons.forEach((tab) =>
    tab.addEventListener("click", () => {
      if (tab.dataset.range === range) return;
      range = tab.dataset.range;
      sync();
      chartBox.classList.add("swap", "out");
      setTimeout(() => {
        draw();
        chartBox.classList.remove("out");
      }, 120);
    }),
  );
}

// ---------- good time to buy ----------
function renderVerdict(box, s, fmt) {
  if (!s?.lowest || s.avg_30d === null || s.min_30d === null) {
    box.innerHTML = emptyState("Needs at least one price to judge.");
    return;
  }
  const now = Number(s.lowest.price), avg = s.avg_30d, lo = s.min_30d, hi = s.max_30d;
  const diff = ((now - avg) / avg) * 100;
  const good = diff <= -0.5, flat = Math.abs(diff) < 0.5;
  const span = hi - lo;
  const pos = span > 0 ? Math.min(Math.max((now - lo) / span, 0), 1) * 100 : 50;
  const at = pos < 15 ? "near the low" : pos > 85 ? "near the high" : "in the middle";

  box.innerHTML = `
    <div class="verdict"><span class="dot ${good ? "down" : flat ? "" : "up"}"></span>
      <span><b>${good ? "Yes, good time" : flat ? "Normal price" : "Better to wait"}</b> · ${flat ? "same as" : `${Math.abs(diff).toFixed(1)}% ${good ? "below" : "above"}`} its 30-day average (${fmt(avg)})</span></div>
    <div class="range" role="img" aria-label="Today's price ${fmt(now)} is ${at} of the 30-day range, ${fmt(lo)} to ${fmt(hi)}">
      <div class="range-track"><i class="range-mark" style="left:${pos.toFixed(1)}%"></i></div>
      <div class="range-ends"><span>${fmt(lo)}<small>30-day low</small></span><span>${fmt(hi)}<small>30-day high</small></span></div>
    </div>
    <div class="stat-row"><span class="s">30-day average of the best price</span><b>${fmt(avg)}</b></div>`;
}

load();
