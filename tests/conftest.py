"""Pytest configuration and fixtures."""
import asyncio
import os
from collections.abc import AsyncGenerator

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

# Must set test mode BEFORE importing app modules
os.environ["TESTING"] = "1"

from app.config.settings import settings
from app.db.session import get_db
from app.main import app
from app.models.base import Base

# Configure pytest-asyncio
pytest_plugins = ['pytest_asyncio']


# Use in-memory SQLite for testing
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

test_engine = create_async_engine(
    TEST_DATABASE_URL,
    echo=False,
    poolclass=StaticPool,
    connect_args={"check_same_thread": False},
)

TestAsyncSession = async_sessionmaker(
    test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def init_test_db():
    """Initialize test database."""
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def drop_test_db():
    """Drop test database."""
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


async def get_test_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency override for test database."""
    async with TestAsyncSession() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="function")
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Provide a clean database session for each test."""
    await init_test_db()
    async with TestAsyncSession() as session:
        yield session
    await drop_test_db()


@pytest.fixture(scope="function")
def client(db_session):
    """Create test client with overridden database dependency."""
    from fastapi.testclient import TestClient

    import app.db.session as db_session_module

    async def override_get_db():
        try:
            yield db_session
            await db_session.commit()
        except Exception:
            await db_session.rollback()
            raise

    # Override the database engine and session maker in the module
    original_engine = db_session_module.engine
    original_session_maker = db_session_module.async_session_maker

    db_session_module.engine = test_engine
    db_session_module.async_session_maker = TestAsyncSession

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    db_session_module.engine = original_engine
    db_session_module.async_session_maker = original_session_maker


# Override settings for testing
@pytest.fixture(autouse=True)
def override_settings():
    """Override settings for testing."""
    original_upload_dir = settings.storage.upload_dir
    settings.storage.upload_dir = "./test_uploads"
    yield
    settings.storage.upload_dir = original_upload_dir
    # Cleanup test uploads
    import shutil
    shutil.rmtree("./test_uploads", ignore_errors=True)
