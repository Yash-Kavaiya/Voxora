"""Async database session factory."""
from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from ..config import settings

_engine_kwargs: dict = (
    {
        "connect_args": {"check_same_thread": False},
        "poolclass": StaticPool,
    }
    if settings.database_url.startswith("sqlite")
    else {
        "pool_size": 20,
        "max_overflow": 10,
        "pool_pre_ping": True,
    }
)

engine = create_async_engine(
    settings.database_url,
    echo=settings.database_echo,
    **_engine_kwargs,
)

async_session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency injection for database sessions."""
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
