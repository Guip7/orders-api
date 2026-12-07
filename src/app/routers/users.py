from typing import Annotated

from fastapi import APIRouter, Query

from app.core.deps import AdminUser, CurrentUser
from app.schemas.user import UserRead
from app.services.user import UserServiceDep

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me")
async def read_me(current_user: CurrentUser) -> UserRead:
    return UserRead.model_validate(current_user)


@router.get("")
async def list_users(
    _admin: AdminUser,
    service: UserServiceDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[UserRead]:
    users = await service.list_users(limit=limit, offset=offset)
    return [UserRead.model_validate(user) for user in users]
