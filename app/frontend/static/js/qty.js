// Quantity stepper: "− [2] +" for any page that asks "how many?" (styles: .qty in app.css).
//
// How a page uses it:
//   import { qtyStepper, wireQty } from "../qty.js";
//   box.innerHTML = products.map((p) =>
//     `<span>${escapeHTML(p.name)}</span>${qtyStepper({ value: 0, min: 0, max: 1000, label: `Quantity of ${p.name}`, data: { product: p.id } })}`).join("");
//   wireQty(box, (value, el) => save(Number(el.dataset.product), value));
//
// - qtyStepper() returns the HTML. Extra `data` keys become data-* attributes on the wrapper,
//   so onChange knows which row changed (el.dataset.product above).
// - wireQty() listens once on a container (event delegation), so rows can be redrawn freely.
//   It handles the buttons, typing, arrow keys and clamping to min..max, then calls
//   onChange(value, wrapper) only when the number really changed.
// - With min 0, a quantity of 0 shows a single "+" button instead of a zero; going back to 0
//   turns it into "+" again.
// Planned users: the store basket (pages/stores.js, the quantity inputs) and the list rows
// (pages/lists.js). Their owners switch over; this file does not change their pages.

import { escapeHTML } from "./api.js";
import { svg } from "./shell.js";

const PLUS = svg('<path d="M12 5v14M5 12h14"/>');
const MINUS = svg('<path d="M5 12h14"/>');

// A whole number inside min..max; anything unreadable becomes min.
export function clampQty(value, min = 0, max = 99) {
  const n = Math.round(Number(value));
  if (!Number.isFinite(n)) return min;
  return Math.min(Math.max(n, min), max);
}

const dataAttrs = (data) =>
  Object.entries(data || {})
    .map(([key, val]) => ` data-${escapeHTML(key.replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`))}="${escapeHTML(val)}"`)
    .join("");

// The inside of the wrapper for one value: the "+" button at 0, else the stepper.
function innerHTML(value, min, max, label) {
  const name = escapeHTML(label);
  if (value === 0 && min === 0) {
    return `<button class="qty-add" type="button" data-qty-step="1" aria-label="Add, ${name}">${PLUS}</button>`;
  }
  return `<span class="qty" role="group" aria-label="${name}">
    <button class="qty-btn" type="button" data-qty-step="-1" aria-label="Fewer"${value <= min ? " disabled" : ""}>${MINUS}</button>
    <input class="qty-n" type="number" inputmode="numeric" min="${min}" max="${max}" step="1" value="${value}" aria-label="${name}">
    <button class="qty-btn" type="button" data-qty-step="1" aria-label="More"${value >= max ? " disabled" : ""}>${PLUS}</button>
  </span>`;
}

export function qtyStepper({ value = 0, min = 0, max = 99, label = "Quantity", data = {} } = {}) {
  const v = clampQty(value, min, max);
  return `<span class="qty-wrap" data-qty data-qty-min="${min}" data-qty-max="${max}" data-qty-label="${escapeHTML(label)}" data-qty-value="${v}"${dataAttrs(data)}>${innerHTML(v, min, max, label)}</span>`;
}

// Read the current value of a wrapper (for pages that save on submit, not on change).
export const qtyValue = (wrap) => Number(wrap.dataset.qtyValue);

// Set a wrapper to a value: redraws only when it switches between "+" and the stepper.
function setValue(wrap, value, onChange, { focus } = {}) {
  const min = Number(wrap.dataset.qtyMin), max = Number(wrap.dataset.qtyMax);
  const label = wrap.dataset.qtyLabel;
  const old = qtyValue(wrap);
  const v = clampQty(value, min, max);
  const wasAdd = Boolean(wrap.querySelector(".qty-add"));
  const isAdd = v === 0 && min === 0;
  wrap.dataset.qtyValue = String(v);
  if (wasAdd !== isAdd) {
    wrap.innerHTML = innerHTML(v, min, max, label);
    // keep the keyboard where the hand is: on "More" after adding, on "+" after removing
    if (focus) wrap.querySelector(isAdd ? ".qty-add" : '[data-qty-step="1"]')?.focus();
  } else if (!isAdd) {
    wrap.querySelector(".qty-n").value = String(v);
    const [less, more] = wrap.querySelectorAll(".qty-btn");
    less.disabled = v <= min;
    more.disabled = v >= max;
    // a button that just became disabled would drop focus to the page
    if (focus && document.activeElement?.disabled) wrap.querySelector(".qty-n").focus();
  }
  if (v !== old) onChange?.(v, wrap);
}

export function wireQty(root, onChange) {
  root.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-qty-step]");
    const wrap = btn?.closest("[data-qty]");
    if (!wrap || btn.disabled) return;
    setValue(wrap, qtyValue(wrap) + Number(btn.dataset.qtyStep), onChange, { focus: true });
  });
  // Typing: the number is checked when the visitor leaves the box or presses Enter.
  root.addEventListener("change", (e) => {
    const wrap = e.target.classList?.contains("qty-n") && e.target.closest("[data-qty]");
    if (wrap) setValue(wrap, e.target.value, onChange, { focus: true });
  });
  root.addEventListener("keydown", (e) => {
    const wrap = e.target.classList?.contains("qty-n") && e.target.closest("[data-qty]");
    if (!wrap) return;
    if (e.key === "ArrowUp" || e.key === "ArrowDown") {
      e.preventDefault();
      setValue(wrap, qtyValue(wrap) + (e.key === "ArrowUp" ? 1 : -1), onChange, { focus: true });
    } else if (e.key === "Enter") {
      e.preventDefault(); // inside a form: apply the number, do not submit
      setValue(wrap, e.target.value, onChange, { focus: true });
    }
  });
}
