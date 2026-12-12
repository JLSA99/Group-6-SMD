// Home: the Savings Dashboard (README "Cross-module features"). Owner: Emile H. (#14).
// Each block reads one endpoint of its owner's module. Blocks whose endpoint does not
// exist yet say "not connected" with the owner's name, and work once it is merged.
// Signed out, there is no personal data to show, so home shows public prices instead:
// the biggest price drops of the last 30 days, and a short sign-up prompt.

import { bigMoney, escapeHTML, getJSON, money } from "../api.js";
import { OWNERS, currentUser, emptyState, errorState, fill, icon, mountShell, notConnected, skeleton } from "../shell.js";
import { changeHTML, priceSummary, sparkline } from "../prices.js";
import { productImage } from "../media.js";
import { openPurchaseForm } from "../slots/purchase-button.js";

const main = mountShell("home");
const user = currentUser();
document.title = "Home · Shopping Detective";

const tileSkeleton = (n = 4) =>
  `<div class="pg-strip" aria-busy="true" aria-label="Loading">${'<div class="pg-sk-tile"><i class="pg-sk"></i><i class="pg-sk"></i><i class="pg-sk"></i></div>'.repeat(n)}</div>`;

const $ = (id) => document.getElementById(id);

// Greeting by the visitor's local time, with the first name of the signed-in user.
function greeting(date = new Date()) {
  const h = date.getHours();
  const part = h >= 5 && h < 12 ? "Good morning" : h >= 12 && h < 18 ? "Good afternoon" : "Good evening";
  const first = String(user?.name || "").trim().split(/\s+/)[0];
  return first ? `${part}, ${first}` : part;
}

const signedInHTML = () => `
  <div class="pg-intro home-intro"><h1 class="page-title">${escapeHTML(greeting())}</h1>
    <p class="pg-status" id="status" aria-live="polite"></p><p class="pg-owner">Savings Dashboard · by ${OWNERS.emile}</p></div>
  <section class="hero" aria-labelledby="saved-label">
    <div>
      <div class="hero-label" id="saved-label">Saved this month</div>
      <div class="amount swap out" id="saved">&nbsp;</div>
      <div id="budget"></div>
    </div>
    <div class="actions">
      <a class="act pressable" href="/search?focus=1"><span>${icon("search")}</span>Search</a>
      <a class="act pressable" href="/lists"><span>${icon("plus")}</span>New list</a>
      <button class="act pressable" type="button" id="add-purchase" aria-haspopup="dialog"><span>${icon("purchases")}</span>Add purchase</button>
      <a class="act pressable" href="/alerts?new=1"><span>${icon("alerts")}</span>New alert</a>
    </div>
  </section>
  <div class="grid-2">
    <section class="card" aria-labelledby="h-trig"><div class="card-head"><h2 id="h-trig">Alerts today</h2><a class="link" href="/alerts">See all</a></div><div id="triggered">${skeleton()}</div></section>
    <section class="card" aria-labelledby="h-basket"><div class="card-head"><h2 id="h-basket">Cheapest basket</h2><a class="link" href="/lists">Lists</a></div><div id="basket">${skeleton()}</div></section>
  </div>
  <section class="card follow" aria-labelledby="h-follow"><div class="card-head"><h2 id="h-follow">Followed prices</h2><a class="link" href="/alerts">Manage</a></div><div id="followed">${tileSkeleton()}</div></section>`;

const signedOutHTML = () => `
  <div class="pg-intro"><h1 class="page-title">Home</h1><p class="pg-owner">Savings Dashboard · by ${OWNERS.emile}</p>
    <p class="pg-lede">Compare store prices and see when to buy.</p></div>
  <section class="card" aria-labelledby="h-drops"><div class="card-head"><h2 id="h-drops">Biggest drops</h2><span class="s">Last 30 days</span></div><div id="drops">${skeleton(4)}</div></section>
  <section class="card pg-join" aria-labelledby="h-join">
    <div><h2 id="h-join">Follow prices</h2><p class="s">Alerts, lists and your savings each month.</p></div>
    <a class="btn primary pressable" href="/account">Sign up</a>
  </section>`;

// This month in the visitor's own time zone (not UTC, which is still yesterday after midnight in Madrid).
const now = new Date();
const month = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;

// Numbers fade in when their data arrives (no count-up).
function reveal(el, html) {
  el.innerHTML = html;
  requestAnimationFrame(() => el.classList.remove("out"));
}

// Requests read once and shared by the blocks that use them (and by the status line).
let summaryReq;
const summary = () => (summaryReq = getJSON(`/api/purchases/summary?user_id=${user.id}&month=${month}`));
let triggeredReq;
const triggeredAlerts = () => (triggeredReq ||= getJSON(`/api/users/alerts/triggered?user_id=${user.id}`));
let alertsReq;
const myAlerts = () => (alertsReq ||= getJSON(`/api/users/alerts?user_id=${user.id}`));

// Products are read once and shared by the blocks that show photos.
let productsCache;
const products = () => (productsCache ||= getJSON("/api/products"));
let storesCache;
const storeList = () => (storesCache ||= getJSON("/api/stores"));

// 1. Hero: saved this month + budget (purchases module, Tomas).
//    Expected: GET /api/purchases/summary?user_id=&month=YYYY-MM
//    -> { saved, spent, budget, currency }
async function hero() {
  const r = await summary();
  if (r.state === "data") {
    const { saved, spent, budget, currency, forecast, over_budget_forecast } = r.data;
    // Saved = market average minus what was paid. Below zero means the purchases cost more
    // than the average, so the hero says that instead of showing a minus sign.
    const paidMore = Number(saved) < 0;
    $("saved-label").textContent = paidMore ? "Paid above average this month" : "Saved this month";
    reveal($("saved"), bigMoney(paidMore ? Math.abs(Number(saved)).toFixed(2) : saved, currency));
    $("budget").innerHTML = `<div class="budget swap out">${budgetHTML({ spent, budget, currency, forecast, over_budget_forecast })}</div>`;
    requestAnimationFrame(() => $("budget").firstElementChild.classList.remove("out"));
  } else {
    $("saved").hidden = true; // no number to show: the note says why, without a lone dash
    $("budget").innerHTML = `<div class="hero-note">${r.state === "off" ? `Purchases and budget not connected yet · ${OWNERS.tomas}` : escapeHTML(r.message || "No purchases this month.")}</div>`;
  }
}

// Budget line under the hero: "x of y spent" and a bar; a link to set one when there is none;
// a warning when the month is already over budget or on its way there.
function budgetHTML({ spent, budget, currency, forecast, over_budget_forecast }) {
  const first = Number(spent) === 0 ? `<div class="budget-note">Add a purchase to see what you save.</div>` : "";
  if (!(Number(budget) > 0)) {
    return `<div class="budget-row"><span>Spent this month <b>${money(spent, currency)}</b></span>
      <a class="link" href="/purchases">Set a budget</a></div>${first}`;
  }
  const used = Number(spent) / Number(budget);
  const over = used > 1;
  const note = over
    ? `<span class="up">${money(Number(spent) - Number(budget), currency)} over budget</span>`
    : over_budget_forecast && forecast
      ? `<span class="up">On pace for ${money(forecast, currency)}</span>`
      : "";
  return `<div class="budget-row"><span>Budget</span><span><b>${money(spent, currency)}</b> of ${money(budget, currency)} spent</span></div>
    <div class="bar${over ? " over" : ""}" role="progressbar" aria-label="Budget spent" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${Math.round(Math.min(used, 1) * 100)}"><i style="transform:scaleX(${Math.min(used, 1)})"></i></div>
    ${note ? `<div class="budget-note">${note}</div>` : first}`;
}

// 2. Alerts the current best price triggers (users module, Blas).
//    GET /api/users/alerts/triggered?user_id= (#28)
//    -> [{ alert_id, user_id, product_id, target_price, currency, current_price, store_id,
//          observed_at, difference, triggered }]
//    Names come from products and stores, like followed() does; until those modules are
//    merged it shows "Product <id>" and "a store".
async function triggered() {
  const box = $("triggered");
  const [r, prods, stores] = await Promise.all([
    triggeredAlerts(),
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
      const more = rows.length - 3;
      box.innerHTML = rows
        .slice(0, 3)
        .map((a) => {
          const product = byId.get(a.product_id);
          const name = product?.name || `Product ${a.product_id}`;
          const store = storeNames.get(a.store_id) || "a store";
          return `<a class="pg-row fade-in" href="/product/${a.product_id}">${productImage(name, product?.image_url, "sm")}
            <div class="pg-row-main"><div class="t">${escapeHTML(name)}</div><div class="s">Target ${money(a.target_price, a.currency)} · ${escapeHTML(store)}</div></div>
            <div class="pg-row-end down">${money(a.current_price, a.currency)}<div class="s">${Number(a.current_price) < Number(a.target_price) ? "below target" : "at target"}</div></div></a>`;
        })
        .join("") + (more > 0 ? `<a class="pg-more" href="/alerts">${more} more ${more === 1 ? "alert" : "alerts"}</a>` : "");
    },
  });
}

// 3. Cheapest way to buy each of my lists (baskets, Susana): the same answer as the Lists
//    page, from GET /api/baskets/{id}/cheapest?user_id= -> { best: "one_store" | "split" | null,
//    one_store: { store_name, total } | null, split: { stores: [...], total }, savings }.
const SHOWN_LISTS = 3;
async function basket() {
  const box = $("basket");
  const lists = await getJSON(`/api/baskets?user_id=${user.id}`);
  fill(box, lists, {
    what: "Shopping lists",
    owner: OWNERS.susana,
    empty: emptyState("No lists yet.", '<a class="btn" href="/lists">New list</a>'),
    render: async (rows) => {
      const all = rows.filter((l) => l.items.length > 0);
      const withItems = all.slice(0, SHOWN_LISTS);
      if (withItems.length === 0) return (box.innerHTML = emptyState("Your lists have no products yet.", '<a class="btn" href="/lists">Open lists</a>'));
      const answers = await Promise.all(withItems.map((l) => getJSON(`/api/baskets/${l.id}/cheapest?user_id=${user.id}`)));
      if (answers.every((c) => c.state === "off")) return (box.innerHTML = notConnected("Cheapest basket", OWNERS.susana));
      const more = all.length - withItems.length;
      box.innerHTML =
        withItems
          .map((l, i) => {
            const c = answers[i].state === "data" ? answers[i].data : null;
            const split = c?.best === "split";
            const total = !c?.best ? null : split ? c.split.total : c.one_store.total;
            const line = !c?.best
              ? "No store price yet"
              : split
                ? `Split across ${c.split.stores.length} stores, incl. shipping`
                : `All at ${escapeHTML(c.one_store.store_name)}, incl. shipping`;
            return `<a class="pg-row fade-in" href="/lists"><div class="ico" aria-hidden="true">${icon(split ? "split" : "stores")}</div>
            <div class="pg-row-main"><div class="t">${escapeHTML(l.name)}</div><div class="s">${line}</div></div>
            <div class="pg-row-end">${total !== null ? money(total) : "–"}</div></a>`;
          })
          .join("") + (more > 0 ? `<a class="pg-more" href="/lists">${more} more ${more === 1 ? "list" : "lists"}</a>` : "");
    },
  });
}

// 4. Price trend of the products I follow (prices + products).
//    "Followed" = products with one of my price alerts (GET /api/users/alerts?user_id=).
async function followed() {
  const box = $("followed");
  const [alerts, prods, stores] = await Promise.all([
    myAlerts(),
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

// The one line under the greeting: the most relevant thing, from data the blocks above
// already load (no requests of its own). Shown once its data is in; a failed request
// is skipped and the next rule decides. The line keeps its height, so nothing jumps.
//   1. alerts at their target  2. over budget (or on pace for it)  3. saved this month
//   4. spent with no budget    5. followed prices, none at target   6. follow a price
const count = (n, one, many) => `${n} ${n === 1 ? one : many}`;
function statusText(sum, trig, alerts) {
  const hits = trig.state === "data" ? trig.data.length : 0;
  if (hits > 0) return `${count(hits, "price", "prices")} reached your target today.`;
  const s = sum.state === "data" ? sum.data : null;
  if (s) {
    const spent = Number(s.spent);
    const budget = Number(s.budget);
    if (budget > 0 && spent > budget) return "You went over your budget this month.";
    if (s.over_budget_forecast) return "At this pace you will go over your budget this month.";
    if (Number(s.saved) > 0) return `You saved ${money(s.saved, s.currency)} this month.`;
    if (spent > 0 && !(budget > 0)) return `You spent ${money(s.spent, s.currency)} this month. Set a budget to track it.`;
  }
  const followed = alerts.state === "data" ? new Set(alerts.data.map((a) => a.product_id)).size : 0;
  if (followed > 0) return `You follow ${count(followed, "price", "prices")}. None is at your target yet.`;
  return "Follow a price to see when to buy.";
}
let statusRun = 0;
async function status() {
  const run = ++statusRun;
  const [sum, trig, alerts] = await Promise.all([summaryReq || summary(), triggeredAlerts(), myAlerts()]);
  if (run === statusRun) $("status").textContent = statusText(sum, trig, alerts);
}

// 5. Signed out: the biggest drops of the lowest price over 30 days (prices, public).
//    GET /api/products, then GET /api/prices/offers/stats?product_id= for each
//    -> { current_lowest, change_percent, ... } (PriceStats); 404 = no prices yet.
const DROP_PRODUCTS = 16; // stats calls per visit
const SHOWN_DROPS = 5;
// Euros the lowest price fell by: start price = now / (1 + change / 100).
const euroDrop = (s) => Number(s.current_lowest) - Number(s.current_lowest) / (1 + Number(s.change_percent) / 100);
async function drops() {
  const box = $("drops");
  const prods = await products();
  if (prods.state === "off") return (box.innerHTML = notConnected("Products", OWNERS.joseluis));
  if (prods.state === "error") return (box.innerHTML = errorState(prods.message));
  if (prods.state === "empty") return (box.innerHTML = emptyState("No products yet."));
  const list = prods.data.slice(0, DROP_PRODUCTS);
  const stats = await Promise.all(list.map((p) => getJSON(`/api/prices/offers/stats?product_id=${p.id}`)));
  if (stats.every((r) => r.state === "off")) return (box.innerHTML = notConnected("Prices", OWNERS.emile));
  const rows = list
    .map((product, i) => ({ product, s: stats[i].state === "data" ? stats[i].data : null }))
    .filter(({ s }) => s && Number(s.change_percent) <= -0.05)
    // most percent first; on a tie, the bigger drop in euros
    .sort((a, b) => Number(a.s.change_percent) - Number(b.s.change_percent) || euroDrop(b.s) - euroDrop(a.s))
    .slice(0, SHOWN_DROPS);
  if (!rows.length) return (box.innerHTML = emptyState("No price dropped in the last 30 days."));
  box.innerHTML = rows
    .map(({ product, s }) => {
      const sub = [product.brand, product.category].filter(Boolean).join(" · ");
      return `<a class="pg-row fade-in" href="/product/${product.id}">${productImage(product.name, product.image_url, "sm")}
        <div class="pg-row-main"><div class="t">${escapeHTML(product.name)}</div><div class="s">${escapeHTML(sub)}</div></div>
        <div class="pg-row-end">${money(s.current_lowest)}<div class="s">${changeHTML(s.change_percent, "")}</div></div></a>`;
    })
    .join("");
}

if (user) {
  main.innerHTML = signedInHTML();
  // The "Add purchase" shortcut opens the form here; the hero updates once it is saved.
  $("add-purchase").addEventListener("click", () =>
    openPurchaseForm({ onSaved: () => (hero(), status()) }),
  );
  hero();
  triggered();
  basket();
  followed();
  status();
} else {
  main.innerHTML = signedOutHTML();
  drops();
}
