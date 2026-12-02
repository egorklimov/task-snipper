from collections.abc import Sequence

from sqlalchemy import BigInteger, Select, bindparam
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from tasksnipper_api.settings import DatabasePoolSettings


class Base(DeclarativeBase):
    pass


def create_database_engine(
    url: URL, pool: DatabasePoolSettings, *, statement_timeout_ms: int | None = None
) -> AsyncEngine:
    server_settings = {"application_name": pool.application_name}
    if statement_timeout_ms is not None:
        server_settings["statement_timeout"] = str(statement_timeout_ms)
    return create_async_engine(
        url,
        pool_size=pool.pool_size,
        max_overflow=pool.max_overflow,
        pool_timeout=pool.pool_timeout,
        pool_recycle=pool.pool_recycle,
        pool_pre_ping=pool.pool_pre_ping,
        connect_args={"server_settings": server_settings},
    )


async def fetch_page[T](
    session: AsyncSession,
    query: Select[T],
    *,
    page: int,
    page_size: int,
) -> tuple[Sequence[T], bool]:
    offset = bindparam("page_offset", (page - 1) * page_size, type_=BigInteger())
    rows = (await session.scalars(query.limit(page_size + 1).offset(offset))).all()
    return rows[:page_size], len(rows) > page_size
