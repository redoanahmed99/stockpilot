"""FastAPI application factory for StockPilot."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from . import __version__, config
from .bootstrap import ensure_default_admin, ensure_default_settings
from .db import Database
from .events import SALE_COMPLETED, STOCK_LOW, EventBus
from .observers import build_low_stock_handler, build_sale_logger
from .routers import (
    api,
    auth,
    customers,
    dashboard,
    inventory,
    products,
    reports,
    sales,
    settings,
    users,
)
from .security import Forbidden, NotAuthenticated
from .templating import templates


@asynccontextmanager
async def lifespan(app: FastAPI):
    database = Database.instance()
    database.create_all()

    session = database.session()
    try:
        ensure_default_settings(session)
        ensure_default_admin(session)
    finally:
        session.close()

    # Observer wiring: domain events fan out to independent listeners.
    EventBus.reset()
    bus = EventBus.instance()
    bus.subscribe(STOCK_LOW, build_low_stock_handler(database.session))
    bus.subscribe(SALE_COMPLETED, build_sale_logger())

    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="StockPilot API",
        version=__version__,
        description=(
            "StockPilot is an inventory and billing application for a small shop. "
            "This OpenAPI document is generated directly from the FastAPI routes "
            "and is explored through Swagger UI at `/docs`.\n\n"
            "**Authentication:** the JSON endpoints reuse the browser session. "
            "Log in through the web UI first, then use *Try it out* here."
        ),
        openapi_tags=[
            {
                "name": "API",
                "description": "Inventory, customer, invoice and reporting endpoints.",
            }
        ],
        lifespan=lifespan,
    )

    app.add_middleware(
        SessionMiddleware,
        secret_key=config.SECRET_KEY,
        max_age=config.SESSION_MAX_AGE,
        same_site="lax",
    )
    app.mount("/static", StaticFiles(directory=str(config.STATIC_DIR)), name="static")

    @app.exception_handler(NotAuthenticated)
    async def handle_not_authenticated(request: Request, exc: NotAuthenticated):
        return RedirectResponse("/login?err=Please+log+in", status_code=303)

    @app.exception_handler(Forbidden)
    async def handle_forbidden(request: Request, exc: Forbidden):
        return templates.TemplateResponse(
            "forbidden.html", {"request": request}, status_code=403
        )

    app.include_router(auth.router)
    app.include_router(dashboard.router)
    app.include_router(products.router)
    app.include_router(customers.router)
    app.include_router(inventory.router)
    app.include_router(sales.router)
    app.include_router(reports.router)
    app.include_router(users.router)
    app.include_router(settings.router)
    app.include_router(api.router)

    return app


app = create_app()
