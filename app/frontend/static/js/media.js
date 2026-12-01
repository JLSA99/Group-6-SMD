// Product photos and store links, shared by every page.
//
// Photos: Product.image_url (products module, Jose Luis). When a product has no
// photo, or the photo fails to load, the tile shows the product's initials instead.
//
// Store links: PriceOffer.url (prices module) should be the product's own page in
// that store. When an offer only holds the store's home page (or nothing), we link
// to that store's search for the product name, and say so ("Search at store").

import { escapeHTML } from "./api.js";
import { initials } from "./shell.js";

// <img> that swaps itself for the initials tile when it can't load.
// size: "sm" (40px round, rows), "md" (64px rounded square), "lg" (card / hero photo).
export function productImage(name, imageUrl, size = "sm") {
  const fallback = `<span class="ph-fallback" aria-hidden="true">${escapeHTML(initials(name))}</span>`;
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

// -> { href, exact } : exact = true when the link opens the product's own page.
export function offerLink(offer, store, productName) {
  const u = parse(offer?.url);
  if (u && (u.pathname.length > 1 || u.search)) return { href: u.href, exact: true };
  const site = u || parse(store?.website);
  if (!site) return null;
  const host = site.hostname.replace(/^www\./, "");
  const q = encodeURIComponent(productName || "");
  const search = STORE_SEARCH[host];
  return {
    href: search ? search(q) : `https://www.google.com/search?q=${encodeURIComponent(`site:${host} ${productName}`)}`,
    exact: false,
  };
}
