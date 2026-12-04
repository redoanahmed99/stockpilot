# Learning Log

A week-by-week record of what I did and what I actually learned while building
StockPilot. The point of this log is honesty: it records mistakes and changes of mind,
not just finished features.

---

## Week 1 — Requirements, scope, and process

**Did.** Extracted the assignment brief, compared three project ideas (StockPilot,
Campus EventHub, MediSlot), chose StockPilot, and locked the feature list with a written
scope.

**Learned.** Naming **non-goals** (no payments, no multi-branch, no barcode hardware) was
more useful than naming features. It stopped scope creep early and gave me a defensible
answer when new "nice to haves" appeared.

**Changed my mind.** I initially planned Waterfall because the feature list felt clear.
Writing the requirements down revealed too many unknowns (discount model, VAT default,
roles), so I switched to incremental delivery with short iterations.

---

## Week 2 — Architecture and the money decision

**Did.** Chose FastAPI + Jinja2 + SQLAlchemy + SQLite. Designed the layered architecture
(routers → services → repositories → ORM) and the database schema.

**Learned.** The single most important design decision was **money as integer cents**.
My first attempt used floats; a discount-plus-VAT test produced a total that was one cent
off depending on operation order. Switching to cents and `Decimal(ROUND_HALF_UP)` made
the results deterministic.

**Mistake.** I first put SQL queries directly in services. It made even simple tests need
a database. Extracting repositories fixed this and made the service tests read like
business rules.

---

## Week 3 — Patterns where they hurt

**Did.** Implemented Singleton (`Database`, `EventBus`), Factory (`DocumentFactory`),
Repository, Observer (`EventBus` + observers), and Strategy (discounts).

**Learned.** Patterns are only worth it where change is already painful. The discount
`if/elif` chain grew every time I imagined a promotion, so Strategy earned its place.
Document construction was duplicated between the sale service and the seed script, so the
Factory earned its place. I did not add a pattern just to hit the count.

**Insight.** The Observer pattern was the most interesting and the most dangerous. It
decoupled notifications from sales, but synchronous events can delay a request and fail
after commit. I chose to document the trade-off rather than hide it.

---

## Week 4 — TDD and the stock invariant

**Did.** Wrote the service tests first: totals, discounts, tax, stock rollback, void
restoration, invoice numbering.

**Learned.** Writing the **insufficient-stock** test before the implementation exposed a
missing transaction boundary. The first version could leave a half-written invoice behind.
The corrected design validates before mutation and commits once.

**Changed my mind.** I originally wanted to delete voided invoices. TDD and the audit idea
pushed me to **reverse** them instead: restore stock and write `void` stock movements.
History is now preserved.

---

## Week 5 — UI, API, and the new tool

**Did.** Built the Jinja2 templates, the cart JavaScript, the dashboard/reports, and the
JSON API. Added OpenAPI/Swagger as the new tool.

**Learned.** The cart must be **server-authoritative**. The browser only sends product IDs
and quantities; the server re-reads prices, re-checks stock, and recomputes tax. The
client-side preview is a convenience, not the truth.

**Learned.** Typed Pydantic schemas keep the OpenAPI document honest because the contract
is generated from the same code that handles the request.

---

## Week 6 — Testing the real stack, CI, and the browser bug

**Did.** Added the Selenium smoke test, the GitHub Actions workflow, and the documentation.

**Learned.** The E2E test failed several times with unhelpful stack traces. The cause was
embarrassingly simple: the selector `button[type=submit]` was matching the **sidebar
logout button** (the first submit button in the DOM) instead of the product form. Scoping
the selector to `form[action='/products']` fixed it. The lesson: a "browser bug" was
really a test-design bug.

**Learned.** Coverage is evidence with boundaries. Seeing 94% was satisfying, but the report
also showed which UI error branches were dark. I now present coverage as a tool, not proof.

---

## Week 7 — Documentation, reflection, and viva prep

**Did.** Wrote the report, this log, the reflection essay, the viva sheet, and the Git
workflow playbook.

**Learned.** Explaining the design in writing exposed weak spots. For example, I could not
justify the event bus's synchronous failure mode, so I wrote it down as a trade-off and a
future improvement (a queue). If I cannot explain a piece, it is not finished.

**What I would do differently.**

1. Add an async event queue from day one.
2. Use a migration tool (Alembic) instead of `create_all`.
3. Write the Selenium test alongside the first UI slice, not at the end.
4. Add pagination to product and invoice lists before the data grows.

---

## Skills gained

- Designing layered Python web applications with FastAPI and SQLAlchemy.
- Modelling money safely and enforcing business invariants in one place.
- Applying and, more importantly, **justifying** design patterns.
- Writing test-first service code with fixtures, fakes, and measured coverage.
- Automating a real browser flow with Selenium and wiring it into CI.
- Producing and defending a design document and a live demo.
