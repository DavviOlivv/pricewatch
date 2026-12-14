"""FastAPI application factory, lifespan management, and REST endpoints."""

from collections.abc import AsyncIterator, Callable, Iterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Annotated, Literal

import httpx
import uvicorn
from fastapi import Depends, FastAPI, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session, sessionmaker

from pricewatch.client import AwesomeAPIClient, PairNotFoundError, QuoteProviderError
from pricewatch.config import Settings, get_settings
from pricewatch.database import create_db_engine, create_session_factory, init_db
from pricewatch.models import PriceRecord, Target
from pricewatch.schemas import (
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
class _AppState:
    session_factory: sessionmaker[Session]
    quote_client: AwesomeAPIClient


def _get_state(request: Request) -> _AppState:
    state: object = getattr(request.app.state, "app", None)
    if not isinstance(state, _AppState):
        raise RuntimeError("Application state has not been initialized.")
    return state


def get_session(request: Request) -> Iterator[Session]:
    with _get_state(request).session_factory() as session:
        yield session


def get_quote_client(request: Request) -> AwesomeAPIClient:
    return _get_state(request).quote_client


def _make_error_handler(status_code: int) -> Callable[[Request, Exception], JSONResponse]:
    def handler(_request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(status_code=status_code, content={"detail": str(exc)})

    return handler


SessionDep = Annotated[Session, Depends(get_session)]
QuoteClientDep = Annotated[AwesomeAPIClient, Depends(get_quote_client)]


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved_settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app_instance: FastAPI) -> AsyncIterator[None]:
        engine = create_db_engine(resolved_settings.database_url)
        init_db(engine)
        try:
            async with httpx.AsyncClient(
                timeout=resolved_settings.http_timeout_seconds,
            ) as http_client:
                app_instance.state.app = _AppState(
                    session_factory=create_session_factory(engine),
                    quote_client=AwesomeAPIClient(
                        http_client=http_client,
                        base_url=resolved_settings.quote_api_base_url,
                    ),
                )
                yield
        finally:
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

    for exc_type, code in (
        (TargetNotFoundError, status.HTTP_404_NOT_FOUND),
        (PairNotFoundError, status.HTTP_404_NOT_FOUND),
        (QuoteProviderError, status.HTTP_502_BAD_GATEWAY),
    ):
        app_instance.add_exception_handler(exc_type, _make_error_handler(code))

    @app_instance.get("/health", tags=["Health"])
    def healthcheck() -> dict[str, Literal["ok"]]:
        return {"status": "ok"}

    @app_instance.post(
        "/targets",
        response_model=TargetRead,
        status_code=status.HTTP_201_CREATED,
        tags=["Targets"],
    )
    def register_target(payload: TargetCreate, session: SessionDep) -> Target:
        return create_target(session, payload)

    @app_instance.get("/targets", response_model=list[TargetRead], tags=["Targets"])
    def get_targets(session: SessionDep) -> list[Target]:
        return list_targets(session)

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
    def target_history(target_id: int, session: SessionDep) -> list[PriceRecord]:
        return get_target_history(session, target_id)

    return app_instance


app = create_app()


def run() -> None:
    settings = get_settings()
    uvicorn.run("pricewatch.main:app", host=settings.host, port=settings.port)
