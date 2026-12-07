import uuid
from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer

from app.core.exceptions import InvalidTokenError, PermissionDeniedError
from app.core.security import decode_token
from app.models.user import User, UserRole
from app.services.user import UserServiceDep

# Registra o esquema no OpenAPI: é o que habilita o botão "Authorize" do Swagger.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    users: UserServiceDep,
) -> User:
    """Lê o Bearer token, valida e devolve o usuário (401 se algo estiver errado)."""
    payload = decode_token(token, "access")

    try:
        user_id = uuid.UUID(payload.sub)
    except ValueError as exc:
        raise InvalidTokenError("invalid subject") from exc

    # O papel vem do banco, e não do token: mudanças valem na hora.
    user = await users.get_by_id(user_id)
    if user is None or not user.is_active:
        raise InvalidTokenError("user not available")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_role(*allowed: UserRole) -> Callable[..., Awaitable[User]]:
    """Fábrica de dependências: só deixa passar quem tem um dos papéis."""

    async def checker(user: CurrentUser) -> User:
        if user.role not in allowed:
            raise PermissionDeniedError
        return user

    return checker


require_customer = require_role(UserRole.CUSTOMER)
require_admin = require_role(UserRole.ADMIN)

CustomerUser = Annotated[User, Depends(require_customer)]
AdminUser = Annotated[User, Depends(require_admin)]
