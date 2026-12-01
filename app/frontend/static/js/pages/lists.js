// My shopping lists and their cheapest basket: baskets module (Susana P.).
// Placeholder from the frontend shell (#14). Replace this whole file with your page:
// call mountShell("lists") first, then fill the <main> it returns.

import { OWNERS, comingSoonPage } from "../shell.js";

comingSoonPage({
  page: "lists",
  title: "Lists",
  owner: OWNERS.susana,
  module: "baskets",
  lede: "Build a shopping list and see the cheapest way to buy it, shipping included.",
  uses: ["GET /api/baskets?user_id=", "POST /api/baskets"],
});
