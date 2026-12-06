from collections.abc import AsyncGenerator

import pytest_asyncio

from app.core.database import engine


@pytest_asyncio.fixture(autouse=True)
async def dispose_database_engine() -> AsyncGenerator[None, None]:
    yield
    await engine.dispose()
