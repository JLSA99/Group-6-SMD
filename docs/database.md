# Database documentation

The shared database setup belongs to the **Database** shared job (Sara F.).
Each module owner documents their own tables here.

> **Status: draft.** Tables are created at startup with `create_all` until the Database
> shared job decides on migrations.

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
| target_price | NUMERIC(12, 2) | yes | the alert triggers when the best price is at or below it; > 0 |
| currency | text (3) | yes | default `EUR` |
| is_active | boolean | yes | default `true` |
| created_at | timestamptz | yes | UTC |

Rules: a user's email is unique (409 if repeated); an alert needs an existing user (404).

### Endpoints

| Method | Route | What it does |
|---|---|---|
| POST | `/api/users` | sign up a user (email, name, password) |
| GET | `/api/users` | list users |
| POST | `/api/users/alerts` | create a price alert |
| GET | `/api/users/alerts?user_id=` | list price alerts, optionally of one user |

---

> The three modules below were moved from the earlier `feature/api-skeleton` branch as a
> starting point. Each owner completes their fields and keeps their section up to date.

## Module `stores` (Sara F.)

### stores

| Field | Type | Required | Notes |
|---|---|---|---|
| id | integer | yes | primary key |
| name | text (100) | yes | unique (409 if repeated) |
| website | text (300) | no | |

Pending (owner): country, shipping cost, free-shipping threshold.

## Module `products` (Jose Luis S.)

### products

| Field | Type | Required | Notes |
|---|---|---|---|
| id | integer | yes | primary key |
| name | text (200) | yes | normalized product name |
| brand | text (100) | no | |
| image_url | text (500) | no | link to the product image |

Pending (owner): EAN, category.

## Module `prices` (Emile H.)

### price_offers

| Field | Type | Required | Notes |
|---|---|---|---|
| id | integer | yes | primary key |
| product_id | integer | yes | references `products.id` (404 if it does not exist) |
| store_id | integer | yes | references `stores.id` (404 if it does not exist) |
| price | NUMERIC(12, 2) | yes | > 0 |
| currency | text (3) | yes | default `EUR` |
| url | text (500) | no | link to the product in the store |
| observed_at | timestamptz | yes | when the price was read, UTC |

Price history: a new reading of a product in a store is a new row; old prices are kept.

## Endpoints of the moved modules

| Method | Route | What it does |
|---|---|---|
| POST / GET | `/api/stores` | create / list stores |
| POST / GET | `/api/products` | create / list products |
| GET | `/api/products/search?q=` | best-deal search: matching products, their offers and the cheapest one |
| POST / GET | `/api/prices/offers` | create / list price offers (filter: `?product_id=`) |
