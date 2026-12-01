"""
Tests for task and purchase order API endpoints.
"""
import pytest

import main


@pytest.fixture(autouse=True)
def reset_in_memory_state():
    """Tasks and purchase orders live in module-level lists; isolate each test."""
    saved_pos = list(main.purchase_orders)
    main.tasks.clear()
    main.task_counter = 0
    yield
    main.tasks.clear()
    main.task_counter = 0
    # purchase_orders is shared with mock_data, so mutate it in place
    main.purchase_orders[:] = saved_pos


def make_po_payload(backlog_item_id, **overrides):
    payload = {
        "backlog_item_id": backlog_item_id,
        "supplier_name": "Acme Components",
        "quantity": 50,
        "unit_cost": 12.5,
        "expected_delivery_date": "2025-12-15",
        "notes": "Rush order",
    }
    payload.update(overrides)
    return payload


@pytest.fixture
def backlog_item_id(client):
    """ID of a backlog item that exists in the mock data."""
    items = client.get("/api/backlog").json()
    assert len(items) > 0
    return items[0]["id"]


class TestTaskEndpoints:
    """Test suite for task endpoints."""

    def test_get_all_tasks_starts_empty(self, client):
        """Test that no API tasks exist before any are created."""
        response = client.get("/api/tasks")
        assert response.status_code == 200
        assert response.json() == []

    def test_create_task(self, client):
        """Test creating a task returns it as pending with a string ID."""
        response = client.post(
            "/api/tasks",
            json={"title": "Check stock", "priority": "high", "dueDate": "2025-10-08"},
        )
        assert response.status_code == 201

        task = response.json()
        assert task["id"] == "task-1"
        assert task["title"] == "Check stock"
        assert task["priority"] == "high"
        assert task["dueDate"] == "2025-10-08"
        assert task["status"] == "pending"

        assert client.get("/api/tasks").json() == [task]

    def test_create_task_invalid_priority(self, client):
        """Test that an unknown priority is rejected."""
        response = client.post(
            "/api/tasks",
            json={"title": "Check stock", "priority": "urgent", "dueDate": "2025-10-08"},
        )
        assert response.status_code == 422

    def test_create_task_empty_title(self, client):
        """Test that an empty title is rejected."""
        response = client.post("/api/tasks", json={"title": "", "dueDate": "2025-10-08"})
        assert response.status_code == 422

    def test_toggle_task(self, client):
        """Test that PATCH flips status between pending and completed."""
        task_id = client.post(
            "/api/tasks", json={"title": "Approve order", "dueDate": "2025-10-06"}
        ).json()["id"]

        first = client.patch(f"/api/tasks/{task_id}")
        assert first.status_code == 200
        assert first.json()["status"] == "completed"

        second = client.patch(f"/api/tasks/{task_id}")
        assert second.json()["status"] == "pending"

    def test_delete_task(self, client):
        """Test deleting a task removes it from the list."""
        task_id = client.post(
            "/api/tasks", json={"title": "Approve order", "dueDate": "2025-10-06"}
        ).json()["id"]

        response = client.delete(f"/api/tasks/{task_id}")
        assert response.status_code == 200
        assert response.json()["id"] == task_id
        assert client.get("/api/tasks").json() == []

    def test_task_ids_unique_after_delete(self, client):
        """Test that IDs are not reused after a deletion."""
        first = client.post("/api/tasks", json={"title": "A", "dueDate": "2025-10-06"}).json()
        client.delete(f"/api/tasks/{first['id']}")
        second = client.post("/api/tasks", json={"title": "B", "dueDate": "2025-10-06"}).json()
        assert second["id"] != first["id"]

    def test_toggle_nonexistent_task(self, client):
        """Test toggling a task that doesn't exist."""
        response = client.patch("/api/tasks/nonexistent-999")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    def test_delete_nonexistent_task(self, client):
        """Test deleting a task that doesn't exist."""
        response = client.delete("/api/tasks/nonexistent-999")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()


class TestPurchaseOrderEndpoints:
    """Test suite for purchase order endpoints."""

    def test_create_purchase_order(self, client, backlog_item_id):
        """Test creating a purchase order for a backlog item."""
        response = client.post("/api/purchase-orders", json=make_po_payload(backlog_item_id))
        assert response.status_code == 201

        po = response.json()
        assert po["id"].startswith("PO-")
        assert po["backlog_item_id"] == backlog_item_id
        assert po["supplier_name"] == "Acme Components"
        assert po["quantity"] == 50
        assert abs(po["unit_cost"] - 12.5) < 0.01
        assert po["expected_delivery_date"] == "2025-12-15"
        assert po["status"] == "Pending"
        assert "T" in po["created_date"]
        assert po["notes"] == "Rush order"

    def test_get_purchase_order_by_backlog_item(self, client, backlog_item_id):
        """Test fetching the PO linked to a backlog item."""
        created = client.post(
            "/api/purchase-orders", json=make_po_payload(backlog_item_id)
        ).json()

        response = client.get(f"/api/purchase-orders/{backlog_item_id}")
        assert response.status_code == 200
        assert response.json() == created

    def test_backlog_reflects_purchase_order(self, client, backlog_item_id):
        """Test that the backlog marks the item and links the PO ID."""
        po = client.post("/api/purchase-orders", json=make_po_payload(backlog_item_id)).json()

        items = {i["id"]: i for i in client.get("/api/backlog").json()}
        assert items[backlog_item_id]["has_purchase_order"] is True
        assert items[backlog_item_id]["purchase_order_id"] == po["id"]

        others = [i for i in items.values() if i["id"] != backlog_item_id]
        for item in others:
            assert item["purchase_order_id"] is None

    def test_create_duplicate_purchase_order(self, client, backlog_item_id):
        """Test that a second PO for the same backlog item is rejected."""
        client.post("/api/purchase-orders", json=make_po_payload(backlog_item_id))
        response = client.post("/api/purchase-orders", json=make_po_payload(backlog_item_id))
        assert response.status_code == 409

    def test_create_purchase_order_unknown_backlog_item(self, client):
        """Test that a PO for an unknown backlog item is rejected."""
        response = client.post("/api/purchase-orders", json=make_po_payload("nonexistent-999"))
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    @pytest.mark.parametrize(
        "field,value",
        [("quantity", 0), ("quantity", -5), ("unit_cost", 0), ("supplier_name", "")],
    )
    def test_create_purchase_order_invalid_values(self, client, backlog_item_id, field, value):
        """Test that non-positive quantities/costs and empty suppliers are rejected."""
        response = client.post(
            "/api/purchase-orders", json=make_po_payload(backlog_item_id, **{field: value})
        )
        assert response.status_code == 422

    def test_get_nonexistent_purchase_order(self, client):
        """Test fetching a PO for a backlog item that has none."""
        response = client.get("/api/purchase-orders/nonexistent-999")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()
