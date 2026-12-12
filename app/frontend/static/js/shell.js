// The frontend shell: sidebar, top bar with search, account button, sheets and block states.
// Every page calls mountShell("<page>") first, then fills <main id="content">.

import { escapeHTML, getJSON, setToken } from "./api.js";

export const icons = {
  home: '<path d="M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
  lists: '<path d="M8 6h13M8 12h13M8 18h13M3.5 6h.01M3.5 12h.01M3.5 18h.01"/>',
  purchases: '<path d="M6 2h12v20l-3-2-3 2-3-2-3 2zM9 8h6M9 12h6"/>',
  alerts: '<path d="M6 8a6 6 0 1 1 12 0c0 7 3 9 3 9H3s3-2 3-9M10.3 21a1.9 1.9 0 0 0 3.4 0"/>',
  stores: '<path d="M3 9l1.5-5h15L21 9M3 9v11h18V9M3 9h18M9 20v-6h6v6"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  close: '<path d="M6 6l12 12M18 6 6 18"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6"/>',
  plug: '<path d="M9 2v6M15 2v6M6 8h12v4a6 6 0 0 1-12 0zM12 18v4"/>',
  alert: '<circle cx="12" cy="12" r="9"/><path d="M12 7v6M12 16.5h.01"/>',
  // empty tray (a minus in a circle read as "remove")
  empty: '<path d="M3 13h5l1.5 2.5h5L16 13h5"/><path d="M5.5 5h13L21 13v6a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1v-6z"/>',
  out: '<path d="M14 4h6v6M20 4l-9 9M18 14v6H4V6h6"/>',
  split: '<path d="M7 7h10v10H7zM3 3h4M17 21h4"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
  help: '<circle cx="12" cy="12" r="9"/><path d="M9.6 9.3a2.5 2.5 0 0 1 4.8.9c0 1.7-2.4 2.2-2.4 3.6M12 17h.01"/>',
  refresh: '<path d="M20 11a8 8 0 1 0-2.3 5.7M20 5v6h-6"/>',
  moon: '<path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/>',
};

// One stroke-icon wrapper for the whole app; attrs adds class, size or position.
export const svg = (inner, attrs = "") =>
  `<svg viewBox="0 0 24 24" ${attrs} fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${inner}</svg>`;
export const icon = (name) => svg(icons[name]);

const NAV = [
  ["home", "/", "Home"],
  ["search", "/search", "Search"],
  ["lists", "/lists", "Lists"],
  ["purchases", "/purchases", "Purchases"],
  ["alerts", "/alerts", "Alerts"],
  ["stores", "/stores", "Stores"],
];

// ---------- who builds what (README "Modules") ----------
// Each page and slot shows its owner, so the app itself says who made which part.
export const OWNERS = {
  emile: "Emile H.",
  blas: "Blas G.",
  sara: "Sara F.",
  joseluis: "Jose Luis S.",
  susana: "Susana P.",
  tomas: "Tomas M.",
};

// Title of a page, its owner and one line about it.
export const pageHead = ({ title, owner, module, lede = "" }) =>
  `<div class="pg-intro"><h1 class="page-title">${escapeHTML(title)}</h1>
    <p class="pg-owner">${module ? `<code>${escapeHTML(module)}</code> · ` : ""}by ${escapeHTML(owner)}</p>
    ${lede ? `<p class="pg-lede">${escapeHTML(lede)}</p>` : ""}</div>`;

// A page whose owner has not built it yet. The owner replaces the whole page file.
export function comingSoonPage({ page, title, owner, module, lede, uses = [] }) {
  const main = mountShell(page);
  document.title = `${title} · Shopping Detective`;
  main.innerHTML = `${pageHead({ title, owner, module, lede })}
    <section class="card pg-module pg-soon fade-in" aria-label="Coming soon">
      ${emptyState(`Coming soon · built by ${owner}`)}
      <dl class="pg-soon-facts">
        <div><dt>File</dt><dd><code>app/frontend/static/js/pages/${escapeHTML(page)}.js</code></dd></div>
        ${uses.length ? `<div><dt>Uses</dt><dd>${uses.map((u) => `<code>${escapeHTML(u)}</code>`).join(" ")}</dd></div>` : ""}
      </dl>
    </section>`;
  return main;
}

// A button inside someone else's page (a "slot") whose owner has not built it yet.
export function comingSoonSheet({ title, owner, file, uses = [] }) {
  openSheet(
    title,
    `${emptyState(`Coming soon · built by ${owner}`)}
    <dl class="pg-soon-facts">
      <div><dt>File</dt><dd><code>app/frontend/static/js/slots/${escapeHTML(file)}</code></dd></div>
      ${uses.length ? `<div><dt>Uses</dt><dd>${uses.map((u) => `<code>${escapeHTML(u)}</code>`).join(" ")}</dd></div>` : ""}
    </dl>`,
  );
}

// ---------- the signed-in user ----------
// Sign-up and login belong to the users module (Blas G., pages/account.js). After
// sign-up the API returns the user, and setUser() keeps it in the browser so the
// other pages know the user_id.
const USER_KEY = "sd-user";
export function currentUser() {
  try {
    return JSON.parse(localStorage.getItem(USER_KEY));
  } catch {
    return null;
  }
}
export function setUser(user) {
  if (user) localStorage.setItem(USER_KEY, JSON.stringify({ id: user.id, name: user.name, email: user.email }));
  else {
    localStorage.removeItem(USER_KEY);
    setToken(null); // signed out: the login token goes too
  }
}

// The name in the menu must belong to whoever uses this browser, so on every page:
// - the saved user is checked against the API: a user that no longer exists (other
//   database, deleted) is signed out, and a changed name is updated;
// - signing in or out in another tab reloads this one, so no page shows someone else's data.
function paintUser(user) {
  const label = document.querySelector(".nav-foot span");
  if (label) label.textContent = user ? user.name : "Sign up";
  document.querySelector(".acct-mini")?.setAttribute("aria-label", user ? `Account: ${user.name}` : "Sign up");
}
async function checkUser() {
  const user = currentUser();
  if (!user) return;
  // GET /api/users/{id} once the users module has it (Blas G.); until then the list.
  let fresh;
  const one = await getJSON(`/api/users/${encodeURIComponent(user.id)}`);
  if (one.state === "data") fresh = one.data;
  // 404: the user is gone. 401 / 403: there is no valid login token (expired, or signed in
  // before tokens existed), so the visitor has to sign in again.
  else if (one.state === "error" && [401, 403, 404].includes(one.status)) {
    fresh = null;
    flash(one.status === 404 ? "This account no longer exists." : "Your session ended. Log in again to see your data.", "err");
  }
  else {
    const all = await getJSON("/api/users");
    if (all.state === "off" || all.state === "error") return; // can't check now: keep it
    fresh = (all.data || []).find((u) => u.id === user.id) || null;
  }
  if (!fresh || fresh.email !== user.email) {
    setUser(null);
    location.reload(); // every block was drawn for a user that isn't there
  } else if (fresh.name !== user.name) {
    setUser(fresh);
    paintUser(fresh);
  }
}

export function initials(text) {
  // "Emile Holemans" -> "EH", "iPhone 17 128 GB" -> "IP", "PlayStation 5 Slim" -> "PL".
  const all = String(text || "").trim().split(/\s+/).filter(Boolean);
  const stop = all.findIndex((w) => !/^\p{L}/u.test(w)); // stop at "17" in "iPhone 17 128 GB"
  const words = stop === -1 ? all : all.slice(0, Math.max(stop, 1));
  return ((words[0]?.[0] || "") + (words[1]?.[0] || words[0]?.[1] || "")).toUpperCase() || "?";
}

// ---------- theme: day / night ----------
// The inline script in page.html sets data-theme before first paint; this part switches it.
const THEME_KEY = "sd-theme";
const THEME_COLOR = { light: "#f6f6f9", dark: "#0b0b0f" };
const currentTheme = () => (document.documentElement.dataset.theme === "light" ? "light" : "dark");

function applyTheme(theme, { animate = false } = {}) {
  const root = document.documentElement;
  if (animate) {
    root.classList.add("theme-anim");
    setTimeout(() => root.classList.remove("theme-anim"), 300);
  }
  root.dataset.theme = theme;
  root.style.colorScheme = theme;
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", THEME_COLOR[theme]);
  const btn = document.querySelector(".theme-toggle");
  if (btn) btn.setAttribute("aria-label", theme === "light" ? "Switch to night mode" : "Switch to day mode");
  document.dispatchEvent(new CustomEvent("sd:theme", { detail: { theme, choice: storedTheme() } }));
}

// The saved choice: "light", "dark", or "system" when nothing is saved.
export function storedTheme() {
  try {
    const v = localStorage.getItem(THEME_KEY);
    return v === "light" || v === "dark" ? v : "system";
  } catch {
    return "system";
  }
}

// choice: "system" | "light" | "dark". System forgets the saved key and follows the device.
export function setTheme(choice) {
  try {
    if (choice === "light" || choice === "dark") localStorage.setItem(THEME_KEY, choice);
    else localStorage.removeItem(THEME_KEY);
  } catch {
    /* storage blocked: the choice lasts for this visit */
  }
  const theme = choice === "light" || choice === "dark" ? choice : matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark";
  applyTheme(theme, { animate: true });
}

function toggleTheme() {
  setTheme(currentTheme() === "light" ? "dark" : "light");
}

// ---------- toast ----------
let toastTimer = null;
// A toast for the next page: survives a reload or a move to another page (sessionStorage),
// for messages said just before the page changes ("Welcome back", "Session ended").
const FLASH_KEY = "sd-flash";
export function flash(message, tone = "ok") {
  try {
    sessionStorage.setItem(FLASH_KEY, JSON.stringify({ message, tone }));
  } catch {
    // private mode without storage: the message is skipped, nothing breaks
  }
}
function showFlash() {
  try {
    const saved = JSON.parse(sessionStorage.getItem(FLASH_KEY) || "null");
    sessionStorage.removeItem(FLASH_KEY);
    if (saved?.message) toast(saved.message, { tone: saved.tone });
  } catch {
    // nothing saved, or storage is off
  }
}

export function toast(message, { tone = "ok" } = {}) {
  let host = document.querySelector(".toast-host");
  if (!host) {
    host = document.createElement("div");
    host.className = "toast-host";
    host.setAttribute("role", "status");
    host.setAttribute("aria-live", "polite");
    document.body.append(host);
  }
  clearTimeout(toastTimer);
  host.replaceChildren();
  const el = document.createElement("div");
  el.className = `toast ${tone === "err" ? "err" : "ok"}`;
  el.textContent = message;
  host.append(el);
  toastTimer = setTimeout(() => {
    el.classList.add("leaving");
    setTimeout(() => el.remove(), 220);
  }, 2600);
}

const LOGO =
  '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="m20 20-4.9-4.9"/><circle cx="10.5" cy="10.5" r="1.5" fill="currentColor" stroke="none"/></svg>';

// ---------- layout ----------
export function mountShell(page) {
  const user = currentUser();
  const q = page === "search" ? new URLSearchParams(location.search).get("q") || "" : "";
  document.body.insertAdjacentHTML(
    "afterbegin",
    `<div class="layout">
      <nav class="side" aria-label="Main">
        <a class="brand" href="/">${LOGO}<span>Shopping Detective</span></a>
        ${NAV.map(
          ([key, href, label]) =>
            `<a class="nav" href="${href}" ${key === page ? 'aria-current="page"' : ""}>${icon(key)}<span>${label}</span></a>`,
        ).join("")}
        <a class="nav nav-foot" href="/account" ${page === "account" ? 'aria-current="page"' : ""}>${icon("user")}<span>${user ? escapeHTML(user.name) : "Sign up"}</span></a>
      </nav>
      <div class="main">
        <header class="top">
          <form class="search" role="search" action="/search">
            ${icon("search")}
            <label class="sr-only" for="q">Search a product</label>
            <input id="q" name="q" type="search" placeholder="Search products" value="${escapeHTML(q)}" autocomplete="off" enterkeyhint="search" maxlength="120">
            <button class="clear" type="button" aria-label="Clear search" tabindex="-1">${icon("close")}</button>
          </form>
          <button class="icon-btn theme-toggle pressable" type="button" aria-label="Switch to day mode">
            <span class="ti sun">${icon("sun")}</span><span class="ti moon">${icon("moon")}</span>
          </button>
          <button class="icon-btn help-btn pressable" type="button" aria-label="How the app is connected" aria-haspopup="dialog">${icon("help")}</button>
          <a class="icon-btn acct-mini pressable" href="/account" aria-label="${user ? "Account: " + escapeHTML(user.name) : "Sign up"}">${icon("user")}</a>
        </header>
        <main class="content" id="content"></main>
      </div>
    </div>
    <div class="backdrop" data-close></div>
    <aside class="sheet" role="dialog" aria-modal="true" aria-labelledby="sheet-title"></aside>
    <div class="toast-host" role="status" aria-live="polite"></div>`,
  );
  const form = document.querySelector(".search");
  const input = document.getElementById("q");
  const clear = form.querySelector(".clear");

  // Theme toggle (also follows the system while the visitor has not chosen).
  applyTheme(currentTheme());
  document.querySelector(".theme-toggle").addEventListener("click", toggleTheme);
  const help = document.querySelector(".help-btn");
  help.addEventListener("click", () => import("./architecture.js").then((m) => m.openArchitecture(help)));
  matchMedia("(prefers-color-scheme: light)").addEventListener?.("change", (e) => {
    if (storedTheme() === "system") applyTheme(e.matches ? "light" : "dark", { animate: true });
  });

  // Clear button: shows while there is text, keeps focus in the field.
  const syncClear = () => {
    form.classList.toggle("has-text", input.value.length > 0);
    clear.tabIndex = input.value.length > 0 ? 0 : -1;
  };
  input.addEventListener("input", syncClear);
  syncClear();
  clear.addEventListener("click", () => {
    // On a search results page, clearing the box also clears the results.
    if (location.pathname.replace(/\/+$/, "") === "/search" && new URLSearchParams(location.search).get("q")) {
      location.assign("/search");
      return;
    }
    input.value = "";
    syncClear();
    input.dispatchEvent(new Event("input", { bubbles: true }));
    input.focus();
  });

  // Search suggestions under the box: a slot of the products module (Jose Luis S.),
  // in slots/search-suggest.js. The search still works without it.
  import("./slots/search-suggest.js").then((m) => m.attachSuggest(input, form));

  document.querySelector(".backdrop").addEventListener("click", closeSheet);
  addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeSheet();
    if (e.key === "Tab" && document.body.classList.contains("sheet-open")) trapFocus(e);
    const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName) || document.activeElement?.isContentEditable;
    if (e.key === "/" && !typing && !e.metaKey && !e.ctrlKey && !e.altKey) {
      e.preventDefault();
      input.focus();
    }
  });
  showFlash();
  checkUser();
  addEventListener("storage", (e) => {
    if (e.key === USER_KEY || e.key === null) location.reload();
  });
  return document.getElementById("content");
}

// ---------- sheet: actions open here instead of a new page ----------
let lastFocus = null;

// Keep Tab inside the open sheet.
function trapFocus(e) {
  const items = [...document.querySelector(".sheet").querySelectorAll('a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled])')];
  if (!items.length) return;
  const first = items[0];
  const last = items[items.length - 1];
  if (e.shiftKey && (document.activeElement === first || !items.includes(document.activeElement))) {
    e.preventDefault();
    last.focus();
  } else if (!e.shiftKey && document.activeElement === last) {
    e.preventDefault();
    first.focus();
  }
}
export function openSheet(title, bodyHTML) {
  const sheet = document.querySelector(".sheet");
  lastFocus = document.activeElement;
  sheet.innerHTML = `<div class="sheet-head"><h2 id="sheet-title">${escapeHTML(title)}</h2>
    <button class="icon-btn" type="button" aria-label="Close" data-close>${icon("close")}</button></div>${bodyHTML}`;
  sheet.querySelector("[data-close]").addEventListener("click", closeSheet);
  document.body.classList.add("sheet-open");
  requestAnimationFrame(() => (sheet.querySelector("input, select, .btn.primary") || sheet.querySelector("button"))?.focus());
  return sheet;
}
export function closeSheet() {
  if (!document.body.classList.contains("sheet-open")) return;
  document.body.classList.remove("sheet-open");
  if (lastFocus?.isConnected) lastFocus.focus();
}

// ---------- block states ----------
export const skeleton = (rows = 2) =>
  `<div aria-busy="true" aria-label="Loading">${'<div class="pg-sk-row"><i class="pg-sk"></i><i class="pg-sk"></i><i class="pg-sk"></i></div>'.repeat(rows)}</div>`;

// The owner's module is not merged yet, so its endpoint does not exist.
export const notConnected = (what, owner) =>
  `<div class="state">${icon("plug")}<span><b>${escapeHTML(what)}</b> not connected yet${owner ? ` · ${escapeHTML(owner)}` : ""}</span></div>`;

export const emptyState = (text, actionHTML = "") =>
  `<div class="state">${icon("empty")}<span>${escapeHTML(text)}</span>${actionHTML}</div>`;

export const errorState = (message) =>
  `<div class="state err" role="alert">${icon("alert")}<span>${escapeHTML(message)}</span></div>`;

export const signUpState = (text) =>
  emptyState(text, '<a class="btn" href="/account">Sign up</a>');

// Shows the right state for a getJSON result, or calls render(data) when there is data.
export function fill(node, result, { what, owner, empty, render }) {
  if (result.state === "off") node.innerHTML = notConnected(what, owner);
  else if (result.state === "error") node.innerHTML = errorState(result.message);
  else if (result.state === "empty") node.innerHTML = empty || emptyState("Nothing here yet.");
  else render(result.data);
}
