// Product photos and store links, shared by every page.
//
// Photos: Product.image_url (products module, Jose Luis). When a product has no
// photo, or the photo fails to load, the tile shows a line icon for its category
// (from the category, or guessed from the name), else the product's initials.
//
// Store links: PriceOffer.url (prices module) should be the product's own page in
// that store. When an offer only holds the store's home page (or nothing), we link
// to that store's search for the product name, and say so ("Search at store").

import { escapeHTML } from "./api.js";
import { initials } from "./shell.js";

// Line icons (24x24, stroke = currentColor), one per sample-data category.
const ICONS = {
  phone: '<rect x="7" y="2.5" width="10" height="19" rx="2.5"/><path d="M11 18.5h2"/>',
  headphones: '<path d="M4 15v-3a8 8 0 0 1 16 0v3"/><rect x="3.5" y="14" width="4" height="6.5" rx="1.5"/><rect x="16.5" y="14" width="4" height="6.5" rx="1.5"/>',
  console: '<path d="M7.5 7.5h9a4.5 4.5 0 0 1 4.4 5.4l-.8 4a2.4 2.4 0 0 1-4.1 1.2L14 16h-4l-2 2.1a2.4 2.4 0 0 1-4.1-1.2l-.8-4A4.5 4.5 0 0 1 7.5 7.5z"/><path d="M8 10.5v3M6.5 12h3"/><path d="M15.5 11.5h.01M17 13h.01"/>',
  speaker: '<rect x="6" y="2.5" width="12" height="19" rx="3"/><circle cx="12" cy="14.5" r="3.5"/><path d="M12 7h.01"/>',
  tablet: '<rect x="4" y="2.5" width="16" height="19" rx="2.5"/><path d="M11 18.5h2"/>',
  ereader: '<rect x="5" y="2.5" width="14" height="19" rx="2"/><path d="M8.5 7h7M8.5 10h7M8.5 13h4.5"/>',
  smarthome: '<path d="M4.5 13.5c0-3.5 3.4-5.5 7.5-5.5s7.5 2 7.5 5.5v1c0 3-3.4 5-7.5 5s-7.5-2-7.5-5z"/><path d="M4.5 13.5c0 2.5 3.4 4 7.5 4s7.5-1.5 7.5-4"/>',
  mouse: '<rect x="6.5" y="3" width="11" height="18" rx="5.5"/><path d="M12 7v3"/>',
  storage: '<rect x="2.5" y="8" width="19" height="8" rx="1.5"/><path d="M6 11v2M9 11v2M12 11v2"/><path d="M18 12h.01"/>',
  monitor: '<rect x="2.5" y="4" width="19" height="12.5" rx="1.5"/><path d="M12 16.5V20M8 20h8"/>',
};

// Category (as the products module stores it) -> icon key.
const BY_CATEGORY = {
  smartphones: "phone", headphones: "headphones", consoles: "console", speakers: "speaker",
  tablets: "tablet", ereaders: "ereader", "smart home": "smarthome", accessories: "mouse",
  storage: "storage", monitors: "monitor",
};

// No category given: guess from words in the product name. First match wins.
const BY_NAME = [
  [/airpods|headphone|auricular|wh-1000|buds/i, "headphones"],
  [/iphone|galaxy|pixel|smartphone|m[oó]vil/i, "phone"],
  [/ipad|tablet|tab s/i, "tablet"],
  [/kindle|e-?reader/i, "ereader"],
  [/playstation|switch|xbox|consol/i, "console"],
  [/echo|nest|alexa/i, "smarthome"],
  [/jbl|speaker|altavoz|flip/i, "speaker"],
  [/ssd|nvme|disco|hdd|usb/i, "storage"],
  [/monitor|pulgadas/i, "monitor"],
  [/mouse|rat[oó]n|mx master|teclado|keyboard/i, "mouse"],
];

function iconFor(name, category) {
  const key = BY_CATEGORY[String(category || "").trim().toLowerCase()]
    || BY_NAME.find(([re]) => re.test(name || ""))?.[1];
  return key ? `<svg class="ph-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[key]}</svg>` : null;
}

// <img> that swaps itself for the category icon (or initials) when it can't load.
// size: "sm" (40px round, rows), "md" (64px rounded square), "lg" (card / hero photo).
// category: optional; without it the icon is guessed from the name.
export function productImage(name, imageUrl, size = "sm", category = null) {
  const icon = iconFor(name, category);
  imageUrl = safeHref(imageUrl); // only http(s) pictures: "javascript:" or plain text shows the icon
  const fallback = icon
    ? `<span class="ph-fallback has-icon" aria-hidden="true">${icon}</span>`
    : `<span class="ph-fallback" aria-hidden="true">${escapeHTML(initials(name))}</span>`;
  if (!imageUrl) return `<div class="ph ph-${size}">${fallback}</div>`;
  return `<div class="ph ph-${size}"><img src="${escapeHTML(imageUrl)}" alt="" loading="lazy" decoding="async"
    onload="this.parentNode.classList.add('loaded')"
    onerror="this.parentNode.classList.add('broken');this.remove()">${fallback}</div>`;
}

// Search page of the stores we know, for offers that only point at the home page.
const STORE_SEARCH = {
  "amazon.es": (q) => `https://www.amazon.es/s?k=${q}`,
  "mediamarkt.es": (q) => `https://www.mediamarkt.es/es/search.html?query=${q}`,
  "pccomponentes.com": (q) => `https://www.pccomponentes.com/buscar/?query=${q}`,
  "elcorteingles.es": (q) => `https://www.elcorteingles.es/search-nwx/?s=${q}`,
  "fnac.es": (q) => `https://www.fnac.es/SearchResult/ResultList.aspx?Search=${q}`,
};

// Only http(s) links are ever rendered: a javascript: or data: URL from the API is dropped.
function parse(url) {
  try {
    const u = new URL(url);
    return u.protocol === "http:" || u.protocol === "https:" ? u : null;
  } catch {
    return null;
  }
}

// -> a safe absolute http(s) URL, or null.
export function safeHref(url) {
  return parse(url)?.href ?? null;
}

// A store's own search page (amazon.es/s?k=..., .../search.html?query=..., /buscar/?query=...):
// it lists results, so the button says "Search at store", not "View product".
const SEARCH_PAGE = /(^|\/)(s|search[^/]*|buscar|searchresult|search-nwx)(\/|$|\.)/i;
const SEARCH_PARAM = /^(k|q|s|query|search|keyword)$/i;
function isSearchPage(u) {
  return SEARCH_PAGE.test(u.pathname) || [...u.searchParams.keys()].some((key) => SEARCH_PARAM.test(key));
}

// -> { href, exact } : exact = true when the link opens the product's own page.
// Hosts compare without "www.": "shop.amazon.es" belongs to "www.amazon.es", "evil.example" does not.
const bareHost = (u) => u.hostname.replace(/^www\./, "");
function sameSite(u, storeSite) {
  const host = bareHost(u), store = bareHost(storeSite);
  return host === store || host.endsWith(`.${store}`);
}

export function offerLink(offer, store, productName) {
  // An offer's link is only used when it points at the store's own website. Anyone could save
  // an offer with another address, and the button would then open a stranger's page.
  const storeSite = parse(store?.website);
  const own = parse(offer?.url);
  const u = own && storeSite && sameSite(own, storeSite) ? own : null;
  if (u && isSearchPage(u)) return { href: u.href, exact: false };
  if (u && (u.pathname.length > 1 || u.search)) return { href: u.href, exact: true };
  const site = u || storeSite;
  if (!site) return null;
  const host = site.hostname.replace(/^www\./, "");
  const q = encodeURIComponent(productName || "");
  const search = STORE_SEARCH[host];
  return {
    href: search ? search(q) : `https://www.google.com/search?q=${encodeURIComponent(`site:${host} ${productName}`)}`,
    exact: false,
  };
}
