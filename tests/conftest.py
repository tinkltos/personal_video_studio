"""
Test configuration and fixtures for Local AI Video Studio tests.

This module sets up an isolated temporary database for each test session,
ensuring the real database is never touched during testing.
"""
import json
import os
import sys
import uuid
from pathlib import Path
from typing import AsyncGenerator

import pytest
from fastapi.testclient import TestClient

# Set up environment before importing the app
@pytest.fixture(scope="session", autouse=True)
def setup_temp_database():
    """Set up a temporary database for the entire test session."""
    # Create a unique temp database path
    import tempfile
    temp_dir = Path(tempfile.mkdtemp(prefix="lavs_test_"))
    temp_db_path = temp_dir / "test.db"
    
    # Set environment variable BEFORE any imports
    os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{temp_db_path}"
    
    # Reset the settings singleton
    import local_ai_video_studio.config
    local_ai_video_studio.config._settings_instance = None
    
    yield temp_db_path
    
    # Clean up after tests
    import shutil
    try:
        shutil.rmtree(temp_dir)
    except Exception:
        pass
    
    # Reset environment
    os.environ.pop("DATABASE_URL", None)
    local_ai_video_studio.config._settings_instance = None


@pytest.fixture
def app(setup_temp_database):
    """Create the FastAPI app with test database, schema initialised."""
    import asyncio

    from local_ai_video_studio.app import app as fastapi_app
    from local_ai_video_studio.database import init_db

    # `create_all` runs CREATE TABLE IF NOT EXISTS, so this is additive and
    # can never clobber an existing database.
    asyncio.get_event_loop_policy().new_event_loop().run_until_complete(init_db())
    return fastapi_app


@pytest.fixture
def client(app) -> TestClient:
    """Create a TestClient for the app."""
    return TestClient(app)


@pytest.fixture
def test_media_dir(setup_temp_database):
    """Get the test media directory path."""
    temp_dir = setup_temp_database.parent
    media_dir = temp_dir / "media"
    media_dir.mkdir(parents=True, exist_ok=True)
    (media_dir / "uploads" / "characters").mkdir(parents=True, exist_ok=True)
    (media_dir / "generated").mkdir(parents=True, exist_ok=True)
    return media_dir


@pytest.fixture
def sample_png(test_media_dir):
    """Create a sample PNG file for testing."""
    from PIL import Image
    img_path = test_media_dir / "test_image.png"
    img = Image.new("RGB", (512, 512), (100, 150, 200))
    img.save(img_path)
    return img_path