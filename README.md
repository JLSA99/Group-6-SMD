<div align="center">

# 🔎 Shopping Detective

**Find where it's cheapest. Know when to buy. See what you saved.**

*Group 6 · Group Project*

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker_Compose-2496ED?logo=docker&logoColor=white)
![Azure](https://img.shields.io/badge/Azure-0078D4?logo=microsoftazure&logoColor=white)

[Theme](#-theme) · [Modules](#-modules) · [Cross-module features](#-cross-module-features) · [Architecture](#%EF%B8%8F-architecture-planned) · [Shared jobs](#-shared-jobs) · [Conventions](#-conventions-agreement) · [How we work](#-how-we-work)

</div>

---

## 💡 Theme

**Online price comparison for smart, budget-aware shopping.** Shopping Detective searches
several online stores for a product, shows where it is cheapest, tracks how prices move,
alerts users when a price drops, and tells them how much they saved against their
shopping budget.

### What a search returns

Search for a product, for example **"iPhone 17"**, and the app shows:

| | |
|---|---|
| 🏷️ **Product** | name and image |
| 🏬 **Stores** | every store that sells it, with its price and shipping cost |
| 💶 **Best deal** | the lowest total price (price + shipping) and a link to that store |
| 📈 **Timing** | the price history and whether now is a good time to buy |

Logged-in users can also set **price alerts**, build a **shopping list** and find the
cheapest way to buy it, record their **purchases** and follow their **savings** against a
monthly budget.

---

## 🧩 Modules

Each member owns one module end to end: its own main entity, Python package, API router
(`/api/<module>`), tests and page in the frontend.

| Module | Main entity (CRUD) | Calculated result | Page | Owner |
|---|---|---|---|---|
| 👤 **`users`**<br/>users and price alerts | `User`, `PriceAlert`<br/>(user, product, target price) | which alerts the current best price triggers, and how far each product is from its target | sign-up, login and my price alerts | Blas G. |
| 🏬 **`stores`**<br/>stores and price acquisition | `Store`<br/>(name, website, country, shipping cost, free-shipping threshold) | total cost per store (price + shipping) and each store's share of best prices | stores and their price competitiveness | Sara F. |
| 📦 **`products`**<br/>catalogue and normalization | `Product`<br/>(name, brand, EAN, category, image URL) | matching the same product across stores into one normalized product; search ranking | product search and catalogue | Jose Luis S. |
| 📈 **`prices`**<br/>price offers and history | `PriceOffer`<br/>(product, store, price, observed at, URL) | current lowest price, 30-day min / max / average and % change | product price comparison and history | Emile H. |
| 🛒 **`baskets`**<br/>shopping lists | `ShoppingList`, `ShoppingListItem` | cheapest basket: total in one store vs. split across stores, including shipping | my shopping lists and their cheapest basket | Susana P. |
| 🧾 **`purchases`**<br/>purchases and budget | `Purchase` (user, product, store, price paid, date)<br/>`Budget` (user, month, amount) | savings vs. average market price; budget spent and remaining this month | my purchases and monthly budget | Tomas M. |

> **User management.** `users` owns who uses the app: users sign up and log in, and each user
> sees and changes only their own data. Every module that holds personal data (alerts,
> shopping lists, purchases, budgets) links it to a `user_id`.

---

## 📊 Cross-module features

### 🔎 Best-deal search

The core of the app: one search combines `products` (the normalized product), `stores`
(each store and its shipping cost) and `prices` (each store's current price and the price
history) into a single result with the cheapest total price.

### 📊 Savings Dashboard

One page per user that brings the modules together:

| Dashboard block | Built from |
|---|---|
| 💰 Money saved this month, budget spent and remaining | `purchases` → asks `prices` for the average market price of each item bought |
| 🔔 Price alerts triggered today | `users` → asks `prices` for the current best price |
| 🛒 Cheapest way to buy my shopping list, and where | `baskets` → asks `prices` for prices and `stores` for shipping costs |
| 📈 Price trend of the products I follow | `prices` + `products` |

> Modules talk to each other **only through their API** (`/api/<module>`), never through
> each other's tables.

---

## 🏗️ Architecture

```mermaid
flowchart LR
    U([👤 User]) --> FE

    subgraph FE[🖥️ Web frontend · nginx Container App]
        DASH[📊 Savings Dashboard]
        PAGES[One page per module]
    end

    FE -->|HTTP /api/...| API

    subgraph API[⚙️ FastAPI application · API Container App]
        USERS[👤 users<br/>User · PriceAlert]
        STORES[🏬 stores<br/>Store]
        PRODUCTS[📦 products<br/>Product]
        PRICES[📈 prices<br/>PriceOffer]
        BASKETS[🛒 baskets<br/>ShoppingList]
        PURCHASES[🧾 purchases<br/>Purchase · Budget]
    end

    STORES -->|new offers| PRICES
    PRODUCTS -->|normalized products| PRICES
    USERS -->|current best price| PRICES
    PURCHASES -->|average market price| PRICES
    BASKETS -->|prices| PRICES
    BASKETS -->|shipping costs| STORES
    USERS -. user_id .- BASKETS
    USERS -. user_id .- PURCHASES

    API --> DB[(🗄️ Azure SQL Database)]
    CI[✅ GitHub Actions] -->|builds images| ACR[(📦 Azure Container Registry)]
    ACR -. web image .- FE
    ACR -. api image .- API

    classDef hub fill:#fde68a,stroke:#b45309,color:#000
    classDef module fill:#dbeafe,stroke:#1d4ed8,color:#000
    classDef infra fill:#e5e7eb,stroke:#4b5563,color:#000
    class PRICES hub
    class USERS,STORES,PRODUCTS,BASKETS,PURCHASES module
    class DB,ACR,CI infra
```

<sub>Solid arrows: one module calls another module's API. Dotted lines: data linked to a user, or shared infrastructure. `prices` (yellow) is the hub most modules depend on.</sub>

## ☁️ Deployment on Azure

The app runs in the school resource group `rg-smd-g6` (West Europe).

| Resource | Name | What it does | Monthly cost |
|---|---|---|---|
| Container Registry (Basic) | shoppingdetective | stores our two Docker images | about USD 5 |
| Azure SQL Database (serverless, free offer) | shoppingdetective-sql / shopping_detective | our database, pauses when not used | free |
| Container Apps environment + 2 apps (min 0 replicas) | API and web | run the API and the nginx frontend | free when nobody uses them |
| Log Analytics | created with the environment | keeps the app logs | a few cents |
| Managed identity | smd-g6-github | lets GitHub Actions sign in to Azure without a password | free |

**Total: about USD 5 per month.**

**Addresses:** frontend: https://shopping-web.salmonrock-e46596fb.westeurope.azurecontainerapps.io · API: https://shopping-api.salmonrock-e46596fb.westeurope.azurecontainerapps.io
**How it deploys:** every push to main runs the tests, then GitHub Actions builds the two images, pushes them to the registry tagged with the commit, and updates both Container Apps.

**Commands** (values in variables, the password is never written here):

```bash
RG=rg-smd-g6
LOCATION=westeurope
ACR_NAME=shoppingdetective
SQL_SERVER=shoppingdetective-sql
DB_NAME=shopping_detective
IDENTITY=smd-g6-github
GH_REPO=JLSA99/Group-6-SMD
read -s SQL_PASSWORD

# Registry
az acr create -g $RG -n $ACR_NAME --sku Basic -l $LOCATION

# Database inside the free amount
az sql server create -g $RG -n $SQL_SERVER -l $LOCATION --admin-user shopping --admin-password "$SQL_PASSWORD"
az sql server firewall-rule create -g $RG -s $SQL_SERVER -n AllowAzure --start-ip-address 0.0.0.0 --end-ip-address 0.0.0.0
az sql db create -g $RG -s $SQL_SERVER -n $DB_NAME --edition GeneralPurpose --compute-model Serverless --family Gen5 --capacity 2 --use-free-limit --free-limit-exhaustion-behavior AutoPause

# GitHub signs in to Azure (federated credential for main)
az identity federated-credential create -g $RG --identity-name $IDENTITY -n github-main-names --issuer https://token.actions.githubusercontent.com --subject repo:$GH_REPO:ref:refs/heads/main --audiences api://AzureADTokenExchange

# Sample data
DATABASE_URL="mssql+pymssql://shopping:$SQL_PASSWORD@$SQL_SERVER.database.windows.net/$DB_NAME" uv run python -m app.seed
```

---

## 🤝 Shared jobs

On top of their module, each member is responsible for one part of the shared product.

| Shared job | Responsible for | Owner |
|---|---|---|
| ✅ Continuous integration | the GitHub Actions workflow: Ruff and the tests on every pull request | Tomas M. |
| 👀 Code review | the review rules, and that every pull request is reviewed | Susana P. |
| 🐳 Containers and configuration | the Dockerfile, Docker Compose, settings from environment variables, `.env.example` | Blas G. |
| ☁️ Cloud deployment | the Azure resources, the deployment and its cost | Jose Luis S. |
| 🖥️ Frontend shell and dashboard | the common layout, navigation and the Savings Dashboard | Emile H. |
| 🐘 Database | the shared database setup, the models' common base and the sample data | Sara F. |

> With six members we cover six of the seven shared jobs. Documentation and board is
> everyone's job: each member writes the documentation of their own module and keeps their
> own issues up to date on the board.

---

## 📐 Conventions agreement

| Topic | Agreement |
|---|---|
| **Stack** | Python 3.12, FastAPI, SQLAlchemy 2, PostgreSQL, pytest, Ruff, Docker Compose, Azure. The frontend pages are static files: the API serves them in development, and in the cloud they run in their own nginx container (`app/frontend/Dockerfile`), with the API address in `config.js` (`API_BASE`). |
| **Layout** | one package per module under `app/<module>/` (`models.py`, `schemas.py`, `service.py`, `router.py`); tests in `tests/<module>/` |
| **Names** | packages and tables in lowercase plural English (`price_offers`); classes in singular CamelCase (`PriceOffer`) |
| **API** | every route under `/api/<module>`, JSON, plural nouns (`GET /api/prices/offers?product_id=12`); errors as `{"detail": "..."}` with the right status code |
| **Money** | `Decimal` in Python, `NUMERIC(12, 2)` in the database, **never a float**; every amount has a currency (`EUR` by default); amounts are strings in JSON (`"999.00"`) |
| **Dates** | timestamps in UTC as `timestamptz`, ISO 8601 in JSON (`2026-11-23T12:00:00Z`); calendar dates as `date` (`2026-11-23`) |
| **Users** | every personal record has a `user_id` that refers to `users` |
| **External data** | store data comes in through connectors in `stores`; tests and CI never call real stores, they use sample data and recorded responses |

---

## 🔀 How we work

We use **trunk-based development**: one long-lived branch (`main`) and short branches merged
within a few days, so modules are integrated continuously and conflicts stay small.

1. 🎫 **Every task is a GitHub issue**, assigned to one member, on the project board
   (*To do → In progress → In review → Done*).
2. 🌿 **One short-lived branch per issue**, named `<type>/<issue>-<short-name>`
   (`feat/12-price-history`, `docs/1-m1-readme`).
3. 🔄 **Bring `main` into your branch often** (`git pull origin main`).
4. 📬 **Small pull requests** that link their issue (`Closes #12`).
5. 👀 **Reviewed and approved by another member**, and the CI passes, before merging.
6. 🔒 **`main` is protected**: no direct pushes; merged with a **merge commit**.
7. 🏁 **Milestones are tagged** on the reviewed commit of `main` (`m1`, `m2`, …).

### 👀 Code review rules

Every pull request is reviewed and approved by **one other member** before it is merged. The author never approves or merges their own PR alone.

**Before asking for a review, the author:**

- links the issue (`Closes #12`) and explains what changed and how to try it
- keeps the PR small: one module or one task
- runs `uv run ruff check`, `uv run ruff format --check` and `uv run pytest` locally, and they pass
- commits no generated or local files (`__pycache__/`, `.db` files, `.env`, `.venv/`)

**The reviewer checks:**

| | Question |
|---|---|
| 🧩 **Scope** | Does the PR only touch its own module (`app/<module>/`, `tests/<module>/`)? Shared files (`app/main.py`, `pyproject.toml`) change only where needed. |
| 📐 **Conventions** | Routes under `/api/<module>`; money as `Decimal` / `NUMERIC(12, 2)`, returned as strings; timestamps in UTC; personal data has a `user_id`. |
| 🔗 **Boundaries** | Other modules are reached through their API, never their tables or code: references to them are plain ids, without `ForeignKey`. |
| ▶️ **It runs** | The API starts and the new endpoints work in `/docs`; from M3 on, the tests cover them and the CI is green. |

**How we review:**

- ✅ **Approve** when it is ready; 💬 **Comment** for suggestions that don't block; ❌ **Request changes** when something must be fixed before merging.
- Comments are specific and kind: say what and why, and suggest a fix.
- The author answers every comment, pushes the fixes and asks for a new review.
- Reviews are done within **24 hours** of the request.
- After approval, the **author** merges with a **merge commit**.

---

## ▶️ How to run it

You need [Docker](https://www.docker.com/products/docker-desktop/) installed.

```bash
cp .env.example .env
docker compose up --build
```

This starts the PostgreSQL database and the API. Then open:

- the app: <http://localhost:8000>
- the API documentation: <http://localhost:8000/docs>

To stop it, press `Ctrl+C`. `docker compose down` removes the containers and keeps the data; add `-v` to delete the data too.

---

## 👥 Team

| Member | Module | Shared job |
|---|---|---|
| Sara F. | 🏬 `stores` | 🐘 Database |
| Jose Luis S. | 📦 `products` | ☁️ Cloud deployment |
| Emile H. | 📈 `prices` | 🖥️ Frontend shell and dashboard |
| Blas G. | 👤 `users` | 🐳 Containers and configuration |
| Susana P. | 🛒 `baskets` | 👀 Code review |
| Tomas M. | 🧾 `purchases` | ✅ Continuous integration |

---

## 🤖 AI use acknowledgement

- **Tools used:** Cursor and Claude.
- **What for:**
  - Guidance on specific steps we were unfamiliar with, particularly around Azure setup, configuration, and troubleshooting.
  - Explanations of certain lines of code and how they fit into the overall implementation.
  - Clarifying approaches and workflows for working through Azure (deployment, compatibility, and related tasks).
- **Example prompts used:**
  - *"Walk me through the steps to configure this Azure resource — I’ve never done this before and need the process explained clearly."*
  - *"What does this block of code do, and why is it written this way?"*
  - *"I’m stuck on this Azure error / setup. Can you explain what’s going wrong and the typical way to resolve it?"*
