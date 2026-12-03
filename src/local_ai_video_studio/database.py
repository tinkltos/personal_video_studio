"""
Database models and session management
"""
from datetime import datetime
from typing import Optional
from contextlib import asynccontextmanager

from aiosqlite import connect
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    Float,
    JSON,
    UniqueConstraint,
    Index,
    create_engine,
    MetaData,
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import Session, sessionmaker, relationship
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker

from local_ai_video_studio.config import get_settings

Base = declarative_base()
metadata = MetaData()

# Global async engine for database connections
_engine = None


class Project(Base):
    """Project model"""
    __tablename__ = "projects"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    resolution = Column(String(50), nullable=True)
    format = Column(String(50), nullable=True)
    status = Column(String(50), default="active")

    # Relationships
    characters = relationship("Character", back_populates="project", cascade="all, delete-orphan")
    reference_videos = relationship("ReferenceVideo", back_populates="project", cascade="all, delete-orphan")
    scenes = relationship("Scene", back_populates="project", cascade="all, delete-orphan")
    media_assets = relationship("MediaAsset", back_populates="project", cascade="all, delete-orphan")
    generation_jobs = relationship("GenerationJob", back_populates="project", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Project(id={self.id}, name={self.name!r})>"


class Character(Base):
    """Character model"""
    __tablename__ = "characters"

    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    traits = Column(Text, nullable=True)
    avatar_path = Column(String(500), nullable=True)
    appearance = Column(JSON, nullable=True)
    reference_image_path = Column(String(500), nullable=True)
    character_sheet_path = Column(String(500), nullable=True)
    visual_style = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    project = relationship("Project", back_populates="characters")
    scenes = relationship("Scene", secondary="scene_characters", back_populates="characters")
    references = relationship("CharacterReference", back_populates="character", cascade="all, delete-orphan", order_by="CharacterReference.position")

    def __repr__(self) -> str:
        return f"<Character(id={self.id}, name={self.name!r}, project_id={self.project_id})>"


class CharacterReference(Base):
    """Character reference photograph model"""
    __tablename__ = "character_references"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    character_id = Column(Integer, ForeignKey("characters.id", ondelete="CASCADE"), nullable=False, index=True)
    filename = Column(String(500), nullable=False)
    file_path = Column(String(500), nullable=False)
    thumbnail_path = Column(String(500), nullable=True)
    width = Column(Integer, nullable=True)
    height = Column(Integer, nullable=True)
    is_primary = Column(Boolean, default=False)
    position = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    character = relationship("Character", back_populates="references")
    
    def __repr__(self) -> str:
        return f"<CharacterReference(id={self.id}, character_id={self.character_id}, filename={self.filename!r})>"


class SceneCharacters(Base):
    """Junction table for many-to-many relationship between scenes and characters"""
    __tablename__ = "scene_characters"

    scene_id = Column(Integer, ForeignKey("scenes.id"), primary_key=True)
    character_id = Column(Integer, ForeignKey("characters.id"), primary_key=True)

    def __repr__(self) -> str:
        return f"<SceneCharacters(scene_id={self.scene_id}, character_id={self.character_id})>"


class ReferenceVideo(Base):
    """Reference video model"""
    __tablename__ = "reference_videos"

    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    file_path = Column(String(500), nullable=False)
    thumbnail_path = Column(String(500), nullable=True)
    duration = Column(Float, nullable=True)  # in seconds
    width = Column(Integer, nullable=True)
    height = Column(Integer, nullable=True)
    fps = Column(Float, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    project = relationship("Project", back_populates="reference_videos")
    reference_frames = relationship("ReferenceFrame", back_populates="video", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<ReferenceVideo(id={self.id}, name={self.name!r}, project_id={self.project_id})>"


class ReferenceFrame(Base):
    """Reference video frames model"""
    __tablename__ = "reference_frames"

    id = Column(Integer, primary_key=True, autoincrement=True)
    video_id = Column(Integer, ForeignKey("reference_videos.id"), nullable=False)
    filename = Column(String(500), nullable=False)
    file_path = Column(String(500), nullable=False)
    timestamp = Column(Float, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    video = relationship("ReferenceVideo", back_populates="reference_frames")

    def __repr__(self) -> str:
        return f"<ReferenceFrame(id={self.id}, filename={self.filename!r})>"


class Scene(Base):
    """Scene model"""
    __tablename__ = "scenes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    name = Column(String(255), nullable=True)
    description = Column(Text, nullable=True)
    action = Column(Text, nullable=True)
    camera_direction = Column(String(100), nullable=True)
    duration = Column(Float, nullable=True)
    character_ids = Column(JSON, nullable=True)
    background_image_path = Column(String(500), nullable=True)
    generation_status = Column(String(50), default="pending")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    project = relationship("Project", back_populates="scenes")
    characters = relationship("Character", secondary="scene_characters", back_populates="scenes")
    media_assets = relationship("MediaAsset", back_populates="scene", cascade="all, delete-orphan")
    generation_jobs = relationship("GenerationJob", back_populates="scene", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Scene(id={self.id}, name={self.name!r}, project_id={self.project_id})>"


class MediaAsset(Base):
    """Media asset model"""
    __tablename__ = "media_assets"

    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    scene_id = Column(Integer, ForeignKey("scenes.id"), nullable=True)
    filename = Column(String(500), nullable=False)
    file_path = Column(String(500), nullable=False)
    file_type = Column(String(50), nullable=False)
    width = Column(Integer, nullable=True)
    height = Column(Integer, nullable=True)
    duration = Column(Float, nullable=True)
    thumbnail_path = Column(String(500), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    project = relationship("Project", back_populates="media_assets")
    scene = relationship("Scene", back_populates="media_assets")

    def __repr__(self) -> str:
        return f"<MediaAsset(id={self.id}, filename={self.filename!r})>"


class GenerationJob(Base):
    """Generation job model"""
    __tablename__ = "generation_jobs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    scene_id = Column(Integer, ForeignKey("scenes.id"), nullable=True)
    workflow_id = Column(String(100), nullable=False)
    prompt = Column(Text, nullable=True)
    status = Column(String(50), default="queued")
    progress = Column(Integer, default=0)
    error_message = Column(Text, nullable=True)
    workflow_data = Column(JSON, nullable=True)
    input_data = Column(JSON, nullable=True)
    output_path = Column(String(500), nullable=True)
    file_path = Column(String(500), nullable=True)
    comfyui_prompt_id = Column(String(100), nullable=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    resolution = Column(String(50), nullable=True)

    # Relationships
    project = relationship("Project", back_populates="generation_jobs")
    scene = relationship("Scene", back_populates="generation_jobs")

    def __repr__(self) -> str:
        return f"<GenerationJob(id={self.id}, status={self.status!r}, project_id={self.project_id})>"


class Workflow(Base):
    """Workflow definition model"""
    __tablename__ = "workflows"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    workflow_type = Column(String(50), nullable=False)  # image, video
    workflow_json = Column(JSON, nullable=False)  # Full workflow JSON
    input_mapping = Column(JSON, nullable=True)  # Field mapping configuration
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def __repr__(self) -> str:
        return f"<Workflow(id={self.id}, name={self.name!r}, type={self.workflow_type!r})>"


class ComfyUIConnection(Base):
    """ComfyUI connection status model"""
    __tablename__ = "comfyui_connection"

    id = Column(Integer, primary_key=True, autoincrement=True)
    base_url = Column(String(500), nullable=False, unique=True)
    is_connected = Column(Boolean, default=False)
    last_check = Column(DateTime, nullable=True)
    gpu_info = Column(JSON, nullable=True)  # GPU statistics
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def __repr__(self) -> str:
        return f"<ComfyUIConnection(id={self.id}, url={self.base_url!r}, connected={self.is_connected})>"


def get_db(db_path: str = None):
    """Get database session as a context manager.

    Args:
        db_path: Optional database path. If not provided, uses settings.database_url.

    Returns:
        SQLAlchemy Session context manager

    Usage:
        async with get_db() as db:
            # Use db for queries
            pass
    """
    settings = get_settings()
    database_url = db_path if db_path else settings.__dict__.get('DATABASE_URL')

    # For a file path, create a proper SQLite URL
    if db_path and not database_url.startswith("sqlite"):
        database_url = f"sqlite:///{db_path}"

    # Create engine
    engine = create_engine(
        database_url,
        connect_args={"check_same_thread": False} if "sqlite" in database_url else {}
    )

    # Create session
    SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

    return SessionLocal()


@asynccontextmanager
async def get_db(db_path: str = None):
    """Get async database session as an async context manager.

    Args:
        db_path: Optional database path. If not provided, uses settings.database_url.

    Returns:
        SQLAlchemy AsyncSession context manager

    Usage:
        async with get_db() as db:
            # Use db for queries
            pass
    """
    global _engine

    settings = get_settings()
    database_url = db_path if db_path else settings.__dict__.get('DATABASE_URL')

    # For a file path, create a proper SQLite URL
    if db_path and not database_url.startswith("sqlite"):
        database_url = f"sqlite:///{db_path}"

    # Create or get the global engine
    if _engine is None:
        # For file paths, ensure proper SQLite URL format
        if db_path and not database_url.startswith("sqlite"):
            database_url = f"sqlite:///{db_path}"

        # Replace sqlite:/// with sqlite+aiosqlite:/// for async support
        # Only do this if not already using aiosqlite
        if database_url.startswith("sqlite:///"):
            database_url = database_url.replace("sqlite:///", "sqlite+aiosqlite:///")

        _engine = create_async_engine(database_url)

    # Create async session factory
    async_session = async_sessionmaker(
        _engine,
        class_=AsyncSession,
        expire_on_commit=False
    )

    async with async_session() as session:
        yield session


async def get_db_connection():
    """Get database connection"""
    settings = get_settings()
    conn = await connect(settings.database_url)
    conn.row_factory = dict  # Return rows as dictionaries
    return conn


async def init_db(db_path: str = None):
    """Initialize database tables.

    Args:
        db_path: Optional database path. If not provided, uses settings.database_url.
    """
    global _engine

    settings = get_settings()
    database_url = db_path if db_path else settings.__dict__.get('DATABASE_URL')

    # For a file path, create a proper SQLite URL
    if db_path and not database_url.startswith("sqlite"):
        database_url = f"sqlite:///{db_path}"

    # Create or get the global engine
    if _engine is None:
        # For file paths, ensure proper SQLite URL format
        if db_path and not database_url.startswith("sqlite"):
            database_url = f"sqlite:///{db_path}"

        # Replace sqlite:/// with sqlite+aiosqlite:/// for async support
        # Only do this if not already using aiosqlite
        if database_url.startswith("sqlite:///"):
            database_url = database_url.replace("sqlite:///", "sqlite+aiosqlite:///")

        _engine = create_async_engine(database_url)

    # Create all tables using SQLAlchemy metadata
    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
