import asyncio
import uuid
from datetime import UTC, datetime
from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import SessionDep
from app.core.exceptions import InvalidCredentialsError, InvalidTokenError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.repositories.refresh_token import RefreshTokenRepository
from app.repositories.user import UserRepository
from app.schemas.auth import TokenPair
from app.services.user import normalize_email


@lru_cache
def _dummy_hash() -> str:
    """Hash descartável, usado quando o e-mail não existe (ver `login`)."""
    return hash_password("senha-descartavel-para-igualar-o-tempo")


class AuthService:
    def __init__(
        self,
        session: AsyncSession,
        users: UserRepository,
        tokens: RefreshTokenRepository,
    ) -> None:
        self._session = session
        self._users = users
        self._tokens = tokens

    async def login(self, email: str, password: str) -> TokenPair:
        user = await self._users.get_by_email(normalize_email(email))
        # Sempre verifica uma senha, mesmo com e-mail inexistente: assim o tempo de
        # resposta não revela quais e-mails têm conta.

        hashed = user.hashed_password if user else _dummy_hash()
        password_ok = await asyncio.to_thread(verify_password, password, hashed)

        if user is None or not password_ok or not user.is_active:
            raise InvalidCredentialsError

        pair = await self._issue_tokens(user.id)
        await self._session.commit()
        return pair

    async def refresh(self, refresh_token: str) -> TokenPair:
        payload = decode_token(refresh_token, "refresh")

        stored = await self._tokens.get_by_jti(payload.jti, for_update=True)
        if stored is None:
            raise InvalidTokenError("unknown refresh token")

        if stored.revoked_at is not None:
            # Um token já usado voltou: pode ter sido roubado. Derruba todas as sessões.
            await self._tokens.revoke_all_for_user(stored.user_id)
            await self._session.commit()
            raise InvalidTokenError("refresh token reuse detected")

        user = await self._users.get_by_id(stored.user_id)
        if user is None or not user.is_active:
            raise InvalidTokenError("user not available")

        # Rotação: o token usado morre e um novo par é emitido.
        await self._tokens.revoke(stored)
        pair = await self._issue_tokens(user.id)
        await self._session.commit()
        return pair

    async def logout(self, refresh_token: str) -> None:
        """Idempotente: token inválido, expirado ou já revogado também é sucesso."""
        try:
            payload = decode_token(refresh_token, "refresh")
        except InvalidTokenError:
            return

        stored = await self._tokens.get_by_jti(payload.jti)
        if stored is not None and stored.revoked_at is None:
            await self._tokens.revoke(stored)
            await self._session.commit()

    async def _issue_tokens(self, user_id: uuid.UUID) -> TokenPair:
        subject = str(user_id)
        access = create_access_token(subject)
        refresh = create_refresh_token(subject)

        payload = decode_token(refresh, "refresh")
        await self._tokens.create(
            jti=payload.jti,
            user_id=user_id,
            expires_at=datetime.fromtimestamp(payload.exp, UTC),
        )
        return TokenPair(access_token=access, refresh_token=refresh)


def get_auth_service(session: SessionDep) -> AuthService:
    return AuthService(
        session=session,
        users=UserRepository(session),
        tokens=RefreshTokenRepository(session),
    )


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]
