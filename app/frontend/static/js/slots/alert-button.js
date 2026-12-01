// Slot: the "Set alert" button on the product page. Owner: Blas G. (users).
// The product page calls openAlert(product, summary) when the button is clicked.
//   product: { id, name, ... }   summary: the prices summary (lowest price, 30-day stats) or null

import { OWNERS, comingSoonSheet } from "../shell.js";

export function openAlert(product, summary) {
  void product;
  void summary;
  comingSoonSheet({ title: "Set alert", owner: OWNERS.blas, file: "alert-button.js", uses: ["POST /api/users/alerts"] });
}
