from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.core.exceptions import (
    DuplicateSkuError,
    EmailAlreadyRegisteredError,
    InsufficientStockError,
    InvalidCredentialsError,
    InvalidCursorError,
    InvalidTokenError,
    PermissionDeniedError,
    ProductNotFoundError,
    StockLimitError,
)

_UNAUTHORIZED_HEADERS = {"WWW-Authenticate": "Bearer"}


def register_exception_handlers(app: FastAPI) -> None:
    """Traduz erros de domínio em respostas HTTP (os services não conhecem HTTP)."""

    @app.exception_handler(EmailAlreadyRegisteredError)
    async def email_already_registered(
        request: Request, exc: EmailAlreadyRegisteredError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=409, content={"detail": "email already registered"}
        )

    @app.exception_handler(InvalidCredentialsError)
    async def invalid_credentials(
        request: Request, exc: InvalidCredentialsError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=401,
            content={"detail": "incorrect email or password"},
            headers=_UNAUTHORIZED_HEADERS,
        )

    @app.exception_handler(InvalidTokenError)
    async def invalid_token(request: Request, exc: InvalidTokenError) -> JSONResponse:
        return JSONResponse(
            status_code=401,
            content={"detail": "invalid or expired token"},
            headers=_UNAUTHORIZED_HEADERS,
        )

    @app.exception_handler(PermissionDeniedError)
    async def permission_denied(
        request: Request, exc: PermissionDeniedError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=403, content={"detail": "not enough permissions"}
        )

    @app.exception_handler(ProductNotFoundError)
    async def missing_product(
        request: Request, exc: ProductNotFoundError
    ) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": "product not found"})

    @app.exception_handler(DuplicateSkuError)
    async def duplicate_sku(request: Request, exc: DuplicateSkuError) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": "SKU already exists"})

    @app.exception_handler(InsufficientStockError)
    async def insufficient(
        request: Request, exc: InsufficientStockError
    ) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": "insufficient stock"})

    @app.exception_handler(StockLimitError)
    async def limit(request: Request, exc: StockLimitError) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": "stock limit exceeded"})

    @app.exception_handler(InvalidCursorError)
    async def invalid_cursor(request: Request, exc: InvalidCursorError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": "invalid cursor"})
