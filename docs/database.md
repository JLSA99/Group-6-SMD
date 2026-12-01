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
