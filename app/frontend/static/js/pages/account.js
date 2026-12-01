// Sign-up and login: users module (Blas G.).
// Placeholder from the frontend shell (#14). Replace this whole file with your page:
// call mountShell("account") first, then fill the <main> it returns.
// After sign-up, call setUser(user) from shell.js so the other pages know the user_id.

import { OWNERS, comingSoonPage } from "../shell.js";

comingSoonPage({
  page: "account",
  title: "Account",
  owner: OWNERS.blas,
  module: "users",
  lede: "Sign up or log in to keep alerts, lists and purchases.",
  uses: ["POST /api/users", "setUser() in shell.js"],
});
