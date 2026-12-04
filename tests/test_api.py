"""JSON API (OpenAPI-documented) tests."""

from __future__ import annotations

from app import config


def _login(client):
    return client.post(
        "/login",
        data={
            "email": config.DEFAULT_ADMIN_EMAIL,
            "password": config.DEFAULT_ADMIN_PASSWORD,
        },
        follow_redirects=False,
    )


class TestApi:
    def test_health_is_public(self, client):
        response = client.get("/api/health")
        assert response.status_code == 200
        assert response.json()["status"] == "ok"

    def test_products_requires_login(self, client):
        response = client.get("/api/products", follow_redirects=False)
        assert response.status_code == 303
        assert "/login" in response.headers["location"]

    def test_list_products_after_login(self, client, seeded):
        assert _login(client).status_code == 303
        response = client.get("/api/products")
        assert response.status_code == 200
        body = response.json()
        assert {row["sku"] for row in body} == {"SKU-1", "SKU-2"}
        assert body[0]["category"] in {"Test Category", None}

    def test_get_one_product_and_404(self, client, seeded):
        _login(client)
        response = client.get(f"/api/products/{seeded['product'].id}")
        assert response.status_code == 200
        assert response.json()["name"] == "Widget"

        missing = client.get("/api/products/9999")
        assert missing.status_code == 404

    def test_list_customers(self, client, seeded):
        _login(client)
        response = client.get("/api/customers")
        assert response.status_code == 200
        assert response.json()[0]["name"] == "Alice"

    def test_create_invoice_via_api(self, client, seeded):
        _login(client)
        response = client.post(
            "/api/invoices",
            json={
                "customer_id": seeded["customer"].id,
                "items": [{"product_id": seeded["product"].id, "quantity": 2}],
                "discount_kind": "percentage",
                "discount_value": 10,
            },
        )
        assert response.status_code == 201
        body = response.json()
        assert body["subtotal_cents"] == 20_000
        assert body["discount_cents"] == 2_000
        assert body["total_cents"] == 18_900
        assert len(body["items"]) == 1

    def test_create_invoice_rejects_insufficient_stock(self, client, seeded):
        _login(client)
        response = client.post(
            "/api/invoices",
            json={
                "customer_id": seeded["customer"].id,
                "items": [{"product_id": seeded["product"].id, "quantity": 999}],
            },
        )
        assert response.status_code == 400

    def test_invoice_list_and_detail(self, client, seeded):
        _login(client)
        created = client.post(
            "/api/invoices",
            json={"items": [{"product_id": seeded["product"].id, "quantity": 1}]},
        )
        invoice_id = created.json()["id"]

        listing = client.get("/api/invoices")
        assert listing.status_code == 200
        assert len(listing.json()) == 1

        detail = client.get(f"/api/invoices/{invoice_id}")
        assert detail.status_code == 200
        assert detail.json()["id"] == invoice_id

        missing = client.get("/api/invoices/9999")
        assert missing.status_code == 404

    def test_report_endpoints(self, client, seeded):
        _login(client)
        client.post(
            "/api/invoices",
            json={"items": [{"product_id": seeded["product"].id, "quantity": 2}]},
        )
        summary = client.get("/api/reports/summary")
        assert summary.status_code == 200
        assert summary.json()["product_count"] == 2

        top = client.get("/api/reports/top-products?limit=5")
        assert top.status_code == 200

    def test_openapi_document(self, client):
        response = client.get("/openapi.json")
        assert response.status_code == 200
        document = response.json()
        assert document["info"]["title"] == "StockPilot API"
        assert "/api/products" in document["paths"]
        assert "/api/invoices" in document["paths"]

    def test_api_product_search(self, client, seeded):
        _login(client)
        response = client.get("/api/products?q=gad")
        assert response.status_code == 200
        assert [row["name"] for row in response.json()] == ["Gadget"]


class TestApiDocs:
    def test_swagger_ui_available(self, client):
        response = client.get("/docs")
        assert response.status_code == 200
        assert "swagger" in response.text.lower()
