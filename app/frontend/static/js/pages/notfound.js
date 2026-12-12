// "Page not found": any address the app does not have. Owner: Emile H. (frontend shell, #14).
// The server answers these with status 404 and this same page file; main.js loads this script.

import { OWNERS, icon, mountShell, pageHead } from "../shell.js";

const main = mountShell(null);
document.title = "Page not found · Shopping Detective";

main.innerHTML = `${pageHead({
  title: "Page not found",
  owner: OWNERS.emile,
  module: "frontend",
  lede: "This address is not part of Shopping Detective. It may be mistyped, or the product was removed.",
})}
  <div class="btn-row">
    <a class="btn primary" href="/">${icon("home")}<span>Go home</span></a>
    <a class="btn" href="/search">${icon("search")}<span>Search products</span></a>
  </div>`;
