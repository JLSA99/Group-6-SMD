// Slot: the "Add purchase" button on the product page. Owner: Tomas M. (purchases).
// The product page calls openAddPurchase(product, summary) when the button is clicked.

import { OWNERS, comingSoonSheet } from "../shell.js";

export function openAddPurchase(product, summary) {
  void product;
  void summary;
  comingSoonSheet({ title: "Add purchase", owner: OWNERS.tomas, file: "purchase-button.js", uses: ["POST /api/purchases"] });
}
