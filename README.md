# Group-6-SMD
Group 6 of Software Management and Development: 

**Theme:** online price comparison. Shopping Detective searches several online
stores for a product and shows where it is cheapest.

# Shopping Detective

Shopping Detective is an online price comparison app. You search for a product, and it checks the prices in several online stores (Amazon, El Corte Inglés and others) and shows you where it is cheapest.

## What it does

When a user searches for a product, for example "iPhone 17", the app shows:

- the product name
- an image of the product
- the online stores that sell it
- the best price found across those stores
- a link to the store with the best price

## Example

| Search | Result |
|---|---|
| iPhone 17 | Name, image, list of stores that have it, lowest price, and a link to buy it from the cheapest one |

## Modules

Each module has one student in charge. Write your name in the "Owner" column.

| Module | What it covers | Owner |
|---|---|---|
| Data acquisition and retailer API | Getting product and price data from each store |Sara F.|
| Data processing and normalization | Cleaning the data and putting every store's format into one common format |Jose Luis S.|
| Database and data storage | Designing the database and saving products, stores and prices |Tomas M.|
| Back end and REST API | The server logic and the endpoints the front end calls |Blas G.|
| Front end and user interface | The search page, the results page and how they look |Susana P.|
| Testing and DevOps and deployment | Automated tests, build setup and putting the app online |Emile H.|

## Shared responsibilities

On top of their module, each member looks after one area that touches the whole project.

| Member | Shared responsibility |
|---|---|
| Jose Luis | API documentation and integration support |
| Sara F. | Data quality and validation across modules |
| Blas G. | Database documentation and data consistency |
| Tomas M. | Code reviews and back end integration |
| Emile H. | UI consistency and user documentation |
| Susana P. | Testing coordination and project board management |

## Project board

| To do | In progress | Done |
|---|---|---|
| 1. Implement retailer data acquisition | | |
| 2. Implement product data processing | | |
| 3. Design and implement the database | | |
| 4. Develop the back end REST API | | |
| 5. Develop the front end interface | | |
| 6. Implement testing and deployment setup | | |

When someone starts an issue, move it from "To do" to "In progress", and to "Done" when it is merged.

## How to run it

_To be filled in once the stack is decided: install steps, how to start the back end and the front end._

## Team

Sara F., Blas G., Tomas M., Emile H., Susana P., Jose Luis.

## Conventions

- **Stack**: FastAPI + SQLAlchemy + SQLite
- **Package layout**: `app/modules/<module_name>/`
- **API routes**: all under `/api/<module>/`
- **Money**: stored as `Decimal` / `Numeric(10, 2)`
- **Dates**: stored as `DateTime` with timezone

## How to start the API

```bash
uv run uvicorn app.main:app --reload

Then open [127.0.0.1/docs](http://127.0.0.1:8000/docs)