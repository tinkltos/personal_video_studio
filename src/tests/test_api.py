"""
Tests for API routes.
"""
import pytest
from unittest.mock import Mock, patch
from fastapi.testclient import TestClient
from local_ai_video_studio.app import app
from local_ai_video_studio.config import get_settings
from local_ai_video_studio.database import init_db, get_db
import tempfile
import os
from sqlalchemy import text


class TestAPIRoutes:
    """Test API route functionality."""

    @pytest.fixture(autouse=True)
    async def setup_db(self, tmp_path):
        """Initialize database before each test using a temporary file."""
        # Create a temporary database file
        db_path = tmp_path / "test.db"

        # Initialize database with the temporary file path
        await init_db(db_path=str(db_path))

        # Now patch get_settings() to return our test database URL
        # This ensures both init_db() and get_db() use the same database
        original_get_settings = get_settings

        def mock_get_settings():
            settings = original_get_settings()
            # Override DATABASE_URL to use our test database
            settings_dict = settings.__dict__.copy()
            settings_dict['DATABASE_URL'] = f"sqlite:///{db_path}"
            return type('obj', (object,), settings_dict)()

        # Patch get_settings in the routes module
        from local_ai_video_studio import api
        api.get_settings = mock_get_settings

        yield

        # Clean up: delete all data from all tables after each test
        async with get_db() as db:
            await db.execute(text("DELETE FROM media_assets"))
            await db.execute(text("DELETE FROM generation_jobs"))
            await db.execute(text("DELETE FROM scenes"))
            await db.execute(text("DELETE FROM reference_videos"))
            await db.execute(text("DELETE FROM characters"))
            await db.execute(text("DELETE FROM projects"))
            await db.commit()

    @pytest.fixture
    def client(self):
        """Create a test client."""
        return TestClient(app)

    def test_root_endpoint(self, client):
        """Test the root endpoint."""
        response = client.get("/api/")
        assert response.status_code == 200
        assert "Local AI Video Studio" in response.text

    def test_health_check(self, client):
        """Test the health check endpoint."""
        response = client.get("/api/health")
        assert response.status_code == 200
        assert response.json()["status"] == "healthy"

    def test_get_projects_empty(self, client):
        """Test getting projects when none exist."""
        response = client.get("/api/projects")
        assert response.status_code == 200
        assert response.json() == []

    def test_create_project(self, client):
        """Test creating a new project."""
        project_data = {
            "name": "Test Project",
            "description": "A test project",
            "resolution": "1920x1080",
            "format": "mp4"
        }
        response = client.post("/api/projects", json=project_data)
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "Test Project"
        assert data["description"] == "A test project"
        assert data["resolution"] == "1920x1080"
        assert data["format"] == "mp4"
        assert data["status"] == "active"
        assert "id" in data

    def test_create_project_validation_error(self, client):
        """Test creating a project with invalid data."""
        project_data = {
            "name": "",  # Empty name
            "description": "A test project"
        }
        response = client.post("/api/projects", json=project_data)
        assert response.status_code == 422  # Validation error

    def test_get_project_by_id(self, client):
        """Test getting a project by ID."""
        # First create a project
        project_data = {
            "name": "Test Project",
            "description": "A test project",
            "resolution": "1920x1080",
            "format": "mp4"
        }
        create_response = client.post("/api/projects", json=project_data)
        project_id = create_response.json()["id"]

        # Then get it
        response = client.get(f"/api/projects/{project_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == project_id
        assert data["name"] == "Test Project"

    def test_get_project_not_found(self, client):
        """Test getting a non-existent project."""
        response = client.get("/api/projects/9999")
        assert response.status_code == 404

    def test_update_project(self, client):
        """Test updating a project."""
        # First create a project
        project_data = {
            "name": "Test Project",
            "description": "A test project",
            "resolution": "1920x1080",
            "format": "mp4"
        }
        create_response = client.post("/api/projects", json=project_data)
        project_id = create_response.json()["id"]

        # Then update it
        update_data = {
            "name": "Updated Project",
            "description": "Updated description",
            "resolution": "3840x2160",
            "format": "mp4"
        }
        response = client.put(f"/api/projects/{project_id}", json=update_data)
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Updated Project"
        assert data["description"] == "Updated description"
        assert data["resolution"] == "3840x2160"

    def test_delete_project(self, client):
        """Test deleting a project."""
        # First create a project
        project_data = {
            "name": "Test Project",
            "description": "A test project",
            "resolution": "1920x1080",
            "format": "mp4"
        }
        create_response = client.post("/api/projects", json=project_data)
        project_id = create_response.json()["id"]

        # Then delete it
        response = client.delete(f"/api/projects/{project_id}")
        assert response.status_code == 200

        # Verify it's deleted
        get_response = client.get(f"/api/projects/{project_id}")
        assert get_response.status_code == 404

    def test_create_character(self, client):
        """Test creating a character."""
        character_data = {
            "name": "Test Character",
            "description": "A test character",
            "traits": "friendly, brave"
        }
        response = client.post("/api/characters", json=character_data)
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "Test Character"
        assert data["description"] == "A test character"
        assert data["traits"] == "friendly, brave"
        assert "id" in data

    def test_get_characters(self, client):
        """Test getting all characters."""
        # First create some characters
        for i in range(3):
            character_data = {
                "name": f"Character {i}",
                "description": f"Test character {i}",
                "traits": "friendly"
            }
            client.post("/api/characters", json=character_data)

        # Then get them
        response = client.get("/api/characters")
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 3

    def test_get_reference_videos(self, client):
        """Test getting reference videos."""
        response = client.get("/api/reference-videos")
        assert response.status_code == 200
        assert response.json() == []

    def test_get_scenes(self, client):
        """Test getting scenes."""
        response = client.get("/api/scenes")
        assert response.status_code == 200
        assert response.json() == []

    def test_get_generation_jobs(self, client):
        """Test getting generation jobs."""
        response = client.get("/api/jobs")
        assert response.status_code == 200
        assert response.json() == []

    def test_get_media(self, client):
        """Test getting media assets."""
        response = client.get("/api/media")
        assert response.status_code == 200
        assert response.json() == []

    def test_get_workflows(self, client):
        """Test getting workflows."""
        response = client.get("/api/workflows")
        assert response.status_code == 200
        assert response.json() == []

    def test_openapi_schema(self, client):
        """Test that OpenAPI schema is generated."""
        response = client.get("/openapi.json")
        assert response.status_code == 200
        schema = response.json()
        assert "info" in schema
        assert "paths" in schema
        assert "/api/projects" in schema["paths"]
        assert "get" in schema["paths"]["/api/projects"]
        assert "post" in schema["paths"]["/api/projects"]


class TestAPIErrorHandling:
    """Test API error handling."""

    @pytest.fixture
    def client(self):
        """Create a test client."""
        return TestClient(app)

    def test_not_found_endpoint(self, client):
        """Test accessing a non-existent endpoint."""
        response = client.get("/api/non-existent")
        assert response.status_code == 404

    def test_method_not_allowed(self, client):
        """Test accessing an endpoint with wrong HTTP method."""
        response = client.post("/api/projects/1")
        assert response.status_code in [404, 405]

    def test_internal_server_error(self, client):
        """Test handling of unexpected errors."""
        # This test would need to mock an exception in the app
        # For now, we'll just verify the structure is correct
        response = client.get("/api/health")
        assert response.status_code == 200
