// My shopping lists and their cheapest basket: baskets module (Susana P.).
// Block 1 reads GET /api/baskets?user_id= (my lists) and creates one with POST /api/baskets.
// Block 2 shows one list: POST /api/baskets/{id}/items adds a product, PATCH /api/baskets/{id}
// changes its name or items, DELETE removes it.
// Block 3 reads GET /api/baskets/{id}/cheapest: one store vs. split across stores, with shipping.
// Product names come from GET /api/products; until it answers the rows say "Product <id>".

import { deleteJSON, escapeHTML, getJSON, money, patchJSON, postJSON } from "../api.js";
import { productImage } from "../media.js";
import {
  OWNERS,
  closeSheet,
  currentUser,
  emptyState,
  errorState,
  fill,
  icon,
  mountShell,
  notConnected,
  openSheet,
  pageHead,
  signUpState,
  skeleton,
  toast,
} from "../shell.js";

const main = mountShell("lists");
const user = currentUser();
document.title = "Lists · Shopping Detective";

const $ = (id) => document.getElementById(id);
let lists = []; // my lists, as GET /api/baskets returns them
let selectedId = null; // the list shown in block 2
let productById = new Map(); // product id -> product, for names and images
let saving = false; // true while a change of the list is being saved: other clicks wait

// Runs one save at a time, with its button (or the whole products block) disabled meanwhile,
// so a double click or a quick second click can't send the same change twice.
async function oneAtATime(controls, save) {
  if (saving) return;
  saving = true;
  controls.forEach((c) => (c.disabled = true));
  try {
    await save();
  } finally {
    saving = false;
    controls.forEach((c) => (c.disabled = false));
  }
}

main.innerHTML = `${pageHead({
  title: "Lists",
  owner: OWNERS.susana,
  module: "baskets",
  lede: "Build a shopping list and see the cheapest way to buy it, shipping included.",
})}
  <div class="grid-2">
    <section class="card" aria-labelledby="h-lists">
      <div class="card-head"><h2 id="h-lists">My lists</h2>
        <button class="btn" type="button" id="new-list">${icon("plus")} New list</button></div>
      <div id="lists">${skeleton(3)}</div>
    </section>
    <section class="card" aria-labelledby="h-list">
      <div class="card-head"><h2 id="h-list">Products</h2><div id="list-actions"></div></div>
      <div id="items">${emptyState("Pick a list to see its products.")}</div>
    </section>
  </div>
  <section class="card" aria-labelledby="h-cheapest" style="margin-top: 16px">
    <div class="card-head"><h2 id="h-cheapest">Cheapest basket</h2></div>
    <div id="cheapest" aria-live="polite">${emptyState("Pick a list to compare stores.")}</div>
  </section>`;

if (!user) {
  $("lists").innerHTML = signUpState("Your shopping lists show up here.");
  $("new-list").style.display = "none";
} else {
  $("new-list").addEventListener("click", openNewListForm);
  loadProducts().then(loadLists);
}

async function loadProducts() {
  const products = await getJSON("/api/products");
  productById = new Map((products.data || []).map((p) => [p.id, p]));
}

const productName = (id) => productById.get(id)?.name || `Product ${id}`;
const countText = (n, word = "product") => `${n} ${word}${n === 1 ? "" : "s"}`;

// ---------- Block 1: my lists ----------

async function loadLists() {
  const box = $("lists");
  const result = await getJSON(`/api/baskets?user_id=${user.id}`);
  lists = result.state === "data" ? result.data : [];
  if (!lists.some((l) => l.id === selectedId)) selectedId = lists[0]?.id ?? null;

  fill(box, result, {
    what: "Shopping lists",
    owner: OWNERS.susana,
    empty: emptyState("No lists yet. Create your first one."),
    render: (rows) => {
      box.innerHTML = rows
        .map(
          (l) => `<button class="pg-row fade-in" type="button" data-list="${l.id}"
              aria-pressed="${l.id === selectedId}" style="width: 100%; text-align: left">
            <div class="ico" aria-hidden="true">${icon("lists")}</div>
            <div class="pg-row-main"><div class="t">${escapeHTML(l.name)}</div>
            <div class="s">${countText(l.items.length)}</div></div></button>`,
        )
        .join("");
      box.querySelectorAll("[data-list]").forEach((row) =>
        row.addEventListener("click", () => {
          selectedId = Number(row.dataset.list);
          loadLists();
        }),
      );
    },
  });
  showList();
}

function openNewListForm() {
  const sheet = openSheet(
    "New list",
    `<form class="form" id="new-list-form" novalidate>
      <div class="field"><label for="nl-name">Name</label>
        <input id="nl-name" maxlength="100" placeholder="Christmas gifts" required></div>
      <div class="form-msg" id="nl-msg" role="alert"></div>
      <div class="btn-row"><button class="btn primary" type="submit">Create list</button></div>
    </form>`,
  );
  const form = sheet.querySelector("#new-list-form");
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const name = sheet.querySelector("#nl-name").value.trim();
    const msg = sheet.querySelector("#nl-msg");
    if (!name) {
      msg.textContent = "Give the list a name.";
      msg.className = "form-msg err";
      return;
    }
    // The button stays disabled until the answer comes: a double click creates one list.
    oneAtATime([form.querySelector('[type="submit"]')], async () => {
      const result = await postJSON("/api/baskets", { user_id: user.id, name, items: [] });
      if (result.state !== "data") {
        msg.textContent = result.state === "off" ? "Lists are not connected yet." : result.message;
        msg.className = "form-msg err";
        return;
      }
      toast("List created");
      closeSheet();
      selectedId = result.data.id;
      loadLists();
    });
  });
}

// ---------- Block 2: the products of one list ----------

function showList() {
  const box = $("items");
  const list = lists.find((l) => l.id === selectedId);
  if (!list) {
    $("h-list").textContent = "Products";
    $("list-actions").innerHTML = "";
    box.innerHTML = emptyState("Pick a list to see its products.");
    $("cheapest").innerHTML = emptyState("Pick a list to compare stores.");
    return;
  }

  $("h-list").textContent = list.name;
  $("list-actions").innerHTML = `<button class="link" type="button" id="rename">Rename</button>
    · <button class="link" type="button" id="delete-list">Delete</button>`;
  $("rename").addEventListener("click", () => openRenameForm(list));
  $("delete-list").addEventListener("click", () => deleteList(list));

  const rows = list.items
    .map(
      (item) => `<div class="pg-row fade-in">${productImage(productName(item.product_id), productById.get(item.product_id)?.image_url, "sm")}
        <div class="pg-row-main"><div class="t">${escapeHTML(productName(item.product_id))}</div>
        <div class="s"><label>Quantity <input type="number" min="1" max="1000" step="1" value="${item.quantity}"
          data-qty="${item.product_id}" style="width: 4.5rem"></label></div></div>
        <div class="pg-row-end"><button class="link" type="button" data-remove="${item.product_id}">Remove</button></div></div>`,
    )
    .join("");

  box.innerHTML = `${rows || emptyState("This list has no products yet.")}
    <form class="form" id="add-item" style="margin-top: 12px">${addProductFields()}</form>`;

  box.querySelectorAll("[data-qty]").forEach((input) =>
    input.addEventListener("change", () => {
      const quantity = Number(input.value);
      if (!Number.isInteger(quantity) || quantity < 1 || quantity > 1000) return toast("Quantity is 1 to 1000", { tone: "err" });
      const items = list.items.map((i) => ({
        product_id: i.product_id,
        quantity: i.product_id === Number(input.dataset.qty) ? quantity : i.quantity,
      }));
      saveItems(list, items, "Quantity saved");
    }),
  );
  box.querySelectorAll("[data-remove]").forEach((button) =>
    button.addEventListener("click", () => {
      const items = list.items
        .filter((i) => i.product_id !== Number(button.dataset.remove))
        .map(({ product_id, quantity }) => ({ product_id, quantity }));
      saveItems(list, items, "Product removed");
    }),
  );
  $("add-item").addEventListener("submit", (e) => {
    e.preventDefault();
    const productId = Number($("add-product").value);
    const quantity = Number($("add-qty").value);
    if (!productId) return toast("Pick a product", { tone: "err" });
    if (!Number.isInteger(quantity) || quantity < 1 || quantity > 1000) return toast("Quantity is 1 to 1000", { tone: "err" });
    // One product at a time, added on the server: a quick second add can't drop the first.
    oneAtATime(controlsOf(box), async () => {
      const url = `/api/baskets/${list.id}/items?user_id=${user.id}`;
      const result = await postJSON(url, { product_id: productId, quantity });
      if (result.state !== "data") return toast(result.message || "Could not add the product", { tone: "err" });
      toast("Product added");
      await loadLists();
    });
  });

  loadCheapest(list);
}

// A product picker from GET /api/products, or a number box if products is not connected.
function addProductFields() {
  const products = [...productById.values()];
  const picker = products.length
    ? `<select id="add-product" style="width: 100%; max-width: 100%; box-sizing: border-box">${products.map((p) => `<option value="${p.id}">${escapeHTML(p.name)}</option>`).join("")}</select>`
    : `<input id="add-product" type="number" min="1" step="1" placeholder="Product id">`;
  return `<div class="field"><label for="add-product">Add a product</label>${picker}</div>
    <div class="field"><label for="add-qty">Quantity</label>
      <input id="add-qty" type="number" min="1" max="1000" step="1" value="1" style="width: 5rem"></div>
    <div class="btn-row"><button class="btn primary" type="submit">Add</button></div>`;
}

// Every input and button of the products block, disabled while a change is saved.
const controlsOf = (box) => [...box.querySelectorAll("input, select, button")];

// PATCH with all the items: the API replaces the items of the list with these.
// One change at a time, so a quick second change starts from the saved list, not an old one.
function saveItems(list, items, okText) {
  return oneAtATime(controlsOf($("items")), async () => {
    const result = await patchJSON(`/api/baskets/${list.id}?user_id=${user.id}`, { items });
    if (result.state !== "data") return toast(result.message || "Could not save the list", { tone: "err" });
    toast(okText);
    await loadLists();
  });
}

function openRenameForm(list) {
  const sheet = openSheet(
    "Rename list",
    `<form class="form" id="rename-form" novalidate>
      <div class="field"><label for="rn-name">Name</label>
        <input id="rn-name" maxlength="100" value="${escapeHTML(list.name)}" required></div>
      <div class="form-msg" id="rn-msg" role="alert"></div>
      <div class="btn-row"><button class="btn primary" type="submit">Save</button></div>
    </form>`,
  );
  sheet.querySelector("#rename-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const name = sheet.querySelector("#rn-name").value.trim();
    const msg = sheet.querySelector("#rn-msg");
    if (!name) {
      msg.textContent = "Give the list a name.";
      msg.className = "form-msg err";
      return;
    }
    const result = await patchJSON(`/api/baskets/${list.id}?user_id=${user.id}`, { name });
    if (result.state !== "data") {
      msg.textContent = result.message || "Could not rename the list.";
      msg.className = "form-msg err";
      return;
    }
    toast("List renamed");
    closeSheet();
    loadLists();
  });
}

async function deleteList(list) {
  if (!window.confirm(`Delete the list "${list.name}"?`)) return;
  const result = await deleteJSON(`/api/baskets/${list.id}?user_id=${user.id}`);
  if (result.state !== "data") return toast(result.message || "Could not delete the list", { tone: "err" });
  toast("List deleted");
  selectedId = null;
  loadLists();
}

// ---------- Block 3: the cheapest basket ----------

async function loadCheapest(list) {
  const box = $("cheapest");
  if (list.items.length === 0) return (box.innerHTML = emptyState("Add products to see where the list is cheapest."));
  box.innerHTML = skeleton(2);
  const result = await getJSON(`/api/baskets/${list.id}/cheapest?user_id=${user.id}`);
  if (result.state === "off") return (box.innerHTML = notConnected("Cheapest basket", OWNERS.susana));
  if (result.state === "error") return (box.innerHTML = errorState(result.message));

  const c = result.data;
  if (!c.best) return (box.innerHTML = emptyState("No store sells these products yet."));

  const verdict =
    c.best === "split"
      ? `Splitting the list is cheapest: ${money(c.split.total)}${Number(c.savings) > 0 ? `, ${money(c.savings)} less than one store` : ""}.`
      : `${escapeHTML(c.one_store.store_name)} is cheapest for the whole list: ${money(c.one_store.total)}${Number(c.savings) > 0 ? `, ${money(c.savings)} less than splitting` : ""}.`;

  const oneStore = c.one_store
    ? `<div class="pg-row"><div class="ico" aria-hidden="true">${icon("stores")}</div>
        <div class="pg-row-main"><div class="t">All at ${escapeHTML(c.one_store.store_name)}${c.best === "one_store" ? ' <span class="badge down">Best</span>' : ""}</div>
        <div class="s">Products ${money(c.one_store.subtotal)} · Shipping ${money(c.one_store.shipping)}</div></div>
        <div class="pg-row-end">${money(c.one_store.total)}</div></div>`
    : `<div class="pg-row"><div class="ico" aria-hidden="true">${icon("stores")}</div>
        <div class="pg-row-main"><div class="t">One store</div><div class="s">No store sells every product of the list</div></div></div>`;

  const parts = c.split.stores
    .map(
      (s) => `<div class="s">${escapeHTML(s.store_name)}: ${s.product_ids.map((id) => escapeHTML(productName(id))).join(", ")}
        · ${money(s.subtotal)} + shipping ${money(s.shipping)}</div>`,
    )
    .join("");
  const split = `<div class="pg-row"><div class="ico" aria-hidden="true">${icon("split")}</div>
      <div class="pg-row-main"><div class="t">Split across ${countText(c.split.stores.length, "store")}${c.best === "split" ? ' <span class="badge down">Best</span>' : ""}</div>
      ${parts}</div>
      <div class="pg-row-end">${money(c.split.total)}</div></div>`;

  const missing = c.unavailable_product_ids.length
    ? `<p class="s">No store sells: ${c.unavailable_product_ids.map((id) => escapeHTML(productName(id))).join(", ")}.</p>`
    : "";

  box.innerHTML = `<p class="fade-in"><b>${verdict}</b></p>${oneStore}${split}${missing}`;
}
