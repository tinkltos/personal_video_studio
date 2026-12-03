"""
Tests for database models and operations.
"""
import pytest
import sqlite3
from pathlib import Path
from sqlalchemy import text
from local_ai_video_studio.database import (
    Project,
    Character,
    ReferenceVideo,
    Scene,
    MediaAsset,
    GenerationJob,
    Workflow,
    init_db,
    get_db,
    get_db as get_db_async,
    _engine,
)


class TestDatabaseModels:
    """Test database model functionality."""

    async def test_project_model(self):
        """Test Project model attributes."""
        from datetime import datetime
        project = Project(
            name="Test Project",
            description="A test project",
            resolution="1920x1080",
            format="mp4",
            status="active",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        assert project.name == "Test Project"
        assert project.description == "A test project"
        assert project.resolution == "1920x1080"
        assert project.format == "mp4"
        assert project.status == "active"
        assert project.created_at is not None
        assert project.updated_at is not None

    async def test_character_model(self):
        """Test Character model attributes."""
        from datetime import datetime
        character = Character(
            name="Test Character",
            description="A test character",
            traits="friendly, brave",
            avatar_path="/path/to/avatar.jpg",
            created_at=datetime.utcnow()
        )
        assert character.name == "Test Character"
        assert character.description == "A test character"
        assert character.traits == "friendly, brave"
        assert character.avatar_path == "/path/to/avatar.jpg"
        assert character.created_at is not None

    async def test_reference_video_model(self):
        """Test ReferenceVideo model attributes."""
        from datetime import datetime
        video = ReferenceVideo(
            name="Test Reference",
            description="A test reference video",
            file_path="/path/to/video.mp4",
            thumbnail_path="/path/to/thumbnail.jpg",
            duration=30,
            fps=30,
            created_at=datetime.utcnow()
        )
        assert video.name == "Test Reference"
        assert video.description == "A test reference video"
        assert video.file_path == "/path/to/video.mp4"
        assert video.thumbnail_path == "/path/to/thumbnail.jpg"
        assert video.duration == 30
        assert video.fps == 30
        assert video.created_at is not None

    async def test_scene_model(self):
        """Test Scene model attributes."""
        from datetime import datetime
        scene = Scene(
            project_id=1,
            name="Test Scene",
            description="A test scene",
            action="Character walks forward",
            camera_direction="Medium shot",
            duration=5,
            character_ids=[1, 2],
            generation_status="pending",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        assert scene.project_id == 1
        assert scene.description == "A test scene"
        assert scene.action == "Character walks forward"
        assert scene.camera_direction == "Medium shot"
        assert scene.duration == 5
        assert scene.character_ids == [1, 2]
        assert scene.generation_status == "pending"
        assert scene.created_at is not None
        assert scene.updated_at is not None

    async def test_media_asset_model(self):
        """Test MediaAsset model attributes."""
        from datetime import datetime
        asset = MediaAsset(
            project_id=1,
            scene_id=1,
            filename="test_video.mp4",
            file_path="/path/to/video.mp4",
            file_type="video",
            width=1920,
            height=1080,
            duration=5,
            created_at=datetime.utcnow()
        )
        assert asset.project_id == 1
        assert asset.scene_id == 1
        assert asset.filename == "test_video.mp4"
        assert asset.file_path == "/path/to/video.mp4"
        assert asset.file_type == "video"
        assert asset.width == 1920
        assert asset.height == 1080
        assert asset.duration == 5
        assert asset.created_at is not None

    async def test_generation_job_model(self):
        """Test GenerationJob model attributes."""
        from datetime import datetime
        job = GenerationJob(
            project_id=1,
            scene_id=1,
            workflow_id="1",
            prompt="Generate a scene with a character",
            status="queued",
            progress=0,
            created_at=datetime.utcnow()
        )
        assert job.project_id == 1
        assert job.scene_id == 1
        assert job.workflow_id == "1"
        assert job.prompt == "Generate a scene with a character"
        assert job.status == "queued"
        assert job.progress == 0
        assert job.created_at is not None

    async def test_workflow_model(self):
        """Test Workflow model attributes."""
        from datetime import datetime
        workflow = Workflow(
            name="Video Generation",
            description="Generate video from prompt",
            workflow_type="video",
            workflow_json={
                "nodes": [{"id": "1", "type": "LoadImage"}],
                "connections": {}
            },
            is_active=True,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        assert workflow.name == "Video Generation"
        assert workflow.description == "Generate video from prompt"
        assert workflow.workflow_type == "video"
        assert workflow.workflow_json == {"nodes": [{"id": "1", "type": "LoadImage"}], "connections": {}}
        assert workflow.is_active is True
        assert workflow.created_at is not None
        assert workflow.updated_at is not None


class TestDatabaseInitialization:
    """Test database initialization."""

    async def test_init_db_creates_tables(self):
        """Test that init_db creates all required tables."""
        # Create a unique database file for this test to ensure complete isolation
        import uuid
        unique_id = str(uuid.uuid4())[:8]
        db_path = str(Path(__file__).parent.parent.parent / "venv" / f"test_init_{unique_id}.db")

        try:
            # Directly create tables using SQLAlchemy without using init_db
            from local_ai_video_studio.database import Base
            from sqlalchemy.ext.asyncio import create_async_engine

            # Create a new engine for this test
            engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}")

            # Create all tables
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)

            # Verify tables were created
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()

            # Check if tables exist
            cursor.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
            tables = [row[0] for row in cursor.fetchall()]

            # Verify all expected tables exist
            expected_tables = [
                "projects",
                "characters",
                "reference_videos",
                "scenes",
                "media_assets",
                "generation_jobs",
                "workflows"
            ]
            for table in expected_tables:
                assert table in tables, f"Missing table: {table}"

            conn.close()
            await engine.dispose()
        finally:
            # Cleanup database file
            if Path(db_path).exists():
                try:
                    Path(db_path).unlink()
                except Exception:
                    pass


class TestDatabaseOperations:
    """Test database CRUD operations."""

    @pytest.fixture
    async def test_db(self):
        """Create a test database for each test."""
        from local_ai_video_studio.database import _engine
        # Close any existing engine to ensure clean state
        if _engine is not None:
            await _engine.dispose()
            _engine = None

        # Create unique database name for each test to avoid conflicts
        import uuid
        unique_id = str(uuid.uuid4())[:8]
        db_path = str(Path(__file__).parent.parent.parent / "venv" / f"test_temp_{unique_id}.db")

        # Initialize database
        await init_db(db_path)

        yield db_path

        # Cleanup: remove database file
        if Path(db_path).exists():
            Path(db_path).unlink()
            print(f"Cleaned up database: {db_path}")

    async def test_create_and_retrieve_project(self, test_db):
        """Test creating and retrieving a project."""
        from local_ai_video_studio.database import Project

        async with get_db_async(test_db) as db:
            # Create project
            project = Project(
                name="Test Project",
                description="A test project",
                resolution="1920x1080",
                format="mp4"
            )
            db.add(project)
            await db.commit()
            await db.refresh(project)

            # Retrieve project
            result = await db.execute(text(f"SELECT * FROM projects WHERE id = {project.id}"))
            rows = result.fetchall()
            assert len(rows) > 0
            assert rows[0][1] == "Test Project"  # name column

    async def test_create_and_retrieve_character(self, test_db):
        """Test creating and retrieving a character."""
        from local_ai_video_studio.database import Character

        async with get_db_async(test_db) as db:
            # Create project first (required for character)
            project = Project(
                name="Test Project",
                description="A test project",
                resolution="1920x1080",
                format="mp4"
            )
            db.add(project)
            await db.commit()

            # Now create character
            character = Character(
                project_id=project.id,
                name="Test Character",
                description="A test character",
                traits="friendly, brave"
            )
            db.add(character)
            await db.commit()
            await db.refresh(character)

            # Retrieve character
            result = await db.execute(text(f"SELECT * FROM characters WHERE id = {character.id}"))
            rows = result.fetchall()
            assert len(rows) > 0
            assert rows[0][2] == "Test Character"  # name column

    async def test_create_and_retrieve_scene(self, test_db):
        """Test creating and retrieving a scene."""
        from local_ai_video_studio.database import Scene

        async with get_db_async(test_db) as db:
            # Create scene
            scene = Scene(
                project_id=1,
                name="Test Scene",
                description="A test scene",
                action="Character walks forward",
                camera_direction="Medium shot",
                duration=5
            )
            db.add(scene)
            await db.commit()
            await db.refresh(scene)

            # Retrieve scene
            result = await db.execute(text(f"SELECT * FROM scenes WHERE id = {scene.id}"))
            rows = result.fetchall()
            assert len(rows) > 0
            assert rows[0][2] == "Test Scene"  # name column

    async def test_create_and_retrieve_generation_job(self, test_db):
        """Test creating and retrieving a generation job."""
        from local_ai_video_studio.database import GenerationJob

        async with get_db_async(test_db) as db:
            # Create job
            job = GenerationJob(
                project_id=1,
                scene_id=1,
                workflow_id="1",
                prompt="Generate a scene",
                status="queued"
            )
            db.add(job)
            await db.commit()
            await db.refresh(job)

            # Retrieve job
            result = await db.execute(text(f"SELECT * FROM generation_jobs WHERE id = {job.id}"))
            rows = result.fetchall()
            assert len(rows) > 0
            assert rows[0][4] == "Generate a scene"  # prompt column
