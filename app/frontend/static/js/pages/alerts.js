// My price alerts. Owner: Blas G. (users).
// Each alert next to the current lowest price of its product, and how far it is from the target:
//   GET /api/users/alerts?user_id=         every alert, also the paused ones
//   GET /api/users/alerts/status?user_id=  active alerts with the lowest price (users asks prices)
// Names and photos come from products (Jose Luis S.) and store names from stores (Sara F.).
// New alert, change, pause and delete use the same sheet as the product page (slots/alert-button.js).

import { escapeHTML, getJSON, money } from "../api.js";
import { OWNERS, currentUser, emptyState, errorState, icon, mountShell, notConnected, pageHead, skeleton } from "../shell.js";
import { productImage } from "../media.js";
import { openAlertSheet, openNewAlert, signInHref } from "../slots/alert-button.js";

const main = mountShell("alerts");
document.title = "Alerts · Shopping Detective";
const user = currentUser();

const FILTERS = [
  ["all", "All"],
  ["reached", "Reached"],
  ["waiting", "Waiting"],
  ["paused", "Paused"],
];
let filter = "all";
let rows = [];
let alerts = [];

main.innerHTML = `${pageHead({
  title: "Alerts",
  owner: OWNERS.blas,
  module: "users",
  lede: "Get told when a product reaches your target price.",
})}
  <section class="card fade-in" aria-label="My price alerts">
    <div class="pg-toolbar" id="toolbar" hidden>
      <div class="pg-seg" role="group" aria-label="Show">${FILTERS.map(
        ([key, label]) => `<button type="button" data-filter="${key}" aria-pressed="${key === filter}">${label}</button>`,
      ).join("")}</div>
      <button class="btn primary" type="button" id="new-alert">${icon("plus")}New alert</button>
    </div>
    <div id="note"></div>
    <div id="list">${skeleton(3)}</div>
  </section>`;

const $ = (id) => document.getElementById(id);

// ---------- one alert ----------

function stateOf(row) {
  if (!row.alert.is_active) return "paused";
  return row.status?.triggered ? "reached" : "waiting";
}

function rowHTML(row) {
  const { alert, status, product, storeName } = row;
  const name = product?.name || `Product ${alert.product_id}`;
  const cur = alert.currency;
  const state = stateOf(row);
  const now = status?.current_price;

  let sub = `Target ${money(alert.target_price, cur)}`;
  if (state === "paused") sub += " · paused, not checked";
  else if (now) sub += ` · lowest ${money(now, cur)}${storeName ? ` at ${escapeHTML(storeName)}` : ""}`;
  else if (status) sub += " · no prices yet";

  // Bar: how close the lowest price is to the target (full when reached).
  const share = now ? Math.min(Number(alert.target_price) / Number(now), 1) : 0;

  let end;
  if (state === "paused") end = `<b>${now ? money(now, cur) : "–"}</b><span class="pg-state">Paused</span>`;
  else if (state === "reached") end = `<b>${money(now, cur)}</b><span class="pg-state">Reached</span>`;
  else if (now) end = `<b>${money(now, cur)}</b><span>${money(status.difference, cur)} to go</span>`;
  else end = `<b>–</b><span>Waiting for prices</span>`;

  return `<div class="pg-alert fade-in ${state === "reached" ? "reached" : ""}">
    ${productImage(name, product?.image_url, "md")}
    <div class="pg-alert-main">
      <a class="pg-alert-name link" href="/product/${alert.product_id}">${escapeHTML(name)}</a>
      <div class="pg-alert-sub" style="white-space:normal">${sub}</div>
      ${state === "paused" ? "" : `<div class="pg-prog" aria-hidden="true"><i style="transform:scaleX(${share.toFixed(3)})"></i></div>`}
    </div>
    <div class="pg-alert-end">${end}<button class="link" type="button" style="padding:13px 8px;margin:-13px -8px" data-edit="${alert.id}" aria-label="Change the alert for ${escapeHTML(name)}">Change</button></div>
  </div>`;
}

// ---------- the list ----------

function render() {
  const shown = rows.filter((row) => filter === "all" || stateOf(row) === filter);
  main.querySelectorAll("[data-filter]").forEach((b) => {
    const key = b.dataset.filter;
    const n = key === "all" ? rows.length : rows.filter((r) => stateOf(r) === key).length;
    b.setAttribute("aria-pressed", String(key === filter));
    b.textContent = `${FILTERS.find(([k]) => k === key)[1]} ${n}`;
  });
  if (!rows.length) {
    $("list").innerHTML = emptyState(
      "No alerts yet. Choose a product and the price you want to pay.",
      '<button class="btn primary" type="button" data-new>New alert</button>',
    );
  } else if (!shown.length) {
    $("list").innerHTML = emptyState("No alerts here.");
  } else {
    // Reached first, then the closest to their target, then the paused ones.
    const order = { reached: 0, waiting: 1, paused: 2 };
    shown.sort((a, b) => order[stateOf(a)] - order[stateOf(b)] || Number(a.status?.difference ?? 1e9) - Number(b.status?.difference ?? 1e9));
    $("list").innerHTML = shown.map(rowHTML).join("");
  }
  $("list").querySelector("[data-new]")?.addEventListener("click", newAlert);
}

async function load() {
  const [all, status, products, stores] = await Promise.all([
    getJSON(`/api/users/alerts?user_id=${user.id}`),
    getJSON(`/api/users/alerts/status?user_id=${user.id}`),
    getJSON("/api/products"),
    getJSON("/api/stores"),
  ]);
  if (all.state === "off") return ($("list").innerHTML = notConnected("Price alerts", OWNERS.blas));
  if (all.state === "error") return ($("list").innerHTML = errorState(all.message));

  alerts = all.data;
  const statusById = new Map(status.state === "data" ? status.data.map((s) => [s.alert_id, s]) : []);
  const productById = new Map(products.state === "data" ? products.data.map((p) => [p.id, p]) : []);
  const storeById = new Map(stores.state === "data" ? stores.data.map((s) => [s.id, s.name]) : []);
  rows = alerts.map((alert) => {
    const st = statusById.get(alert.id) || null;
    return { alert, status: st, product: productById.get(alert.product_id), storeName: storeById.get(st?.store_id) };
  });

  // The alerts are there, but the prices could not be read: say so and still list them.
  $("note").innerHTML =
    status.state === "error" && alerts.some((a) => a.is_active)
      ? `<p class="pg-note">${icon("alert")}<span>${escapeHTML(status.message.replace(/\.$/, ""))}. Showing your alerts without prices.</span></p>`
      : "";
  $("toolbar").hidden = false;
  render();
}

// ---------- actions ----------

const reload = () => load();

function newAlert() {
  openNewAlert({ alerts, onSaved: reload });
}

function change(alertId) {
  const row = rows.find((r) => r.alert.id === alertId);
  if (!row) return;
  openAlertSheet({
    product: row.product || { id: row.alert.product_id, name: `Product ${row.alert.product_id}` },
    lowest: row.status?.current_price ?? null,
    currency: row.alert.currency,
    existing: row.alert,
    onSaved: reload,
  });
}

if (!user) {
  $("list").innerHTML = emptyState(
    "Sign up or log in to set price alerts.",
    `<a class="btn primary" href="${escapeHTML(signInHref())}">Sign up or log in</a>`,
  );
} else {
  main.querySelectorAll("[data-filter]").forEach((b) =>
    b.addEventListener("click", () => {
      filter = b.dataset.filter;
      render();
    }),
  );
  $("new-alert").addEventListener("click", newAlert);
  $("list").addEventListener("click", (e) => {
    const btn = e.target.closest("[data-edit]");
    if (btn) change(Number(btn.dataset.edit));
  });
  await load();
  // The dashboard's "New alert" button links here with ?new=1.
  if (new URLSearchParams(location.search).get("new") === "1") newAlert();
}
