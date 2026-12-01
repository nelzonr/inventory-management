"""
Tests for restocking API endpoints (recommendations and restock orders).
"""
from datetime import date, datetime, timedelta

import pytest

import main


@pytest.fixture(autouse=True)
def clear_restock_orders():
    """Restock orders live in module memory; isolate each test."""
    main.restock_orders.clear()
    yield
    main.restock_orders.clear()


class TestRestockRecommendations:
    """Test suite for GET /api/restock/recommendations."""

    def test_zero_budget_returns_no_lines(self, client):
        """A zero budget cannot buy anything."""
        response = client.get("/api/restock/recommendations?budget=0")
        assert response.status_code == 200

        data = response.json()
        assert data["lines"] == []
        assert data["total_cost"] == 0
        assert data["remaining_budget"] == 0
        assert data["max_budget"] > 0

    def test_large_budget_covers_every_demand_gap(self, client):
        """With enough budget, every item with a positive gap is fully restocked."""
        max_budget = client.get("/api/restock/recommendations").json()["max_budget"]
        data = client.get(f"/api/restock/recommendations?budget={max_budget + 1000}").json()

        forecasts = client.get("/api/demand").json()
        expected = {
            f["item_sku"]: f["forecasted_demand"] - f["current_demand"]
            for f in forecasts
            if f["forecasted_demand"] > f["current_demand"]
        }
        assert {line["item_sku"]: line["quantity"] for line in data["lines"]} == expected
        assert data["total_cost"] == pytest.approx(max_budget)

    def test_items_without_gap_are_excluded(self, client):
        """Items whose forecast is not above current demand are never recommended."""
        data = client.get("/api/restock/recommendations?budget=1000000").json()
        skus = {line["item_sku"] for line in data["lines"]}
        assert "MTR-304" not in skus  # decreasing: 50 -> 35

    def test_limited_budget_respects_priority_and_budget(self, client):
        """Increasing-trend items come first and the total never exceeds the budget."""
        budget = 2000
        data = client.get(f"/api/restock/recommendations?budget={budget}").json()
        lines = data["lines"]

        assert data["total_cost"] <= budget
        assert data["remaining_budget"] == pytest.approx(budget - data["total_cost"])
        assert all(line["trend"] == "increasing" for line in lines)

        # WDG-001 (gap 150 @ 12.50 = 1875) fits fully; FLT-405 is then partial
        assert lines[0]["item_sku"] == "WDG-001"
        assert lines[0]["quantity"] == 150
        assert lines[1]["item_sku"] == "FLT-405"
        assert 0 < lines[1]["quantity"] < 150

    def test_line_totals_are_consistent(self, client):
        """Each line total equals quantity x unit cost."""
        data = client.get("/api/restock/recommendations?budget=3000").json()
        for line in data["lines"]:
            assert line["line_total"] == pytest.approx(line["quantity"] * line["unit_cost"])
        assert data["total_cost"] == pytest.approx(sum(l["line_total"] for l in data["lines"]))

    def test_exact_budget_buys_every_affordable_unit(self, client):
        """A budget equal to an exact sum of line totals is spent fully (no float drift)."""
        budget = 12.5 * 150 + 6.4 * 20  # all of WDG-001 + exactly 20 FLT-405
        data = client.get(f"/api/restock/recommendations?budget={budget}").json()
        quantities = {line["item_sku"]: line["quantity"] for line in data["lines"]}
        assert quantities["FLT-405"] == 20
        assert data["remaining_budget"] == pytest.approx(0)

    def test_cheaper_item_still_fits_after_partial(self, client):
        """After a partial line, lower-priority cheaper items keep being considered."""
        data = client.get("/api/restock/recommendations?budget=2000").json()
        skus = [line["item_sku"] for line in data["lines"]]
        # FLT-405 is partial (19 units), leaving $3.40: enough for one GSK-203 at $3.20
        assert skus == ["WDG-001", "FLT-405", "GSK-203"]
        assert data["lines"][2]["quantity"] == 1

    def test_infinite_budget_is_rejected(self, client):
        """Non-finite budgets fail validation instead of crashing."""
        response = client.get("/api/restock/recommendations?budget=inf")
        assert response.status_code == 422

    def test_negative_budget_is_rejected(self, client):
        """Negative budgets fail validation."""
        response = client.get("/api/restock/recommendations?budget=-5")
        assert response.status_code in (400, 422)


class TestRestockOrders:
    """Test suite for /api/restock-orders."""

    def test_no_orders_initially(self, client):
        """The order list starts empty."""
        response = client.get("/api/restock-orders")
        assert response.status_code == 200
        assert response.json() == []

    def test_create_order_matches_recommendation(self, client):
        """A submitted order contains the server-computed recommendation."""
        budget = 2500
        recommendation = client.get(f"/api/restock/recommendations?budget={budget}").json()

        response = client.post("/api/restock-orders", json={"budget": budget})
        assert response.status_code == 201

        order = response.json()
        assert order["order_number"] == "RST-0001"
        assert order["status"] == "Submitted"
        assert order["lines"] == recommendation["lines"]
        assert order["total_cost"] == recommendation["total_cost"]

        # Lead time is driven by the slowest item in the order
        expected_lead = max(line["lead_time_days"] for line in order["lines"])
        assert order["lead_time_days"] == expected_lead
        created = datetime.fromisoformat(order["created_date"]).date()
        assert date.fromisoformat(order["expected_delivery"]) == created + timedelta(days=expected_lead)

    def test_created_orders_are_listed_newest_first(self, client):
        """GET returns submitted orders with the most recent first."""
        client.post("/api/restock-orders", json={"budget": 500})
        client.post("/api/restock-orders", json={"budget": 1000})

        orders = client.get("/api/restock-orders").json()
        assert [o["order_number"] for o in orders] == ["RST-0002", "RST-0001"]

    def test_zero_budget_order_is_rejected(self, client):
        """Budget must be positive."""
        response = client.post("/api/restock-orders", json={"budget": 0})
        assert response.status_code in (400, 422)

    def test_budget_too_low_for_any_item(self, client):
        """A positive budget below the cheapest unit cost returns 400."""
        response = client.post("/api/restock-orders", json={"budget": 1})
        assert response.status_code == 400
        assert "detail" in response.json()
        assert client.get("/api/restock-orders").json() == []
