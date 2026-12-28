# expenses-api

A small REST service for tracking expenses: FastAPI on top of SQLite, with a proper repository layer, request validation, pagination, filtering and a summary endpoint that groups spending by category and by month.

No ORM, no Docker, no database server. One file of SQLite, one `uvicorn` command.

## Endpoints

| Method | Path | What it does |
| --- | --- | --- |
| `GET` | `/health` | Liveness check with the version |
| `POST` | `/expenses` | Create an expense (201, returns the row) |
| `GET` | `/expenses` | List, newest first: `category`, `date_from`, `date_to`, `limit`, `offset` |
| `GET` | `/expenses/{id}` | One expense, or 404 |
| `PATCH` | `/expenses/{id}` | Update only the fields you send |
| `DELETE` | `/expenses/{id}` | Delete, 204 on success |
| `GET` | `/summary` | Totals overall, per category and per month; accepts the same date range |

Amounts are integers in cents (`1250` = 12.50), which avoids float rounding on money. Categories are trimmed and lower-cased on the way in so `Food` and `food` group together. Interactive docs are at `/docs` while the server runs.

## Run it

```bash
pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

The database defaults to `expenses.db` in the working directory; set `EXPENSES_DB` to put it somewhere else. The schema is created on startup.

## Sample session

```
$ curl -s -X POST localhost:8000/expenses -H 'content-type: application/json' \
    -d '{"description":"Coffee beans","amount_cents":1250,"category":"Food","spent_on":"2026-11-03"}'
{
    "id": 1,
    "description": "Coffee beans",
    "amount_cents": 1250,
    "category": "food",
    "spent_on": "2026-11-03",
    "created_at": "2026-12-28 00:58:39",
    "updated_at": "2026-12-28 00:58:39"
}

$ curl -s 'localhost:8000/expenses?category=food'
{
    "items": [
        {"id": 3, "description": "Lunch", "amount_cents": 900, "category": "food", "spent_on": "2026-12-01", ...},
        {"id": 1, "description": "Coffee beans", "amount_cents": 1250, "category": "food", "spent_on": "2026-11-03", ...}
    ],
    "total": 2,
    "limit": 50,
    "offset": 0
}

$ curl -s localhost:8000/summary
{
    "total_cents": 6150,
    "count": 3,
    "by_category": [
        {"category": "travel", "total_cents": 4000, "count": 1},
        {"category": "food", "total_cents": 2150, "count": 2}
    ],
    "by_month": [
        {"month": "2026-11", "total_cents": 5250},
        {"month": "2026-12", "total_cents": 900}
    ]
}

$ curl -s -o /dev/null -w '%{http_code}\n' localhost:8000/expenses/999
404
```

## Tests

```bash
python -m pytest
```

Each test gets its own temporary SQLite file through the `create_app()` factory, so nothing leaks between runs.

```
$ python -m pytest
..........                                                               [100%]
10 passed in 0.14s
```

What the ten cover: create/read round trip, category normalisation, validation failures (zero amount, blank description, bad date), 404s on every verb, filtering by category and date range, pagination totals, PATCH leaving other fields alone, DELETE, summary arithmetic and grouping, and database isolation between app instances.

## Layout

```
app/
  main.py      routes and the create_app() factory
  db.py        schema, connection handling, ExpenseRepo (all the SQL)
  schemas.py   pydantic request/response models
tests/
  conftest.py  client and sample-data fixtures
  test_api.py  the suite
```

## Licence

MIT. See [LICENSE](LICENSE).

---

Part of my portfolio: **[7ussein-hup.github.io](https://7ussein-hup.github.io)** · all projects and their code on [GitHub](https://github.com/7ussein-hup).
