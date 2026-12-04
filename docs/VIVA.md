# Viva & Demo Preparation Sheet

This sheet prepares you to defend **StockPilot** confidently. Every answer points to a
file you can open live. Practise saying the answer *before* opening the file.

---

## A. 90-second project pitch

> StockPilot is an inventory and billing app for a small shop. It has six modules:
> authentication and users, products and categories, inventory and suppliers, customers,
> sales and invoicing, and dashboard and reports. It's built with Python and FastAPI, uses
> SQLite through SQLAlchemy, and works as a server-rendered web app with a JSON API on the
> side. The engineering focus is on invariants: money is stored as integer cents, stock is
> only changed through recorded movements, and every sale is an atomic transaction.
> I used five design patterns across three categories — Singleton, Factory, Repository,
> Observer, and Strategy — and OpenAPI/Swagger as the new tool. The suite has 140 tests at
> 94% statement coverage, and a Selenium smoke test proves the full flow in a browser.

---

## B. Likely questions and model answers

### Requirements & process

**Q: Why did you choose incremental/Agile over Waterfall?**
A: Requirements were partly unknown and the timeframe was short. Incremental delivery
guarantees a demoable system after each slice and lets me confirm decisions early. Waterfall
would defer all value to the end and risk a failed integration. (Report §4.)

**Q: What are your non-functional requirements and how did you meet them?**
A: Correctness of money (integer cents + Decimal rounding), security (bcrypt, signed session,
server-side role checks), testability (layers + fixtures), extensibility (patterns), and
maintainability (ruff/typed models). Each is mapped in Report §3.2.

**Q: How do you know the requirements are met?**
A: The traceability table in §3.4 maps each requirement to an implementation and a test file.

### Architecture

**Q: Walk me through what happens when I create a sale.**
A: `POST /sales` → router parses the cart → `SalesService.create_invoice` validates stock and
active state, builds line items through `DocumentFactory`, asks a `DiscountStrategy` for the
discount, computes VAT from settings, commits invoice + items + stock movements atomically,
then emits `sale.completed` and possibly `stock.low` on the `EventBus`. Observers persist
notifications and log. (Report §9.1.)

**Q: Why is the cart server-authoritative?**
A: The browser only sends product IDs and quantities. The server re-reads prices, re-checks
stock, and recomputes tax, so a tampered client cannot change what is charged.

**Q: Why store money as cents?**
A: Floating point cannot represent most decimal amounts exactly. Cents make arithmetic
deterministic; formatting to ৳ happens only in `templating.money`. Rounding uses
`Decimal(ROUND_HALF_UP)` in `patterns/strategies.percent_of_cents`.

### Design patterns

**Q: List your patterns and their categories.**
A: Singleton (Creational, `db.py`/`events.py`), Factory (Creational, `patterns/factory.py`),
Repository (Structural, `patterns/repositories.py`), Observer (Behavioural, `events.py`),
Strategy (Behavioural, `patterns/strategies.py`). That's five across three categories.

**Q: Why Singleton for the database?**
A: One engine and one session factory per process prevent connection exhaustion and keep
SQLite threading behaviour predictable. It's locked and lazily created, with `configure()` and
`reset()` for tests. Rejected alternative: import-time globals, which are hard to reset and
eagerly open connections.

**Q: Why not put validation in the ORM models (Active Record)?**
A: It couples construction rules to persistence and makes models heavy. `DocumentFactory`
centralises validation and returns an immutable `LineItemDraft`, which is easy to test.

**Q: What's the downside of your Observer pattern?**
A: Events are synchronous, so a slow or failing listener can delay or break the request after
commit. For this scale it's acceptable; a queue is future work. I document the trade-off
instead of hiding it.

**Q: Show me the Strategy pattern.**
A: Open `patterns/strategies.py`. `get_discount_strategy(kind, value)` returns `NoDiscount`,
`PercentageDiscount`, `FlatDiscount`, or `SeasonalDiscount`. Each implements
`discount_cents(subtotal)`. The sales service never branches on discount type.

**Q: What if you add a "buy-two-get-one" discount?**
A: Add a new `DiscountStrategy` subclass, register it in `get_discount_strategy`, and add a
kind constant. No change to `SalesService` — that's Open/Closed in practice.

### Data & invariants

**Q: What are the key invariants?**
A: Money in cents; line total = price × quantity; total = subtotal − discount + tax; stock
never negative through a sale; every stock change is a `StockMovement`; void restores stock;
discount capped at subtotal. (Report §7.2.)

**Q: What happens if stock is insufficient mid-invoice?**
A: Validation happens before any mutation, and the service raises `InsufficientStock`. The
test `test_insufficient_stock_rolls_back` proves no invoice and no stock change remain.

**Q: Why a paid/unpaid/void status instead of deletions?**
A: History and auditability. Voiding reverses stock and records `void` movements; nothing is
silently erased.

### Testing

**Q: How did you apply TDD?**
A: The service rules were written test-first: I wrote failing tests for totals, discounts,
stock rollback, void restoration, and then implemented until green. Fixtures give each test a
fresh in-memory database.

**Q: How do you mock external dependencies?**
A: Services accept an `EventBus`, so tests subscribe fakes and assert events; repositories can
be replaced with fakes; Selenium is isolated in a script and gated so the fast suite never
needs a browser.

**Q: 94% coverage — what's *not* covered?**
A: Some UI error branches and out-of-scope features (payments, email, load testing). Coverage
is evidence with boundaries, not proof of correctness.

**Q: What did the Selenium test catch?**
A: A real test-design bug: the selector picked the sidebar's logout button (first submit in
the DOM) instead of the form submit. Scoping to `form[action='/products']` fixed it.

### New tool

**Q: What is your new tool and why does it qualify?**
A: OpenAPI/Swagger, auto-generated by FastAPI. It's not Selenium, CI, or Git. It documents
the JSON API at `/docs`, `/redoc`, and `/openapi.json`, and `test_openapi_document` asserts
the contract.

**Q: How does Swagger authenticate?**
A: The JSON endpoints reuse the browser session cookie, so you log in through the UI, then use
"Try it out" on `/docs`.

### Git & AI

**Q: Show me your branch and PR workflow.**
A: Feature branches (`feature/*`, `fix/*`, `docs/*`), Conventional Commits, PRs with review,
and a resolved merge conflict. See `docs/GIT_WORKFLOW.md`.

**Q: Did you use AI?**
A: Yes, disclosed. It helped with scaffolding, docs, and test ideas. I read, ran, and edited
everything, and I can explain every design decision. Git history and reviews are my own work.

---

## C. Live demo script (5–7 minutes)

1. **Login** as admin. Point out the dashboard KPIs and revenue bars.
2. **Products** → add "Demo Widget" (price ৳250, stock 20). Show it in the list.
3. **Inventory** → receive 5 units. Show the movement log.
4. **New sale** → add 2 Demo Widgets → apply 10% discount → create invoice.
5. Open the invoice: subtotal, discount, VAT, total. Click **Mark paid**.
6. **Reports** → show revenue, best sellers, category mix, low stock.
7. **Settings** → show the VAT rate and the `/docs` links.
8. Open **`/docs`** → `GET /api/products` → Try it out.
9. **Logout**. Optionally log in as staff and show `/users` returns 403.

**Backup plan if the browser/CDN fails:** run `pytest -q` and show 140 passing, then run
`python scripts/e2e_smoke.py` to prove the flow headlessly.

---

## D. Common traps to avoid

- Don't say "the framework does the validation" — explain *your* invariant and where it lives.
- Don't claim patterns you can't point to. Every answer names a file.
- Don't hide the synchronous-event trade-off; acknowledging it shows maturity.
- Don't claim coverage proves correctness; state what is deliberately untested.
- Don't claim AI wrote nothing or everything; give the honest, disclosed account.

---

## E. One-line definitions to memorise

- **Singleton:** one controlled instance per process.
- **Factory:** centralise and validate object construction.
- **Repository:** isolate persistence behind a collection-like interface.
- **Observer:** publish events; subscribers react without coupling.
- **Strategy:** swap interchangeable algorithms behind one interface.
- **TDD:** red → green → refactor.
- **OpenAPI:** a machine-readable contract for an HTTP API.
