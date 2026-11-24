from datetime import date, timedelta


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_create_and_read_expense(client):
    payload = {
        "description": "Notebook",
        "amount_cents": 499,
        "category": "Office",
        "spent_on": "2026-11-20",
    }
    created = client.post("/expenses", json=payload)

    assert created.status_code == 201
    body = created.json()
    assert body["id"] > 0
    assert body["category"] == "office"  # normalised to lower case
    assert body["spent_on"] == "2026-11-20"

    fetched = client.get(f"/expenses/{body['id']}")
    assert fetched.status_code == 200
    assert fetched.json() == body


def test_rejects_bad_payloads(client):
    bad_amount = client.post(
        "/expenses",
        json={"description": "Free lunch", "amount_cents": 0, "category": "food", "spent_on": "2026-11-20"},
    )
    assert bad_amount.status_code == 422

    blank_description = client.post(
        "/expenses",
        json={"description": "   ", "amount_cents": 100, "category": "food", "spent_on": "2026-11-20"},
    )
    assert blank_description.status_code == 422

    bad_date = client.post(
        "/expenses",
        json={"description": "Thing", "amount_cents": 100, "category": "food", "spent_on": "not-a-date"},
    )
    assert bad_date.status_code == 422


def test_missing_expense_is_404(client):
    assert client.get("/expenses/999").status_code == 404
    assert client.patch("/expenses/999", json={"amount_cents": 10}).status_code == 404
    assert client.delete("/expenses/999").status_code == 404


def test_list_filters_and_pagination(client, sample):
    everything = client.get("/expenses").json()
    assert everything["total"] == 3
    assert len(everything["items"]) == 3

    food = client.get("/expenses", params={"category": "food"}).json()
    assert food["total"] == 2
    assert {item["description"] for item in food["items"]} == {"Coffee beans", "Lunch"}

    november = client.get("/expenses", params={"date_from": "2026-11-01", "date_to": "2026-11-30"}).json()
    assert november["total"] == 2

    page = client.get("/expenses", params={"limit": 2, "offset": 2}).json()
    assert page["total"] == 3
    assert len(page["items"]) == 1
    assert page["limit"] == 2
    assert page["offset"] == 2


def test_patch_only_touches_given_fields(client, sample):
    target = sample[0]
    patched = client.patch(f"/expenses/{target['id']}", json={"amount_cents": 1500})

    assert patched.status_code == 200
    body = patched.json()
    assert body["amount_cents"] == 1500
    assert body["description"] == target["description"]
    assert body["category"] == target["category"]


def test_delete(client, sample):
    target = sample[1]
    assert client.delete(f"/expenses/{target['id']}").status_code == 204
    assert client.get(f"/expenses/{target['id']}").status_code == 404
    assert client.get("/expenses").json()["total"] == 2


def test_summary_totals_and_grouping(client, sample):
    summary = client.get("/summary").json()

    assert summary["total_cents"] == 1250 + 4000 + 900
    assert summary["count"] == 3

    by_category = {row["category"]: row for row in summary["by_category"]}
    assert by_category["food"]["total_cents"] == 1250 + 900
    assert by_category["food"]["count"] == 2
    assert by_category["travel"]["total_cents"] == 4000
    # biggest spend first
    assert summary["by_category"][0]["category"] == "travel"

    by_month = {row["month"]: row["total_cents"] for row in summary["by_month"]}
    assert by_month == {"2026-11": 5250, "2026-12": 900}


def test_summary_respects_date_range(client, sample):
    summary = client.get("/summary", params={"date_from": "2026-12-01"}).json()
    assert summary["total_cents"] == 900
    assert summary["count"] == 1


def test_expenses_are_isolated_per_database(tmp_path):
    from fastapi.testclient import TestClient

    from app.main import create_app

    first = TestClient(create_app(tmp_path / "a.db"))
    second = TestClient(create_app(tmp_path / "b.db"))

    first.post(
        "/expenses",
        json={"description": "Only in A", "amount_cents": 100, "category": "misc", "spent_on": "2026-11-01"},
    )

    assert first.get("/expenses").json()["total"] == 1
    assert second.get("/expenses").json()["total"] == 0
