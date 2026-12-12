// Account: sign-up, login and the signed-in user's account. Owner: Blas G. (users).
// Uses the users API: POST /api/users, POST /api/users/login, GET / PATCH / DELETE /api/users/{id}.
// After sign-up or login it calls setUser(user) from shell.js, so every page knows the user_id.

import { escapeHTML, getJSON, setToken } from "../api.js";
import { OWNERS, currentUser, flash, initials, mountShell, pageHead, setTheme, setUser, storedTheme } from "../shell.js";
import { send } from "../slots/alert-button.js";

const main = mountShell("account");
document.title = "Account · Shopping Detective";
const user = currentUser();
const MIN_PASSWORD = 8;

// After signing in, go back to the page that sent the visitor here (?next=/product/3), else home.
// Only paths of this site: "/x" yes, "//other.site" or "https://..." no.
function nextPage() {
  // Parse it like the browser does, so "/\evil.com" (read as "//evil.com") is caught too.
  try {
    const url = new URL(new URLSearchParams(location.search).get("next") || "/", location.origin);
    // "/.//other.site" stays on this origin but leaves the path "//other.site": refuse it too.
    if (url.origin === location.origin && !url.pathname.startsWith("//")) return url.pathname + url.search;
  } catch {
    // not a valid address: go home
  }
  return "/";
}

// ---------- form pieces ----------

const field = ({ id, label, type = "text", value = "", autocomplete = "", show = false, hint = "" }) => `
  <div class="pg-field">
    <label for="${id}">${escapeHTML(label)}</label>
    <div class="pg-input"><input id="${id}" name="${id}" type="${type}" value="${escapeHTML(value)}"
      autocomplete="${autocomplete}" aria-describedby="${id}-err"${type === "email" ? ' inputmode="email" spellcheck="false"' : ""}>
      ${show ? `<button type="button" data-show="${id}" aria-label="Show password">Show</button>` : ""}</div>
    ${hint}
    <p class="pg-err" id="${id}-err" role="alert"></p>
  </div>`;

// A bar that fills up to the minimum password length.
const meter = (id) => `<div class="pg-meter" id="${id}-meter" aria-hidden="true"><i></i></div>
  <p class="pg-msg">At least ${MIN_PASSWORD} characters.</p>`;

function wireForm(form) {
  // Show / hide password buttons.
  form.querySelectorAll("[data-show]").forEach((btn) =>
    btn.addEventListener("click", () => {
      const input = form.querySelector(`#${btn.dataset.show}`);
      const hidden = input.type === "password";
      input.type = hidden ? "text" : "password";
      btn.textContent = hidden ? "Hide" : "Show";
      btn.setAttribute("aria-label", hidden ? "Hide password" : "Show password");
    }),
  );
  // Password meters.
  form.querySelectorAll(".pg-meter").forEach((bar) => {
    const input = form.querySelector(`#${bar.id.replace(/-meter$/, "")}`);
    input.addEventListener("input", () => {
      const share = Math.min(input.value.length / MIN_PASSWORD, 1);
      bar.querySelector("i").style.transform = `scaleX(${share})`;
      bar.classList.toggle("ok", share === 1);
    });
  });
  // Typing clears that field's error.
  form.querySelectorAll("input").forEach((input) => input.addEventListener("input", () => setError(form, input.id, "")));
}

function setError(form, id, text) {
  const input = form.querySelector(`#${id}`);
  form.querySelector(`#${id}-err`).textContent = text;
  input.closest(".pg-input").classList.toggle("invalid", Boolean(text));
  input.setAttribute("aria-invalid", text ? "true" : "false");
  return Boolean(text);
}

function setMessage(form, text, tone = "") {
  const msg = form.querySelector(".form-msg");
  msg.className = `form-msg ${tone}`;
  msg.textContent = text;
}

const value = (form, id) => form.querySelector(`#${id}`).value;
const looksLikeEmail = (text) => /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(text.trim());

// Checks the fields; true if any is wrong (and shows why next to it).
function invalid(form, checks) {
  let bad = false;
  for (const [id, test, text] of checks) bad = setError(form, id, test(value(form, id)) ? "" : text) || bad;
  if (bad) form.querySelector('[aria-invalid="true"]')?.focus();
  return bad;
}

const NAME_OK = (v) => v.trim().length > 0 && v.trim().length <= 100;
const PASSWORD_OK = (v) => v.length >= MIN_PASSWORD && v.length <= 128;

// ---------- signed out: log in / sign up ----------

function signedOut() {
  const params = new URLSearchParams(location.search);
  let mode = params.get("mode") === "login" || params.has("next") ? "login" : "signup";

  main.innerHTML = `${pageHead({
    title: "Account",
    owner: OWNERS.blas,
    module: "users",
    lede: "Sign up or log in to keep alerts, lists and purchases.",
  })}
    <div class="pg-account">
      <section class="card fade-in" aria-label="Sign up or log in">
        <div class="pg-seg" role="group" aria-label="Choose" style="margin-bottom:16px">
          <button type="button" data-mode="signup">Sign up</button>
          <button type="button" data-mode="login">Log in</button>
        </div>
        <div id="acct-form"></div>
      </section>
    </div>`;

  const box = main.querySelector("#acct-form");
  const show = (next) => {
    mode = next;
    main.querySelectorAll("[data-mode]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.mode === mode)));
    box.innerHTML = mode === "signup" ? signUpForm() : logInForm();
    const form = box.querySelector("form");
    wireForm(form);
    form.addEventListener("submit", mode === "signup" ? signUp : logIn);
    box.querySelector("[data-switch]")?.addEventListener("click", () => show(mode === "signup" ? "login" : "signup"));
  };
  main.querySelectorAll("[data-mode]").forEach((b) => b.addEventListener("click", () => show(b.dataset.mode)));
  show(mode);
}

const signUpForm = () => `
  <form class="form" novalidate>
    ${field({ id: "name", label: "Name", autocomplete: "name" })}
    ${field({ id: "email", label: "Email", type: "email", autocomplete: "email" })}
    ${field({ id: "password", label: "Password", type: "password", autocomplete: "new-password", show: true, hint: meter("password") })}
    <button class="btn primary pg-submit" type="submit">Create account</button>
    <p class="form-msg" aria-live="polite"></p>
  </form>`;

const logInForm = () => `
  <form class="form" novalidate>
    ${field({ id: "email", label: "Email", type: "email", autocomplete: "email" })}
    ${field({ id: "password", label: "Password", type: "password", autocomplete: "current-password", show: true })}
    <button class="btn primary pg-submit" type="submit">Log in</button>
    <p class="form-msg" aria-live="polite"></p>
    <p class="pg-msg">No account yet? <button class="link" type="button" data-switch>Sign up</button></p>
  </form>`;

async function signUp(e) {
  e.preventDefault();
  const form = e.currentTarget;
  const bad = invalid(form, [
    ["name", NAME_OK, "Enter your name."],
    ["email", looksLikeEmail, "Enter an email like ana@example.com."],
    ["password", PASSWORD_OK, `Use at least ${MIN_PASSWORD} characters.`],
  ]);
  if (bad) return;
  await submit(form, "/api/users", {
    name: value(form, "name").trim(),
    email: value(form, "email").trim(),
    password: value(form, "password"),
  }, "Account created");
}

async function logIn(e) {
  e.preventDefault();
  const form = e.currentTarget;
  const bad = invalid(form, [
    ["email", looksLikeEmail, "Enter your email."],
    ["password", (v) => v.length > 0, "Enter your password."],
  ]);
  if (bad) return;
  await submit(form, "/api/users/login", { email: value(form, "email").trim(), password: value(form, "password") }, "Welcome back");
}

async function submit(form, path, body, welcome) {
  const button = form.querySelector(".pg-submit");
  button.disabled = true;
  setMessage(form, "");
  const r = await send("POST", path, body);
  button.disabled = false;
  if (!r.ok) {
    if (r.status === 409) setError(form, "email", "There is already an account with this email. Log in instead.");
    else setMessage(form, r.message, "err");
    return;
  }
  setToken(r.data.token);
  setUser(r.data);
  flash(`${welcome}, ${r.data.name}`); // shown on the next page
  location.assign(nextPage());
}

// ---------- signed in: the account ----------

async function signedIn() {
  main.innerHTML = `${pageHead({ title: "Account", owner: OWNERS.blas, module: "users" })}
    <div class="pg-account" id="acct" aria-busy="true"></div>`;

  const [me, alerts] = await Promise.all([
    getJSON(`/api/users/${user.id}`),
    getJSON(`/api/users/alerts?user_id=${user.id}`),
  ]);
  const box = main.querySelector("#acct");
  box.removeAttribute("aria-busy");
  if (me.state !== "data") {
    // shell.js signs out a user that no longer exists; here we only explain other errors.
    box.innerHTML = `<section class="card"><p class="form-msg err">${escapeHTML(me.message || "Can't load your account.")}</p></section>`;
    return;
  }
  const u = me.data;
  const count = alerts.state === "data" ? alerts.data.length : 0;
  const since = new Date(u.created_at).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });
  const theme = storedTheme();

  box.innerHTML = `
    <section class="card fade-in" aria-label="Profile">
      <div class="pg-profile">
        <div class="pg-profile-av" aria-hidden="true">${escapeHTML(initials(u.name))}</div>
        <div><div class="t">${escapeHTML(u.name)}</div><div class="pg-meta">${escapeHTML(u.email)}</div></div>
      </div>
      <dl class="pg-kv">
        <dt>Member since</dt><dd>${escapeHTML(since)}</dd>
        <dt>Price alerts</dt><dd><a class="link" href="/alerts">${count}</a></dd>
      </dl>
      <fieldset class="pg-theme">
        <legend>Appearance</legend>
        <div class="pg-seg">
          ${[["system", "System"], ["light", "Day"], ["dark", "Night"]]
            .map(([v, label]) => `<label><input type="radio" name="theme" value="${v}" ${theme === v ? "checked" : ""}><span>${label}</span></label>`)
            .join("")}
        </div>
        <p class="pg-theme-note">Saved in this browser.</p>
      </fieldset>
      <div class="pg-out btn-row">
        <button class="btn" type="button" id="sign-out">Sign out</button>
      </div>
    </section>

    <section class="card fade-in" aria-labelledby="h-profile">
      <div class="card-head"><h2 id="h-profile">Name and email</h2></div>
      <form class="form" id="profile-form" novalidate style="padding:8px 0 14px">
        ${field({ id: "name", label: "Name", value: u.name, autocomplete: "name" })}
        ${field({ id: "email", label: "Email", type: "email", value: u.email, autocomplete: "email" })}
        <div id="email-check" hidden>${field({ id: "email-password", label: "Current password (to change the email)", type: "password", autocomplete: "current-password", show: true })}</div>
        <button class="btn primary pg-submit" type="submit">Save</button>
        <p class="form-msg" aria-live="polite"></p>
      </form>
    </section>

    <section class="card fade-in" aria-labelledby="h-password">
      <div class="card-head"><h2 id="h-password">Password</h2></div>
      <form class="form" id="password-form" novalidate style="padding:8px 0 14px">
        <input type="email" autocomplete="username" value="${escapeHTML(u.email)}" hidden>
        ${field({ id: "current", label: "Current password", type: "password", autocomplete: "current-password", show: true })}
        ${field({ id: "new-password", label: "New password", type: "password", autocomplete: "new-password", show: true, hint: meter("new-password") })}
        <button class="btn primary pg-submit" type="submit">Change password</button>
        <p class="form-msg" aria-live="polite"></p>
      </form>
    </section>

    <section class="card fade-in" aria-labelledby="h-delete">
      <div class="card-head"><h2 id="h-delete">Delete account</h2></div>
      <p class="pg-hint">Deletes your account, price alerts, purchases, budgets and lists. This cannot be undone.</p>
      <div class="pg-out btn-row"><button class="btn" type="button" id="delete">Delete my account</button>
        <p class="form-msg" id="delete-msg" aria-live="polite"></p></div>
    </section>`;

  box.querySelectorAll('input[name="theme"]').forEach((r) => r.addEventListener("change", () => setTheme(r.value)));

  box.querySelector("#sign-out").addEventListener("click", () => {
    setUser(null);
    location.assign("/");
  });

  const profile = box.querySelector("#profile-form");
  wireForm(profile);
  // The current password is only asked for when the email changes.
  const emailChanged = () => value(profile, "email").trim().toLowerCase() !== u.email;
  profile.querySelector("#email").addEventListener("input", () => {
    profile.querySelector("#email-check").hidden = !emailChanged();
  });
  profile.addEventListener("submit", async (e) => {
    e.preventDefault();
    const bad = invalid(profile, [
      ["name", NAME_OK, "Enter your name."],
      ["email", looksLikeEmail, "Enter an email like ana@example.com."],
      ...(emailChanged() ? [["email-password", (v) => v.length > 0, "Enter your current password."]] : []),
    ]);
    if (bad) return;
    const r = await send("PATCH", `/api/users/${u.id}`, {
      name: value(profile, "name").trim(),
      email: value(profile, "email").trim(),
      ...(emailChanged() ? { current_password: value(profile, "email-password") } : {}),
    });
    if (!r.ok) {
      if (r.status === 409) setError(profile, "email", "Another account already uses this email.");
      else if (r.status === 403) setError(profile, "email-password", "That is not your current password.");
      else setMessage(profile, r.message, "err");
      return;
    }
    setUser(r.data);
    flash("Saved");
    location.reload(); // the name also shows in the menu
  });

  const password = box.querySelector("#password-form");
  wireForm(password);
  password.addEventListener("submit", async (e) => {
    e.preventDefault();
    const bad = invalid(password, [
      ["current", (v) => v.length > 0, "Enter your current password."],
      ["new-password", PASSWORD_OK, `Use at least ${MIN_PASSWORD} characters.`],
    ]);
    if (bad) return;
    const r = await send("PATCH", `/api/users/${u.id}`, {
      password: value(password, "new-password"),
      current_password: value(password, "current"),
    });
    if (!r.ok) {
      if (r.status === 403) setError(password, "current", "That is not your current password.");
      else setMessage(password, r.message, "err");
      return;
    }
    password.reset();
    password.querySelectorAll(".pg-meter").forEach((m) => {
      m.classList.remove("ok");
      m.querySelector("i").style.transform = "scaleX(0)";
    });
    setMessage(password, "Password changed.", "ok");
  });

  // Deleting asks twice: the first click only changes the button.
  const del = box.querySelector("#delete");
  del.addEventListener("click", async () => {
    if (!del.dataset.sure) {
      del.dataset.sure = "1";
      del.textContent = "Click again to delete for good";
      return;
    }
    const r = await send("DELETE", `/api/users/${u.id}`);
    if (!r.ok) {
      const msg = box.querySelector("#delete-msg");
      msg.className = "form-msg err";
      msg.textContent = r.message;
      return;
    }
    setUser(null);
    location.assign("/");
  });
}

if (user) signedIn();
else signedOut();
