// Talking to the API. Every block on a page reads ONE endpoint through getJSON.
//
// getJSON returns one of four states, so each block can show the right thing:
//   { state: "data",  data }    the endpoint answered with something to show
//   { state: "empty", data }    the endpoint answered with an empty list
//   { state: "off" }            the endpoint does not exist yet (module not merged)
//   { state: "error", message } the endpoint exists but something went wrong
//
// "off" means FastAPI's own 404 ({"detail": "Not Found"}): the route is missing.
// A 404 with any other detail (e.g. "User not found") is a real answer, so it is an error.

// Where the API is. config.js sets window.API_BASE before any page script runs:
//   ""                       the API serves the pages itself (uv run fastapi dev): same address
//   "https://api.example.io"  the pages run in their own container (nginx), the API elsewhere
// Every call goes through apiUrl(), so the API's address is set in one place only.
export const API_BASE = String(window.API_BASE || "").replace(/\/+$/, "");
export const apiUrl = (path) => API_BASE + path;

// The login token (users module). Sign-up and login give it, setToken() keeps it in the
// browser, and every request sends it as "Authorization: Bearer <token>", so the modules
// know who is asking and only give back that user's own data. Signing out removes it.
const TOKEN_KEY = "sd-token";
export const getToken = () => localStorage.getItem(TOKEN_KEY);
export function setToken(token) {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}
// The headers of a request: the content type when there is a body, and the token when signed in.
export function requestHeaders(hasBody) {
  const headers = hasBody ? { "Content-Type": "application/json" } : {};
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  return headers;
}

// ---------- save confirmation on the form's button ----------
// When a form is sent and the save it starts works, its submit button shows a check for a
// moment (CSS .btn.is-saved). The pages need no code for this:
// - a document-wide "submit" listener remembers which button sent the form (event.submitter);
// - every write (POST, PATCH, PUT, DELETE) that starts within 3 s of it and answers 2xx marks
//   that button. Writes go through fetch, also the ones a page sends with its own helper, so
//   fetch is wrapped once here; it returns the very same answer, nothing else changes.
// - a click on any other button (Delete, Pause, Cancel) forgets the form, so that write is not
//   taken for the form's save;
// - a page that draws the form again after saving (Lists) gets the check on the new button,
//   found by the form's id, for what is left of the 900 ms.
const SAVE_WINDOW_MS = 3000;
const SAVED_MS = 900;
let lastSubmit = null; // { button, formId, at }
let lastSavedAt = 0;

document.addEventListener(
  "submit",
  (e) => {
    const button = e.submitter || e.target.querySelector('[type="submit"]');
    lastSubmit = button ? { button, formId: e.target.getAttribute("id"), at: Date.now() } : null;
  },
  true,
);
document.addEventListener(
  "click",
  (e) => {
    const clicked = e.target.closest?.("button, a");
    if (clicked && clicked.type !== "submit") lastSubmit = null;
  },
  true,
);

function markSaved({ button, formId }) {
  const at = (lastSavedAt = Date.now());
  const show = (b) => {
    b.classList.add("is-saved");
    clearTimeout(b.savedTimer);
    b.savedTimer = setTimeout(() => b.classList.remove("is-saved"), SAVED_MS - (Date.now() - at));
  };
  show(button);
  if (!formId) return;
  // The page may draw the form again: look for its new submit button a few times.
  const follow = setInterval(() => {
    if (Date.now() - at > SAVED_MS - 200) return clearInterval(follow);
    if (button.isConnected) return;
    const again = document.getElementById(formId)?.querySelector('[type="submit"]');
    if (again && !again.classList.contains("is-saved")) show(again);
  }, 50);
}

// True right after a form's save worked: the toast that follows shows a check (shell.js).
export const justSaved = () => Date.now() - lastSavedAt < 1500;

const nativeFetch = window.fetch.bind(window);
window.fetch = (input, init = {}) => {
  const answer = nativeFetch(input, init);
  const method = String(init.method || input?.method || "GET").toUpperCase();
  const fromForm = lastSubmit && Date.now() - lastSubmit.at < SAVE_WINDOW_MS ? lastSubmit : null;
  if (fromForm && ["POST", "PATCH", "PUT", "DELETE"].includes(method)) {
    answer.then((res) => res.ok && markSaved(fromForm), () => {});
  }
  return answer;
};

async function request(method, path, body) {
  let res;
  try {
    res = await fetch(apiUrl(path), {
      method,
      headers: requestHeaders(Boolean(body)),
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    return { state: "error", message: "Can't reach the server. Check that the API is running." };
  }

  let json = null;
  try {
    json = await res.json();
  } catch {
    json = null;
  }

  if (res.status === 404 && json && json.detail === "Not Found") return { state: "off" };
  if (res.status === 405) return { state: "off" };
  if (!res.ok) return { state: "error", status: res.status, message: errorText(json) };
  if (Array.isArray(json) && json.length === 0) return { state: "empty", data: json };
  return { state: "data", data: json };
}

// FastAPI errors are either {"detail": "text"} or {"detail": [{loc, msg}, ...]}.
function errorText(json) {
  if (!json || !json.detail) return "Something went wrong. Try again.";
  if (typeof json.detail === "string") return json.detail;
  return json.detail.map((d) => `${d.loc[d.loc.length - 1]}: ${d.msg}`).join(", ");
}

export const getJSON = (path) => request("GET", path);
export const postJSON = (path, body) => request("POST", path, body);
export const patchJSON = (path, body) => request("PATCH", path, body);
export const deleteJSON = (path) => request("DELETE", path);

// Amounts arrive as strings ("999.00"), as the README says. Format them for people.
// One formatter per currency, reused (building one is slow and money() runs per row).
const formats = new Map();
const currencyFormat = (currency) => {
  if (!formats.has(currency)) {
    let format;
    try {
      format = new Intl.NumberFormat("es-ES", { style: "currency", currency });
    } catch {
      // Not a currency code (e.g. "!!!" saved through the API): show euros instead of breaking the page.
      format = currencyFormat("EUR");
    }
    formats.set(currency, format);
  }
  return formats.get(currency);
};

export function money(amount, currency = "EUR") {
  const n = Number(amount);
  if (Number.isNaN(n)) return "";
  return currencyFormat(currency).format(n);
}

// Big hero numbers: euros large, cents smaller, like the Revolut balance.
export function bigMoney(amount, currency = "EUR") {
  const parts = currencyFormat(currency).formatToParts(Number(amount));
  let html = "";
  let inCents = false;
  for (const p of parts) {
    if (p.type === "decimal") inCents = true;
    const text = escapeHTML(p.value);
    html += inCents && p.type !== "currency" && p.type !== "literal" ? `<small>${text}</small>` : text;
  }
  return html;
}

export function escapeHTML(text) {
  return String(text ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}
