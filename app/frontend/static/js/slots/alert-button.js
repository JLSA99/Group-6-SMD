// Slot: the "Set alert" button on the product page. Owner: Blas G. (users).
// The product page calls openAlert(product, summary) when the button is clicked.
//   product: { id, name, image_url, ... }   summary: the prices summary (lowest price, 30-day stats) or null
//
// The alerts page (pages/alerts.js) reuses the same sheet, so setting or changing an
// alert looks the same everywhere. Everything goes through the users API:
//   POST /api/users/alerts, PATCH and DELETE /api/users/alerts/{id}, GET /api/users/alerts?user_id=

import { apiUrl, escapeHTML, getJSON, money, requestHeaders } from "../api.js";
import { closeSheet, currentUser, emptyState, openSheet, toast } from "../shell.js";
import { productImage } from "../media.js";

// ---------- small helpers shared by the users pages ----------

// api.js has GET and POST; users also needs PATCH and DELETE. Same idea, simpler answer:
//   { ok: true, status, data }  or  { ok: false, status, message }
export async function send(method, path, body) {
  let res;
  try {
    res = await fetch(apiUrl(path), {
      method,
      headers: requestHeaders(Boolean(body)),
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    return { ok: false, status: 0, message: "Can't reach the server. Check that the API is running." };
  }
  let json = null;
  if (res.status !== 204) {
    try {
      json = await res.json();
    } catch {
      json = null;
    }
  }
  if (res.ok) return { ok: true, status: res.status, data: json };
  return { ok: false, status: res.status, message: detailText(json) };
}

// FastAPI errors are {"detail": "text"} or {"detail": [{loc, msg}, ...]}.
export function detailText(json) {
  if (!json || !json.detail) return "Something went wrong. Try again.";
  if (typeof json.detail === "string") return json.detail;
  return json.detail.map((d) => `${d.loc[d.loc.length - 1]}: ${d.msg}`).join(", ");
}

// "4,5" or "4.50" -> "4.50". null if it is not an amount above 0 with at most 2 decimals.
export function parseAmount(text) {
  const t = String(text ?? "").trim().replace(",", ".");
  if (!/^\d+(\.\d{1,2})?$/.test(t)) return null;
  const n = Number(t);
  return n > 0 ? n.toFixed(2) : null;
}

// Link to the account page that comes back here after signing in.
export const signInHref = () => `/account?next=${encodeURIComponent(location.pathname + location.search)}`;

// The user's alert for this product, if they already have one (so we edit it, not duplicate it).
async function findAlert(user, productId) {
  const r = await getJSON(`/api/users/alerts?user_id=${user.id}`);
  if (r.state !== "data" && r.state !== "empty") return undefined; // could not load: do not guess "no alert yet"
  return r.data.find((a) => a.product_id === productId) || null;
}

// The current lowest price of a product from the prices module, or null.
async function lowestPrice(productId) {
  const r = await getJSON(`/api/prices/offers/lowest?product_id=${productId}`);
  return r.state === "data" ? r.data : null;
}

// ---------- the slot ----------

export async function openAlert(product, summary) {
  const user = currentUser();
  if (!user) {
    openSheet(
      "Set alert",
      emptyState(
        "Sign up or log in to get told when this product reaches your price.",
        `<a class="btn primary" href="${escapeHTML(signInHref())}">Sign up or log in</a>`,
      ),
    );
    return;
  }
  const existing = await findAlert(user, product.id);
  if (existing === undefined) {
    toast("Could not load your alerts. Try again in a moment.");
    return;
  }
  openAlertSheet({
    product,
    lowest: summary?.lowest?.price ?? null,
    min30: summary?.min_30d ?? null,
    currency: summary?.currency || "EUR",
    existing,
  });
}

// ---------- the alert sheet: new alert or change an existing one ----------

// Quick targets from the current price: 5 %, 10 %, 20 % below it, and the 30-day low.
function quickTargets(lowest, min30) {
  const now = Number(lowest);
  if (!(now > 0)) return [];
  const list = [5, 10, 20].map((pct) => ({ label: `−${pct} %`, value: (now * (1 - pct / 100)).toFixed(2) }));
  if (Number(min30) > 0 && Number(min30) < now) list.push({ label: "30-day low", value: Number(min30).toFixed(2) });
  return list.filter((t) => Number(t.value) > 0);
}

export function openAlertSheet({ product, lowest = null, min30 = null, currency = "EUR", existing = null, onSaved }) {
  const user = currentUser();
  const name = product.name || `Product ${product.id}`;
  const cur = existing?.currency || currency;
  const quick = quickTargets(lowest, min30);
  const start = existing ? existing.target_price : quick[0]?.value || "";

  const sheet = openSheet(
    existing ? "Your alert" : "Set alert",
    `<form class="form" id="al-form" novalidate>
      <div class="pg-picked">
        ${productImage(name, product.image_url, "md")}
        <div><div class="t">${escapeHTML(name)}</div>
          <div class="pg-meta">${lowest ? `Lowest price now ${money(lowest, cur)}` : "No prices yet"}</div></div>
      </div>
      <div class="pg-field">
        <label for="al-target">Tell me when the price is at or below (${escapeHTML(cur)})</label>
        <div class="pg-input"><input id="al-target" name="target" inputmode="decimal" autocomplete="off"
          value="${escapeHTML(start)}" aria-describedby="al-err" placeholder="0.00"></div>
        <p class="pg-err" id="al-err" role="alert"></p>
      </div>
      ${
        quick.length
          ? `<div class="pg-chips" role="group" aria-label="Quick targets">${quick
              .map((t) => `<button class="pg-chip" type="button" data-v="${t.value}">${escapeHTML(t.label)}<small>${money(t.value, cur)}</small></button>`)
              .join("")}</div>`
          : ""
      }
      <button class="btn primary pg-submit" type="submit">${existing ? "Save alert" : "Set alert"}</button>
      ${
        existing
          ? `<div class="btn-row">
              <button class="btn" type="button" id="al-pause">${existing.is_active ? "Pause alert" : "Resume alert"}</button>
              <button class="btn" type="button" id="al-delete">Delete alert</button>
            </div>`
          : ""
      }
      <p class="form-msg" id="al-msg" aria-live="polite"></p>
    </form>`,
  );

  const form = sheet.querySelector("#al-form");
  const input = sheet.querySelector("#al-target");
  const err = sheet.querySelector("#al-err");
  const msg = sheet.querySelector("#al-msg");
  const box = input.closest(".pg-input");

  const showError = (text) => {
    err.textContent = text;
    box.classList.toggle("invalid", Boolean(text));
    input.setAttribute("aria-invalid", text ? "true" : "false");
  };
  input.addEventListener("input", () => showError(""));
  sheet.querySelectorAll(".pg-chip").forEach((chip) =>
    chip.addEventListener("click", () => {
      input.value = chip.dataset.v;
      showError("");
      input.focus();
    }),
  );

  const done = (alert, text) => {
    closeSheet();
    toast(text);
    onSaved?.(alert);
  };
  const failed = (r) => {
    msg.className = "form-msg err";
    msg.textContent = r.message;
  };

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const target = parseAmount(input.value);
    if (!target) return showError("Enter a price above 0, with at most 2 decimals.");
    const button = form.querySelector(".pg-submit");
    button.disabled = true;
    const r = existing
      ? await send("PATCH", `/api/users/alerts/${existing.id}`, { target_price: target })
      : await send("POST", "/api/users/alerts", {
          user_id: user.id,
          product_id: product.id,
          target_price: target,
          currency: cur,
        });
    button.disabled = false;
    if (!r.ok) return failed(r);
    const reached = lowest && Number(lowest) <= Number(target);
    const paused = existing && !existing.is_active ? " (still paused)" : "";
    done(
      r.data,
      reached
        ? `Already reached: the lowest price is ${money(lowest, cur)}${paused}`
        : `Alert set at ${money(target, cur)}${paused}`,
    );
  });

  if (existing) {
    sheet.querySelector("#al-pause").addEventListener("click", async () => {
      const r = await send("PATCH", `/api/users/alerts/${existing.id}`, { is_active: !existing.is_active });
      if (!r.ok) return failed(r);
      done(r.data, r.data.is_active ? "Alert resumed" : "Alert paused");
    });
    // Deleting asks twice: the first click only changes the button.
    const del = sheet.querySelector("#al-delete");
    del.addEventListener("click", async () => {
      if (!del.dataset.sure) {
        del.dataset.sure = "1";
        del.textContent = "Click again to delete";
        return;
      }
      const r = await send("DELETE", `/api/users/alerts/${existing.id}`);
      if (!r.ok) return failed(r);
      done(null, "Alert deleted");
    });
  }
}

// ---------- new alert from the alerts page: pick the product first ----------

export async function openNewAlert({ alerts = [], onSaved } = {}) {
  const products = await getJSON("/api/products");
  const list = products.state === "data" ? products.data : [];

  const pick = async (product) => {
    const existing = alerts.find((a) => a.product_id === product.id) || null;
    const offer = await lowestPrice(product.id);
    openAlertSheet({ product, lowest: offer?.price ?? null, currency: offer?.currency || "EUR", existing, onSaved });
  };

  // Without the products module there is no catalogue to pick from: ask for the product number.
  if (!list.length) {
    const sheet = openSheet(
      "New alert",
      `<form class="form" id="na-form" novalidate>
        <p class="pg-hint">${
          products.state === "off"
            ? "The product catalogue is not connected yet, so enter the product number."
            : "No products in the catalogue yet. Enter the product number."
        }</p>
        <div class="pg-field"><label for="na-id">Product number</label>
          <div class="pg-input"><input id="na-id" inputmode="numeric" autocomplete="off" aria-describedby="na-err"></div>
          <p class="pg-err" id="na-err" role="alert"></p></div>
        <button class="btn primary pg-submit" type="submit">Next</button>
      </form>`,
    );
    sheet.querySelector("#na-form").addEventListener("submit", (e) => {
      e.preventDefault();
      const id = Number(sheet.querySelector("#na-id").value.trim());
      if (!Number.isInteger(id) || id < 1) {
        sheet.querySelector("#na-err").textContent = "Enter a whole number above 0.";
        return;
      }
      pick({ id, name: `Product ${id}` });
    });
    return;
  }

  const sheet = openSheet(
    "New alert",
    `<div class="pg-pick-box">
      <div class="pg-field"><label for="na-q">Product</label>
        <div class="pg-input"><input id="na-q" type="search" autocomplete="off" placeholder="Search the catalogue"
          aria-controls="na-list"></div></div>
      <ul class="pg-list" id="na-list" role="listbox" aria-label="Products"></ul>
    </div>`,
  );
  const q = sheet.querySelector("#na-q");
  const ul = sheet.querySelector("#na-list");
  const render = () => {
    const words = q.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
    const shown = list
      .filter((p) => words.every((w) => `${p.name} ${p.brand || ""}`.toLowerCase().includes(w)))
      .slice(0, 50);
    ul.innerHTML = shown.length
      ? shown
          .map(
            (p) => `<li class="pg-opt" role="option" tabindex="0" aria-selected="false" data-id="${p.id}">
              ${productImage(p.name, p.image_url, "sm")}<span class="t">${escapeHTML(p.name)}${
                alerts.some((a) => a.product_id === p.id) ? ' <span class="pg-pause">Has alert</span>' : ""
              }</span></li>`,
          )
          .join("")
      : '<li class="pg-opt-empty">No product matches.</li>';
  };
  render();
  q.addEventListener("input", render);
  const choose = (li) => li && pick(list.find((p) => p.id === Number(li.dataset.id)));
  ul.addEventListener("click", (e) => choose(e.target.closest(".pg-opt")));
  ul.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      choose(e.target.closest(".pg-opt"));
    }
  });
}
