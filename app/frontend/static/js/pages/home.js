// Home: the Savings Dashboard (README "Cross-module features"). Owner: Emile H. (#14).
// Each block reads one endpoint of its owner's module. Blocks whose endpoint does not
// exist yet say "not connected" with the owner's name, and work once it is merged.

import { bigMoney, escapeHTML, getJSON, money, postJSON } from "../api.js";
import { OWNERS, currentUser, emptyState, errorState, fill, icon, mountShell, notConnected, skeleton } from "../shell.js";
import { changeHTML, priceSummary, sparkline } from "../prices.js";
import { productImage } from "../media.js";

const main = mountShell("home");
const user = currentUser();
document.title = "Home · Shopping Detective";

const tileSkeleton = (n = 4) =>
  `<div class="pg-strip" aria-busy="true" aria-label="Loading">${'<div class="pg-sk-tile"><i class="pg-sk"></i><i class="pg-sk"></i><i class="pg-sk"></i></div>'.repeat(n)}</div>`;

main.innerHTML = `
  <div class="pg-intro"><h1 class="sr-only">Savings dashboard</h1><p class="pg-owner">Savings Dashboard · by ${OWNERS.emile}</p></div>
  <section class="hero" aria-labelledby="saved-label">
    <div>
      <div class="hero-label" id="saved-label">Saved this month</div>
      <div class="amount swap out" id="saved">&nbsp;</div>
      <div id="budget"></div>
    </div>
    <div class="actions">
      <a class="act pressable" href="/search?focus=1"><span>${icon("search")}</span>Search</a>
      <a class="act pressable" href="/lists"><span>${icon("plus")}</span>New list</a>
      <a class="act pressable" href="/purchases"><span>${icon("purchases")}</span>Add purchase</a>
      <a class="act pressable" href="/alerts?new=1"><span>${icon("alerts")}</span>New alert</a>
    </div>
  </section>
  <div class="grid-2">
    <section class="card" aria-labelledby="h-trig"><div class="card-head"><h2 id="h-trig">Alerts today</h2><a class="link" href="/alerts">See all</a></div><div id="triggered">${skeleton()}</div></section>
    <section class="card" aria-labelledby="h-basket"><div class="card-head"><h2 id="h-basket">Cheapest basket</h2><a class="link" href="/lists">Lists</a></div><div id="basket">${skeleton()}</div></section>
  </div>
  <section class="card follow" aria-labelledby="h-follow"><div class="card-head"><h2 id="h-follow">Followed prices</h2><a class="link" href="/alerts">Manage</a></div><div id="followed">${tileSkeleton()}</div></section>`;

const $ = (id) => document.getElementById(id);
const month = new Date().toISOString().slice(0, 7);

// Numbers fade in when their data arrives (no count-up).
function reveal(el, html) {
  el.innerHTML = html;
  requestAnimationFrame(() => el.classList.remove("out"));
}
const hint = (text) => `<p class="pg-hint">${escapeHTML(text)}</p>`;

// Products are read once and shared by the blocks that show photos.
let productsCache;
const products = () => (productsCache ||= getJSON("/api/products"));
let storesCache;
const storeList = () => (storesCache ||= getJSON("/api/stores"));

// 1. Hero: saved this month + budget (purchases module, Tomas).
//    Expected: GET /api/purchases/summary?user_id=&month=YYYY-MM
//    -> { saved, spent, budget, currency }
async function hero() {
  if (!user) {
    reveal($("saved"), "–");
    $("budget").innerHTML = `<p class="pg-hero-sub">Follow prices, get alerts when they drop and see what you save each month.</p>
      <a class="pg-hero-cta pressable" href="/account">Create a free account</a>`;
    return;
  }
  const r = await getJSON(`/api/purchases/summary?user_id=${user.id}&month=${month}`);
  if (r.state === "data") {
    const { saved, spent, budget, currency } = r.data;
    reveal($("saved"), bigMoney(saved, currency));
    const share = budget > 0 ? Math.min(Number(spent) / Number(budget), 1) : 0;
    $("budget").innerHTML = `<div class="budget swap out">
      <div class="budget-row"><span>Budget</span><span><b>${money(spent, currency)}</b> of ${money(budget, currency)} spent</span></div>
      <div class="bar" role="progressbar" aria-label="Budget spent" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${Math.round(share * 100)}"><i style="transform:scaleX(${share})"></i></div></div>`;
    requestAnimationFrame(() => $("budget").firstElementChild.classList.remove("out"));
  } else {
    reveal($("saved"), "–");
    $("budget").innerHTML = `<div class="hero-note">${r.state === "off" ? `Purchases and budget not connected yet · ${OWNERS.tomas}` : escapeHTML(r.message || "No purchases this month.")}</div>`;
  }
}

// 2. Alerts the current best price triggers (users module, Blas).
//    GET /api/users/alerts/triggered?user_id= (#28)
//    -> [{ alert_id, user_id, product_id, target_price, currency, current_price, store_id,
//          observed_at, difference, triggered }]
//    Names come from products and stores, like followed() does; until those modules are
//    merged it shows "Product <id>" and "a store".
async function triggered() {
  const box = $("triggered");
  if (!user) return (box.innerHTML = hint("Products that reach your target price show up here."));
  const [r, prods, stores] = await Promise.all([
    getJSON(`/api/users/alerts/triggered?user_id=${user.id}`),
    products(),
    storeList(),
  ]);
  const byId = new Map((prods.data || []).map((p) => [p.id, p]));
  const storeNames = new Map((stores.data || []).map((st) => [st.id, st.name]));
  fill(box, r, {
    what: "Triggered alerts",
    owner: OWNERS.blas,
    empty: emptyState("No alert reached its target today."),
    render: (rows) => {
      box.innerHTML = rows
        .slice(0, 3)
        .map((a) => {
          const product = byId.get(a.product_id);
          const name = product?.name || `Product ${a.product_id}`;
          const store = storeNames.get(a.store_id) || "a store";
          return `<a class="pg-row fade-in" href="/product/${a.product_id}">${productImage(name, product?.image_url, "sm")}
            <div class="pg-row-main"><div class="t">${escapeHTML(name)}</div><div class="s">Target ${money(a.target_price, a.currency)} · ${escapeHTML(store)}</div></div>
            <div class="pg-row-end down">${money(a.current_price, a.currency)}<div class="s">below target</div></div></a>`;
        })
        .join("");
    },
  });
}

// 3. Cheapest store for each of my lists (baskets + stores).
//    GET /api/baskets?user_id= gives the lists (Susana); each list's items go to
//    POST /api/stores/basket-cost (Sara), which returns the stores sorted:
//    fewest missing products first, then the cheapest total incl. shipping.
async function basket() {
  const box = $("basket");
  if (!user) return (box.innerHTML = hint("The cheapest store for each of your lists shows up here."));
  const lists = await getJSON(`/api/baskets?user_id=${user.id}`);
  fill(box, lists, {
    what: "Shopping lists",
    owner: OWNERS.susana,
    empty: emptyState("No lists yet.", '<a class="btn" href="/lists">New list</a>'),
    render: async (rows) => {
      const withItems = rows.filter((l) => l.items.length > 0).slice(0, 2);
      if (withItems.length === 0) return (box.innerHTML = emptyState("Your lists have no products yet.", '<a class="btn" href="/lists">Open lists</a>'));
      const costs = await Promise.all(
        withItems.map((l) => postJSON("/api/stores/basket-cost", { items: l.items.map(({ product_id, quantity }) => ({ product_id, quantity })) })),
      );
      if (costs.every((c) => c.state === "off")) return (box.innerHTML = notConnected("Basket cost", OWNERS.sara));
      box.innerHTML = withItems
        .map((l, i) => {
          const c = costs[i];
          const best = c.state === "data" ? c.data[0] : null;
          const line = !best
            ? "No store price yet"
            : best.has_all_products
              ? `All at ${escapeHTML(best.name)}, incl. shipping`
              : `${escapeHTML(best.name)}, missing ${best.missing_product_ids.length}`;
          return `<a class="pg-row fade-in" href="/lists"><div class="ico" aria-hidden="true">${icon("stores")}</div>
            <div class="pg-row-main"><div class="t">${escapeHTML(l.name)}</div><div class="s">${line}</div></div>
            <div class="pg-row-end">${best ? money(best.total) : "–"}</div></a>`;
        })
        .join("");
    },
  });
}

// 4. Price trend of the products I follow (prices + products).
//    "Followed" = products with one of my price alerts (GET /api/users/alerts?user_id=).
async function followed() {
  const box = $("followed");
  if (!user) return (box.innerHTML = hint("Set a price alert on a product and its price trend appears here."));
  const [alerts, prods, stores] = await Promise.all([
    getJSON(`/api/users/alerts?user_id=${user.id}`),
    products(),
    storeList(),
  ]);
  if (alerts.state === "off") return (box.innerHTML = notConnected("Price alerts", OWNERS.blas));
  if (alerts.state === "error") return (box.innerHTML = errorState(alerts.message));
  if (alerts.state === "empty")
    return (box.innerHTML = emptyState("You don't follow any product yet.", '<a class="btn" href="/alerts?new=1">New alert</a>'));
  // Without the products module the tiles still show, named "Product <id>".

  const names = new Map((prods.data || []).map((p) => [p.id, p]));
  const storeNames = new Map((stores.data || []).map((st) => [st.id, st.name]));
  const ids = [...new Set(alerts.data.map((a) => a.product_id))].slice(0, 6);
  const rows = await Promise.all(ids.map(async (id) => ({ id, product: names.get(id), r: await priceSummary(id) })));
  if (rows.every((x) => x.r.state === "off")) return (box.innerHTML = notConnected("Prices", OWNERS.emile));

  box.innerHTML = `<div class="pg-strip">${rows
    .map(({ id, product, r }) => {
      const name = product?.name || `Product ${id}`;
      const s = r.state === "data" ? r.data : null;
      return `<a class="pg-tile fade-in" href="/product/${id}">${productImage(name, product?.image_url, "lg")}
        <div class="pg-tile-body">
          <div class="pg-tile-name">${escapeHTML(name)}</div>
          <div class="pg-tile-store">${s?.lowest ? `Lowest at ${escapeHTML(storeNames.get(s.lowest.store_id) || "a store")}` : "No prices yet"}</div>
          <div class="pg-tile-price"><b>${s?.lowest ? money(s.lowest.price, s.currency) : "–"}</b><span>${s ? changeHTML(s.change_30d_pct) : ""}</span></div>
          ${s ? sparkline(s.history) : ""}
        </div></a>`;
    })
    .join("")}</div>`;
}

hero();
triggered();
basket();
followed();
