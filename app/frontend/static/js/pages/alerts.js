// My price alerts: users module (Blas G.).
// Placeholder from the frontend shell (#14). Replace this whole file with your page:
// call mountShell("alerts") first, then fill the <main> it returns.

import { OWNERS, comingSoonPage } from "../shell.js";

comingSoonPage({
  page: "alerts",
  title: "Alerts",
  owner: OWNERS.blas,
  module: "users",
  lede: "Get told when a product reaches your target price.",
  uses: ["GET /api/users/alerts", "POST /api/users/alerts"],
});
