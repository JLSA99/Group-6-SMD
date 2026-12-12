# Database documentation

The shared database setup belongs to the **Database** shared job (Sara F.).
Each module owner documents their own tables here.

## Shared setup (Sara F.)
Everything shared is in `app/database.py`. Each module imports what it needs from there.

| Name | What it does | How to use it |
|---|---|---|
| `Base` | the parent class of every table | `class Store(Base):` |
| `Money` | a money column: Decimal with 2 decimals, refuses floats | `price = Column(Money, nullable=False)` |
| `TimestampMixin` | adds `created_at` and `updated_at` in UTC | `class Store(TimestampMixin, Base):` |
| `utc_now()` | the current time in UTC | `default=utc_now` |
| `get_db()` | one database session per API request | `db: Session = Depends(get_db)` |

Foreign keys are switched on in SQLite too, so it follows the same rules as PostgreSQL.

Tables are created at startup with `create_all`. It creates new tables but does not change
existing ones: in development, delete `shopping_detective.db` after changing a table.

## Common rules (data consistency)

1. **Money is never a float.** `Decimal` in Python, `NUMERIC(12, 2)` in the database,
   strings in JSON (`"999.00"`).
2. **Amounts are always positive** (`> 0`). The API returns 422 otherwise.
3. **Currency** is a 3-letter ISO code in capitals (`EUR` by default). The API turns
   `eur` into `EUR`.
4. **Timestamps are stored in UTC** (`timestamptz`), ISO 8601 in JSON.
5. **Personal data has a `user_id`** that refers to `users.id`.
6. **Modules do not use each other's tables.** A reference to another module's entity is a
   plain id, checked through that module's API.

## Module `users` (Blas G.)

### users

| Field | Type | Required | Notes |
|---|---|---|---|
| id | integer | yes | primary key |
| email | text (255) | yes | unique, stored in lowercase |
| name | text (100) | yes | |
| password_hash | text (255) | yes | salted PBKDF2-SHA256 hash; the password itself is never stored or returned |
| created_at | timestamptz | yes | UTC |

### price_alerts

| Field | Type | Required | Notes |
|---|---|---|---|
| id | integer | yes | primary key |
| user_id | integer | yes | references `users.id` |
| product_id | integer | yes | id of a product in the `products` module (no foreign key) |
| target_price | NUMERIC(12, 2) | yes | shared `Money` type; the alert triggers when the best price is at or below it; > 0 |
| currency | text (3) | yes | default `EUR` |
| is_active | boolean | yes | default `true` |
| created_at | timestamptz | yes | UTC |

Rules:

- A user's email is unique (409 if repeated, also when changing it).
- Everything except sign-up and login needs the token (401 without it) and only gives access to the signed-in user's own data (403; another user's alert is a 404). See "Who is asking" below.
- An alert needs an existing user (404) and an existing product (404, checked with `products`; 503 if `products` cannot be reached). Deleting a user also deletes their alerts.
- To follow another product, create a new alert: an alert's `product_id` does not change.
- An alert is **triggered** when the current lowest price of its product (from `prices`) is
  at or below its target, in the same currency. Paused alerts (`is_active` false) are skipped.

### Endpoints

| Method | Route | What it does |
|---|---|---|
| POST | `/api/users` | sign up a user (email, name, password) → 201 with the user and their `token`, 409 if the email exists |
| GET | `/api/users` | the signed-in user (nobody can list the others) |
| POST | `/api/users/login` | log in with email and password → the user and a new `token`, 401 if either is wrong |
| GET | `/api/users/{id}` | one user, 404 if unknown |
| PATCH | `/api/users/{id}` | change name, email or password (only the fields sent); a new email or password also needs `current_password` (403 without it) |
| DELETE | `/api/users/{id}` | delete a user, their alerts, purchases, budgets and shopping lists → 204; 503 if purchases or baskets fail (the account stays, so the user can try again) |
| POST | `/api/users/alerts` | create a price alert (404 if the user or the product does not exist) |
| GET | `/api/users/alerts?user_id=` | list price alerts, optionally of one user |
| GET | `/api/users/alerts/{id}` | one price alert, 404 if unknown |
| PATCH | `/api/users/alerts/{id}` | change `target_price`, `currency` or `is_active` (pause / resume) |
| DELETE | `/api/users/alerts/{id}` | delete a price alert → 204 |
| GET | `/api/users/alerts/status?user_id=` | every active alert with the current lowest price, its store and `difference` (current − target) |
| GET | `/api/users/alerts/triggered?user_id=` | only the alerts whose target is reached |

The user is never returned with the password. `status` and `triggered` give 404 for an
unknown user and 503 if `prices` cannot be reached; `current_price` is `null` while a
product has no prices yet.

### How `users` talks to other modules

`users` asks `prices` for the current lowest price through its API,
`GET /api/prices/offers/lowest?product_id=` (`app/users/prices_client.py`), never through
its table. The address is the `API_BASE_URL` setting (default `http://127.0.0.1:8000`, the
app itself), so it works locally and in Docker without changes.

To check that the product of a new alert exists, `users` asks `products` through its API,
`GET /api/products/{id}` (`app/users/products_client.py`).

When an account is deleted, `users` asks `purchases` and `baskets` to delete the user's data,
`DELETE /api/purchases?user_id=` and `DELETE /api/baskets?user_id=`, with the user's own token
(`app/users/account_data_client.py`).

### Who is asking: the login token (`app/security.py`)

Every personal record has a `user_id`, and nobody should read or change another user's.
Sign-up (`POST /api/users`) and login (`POST /api/users/login`) return the user **plus a
`token`**. The browser keeps it and `api.js` sends it in every request:
`Authorization: Bearer <token>`. The token holds the user id and an expiry date (7 days), signed
with the `SECRET_KEY` setting, so it cannot be changed. Only the standard library is used.

Every module with personal data protects its own routes with two things from `app/security.py`
(shared code, like `app/database.py`; modules still never import each other):

```python
from app.security import check_user, current_user_id


@router.get("")
def list_things(user_id: int, me: int = Depends(current_user_id), db=Depends(get_db)):
    check_user(me, user_id)  # 403 "This is not your data" if user_id is not me
    return service.list_things(db, user_id)
```

- No token, or a wrong or expired one: **401** `Sign in first`.
- Asking for the data of another user: **403** `This is not your data`.
- A record found by its own id (`/alerts/{id}`) that belongs to someone else: **404**, as if it
  did not exist, so ids cannot be guessed.
- When the `user_id` comes in the body (`POST`), compare it with `me` before saving.
- Public data (products, stores, prices): reading needs no token; adding, changing or deleting
  it needs a signed-in user, any user (401 without a token). Team decision of 12 Dec.

In production set your own long random `SECRET_KEY` (see `docker-compose.yml`): in Azure Container
Apps the app does not start without one. The default is
only for development. If the key changes, everyone signs in again.

### Pages

| Page | File | What it does |
|---|---|---|
| `/account` | `pages/account.js` | sign up, log in (back to `?next=`), change name, email and password, day / night, sign out, delete the account |
| `/alerts` | `pages/alerts.js` | my alerts with the lowest price and how far each is from its target; filter, new alert (`?new=1`), change, pause, delete |
| product page | `slots/alert-button.js` | "Set alert": set or change the alert for that product, with quick targets from the current price |

The signed-in user is kept in the browser with `setUser()` from `shell.js`, as the other
pages expect.

## Module `prices` (Emile H.)

### price_offers

One row per price reading of a product in a store, so the rows are the price history.

| Field | Type | Required | Notes |
|---|---|---|---|
| id | integer | yes | primary key |
| product_id | integer | yes | id of a product in the `products` module (no foreign key) |
| store_id | integer | yes | id of a store in the `stores` module (no foreign key) |
| price | NUMERIC(12, 2) | yes | shared `Money` type; > 0 |
| currency | text (3) | yes | `EUR` by default |
| url | text (500) | no | link to the product in the store |
| observed_at | timestamptz | yes | when the price was seen; now by default |

### Endpoints

Reading is public. Adding, correcting and deleting a reading needs the login token of any
signed-in user (401 without it), so nobody outside can post a fake price that sets off alerts.
`stores` saves the prices it brings in with `create_offer` inside the app, not over HTTP.

| Method and path | What it does |
|---|---|
| `POST /api/prices/offers` | add a price reading (201); login needed |
| `GET /api/prices/offers?product_id=&store_id=` | price history, oldest first; both filters optional |
| `GET /api/prices/offers/lowest?product_id=` | current lowest price over all stores; 404 if the product has no prices |
| `GET /api/prices/offers/stats?product_id=&days=30` | current lowest, min, max, average and change in % over the last days (1 to 365); 404 if none |
| `GET /api/prices/offers/{id}` | one reading; 404 if it does not exist |
| `PATCH /api/prices/offers/{id}` | correct a reading (price, currency, url, observed_at); only the fields sent change; product and store stay; login needed |
| `DELETE /api/prices/offers/{id}` | remove a wrong reading (204); the lowest price and stats stop counting it; login needed |

## Module `stores` (Sara F.)

### stores

| Field | Type | Required | Notes |
|---|---|---|---|
| id | integer | yes | primary key |
| name | text (100) | yes | unique |
| website | text (500) | yes | starts with `http://` or `https://` |
| country | text (2) | yes | two capital letters, default `ES` |
| shipping_cost | NUMERIC(12, 2) | yes | default `0.00` |
| free_shipping_threshold | NUMERIC(12, 2) | no | shipping is free from this amount; empty means never free |
| created_at, updated_at | timestamptz | yes | UTC |

### Endpoints

| Method | Route | What it does |
|---|---|---|
| POST | `/api/stores` | add a store → 201, 409 if the name exists |
| GET | `/api/stores` | list stores, A to Z |
| GET | `/api/stores/{id}` | one store, 404 if unknown |
| PATCH | `/api/stores/{id}` | change only the fields sent |
| DELETE | `/api/stores/{id}` | delete a store → 204 |
| GET | `/api/stores/competitiveness` | for each store, how often it has the lowest price |
| POST | `/api/stores/basket-cost` | total cost of a basket in each store, shipping included |
| POST | `/api/stores/{id}/fetch-prices` | bring in the store's prices from the sample file; `?source=ebay` uses the eBay API for the eBay store (400 for other stores, 503 without keys) |

### How `stores` talks to other modules

`stores` reads prices only through the functions of `app/prices/service.py` and saves new
prices with `create_offer`. It finds products by their EAN with `app/products/service.py`.

The connector (`app/stores/connector.py`) reads `app/stores/sample_prices.json`: real prices of
16 popular electronics in Amazon, MediaMarkt, PcComponentes, El Corte Inglés and Fnac, copied
once from Spanish price comparison sites (a snapshot from autumn 2026), with a link to each
product or to the store's search for its barcode. No scraping is used.

Optional live prices: `?source=ebay` asks the official eBay Browse API for the cheapest new
offer on eBay Spain for each barcode. It needs two free keys from
[developer.ebay.com](https://developer.ebay.com), set as `EBAY_CLIENT_ID` and
`EBAY_CLIENT_SECRET` in `.env` (see `.env.example`). The keys are never in the code. The tests
use a fake eBay, so they never need the internet or real keys.

## Module `purchases` (Tomas M.)

### purchases

| Field | Type | Required | Notes |
|---|---|---|---|
| id | integer | yes | primary key |
| user_id | integer | yes | id of a user in the `users` module (no foreign key) |
| product_id | integer | yes | id of a product in the `products` module (no foreign key) |
| store_id | integer | yes | id of a store in the `stores` module (no foreign key) |
| price_paid | NUMERIC(12, 2) | yes | what the user paid; > 0 |
| currency | text (3) | yes | `EUR` (the only currency for now) |
| purchased_at | timestamptz | yes | UTC; the time of the request if not sent |
| created_at | timestamptz | yes | UTC |
| updated_at | timestamptz | yes | UTC |

### budgets

| Field | Type | Required | Notes |
|---|---|---|---|
| id | integer | yes | primary key |
| user_id | integer | yes | id of a user in the `users` module (no foreign key) |
| month | text (7) | yes | `YYYY-MM` with a year from 2000 to 2099, for example `2026-12` |
| amount | NUMERIC(12, 2) | yes | the money the user wants to spend in that month; > 0 |
| currency | text (3) | yes | `EUR` |
| created_at | timestamptz | yes | UTC |
| updated_at | timestamptz | yes | UTC |

Rules:

- A user has **one budget per month**: `user_id` and `month` are unique (409 if repeated).
- Every route needs the login token (`Authorization: Bearer <token>`): 401 without it, 403 if
  `user_id` is not the signed-in user.
- Every route needs a `user_id` and only finds records of that user. A purchase or budget of
  another user is a 404, as if it did not exist.
- The month is validated (`2026-12` yes, `2026-13` or `12/2026` no, 422).
- A purchase belongs to the month of its `purchased_at` (UTC).
- The user, product and store are not checked: they are plain ids of other modules.

### Endpoints

| Method | Route | What it does |
|---|---|---|
| POST | `/api/purchases` | record a purchase → 201 |
| GET | `/api/purchases?user_id=&month=` | the user's purchases, newest first; `month` (`YYYY-MM`) is optional |
| GET | `/api/purchases/{id}?user_id=` | one purchase, 404 if unknown or not the user's |
| PATCH | `/api/purchases/{id}?user_id=` | change `product_id`, `store_id`, `price_paid` or `purchased_at` |
| DELETE | `/api/purchases/{id}?user_id=` | delete a purchase → 204 |
| DELETE | `/api/purchases?user_id=` | delete all the user's purchases and budgets, for account deletion → 204 |
| POST | `/api/purchases/budgets` | set the budget of a month → 201, 409 if it already has one |
| GET | `/api/purchases/budgets?user_id=&month=` | the user's budgets, newest month first; `month` is optional |
| GET | `/api/purchases/budgets/{id}?user_id=` | one budget, 404 if unknown or not the user's |
| PATCH | `/api/purchases/budgets/{id}?user_id=` | change the `amount` |
| DELETE | `/api/purchases/budgets/{id}?user_id=` | delete a budget → 204 |
| GET | `/api/purchases/summary?user_id=&month=` | `saved`, `spent`, `budget`, `currency`, `prices_available`, `forecast` and `over_budget_forecast` of a month |

### Summary of a month

- `spent` is the sum of `price_paid` of the purchases of the month.
- `saved` is the sum, over the purchases of the month, of
  *average market price of the last 30 days − price paid*. Paying more than the average makes
  a purchase count as a negative saving. A product without prices adds 0.
- `budget` is the budget of that month, `0.00` if there is none.
- If `prices` cannot be reached, the answer is still 200 with `spent` and `budget`, but
  `saved` is `0.00` and `prices_available` is `false`.
- `forecast` is where the month is heading: for the current month, *spent ÷ days gone by
  (today included) × days in the month*; for a past or future month, what was spent.
  `over_budget_forecast` is `true` when there is a budget and the forecast is above it.

### How `purchases` talks to other modules

`purchases` asks `prices` for the average market price through its API,
`GET /api/prices/offers/stats?product_id=&days=30` (field `average`,
`app/purchases/prices_client.py`), never through its table. It asks once per product. The
address is the `API_BASE_URL` setting, as in `users`.

## Module `baskets` (Susana P.)

### shopping_lists

| Field | Type | Required | Notes |
|---|---|---|---|
| id | integer | yes | primary key |
| user_id | integer | yes | id of a user in the `users` module (no foreign key) |
| name | text (100) | yes | 1 to 100 characters; spaces around it are removed |
| created_at | timestamptz | yes | UTC |

### shopping_list_items

| Field | Type | Required | Notes |
|---|---|---|---|
| id | integer | yes | primary key |
| shopping_list_id | integer | yes | foreign key to `shopping_lists.id` (same module); deleting a list deletes its items |
| product_id | integer | yes | id of a product in the `products` module (no foreign key) |
| quantity | integer | yes | 1 to 1000; 1 if not sent |

Rules:

- Every route needs the login token (`Authorization: Bearer <token>`): 401 without it, 403 if
  `user_id` is not the signed-in user.
- Reading, changing or deleting one list needs the `user_id`, and only finds that user's
  lists. A list of another user is a 404, as if it did not exist.
- A PATCH with `items` replaces all the items of the list.
- The products are not checked: they are plain ids of another module.

### Endpoints

| Method | Route | What it does |
|---|---|---|
| POST | `/api/baskets` | create a list, with its items or empty → 201 |
| GET | `/api/baskets?user_id=` | the user's lists, oldest first |
| GET | `/api/baskets/{id}?user_id=` | one list, 404 if unknown or not the user's |
| PATCH | `/api/baskets/{id}?user_id=` | change the `name` and/or replace the `items` |
| DELETE | `/api/baskets/{id}?user_id=` | delete a list and its items → 204 |
| DELETE | `/api/baskets?user_id=` | delete all the user's lists and their items (account deletion) → 204, also when there were none |
| POST | `/api/baskets/{id}/items?user_id=` | add one product `{product_id, quantity}`; if it is already in the list the quantities add up (at most 1000) → 200 with the list |
| GET | `/api/baskets/{id}/cheapest?user_id=` | the cheapest basket of the list (below) |

### Cheapest basket

- **One store:** the cheapest total among the stores that sell every product of the list,
  shipping included.
- **Split:** the cheapest way to buy the list in 2 or more stores, shipping included. Every
  store used charges its own shipping, so a store is only added when its lower prices save
  more than its shipping. It tries every combination of the stores that sell something (up to
  12 stores; with more, each product goes where it is cheapest).
- Shipping in a store is its `shipping_cost`, or `0.00` when that store's subtotal reaches its
  `free_shipping_threshold`.
- `best` is the cheaper option (`one_store` wins a tie: one delivery is simpler), and
  `savings` is how much it saves compared to the other one.
- Products that no store sells are listed in `unavailable_product_ids` and left out of both.
- If `prices` or `stores` cannot be reached, the answer is 503.

### How `baskets` talks to other modules

`baskets` asks `prices` for each product's prices through its API,
`GET /api/prices/offers?product_id=` (the latest reading of each store counts), and `stores`
for the shipping rules, `GET /api/stores` (`app/baskets/clients.py`), never through their
tables. The address is the `API_BASE_URL` setting, as in `users` and `purchases`.

## Sample data (Sara F.)

To try the app with data, run this once on an empty database:

```bash
uv run python -m app.seed
```

It adds 5 stores (Amazon, MediaMarkt, PcComponentes, El Corte Inglés, Fnac), 16 real electronics
products with their barcodes, their prices, a demo user (`demo@shoppingdetective.es`, password
`demo12345`) a shopping list and two price alerts (one reached, one waiting). Today's prices come from the stores connector (a real snapshot);
the older prices (one a week for about 3 months, with a Black Friday drop) are an example history so the charts move. The shipping
costs of the stores are examples too. Each module's data is added with that module's own service
functions. The demo user also has 4 purchases (3 this month, 1 last month, each at the
cheapest store's price) and a budget of 1000.00 for this month, so the purchases page and
"Saved this month" show real numbers. If the database already has stores, it adds nothing. To start again, delete
`shopping_detective.db`.
