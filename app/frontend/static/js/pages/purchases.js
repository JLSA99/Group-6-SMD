// My purchases and monthly budget: purchases module (Tomas M.).
// Reads GET /api/purchases/summary, /api/purchases and /api/purchases/budgets.
// Product and store names come from the products and stores modules; until those are
// merged the rows say "Product <id>" and "Store <id>".

import { bigMoney, deleteJSON, escapeHTML, getJSON, money, patchJSON, postJSON } from "../api.js";
import { OWNERS, closeSheet, currentUser, emptyState, fill, icon, mountShell, openSheet, pageHead, signUpState, skeleton, toast } from "../shell.js";
import { productImage } from "../media.js";
import { openPurchaseForm } from "../slots/purchase-button.js";

const main = mountShell("purchases");
const user = currentUser();
document.title = "Purchases · Shopping Detective";

const $ = (id) => document.getElementById(id);
const thisMonth = () => new Date().toISOString().slice(0, 7);
let month = thisMonth();
let budget = null; // the budget of the month: { id, amount, currency }, or null

const monthName = (value) =>
  new Date(`${value}-01T12:00:00Z`).toLocaleDateString("en-GB", { month: "long", year: "numeric", timeZone: "UTC" });

main.innerHTML = `${pageHead({ title: "Purchases", owner: OWNERS.tomas, module: "purchases", lede: "Record what you buy and follow your savings against a monthly budget." })}
  <section class="hero" aria-labelledby="saved-label">
    <div>
      <div class="hero-label" id="saved-label">Saved</div>
      <div class="amount swap out" id="saved">&nbsp;</div>
      <div id="budget"></div>
    </div>
    <div class="actions">
      <button class="act pressable" type="button" id="add-purchase"><span>${icon("plus")}</span>Add purchase</button>
      <button class="act pressable" type="button" id="set-budget"><span>${icon("purchases")}</span>Set budget</button>
    </div>
  </section>
  <section class="card" aria-labelledby="h-purchases">
    <div class="card-head"><h2 id="h-purchases">Purchases</h2>
      <div class="field"><label class="sr-only" for="month">Month</label>
        <input id="month" type="month" value="${month}" max="${thisMonth()}"></div></div>
    <div id="purchases">${skeleton(3)}</div>
  </section>`;

if (!user) {
  $("saved").classList.remove("out");
  $("saved").textContent = "–";
  $("budget").innerHTML = `<div class="hero-note">Sign up to record purchases and follow your budget.</div>`;
  $("purchases").innerHTML = signUpState("Your purchases show up here.");
} else {
  $("add-purchase").addEventListener("click", () => openPurchaseForm({ onSaved: load }));
  $("set-budget").addEventListener("click", openBudgetForm);
  $("month").addEventListener("change", (e) => {
    if (!/^\d{4}-(0[1-9]|1[0-2])$/.test(e.target.value)) return;
    month = e.target.value;
    load();
  });
  load();
}

function load() {
  $("saved-label").textContent = `Saved in ${monthName(month)}`;
  loadSummary();
  loadPurchases();
}

// ---------- savings and budget ----------

async function loadSummary() {
  const [summary, budgets] = await Promise.all([
    getJSON(`/api/purchases/summary?user_id=${user.id}&month=${month}`),
    getJSON(`/api/purchases/budgets?user_id=${user.id}&month=${month}`),
  ]);
  budget = budgets.state === "data" ? budgets.data[0] : null;
  $("set-budget").lastChild.textContent = budget ? "Edit budget" : "Set budget";

  if (summary.state !== "data") {
    $("saved").innerHTML = "–";
    $("saved").classList.remove("out");
    $("budget").innerHTML = `<div class="hero-note">${summary.state === "off" ? `Purchases not connected yet · ${OWNERS.tomas}` : escapeHTML(summary.message)}</div>`;
    return;
  }
  const { saved, spent, budget: amount, currency, prices_available, forecast, over_budget_forecast } = summary.data;
  $("saved").innerHTML = prices_available ? bigMoney(saved, currency) : "–";
  $("saved").classList.remove("out");
  $("budget").innerHTML = budgetBar({ spent, amount, currency }) +
    forecastNote({ spent, forecast, amount, over: over_budget_forecast, currency }) +
    (prices_available ? "" : `<div class="hero-note">Prices are not available right now, so savings cannot be shown.</div>`);
}

function budgetBar({ spent, amount, currency }) {
  if (!(Number(amount) > 0))
    return `<div class="hero-note">${money(spent, currency)} spent · no budget set for ${monthName(month)}</div>`;
  const share = Math.min(Number(spent) / Number(amount), 1);
  const left = Number(amount) - Number(spent);
  return `<div class="budget">
    <div class="budget-row"><span>Budget</span><span><b>${money(spent, currency)}</b> of ${money(amount, currency)} spent</span></div>
    <div class="bar" role="progressbar" aria-label="Budget spent" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${Math.round(share * 100)}"><i style="transform:scaleX(${share})"></i></div>
    <div class="budget-row"><span></span><span>${left >= 0 ? `${money(left, currency)} left` : `${money(-left, currency)} over budget`}</span></div></div>`;
}

// The month-end forecast, only while it says more than what is already spent.
function forecastNote({ spent, forecast, amount, over, currency }) {
  if (forecast === undefined || Number(forecast) === Number(spent)) return "";
  const pace = `At this pace: ${money(forecast, currency)} by the end of ${monthName(month)}`;
  if (over) return `<div class="hero-note">${pace} · ${money(Number(forecast) - Number(amount), currency)} over budget by month end</div>`;
  return `<div class="hero-note">${pace}${Number(amount) > 0 ? " · on track" : ""}</div>`;
}

function openBudgetForm() {
  const sheet = openSheet(
    `Budget for ${monthName(month)}`,
    `<form class="form" id="budget-form" novalidate>
      <div class="field"><label for="bf-amount">Amount (EUR)</label>
        <input id="bf-amount" inputmode="decimal" autocomplete="off" value="${escapeHTML(budget?.amount ?? "")}" required></div>
      <div class="form-msg" id="bf-msg" role="alert"></div>
      <div class="btn-row">
        <button class="btn primary" type="submit">Save budget</button>
        ${budget ? '<button class="btn" type="button" id="bf-delete">Remove</button>' : ""}
      </div>
    </form>`,
  );
  const fail = (text) => {
    sheet.querySelector("#bf-msg").textContent = text;
    sheet.querySelector("#bf-msg").className = "form-msg err";
  };
  const saved = (text) => {
    toast(text);
    closeSheet();
    loadSummary();
  };

  sheet.querySelector("#budget-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const value = sheet.querySelector("#bf-amount").value.trim().replace(",", ".");
    if (!/^\d+(\.\d{1,2})?$/.test(value) || Number(value) <= 0) return fail("Enter an amount above 0, with up to 2 decimals.");
    const amount = Number(value).toFixed(2);
    const result = budget
      ? await patchJSON(`/api/purchases/budgets/${budget.id}?user_id=${user.id}`, { amount })
      : await postJSON("/api/purchases/budgets", { user_id: user.id, month, amount });
    if (result.state === "data") return saved("Budget saved");
    fail(result.state === "off" ? "Purchases are not connected yet." : result.message);
  });

  sheet.querySelector("#bf-delete")?.addEventListener("click", async () => {
    const result = await deleteJSON(`/api/purchases/budgets/${budget.id}?user_id=${user.id}`);
    if (result.state === "data") return saved("Budget removed");
    fail(result.message || "Could not remove the budget.");
  });
}

// ---------- the list of purchases ----------

async function loadPurchases() {
  const box = $("purchases");
  box.innerHTML = skeleton(3);
  const [list, products, stores] = await Promise.all([
    getJSON(`/api/purchases?user_id=${user.id}&month=${month}`),
    getJSON("/api/products"),
    getJSON("/api/stores"),
  ]);
  const productById = new Map((products.data || []).map((p) => [p.id, p]));
  const storeName = new Map((stores.data || []).map((s) => [s.id, s.name]));

  fill(box, list, {
    what: "Purchases",
    owner: OWNERS.tomas,
    empty: emptyState(`No purchases in ${monthName(month)}.`),
    render: (rows) => {
      box.innerHTML = rows.map((p) => purchaseRow(p, productById.get(p.product_id), storeName.get(p.store_id))).join("");
      box.querySelectorAll("[data-edit]").forEach((button) =>
        button.addEventListener("click", () => {
          const purchase = rows.find((p) => p.id === Number(button.dataset.edit));
          const product = productById.get(purchase.product_id) || { id: purchase.product_id, name: `Product ${purchase.product_id}` };
          openPurchaseForm({ purchase, product, onSaved: load });
        }),
      );
    },
  });
}

function purchaseRow(purchase, product, store) {
  const name = product?.name || `Product ${purchase.product_id}`;
  const date = new Date(purchase.purchased_at).toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });
  return `<div class="pg-row fade-in">${productImage(name, product?.image_url, "sm")}
    <div class="pg-row-main"><div class="t">${escapeHTML(name)}</div><div class="s">${escapeHTML(store || `Store ${purchase.store_id}`)} · ${date}</div></div>
    <div class="pg-row-end">${money(purchase.price_paid, purchase.currency)}<div><button class="link" type="button" data-edit="${purchase.id}">Edit</button></div></div></div>`;
}
