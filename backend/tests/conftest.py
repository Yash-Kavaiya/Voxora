"""Shared test fixtures."""
import pytest
from unittest.mock import AsyncMock


@pytest.fixture
def mock_db():
    """Mock database session."""
    return AsyncMock()
