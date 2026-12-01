// Slot: the "Add to list" button on the product page. Owner: Susana P. (baskets).
// The product page calls openAddToList(product) when the button is clicked.

import { OWNERS, comingSoonSheet } from "../shell.js";

export function openAddToList(product) {
  void product;
  comingSoonSheet({ title: "Add to list", owner: OWNERS.susana, file: "list-button.js", uses: ["POST /api/baskets"] });
}
