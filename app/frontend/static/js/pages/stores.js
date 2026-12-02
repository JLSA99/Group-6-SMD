// Stores page: every store, its shipping and how often it has the best price.
// Owner: Sara F. (stores module, #10).
// Block 1 reads GET /api/stores, block 2 reads GET /api/stores/competitiveness.

import { escapeHTML, getJSON, money } from "../api.js";
import { OWNERS, emptyState, fill, icon, mountShell, pageHead, skeleton } from "../shell.js";

const main = mountShell("stores");
document.title = "Stores · Shopping Detective";

main.innerHTML = `
  ${pageHead({
    title: "Stores",
    owner: OWNERS.sara,
    module: "stores",
    lede: "Every store, its shipping cost and how often it has the best price.",
  })}
  <div class="grid-2">
    <section class="card" aria-labelledby="h-stores">
      <div class="card-head"><h2 id="h-stores">All stores</h2></div>
      <div id="stores">${skeleton(3)}</div>
    </section>
    <section class="card" aria-labelledby="h-best">
      <div class="card-head"><h2 id="h-best">Share of best prices</h2></div>
      <div id="best">${skeleton(3)}</div>
    </section>
  </div>`;

// One line about shipping, for example "Shipping 5,99 € · free from 50,00 €".
function shippingText(store) {
  if (Number(store.shipping_cost) === 0) return "Free shipping";
  const base = `Shipping ${money(store.shipping_cost)}`;
  if (store.free_shipping_threshold === null) return base;
  return `${base} · free from ${money(store.free_shipping_threshold)}`;
}

// Block 1: the list of stores.
async function showStores() {
  const box = document.getElementById("stores");
  const result = await getJSON("/api/stores");
  fill(box, result, {
    what: "Stores",
    owner: OWNERS.sara,
    empty: emptyState("No stores yet."),
    render: (stores) => {
      box.innerHTML = stores
        .map(
          (store) => `<a class="pg-row fade-in" href="${escapeHTML(store.website)}" target="_blank" rel="noopener">
            <div class="ico" aria-hidden="true">${icon("stores")}</div>
            <div class="pg-row-main"><div class="t">${escapeHTML(store.name)}</div>
            <div class="s">${escapeHTML(store.country)} · ${escapeHTML(shippingText(store))}</div></div></a>`,
        )
        .join("");
    },
  });
}

// Block 2: how often each store is the cheapest, as a bar from 0 to 100 %.
async function showBestPrices() {
  const box = document.getElementById("best");
  const result = await getJSON("/api/stores/competitiveness");
  fill(box, result, {
    what: "Share of best prices",
    owner: OWNERS.sara,
    empty: emptyState("No stores yet."),
    render: (rows) => {
      box.innerHTML = rows
        .map((row) => {
          const share = Number(row.share_percent);
          return `<div class="pg-row fade-in">
            <div class="ico" aria-hidden="true">${icon("stores")}</div>
            <div class="pg-row-main"><div class="t">${escapeHTML(row.name)}</div>
            <div class="s">Cheapest for ${row.best_price_count} of ${row.products_compared} products</div>
            <div class="bar" style="margin-top: 6px" role="progressbar" aria-label="Share of best prices" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${Math.round(share)}"><i style="transform:scaleX(${share / 100})"></i></div></div>
            <div class="pg-row-end">${share.toLocaleString("es-ES", { minimumFractionDigits: 1, maximumFractionDigits: 1 })} %</div></div>`;
        })
        .join("");
    },
  });
}

showStores();
showBestPrices();
