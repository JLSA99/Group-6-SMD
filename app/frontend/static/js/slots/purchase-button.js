// Slot: the "Add purchase" button on the product page. Owner: Tomas M. (purchases).
// The product page calls openAddPurchase(product, summary) when the button is clicked.
//   product: { id, name, ... }   summary: the prices summary (lowest price, 30-day stats) or null
// The same form is used by the Purchases page to add and edit purchases (openPurchaseForm).

import { deleteJSON, escapeHTML, getJSON, patchJSON, postJSON } from "../api.js";
import { closeSheet, currentUser, openSheet, signUpState, toast } from "../shell.js";

export function openAddPurchase(product, summary) {
  openPurchaseForm({
    product,
    price: summary?.lowest?.price,
    storeId: summary?.lowest?.store_id,
  });
}

const today = () => new Date().toISOString().slice(0, 10);

// "12,50" and "12.5" both work.
function parsePrice(text) {
  const value = text.trim().replace(",", ".");
  if (!/^\d+(\.\d{1,2})?$/.test(value) || Number(value) <= 0) return null;
  return Number(value).toFixed(2);
}

// A <select> from a list, or a number box when the list is not available (module not merged).
function pickField({ id, label, items, selected }) {
  if (!items.length)
    return `<div class="field"><label for="${id}">${label} number</label>
      <input id="${id}" type="number" min="1" step="1" value="${selected ?? ""}" required></div>`;
  const options = items
    .map((item) => `<option value="${item.id}"${item.id === selected ? " selected" : ""}>${escapeHTML(item.name)}</option>`)
    .join("");
  return `<div class="field"><label for="${id}">${label}</label><select id="${id}">${options}</select></div>`;
}

// Form to add a purchase, or to edit one (purchase) and delete it.
//   product: the product bought; without it the form lets the user pick one.
//   price, storeId: suggested values for a new purchase.
//   onSaved: called after a purchase is added, changed or deleted.
export async function openPurchaseForm({ purchase, product, price, storeId, onSaved } = {}) {
  const user = currentUser();
  if (!user) return openSheet("Add purchase", signUpState("Sign up to record your purchases."));

  const [stores, products] = await Promise.all([
    getJSON("/api/stores"),
    product ? null : getJSON("/api/products"),
  ]);
  const storeItems = stores.state === "data" ? stores.data : [];
  const productItems = products?.state === "data" ? products.data : [];

  const editing = Boolean(purchase);
  const date = editing ? purchase.purchased_at.slice(0, 10) : today();
  const productField = product
    ? `<div class="field"><label>Product</label><div class="t">${escapeHTML(product.name)}</div></div>`
    : pickField({ id: "pf-product", label: "Product", items: productItems });

  const sheet = openSheet(
    editing ? "Edit purchase" : "Add purchase",
    `<form class="form" id="purchase-form" novalidate>
      ${productField}
      ${pickField({ id: "pf-store", label: "Store", items: storeItems, selected: purchase?.store_id ?? storeId })}
      <div class="field"><label for="pf-price">Price paid (EUR)</label>
        <input id="pf-price" inputmode="decimal" autocomplete="off" value="${escapeHTML(purchase?.price_paid ?? price ?? "")}" required></div>
      <div class="field"><label for="pf-date">Date</label>
        <input id="pf-date" type="date" value="${date}" max="${today()}" required></div>
      <div class="form-msg" id="pf-msg" role="alert"></div>
      <div class="btn-row">
        <button class="btn primary" type="submit">${editing ? "Save" : "Add purchase"}</button>
        ${editing ? '<button class="btn" type="button" id="pf-delete">Delete</button>' : ""}
      </div>
    </form>`,
  );

  const $ = (id) => sheet.querySelector(`#${id}`);
  const fail = (text) => {
    $("pf-msg").textContent = text;
    $("pf-msg").className = "form-msg err";
  };
  const done = (text) => {
    toast(text);
    closeSheet();
    onSaved?.();
  };

  $("purchase-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const pricePaid = parsePrice($("pf-price").value);
    if (!pricePaid) return fail("Enter a price above 0, with up to 2 decimals.");
    if (!$("pf-date").value) return fail("Pick the date of the purchase.");

    const body = { store_id: Number($("pf-store").value), price_paid: pricePaid };
    // Noon UTC, so the purchase stays on the chosen day in every time zone.
    if (!editing || $("pf-date").value !== date) body.purchased_at = `${$("pf-date").value}T12:00:00Z`;

    const result = editing
      ? await patchJSON(`/api/purchases/${purchase.id}?user_id=${user.id}`, body)
      : await postJSON("/api/purchases", {
          ...body,
          user_id: user.id,
          product_id: product ? product.id : Number($("pf-product").value),
        });
    if (result.state === "data") return done(editing ? "Purchase saved" : "Purchase added");
    fail(result.state === "off" ? "Purchases are not connected yet." : result.message);
  });

  $("pf-delete")?.addEventListener("click", async () => {
    const result = await deleteJSON(`/api/purchases/${purchase.id}?user_id=${user.id}`);
    if (result.state === "data") return done("Purchase deleted");
    fail(result.message || "Could not delete the purchase.");
  });
}
