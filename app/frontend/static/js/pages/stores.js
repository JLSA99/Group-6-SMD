// Stores page: every store, its shipping and how often it has the best price.
// Owner: Sara F. (stores module, #10).
// Block 1 reads GET /api/stores, block 2 reads GET /api/stores/competitiveness.
// Block 3 reads GET /api/products and sends the basket to POST /api/stores/basket-cost.

import { escapeHTML, getJSON, money, postJSON } from "../api.js";
import { OWNERS, emptyState, fill, icon, mountShell, pageHead, skeleton } from "../shell.js";

const main = mountShell("stores");
document.title = "Stores · Shopping Detective";

main.innerHTML = `
  ${pageHead({
    title: "Stores",
    owner: OWNERS.sara,
    module: "stores",
    lede: "Every store, its shipping cost, how often it has the best price, and where a whole basket is cheapest.",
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
  </div>
  <section class="card" aria-labelledby="h-basket" style="margin-top: 16px">
    <div class="card-head"><h2 id="h-basket">Where is my basket cheapest?</h2></div>
    <form id="basket-form">
      <div id="basket-products">${skeleton(3)}</div>
      <div class="btn-row" style="margin-top: 12px">
        <button class="btn primary" type="submit">Compare stores</button>
      </div>
    </form>
    <div id="basket-result" style="margin-top: 12px" aria-live="polite"></div>
  </section>`;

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

// Block 3: the basket. Each product has a quantity box (0 means "not in the basket").
async function showBasketForm() {
  const box = document.getElementById("basket-products");
  const result = await getJSON("/api/products");
  fill(box, result, {
    what: "Products",
    owner: OWNERS.sara,
    empty: emptyState("No products yet."),
    render: (products) => {
      // Two columns of products: the name on the left, the quantity box on the right.
      const rows = products
        .map(
          (product) => `<label class="field" style="grid-template-columns: 1fr 80px; align-items: center">
            <span>${escapeHTML(product.name)}</span>
            <input data-product="${product.id}" type="number" min="0" max="1000" value="0" aria-label="Quantity of ${escapeHTML(product.name)}"></label>`,
        )
        .join("");
      box.innerHTML = `<div class="grid-2" style="gap: 10px 24px">${rows}</div>`;
    },
  });
}

// One line about the products a store does not sell, for example "Missing 2 products".
function missingText(row) {
  const count = row.missing_product_ids.length;
  if (count === 0) return "Has everything";
  return `Missing ${count} product${count === 1 ? "" : "s"}`;
}

// The total of the whole basket. A store with missing products has no total (null), so we
// say that instead of showing a price for fewer products that would look cheaper.
function totalText(row) {
  if (row.total === null) return "No full basket";
  return money(row.total);
}

// When the button is pressed: read the quantities, send the basket, show one row per store.
// The API already sorts the stores: fewest missing products first, then the cheapest total.
async function compareBasket(event) {
  event.preventDefault();
  const box = document.getElementById("basket-result");
  const items = [...document.querySelectorAll("#basket-products input")]
    .map((input) => ({ product_id: Number(input.dataset.product), quantity: Number(input.value) }))
    .filter((item) => item.quantity > 0);
  if (items.length === 0) {
    box.innerHTML = emptyState("Add at least one product to the basket.");
    return;
  }
  box.innerHTML = skeleton(3);
  const result = await postJSON("/api/stores/basket-cost", { items });
  fill(box, result, {
    what: "Basket cost",
    owner: OWNERS.sara,
    empty: emptyState("No stores yet."),
    render: (rows) => {
      box.innerHTML = rows
        .map(
          (row) => `<div class="pg-row fade-in">
            <div class="ico" aria-hidden="true">${icon("stores")}</div>
            <div class="pg-row-main"><div class="t">${escapeHTML(row.name)}</div>
            <div class="s">${missingText(row)} · Products ${money(row.subtotal)} · Shipping ${money(row.shipping)}</div></div>
            <div class="pg-row-end">${totalText(row)}</div></div>`,
        )
        .join("");
    },
  });
}

document.getElementById("basket-form").addEventListener("submit", compareBasket);

showStores();
showBestPrices();
showBasketForm();
