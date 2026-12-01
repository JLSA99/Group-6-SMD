// My purchases and monthly budget: purchases module (Tomas M.).
// Placeholder from the frontend shell (#14). Replace this whole file with your page:
// call mountShell("purchases") first, then fill the <main> it returns.

import { OWNERS, comingSoonPage } from "../shell.js";

comingSoonPage({
  page: "purchases",
  title: "Purchases",
  owner: OWNERS.tomas,
  module: "purchases",
  lede: "Record what you buy and follow your savings against a monthly budget.",
  uses: ["GET /api/purchases?user_id="],
});
