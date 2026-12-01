// Search results and catalogue: products module (Jose Luis S.).
// Placeholder from the frontend shell (#14). Replace this whole file with your page:
// call mountShell("search") first, then fill the <main> it returns. The search box in
// the top bar sends visitors here as /search?q=...

import { OWNERS, comingSoonPage } from "../shell.js";

comingSoonPage({
  page: "search",
  title: "Search",
  owner: OWNERS.joseluis,
  module: "products",
  lede: "Find a product and see every store that sells it.",
  uses: ["GET /api/products"],
});
