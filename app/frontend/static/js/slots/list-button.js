// Slot: the "Add to list" button on the product page. Owner: Susana P. (baskets).
// The product page calls openAddToList(product) when the button is clicked.
//   product: { id, name, ... }
// Adds the product to one of my lists (POST /api/baskets/{id}/items, on the server, so the
// quantities add up there), or creates a new list with it (POST /api/baskets).

import { escapeHTML, getJSON, postJSON } from "../api.js";
import { closeSheet, currentUser, openSheet, signUpState, toast } from "../shell.js";

const NEW = "new"; // value of the "New list" option

export async function openAddToList(product) {
  const user = currentUser();
  if (!user) return openSheet("Add to list", signUpState("Sign up to build shopping lists."));

  const result = await getJSON(`/api/baskets?user_id=${user.id}`);
  if (result.state === "off" || result.state === "error")
    return openSheet("Add to list", `<p>${escapeHTML(result.message || "Lists are not connected yet.")}</p>`);
  const lists = result.state === "data" ? result.data : [];

  const options = lists
    .map((l) => `<option value="${l.id}">${escapeHTML(l.name)} (${l.items.length})</option>`)
    .join("");
  const sheet = openSheet(
    "Add to list",
    `<form class="form" id="add-to-list" novalidate>
      <div class="field"><label>Product</label><div class="t">${escapeHTML(product.name)}</div></div>
      <div class="field"><label for="al-list">List</label>
        <select id="al-list">${options}<option value="${NEW}">New list…</option></select></div>
      <div class="field" id="al-name-field"><label for="al-name">Name of the new list</label>
        <input id="al-name" maxlength="100" placeholder="Christmas gifts"></div>
      <div class="field"><label for="al-qty">Quantity</label>
        <input id="al-qty" type="number" min="1" max="1000" step="1" value="1"></div>
      <div class="form-msg" id="al-msg" role="alert"></div>
      <div class="btn-row"><button class="btn primary" type="submit">Add to list</button></div>
    </form>`,
  );

  const $ = (id) => sheet.querySelector(`#${id}`);
  // The name box is only needed for a new list.
  const toggleName = () => ($("al-name-field").style.display = $("al-list").value === NEW ? "" : "none");
  $("al-list").addEventListener("change", toggleName);
  toggleName();

  const fail = (text) => {
    $("al-msg").textContent = text;
    $("al-msg").className = "form-msg err";
  };

  const submit = $("add-to-list").querySelector('[type="submit"]');
  let saving = false; // a double click adds the product (or creates the list) once

  $("add-to-list").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (saving) return;
    const quantity = Number($("al-qty").value);
    if (!Number.isInteger(quantity) || quantity < 1 || quantity > 1000) return fail("Quantity is 1 to 1000.");

    const name = $("al-name").value.trim();
    if ($("al-list").value === NEW && !name) return fail("Give the new list a name.");

    saving = true;
    submit.disabled = true;
    let saved;
    try {
      if ($("al-list").value === NEW) {
        saved = await postJSON("/api/baskets", {
          user_id: user.id,
          name,
          items: [{ product_id: product.id, quantity }],
        });
      } else {
        // Added on the server: if the product is already in the list, the quantities add up
        // there, from the list as it is now (not from the copy this sheet opened with).
        const url = `/api/baskets/${Number($("al-list").value)}/items?user_id=${user.id}`;
        saved = await postJSON(url, { product_id: product.id, quantity });
      }
    } finally {
      saving = false;
      submit.disabled = false;
    }

    if (saved.state !== "data") return fail(saved.message || "Could not save the list.");
    toast(`Added to ${saved.data.name}`);
    closeSheet();
  });
}
