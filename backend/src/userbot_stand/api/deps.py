from collections.abc import AsyncIterator

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from userbot_stand.db.session import get_db_session
from userbot_stand.services.security import require_admin_token


AdminDep = Depends(require_admin_token)


async def db_dep() -> AsyncIterator[AsyncSession]:
    async for session in get_db_session():
        yield session


DBSessionDep = Depends(db_dep)

