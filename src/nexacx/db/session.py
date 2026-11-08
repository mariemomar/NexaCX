from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase
from src.nexacx.config import settings

# Construct the async PostgreSQL connection URL using asyncpg driver
# Example format: postgresql+asyncpg://user:password@localhost:5432/dbname
DATABASE_URL = settings.DATABASE_URL

# If your DATABASE_URL in settings uses standard postgresql://, normalize it for asyncpg:
if DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://", 1)

# Initialize the async engine
engine = create_async_engine(
    DATABASE_URL,
    echo=settings.DEBUG,  # Logs raw SQL queries when debug mode is enabled
    future=True,
)

# Create a configured session class
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,  # Recommended for async to prevent attribute reloading issues after commit
)


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""

    pass


# Dependency for FastAPI routes to inject sessions securely per request
async def get_db():
    """Dependency generator that yields an async database session 
    and ensures it is safely closed after every request.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()