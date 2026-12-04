"""Server-rendered HTML flow tests (forms, auth, roles)."""

from __future__ import annotations

import json

from app import config
from app.services.auth_service import AuthService
from app.services.sales_service import SalesService


def _login(client, email=None, password=None, follow=False):
    return client.post(
        "/login",
        data={
            "email": email or config.DEFAULT_ADMIN_EMAIL,
            "password": password or config.DEFAULT_ADMIN_PASSWORD,
        },
        follow_redirects=follow,
    )


class TestAuthFlow:
    def test_login_page(self, client):
        response = client.get("/login")
        assert response.status_code == 200
        assert "Sign in" in response.text

    def test_protected_page_redirects(self, client):
        response = client.get("/", follow_redirects=False)
        assert response.status_code == 303
        assert "/login" in response.headers["location"]

    def test_bad_login(self, client):
        response = _login(client, password="wrong")
        assert response.status_code == 401
        assert "Invalid email or password" in response.text

    def test_bad_login_does_not_start_a_session(self, client):
        _login(client, password="wrong")
        dashboard = client.get("/", follow_redirects=False)
        assert dashboard.status_code == 303
        assert "/login" in dashboard.headers["location"]

    def test_good_login_and_dashboard(self, client):
        response = _login(client)
        assert response.status_code == 303
        assert response.headers["location"] == "/"
        dashboard = client.get("/")
        assert dashboard.status_code == 200
        assert "Dashboard" in dashboard.text

    def test_logout(self, client):
        _login(client)
        response = client.post("/logout", follow_redirects=False)
        assert response.status_code == 303
        assert response.headers["location"] == "/login"
        assert client.get("/", follow_redirects=False).status_code == 303


class TestProductPages:
    def test_create_product(self, client, db):
        _login(client)
        response = client.post(
            "/products",
            data={
                "sku": "WEB-1",
                "name": "Web Widget",
                "price": "12.50",
                "cost": "9.00",
                "stock_qty": "5",
                "reorder_level": "2",
                "category_id": "",
                "supplier_id": "",
            },
            follow_redirects=True,
        )
        assert response.status_code == 200
        assert "Web Widget" in response.text

    def test_create_product_validation_error(self, client, db):
        _login(client)
        response = client.post(
            "/products",
            data={"sku": "WEB-2", "name": "Bad", "price": "-5", "cost": "0", "stock_qty": "0"},
        )
        assert response.status_code == 400
        assert "Price cannot be negative" in response.text

    def test_edit_product(self, client, seeded):
        _login(client)
        product = seeded["product"]
        response = client.post(
            f"/products/{product.id}",
            data={
                "sku": product.sku,
                "name": "Widget Pro",
                "price": "110.00",
                "cost": "70.00",
                "stock_qty": "50",
                "reorder_level": "5",
                "category_id": str(seeded["category"].id),
                "supplier_id": str(seeded["supplier"].id),
            },
            follow_redirects=True,
        )
        assert response.status_code == 200
        assert "Widget Pro" in response.text

    def test_toggle_product_admin(self, client, seeded):
        _login(client)
        product = seeded["product"]
        response = client.post(f"/products/{product.id}/toggle", follow_redirects=True)
        assert response.status_code == 200
        assert "Product status changed" in response.text

    def test_add_category_and_supplier(self, client):
        _login(client)
        client.post("/categories", data={"name": "New Cat"}, follow_redirects=True)
        client.post("/suppliers", data={"name": "New Sup"}, follow_redirects=True)
        page = client.get("/products")
        assert "New Cat" in page.text
        assert "New Sup" in page.text


class TestCustomerPages:
    def test_create_customer(self, client):
        _login(client)
        response = client.post(
            "/customers",
            data={"name": "Bob", "email": "bob@example.com", "phone": "017", "address": "Road 1"},
            follow_redirects=True,
        )
        assert response.status_code == 200
        assert "Bob" in response.text

    def test_edit_customer(self, client, seeded):
        _login(client)
        customer = seeded["customer"]
        response = client.post(
            f"/customers/{customer.id}",
            data={"name": "Alice Two", "email": "a@b.com", "phone": "018", "address": "X"},
            follow_redirects=True,
        )
        assert response.status_code == 200
        assert "Alice Two" in response.text


class TestInventoryPages:
    def test_receive_and_adjust(self, client, seeded, db):
        _login(client)
        product = seeded["product"]
        response = client.post(
            "/inventory/receive",
            data={
                "product_id": str(product.id),
                "quantity": "5",
                "supplier_id": str(seeded["supplier"].id),
                "note": "restock",
            },
            follow_redirects=True,
        )
        assert response.status_code == 200
        assert "Stock received" in response.text

        response = client.post(
            "/inventory/adjust",
            data={"product_id": str(product.id), "new_quantity": "60", "reason": "count"},
            follow_redirects=True,
        )
        assert response.status_code == 200
        assert "Stock adjusted" in response.text

    def test_receive_invalid(self, client, seeded):
        _login(client)
        response = client.post(
            "/inventory/receive",
            data={"product_id": str(seeded["product"].id), "quantity": "0"},
            follow_redirects=True,
        )
        assert response.status_code == 200
        assert "greater than zero" in response.text


class TestSalesPages:
    def test_create_sale_and_view(self, client, seeded, db):
        _login(client)
        payload = json.dumps([{"product_id": seeded["product"].id, "quantity": 2}])
        response = client.post(
            "/sales",
            data={
                "customer_id": str(seeded["customer"].id),
                "items_json": payload,
                "discount_kind": "percentage",
                "discount_value": "10",
            },
            follow_redirects=True,
        )
        assert response.status_code == 200
        assert "Invoice created" in response.text
        assert "Widget" in response.text

        invoice = SalesService(db).list_invoices()[0]
        assert invoice.total_cents == 18_900

    def test_sale_empty_cart(self, client, seeded):
        _login(client)
        response = client.post(
            "/sales",
            data={"customer_id": "", "items_json": "[]", "discount_kind": "none", "discount_value": "0"},
            follow_redirects=True,
        )
        assert response.status_code == 200
        assert "at least one item" in response.text

    def test_sale_insufficient_stock(self, client, seeded):
        _login(client)
        payload = json.dumps([{"product_id": seeded["product"].id, "quantity": 999}])
        response = client.post(
            "/sales",
            data={"customer_id": "", "items_json": payload, "discount_kind": "none", "discount_value": "0"},
            follow_redirects=True,
        )
        assert response.status_code == 200
        assert "Not enough stock" in response.text

    def test_mark_paid_and_void(self, client, seeded, db):
        _login(client)
        payload = json.dumps([{"product_id": seeded["product"].id, "quantity": 1}])
        client.post(
            "/sales",
            data={"customer_id": str(seeded["customer"].id), "items_json": payload,
                  "discount_kind": "none", "discount_value": "0"},
            follow_redirects=True,
        )
        invoice = SalesService(db).list_invoices()[0]

        paid = client.post(f"/sales/{invoice.id}/pay", follow_redirects=True)
        assert "Invoice marked paid" in paid.text

        voided = client.post(f"/sales/{invoice.id}/void", follow_redirects=True)
        assert "Invoice voided" in voided.text


class TestReportsAndAdmin:
    def test_reports_page(self, client, seeded):
        _login(client)
        response = client.get("/reports")
        assert response.status_code == 200
        assert "Best sellers" in response.text

    def test_users_page_admin(self, client):
        _login(client)
        response = client.get("/users")
        assert response.status_code == 200
        assert config.DEFAULT_ADMIN_EMAIL in response.text

    def test_create_user(self, client):
        _login(client)
        response = client.post(
            "/users",
            data={"name": "Staff One", "email": "staff1@example.com", "password": "Passw0rd", "role": "staff"},
            follow_redirects=True,
        )
        assert response.status_code == 200
        assert "staff1@example.com" in response.text

    def test_staff_cannot_access_admin_pages(self, client, db):
        AuthService(db).create_user("Staff", "staff@example.com", "Passw0rd", "staff")
        _login(client, "staff@example.com", "Passw0rd")
        response = client.get("/users")
        assert response.status_code == 403
        assert "Administrator access required" in response.text

    def test_settings_save(self, client):
        _login(client)
        response = client.post(
            "/settings",
            data={"tax_rate": "7.5", "shop_name": "My Shop"},
            follow_redirects=True,
        )
        assert response.status_code == 200
        assert "Settings saved" in response.text
        assert "My Shop" in response.text

    def test_settings_invalid_tax(self, client):
        _login(client)
        response = client.post(
            "/settings",
            data={"tax_rate": "150", "shop_name": "X"},
            follow_redirects=True,
        )
        assert response.status_code == 200
        assert "between 0 and 100" in response.text

    def test_customer_edit_missing_redirects(self, client, seeded):
        _login(client)
        page = client.get("/customers/9999/edit", follow_redirects=True)
        assert page.status_code == 200
        assert "Customer not found" in page.text
