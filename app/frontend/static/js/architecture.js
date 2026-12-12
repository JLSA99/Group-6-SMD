// Architecture map: its own page (/architecture) and the "?" dialog in the top bar.
// It draws the planned architecture from the README and checks every link live:
// each module's endpoints are probed, so the map shows what is connected today and
// what is still missing. Selecting a part explains where its data comes from, below the map.

import { apiUrl, escapeHTML, getJSON, requestHeaders } from "./api.js";
import { currentUser, icon, svg } from "./shell.js";

// ---------- what the README plans ----------
// status: "live" (probes decide), or a fixed status for parts without an endpoint.
// probe = what the check asks: a GET of that URL, or "SPEC <METHOD> <path>", which looks the
// route up in the API's own description (/openapi.json). That checks POST routes, and the
// personal routes of a signed-out visitor, without sending a request that must fail.
const spec = (method, path) => `SPEC ${method} ${path}`;
const P = (method, path, label, probe = method === "GET" ? path : spec(method, path)) => ({ method, path, label, probe });

// User-scoped endpoints, shared by the checks and the links.
function scopedEndpoints() {
  const uid = currentUser()?.id;
  const now = new Date();
  const month = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
  const mine = (path, query) => (uid ? `${path}?user_id=${uid}${query}` : spec("GET", path));
  return {
    summary: mine("/api/purchases/summary", `&month=${month}`),
    triggered: mine("/api/users/alerts/triggered", ""),
    alerts: mine("/api/users/alerts", ""),
    lists: mine("/api/baskets", ""),
    purchases: mine("/api/purchases", ""),
  };
}

function parts(E) {
  return {
    user: {
      label: "User", sub: "Browser", kind: "actor",
      from: "Searches, sets price alerts, signs up.",
      behind: "Signs up and logs in; the login token (valid 7 days) stays in this browser and goes with every request.",
    },
    frontend: {
      label: "Frontend", sub: "Web pages", kind: "frontend", owner: "Emile H.", issue: 14, checksTitle: "Blocks",
      from: "Reads every module through /api/... and never touches the database.",
      behind: "app/frontend: one HTML template, one script per page, no build step.",
      checks: [
        P("GET", "/api/purchases/summary", "Home: saved this month", E.summary),
        P("GET", "/api/users/alerts/triggered", "Home: alerts today", E.triggered),
        P("GET", "/api/baskets/{list_id}/cheapest", "Home: cheapest basket per list", spec("GET", "/api/baskets/{list_id}/cheapest")),
        P("GET", "/api/users/alerts", "Home: followed prices", E.alerts),
        P("GET", "/api/products", "Search: catalogue"),
        P("GET", "/api/prices/offers", "Product: prices and history"),
        P("GET", "/api/stores", "Stores page"),
        P("GET", "/api/baskets", "Lists page", E.lists),
        P("GET", "/api/purchases", "Purchases page", E.purchases),
      ],
    },
    api: {
      label: "FastAPI", sub: "/api/<module>", kind: "frame", countAs: "status",
      from: "One application with a router per module. Modules talk only through each other's API.",
      behind: "app/main.py includes each module's router and serves the frontend.",
      checks: [P("GET", "/health", "Health check")],
    },
    users: {
      label: "users", sub: "User · PriceAlert", kind: "module", owner: "Blas G.",
      from: "The sign-up form and the alerts set on product pages.",
      behind: "Tables users and price_alerts. Every personal record links to a user_id.",
      checks: [
        P("GET", "/api/users", "Users"),
        P("GET", "/api/users/alerts", "Price alerts", E.alerts),
        P("GET", "/api/users/alerts/triggered", "Triggered alerts", E.triggered),
        P("POST", "/api/users/login", "Log in"),
      ],
    },
    products: {
      label: "products", sub: "Product", kind: "module", owner: "Jose Luis S.",
      from: "Products are added through the API; a store's own title is matched to one product by EAN or name.",
      behind: "Table products (name, brand, category, EAN, image).",
      checks: [
        P("GET", "/api/products", "Catalogue"),
        P("GET", "/api/products/search", "Ranked search", "/api/products/search?q=apple"),
        P("POST", "/api/products/match", "Match a store title"),
      ],
    },
    prices: {
      label: "prices", sub: "PriceOffer · hub", kind: "module", hub: true, tagline: "Every price ever seen", owner: "Emile H.", issue: 13,
      from: "Every reading of a price in a store is a new row, so history builds up. Offers come from the stores module's sample connector or POST /api/prices/offers (signed in).",
      behind: "Table price_offers (product, store, price, URL, observed at). Most modules ask prices for numbers.",
      checks: [
        P("GET", "/api/prices/offers", "Offers and history"),
        P("GET", "/api/prices/offers/lowest", "Lowest price now", "/api/prices/offers/lowest?product_id=1"),
        P("GET", "/api/prices/offers/stats", "30-day stats, best-price average, % change", "/api/prices/offers/stats?product_id=1"),
      ],
    },
    stores: {
      label: "stores", sub: "Store", kind: "module", owner: "Sara F.",
      from: "Stores with their shipping rules. A sample connector loads real prices copied once from Spanish stores.",
      behind: "Table stores (name, website, country, shipping cost, free-shipping threshold).",
      checks: [
        P("GET", "/api/stores", "Stores"),
        P("GET", "/api/stores/competitiveness", "Share of best prices"),
        P("POST", "/api/stores/basket-cost", "Basket cost per store"),
        P("POST", "/api/stores/{store_id}/fetch-prices", "Load sample prices"),
      ],
    },
    baskets: {
      label: "baskets", sub: "ShoppingList", kind: "module", owner: "Susana P.",
      from: "Lists the user makes; the cheapest basket (one store or split) uses prices and each store's shipping.",
      behind: "Tables shopping_lists and shopping_list_items.",
      checks: [
        P("GET", "/api/baskets", "Shopping lists", E.lists),
        P("GET", "/api/baskets/{list_id}/cheapest", "Cheapest basket", spec("GET", "/api/baskets/{list_id}/cheapest")),
      ],
    },
    purchases: {
      label: "purchases", sub: "Purchase · Budget", kind: "module", owner: "Tomas M.",
      from: "Purchases the user records; average market price from prices.",
      behind: "Tables purchases and budgets.",
      checks: [
        P("GET", "/api/purchases", "Purchases", E.purchases),
        P("GET", "/api/purchases/summary", "Savings and budget", E.summary),
      ],
    },
    db: {
      label: "Database", sub: "Azure SQL · PostgreSQL", kind: "infra", countAs: "status", owner: "Sara F. (setup) · Blas G. (Docker)",
      from: "Written only by the API, each module in its own tables.",
      behind: "Azure SQL Database in the cloud, PostgreSQL 16 in Docker Compose, SQLite when run without Docker.",
      checks: [P("GET", "/api/products", "API reads the database")],
    },
    stores_ext: {
      label: "Online stores", sub: "Amazon, MediaMarkt…", kind: "external", status: "planned", statusText: "Sample data", owner: "Sara F.",
      from: "Where every price really comes from.",
      behind: "On purpose, the app does not scrape them: the connector reads a sample file of their prices, copied once (app/stores/sample_prices.json).",
    },
    azure: {
      label: "Azure", sub: "Hosting", kind: "infra", status: "connected", owner: "Jose Luis S.",
      from: "Hosts the API and the web pages as two Container Apps, and the Azure SQL database.",
      behind: "Images come from Azure Container Registry; every merge to main is deployed by GitHub Actions.",
    },
    ci: {
      label: "CI", sub: "GitHub Actions", kind: "infra", status: "connected", owner: "Tomas M.",
      from: "Runs Ruff and the tests on every pull request and push.",
      behind: ".github/workflows/ci.yml: checks, then on main builds both images and deploys them to Azure.",
    },
  };
}

// Links between parts. probe = the endpoint that proves the link works (a path or a scopedEndpoints key).
const LINKS = [
  { from: "user", to: "frontend", label: "uses", always: true },
  { from: "frontend", to: "api", label: "HTTP", probe: "/health" },
  { from: "products", to: "prices", label: "normalized products", probe: "/api/products" },
  { from: "users", to: "prices", label: "best price", probe: "triggered" },
  { from: "baskets", to: "prices", label: "prices", probe: spec("GET", "/api/baskets/{list_id}/cheapest") },
  { from: "purchases", to: "prices", label: "average market price", probe: "summary" },
  { from: "stores", to: "prices", label: "new offers", probe: spec("POST", "/api/stores/{store_id}/fetch-prices") },
  { from: "baskets", to: "stores", label: "shipping", probe: "/api/stores" },
  { from: "stores", to: "stores_ext", label: "sample file", planned: true },
  { from: "users", to: "baskets", label: "user_id", probe: "lists", hidden: true },
  { from: "users", to: "purchases", label: "user_id", probe: "purchases", hidden: true },
  { from: "api", to: "db", label: "SQL", probe: "/api/products" },
  { from: "azure", to: "api", label: "hosts", always: true },
  { from: "ci", to: "api", label: "tests every PR", always: true },
];

// ---------- icons (Lucide, ISC licence), one neutral style ----------
const ICON = {
  user: '<circle cx="12" cy="8" r="5"/><path d="M20 21a8 8 0 0 0-16 0"/>',
  frontend: '<rect width="20" height="14" x="2" y="3" rx="2"/><path d="M8 21h8M12 17v4"/>',
  api: '<rect width="20" height="8" x="2" y="2" rx="2"/><rect width="20" height="8" x="2" y="14" rx="2"/><path d="M6 6h.01M6 18h.01"/>',
  users: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/>',
  products: '<path d="m7.5 4.27 9 5.15"/><path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z"/><path d="m3.3 7 8.7 5 8.7-5M12 22V12"/>',
  prices: '<path d="M22 7 13.5 15.5 8.5 10.5 2 17"/><path d="M16 7h6v6"/>',
  stores: '<path d="m2 7 4.41-4.41A2 2 0 0 1 7.83 2h8.34a2 2 0 0 1 1.42.59L22 7"/><path d="M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8"/><path d="M15 22v-4a2 2 0 0 0-2-2h-2a2 2 0 0 0-2 2v4M2 7h20"/><path d="M22 7v3a2 2 0 0 1-2 2 2.7 2.7 0 0 1-1.59-.63.7.7 0 0 0-.82 0A2.7 2.7 0 0 1 16 12a2.7 2.7 0 0 1-1.59-.63.7.7 0 0 0-.82 0A2.7 2.7 0 0 1 12 12a2.7 2.7 0 0 1-1.59-.63.7.7 0 0 0-.82 0A2.7 2.7 0 0 1 8 12a2.7 2.7 0 0 1-1.59-.63.7.7 0 0 0-.82 0A2.7 2.7 0 0 1 4 12a2 2 0 0 1-2-2V7"/>',
  baskets: '<circle cx="8" cy="21" r="1"/><circle cx="19" cy="21" r="1"/><path d="M2.05 2.05h2l2.66 12.42a2 2 0 0 0 2 1.58h9.78a2 2 0 0 0 1.95-1.57l1.65-7.43H5.12"/>',
  purchases: '<path d="M4 2v20l2-1 2 1 2-1 2 1 2-1 2 1 2-1 2 1V2l-2 1-2-1-2 1-2-1-2 1-2-1-2 1Z"/><path d="M16 8h-6a2 2 0 1 0 0 4h4a2 2 0 1 1 0 4H8M12 17.5v-11"/>',
  db: '<ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14a9 3 0 0 0 18 0V5"/><path d="M3 12a9 3 0 0 0 18 0"/>',
  stores_ext: '<circle cx="12" cy="12" r="10"/><path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20M2 12h20"/>',
  azure: '<path d="M17.5 19H9a7 7 0 1 1 6.71-9h1.79a4.5 4.5 0 1 1 0 9Z"/>',
  ci: '<circle cx="18" cy="18" r="3"/><circle cx="6" cy="6" r="3"/><path d="M13 6h3a2 2 0 0 1 2 2v7M6 9v12"/>',
};
const iconSVG = (pid, size = 20) => svg(ICON[pid], `width="${size}" height="${size}"`);

// Rounded corners between straight segments.
function pathOf(pts, rad = 14) {
  let d = `M${pts[0][0]},${pts[0][1]}`;
  for (let i = 1; i < pts.length; i++) {
    const [x, y] = pts[i];
    if (i === pts.length - 1) {
      d += ` L${x},${y}`;
      break;
    }
    const [px, py] = pts[i - 1], [nx, ny] = pts[i + 1];
    const r1 = Math.min(rad, Math.hypot(x - px, y - py) / 2), r2 = Math.min(rad, Math.hypot(nx - x, ny - y) / 2);
    const a = [x - (Math.sign(x - px) * r1), y - (Math.sign(y - py) * r1)];
    const b = [x + (Math.sign(nx - x) * r2), y + (Math.sign(ny - y) * r2)];
    d += ` L${a[0]},${a[1]} Q${x},${y} ${b[0]},${b[1]}`;
  }
  return d;
}

// ---------- layouts: the hub (prices) in the middle of FastAPI, modules around it ----------
// at: centre x, centre y. A line is a curve (C) or a polyline with rounded corners (S);
// tail = the last direction, where the chevron goes.
const C = (p0, c1, c2, p1) => ({ d: `M${p0} C${c1} ${c2} ${p1}`, tail: [c2, p1] });
const S = (...pts) => ({ d: pathOf(pts), tail: pts.slice(-2) });

const WIDE = (() => {
  const W = 220, H = 72, HW = 300, HH = 128;
  const at = {
    user: [190, 60], frontend: [540, 60],
    products: [190, 255], users: [190, 385], purchases: [190, 515],
    prices: [540, 385],
    stores: [890, 315], baskets: [890, 455],
    stores_ext: [1180, 315],
    azure: [190, 700], db: [540, 700], ci: [890, 700],
  };
  const frame = { x: 40, y: 150, w: 1000, h: 470 };
  const pl = 540 - HW / 2, pr = 540 + HW / 2, fb = frame.y + frame.h;
  return {
    W, H, HW, HH, frame, at, w: 1290, h: 740, ring: { cx: 540, cy: 385, rx: 250, ry: 180 }, compact: false,
    node: { tile: 40, pad: 14, rx: 16, tileRx: 11, dt: 3, ds: 15 },
    hubNode: { tile: 52, pad: 20, rx: 22, tileRx: 14, dt: 4, ds: 20 },
    lines: {
      "user>frontend": S([300, 60], [430, 60]),
      "frontend>api": S([540, 96], [540, frame.y]),
      "products>prices": C([300, 255], [355, 255], [345, 350], [pl, 350]),
      "users>prices": S([300, 385], [pl, 385]),
      "purchases>prices": C([300, 515], [355, 515], [345, 420], [pl, 420]),
      "stores>prices": C([780, 315], [735, 315], [735, 365], [pr, 365]),
      "baskets>prices": C([780, 455], [735, 455], [735, 405], [pr, 405]),
      "baskets>stores": S([890, 419], [890, 351]),
      "stores>stores_ext": S([1000, 315], [1070, 315]),
      "api>db": S([540, fb], [540, 664]),
      "azure>api": S([190, 664], [190, fb]),
      "ci>api": S([890, 664], [890, fb]),
    },
  };
})();

const TALL = (() => {
  const W = 176, H = 64, HW = 300, HH = 96;
  const at = {
    user: [110, 40], frontend: [310, 40],
    products: [110, 170], stores: [310, 170],
    prices: [210, 300],
    users: [110, 430], baskets: [310, 430],
    purchases: [110, 520],
    db: [110, 640], stores_ext: [310, 640],
    azure: [110, 730], ci: [310, 730],
  };
  const frame = { x: 6, y: 96, w: 408, h: 476 };
  const fb = frame.y + frame.h, pt = 300 - HH / 2, pb = 300 + HH / 2;
  return {
    W, H, HW, HH, frame, at, w: 420, h: 770, ring: null, compact: true,
    node: { tile: 36, pad: 14, rx: 16, tileRx: 11, dt: 3, ds: 15 },
    hubNode: { tile: 44, pad: 20, rx: 22, tileRx: 14, dt: 4, ds: 20 },
    lines: {
      "user>frontend": S([198, 40], [222, 40]),
      "frontend>api": S([310, 72], [310, frame.y]),
      "products>prices": S([110, 202], [110, pt]),
      "stores>prices": S([310, 202], [310, pt]),
      "users>prices": S([110, 398], [110, pb]),
      "baskets>prices": S([310, 398], [310, pb]),
      "purchases>prices": S([198, 520], [210, 520], [210, pb]),
      "baskets>stores": S([398, 430], [406, 430], [406, 170], [398, 170]),
      "api>db": S([110, fb], [110, 608]),
      "azure>api": S([198, 730], [204, 730], [204, fb]),
      "ci>api": S([222, 730], [216, 730], [216, fb]),
    },
  };
})();

function rectOf(L, id, hub) {
  if (id === "api") return { ...L.frame };
  const [cx, cy] = L.at[id];
  const [w, h] = hub ? [L.HW, L.HH] : [L.W, L.H];
  return { x: cx - w / 2, y: cy - h / 2, w, h };
}

// ---------- live checks ----------
// A route exists unless FastAPI answers its own 404 {"detail": "Not Found"}.
// The probe sends the login token like every other call (requestHeaders), so a signed-in
// visitor sees their personal routes answer normally.
async function probe(path, routes) {
  if (path.startsWith("SPEC ")) {
    const [, method, route] = path.split(" ");
    if (!routes) return "error";
    return routes[route]?.[method.toLowerCase()] ? "connected" : "missing";
  }
  let res;
  try {
    // A check that hangs (API still starting) ends as "error" after 30 s instead of waiting forever.
    res = await fetch(apiUrl(path), { headers: requestHeaders(false), signal: AbortSignal.timeout(30000) });
  } catch {
    return "error";
  }
  if (res.status === 404) {
    // FastAPI's own 404 means the route is missing; another JSON 404 ("User not found") is a
    // real answer. A 404 without a JSON detail is not our API at all (for example the web
    // container's nginx when API_BASE is wrong), so it is an error, never "connected".
    const body = await res.json().catch(() => null);
    if (typeof body?.detail !== "string") return "error";
    return body.detail === "Not Found" ? "missing" : "connected";
  }
  // 405: the route exists for another method (e.g. POST /api/users/login). 422: a parameter is missing.
  // 401 / 403: the route exists and is protected by the login token (signed out, or another user's data).
  if (res.ok || [401, 403, 405, 422].includes(res.status)) return "connected";
  return "error";
}

const STATUS_TEXT = { connected: "Live", partial: "Basics live", missing: "Missing", planned: "Planned", error: "Error", checking: "Checking" };
const DRAWN = LINKS.filter((l) => !l.hidden);
let mounts = 0;

// Live check results are shared by the page and the dialog for 30 s; a check in flight is shared too.
let cache = null;
function runChecks(partsMap, E, force) {
  if (cache && !force && (!cache.at || Date.now() - cache.at < 30000)) return cache.ready;
  const paths = new Set();
  for (const p of Object.values(partsMap)) (p.checks || []).forEach((c) => paths.add(c.probe));
  for (const l of LINKS) if (l.probe) paths.add(E[l.probe] || l.probe);
  const results = new Map();
  const entry = { at: 0 };
  // The API's own list of routes, read once for the "SPEC" checks.
  const routes = getJSON("/openapi.json").then((r) => (r.state === "data" ? r.data.paths : null));
  entry.ready = Promise.all([
    getJSON("/api/stores"),
    ...[...paths].map(async (p) => results.set(p, await probe(p, await routes))),
  ]).then(([stores]) => {
    entry.at = Date.now();
    return { results, stores: stores.state === "data" ? stores.data : [] };
  });
  cache = entry;
  return entry.ready;
}

const mounted = new WeakMap(); // root -> AbortController for its current map's global listeners

// Draws the map into root (a page section or the dialog body).
export function mountArchitecture(root) {
  mounted.get(root)?.abort();
  const ac = new AbortController();
  mounted.set(root, ac);
  const E = scopedEndpoints();
  const id = `arch${++mounts}`;
  const S = { parts: parts(E), results: null, selected: null, layout: null, intro: true };
  const mq = matchMedia("(max-width: 768px)");
  const linkProbe = (l) => E[l.probe] || l.probe;

  root.innerHTML = `
    <div class="arch-bar">
      <p class="arch-sum" aria-live="polite">Checking every link…</p>
      <div class="arch-legend" aria-hidden="true">
        <span><i class="lg connected"></i>Live</span><span><i class="lg missing"></i>Missing</span><span><i class="lg planned"></i>Planned</span>
      </div>
      <button class="btn arch-refresh pressable" type="button">${icon("refresh")}Check again</button>
    </div>
    <div class="arch-canvas"><div class="arch-map"><div class="arch-loading" aria-busy="true"></div></div></div>
    <section class="arch-detail" aria-live="polite"></section>`;
  const $ = (sel) => root.querySelector(sel);
  const map = $(".arch-map"), box = $(".arch-detail");

  const status = (pid) => {
    const p = S.parts[pid];
    if (p.status) return p.status;
    if (!p.checks) return "connected";
    if (!S.results) return "checking";
    const rs = p.checks.map((c) => S.results.get(c.probe));
    if (rs.every((r) => r === "connected")) return p.missing?.length ? "partial" : "connected";
    if (rs.every((r) => r === "missing")) return "missing";
    if (rs.includes("error")) return "error";
    return "partial";
  };
  const linkStatus = (l) => {
    if (l.always) return "connected";
    if (l.planned) return "planned";
    if (l.missing) return "missing";
    if (!S.results) return "checking";
    return S.results.get(linkProbe(l)) === "connected" ? "connected" : "missing";
  };

  // "2 / 4" endpoints for modules, a word for parts without endpoints of their own.
  function countText(pid, st) {
    const p = S.parts[pid];
    if (st === "checking") return { text: "", cls: "" };
    if (!p.checks && st !== "connected") return { text: "", cls: st, sub: p.statusText || (st === "missing" ? "Not connected" : STATUS_TEXT[st]) };
    if (!p.checks || p.countAs === "status") return { text: STATUS_TEXT[st], cls: st };
    const ok = p.checks.filter((c) => S.results.get(c.probe) === "connected").length;
    const n = `${ok} of ${p.checks.length} endpoints work`;
    return { text: `${ok} / ${p.checks.length}${p.hub ? " live" : ""}`, cls: ok === 0 ? "missing" : ok === p.checks.length ? "connected" : "", n };
  }

  // The line under a card's name: the hub's tagline, a status word, the count (phones) or the owner.
  function subText(p, cnt, L) {
    if (p.hub) return p.tagline;
    if (cnt.sub) return cnt.sub;
    if (L.compact) return cnt.n ? `${cnt.text} working` : cnt.text || p.sub;
    return p.kind === "module" ? p.owner : p.sub;
  }

  async function refresh(force = false) {
    const btn = $(".arch-refresh");
    btn.disabled = true;
    btn.classList.add("spin");
    const c = await runChecks(S.parts, E, force);
    S.results = c.results;
    if (c.stores.length) S.parts.stores_ext.sub = c.stores.map((s) => s.name).join(", ");
    btn.disabled = false;
    btn.classList.remove("spin");
    draw();
  }

  // Chevron at the end of the last segment, drawn as its own path (no SVG markers).
  const chevron = ([[px, py], [x, y]]) => {
    const len = Math.hypot(x - px, y - py) || 1, ux = (x - px) / len, uy = (y - py) / len, k = 7;
    const bx = x - ux * k, by = y - uy * k;
    return `M${bx - uy * k * 0.75},${by + ux * k * 0.75} L${x},${y} L${bx + uy * k * 0.75},${by - ux * k * 0.75}`;
  };

  // Builds the SVG for the current layout and results; selection is applied afterwards by class.
  function draw() {
    const L = mq.matches ? TALL : WIDE;
    if (S.layout !== L) S.intro = true;
    S.layout = L;

    const links = DRAWN.map((l, i) => {
      const line = L.lines[`${l.from}>${l.to}`];
      if (!line) return "";
      const st = linkStatus(l);
      const live = st === "connected";
      const tip = live ? "live" : st === "planned" ? "planned" : "off";
      return `<g class="ln ${st}" data-from="${l.from}" data-to="${l.to}" style="--i:${i}">
        <path class="ln-path" d="${line.d}" pathLength="100"/>
        <path class="ln-tip ${tip}" d="${chevron(line.tail)}"/>
        ${live ? `<circle class="pulse" r="3.2"><animateMotion dur="${(2.2 + (i % 4) * 0.35).toFixed(2)}s" repeatCount="indefinite" path="${line.d}"/></circle>` : ""}
      </g>`;
    }).join("");

    const nodes = Object.keys(L.at).map((pid, i) => {
      const p = S.parts[pid], r = rectOf(L, pid, p.hub), st = status(pid), k = p.hub ? L.hubNode : L.node;
      const tx0 = r.x + k.pad, ty0 = r.y + (r.h - k.tile) / 2, ic = k.tile * 0.5;
      const tx = tx0 + k.tile + 12, cy = r.y + r.h / 2;
      const cnt = countText(pid, st);
      return `<g class="nd ${st} ${p.hub ? "hub" : ""}" data-id="${pid}" role="button" tabindex="0" aria-pressed="false" aria-label="${escapeHTML(`${p.label}: ${p.sub}. ${STATUS_TEXT[st]}${cnt.n ? `, ${cnt.n}` : ""}`)}" style="--i:${i}">
        <rect class="nd-card" x="${r.x}" y="${r.y}" width="${r.w}" height="${r.h}" rx="${k.rx}" ${p.hub ? `style="fill:url(#${id}-hero)"` : ""}/>
        <rect class="nd-tile" x="${tx0}" y="${ty0}" width="${k.tile}" height="${k.tile}" rx="${k.tileRx}"/>
        ${svg(ICON[pid], `class="nd-ico" x="${tx0 + (k.tile - ic) / 2}" y="${ty0 + (k.tile - ic) / 2}" width="${ic}" height="${ic}"`)}
        <text class="nd-t" x="${tx}" y="${cy - k.dt}">${escapeHTML(p.label)}</text>
        <text class="nd-s" x="${tx}" y="${cy + k.ds}">${escapeHTML(subText(p, cnt, L))}</text>
        <text class="nd-c ${cnt.cls}" x="${r.x + r.w - k.pad}" y="${p.hub ? r.y + r.h - 18 : cy + 4}" text-anchor="end">${L.compact && !p.hub ? "" : cnt.text}</text>
      </g>`;
    }).join("");

    const f = L.frame;
    const frame = `<g class="frame" data-id="api" role="button" tabindex="0" aria-pressed="false" aria-label="FastAPI application. ${STATUS_TEXT[status("api")]}">
      <rect x="${f.x}" y="${f.y}" width="${f.w}" height="${f.h}" rx="24"/>
      <text x="${f.x + 22}" y="${f.y + 28}"><tspan class="fr-t">FastAPI</tspan><tspan class="fr-s" dx="8">/api/&lt;module&gt;</tspan></text>
    </g>`;

    const ring = L.ring ? `<ellipse class="ring" cx="${L.ring.cx}" cy="${L.ring.cy}" rx="${L.ring.rx}" ry="${L.ring.ry}"/>` : "";
    const hero = `<defs><radialGradient id="${id}-hero" cx="0.85" cy="0" r="1.3"><stop offset="0" class="hero-1"/><stop offset="0.45" class="hero-2"/><stop offset="1" class="hero-3"/></radialGradient></defs>`;
    map.innerHTML = `<svg viewBox="0 0 ${L.w} ${L.h}" class="${S.intro ? "intro" : ""} ${L.compact ? "tall" : ""}" role="group" aria-label="Architecture map">${hero}
      ${frame}${ring}<g class="links">${links}</g>${nodes}</svg>`;
    S.intro = false;

    fitText(map);
    requestAnimationFrame(() => fitText(map)); // again once the dialog has its size
    applySelection();
    summary();
    detail();
  }

  // Marks the selected part, its links and neighbours; everything else dims.
  function applySelection() {
    const sel = S.selected;
    const rel = (from, to) => from === sel || to === sel;
    const near = new Set(sel ? [sel, ...LINKS.filter((l) => rel(l.from, l.to)).flatMap((l) => [l.from, l.to])] : []);
    map.querySelectorAll("[data-id]").forEach((g) => {
      g.classList.toggle("sel", g.dataset.id === sel);
      g.classList.toggle("dim", Boolean(sel) && !near.has(g.dataset.id));
      g.setAttribute("aria-pressed", g.dataset.id === sel);
    });
    map.querySelectorAll(".ln").forEach((g) => {
      const on = Boolean(sel) && rel(g.dataset.from, g.dataset.to);
      g.classList.toggle("on", on);
      g.classList.toggle("dim", Boolean(sel) && !on);
    });
  }

  function select(pid) {
    S.selected = S.selected === pid ? null : pid;
    applySelection();
    detail();
    if (S.selected) {
      map.querySelector(`[data-id="${S.selected}"]`)?.focus({ preventScroll: true });
      const r = box.getBoundingClientRect();
      if (r.top > innerHeight - 160) box.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" });
    }
  }

  function summary() {
    const sts = DRAWN.map(linkStatus);
    const n = (x) => sts.filter((s) => s === x).length;
    $(".arch-sum").innerHTML = sts.includes("checking")
      ? "Checking every link…"
      : `<b>${n("connected")} of ${DRAWN.length}</b> links live · ${n("missing")} missing · ${n("planned")} planned`;
  }

  const chipHTML = (pid, size = 40) => `<span class="tile-ico" style="--s:${size}px">${iconSVG(pid, Math.round(size * 0.5))}</span>`;
  const pill = (st) => `<span class="st-pill ${st}"><i class="lg ${st}"></i>${STATUS_TEXT[st]}</span>`;

  function detail() {
    const pid = S.selected;
    if (!pid) {
      const open = Object.keys(S.parts).filter((k) => ["missing", "partial", "planned"].includes(status(k)));
      box.innerHTML = `
        <div class="ad-head"><div><h3>Select a part</h3><p class="ad-sub">Where its data comes from and what is behind it.</p></div></div>
        <div class="ad-k">Not live yet</div>
        <div class="ad-grid">${open
          .map((k) => `<button type="button" class="ad-pick pressable" data-pick="${k}">${chipHTML(k, 34)}<span><b>${escapeHTML(S.parts[k].label)}</b><small>${escapeHTML(S.parts[k].owner || "")}</small></span>${pill(status(k))}</button>`)
          .join("")}</div>`;
    } else {
      const p = S.parts[pid], st = status(pid);
      const row = (s, title, code) => `<li><i class="lg ${s}"></i><span><b>${escapeHTML(title)}</b>${code ? `<code>${escapeHTML(code)}</code>` : ""}</span><span class="ad-s ${s}">${STATUS_TEXT[s]}</span></li>`;
      const checks = (p.checks || []).map((c) => row(S.results?.get(c.probe) || "checking", c.label, `${c.method} ${c.path}`)).join("");
      const links = LINKS.filter((l) => l.from === pid || l.to === pid)
        .map((l) => row(linkStatus(l), `${l.from === pid ? "To" : "From"} ${S.parts[l.from === pid ? l.to : l.from].label}`, l.label)).join("");
      const missing = (p.missing || []).map((m) => row("missing", m)).join("");
      box.innerHTML = `
        <div class="ad-head">${chipHTML(pid, 48)}<div><h3>${escapeHTML(p.label)}</h3>
          <p class="ad-sub">${escapeHTML(p.sub)}${p.owner ? ` · ${escapeHTML(p.owner)}` : ""}${p.issue ? ` · <a class="link" href="https://github.com/JLSA99/Group-6-SMD/issues/${p.issue}" target="_blank" rel="noopener noreferrer">Issue #${p.issue}</a>` : ""}</p></div>
          ${pill(st)}<button class="icon-btn pressable ad-close" type="button" aria-label="Clear selection">${icon("close")}</button></div>
        <div class="ad-cols">
          <div><div class="ad-k">Data comes from</div><p class="ad-p">${escapeHTML(p.from)}</p><div class="ad-k">Behind it</div><p class="ad-p">${escapeHTML(p.behind)}</p></div>
          ${checks || missing ? `<div><div class="ad-k">${p.checksTitle || "Endpoints"}</div><ul class="ad-list">${checks}${missing}</ul></div>` : ""}
          ${links ? `<div><div class="ad-k">Links</div><ul class="ad-list">${links}</ul></div>` : ""}
        </div>`;
    }
    box.classList.remove("swap-in");
    void box.offsetWidth;
    box.classList.add("swap-in");
  }

  // One set of listeners per mount (the map and details are redrawn, these elements are not).
  const partOf = (e) => e.target.closest?.("[data-id]");
  map.addEventListener("click", (e) => {
    const g = partOf(e);
    if (g) select(g.dataset.id);
    else if (S.selected && e.target.closest("svg")) select(null);
  });
  map.addEventListener("keydown", (e) => {
    const g = partOf(e);
    if (g && (e.key === "Enter" || e.key === " ")) {
      e.preventDefault();
      select(g.dataset.id);
    }
  });
  let hovered = null;
  const hover = (g) => {
    if (g === hovered) return;
    const mark = (x, on) => x && map.querySelectorAll(`[data-from="${x.dataset.id}"], [data-to="${x.dataset.id}"]`).forEach((ln) => ln.classList.toggle("hov", on));
    mark(hovered, false);
    mark(g, true);
    hovered = g;
  };
  map.addEventListener("mouseover", (e) => hover(partOf(e)));
  map.addEventListener("mouseleave", () => hover(null));
  map.addEventListener("focusin", (e) => hover(partOf(e)));
  map.addEventListener("focusout", () => hover(null));
  box.addEventListener("click", (e) => {
    const pick = e.target.closest("[data-pick]");
    if (pick) select(pick.dataset.pick);
    else if (e.target.closest(".ad-close")) select(null);
  });
  $(".arch-refresh").addEventListener("click", () => refresh(true));
  mq.addEventListener("change", () => draw(), { signal: ac.signal });
  // The map shows at once with every part "Checking"; the live results fill it in. On the
  // cloud the API can take ~20 s to wake up, and an empty dialog looked broken.
  draw();
  refresh();
}

// Shorten a card's text with "…" when it would run into the count (store names vary).
// Binary search on the cut, so each text costs a few measurements instead of one per character.
function fitText(map) {
  map.querySelectorAll(".nd").forEach((g) => {
    const card = g.querySelector(".nd-card").getBBox(), c = g.querySelector(".nd-c");
    if (!card.width) return; // not laid out yet (dialog still opening): measured again next frame
    const max = g.classList.contains("hub") || !c.textContent ? card.x + card.width - 18 : c.getBBox().x - 10;
    g.querySelectorAll(".nd-t, .nd-s").forEach((t) => {
      const room = max - Number(t.getAttribute("x"));
      const full = (t.dataset.full ||= t.textContent);
      t.textContent = full;
      if (t.getComputedTextLength() <= room) return;
      const cut = (n) => `${full.slice(0, n).trimEnd()}…`;
      let lo = 3, hi = full.length - 1;
      while (lo < hi) {
        const mid = (lo + hi + 1) >> 1;
        t.textContent = cut(mid);
        if (t.getComputedTextLength() <= room) lo = mid;
        else hi = mid - 1;
      }
      t.textContent = cut(lo);
    });
  });
}

// ---------- the "?" dialog ----------
let dialog = null;
export function openArchitecture(trigger) {
  if (!dialog) {
    dialog = document.createElement("dialog");
    dialog.className = "arch-dialog";
    dialog.setAttribute("aria-labelledby", "arch-dialog-title");
    dialog.innerHTML = `
      <div class="ad-top"><h2 id="arch-dialog-title">Architecture</h2>
        <a class="btn pressable" href="/architecture">${icon("out")}Open page</a>
        <button class="icon-btn pressable" type="button" aria-label="Close">${icon("close")}</button></div>
      <div class="ad-body"></div>`;
    document.body.append(dialog);
    dialog.querySelector('[aria-label="Close"]').addEventListener("click", () => closeDialog());
    dialog.addEventListener("cancel", (e) => {
      e.preventDefault();
      closeDialog();
    });
    dialog.addEventListener("click", (e) => e.target === dialog && closeDialog());
  }
  dialog.trigger = trigger;
  mountArchitecture(dialog.querySelector(".ad-body"));
  dialog.showModal();
}
function closeDialog() {
  dialog.classList.add("closing");
  setTimeout(() => {
    dialog.close();
    dialog.classList.remove("closing");
    dialog.trigger?.focus();
  }, matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 160);
}
