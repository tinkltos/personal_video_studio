"""
FastAPI routes for Local AI Video Studio
"""
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import uuid4

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import text

from local_ai_video_studio.config import get_settings
from local_ai_video_studio.database import (
    Character,
    GenerationJob,
    MediaAsset,
    Project,
    ReferenceFrame,
    ReferenceVideo,
    Scene,
    Workflow,
    get_db,
    init_db,
)
from local_ai_video_studio.media_processor import MediaProcessor, MediaProcessorError
from local_ai_video_studio.comfyui_adapter import ComfyUIAdapter, ComfyUIError
from local_ai_video_studio.workflows import get_workflow_registry


def parse_json_field(value: Optional[str]) -> Optional[Dict[str, Any]]:
    """Parse a JSON string field from the database into a dictionary."""
    if value is None or value == "":
        return None
    if isinstance(value, dict):
        return value
    try:
        parsed = json.loads(value)
        if isinstance(parsed, dict):
            return parsed
        return None
    except (json.JSONDecodeError, TypeError):
        return None


def parse_json_field_safe(value: Optional[str]) -> Optional[str]:
    """Parse a JSON string field safely, returning JSON string for valid JSON or None."""
    if value is None or value == "":
        return None
    if isinstance(value, dict):
        return json.dumps(value)
    try:
        parsed = json.loads(value)
        if isinstance(parsed, dict):
            return json.dumps(parsed)
        return None
    except (json.JSONDecodeError, TypeError):
        return None


def serialize_character_ids(character_ids: Optional[list]) -> Optional[str]:
    """Serialize character IDs list to JSON string format.
    
    Converts list of character IDs to list of dicts: [1, 2, 3] -> [{"character_id": 1}, {"character_id": 2}]
    """
    if not character_ids:
        return None
    
    character_ids_list = []
    for char_id in character_ids:
        character_ids_list.append({"character_id": int(char_id)})
    
    return json.dumps(character_ids_list)

# Initialize router
router = APIRouter(prefix="/api", tags=["API"])

# Frontend compatibility router (no /api prefix)
frontend_router = APIRouter(tags=["Frontend"])

# Initialize database on first import
import asyncio

async def init_db_if_needed():
    try:
        async with get_db() as db:
            await init_db()
    except Exception as e:
        print(f"Database initialization error: {e}")

# Root endpoint
@router.get("/")
async def root():
    """Root endpoint"""
    return {"message": "Local AI Video Studio API", "version": "0.1.0"}

# Health check endpoint
@router.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy"}


# Models
class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    resolution: Optional[str] = None
    format: Optional[str] = None


class ProjectResponse(BaseModel):
    id: int
    name: str
    description: Optional[str]
    resolution: Optional[str] = None
    format: Optional[str] = None
    status: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class CharacterCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    appearance: Optional[Dict[str, Any]] = None
    reference_image: Optional[UploadFile] = None
    character_sheet: Optional[UploadFile] = None
    visual_style: Optional[Dict[str, Any]] = None

    @field_validator("appearance", "visual_style", mode="before")
    @classmethod
    def parse_json_fields(cls, v):
        return parse_json_field(v)


class CharacterResponse(BaseModel):
    id: int
    project_id: Optional[int]
    name: str
    description: Optional[str]
    appearance: Optional[Dict[str, Any]] = None
    reference_image_path: Optional[str] = None
    character_sheet_path: Optional[str] = None
    visual_style: Optional[Dict[str, Any]] = None
    traits: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    @field_validator("appearance", "visual_style", mode="before")
    @classmethod
    def parse_json_fields(cls, v):
        return parse_json_field(v)

    class Config:
        from_attributes = True


class ReferenceVideoCreate(BaseModel):
    project_id: int
    description: Optional[str] = None


class ReferenceVideoResponse(BaseModel):
    id: int
    project_id: int
    filename: str
    file_path: str
    thumbnail_path: Optional[str]
    duration: Optional[float]
    width: Optional[int]
    height: Optional[int]
    fps: Optional[float]
    created_at: datetime

    class Config:
        from_attributes = True


class SceneCreate(BaseModel):
    name: Optional[str] = None
    description: str = Field(..., min_length=1)
    action: Optional[str] = None
    camera_direction: Optional[str] = None
    duration: Optional[float] = None
    characters: Optional[List[int]] = None


def parse_characters_field(value: Optional[str]) -> Optional[List[int]]:
    """Parse characters field from JSON string to list of ints."""
    if not value:
        return None
    try:
        parsed = json.loads(value)
        if isinstance(parsed, list):
            return [int(item["character_id"]) for item in parsed]
        return None
    except (json.JSONDecodeError, TypeError, KeyError, ValueError):
        return None


class SceneResponse(BaseModel):
    id: int
    project_id: int
    name: Optional[str] = None
    description: str
    action: Optional[str] = None
    camera_direction: Optional[str] = None
    duration: Optional[float] = None
    characters: Optional[List[int]] = Field(default=None, validation_alias="character_ids")
    generation_status: Optional[str] = "pending"
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

    @field_validator("generation_status", mode="before")
    @classmethod
    def validate_generation_status(cls, v):
        return v or "pending"

    @field_validator("characters", mode="before")
    @classmethod
    def parse_characters(cls, v):
        return parse_characters_field(v)


class MediaAssetResponse(BaseModel):
    id: int
    project_id: int
    scene_id: Optional[int]
    filename: str
    file_path: str
    file_type: str
    width: Optional[int]
    height: Optional[int]
    duration: Optional[float]
    thumbnail_path: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class GenerationJobCreate(BaseModel):
    project_id: int
    scene_id: Optional[int] = None
    workflow_id: str = Field(..., min_length=1)
    prompt: Optional[str] = None


class GenerationJobResponse(BaseModel):
    id: int
    project_id: int
    scene_id: Optional[int]
    workflow_id: str
    prompt: Optional[str]
    status: Optional[str] = None
    progress: Optional[int] = None
    error_message: Optional[str] = None
    comfyui_prompt_id: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class WorkflowResponse(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    workflow_type: str
    is_active: bool = True
    input_mapping: Optional[Dict[str, Any]] = None
    workflow_json: Optional[Dict[str, Any]] = None

    class Config:
        from_attributes = True


class ComfyUIStatusResponse(BaseModel):
    connected: bool
    server_info: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


# Routes
@router.on_event("startup")
async def startup_event():
    """Initialize database on startup"""
    await init_db_if_needed()


@router.get("/")
async def root():
    """Root endpoint"""
    return {
        "name": "Local AI Video Studio",
        "version": "0.1.0",
        "status": "running",
    }


# Project routes
@router.post("/projects", response_model=ProjectResponse, status_code=201)
async def create_project(project: ProjectCreate):
    """Create a new project"""
    async with get_db() as db:
        now = datetime.now(timezone.utc)
        result = await db.execute(
            text("INSERT INTO projects (name, description, resolution, format, status, created_at, updated_at) VALUES (:name, :description, :resolution, :format, :status, :created_at, :updated_at)"),
            {"name": project.name, "description": project.description, "resolution": project.resolution, "format": project.format, "status": "active", "created_at": now, "updated_at": now},
        )
        await db.commit()

        project_id = result.lastrowid

        result = await db.execute(text("SELECT * FROM projects WHERE id = :project_id"), {"project_id": project_id})
        row = result.one()

        return ProjectResponse(**row._asdict())


@router.get("/projects", response_model=List[ProjectResponse])
async def list_projects():
    """List all projects"""
    async with get_db() as db:
        result = await db.execute(text("SELECT * FROM projects ORDER BY created_at DESC"))
        rows = result.all()

        return [ProjectResponse(**row._asdict()) for row in rows]


@router.get("/projects/{project_id}", response_model=ProjectResponse)
async def get_project(project_id: int):
    """Get a project by ID"""
    async with get_db() as db:
        result = await db.execute(text("SELECT * FROM projects WHERE id = :project_id"), {"project_id": project_id})
        row = result.fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="Project not found")

        return ProjectResponse(**row._asdict())


@router.put("/projects/{project_id}", response_model=ProjectResponse)
async def update_project(project_id: int, project: ProjectCreate):
    """Update an existing project"""
    async with get_db() as db:
        result = await db.execute(
            text("UPDATE projects SET name = :name, description = :description, resolution = :resolution, format = :format, updated_at = :updated_at WHERE id = :project_id"),
            {"name": project.name, "description": project.description, "resolution": project.resolution, "format": project.format, "updated_at": datetime.now(timezone.utc), "project_id": project_id},
        )
        await db.commit()

        result = await db.execute(text("SELECT * FROM projects WHERE id = :project_id"), {"project_id": project_id})
        row = result.fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="Project not found")

        return ProjectResponse(**row._asdict())


@router.delete("/projects/{project_id}")
async def delete_project(project_id: int):
    """Delete a project"""
    async with get_db() as db:
        await db.execute(text("DELETE FROM projects WHERE id = :project_id"), {"project_id": project_id})
        await db.commit()

        return {"success": True, "project_id": project_id}


# Flat routes for testing compatibility (list/create only - no project_id filtering)
@router.post("/characters", response_model=CharacterResponse, status_code=201)
async def create_character_flat(character_data: Dict[str, Any]):
    """Create a new character (flat route for testing)"""
    async with get_db() as db:
        now = datetime.now(timezone.utc)
        
        appearance = character_data.get("appearance")
        visual_style = character_data.get("visual_style")
        
        result = await db.execute(
            text("INSERT INTO characters (project_id, name, description, traits, appearance, reference_image_path, character_sheet_path, visual_style, created_at, updated_at) VALUES (NULL, :name, :description, :traits, :appearance, :reference_image_path, :character_sheet_path, :visual_style, :created_at, :updated_at)"),
            {
                "name": character_data["name"],
                "description": character_data.get("description", ""),
                "traits": character_data.get("traits", ""),
                "appearance": json.dumps(appearance) if appearance else None,
                "reference_image_path": character_data.get("reference_image_path"),
                "character_sheet_path": character_data.get("character_sheet_path"),
                "visual_style": json.dumps(visual_style) if visual_style else None,
                "created_at": now,
                "updated_at": now,
            },
        )
        await db.commit()

        character_id = result.lastrowid

        result = await db.execute(text("SELECT * FROM characters WHERE id = :character_id"), {"character_id": character_id})
        row = result.fetchone()

        return CharacterResponse(**row._asdict())


@router.get("/projects/{project_id}/characters/{character_id}", response_model=CharacterResponse)
async def get_character(project_id: int, character_id: int):
    """Get a character by ID"""
    async with get_db() as db:
        result = await db.execute(
            text("SELECT * FROM characters WHERE id = :character_id AND project_id = :project_id"),
            {"character_id": character_id, "project_id": project_id}
        )
        row = result.fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="Character not found")

        return CharacterResponse(**row._asdict())


@router.get("/characters/{character_id}", response_model=CharacterResponse)
async def get_character(character_id: int):
    """Get a specific character by ID"""
    async with get_db() as db:
        result = await db.execute(
            text("SELECT * FROM characters WHERE id = :character_id"),
            {"character_id": character_id}
        )
        row = result.fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="Character not found")

        return CharacterResponse(**row._asdict())


@router.get("/characters", response_model=List[CharacterResponse])
async def list_characters():
    """List all characters (flat route for testing)"""
    async with get_db() as db:
        result = await db.execute(text("SELECT * FROM characters ORDER BY created_at DESC"))
        rows = result.all()

        return [CharacterResponse(**row._asdict()) for row in rows]


@router.get("/reference-videos", response_model=List[ReferenceVideoResponse])
async def list_reference_videos_flat():
    """List all reference videos (flat route for testing)"""
    async with get_db() as db:
        result = await db.execute(text("SELECT * FROM reference_videos ORDER BY created_at DESC"))
        rows = result.all()

        return [ReferenceVideoResponse(**row._asdict()) for row in rows]


@router.get("/scenes", response_model=List[SceneResponse])
async def list_scenes_flat():
    """List all scenes (flat route for testing)"""
    async with get_db() as db:
        result = await db.execute(text("SELECT * FROM scenes ORDER BY created_at DESC"))
        rows = result.all()

        return [SceneResponse(**row._asdict()) for row in rows]


@router.get("/jobs", response_model=List[GenerationJobResponse])
async def list_generation_jobs_flat():
    """List all generation jobs (flat route for testing)"""
    async with get_db() as db:
        result = await db.execute(text("SELECT * FROM generation_jobs ORDER BY created_at DESC"))
        rows = result.all()

        return [GenerationJobResponse(**row._asdict()) for row in rows]


# Media gallery routes (aliases for frontend compatibility)
@router.get("/media-gallery", response_model=List[MediaAssetResponse])
async def list_media_gallery():
    """List all media assets (alias for frontend)"""
    async with get_db() as db:
        result = await db.execute(text("SELECT * FROM media_assets ORDER BY created_at DESC"))
        rows = result.all()

        return [MediaAssetResponse(**row._asdict()) for row in rows]


# Frontend compatibility routes (no /api prefix)
@frontend_router.get("/media-gallery", response_model=List[MediaAssetResponse])
async def list_media_gallery_frontend():
    """List all media assets (frontend compatibility)"""
    async with get_db() as db:
        result = await db.execute(text("SELECT * FROM media_assets ORDER BY created_at DESC"))
        rows = result.all()

        return [MediaAssetResponse(**row._asdict()) for row in rows]


@router.get("/media", response_model=List[MediaAssetResponse])
async def list_media_flat():
    """List all media assets (flat route for testing)"""
    async with get_db() as db:
        result = await db.execute(text("SELECT * FROM media_assets ORDER BY created_at DESC"))
        rows = result.all()

        return [MediaAssetResponse(**row._asdict()) for row in rows]


# Character routes
@router.post("/projects/{project_id}/characters", response_model=CharacterResponse, status_code=201)
async def create_character(
    project_id: int,
    name: str = Form(...),
    description: str = Form(""),
    appearance: str = Form(""),
    reference_image: Optional[UploadFile] = File(None),
    character_sheet: Optional[UploadFile] = File(None),
    visual_style: str = Form(""),
):
    """Create a new character"""
    processor = MediaProcessor()

    # Parse JSON fields safely
    appearance_data = parse_json_field_safe(appearance)
    visual_style_data = parse_json_field_safe(visual_style)

    async with get_db() as db:
        # Verify project exists
        result = await db.execute(text("SELECT * FROM projects WHERE id = :project_id"), {"project_id": project_id})
        project = result.fetchone()
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")

        # Handle reference image upload
        reference_image_path = None
        if reference_image:
            upload_dir = get_settings().upload_dir / "characters"
            upload_dir.mkdir(parents=True, exist_ok=True)

            filename = f"{uuid4()}_{reference_image.filename}"
            file_path = upload_dir / filename

            with open(file_path, "wb") as f:
                content = await reference_image.read()
                f.write(content)

            reference_image_path = str(file_path)

        # Handle character sheet upload
        character_sheet_path = None
        if character_sheet:
            upload_dir = get_settings().upload_dir / "characters"
            upload_dir.mkdir(parents=True, exist_ok=True)

            filename = f"{uuid4()}_{character_sheet.filename}"
            file_path = upload_dir / filename

            with open(file_path, "wb") as f:
                content = await character_sheet.read()
                f.write(content)

            character_sheet_path = str(file_path)

        # Insert character
        now = datetime.now(timezone.utc)
        result = await db.execute(
            text("""INSERT INTO characters
               (project_id, name, description, appearance, reference_image_path,
                character_sheet_path, visual_style, created_at, updated_at)
               VALUES (:project_id, :name, :description, :appearance, :reference_image_path,
                :character_sheet_path, :visual_style, :created_at, :updated_at)"""),
            {
                "project_id": project_id,
                "name": name,
                "description": description,
                "appearance": appearance_data,
                "reference_image_path": reference_image_path,
                "character_sheet_path": character_sheet_path,
                "visual_style": visual_style_data,
                "created_at": now,
                "updated_at": now,
            },
        )
        await db.commit()

        character_id = result.lastrowid

        result = await db.execute(text("SELECT * FROM characters WHERE id = :character_id"), {"character_id": character_id})
        row = result.fetchone()

        return CharacterResponse(**row._asdict())


@router.get("/projects/{project_id}/characters", response_model=List[CharacterResponse])
async def list_characters(project_id: int):
    """List all characters for a project"""
    async with get_db() as db:
        result = await db.execute(
            text("SELECT * FROM characters WHERE project_id = :project_id ORDER BY created_at DESC"),
            {"project_id": project_id}
        )
        rows = result.all()

        return [CharacterResponse(**row._asdict()) for row in rows]


@router.put("/characters/{character_id}", response_model=CharacterResponse)
async def update_character(character_id: int, character: CharacterCreate):
    """Update an existing character (no file uploads)"""
    async with get_db() as db:
        # Check if character exists
        result = await db.execute(text("SELECT * FROM characters WHERE id = :character_id"), {"character_id": character_id})
        row = result.fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="Character not found")

        now = datetime.now(timezone.utc)
        await db.execute(
            text("""UPDATE characters
               SET name = :name, description = :description, appearance = :appearance,
                   visual_style = :visual_style, updated_at = :updated_at
               WHERE id = :character_id"""),
            {
                "name": character.name,
                "description": character.description,
                "appearance": character.appearance,
                "visual_style": character.visual_style,
                "updated_at": now,
                "character_id": character_id
            },
        )
        await db.commit()

        result = await db.execute(text("SELECT * FROM characters WHERE id = :character_id"), {"character_id": character_id})
        row = result.fetchone()

        return CharacterResponse(**row._asdict())


@router.delete("/characters/{character_id}")
async def delete_character(character_id: int):
    """Delete a character"""
    async with get_db() as db:
        result = await db.execute(text("DELETE FROM characters WHERE id = :character_id"), {"character_id": character_id})
        await db.commit()

        if result.rowcount == 0:
            raise HTTPException(status_code=404, detail="Character not found")

        return {"success": True, "character_id": character_id}


# Reference video routes
@router.post("/projects/{project_id}/reference-videos", response_model=ReferenceVideoResponse)
async def upload_reference_video(
    project_id: int,
    file: UploadFile = File(...),
):
    """Upload a reference video"""
    processor = MediaProcessor()

    # Validate file
    if not processor.validate_video(Path(file.filename)):
        raise HTTPException(status_code=400, detail="Invalid video file")

    async with get_db() as db:
        # Save video file
        upload_dir = get_settings().upload_dir / "reference-videos"
        upload_dir.mkdir(parents=True, exist_ok=True)

        filename = f"{uuid4()}_{file.filename}"
        file_path = upload_dir / filename

        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)

        # Get video info
        video_info = await processor.get_video_info(file_path)

        # Insert reference video record
        import datetime
        result = await db.execute(
            text("""INSERT INTO reference_videos
               (project_id, name, filename, file_path, duration, width, height, fps, created_at)
               VALUES (:project_id, :name, :filename, :file_path, :duration, :width, :height, :fps, :created_at)"""),
            {
                "project_id": project_id,
                "name": filename,
                "filename": filename,
                "file_path": str(file_path),
                "duration": video_info.get("duration"),
                "width": video_info.get("width"),
                "height": video_info.get("height"),
                "fps": video_info.get("fps"),
                "created_at": datetime.now(timezone.utc),
            },
        )
        await db.commit()

        video_id = result.lastrowid

        # Generate thumbnail
        thumbnail_path = None
        try:
            thumb_path = await processor.generate_thumbnail(file_path, time=1.0)
            thumb_filename = f"thumb_{uuid4()}.jpg"
            thumb_path = get_media_root() / "thumbnails" / thumb_filename
            thumb_path.parent.mkdir(parents=True, exist_ok=True)

            thumb_path.write_bytes(thumb_path.read_bytes())
            thumbnail_path = str(thumb_path)
        except Exception as e:
            print(f"Thumbnail generation error: {e}")

        # Update with thumbnail path
        await db.execute(
            text("UPDATE reference_videos SET thumbnail_path = ? WHERE id = ?"),
            (thumbnail_path, video_id),
        )
        await db.commit()

        result = await db.execute(text("SELECT * FROM reference_videos WHERE id = :video_id"), {"video_id": video_id})
        row = result.fetchone()

        return ReferenceVideoResponse(**row._asdict())


@router.get("/projects/{project_id}/reference-videos", response_model=List[ReferenceVideoResponse])
async def list_reference_videos(project_id: int):
    """List all reference videos for a project"""
    async with get_db() as db:
        result = await db.execute(
            text("SELECT * FROM reference_videos WHERE project_id = :project_id ORDER BY created_at DESC"),
            {"project_id": project_id}
        )
        rows = result.all()

        return [ReferenceVideoResponse(**row._asdict()) for row in rows]


@router.delete("/reference-videos/{video_id}")
async def delete_reference_video(video_id: int):
    """Delete a reference video"""
    async with get_db() as db:
        result = await db.execute(text("DELETE FROM reference_videos WHERE id = :video_id"), {"video_id": video_id})
        await db.commit()

        if result.rowcount == 0:
            raise HTTPException(status_code=404, detail="Reference video not found")

        return {"success": True, "video_id": video_id}


# Scene routes
@router.post("/projects/{project_id}/scenes", response_model=SceneResponse)
async def create_scene(project_id: int, scene: SceneCreate):
    """Create a new scene"""
    async with get_db() as db:
        # Insert scene
        now = datetime.now(timezone.utc)
        
        # Serialize character IDs to JSON string format
        character_ids_json = serialize_character_ids(scene.characters)
        
        result = await db.execute(
            text("""INSERT INTO scenes
               (project_id, name, description, action, camera_direction, duration, character_ids, created_at, updated_at)
               VALUES (:project_id, :name, :description, :action, :camera_direction, :duration, :character_ids, :created_at, :updated_at)"""),
            {
                "project_id": project_id,
                "name": scene.name,
                "description": scene.description,
                "action": scene.action,
                "camera_direction": scene.camera_direction,
                "duration": scene.duration,
                "character_ids": character_ids_json,
                "created_at": now,
                "updated_at": now,
            },
        )
        await db.commit()

        scene_id = result.lastrowid

        result = await db.execute(text("SELECT * FROM scenes WHERE id = :scene_id"), {"scene_id": scene_id})
        row = result.fetchone()

        return SceneResponse(**row._asdict())


@router.get("/scenes/{scene_id}", response_model=SceneResponse)
async def get_scene(scene_id: int):
    """Get a specific scene by ID"""
    async with get_db() as db:
        result = await db.execute(text("SELECT * FROM scenes WHERE id = :scene_id"), {"scene_id": scene_id})
        row = result.fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="Scene not found")

        return SceneResponse(**row._asdict())


@router.get("/projects/{project_id}/scenes", response_model=List[SceneResponse])
async def list_scenes(project_id: int):
    """List all scenes for a project"""
    async with get_db() as db:
        result = await db.execute(
            text("SELECT * FROM scenes WHERE project_id = :project_id ORDER BY created_at DESC"),
            {"project_id": project_id}
        )
        rows = result.all()

        return [SceneResponse(**row._asdict()) for row in rows]


@router.put("/scenes/{scene_id}", response_model=SceneResponse)
async def update_scene(scene_id: int, scene: SceneCreate):
    """Update an existing scene"""
    async with get_db() as db:
        result = await db.execute(text("SELECT * FROM scenes WHERE id = :scene_id"), {"scene_id": scene_id})
        row = result.fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="Scene not found")

        # Serialize character IDs to JSON string format
        character_ids_json = serialize_character_ids(scene.characters)
        
        await db.execute(
            text("""UPDATE scenes
               SET name = :name, description = :description, action = :action, camera_direction = :camera_direction,
                   duration = :duration, character_ids = :character_ids, updated_at = :updated_at
               WHERE id = :scene_id"""),
            {
                "name": scene.name,
                "description": scene.description,
                "action": scene.action,
                "camera_direction": scene.camera_direction,
                "duration": scene.duration,
                "character_ids": character_ids_json,
                "updated_at": datetime.now(timezone.utc),
                "scene_id": scene_id
            },
        )
        await db.commit()

        result = await db.execute(text("SELECT * FROM scenes WHERE id = :scene_id"), {"scene_id": scene_id})
        row = result.fetchone()

        return SceneResponse(**row._asdict())


@router.delete("/scenes/{scene_id}")
async def delete_scene(scene_id: int):
    """Delete a scene"""
    async with get_db() as db:
        result = await db.execute(text("DELETE FROM scenes WHERE id = :scene_id"), {"scene_id": scene_id})
        await db.commit()

        if result.rowcount == 0:
            raise HTTPException(status_code=404, detail="Scene not found")

        return {"success": True, "scene_id": scene_id}


# Media asset routes
@router.get("/media/{media_id}", response_model=MediaAssetResponse)
async def get_media(media_id: int):
    """Get a media asset by ID"""
    async with get_db() as db:
        result = await db.execute(text("SELECT * FROM media_assets WHERE id = :media_id"), {"media_id": media_id})
        row = result.fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="Media asset not found")

        return MediaAssetResponse(**row._asdict())


@router.delete("/media/{media_id}")
async def delete_media(media_id: int):
    """Delete a media asset"""
    async with get_db() as db:
        result = await db.execute(text("DELETE FROM media_assets WHERE id = :media_id"), {"media_id": media_id})
        await db.commit()

        if result.rowcount == 0:
            raise HTTPException(status_code=404, detail="Media asset not found")

        return {"success": True, "media_id": media_id}


@router.get("/media/{media_id}/download")
async def download_media(media_id: int):
    """Download a media asset"""
    async with get_db() as db:
        result = await db.execute(text("SELECT file_path FROM media_assets WHERE id = :media_id"), {"media_id": media_id})
        row = result.fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="Media asset not found")

        file_path = Path(row.file_path)

        if not file_path.exists():
            raise HTTPException(status_code=404, detail="File not found")

        return FileResponse(file_path)


# Generation job routes
@router.post("/projects/{project_id}/generation-jobs", response_model=GenerationJobResponse)
async def create_generation_job(job: GenerationJobCreate):
    """Create a new generation job"""
    async with get_db() as db:
        # Get workflow
        workflow_registry = get_workflow_registry()
        workflow = workflow_registry.get_workflow(job.workflow_id)

        if not workflow:
            raise HTTPException(status_code=404, detail="Workflow not found")

        # Insert job
        now = datetime.now(timezone.utc)
        result = await db.execute(
            text("""INSERT INTO generation_jobs
               (project_id, scene_id, workflow_id, prompt, status, progress, created_at)
               VALUES (:project_id, :scene_id, :workflow_id, :prompt, :status, :progress, :created_at)"""),
            {"project_id": job.project_id, "scene_id": job.scene_id, "workflow_id": job.workflow_id, 
             "prompt": job.prompt, "status": "queued", "progress": 0, "created_at": now},
        )
        await db.commit()

        job_id = result.lastrowid

        result = await db.execute(text("SELECT * FROM generation_jobs WHERE id = :job_id"), {"job_id": job_id})
        row = result.fetchone()

        return GenerationJobResponse(**row._asdict())


@router.get("/projects/{project_id}/generation-jobs", response_model=List[GenerationJobResponse])
async def list_generation_jobs(project_id: int):
    """List all generation jobs for a project"""
    async with get_db() as db:
        result = await db.execute(
            text("SELECT * FROM generation_jobs WHERE project_id = :project_id ORDER BY created_at DESC"),
            {"project_id": project_id}
        )
        rows = result.all()

        return [GenerationJobResponse(**row._asdict()) for row in rows]


@router.get("/generation-jobs/{job_id}", response_model=GenerationJobResponse)
async def get_generation_job(job_id: int):
    """Get a generation job by ID"""
    async with get_db() as db:
        result = await db.execute(text("SELECT * FROM generation_jobs WHERE id = ?"), (job_id,))
        row = result.fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="Generation job not found")

        return GenerationJobResponse(**row._asdict())


@router.get("/generation-jobs/{job_id}/cancel")
async def cancel_generation_job(job_id: int):
    """Cancel a generation job"""
    async with get_db() as db:
        result = await db.execute(text("SELECT * FROM generation_jobs WHERE id = :job_id"), {"job_id": job_id})
        row = result.fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="Generation job not found")

        if row.status in ["completed", "failed", "cancelled"]:
            raise HTTPException(status_code=400, detail="Job cannot be cancelled")

        # Update status
        await db.execute(
            text("UPDATE generation_jobs SET status = 'cancelled' WHERE id = :id"),
            {"id": job_id},
        )
        await db.commit()

        return {"success": True, "job_id": job_id}


# Workflow routes
@router.get("/workflows", response_model=List[WorkflowResponse])
async def list_workflows(workflow_type: Optional[str] = Query(None)):
    """List all workflows from registry"""
    workflow_registry = get_workflow_registry()
    workflows = workflow_registry.list_workflows(workflow_type)
    
    return [
        WorkflowResponse(
            id=workflow_id,
            name=wf.name,
            description=wf.description,
            workflow_type=wf.workflow_type,
            input_mapping=wf.input_mapping,
            workflow_json=wf.workflow_json
        )
        for workflow_id, wf in workflow_registry.workflows.items()
        if workflow_type is None or wf.workflow_type == workflow_type
    ]


@router.get("/workflows/{workflow_id}", response_model=WorkflowResponse)
async def get_workflow(workflow_id: str):
    """Get a workflow by ID from registry or database"""
    # Try registry first (for built-in workflows)
    workflow_registry = get_workflow_registry()
    workflow = workflow_registry.get_workflow(workflow_id)
    
    if workflow:
        return WorkflowResponse(
            id=workflow_id,
            name=workflow.name,
            description=workflow.description,
            workflow_type=workflow.workflow_type,
            input_mapping=workflow.input_mapping,
            workflow_json=workflow.workflow_json,
        )
    
    # Fall back to database
    async with get_db() as db:
        result = await db.execute(text("SELECT * FROM workflows WHERE id = :workflow_id"), {"workflow_id": workflow_id})
        row = result.fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="Workflow not found")

        return WorkflowResponse(**row._asdict())


# ComfyUI routes
@router.get("/comfyui/status", response_model=ComfyUIStatusResponse)
async def get_comfyui_status():
    """Get ComfyUI connection status"""
    try:
        async with ComfyUIAdapter() as adapter:
            result = await adapter.check_connection()

            return ComfyUIStatusResponse(
                connected=result["connected"],
                server_info=result.get("server_info"),
                error=result.get("error"),
            )

    except Exception as e:
        return ComfyUIStatusResponse(
            connected=False,
            error=str(e),
        )


@router.get("/comfyui/stats")
async def get_comfyui_stats():
    """Get ComfyUI server statistics"""
    try:
        async with ComfyUIAdapter() as adapter:
            result = await adapter.get_server_stats()

            if result.get("connected"):
                return JSONResponse(content=result["data"])
            else:
                raise HTTPException(status_code=503, detail="ComfyUI is not connected")

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=503, detail=str(e))


@router.get("/comfyui/object_info")
async def get_comfyui_object_info():
    """Get ComfyUI object info (available nodes and inputs)"""
    try:
        async with ComfyUIAdapter() as adapter:
            result = await adapter.get_object_info()

            if result.get("connected"):
                return JSONResponse(content=result["data"])
            else:
                raise HTTPException(status_code=503, detail="ComfyUI is not connected")

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=503, detail=str(e))


@router.post("/comfyui/generate")
async def trigger_comfyui_generation(
    project_id: int,
    scene_id: Optional[int] = None,
    workflow_id: str = Form(...),
    prompt: Optional[str] = Form(""),
    seed: Optional[int] = Form(0),
    width: Optional[int] = Form(512),
    height: Optional[int] = Form(512),
):
    """Trigger a ComfyUI generation job"""
    try:
        async with get_db() as db:
            # Get workflow
            workflow_registry = get_workflow_registry()
            workflow = workflow_registry.get_workflow(workflow_id)

            if not workflow:
                raise HTTPException(status_code=404, detail="Workflow not found")

            # Map inputs
            mapped_workflow = workflow_registry.map_inputs(workflow, {
                "prompt": prompt,
                "seed": seed,
                "width": width,
                "height": height,
            })
            print(f"\n=== Mapped workflow keys: {list(mapped_workflow.keys())} ===")
            if 'prompt' in mapped_workflow:
                print(f"Prompt keys: {list(mapped_workflow['prompt'].keys())}")
                print(f"Sample node: {list(mapped_workflow['prompt'].values())[0]}")
            print("=== End mapped workflow ===\n")

            # Insert job
            now = datetime.now(timezone.utc)
            result = await db.execute(
                text("""INSERT INTO generation_jobs
                   (project_id, scene_id, workflow_id, prompt, created_at)
                   VALUES (:project_id, :scene_id, :workflow_id, :prompt, :created_at)"""),
                {"project_id": project_id, "scene_id": scene_id, "workflow_id": workflow_id, "prompt": prompt, "created_at": now},
            )
            await db.commit()

            job_id = result.lastrowid

            # Submit to ComfyUI
            async with ComfyUIAdapter() as adapter:
                comfyui_result, comfyui_prompt_id = await adapter.submit_workflow(
                    mapped_workflow.get("prompt", mapped_workflow),
                )

                # Update job with ComfyUI prompt ID
                await db.execute(
                    text("UPDATE generation_jobs SET comfyui_prompt_id = :comfyui_prompt_id, status = 'running' WHERE id = :id"),
                    {"comfyui_prompt_id": comfyui_prompt_id, "id": job_id},
                )
                await db.commit()

                # Return job info
                result = await db.execute(text("SELECT * FROM generation_jobs WHERE id = :job_id"), {"job_id": job_id})
                row = result.fetchone()

                return GenerationJobResponse(**row._asdict())

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/comfyui/result/{job_id}")
async def get_comfyui_result(job_id: int):
    """Get result for a ComfyUI generation job"""
    async with get_db() as db:
        result = await db.execute(text("SELECT * FROM generation_jobs WHERE id = :job_id"), {"job_id": job_id})
        row = result.fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="Generation job not found")

        if row.status != "completed":
            raise HTTPException(status_code=400, detail="Job not completed")

        comfyui_prompt_id = row.comfyui_prompt_id

        if not comfyui_prompt_id:
            raise HTTPException(status_code=400, detail="No ComfyUI prompt ID")

        try:
            async with ComfyUIAdapter() as adapter:
                result = await adapter.get_workflow_result(comfyui_prompt_id)

                return JSONResponse(content=result)

        except ComfyUIError as e:
            raise HTTPException(status_code=500, detail=str(e))
