"""HTTP layer: routes, dependency wiring and error handling."""

from __future__ import annotations

import os
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator, Optional

from fastapi import Depends, FastAPI, HTTPException, Query, status

from . import __version__
from .db import ExpenseRepo, connect, init_db
from .schemas import Expense, ExpenseIn, ExpensePage, ExpensePatch, Summary

DEFAULT_DB = os.environ.get("EXPENSES_DB", "expenses.db")


def create_app(db_path: str | Path = DEFAULT_DB) -> FastAPI:
    """Application factory: tests point this at a temporary database."""
    conn: sqlite3.Connection = connect(db_path)
    init_db(conn)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        # The connection lives for the life of the app and is closed on shutdown.
        app.state.conn = conn
        try:
            yield
        finally:
            conn.close()

    app = FastAPI(
        title="expenses-api",
        version=__version__,
        description="A small expense tracking API backed by SQLite.",
        lifespan=lifespan,
    )

    def get_repo() -> ExpenseRepo:
        return ExpenseRepo(conn)

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "version": __version__}

    @app.post("/expenses", response_model=Expense, status_code=status.HTTP_201_CREATED)
    def create_expense(payload: ExpenseIn, repo: ExpenseRepo = Depends(get_repo)) -> Expense:
        row = repo.create(
            description=payload.description,
            amount_cents=payload.amount_cents,
            category=payload.category,
            spent_on=payload.spent_on.isoformat(),
        )
        return Expense(**row)

    @app.get("/expenses", response_model=ExpensePage)
    def list_expenses(
        category: Optional[str] = None,
        date_from: Optional[str] = Query(default=None, description="ISO date, inclusive"),
        date_to: Optional[str] = Query(default=None, description="ISO date, inclusive"),
        limit: int = Query(default=50, ge=1, le=200),
        offset: int = Query(default=0, ge=0),
        repo: ExpenseRepo = Depends(get_repo),
    ) -> ExpensePage:
        items, total = repo.list(
            category=category.lower() if category else None,
            date_from=date_from,
            date_to=date_to,
            limit=limit,
            offset=offset,
        )
        return ExpensePage(
            items=[Expense(**row) for row in items], total=total, limit=limit, offset=offset
        )

    @app.get("/expenses/{expense_id}", response_model=Expense)
    def get_expense(expense_id: int, repo: ExpenseRepo = Depends(get_repo)) -> Expense:
        row = repo.get(expense_id)
        if row is None:
            raise HTTPException(status_code=404, detail="expense not found")
        return Expense(**row)

    @app.patch("/expenses/{expense_id}", response_model=Expense)
    def patch_expense(
        expense_id: int, payload: ExpensePatch, repo: ExpenseRepo = Depends(get_repo)
    ) -> Expense:
        changes = payload.model_dump(exclude_unset=True)
        if "spent_on" in changes and changes["spent_on"] is not None:
            changes["spent_on"] = changes["spent_on"].isoformat()
        if "category" in changes and changes["category"] is not None:
            changes["category"] = changes["category"].strip().lower()
        row = repo.update(expense_id, changes)
        if row is None:
            raise HTTPException(status_code=404, detail="expense not found")
        return Expense(**row)

    @app.delete("/expenses/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_expense(expense_id: int, repo: ExpenseRepo = Depends(get_repo)) -> None:
        if not repo.delete(expense_id):
            raise HTTPException(status_code=404, detail="expense not found")

    @app.get("/summary", response_model=Summary)
    def summary(
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        repo: ExpenseRepo = Depends(get_repo),
    ) -> Summary:
        return Summary(**repo.summary(date_from=date_from, date_to=date_to))

    return app


app = create_app()
