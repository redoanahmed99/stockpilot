# StockPilot — Software Engineering Project Report

**Course:** CSE 3206 — Software Engineering
**Assessment:** CO4 Reflection Essay / Lab 6
**Project:** StockPilot — Inventory & Billing for a Small Shop
**Language (specialisation):** Python
**Student:** Redoan Ahmed · **ID:** 2203092 · **Section:** B
**Repository:** <https://github.com/redoanahmed99/stockpilot>

> Every technical claim below can be demonstrated from this repository and the
> running application.

---

## Table of contents

1. [Executive summary](#1-executive-summary)
2. [Problem statement and objectives](#2-problem-statement-and-objectives)
3. [Requirements](#3-requirements)
4. [Process model](#4-process-model)
5. [System architecture](#5-system-architecture)
6. [Design patterns](#6-design-patterns)
7. [Data model](#7-data-model)
8. [UML class diagram](#8-uml-class-diagram)
9. [Key interactions](#9-key-interactions)
10. [Implementation](#10-implementation)
11. [Testing strategy and evidence](#11-testing-strategy-and-evidence)
12. [New tool: OpenAPI / Swagger](#12-new-tool-openapi--swagger)
13. [Git and GitHub workflow](#13-git-and-github-workflow)
14. [AI-use disclosure](#14-ai-use-disclosure)
15. [Learning log](#15-learning-log)
16. [Reflection](#16-reflection)
17. [Conclusion](#17-conclusion)
18. [References](#18-references)
19. [Evidence checklist](#19-evidence-checklist)

---

## 1. Executive summary

StockPilot is a small-shop inventory and billing system built as a server-rendered
Python web application. A shopkeeper can maintain a product catalogue, receive stock
from suppliers, invoice walk-in or registered customers, apply discounts, charge VAT,
and review simple sales reports. Two roles (Admin, Staff) are enforced on the server.

The system is deliberately small enough to demonstrate engineering discipline rather
than feature volume. It uses a layered architecture (routers → services → repositories →
ORM), five design patterns across three categories, a persistent SQLite database, a
test suite of 140 automated tests at 94% statement coverage, mocked external boundaries,
an auto-generated OpenAPI/Swagger interface (the new tool), and a GitHub feature-branch
workflow with pull-request reviews and a resolved merge conflict.

The core engineering idea is that **money and stock are business invariants**, so they
live behind services and strategies rather than in route handlers. Everything else —
templates, the JSON API, reports — reads from that single source of truth.

---

## 2. Problem statement and objectives

### 2.1 The problem

A neighbourhood shop in Bangladesh typically tracks stock in a paper ledger and bills
customers on handwritten slips. This causes four recurring problems:

1. **Stock drift** — nobody knows the real quantity until a physical count, so popular
   items sell out silently.
2. **Billing errors** — discounts and VAT are calculated by hand and applied inconsistently.
3. **No history** — there is no reliable record of what was sold, to whom, or by whom.
4. **No insight** — the owner cannot answer "what sells best?" or "what should I reorder?"

### 2.2 Objectives

| # | Objective | Success criterion |
| --- | --- | --- |
| O1 | Replace the paper ledger with persistent records | Data survives restart in SQLite |
| O2 | Keep stock accurate through every sale and delivery | Stock changes only via recorded movements |
| O3 | Bill correctly with discounts and VAT | Totals are reproducible and unit-tested |
| O4 | Separate admin and staff capabilities | Staff blocked from admin pages (403) |
| O5 | Give the owner basic insight | Dashboard + reports render real aggregates |
| O6 | Build it in a way that can grow | Layered code + patterns + documented API |

### 2.3 Non-goals (explicit scope boundaries)

- No multi-branch/multi-tenant support.
- No payment-gateway integration (invoices are marked paid/unpaid manually).
- No barcode hardware or mobile app.
- No accounting-grade double-entry ledger.

Naming these up front keeps the design honest: the prototype demonstrates the SDLC and
patterns, not a commercial ERP.

---

## 3. Requirements

### 3.1 Functional requirements

| ID | Requirement | Module |
| --- | --- | --- |
| FR-1 | Users can log in and out; passwords are hashed | Auth |
| FR-2 | Admin can create users and change roles/active state | Auth |
| FR-3 | Staff cannot reach admin-only pages | Auth |
| FR-4 | CRUD products with unique SKU, price, cost, stock, reorder level | Products |
| FR-5 | Manage categories and suppliers | Products |
| FR-6 | Receive stock against a supplier | Inventory |
| FR-7 | Adjust stock manually with a reason | Inventory |
| FR-8 | Record every stock change as a movement | Inventory |
| FR-9 | CRUD customers with search | Customers |
| FR-10 | Create an invoice from a cart of products | Sales |
| FR-11 | Reject a sale if stock is insufficient | Sales |
| FR-12 | Apply none/percentage/flat/seasonal discounts | Sales |
| FR-13 | Apply a configurable VAT rate | Sales |
| FR-14 | Mark invoices paid or void (void restores stock) | Sales |
| FR-15 | Dashboard KPIs and recent activity | Reports |
| FR-16 | Revenue-over-time, top products, sales by category, low stock | Reports |
| FR-17 | Low-stock notifications | Reports/Events |
| FR-18 | JSON API with interactive documentation | API |

### 3.2 Non-functional requirements

| ID | Requirement | How it is met |
| --- | --- | --- |
| NFR-1 | **Correctness of money** | Integer cents everywhere; half-up rounding via `Decimal` |
| NFR-2 | **Security** | bcrypt hashes, signed HttpOnly-style session cookie, server-side role checks |
| NFR-3 | **Testability** | Layered services + repository fakes + in-memory SQLite fixture |
| NFR-4 | **Extensibility** | Strategy for discounts, Factory for documents, Repository for queries |
| NFR-5 | **Usability** | Responsive Tailwind UI, inline validation messages |
| NFR-6 | **Maintainability** | ruff-clean, typed models, single-responsibility modules |
| NFR-7 | **Portability** | Pure Python + SQLite; runs on Windows/macOS/Linux |
| NFR-8 | **Observability** | Domain events + stock-movement audit trail |

### 3.3 User stories (sample)

- *As a shopkeeper,* I want to add a product with a price and stock so I can sell it.
- *As a shopkeeper,* I want to be warned when stock is low so I can reorder in time.
- *As a cashier,* I want to build an invoice and apply a discount so billing is fast.
- *As an owner,* I want daily revenue and best sellers so I know what to stock.
- *As an administrator,* I want to disable a staff account so access can be revoked.

### 3.4 Requirements traceability (excerpt)

| Requirement | Implementation | Test evidence |
| --- | --- | --- |
| FR-10/11 | `SalesService.create_invoice` | `test_inventory_sales.py::TestSales` |
| FR-12 | `patterns/strategies.py` | `test_money_strategies.py` |
| FR-13 | `SettingRepository`, `percent_of_cents` | `TestSales::test_invoice_totals_with_default_tax` |
| FR-3 | `security.require_admin`, 403 handler | `test_web.py::test_staff_cannot_access_admin_pages` |
| FR-16 | `ReportService` | `test_reports.py` |
| FR-18 | `routers/api.py` | `test_api.py` |

---

## 4. Process model

### 4.1 Chosen model: Incremental delivery with short Agile iterations

I chose **incremental development organised as short (1–2 day) Agile iterations**, with a
thin vertical slice delivered each time:

1. **Auth + shell** — login, sessions, base layout (walking skeleton).
2. **Catalog** — products, categories, suppliers.
3. **Inventory** — receive/adjust + movement history + low-stock events.
4. **Sales** — cart, strategies, VAT, paid/void.
5. **Customers + Reports + API** — complete the loop.
6. **Hardening** — tests, CI, E2E, docs.

**Justification.**

- The assignment mandates a **full SDLC** and an **extensible, working prototype** in a
  short timeframe. Incremental delivery guarantees a demoable system after every
  iteration instead of a big-bang integration at the end.
- Requirements were only partly knowable up front (e.g. the exact discount model, VAT
  default, roles). Short iterations let me confirm decisions early and cheaply.
- Each slice is independently testable, which directly supports the TDD requirement:
  the service layer stabilised before the UI was built on top.
- A feature-branch Git workflow maps naturally onto iterations, producing the required
  branch/PR/conflict evidence.

**Rejected alternative: Waterfall.** Waterfall assumes stable, fully specified
requirements and delivers value only at the end. For a solo, time-boxed coursework
prototype with evolving requirements this is high-risk; a late integration failure
would leave nothing demoable. It also produces weak evidence of iterative review.

**Rejected alternative: pure Big-Bang / ad-hoc coding.** Fastest to start, but no
traceable design, no review gate, and no safe way to add the required patterns. It would
fail the "extensible" and "≥3 patterns" criteria.

### 4.2 Artefacts produced per phase

| Phase | Artefacts |
| --- | --- |
| Requirements | This report §2–3, user stories, traceability |
| Analysis/Design | ERD, UML class diagram, sequence diagrams, pattern rationale |
| Implementation | Feature branches, commits, PRs |
| Testing | pytest suite, coverage, Selenium smoke |
| Deployment/Ops | CI workflow, README, seed script |
| Reflection | Learning log, reflection essay, viva sheet |

---

## 5. System architecture

### 5.1 Layered architecture

```mermaid
flowchart TD
    B[Browser] -->|HTTP| R[FastAPI Routers]
    R --> T[Jinja2 Templates / Pydantic Schemas]
    R --> S[Service Layer]
    S --> P[Patterns: Strategy / Factory / Observer]
    S --> RP[Repositories]
    RP --> ORM[SQLAlchemy ORM]
    ORM --> DB[(SQLite)]
    S -.->|publish| E[EventBus]
    E -.->|notify| O[Observers]
    O --> RP
```

**Rules that keep the layers clean:**

- Routers never write SQL and never compute money; they translate HTTP ↔ services.
- Services never import routers or templates; they raise domain errors.
- Repositories own all SQL and return ORM objects/lists.
- Cross-cutting events flow through the `EventBus`, not direct imports.

### 5.2 Request lifecycle (example: create sale)

1. `POST /sales` hits `routers/sales.py`, which parses the cart JSON.
2. It calls `SalesService.create_invoice(...)`.
3. The service validates stock, prices lines through `DocumentFactory`, computes the
   discount via a **Strategy**, reads the VAT rate from settings, and writes the invoice,
   items, and stock movements in one transaction.
4. After commit it publishes `sale.completed` and (if needed) `stock.low` on the `EventBus`.
5. An observer persists a `Notification` for low stock; another logs the sale.
6. The router redirects to the invoice.

### 5.3 Deployment view

```mermaid
flowchart LR
    U[User browser] -->|127.0.0.1:8000| A[Uvicorn + FastAPI]
    A --> Q[(stockpilot.db SQLite file)]
    A --> S[Static files: CSS/JS]
    A --> D[OpenAPI / Swagger UI /docs]
```

Single-process, single-file database: appropriate for a shop-scale prototype and easy to
demonstrate. The repository/service boundary means swapping SQLite for PostgreSQL later
is a configuration change, not a rewrite.

---

## 6. Design patterns

The brief requires **at least three patterns from at least two categories**, each with the
**problem** it solves and **one rejected alternative**. StockPilot implements five across
three categories.

### 6.1 Singleton — Creational

**Where:** `app/db.py` (`Database.instance()`), `app/events.py` (`EventBus.instance()`).

**Problem.** Creating an engine per request would exhaust connections and break SQLite's
threading guarantees; creating multiple event buses would split subscribers so some
notifications silently never fire. The process needs exactly one of each.

**Solution.** A lazily-initialised, thread-safe singleton guarded by a lock, with a
`configure()` hook for tests and a `reset()` hook for teardown. Services receive sessions
from the singleton factory; they never build engines.

**Rejected alternative: global module variables initialised at import time.** Simpler,
but hard to override in tests, impossible to reset between tests, and it eagerly opens
connections even for scripts that don't need them. The locked accessor is explicit and
test-friendly.

**Trade-off.** Singletons introduce hidden global state. I mitigate this by injecting the
`EventBus` into services (`bus=` parameter) so tests can pass a fresh bus.

### 6.2 Factory — Creational

**Where:** `app/patterns/factory.py` (`DocumentFactory`).

**Problem.** Invoices, invoice line items, and stock movements have construction rules
(positive quantity, non-negative price, line-total = price × quantity, consistent
movement metadata). If every route and service builds them inline, these rules drift.

**Solution.** `DocumentFactory` exposes `make_line_item`, `make_invoice`, and
`make_stock_movement`. `make_line_item` returns an immutable `LineItemDraft` after
validation, so pricing errors are caught before persistence.

**Rejected alternative: constructors with validation inside the ORM models.** It couples
construction rules to the persistence layer and makes the models heavier; the factory keeps
validation explicit and the ORM models declarative.

### 6.3 Repository — Structural

**Where:** `app/patterns/repositories.py`.

**Problem.** Services should express business rules, not SQL. Embedding queries in
services makes them hard to unit-test and duplicates query logic across routes.

**Solution.** A generic `BaseRepository[T]` with `get/add/list/count`, specialised
repositories (`ProductRepository.search`, `InvoiceRepository.next_number`,
`NotificationRepository.mark_all_read`, etc.). Services depend on repositories, so a test
can substitute a fake.

**Rejected alternative: Active Record (models save themselves).** Convenient, but it
spreads query knowledge across the domain and makes it hard to test business logic without
a database. The repository boundary keeps SQL in one place.

### 6.4 Observer — Behavioural

**Where:** `app/events.py` + `app/observers.py`.

**Problem.** When a sale completes or stock drops low, several independent things should
happen: log it, create a notification, maybe email later. If `SalesService` calls each of
these directly, every new reaction edits core sales code (violating Open/Closed).

**Solution.** Services publish domain events (`sale.completed`, `stock.low`). Concrete
observers subscribe at startup: `build_low_stock_handler` persists a `Notification`, and
`build_sale_logger` writes a structured log line. Adding a new reaction means adding a
subscriber, not touching sales logic.

**Rejected alternative: direct method calls inside the service.** Simplest to trace, but
it couples the sales transaction to notification persistence and logging, makes failures
cascade, and forces edits for every new listener. The event bus keeps the core transaction
focused.

**Trade-off.** Synchronous events can slow the request and can fail after commit. For this
scale that is acceptable; an async queue is noted as future work, not pretended to exist.

### 6.5 Strategy — Behavioural

**Where:** `app/patterns/strategies.py`.

**Problem.** Discounts come in several forms: none, percentage, flat amount, seasonal
percentage. A naive `if kind == ...` chain in the sales service grows with every promotion
and mixes policy with pricing.

**Solution.** A `DiscountStrategy` interface with `NoDiscount`, `PercentageDiscount`,
`FlatDiscount`, and `SeasonalDiscount` (a subclass of percentage). `get_discount_strategy`
maps the stored kind to an object. The sales service simply asks the strategy for a
discount in cents, then caps it at the subtotal.

**Rejected alternative: a single function with a long `if/elif` chain.** Works initially,
but violates Open/Closed, duplicates rounding logic, and is harder to test per rule. The
Strategy makes each rule a small, independently testable unit.

### 6.6 Pattern summary

| Pattern | Category | File | Key benefit |
| --- | --- | --- | --- |
| Singleton | Creational | `db.py`, `events.py` | One engine / one bus |
| Factory | Creational | `patterns/factory.py` | Validated document construction |
| Repository | Structural | `patterns/repositories.py` | SQL isolated, services testable |
| Observer | Behavioural | `events.py`, `observers.py` | Decoupled reactions |
| Strategy | Behavioural | `patterns/strategies.py` | Extensible discount policy |

---

## 7. Data model

### 7.1 Entity-relationship diagram

```mermaid
erDiagram
    USER ||--o{ INVOICE : creates
    CUSTOMER ||--o{ INVOICE : receives
    INVOICE ||--|{ INVOICE_ITEM : contains
    PRODUCT ||--o{ INVOICE_ITEM : "sold as"
    CATEGORY ||--o{ PRODUCT : groups
    SUPPLIER ||--o{ PRODUCT : supplies
    PRODUCT ||--o{ STOCK_MOVEMENT : "tracked by"
    USER ||--o{ STOCK_MOVEMENT : records

    USER {
        int id PK
        string name
        string email UK
        string password_hash
        string role
        bool is_active
    }
    CATEGORY {
        int id PK
        string name UK
        string description
    }
    SUPPLIER {
        int id PK
        string name
        string contact_person
        string phone
        string email
    }
    PRODUCT {
        int id PK
        string sku UK
        string name
        int category_id FK
        int supplier_id FK
        int price_cents
        int cost_cents
        int stock_qty
        int reorder_level
        bool is_active
    }
    CUSTOMER {
        int id PK
        string name
        string email
        string phone
    }
    INVOICE {
        int id PK
        string number UK
        int customer_id FK
        int created_by_id FK
        string status
        int subtotal_cents
        int discount_cents
        int tax_cents
        int total_cents
        string discount_kind
        float discount_value
        datetime paid_at
    }
    INVOICE_ITEM {
        int id PK
        int invoice_id FK
        int product_id FK
        string description
        int unit_price_cents
        int quantity
        int line_total_cents
    }
    STOCK_MOVEMENT {
        int id PK
        int product_id FK
        int quantity_delta
        string movement_type
        string reason
        string reference
        int created_by_id FK
    }
    NOTIFICATION {
        int id PK
        string message
        string level
        bool is_read
    }
    SETTING {
        string key PK
        string value
    }
```

### 7.2 Invariants

1. **Money is integer cents.** `price_cents`, `total_cents`, etc. are `int`. Formatting to
   `৳` happens only in the presentation layer (`templating.money`).
2. **Line total = unit price × quantity.** Enforced by `DocumentFactory.make_line_item`.
3. **Total = subtotal − discount + tax.** Enforced in `SalesService.create_invoice`.
4. **Stock never goes negative through a sale.** Validated before persistence; the whole
   transaction rolls back on `InsufficientStock`.
5. **Every stock change is auditable.** Sells, receives, adjusts and voids each write a
   `StockMovement`.
6. **Void restores stock.** `void_invoice` reverses each line and records `void` movements.
7. **Discount capped at subtotal.** Every strategy and the service cap the discount so the
   taxable amount cannot go negative.

---

## 8. UML class diagram

```mermaid
classDiagram
    class Database {
        -Database _instance
        -Lock _lock
        +engine
        +SessionLocal
        +instance() Database
        +configure(url) Database
        +reset() void
        +create_all() void
        +session() Session
    }

    class EventBus {
        -EventBus _instance
        -dict~str,list~ _subscribers
        +instance() EventBus
        +subscribe(name, handler) void
        +unsubscribe(name, handler) void
        +publish(event) void
        +emit(name, **payload) Event
    }

    class DocumentFactory {
        +make_line_item(product, qty, price) LineItemDraft
        +make_invoice(...) Invoice
        +make_stock_movement(...) StockMovement
    }

    class DiscountStrategy {
        <<interface>>
        +discount_cents(subtotal) int
        +describe() str
    }
    class NoDiscount
    class PercentageDiscount
    class FlatDiscount
    class SeasonalDiscount

    class BaseRepository~T~ {
        +db Session
        +get(id) T
        +list() list~T~
        +add(obj) T
        +count() int
        +delete(obj) void
    }
    class ProductRepository {
        +search(term, include_inactive, category_id) list
        +find_by_sku(sku) Product
        +low_stock() list
    }
    class InvoiceRepository {
        +next_number() str
        +paid_total_cents() int
        +list_recent(limit) list
    }
    class UserRepository
    class CustomerRepository
    class NotificationRepository
    class SettingRepository

    class SalesService {
        -Session db
        -EventBus bus
        +create_invoice(customer_id, items, discount_kind, discount_value, user_id) Invoice
        +mark_paid(invoice_id) Invoice
        +void_invoice(invoice_id, user_id) Invoice
        +get_invoice(id) Invoice
    }
    class InventoryService {
        +receive_stock(product_id, qty, supplier_id, note, user_id) StockMovement
        +adjust_stock(product_id, new_qty, reason, user_id) StockMovement
        +recent_movements() list
    }
    class ReportService {
        +summary() dict
        +revenue_by_day(days) list
        +top_products(limit) list
        +sales_by_category() list
    }
    class CatalogService
    class CustomerService
    class AuthService

    class Invoice {
        +int id
        +str number
        +str status
        +int subtotal_cents
        +int discount_cents
        +int tax_cents
        +int total_cents
        +list~InvoiceItem~ items
    }
    class InvoiceItem
    class Product
    class User
    class Customer
    class StockMovement

    Database ..> BaseRepository : provides Session
    BaseRepository <|-- ProductRepository
    BaseRepository <|-- InvoiceRepository
    BaseRepository <|-- UserRepository
    BaseRepository <|-- CustomerRepository
    BaseRepository <|-- NotificationRepository
    BaseRepository <|-- SettingRepository

    DiscountStrategy <|-- NoDiscount
    DiscountStrategy <|-- PercentageDiscount
    DiscountStrategy <|-- FlatDiscount
    PercentageDiscount <|-- SeasonalDiscount

    SalesService --> DocumentFactory : uses
    SalesService --> DiscountStrategy : uses
    SalesService --> InvoiceRepository
    SalesService --> ProductRepository
    SalesService --> EventBus : publishes
    InventoryService --> ProductRepository
    InventoryService --> EventBus : publishes
    ReportService --> InvoiceRepository
    ReportService --> ProductRepository

    Invoice "1" *-- "many" InvoiceItem
    Invoice --> Customer
    Invoice --> User
    InvoiceItem --> Product
    Product --> StockMovement
```

---

## 9. Key interactions

### 9.1 Sequence: creating an invoice

```mermaid
sequenceDiagram
    actor U as Staff
    participant R as SalesRouter
    participant S as SalesService
    participant F as DocumentFactory
    participant D as DiscountStrategy
    participant DB as Database
    participant B as EventBus

    U->>R: POST /sales (items, discount)
    R->>S: create_invoice(...)
    S->>DB: load products + customer
    S->>S: validate stock / active / quantity
    S->>F: make_line_item(product, qty)
    F-->>S: LineItemDraft
    S->>D: discount_cents(subtotal)
    D-->>S: discount (capped at subtotal)
    S->>S: tax = percent_of_cents(subtotal - discount, VAT)
    S->>DB: persist Invoice + Items + StockMovements (commit)
    S->>B: emit sale.completed
    S->>B: emit stock.low (if reorder threshold crossed)
    S-->>R: Invoice
    R-->>U: 303 → /sales/{id}?ok=Invoice created
```

### 9.2 Sequence: low-stock observer

```mermaid
sequenceDiagram
    participant S as InventoryService / SalesService
    participant B as EventBus
    participant H as LowStockHandler
    participant DB as Database

    S->>B: emit stock.low(product_id, name, qty, reorder)
    B->>H: handle(event)
    H->>DB: insert Notification(level="warning")
    DB-->>H: ok
    Note over H: Dashboard shows the alert.<br/>No sales code knows about notifications.
```

### 9.3 State: invoice lifecycle

```mermaid
stateDiagram-v2
    [*] --> unpaid: create invoice
    unpaid --> paid: mark_paid
    unpaid --> void: void (stock restored)
    paid --> void: void (stock restored)
    paid --> [*]
    void --> [*]
```

---

## 10. Implementation

### 10.1 Module-by-module summary

| Module | Key files | Notable behaviour |
| --- | --- | --- |
| Auth & Users | `routers/auth.py`, `routers/users.py`, `services/auth_service.py`, `security.py` | bcrypt hashes; signed session cookie; admin-only guards; self-disable prevented in UI |
| Products & Categories | `routers/products.py`, `services/catalog_service.py` | SKU uniqueness; price/cost validation; activate/deactivate; category & supplier creation |
| Inventory & Suppliers | `routers/inventory.py`, `services/inventory_service.py` | receive vs adjust semantics; movement audit; low-stock event on crossing threshold |
| Customers | `routers/customers.py`, `services/customer_service.py` | search by name/email/phone; optional contact fields |
| Sales & Invoicing | `routers/sales.py`, `services/sales_service.py`, `static/js/sales.js` | server-authoritative cart; strategies; VAT; void restores stock |
| Dashboard & Reports | `routers/dashboard.py`, `routers/reports.py`, `services/report_service.py` | KPIs; revenue series; best sellers; category mix; notifications |
| JSON API | `routers/api.py`, `schemas.py` | Pydantic request/response models; OpenAPI docs |

### 10.2 Notable implementation decisions

- **Money is never a float in storage.** Parsing uses `Decimal` and `ROUND_HALF_UP`, so
  `৳199.99 × 2` behaves predictably. Floats appear only in the DTO for `discount_value`.
- **The cart is server-authoritative.** The browser posts only `product_id` and
  `quantity`; the server re-reads the price, re-checks stock, and recomputes tax. The
  client-side preview is a convenience, not a source of truth.
- **Transactions are atomic.** Invoice + items + stock movements commit together; a
  failing line leaves no partial invoice (verified by
  `test_insufficient_stock_rolls_back`).
- **Voiding is a reversal, not a delete.** It restores stock and writes `void` movements,
  preserving history — important for an audit trail.
- **Events are explicit.** Low-stock notifications are an observer concern; the sales
  transaction stays focused.

### 10.3 Screens (for the live demo)

1. Login → dashboard KPIs and revenue bars.
2. Products list → add a product → inventory receive/adjust.
3. New sale → add items → apply a percentage discount → invoice detail.
4. Mark paid → reports update (revenue, best sellers).
5. `/docs` → try `GET /api/products` from Swagger.

The application screens (01–08) are committed in `docs/screenshots/` and can be regenerated
with `python scripts/capture_screenshots.py`. The GitHub UI evidence (09–10) is captured from
the Actions tab and PR threads #10 and #8.

| Dashboard | New sale with a 10% discount |
| --- | --- |
| ![Dashboard](screenshots/02-dashboard.png) | ![New sale](screenshots/05-sale-new.png) |

| Reports | Swagger UI |
| --- | --- |
| ![Reports](screenshots/07-reports.png) | ![Swagger](screenshots/08-swagger.png) |

---

## 11. Testing strategy and evidence

### 11.1 Approach: TDD with a test pyramid

The service layer was written test-first: each rule (stock validation, discount math, tax,
void reversal) got a failing test before implementation. The suite is organised in layers:

| Layer | Files | Purpose |
| --- | --- | --- |
| Unit | `test_money_strategies.py`, `test_patterns.py` | Pure logic: money parsing, strategies, factory, event bus |
| Service/integration | `test_auth.py`, `test_catalog.py`, `test_inventory_sales.py`, `test_reports.py` | Business rules against in-memory SQLite |
| API/contract | `test_api.py` | JSON endpoints + OpenAPI schema |
| Web/UI flow | `test_web.py` | Real HTML forms, sessions, roles, redirects |
| End-to-end | `scripts/e2e_smoke.py` | Real browser: login → add product → sale → logout |

### 11.2 Fixtures and isolation

`tests/conftest.py` provides a fresh in-memory SQLite database per test via
`Database.configure("sqlite://")`, seeds the default admin/settings, resets the
`EventBus`, and overrides the `get_db` dependency. This makes every test independent
and fast (the whole suite runs in seconds).

### 11.3 Mocks and stubs for external dependencies

- **Event bus injection.** Services accept `bus=EventBus()`; tests subscribe fakes and
  assert events without touching global state.
- **Repository fakes.** Because services depend on repository objects, a fake can replace
  SQL for a focused unit test.
- **Browser boundary.** Selenium is isolated in `scripts/e2e_smoke.py`, gated so the fast
  suite never depends on a browser; CI runs it in a separate job.
- **No real email/payment.** These are non-goals; the observer seam is where such an
  integration would attach, which is itself the design argument.

### 11.4 Coverage summary (measured, not estimated)

```
Name                                   Stmts   Miss Branch BrPart  Cover
-----------------------------------------------------------------------
TOTAL                                   1430     81    194     16    94%
```

| Metric | Result | Brief target |
| --- | --- | --- |
| Statement coverage | **94%** | ≥ 85% |
| Branch coverage | **92%** (178/194) | ≥ 70% |
| Tests | **140 passed** | — |
| Lint | ruff: All checks passed | clean |
| E2E smoke | PASSED | passes |

High-coverage areas include all services (catalog 100%, inventory 100%, sales 97%),
strategies/factory (100%), the JSON API (100%), and the domain models. The lowest modules
are UI routers whose error branches are difficult to trigger through valid forms; their
core paths are covered by `test_web.py`.

### 11.5 What is deliberately *not* tested

- Real payment settlement (out of scope).
- Tailwind CDN availability (external).
- Load/performance characteristics (prototype scale).

Stating this is part of honest test reporting: coverage is not a claim of correctness for
unimplemented features.

---

## 12. New tool: OpenAPI / Swagger

**Chosen tool:** **OpenAPI 3 with Swagger UI**, generated automatically by FastAPI.

**Why it qualifies.** The sessional covered Selenium, CI and Git; OpenAPI/Swagger is a
distinct tool. It is not a testing library or a VCS — it is an API description standard
with an interactive client.

**What it does in StockPilot.**

- FastAPI derives an OpenAPI 3 document from the route signatures and Pydantic models in
  `app/schemas.py`.
- `/docs` serves Swagger UI, `/redoc` serves ReDoc, and `/openapi.json` serves the raw
  contract.
- The JSON endpoints (`/api/products`, `/api/customers`, `/api/invoices`,
  `/api/reports/*`) are documented with request/response schemas and status codes.
- A developer can click **Try it out**, and because the endpoints reuse the browser
  session, an authenticated session lets them execute calls live.

**Evidence.** `test_api.py::TestApi::test_openapi_document` asserts the schema title and
that `/api/products` and `/api/invoices` appear in `paths`. The Settings page links to all
three documentation URLs.

**Learning value.** I learned how a framework can keep implementation and contract in
sync, why typed request/response models matter, and how interactive docs shorten the
feedback loop during a demo.

---

## 13. Git and GitHub workflow

The project uses **feature branches + pull requests + Conventional Commits**. The full
command-by-command walkthrough (including the required accepted review, revised review,
and merge conflict) is in [`docs/GIT_WORKFLOW.md`](docs/GIT_WORKFLOW.md). Summary of the
branch model:

```
main            ●──────●────────────●──────────────●
                 \      \            \              \
feature/auth      ●──●   \            \              \
feature/catalog           ●──●──●      \              \
feature/sales                      ●──●──●           \
fix/stock-rollback                          ●──●       \
docs/report                                          ●──●
```

**Conventions.**

- Branch names: `feature/<scope>`, `fix/<scope>`, `docs/<scope>`, `test/<scope>`.
- Commit messages: `feat: ...`, `fix: ...`, `test: ...`, `docs: ...`, `refactor: ...`.
- Every PR: description, linked requirement, test evidence, and at least one review.
- CI must be green before merge; merges use squash or merge commits consistently.

**Required review evidence (to be executed by the student).**

1. **Accepted review** — a reviewer comment that leads to a merged improvement.
2. **Rejected/revised review** — a suggestion that is discussed and either rejected with a
   reason or revised before merge.
3. **Merge conflict** — a real conflict (e.g. two branches editing the same template) with
   a resolution note in the PR/commit message.

> These artefacts must be created by the student on GitHub; they cannot be fabricated by
> an AI. `docs/GIT_WORKFLOW.md` provides the exact sequence to produce them.

---

## 14. AI-use disclosure

**Tools used.** An AI coding assistant was used for boilerplate scaffolding, drafting
documentation, and suggesting test cases. It was also used as a review aid to spot edge
cases (e.g. discount capping, void stock restoration).

**How outputs were handled.** Every generated file was read, run, and edited. The test
suite was executed locally; failures were diagnosed and fixed. Design decisions (patterns,
schema, money representation, roles) were made deliberately and are documented with
rationale.

**What the student must be able to do in the viva.** Explain any file on request, justify
each pattern and its rejected alternative, reproduce a bug fix, and describe the Git
history. If the student cannot explain a piece, that piece should be rewritten or removed
before submission.

**Integrity note.** AI must not be used to fabricate commit history. The repository's history
is real: every commit, branch, pull request, review thread and merge is an actual GitHub
object that can be inspected.

**Git/GitHub execution disclosure.** At the student's explicit request, the final Git workflow
(branching, commits, pull requests, the two review threads, the merge-conflict resolution and
the `v1.0.0` release) was executed with AI assistance. The student chose the workflow, the
review scenarios and the resolutions, and must be able to walk through the branch graph,
reviews and conflict in the viva. If the course requires the Git evidence to be typed
personally, re-run the steps in `docs/GIT_WORKFLOW.md` from a fork; this disclosure is kept so
the submission is not misrepresented as unaided work.

---

## 15. Learning log

| Date | Activity | What I learned |
| --- | --- | --- |
| Phase 1 | Requirements & scope | Naming non-goals early prevents scope creep and makes the design defensible. |
| Phase 1 | Choosing a process model | Incremental delivery fits uncertain, time-boxed work better than Waterfall. |
| Phase 2 | Money modelling | Integer cents + `Decimal` rounding eliminates a whole class of billing bugs. |
| Phase 2 | Strategy pattern | Discount rules become independently testable; the service stops branching. |
| Phase 3 | Repository layer | Moving SQL out of services made unit tests trivial and readable. |
| Phase 3 | Observer pattern | Events decouple notifications from the sales transaction, but synchronous events have failure-mode trade-offs. |
| Phase 4 | TDD | Writing the stock-rollback test first exposed a missing `commit` boundary. |
| Phase 4 | Coverage vs correctness | 94% coverage still leaves UI error paths and out-of-scope features untested; coverage is a tool, not a proof. |
| Phase 5 | OpenAPI | Typed schemas keep docs and implementation aligned and speed up manual testing. |
| Phase 5 | Selenium | Browser automation is valuable but brittle; scoping selectors to forms fixed a real bug where the sidebar logout button was clicked instead of the form submit. |
| Phase 6 | CI and docs | A green pipeline plus a clear README is part of the deliverable, not an afterthought. |

---

## 16. Reflection

The full 500–700 word reflection essay is in [`docs/REFLECTION.md`](docs/REFLECTION.md).
It focuses on the gap between "it works" and "it is engineered", the cost of global state,
and what the patterns changed about how I reason about change.

---

## 17. Conclusion

StockPilot meets the brief: it covers the full SDLC, implements six functional modules with
persistent storage, uses five design patterns across three categories (each with a rejected
alternative), is developed test-first with mocked external boundaries and measured
coverage, uses a real feature-branch/PR/conflict Git workflow, and introduces OpenAPI/Swagger
as a new tool. The most valuable outcome is not the feature list but the discipline: money
and stock invariants are enforced in one place, change is absorbed by seams (Strategy,
Repository, Observer), and the system can be demonstrated and defended end to end.

---

## 18. References

1. Gamma, E., Helm, R., Johnson, R., & Vlissides, J. (1994). *Design Patterns: Elements of
   Reusable Object-Oriented Software*. Addison-Wesley.
2. Fowler, M. (2002). *Patterns of Enterprise Application Architecture*. Addison-Wesley.
3. FastAPI documentation — <https://fastapi.tiangolo.com/>
4. SQLAlchemy 2.0 documentation — <https://docs.sqlalchemy.org/>
5. OpenAPI Specification 3.1 — <https://spec.openapis.org/oas/latest.html>
6. pytest documentation — <https://docs.pytest.org/>
7. Selenium documentation — <https://www.selenium.dev/documentation/>
8. Beck, K. (2002). *Test-Driven Development: By Example*. Addison-Wesley.
9. Sommerville, I. (2016). *Software Engineering* (10th ed.). Pearson.
10. Conventional Commits — <https://www.conventionalcommits.org/>

---

## 19. Evidence checklist

Use this checklist before submitting/demoing:

- [ ] Repository public with a clear `README.md`.
- [ ] Feature branches with consistent naming (`feature/*`, `fix/*`, `docs/*`).
- [ ] Pull requests with at least one **accepted** and one **rejected/revised** review.
- [ ] At least one **merge conflict** resolved, with a note in the PR/commit.
- [ ] Commit history shows incremental, meaningful commits.
- [ ] `pytest --cov` report attached (94% statement / 92% branch).
- [ ] CI workflow green (lint + tests + E2E) in GitHub Actions.
- [ ] Screenshots of dashboard, product, sale, reports, `/docs`.
- [ ] Report (this file), learning log, and reflection essay included.
- [ ] Live demo rehearsed: login → product → sale → report → `/docs`.
- [ ] Viva prep reviewed (`docs/VIVA.md`).
- [ ] AI use disclosed and every part explainable by the student.
