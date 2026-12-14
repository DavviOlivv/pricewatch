"""FastAPI application factory, lifespan management, and REST endpoints."""

from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Annotated

import httpx
import uvicorn
from fastapi import Depends, FastAPI, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from pricewatch.client import AwesomeAPIClient, PairNotFoundError, QuoteFetcher, QuoteProviderError
from pricewatch.config import Settings, get_settings
from pricewatch.database import create_db_engine, create_session_factory, init_db
from pricewatch.schemas import (
    HealthResponse,
    PriceCheckResponse,
    PriceRecordRead,
    TargetCreate,
    TargetRead,
)
from pricewatch.services import (
    TargetNotFoundError,
    check_target_price,
    create_target,
    get_target_history,
    list_targets,
)


@dataclass(slots=True)
class AppResources:
    """Shared runtime resources bound to the FastAPI application lifespan."""

    settings: Settings
    engine: Engine
    session_factory: sessionmaker[Session]
    http_client: httpx.AsyncClient
    quote_client: QuoteFetcher


def _get_resources(request: Request) -> AppResources:
    resources: object = getattr(request.app.state, "resources", None)
    if not isinstance(resources, AppResources):
        msg = "Application resources have not been initialized."
        raise RuntimeError(msg)
    return resources


def get_session(request: Request) -> Iterator[Session]:
    """Provide a database session scoped to a single HTTP request."""
    resources = _get_resources(request)
    with resources.session_factory() as session:
        yield session


def get_quote_client(request: Request) -> QuoteFetcher:
    """Provide the shared asynchronous quote client."""
    return _get_resources(request).quote_client


SessionDep = Annotated[Session, Depends(get_session)]
QuoteClientDep = Annotated[QuoteFetcher, Depends(get_quote_client)]


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure a Pricewatch FastAPI application instance."""
    resolved_settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app_instance: FastAPI) -> AsyncIterator[None]:
        engine = create_db_engine(resolved_settings.database_url)
        init_db(engine)
        session_factory = create_session_factory(engine)
        http_client = httpx.AsyncClient(timeout=resolved_settings.http_timeout_seconds)
        quote_client = AwesomeAPIClient(
            http_client=http_client,
            base_url=resolved_settings.quote_api_base_url,
        )
        app_instance.state.resources = AppResources(
            settings=resolved_settings,
            engine=engine,
            session_factory=session_factory,
            http_client=http_client,
            quote_client=quote_client,
        )
        try:
            yield
        finally:
            await http_client.aclose()
            engine.dispose()

    app_instance = FastAPI(
        title=resolved_settings.app_name,
        version=resolved_settings.app_version,
        description=(
            "Monitor currency and crypto pairs, persist price snapshots in SQLite, "
            "and check whether target price alerts have been triggered."
        ),
        lifespan=lifespan,
    )

    @app_instance.exception_handler(TargetNotFoundError)
    async def handle_target_not_found(
        _request: Request,
        exc: TargetNotFoundError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": str(exc)},
        )

    @app_instance.exception_handler(PairNotFoundError)
    async def handle_pair_not_found(
        _request: Request,
        exc: PairNotFoundError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": str(exc)},
        )

    @app_instance.exception_handler(QuoteProviderError)
    async def handle_quote_provider_error(
        _request: Request,
        exc: QuoteProviderError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY,
            content={"detail": str(exc)},
        )

    @app_instance.get("/health", response_model=HealthResponse, tags=["Health"])
    def healthcheck() -> HealthResponse:
        return HealthResponse()

    @app_instance.post(
        "/targets",
        response_model=TargetRead,
        status_code=status.HTTP_201_CREATED,
        tags=["Targets"],
    )
    def register_target(payload: TargetCreate, session: SessionDep) -> TargetRead:
        target = create_target(session, payload)
        return TargetRead.model_validate(target)

    @app_instance.get(
        "/targets",
        response_model=list[TargetRead],
        tags=["Targets"],
    )
    def get_targets(session: SessionDep) -> list[TargetRead]:
        targets = list_targets(session)
        return [TargetRead.model_validate(target) for target in targets]

    @app_instance.post(
        "/targets/{target_id}/check",
        response_model=PriceCheckResponse,
        tags=["Targets"],
    )
    async def check_target(
        target_id: int,
        session: SessionDep,
        quote_client: QuoteClientDep,
    ) -> PriceCheckResponse:
        return await check_target_price(session, quote_client, target_id)

    @app_instance.get(
        "/targets/{target_id}/history",
        response_model=list[PriceRecordRead],
        tags=["Targets"],
    )
    def target_history(target_id: int, session: SessionDep) -> list[PriceRecordRead]:
        records = get_target_history(session, target_id)
        return [PriceRecordRead.model_validate(record) for record in records]

    return app_instance


app = create_app()


def run() -> None:
    """Run the FastAPI server using Uvicorn."""
    settings = get_settings()
    uvicorn.run("pricewatch.main:app", host=settings.host, port=settings.port)
