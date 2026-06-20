import contextvars
import uuid
from typing import AsyncGenerator, Optional
from sqlalchemy import event
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import declarative_base, relationship, Session
from backend.utils.config import settings

# Thread-safe ContextVar to hold the active tenant_id for the duration of a request/task
current_tenant_id: contextvars.ContextVar[Optional[uuid.UUID]] = contextvars.ContextVar(
    "current_tenant_id", default=None
)

# Async engine for database connections
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,
    pool_pre_ping=True,
    pool_size=20,
    max_overflow=10
)

# Sessionmaker to generate AsyncSession instances
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False
)


@event.listens_for(Session, "after_begin")
def set_tenant_id_in_session(session: Session, transaction, connection) -> None:
    """
    SQLAlchemy event listener triggered immediately after a transaction starts.
    Injects the active tenant ID into the connection session configuration,
    ensuring that PostgreSQL Row-Level Security (RLS) policies are active.
    """
    tenant_id = current_tenant_id.get()
    if tenant_id is not None:
        # Executes sync driver SQL on the underlying connection inside the transaction
        connection.exec_driver_sql(
            "SET LOCAL app.current_tenant_id = %s", (str(tenant_id),)
        )
    else:
        # Default fallback or resetting the variable to prevent leakage
        connection.exec_driver_sql("SET LOCAL app.current_tenant_id = ''")


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI dependency that yields an AsyncSession.
    Ensures rollback on exceptions and final cleanup/close of session.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
