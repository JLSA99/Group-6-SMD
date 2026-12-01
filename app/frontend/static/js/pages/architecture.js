// Architecture: how the parts of Shopping Detective connect, checked live (also in the "?" dialog).

import { mountArchitecture } from "../architecture.js";
import { mountShell } from "../shell.js";

const main = mountShell("architecture");
document.title = "Architecture · Shopping Detective";
main.innerHTML = `
  <div class="arch-page-head">
    <h1 class="page-title">Architecture</h1>
    <p class="arch-page-sub">Every part of the app, and which links work today. Select a part for details.</p>
  </div>
  <div class="arch-page" id="arch"></div>`;
mountArchitecture(document.getElementById("arch"));
