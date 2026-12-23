from fastapi import FastAPI

from app.core.config import get_settings
from app.core.error_handlers import register_exception_handlers
from app.routers import admin_products, auth, health, products, users

settings = get_settings()


app = FastAPI(
    title="Orders API",
    description=(
        "API de catálogo, estoque, pedidos e pagamentos.\n\n"
        "Garante consistência de estoque sob concorrência, "
        "idempotência na criação de pedidos e processamento "
        "assíncrono de pagamentos."
    ),
    version="0.1.0",
    debug=settings.debug,
)

register_exception_handlers(app)
app.include_router(health.router)
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(admin_products.router)
app.include_router(products.router)
