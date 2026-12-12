// Picks the page script from the address, so every page is the same static file
// (pages/page.html). FastAPI serves it in development and nginx in the web container.
// To add a page for your module: add its script in pages/ and its address here, in
// PAGES of app/frontend/router.py and in app/frontend/nginx.conf.

const PAGES = {
  "/": "home",
  "/search": "search",
  "/lists": "lists",
  "/purchases": "purchases",
  "/alerts": "alerts",
  "/stores": "stores",
  "/account": "account",
  "/architecture": "architecture",
};

function pageFor(path) {
  const clean = path.length > 1 ? path.replace(/\/+$/, "") : path;
  if (PAGES[clean]) return PAGES[clean];
  const product = clean.match(/^\/product\/([1-9]\d{0,9})$/);
  if (product && Number(product[1]) <= 2147483647) return "product";
  return "notfound";
}

import(`./pages/${pageFor(location.pathname)}.js`);
