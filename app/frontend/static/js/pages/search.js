// Search results and catalogue: products module (Jose Luis S.).
// The search box in the top bar opens this page as /search?q=...
//
// GET  /api/products/search?q=   the catalogue, or the search ranking (score per product)
// POST /api/products/match       one store listing -> the catalogue product it is
// POST /api/products             add a product
// PATCH /api/products/{id}       change a product
// DELETE /api/products/{id}      delete a product
//
// Adding, editing and deleting need the login token (sent by api.js), so Add product,
// Edit and Delete only show when someone is signed in. Searching and matching stay public.

import { deleteJSON, escapeHTML, getJSON, patchJSON, postJSON } from "../api.js";
import { productImage } from "../media.js";
import { OWNERS, closeSheet, currentUser, emptyState, fill, icon, mountShell, openSheet, pageHead, skeleton, toast } from "../shell.js";

const main = mountShell("search");
document.title = "Search · Shopping Detective";

const params = new URLSearchParams(location.search);
const query = (params.get("q") || "").trim();
// The latest search hits, so Edit can open the product the button belongs to.
let hits = [];
const user = currentUser();

const $ = (id) => document.getElementById(id);

// Plain words for matched_on, so the page does not show the field name.
const REASONS = {
  ean: "Same barcode",
  name: "Name",
  brand: "Brand",
  category: "Category",
};

main.innerHTML = `
  ${pageHead({
    title: query ? `Search: ${query}` : "Search",
    owner: OWNERS.joseluis,
    module: "products",
    lede: "Find a product in the catalogue, or match a store's own title to that one product.",
  })}
  <section class="card" aria-labelledby="h-results">
    <div class="card-head">
      <h2 id="h-results">${query ? "Search ranking" : "Catalogue"}</h2>
      ${user ? `<button class="btn primary" type="button" id="add-product">${icon("plus")} Add product</button>` : ""}
    </div>
    <p class="pg-hint" id="ranking-note"></p>
    <div id="results">${skeleton(4)}</div>
  </section>
  <section class="card" aria-labelledby="h-match" style="margin-top: 16px">
    <div class="card-head"><h2 id="h-match">Same product in another store?</h2></div>
    <p class="pg-hint">Paste the title a store uses. The same barcode is the same product; otherwise every word of the title has to be in the catalogue name (score 70 or more).</p>
    <form class="form" id="match-form">
      <div class="field"><label for="match-name">Store's title</label>
        <input id="match-name" maxlength="255" autocomplete="off"></div>
      <div class="field"><label for="match-ean">Barcode (optional)</label>
        <input id="match-ean" maxlength="32" autocomplete="off" inputmode="numeric"></div>
      <div class="btn-row"><button class="btn primary" type="submit">Find the product</button></div>
    </form>
    <div id="match-result" style="margin-top: 12px" aria-live="polite"></div>
  </section>`;

if (params.get("focus") === "1") document.getElementById("q")?.focus();

$("ranking-note").textContent = query
  ? "Best matches first. 100 is the same barcode, 90 the same name."
  : "Every product, A to Z. Use the search box to rank them.";

$("add-product")?.addEventListener("click", () => openProductForm(null));
$("match-form").addEventListener("submit", findMatch);
load();

// ---------- the list ----------

async function load() {
  const box = $("results");
  box.innerHTML = skeleton(4);
  const path = query ? `/api/products/search?q=${encodeURIComponent(query)}` : "/api/products/search";
  const result = await getJSON(path);
  fill(box, result, {
    what: "Products",
    owner: OWNERS.joseluis,
    empty: emptyState(query ? "No product matches that search." : "No products yet."),
    render: (rows) => showHits(box, rows),
  });
}

function subtitle(product) {
  const bits = [product.brand, product.category].filter(Boolean);
  if (product.ean) bits.push(product.ean);
  return bits.join(" · ");
}

function showHits(box, rows) {
  hits = rows;
  box.innerHTML = rows
    .map((hit) => {
      const product = hit.product;
      const reason = REASONS[hit.matched_on];
      const score = query && reason ? `${hit.score}<div class="s">${escapeHTML(reason)}</div>` : "";
      return `<div class="pg-row fade-in">
        <a href="/product/${product.id}" aria-label="${escapeHTML(product.name)}">${productImage(product.name, product.image_url, "sm")}</a>
        <div class="pg-row-main">
          <a class="t link" href="/product/${product.id}">${escapeHTML(product.name)}</a>
          <div class="s">${escapeHTML(subtitle(product))}</div>
        </div>
        <div class="pg-row-end">${score}${user ? `<div><button class="link" type="button" data-edit="${product.id}">Edit</button></div>` : ""}</div>
      </div>`;
    })
    .join("");
  box.querySelectorAll("[data-edit]").forEach((button) => {
    button.addEventListener("click", () => {
      const hit = hits.find((item) => item.product.id === Number(button.dataset.edit));
      if (hit) openProductForm(hit.product);
    });
  });
}

// ---------- add / edit / delete ----------

function openProductForm(product) {
  const value = (key) => escapeHTML(product?.[key] ?? "");
  const sheet = openSheet(
    product ? "Edit product" : "Add product",
    `<form class="form" id="product-form">
      <div class="field"><label for="pf-name">Name</label>
        <input id="pf-name" value="${value("name")}" required maxlength="255"></div>
      <div class="field"><label for="pf-brand">Brand</label>
        <input id="pf-brand" value="${value("brand")}" maxlength="100"></div>
      <div class="field"><label for="pf-ean">Barcode (EAN)</label>
        <input id="pf-ean" value="${value("ean")}" maxlength="14"></div>
      <div class="field"><label for="pf-category">Category</label>
        <input id="pf-category" value="${value("category")}" maxlength="100"></div>
      <div class="field"><label for="pf-image">Image URL</label>
        <input id="pf-image" value="${value("image_url")}" maxlength="500"></div>
      <div class="form-msg" id="pf-msg" role="alert"></div>
      <div class="btn-row">
        <button class="btn primary" type="submit">${product ? "Save" : "Add product"}</button>
        ${product ? '<button class="btn" type="button" id="pf-delete">Delete</button>' : ""}
      </div>
    </form>`,
  );
  const fail = (text) => {
    sheet.querySelector("#pf-msg").textContent = text;
    sheet.querySelector("#pf-msg").className = "form-msg err";
  };
  const saved = (text) => {
    toast(text);
    closeSheet();
    load();
  };
  const read = (id) => sheet.querySelector(id).value.trim();
  const form = sheet.querySelector("#product-form");
  const submit = form.querySelector('[type="submit"]');

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const name = read("#pf-name");
    if (!name) return fail("Enter a name.");
    // The buttons stay disabled until the answer comes: a double click on "Add product"
    // (or on Save) sends one request, so it cannot create or save the product twice.
    if (submit.disabled) return;
    const buttons = [...form.querySelectorAll("button")];
    buttons.forEach((button) => (button.disabled = true));
    // One entry per optional field. Create skips an empty box. Edit sends it,
    // so clearing the box clears the field (an empty barcode becomes no barcode).
    const optional = {
      brand: read("#pf-brand"),
      ean: read("#pf-ean"),
      category: read("#pf-category"),
      image_url: read("#pf-image"),
    };
    const body = { name };
    for (const key of Object.keys(optional)) {
      if (product) body[key] = optional[key] || null;
      else if (optional[key]) body[key] = optional[key];
    }
    const result = product
      ? await patchJSON(`/api/products/${product.id}`, body)
      : await postJSON("/api/products", body);
    buttons.forEach((button) => (button.disabled = false));
    if (result.state === "data") return saved(product ? "Product saved" : "Product added");
    fail(result.message || "Could not save the product.");
  });

  sheet.querySelector("#pf-delete")?.addEventListener("click", async () => {
    if (!window.confirm(`Delete the product "${product.name}"?`)) return;
    const result = await deleteJSON(`/api/products/${product.id}`);
    if (result.state === "data") return saved("Product deleted");
    fail(result.message || "Could not delete the product.");
  });
}

// ---------- match a store listing to one catalogue product ----------

async function findMatch(event) {
  event.preventDefault();
  const box = $("match-result");
  const name = $("match-name").value.trim();
  const ean = $("match-ean").value.trim();
  if (!name) {
    box.innerHTML = emptyState("Enter the title the store uses.");
    return;
  }
  const body = { name };
  if (ean) body.ean = ean;
  box.innerHTML = skeleton(1);
  const result = await postJSON("/api/products/match", body);
  // 404 here means "no catalogue product is close enough", not a missing route.
  if (result.state === "error" && result.status === 404) {
    box.innerHTML = emptyState("No catalogue product matches that listing.");
    return;
  }
  fill(box, result, {
    what: "Product match",
    owner: OWNERS.joseluis,
    empty: emptyState("No catalogue product matches that listing."),
    render: (hit) => {
      const product = hit.product;
      const reason = REASONS[hit.matched_on] || hit.matched_on;
      box.innerHTML = `<a class="pg-row fade-in" href="/product/${product.id}">
        ${productImage(product.name, product.image_url, "sm")}
        <div class="pg-row-main"><div class="t">${escapeHTML(product.name)}</div>
        <div class="s">${escapeHTML(reason)} · score ${hit.score}</div></div></a>`;
    },
  });
}
