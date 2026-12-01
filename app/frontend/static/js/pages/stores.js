// Stores and their price competitiveness: stores module (Sara F.).
// Placeholder from the frontend shell (#14). Replace this whole file with your page:
// call mountShell("stores") first, then fill the <main> it returns.

import { OWNERS, comingSoonPage } from "../shell.js";

comingSoonPage({
  page: "stores",
  title: "Stores",
  owner: OWNERS.sara,
  module: "stores",
  lede: "Every store, its shipping cost and how often it has the best price.",
  uses: ["GET /api/stores"],
});
