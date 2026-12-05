"""
FastAPI routes for Local AI Video Studio
"""
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set
from uuid import uuid4
import websockets

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import text

from local_ai_video_studio.config import get_settings
from local_ai_video_studio.database import (
    Character,
    CharacterReference,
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
from local_ai_video_studio.workflows.wan22_ti2v import (
    build_wan22_ti2v_workflow,
    build_wan22_ti2v_workflow_ext,
    validate_workflow,
    WorkflowBuildError,
)
from local_ai_video_studio.workflows.wan22_animate import (
    build_wan22_animate_workflow,
    build_wan22_animate_workflow_ext,
    validate_workflow as validate_animate_workflow,
)
from local_ai_video_studio.generation_config import (
    GenerationConfig,
    GenerationConfigBase,
    GenerationDefaults,
    ResolutionPreset,
    SamplerName,
    SchedulerType,
    MotionTransferMode,
)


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


async def upload_reference_images_to_comfyui(adapter: ComfyUIAdapter, paths: List[Path]) -> List[str]:
    """Upload reference images to ComfyUI server.
    
    Args:
        adapter: ComfyUIAdapter instance
        paths: List of Path objects pointing to image files
        
    Returns:
        List of ComfyUI-returned names for the uploaded images
        
    Raises:
        HTTPException: If upload fails or file doesn't exist
    """
    import logging
    logger = logging.getLogger(__name__)
    
    uploaded_names = []
    for path in paths:
        if not path.exists():
            raise HTTPException(
                status_code=502,
                detail=f"Reference image file not found: {path}"
            )
        result = await adapter.upload_image(path)
        if not result.get("success"):
            raise HTTPException(
                status_code=502,
                detail=f"Failed to upload {path} to ComfyUI: {result.get('error', 'Unknown error')}"
            )
        data = result.get("data", {})
        name = data.get("name")
        if not name:
            raise HTTPException(
                status_code=502,
                detail=f"ComfyUI upload returned invalid response for {path}: {data}"
            )
        uploaded_names.append(name)
        logger.debug(f"Uploaded reference image: {path.name} -> {name}")
    return uploaded_names


# Helper to persist uploaded character reference photographs.
def _save_reference_photo(db, character_id: int, file: UploadFile) -> Dict[str, Any]:
    """Save one uploaded reference photo for a character.

    Returns the column values that should be inserted into
    ``character_references``. Raises HTTPException(400) for non-images.
    """
    processor = MediaProcessor()
    if not processor.validate_image(Path(file.filename)):
        raise HTTPException(status_code=400, detail=f"Invalid image file: {file.filename}")

    upload_dir = get_settings().upload_dir / "characters"
    upload_dir.mkdir(parents=True, exist_ok=True)

    filename = f"{uuid4()}_{file.filename}"
    file_path = upload_dir / filename
    with open(file_path, "wb") as f:
        f.write(file.file.read())

    width = height = None
    try:
        from PIL import Image as PILImage

        with PILImage.open(file_path) as img:
            width, height = img.size
    except Exception:
        pass

    return {
        "character_id": character_id,
        "filename": filename,
        "file_path": str(file_path),
        "width": width,
        "height": height,
    }


async def _save_reference_photos(db, character_id: int, files) -> List[Dict[str, Any]]:
    """Persist several reference photos and assign positions after the last one."""
    if not files:
        return []

    files = [f for f in files if f is not None and getattr(f, "filename", None)]
    if not files:
        return []

    result = await db.execute(
        text("SELECT COALESCE(MAX(position), -1) AS max_pos FROM character_references WHERE character_id = :character_id"),
        {"character_id": character_id},
    )
    next_position = result.fetchone().max_pos + 1

    saved: List[Dict[str, Any]] = []
    for offset, file in enumerate(files):
        values = _save_reference_photo(db, character_id, file)
        values["position"] = next_position + offset
        await db.execute(
            text("""INSERT INTO character_references
               (character_id, filename, file_path, width, height, is_primary, position, created_at)
               VALUES (:character_id, :filename, :file_path, :width, :height, :is_primary, :position, :created_at)"""),
            {**values, "is_primary": False, "created_at": datetime.now(timezone.utc)},
        )
        saved.append(values)

    await db.commit()
    return saved


def _reference_photo_paths(files) -> List[Path]:
    """Return the on-disk paths of already-read reference photo values."""
    return [Path(v["file_path"]) for v in files]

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


def get_media_root() -> Path:
    """Get the media root directory for the application."""
    settings = get_settings()
    media_root = settings.upload_dir / "media"
    media_root.mkdir(parents=True, exist_ok=True)
    return media_root


# Root endpoint - the decorator version with startup event
@router.get("/")
async def root():
    """Root endpoint"""
    return {"message": "Local AI Video Studio API", "version": "0.1.0"}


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


class CharacterReferenceResponse(BaseModel):
    """Response model for character reference photographs"""
    id: int
    character_id: int
    filename: str
    file_path: str
    thumbnail_path: Optional[str] = None
    width: Optional[int] = None
    height: Optional[int] = None
    is_primary: bool = False
    position: int = 0
    created_at: datetime

    class Config:
        from_attributes = True


class CharacterResponse(BaseModel):
    id: int
    project_id: Optional[int]
    name: str
    description: Optional[str] = None
    appearance: Optional[Dict[str, Any]] = None
    reference_image_path: Optional[str] = None
    character_sheet_path: Optional[str] = None
    visual_style: Optional[Dict[str, Any]] = None
    traits: Optional[str] = None
    reference_photos: List[CharacterReferenceResponse] = []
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
    # `reference_videos` has no `filename` column; the original filename is kept
    # in `name`. `filename` is accepted for backwards compatibility but is
    # optional so valid rows are not rejected by validation.
    filename: Optional[str] = None
    name: Optional[str] = None
    description: Optional[str] = None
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
    character_id: Optional[int] = None
    width: Optional[int] = None
    height: Optional[int] = None
    length: Optional[int] = None
    fps: Optional[float] = None
    steps: Optional[int] = None
    cfg: Optional[float] = None
    seed: Optional[int] = None
    negative_prompt: Optional[str] = None
    # WAN-specific advanced parameters
    shift: Optional[float] = None
    sampler_name: Optional[str] = None
    scheduler: Optional[str] = None
    randomize_seed: Optional[bool] = None
    resolution_preset: Optional[str] = None
    # Motion Transfer (Wan 2.2 Animate)
    motion_transfer_mode: Optional[str] = None
    reference_video_id: Optional[int] = None
    reference_image_id: Optional[int] = None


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
# Note: Character reference photo routes (D-002, D-007, D-008) are defined inline below


@router.get("/projects/{project_id}/characters/{character_id}", response_model=CharacterResponse)
async def get_character(project_id: int, character_id: int):
    """Get a character by ID, including its reference photographs."""
    async with get_db() as db:
        result = await db.execute(
            text("SELECT * FROM characters WHERE id = :character_id AND project_id = :project_id"),
            {"character_id": character_id, "project_id": project_id}
        )
        row = result.fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="Character not found")

        char_dict = row._asdict()
        char_dict["reference_photos"] = await _load_reference_photos(db, character_id)
        return CharacterResponse(**char_dict)


@router.get("/characters/{character_id}", response_model=CharacterResponse)
async def get_character(character_id: int):
    """Get a specific character by ID, including its reference photographs."""
    async with get_db() as db:
        result = await db.execute(
            text("SELECT * FROM characters WHERE id = :character_id"),
            {"character_id": character_id}
        )
        row = result.fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="Character not found")

        char_dict = row._asdict()
        char_dict["reference_photos"] = await _load_reference_photos(db, character_id)
        return CharacterResponse(**char_dict)


@router.get("/characters", response_model=List[CharacterResponse])
async def list_characters_flat():
    """List all characters (flat route for testing)"""
    async with get_db() as db:
        result = await db.execute(text("SELECT * FROM characters ORDER BY created_at DESC"))
        rows = result.all()

        # Build response with reference_photos populated
        response_list = []
        for row in rows:
            char_dict = dict(row._asdict())
            # Query for references
            ref_result = await db.execute(
                text("SELECT * FROM character_references WHERE character_id = :character_id ORDER BY position"),
                {"character_id": char_dict["id"]}
            )
            refs = ref_result.all()
            char_dict["reference_photos"] = [
                {
                    "id": ref.id,
                    "character_id": ref.character_id,
                    "filename": ref.filename,
                    "file_path": ref.file_path,
                    "thumbnail_path": ref.thumbnail_path,
                    "width": ref.width,
                    "height": ref.height,
                    "is_primary": ref.is_primary,
                    "position": ref.position,
                    "created_at": ref.created_at,
                }
                for ref in refs
            ]
            response_list.append(CharacterResponse(**char_dict))
        
        return response_list


# Reference photograph routes (D-002, D-007, D-008)
@router.get("/projects/{project_id}/reference-photos", response_model=List[CharacterReferenceResponse])
async def list_reference_photos(project_id: int):
    """List all reference photos for a project (flat route for testing)"""
    async with get_db() as db:
        result = await db.execute(text("SELECT * FROM character_references ORDER BY created_at DESC"))
        rows = result.all()
        
        return [CharacterReferenceResponse(**row._asdict()) for row in rows]


@router.get("/characters/{character_id}/references", response_model=List[CharacterReferenceResponse])
async def list_character_references(character_id: int):
    """List all reference photos for a character (D-007)"""
    async with get_db() as db:
        # Verify character exists
        result = await db.execute(text("SELECT * FROM characters WHERE id = :character_id"), {"character_id": character_id})
        char = result.fetchone()
        
        if not char:
            raise HTTPException(status_code=404, detail="Character not found")
        
        # Get references
        result = await db.execute(
            text("SELECT * FROM character_references WHERE character_id = :character_id ORDER BY position, created_at"),
            {"character_id": character_id}
        )
        rows = result.all()
        
        return [CharacterReferenceResponse(**row._asdict()) for row in rows]


@router.delete("/characters/{character_id}/references/{ref_id}")
async def delete_character_reference(character_id: int, ref_id: int):
    """Delete a character reference photograph (D-008)"""
    async with get_db() as db:
        # Verify reference belongs to character
        result = await db.execute(
            text("SELECT * FROM character_references WHERE id = :ref_id AND character_id = :character_id"),
            {"ref_id": ref_id, "character_id": character_id}
        )
        row = result.fetchone()
        
        if not row:
            raise HTTPException(status_code=404, detail="Reference not found")
        
        # Delete file if exists
        file_path = Path(row.file_path)
        if file_path.exists():
            file_path.unlink()
        
        # Delete from database
        await db.execute(text("DELETE FROM character_references WHERE id = :ref_id"), {"ref_id": ref_id})
        await db.commit()
        
        return {"success": True, "ref_id": ref_id}


@router.post("/characters/{character_id}/references", response_model=CharacterReferenceResponse, status_code=201)
async def add_character_reference(
    character_id: int,
    file: Optional[UploadFile] = File(None),
    reference_photos: Optional[List[UploadFile]] = File(None),
):
    """Add one or more reference photographs to a character.

    ``file`` keeps backwards compatibility with a single upload; the
    repeatable ``reference_photos`` field is the multi-photo path used by the UI.
    """
    uploads = [f for f in ([file] + list(reference_photos or [])) if f is not None]
    uploads = [f for f in uploads if getattr(f, "filename", None)]

    async with get_db() as db:
        result = await db.execute(
            text("SELECT * FROM characters WHERE id = :character_id"),
            {"character_id": character_id},
        )
        if not result.fetchone():
            raise HTTPException(status_code=404, detail="Character not found")

        saved = await _save_reference_photos(db, character_id, uploads)
        if not saved:
            raise HTTPException(status_code=400, detail="No reference photos supplied")

        result = await db.execute(
            text("SELECT * FROM character_references WHERE character_id = :character_id ORDER BY position DESC"),
            {"character_id": character_id},
        )
        row = result.fetchone()

        return CharacterReferenceResponse(**row._asdict())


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
    reference_photos: Optional[List[UploadFile]] = File(None),
):
    """Create a new character with any number of reference photographs."""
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

        # Persist any reference photographs (repeatable field).
        await _save_reference_photos(db, character_id, reference_photos)

        result = await db.execute(text("SELECT * FROM characters WHERE id = :character_id"), {"character_id": character_id})
        row = result.fetchone()

        char_dict = row._asdict()
        char_dict["reference_photos"] = await _load_reference_photos(db, character_id)
        return CharacterResponse(**char_dict)


async def _load_reference_photos(db, character_id: int) -> List[Dict[str, Any]]:
    """Return a character's reference photographs as plain dicts, ordered."""
    result = await db.execute(
        text("""SELECT * FROM character_references
                WHERE character_id = :character_id
                ORDER BY position, created_at"""),
        {"character_id": character_id},
    )
    return [r._asdict() for r in result.fetchall()]


@router.get("/projects/{project_id}/characters", response_model=List[CharacterResponse])
async def list_characters(project_id: int):
    """List all characters for a project, each with its reference photographs."""
    async with get_db() as db:
        result = await db.execute(
            text("SELECT * FROM characters WHERE project_id = :project_id ORDER BY created_at DESC"),
            {"project_id": project_id}
        )
        rows = result.all()

        responses = []
        for row in rows:
            char_dict = row._asdict()
            char_dict["reference_photos"] = await _load_reference_photos(db, char_dict["id"])
            responses.append(CharacterResponse(**char_dict))
        return responses


@router.put("/characters/{character_id}", response_model=CharacterResponse)
async def update_character(
    character_id: int,
    request: Request,
    name: Optional[str] = Form(None),
    description: Optional[str] = Form(None),
    appearance: Optional[str] = Form(None),
    visual_style: Optional[str] = Form(None),
    traits: Optional[str] = Form(None),
    project_id: Optional[int] = Form(None),
    reference_photos: Optional[List[UploadFile]] = File(None),
):
    """Update a character.

    Accepts multipart/form-data (with a repeatable ``reference_photos`` field
    that *appends* without discarding existing photographs) or a legacy JSON
    body for backwards compatibility.
    """
    character: Optional[CharacterCreate] = None
    content_type = (request.headers.get("content-type") or "").lower()

    if "multipart/form-data" not in content_type:
        try:
            body = await request.json()
        except Exception:
            body = {}
        if body:
            character = CharacterCreate(**body)

    async with get_db() as db:
        # Check if character exists
        result = await db.execute(text("SELECT * FROM characters WHERE id = :character_id"), {"character_id": character_id})
        row = result.fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="Character not found")

        current = row._asdict()
        now = datetime.now(timezone.utc)

        appearance_json = (
            parse_json_field_safe(appearance)
            if appearance is not None
            else (json.dumps(character.appearance) if character and character.appearance else current.get("appearance"))
        )
        visual_style_json = (
            parse_json_field_safe(visual_style)
            if visual_style is not None
            else (json.dumps(character.visual_style) if character and character.visual_style else current.get("visual_style"))
        )

        await db.execute(
            text("""UPDATE characters
               SET name = :name, description = :description, appearance = :appearance,
                   visual_style = :visual_style, traits = :traits, project_id = :project_id,
                   updated_at = :updated_at
               WHERE id = :character_id"""),
            {
                "name": name if name is not None else (character.name if character else current.get("name")),
                "description": description if description is not None else (character.description if character else current.get("description")),
                "appearance": appearance_json,
                "visual_style": visual_style_json,
                "traits": traits if traits is not None else current.get("traits"),
                "project_id": project_id if project_id is not None else current.get("project_id"),
                "updated_at": now,
                "character_id": character_id,
            },
        )
        await db.commit()

        # Append (never replace) reference photographs.
        await _save_reference_photos(db, character_id, reference_photos)

        result = await db.execute(text("SELECT * FROM characters WHERE id = :character_id"), {"character_id": character_id})
        row = result.fetchone()
        char_dict = row._asdict()
        char_dict["reference_photos"] = await _load_reference_photos(db, character_id)
        return CharacterResponse(**char_dict)


@router.delete("/characters/{character_id}")
async def delete_character(character_id: int):
    """Delete a character and its reference photographs from disk."""
    async with get_db() as db:
        # Collect reference files to remove after the row is gone.
        ref_paths = [
            r.file_path
            for r in (
                await db.execute(
                    text("SELECT file_path FROM character_references WHERE character_id = :character_id"),
                    {"character_id": character_id},
                )
            ).fetchall()
        ]

        result = await db.execute(text("DELETE FROM characters WHERE id = :character_id"), {"character_id": character_id})
        await db.commit()

        if result.rowcount == 0:
            raise HTTPException(status_code=404, detail="Character not found")

        # Best-effort file cleanup; never fail the request because of it.
        for file_path in ref_paths:
            try:
                path = Path(file_path)
                if path.exists():
                    path.unlink()
            except OSError as exc:
                print(f"Could not remove reference file {file_path}: {exc}")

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

    now = datetime.now(timezone.utc)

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

        # Insert reference video record.
        # NB: the ``reference_videos`` table has no ``filename`` column; the
        # original filename is kept in ``name`` for display.
        result = await db.execute(
            text("""INSERT INTO reference_videos
               (project_id, name, description, file_path, duration, width, height, fps, created_at)
               VALUES (:project_id, :name, :description, :file_path, :duration, :width, :height, :fps, :created_at)"""),
            {
                "project_id": project_id,
                "name": file.filename or filename,
                "description": None,
                "file_path": str(file_path),
                "duration": video_info.get("duration"),
                "width": video_info.get("width"),
                "height": video_info.get("height"),
                "fps": video_info.get("fps"),
                "created_at": now,
            },
        )
        await db.commit()

        video_id = result.lastrowid

        # Generate thumbnail. MediaProcessor writes into temp_dir, so move the
        # generated file into the persistent thumbnails directory.
        thumbnail_path = None
        try:
            temp_thumb = await processor.generate_thumbnail(file_path, time=1.0)
            thumb_filename = f"thumb_{uuid4()}.jpg"
            final_thumb = get_settings().thumbnail_dir / thumb_filename
            final_thumb.parent.mkdir(parents=True, exist_ok=True)
            final_thumb.write_bytes(Path(temp_thumb).read_bytes())
            thumbnail_path = str(final_thumb)
        except Exception as e:
            print(f"Thumbnail generation error: {e}")

        # Update with thumbnail path
        await db.execute(
            text("UPDATE reference_videos SET thumbnail_path = :thumbnail_path WHERE id = :video_id"),
            {"thumbnail_path": thumbnail_path, "video_id": video_id},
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
@router.get("/media", response_model=List[MediaAssetResponse])
async def list_media(project_id: Optional[int] = Query(default=None)):
    """List media assets, newest first.

    The Media Gallery needs a listing endpoint; previously it requested
    ``/api/media`` which only existed as ``/media/{media_id}``, so the gallery
    could never load anything. ``project_id`` optionally narrows the result.
    """
    async with get_db() as db:
        if project_id is not None:
            result = await db.execute(
                text("SELECT * FROM media_assets WHERE project_id = :project_id ORDER BY created_at DESC"),
                {"project_id": project_id},
            )
        else:
            result = await db.execute(text("SELECT * FROM media_assets ORDER BY created_at DESC"))
        rows = result.all()

        return [MediaAssetResponse(**row._asdict()) for row in rows]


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
import logging
logger = logging.getLogger(__name__)

async def _build_generation_workflow(
    job: GenerationJobCreate,
    db,
) -> tuple[Dict[str, Any], Dict[str, Any]]:
    """Build the ComfyUI prompt for a generation job.

    Character reference photographs are:
    1. Checked for multi-panel patterns
    2. Prepared with pad-to-fit to match target aspect ratio
    3. Uploaded to ComfyUI
    4. Wired into the workflow

    A character without references degrades gracefully to text-to-video and
    records ``reference_images: []``.
    
    Raises:
        HTTPException: If character not found
    """
    from local_ai_video_studio.workflows.wan22_ti2v import (
        build_wan22_ti2v_workflow,
        build_wan22_ti2v_workflow_ext,
        validate_workflow,
        WorkflowBuildError,
    )
    from local_ai_video_studio.media_processor import (
        prepare_reference_for_conditioning,
        detect_multi_panel_image,
    )
    from local_ai_video_studio.generation_config import (
        GenerationConfig,
        GenerationConfigBase,
        GenerationDefaults,
        ResolutionPreset,
        SamplerName,
        SchedulerType,
    )
    
    workflow_registry = get_workflow_registry()
    workflow = workflow_registry.get_workflow(job.workflow_id)

    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    # Build unified GenerationConfig from job parameters
    # This handles defaults, validation, normalization, and preserves None vs "" semantics
    config_base = GenerationConfigBase(
        project_id=job.project_id,
        workflow_id=job.workflow_id,
        prompt=job.prompt or "a beautiful scene",
        negative_prompt=job.negative_prompt,
        character_id=job.character_id,
        scene_id=job.scene_id,
        width=job.width,
        height=job.height,
        length=job.length,
        fps=job.fps,
        steps=job.steps,
        cfg=job.cfg,
        seed=job.seed,
        shift=job.shift,
        sampler_name=job.sampler_name,
        scheduler=job.scheduler,
        randomize_seed=job.randomize_seed,
        resolution_preset=job.resolution_preset,
        # Motion Transfer fields
        motion_transfer_mode=job.motion_transfer_mode,
        reference_video_id=job.reference_video_id,
        reference_image_id=job.reference_image_id,
    )
    config = GenerationConfig.from_base(config_base)
    
    # Use the resolved width/height for reference preparation
    target_width = config.width
    target_height = config.height
    
    reference_images: List[str] = []
    conditioning_image: Optional[str] = None
    ignored_reference_images: List[str] = []
    reference_warnings: List[str] = []
    
    character_id = job.character_id

    if character_id:
        result = await db.execute(
            text("SELECT id, name FROM characters WHERE id = :character_id"),
            {"character_id": character_id},
        )
        character_row = result.fetchone()
        if not character_row:
            raise HTTPException(status_code=404, detail="Character not found")

        result = await db.execute(
            text("""SELECT * FROM character_references
                    WHERE character_id = :character_id
                    ORDER BY is_primary DESC, position, created_at"""),
            {"character_id": character_id},
        )
        reference_rows = result.all()

        if not reference_rows:
            raise HTTPException(
                status_code=400,
                detail=f"Character ID {character_id} has no reference images. "
                       "Select a character with reference images or generate text-to-video."
            )

        if reference_rows:
            # Get temp directory for prepared images
            settings = get_settings()
            temp_dir = settings.temp_dir
            prepared_dir = temp_dir / "prepared_references"
            
            raw_paths = [Path(r._asdict()["file_path"]) for r in reference_rows]
            
            # First, check each image for multi-panel patterns
            panels_detected = False
            for raw_path in raw_paths:
                panels = detect_multi_panel_image(raw_path)
                if len(panels) > 1:
                    panels_detected = True
                    reference_warnings.append(
                        f"Reference image contains {len(panels)} detected panels "
                        f"(multi-view/turnaround). Consider splitting into separate images."
                    )
            
            if panels_detected:
                logger.warning(f"Multi-panel references detected for character {character_id}")
            
            # Prepare each reference with pad-to-fit
            prepared_paths = []
            for raw_path in raw_paths:
                try:
                    result_data = prepare_reference_for_conditioning(
                        source_path=raw_path,
                        out_dir=prepared_dir,
                        width=target_width,
                        height=target_height,
                    )
                    prepared_paths.append(Path(result_data["path"]))
                    
                    if result_data.get("panels_detected"):
                        logger.info(f"Multi-panel detection found {len(result_data['panels_detected'])} panels in {raw_path.name}")
                except Exception as e:
                    logger.error(f"Failed to prepare reference {raw_path}: {e}")
                    raise HTTPException(
                        status_code=502,
                        detail=f"Failed to prepare reference image {raw_path.name}: {e}"
                    )

            # Upload prepared images to ComfyUI
            async with ComfyUIAdapter() as adapter:
                uploaded_names = await upload_reference_images_to_comfyui(adapter, prepared_paths)
                reference_images = uploaded_names

            # Log the processing summary
            num_refs = len(reference_images)
            logger.info(
                f"Loaded {num_refs} reference{'es' if num_refs != 1 else ''} "
                f"for conditioning image, using first one as primary"
            )
            
            if num_refs > 0:
                conditioning_image = reference_images[0]
                if num_refs > 1:
                    ignored_reference_images = reference_images[1:]
                    logger.info(
                        f"Ignoring {len(ignored_reference_images)} additional reference(s) "
                        f"for Wan 2.2 TI2V-5B (single-start-image limitation)"
                    )

    # Build input_data with resolved config (includes normalization_log and warnings)
    input_data: Dict[str, Any] = config.to_api_response()
    input_data["reference_images"] = reference_images
    input_data["character_id"] = character_id
    
    # Add warning metadata if any
    if reference_warnings:
        input_data["reference_warnings"] = reference_warnings
    
    # Add ignored references metadata
    if ignored_reference_images:
        input_data["ignored_reference_images"] = ignored_reference_images
    
    # Add conditioning image info
    if conditioning_image:
        input_data["conditioning_image"] = conditioning_image

    if job.workflow_id == "wan22_ti2v":
        # Use extended builder to get summary (ignored references)
        workflow_nodes, summary = build_wan22_ti2v_workflow_ext(
            **config.to_builder_params(),
            reference_images=reference_images or None,
            filename_prefix=f"video/lavs_project_{job.project_id}",
        )
        
        # Merge summary into input_data for persistence
        input_data["builder_summary"] = summary
        
        # Validate the workflow
        errors = validate_workflow(workflow_nodes)
        if errors:
            raise HTTPException(status_code=400, detail=f"Invalid workflow: {errors}")
        
        prompt = workflow_nodes
    elif job.workflow_id == "wan22_animate":
        # Motion Transfer (Wan 2.2 Animate) - Move mode (pose transfer)
        # Requires: reference_video_id (motion source), reference_image_id (character identity)
        reference_video_id = config.reference_video_id
        reference_image_id = config.reference_image_id
        motion_transfer_mode = config.motion_transfer_mode
        
        if not reference_video_id:
            raise HTTPException(
                status_code=400,
                detail="Motion transfer requires a reference_video_id (source video for motion)"
            )
        if not reference_image_id:
            raise HTTPException(
                status_code=400,
                detail="Motion transfer requires a reference_image_id (character reference image)"
            )
        
        # The reference video must already exist in ComfyUI's input directory
        # The LoadVideo node expects a file parameter that matches a file in ComfyUI's input directory
        video_name = "references.mp4"
        
        # Get reference image path
        result = await db.execute(
            text("SELECT file_path FROM character_references WHERE id = :ref_id"),
            {"ref_id": reference_image_id}
        )
        img_row = result.fetchone()
        if not img_row:
            raise HTTPException(status_code=404, detail="Reference image not found")
        img_path = Path(img_row.file_path)
        
        # Upload reference image to ComfyUI (character identity)
        async with ComfyUIAdapter() as adapter:
            with open(img_path, "rb") as f:
                files = {"image": (img_path.name, f, "image/jpeg")}
                r = await adapter.client.post("/upload/image", files=files)
                if r.status_code != 200:
                    raise HTTPException(status_code=502, detail="Failed to upload reference image to ComfyUI")
                img_result = r.json()
                img_name = img_result.get("name")
                if not img_name:
                    raise HTTPException(status_code=502, detail="ComfyUI image upload returned invalid response")
        
        # Build motion transfer workflow (mode is already in builder params from motion_transfer_mode)
        workflow_nodes, summary = build_wan22_animate_workflow_ext(
            **config.to_builder_params(),
            reference_image=img_name,
            reference_video=video_name,
            filename_prefix=f"video/lavs_project_{job.project_id}",
        )
        
        # Merge summary into input_data for persistence
        mode = config.motion_transfer_mode.value if hasattr(config.motion_transfer_mode, 'value') else str(config.motion_transfer_mode)
        input_data["builder_summary"] = summary
        input_data["reference_video_id"] = reference_video_id
        input_data["reference_image_id"] = reference_image_id
        input_data["motion_transfer_mode"] = mode
        
        # Validate the workflow
        errors = validate_animate_workflow(workflow_nodes)
        if errors:
            raise HTTPException(status_code=400, detail=f"Invalid workflow: {errors}")
        
        prompt = workflow_nodes
    else:
        # Legacy template workflows: apply input mapping.
        prompt = workflow_registry.map_inputs(workflow, input_data)

    return prompt, input_data


@router.post("/projects/{project_id}/generation-jobs", response_model=GenerationJobResponse)
async def create_generation_job(job: GenerationJobCreate):
    """Create a generation job, upload character references and submit to ComfyUI."""
    async with get_db() as db:
        prompt, input_data = await _build_generation_workflow(job, db)

        # Insert job
        now = datetime.now(timezone.utc)
        result = await db.execute(
            text("""INSERT INTO generation_jobs
               (project_id, scene_id, workflow_id, prompt, status, progress,
                input_data, created_at)
               VALUES (:project_id, :scene_id, :workflow_id, :prompt, :status, :progress,
                       :input_data, :created_at)"""),
            {
                "project_id": job.project_id,
                "scene_id": job.scene_id,
                "workflow_id": job.workflow_id,
                "prompt": job.prompt,
                "status": "queued",
                "progress": 0,
                "input_data": json.dumps(input_data),
                "created_at": now,
            },
        )
        await db.commit()

        job_id = result.lastrowid

        # Create GenerationSnapshot for reproducibility
        reference_image_path = None
        reference_video_path = None
        
        if job.workflow_id == "wan22_animate":
            # Get paths for snapshot assets
            if input_data.get("reference_image_id"):
                result = await db.execute(
                    text("SELECT file_path FROM character_references WHERE id = :ref_id"),
                    {"ref_id": input_data["reference_image_id"]}
                )
                row = result.fetchone()
                if row:
                    reference_image_path = row.file_path
            
            if input_data.get("reference_video_id"):
                result = await db.execute(
                    text("SELECT file_path FROM reference_videos WHERE id = :video_id"),
                    {"video_id": input_data["reference_video_id"]}
                )
                row = result.fetchone()
                if row:
                    reference_video_path = row.file_path

        # Create snapshot
        from local_ai_video_studio.database import create_generation_snapshot
        builder_summary = input_data.get("builder_summary", {})
        snapshot_id = await create_generation_snapshot(
            db,
            job_id=job_id,
            workflow_json=prompt,
            actual_input_values=input_data.get("actual_input_values", {}),
            builder_summary=builder_summary,
            reference_image_path=reference_image_path,
            reference_video_path=reference_video_path,
        )

        # Link snapshot to job
        await db.execute(
            text("UPDATE generation_jobs SET snapshot_id = :snapshot_id WHERE id = :id"),
            {"snapshot_id": snapshot_id, "id": job_id},
        )
        await db.commit()

        # Submit to ComfyUI so the worker picks it up.
        try:
            async with ComfyUIAdapter() as adapter:
                comfyui_result, comfyui_prompt_id = await adapter.submit_workflow(prompt)

            await db.execute(
                text("""UPDATE generation_jobs
                        SET comfyui_prompt_id = :prompt_id, status = 'running',
                            started_at = :started_at
                        WHERE id = :id"""),
                {"prompt_id": comfyui_prompt_id, "started_at": now, "id": job_id},
            )
            await db.commit()
        except ComfyUIError as e:
            await db.execute(
                text("""UPDATE generation_jobs SET status = 'failed', error_message = :error
                        WHERE id = :id"""),
                {"error": str(e), "id": job_id},
            )
            await db.commit()
            
            # Update snapshot with failure
            from local_ai_video_studio.database import update_generation_snapshot_failure
            await update_generation_snapshot_failure(db, snapshot_id, str(e))
            
            raise HTTPException(status_code=502, detail=f"ComfyUI submission failed: {e}")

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
        result = await db.execute(text("SELECT * FROM generation_jobs WHERE id = :job_id"), {"job_id": job_id})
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


# Motion Transfer routes
class MotionTransferCreate(BaseModel):
    """Create a motion transfer generation job (Wan 2.2 Animate Move mode)"""
    project_id: int
    prompt: str = Field(..., min_length=1, max_length=8192)
    negative_prompt: Optional[str] = None
    reference_video_id: int = Field(..., ge=1, description="Reference video ID for motion source")
    reference_image_id: int = Field(..., ge=1, description="Reference image ID for character identity")
    # Optional overrides (defaults are validated Move mode settings)
    width: Optional[int] = Field(default=None, ge=64, le=2048)
    height: Optional[int] = Field(default=None, ge=64, le=2048)
    length: Optional[int] = Field(default=None, ge=1, le=16384)
    fps: Optional[float] = Field(default=None, ge=0.1)
    steps: Optional[int] = Field(default=None, ge=1)
    cfg: Optional[float] = Field(default=None, ge=0.0)
    seed: Optional[int] = Field(default=None, ge=-1)
    randomize_seed: Optional[bool] = None
    shift: Optional[float] = Field(default=None, ge=0.0)
    sampler_name: Optional[str] = None
    scheduler: Optional[str] = None
    resolution_preset: Optional[str] = None


@router.post("/projects/{project_id}/motion-transfer-generations", response_model=GenerationJobResponse)
async def create_motion_transfer_generation(job: MotionTransferCreate):
    """Create a Motion Transfer generation job using Wan 2.2 Animate Move mode.
    
    This endpoint creates a generation job that transfers motion from a reference video
    onto a character reference image using Wan 2.2 Animate in Move mode.
    
    Required:
    - reference_video_id: Source video providing motion/pose
    - reference_image_id: Character reference image for identity
    
    Optional overrides (defaults are validated Move mode settings):
    - resolution_preset: "832x480" (default), "960x544", "1280x704"
    - steps: 4 (default with LightX2V LoRA)
    - cfg: 1.0 (default with LightX2V LoRA)
    - sampler: uni_pc, scheduler: simple, shift: 8.0
    """
    async with get_db() as db:
        # Verify project exists
        result = await db.execute(text("SELECT * FROM projects WHERE id = :project_id"), {"project_id": job.project_id})
        if not result.fetchone():
            raise HTTPException(status_code=404, detail="Project not found")
        
        # Verify reference video exists
        result = await db.execute(text("SELECT * FROM reference_videos WHERE id = :video_id"), {"video_id": job.reference_video_id})
        if not result.fetchone():
            raise HTTPException(status_code=404, detail="Reference video not found")
        
        # Verify reference image exists
        result = await db.execute(text("SELECT * FROM character_references WHERE id = :ref_id"), {"ref_id": job.reference_image_id})
        if not result.fetchone():
            raise HTTPException(status_code=404, detail="Reference image not found")
        
        # Build GenerationJobCreate with motion transfer defaults
        motion_job = GenerationJobCreate(
            project_id=job.project_id,
            workflow_id="wan22_animate",
            prompt=job.prompt,
            negative_prompt=job.negative_prompt,
            motion_transfer_mode="move",
            reference_video_id=job.reference_video_id,
            reference_image_id=job.reference_image_id,
            width=job.width,
            height=job.height,
            length=job.length,
            fps=job.fps,
            steps=job.steps,
            cfg=job.cfg,
            seed=job.seed,
            randomize_seed=job.randomize_seed,
            shift=job.shift,
            sampler_name=job.sampler_name,
            scheduler=job.scheduler,
            resolution_preset=job.resolution_preset,
        )
        
        # Use the standard generation job creation flow
        from local_ai_video_studio.api.routes import _build_generation_workflow
        prompt, input_data = await _build_generation_workflow(motion_job, db)
        
        # Insert job
        now = datetime.now(timezone.utc)
        result = await db.execute(
            text("""INSERT INTO generation_jobs
               (project_id, scene_id, workflow_id, prompt, status, progress,
                input_data, created_at)
               VALUES (:project_id, :scene_id, :workflow_id, :prompt, :status, :progress,
                       :input_data, :created_at)"""),
            {
                "project_id": motion_job.project_id,
                "scene_id": motion_job.scene_id,
                "workflow_id": motion_job.workflow_id,
                "prompt": motion_job.prompt,
                "status": "queued",
                "progress": 0,
                "input_data": json.dumps(input_data),
                "created_at": now,
            },
        )
        await db.commit()
        
        job_id = result.lastrowid
        
        # Create snapshot for motion transfer
        from local_ai_video_studio.database import create_generation_snapshot
        builder_summary = input_data.get("builder_summary", {})
        reference_image_path = None
        reference_video_path = None
        
        # Get reference image path
        result = await db.execute(
            text("SELECT file_path FROM character_references WHERE id = :ref_id"),
            {"ref_id": motion_job.reference_image_id}
        )
        row = result.fetchone()
        if row:
            reference_image_path = row.file_path
        
        # Get reference video path
        result = await db.execute(
            text("SELECT file_path FROM reference_videos WHERE id = :video_id"),
            {"video_id": motion_job.reference_video_id}
        )
        row = result.fetchone()
        if row:
            reference_video_path = row.file_path
        
        snapshot_id = await create_generation_snapshot(
            db,
            job_id=job_id,
            workflow_json=prompt,
            actual_input_values=input_data.get("actual_input_values", {}),
            builder_summary=builder_summary,
            reference_image_path=reference_image_path,
            reference_video_path=reference_video_path,
        )
        
        # Link snapshot to job
        await db.execute(
            text("UPDATE generation_jobs SET snapshot_id = :snapshot_id WHERE id = :id"),
            {"snapshot_id": snapshot_id, "id": job_id},
        )
        await db.commit()
        
        # Submit to ComfyUI
        try:
            async with ComfyUIAdapter() as adapter:
                comfyui_result, comfyui_prompt_id = await adapter.submit_workflow(prompt)
            
            await db.execute(
                text("""UPDATE generation_jobs
                        SET comfyui_prompt_id = :prompt_id, status = 'running',
                            started_at = :started_at
                        WHERE id = :id"""),
                {"prompt_id": comfyui_prompt_id, "started_at": now, "id": job_id},
            )
            await db.commit()
        except ComfyUIError as e:
            await db.execute(
                text("""UPDATE generation_jobs SET status = 'failed', error_message = :error
                        WHERE id = :id"""),
                {"error": str(e), "id": job_id},
            )
            await db.commit()
            raise HTTPException(status_code=502, detail=f"ComfyUI submission failed: {e}")
        
        result = await db.execute(text("SELECT * FROM generation_jobs WHERE id = :job_id"), {"job_id": job_id})
        row = result.fetchone()
        
        return GenerationJobResponse(**row._asdict())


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
    negative_prompt: Optional[str] = Form(None),
    character_id: Optional[int] = Form(None),
    seed: Optional[int] = Form(None),
    width: Optional[int] = Form(None),
    height: Optional[int] = Form(None),
    length: Optional[int] = Form(None),
    fps: Optional[float] = Form(None),
    steps: Optional[int] = Form(None),
    cfg: Optional[float] = Form(None),
    shift: Optional[float] = Form(None),
    sampler_name: Optional[str] = Form(None),
    scheduler: Optional[str] = Form(None),
    randomize_seed: Optional[bool] = Form(None),
    resolution_preset: Optional[str] = Form(None),
):
    """Trigger a ComfyUI generation job with full parameter support"""
    try:
        async with get_db() as db:
            # Get workflow
            workflow_registry = get_workflow_registry()
            workflow = workflow_registry.get_workflow(workflow_id)

            if not workflow:
                raise HTTPException(status_code=404, detail="Workflow not found")

            # Build unified GenerationConfig for validation and normalization
            config_base = GenerationConfigBase(
                project_id=project_id,
                workflow_id=workflow_id,
                prompt=prompt or "a beautiful scene",
                negative_prompt=negative_prompt,
                character_id=character_id,
                scene_id=scene_id,
                width=width,
                height=height,
                length=length,
                fps=fps,
                steps=steps,
                cfg=cfg,
                seed=seed,
                shift=shift,
                sampler_name=sampler_name,
                scheduler=scheduler,
                randomize_seed=randomize_seed,
                resolution_preset=resolution_preset,
            )
            config = GenerationConfig.from_base(config_base)
            
            # Handle character references if provided
            reference_images: List[str] = []
            if character_id:
                from local_ai_video_studio.media_processor import (
                    prepare_reference_for_conditioning,
                    detect_multi_panel_image,
                )
                result = await db.execute(
                    text("""SELECT * FROM character_references
                            WHERE character_id = :character_id
                            ORDER BY is_primary DESC, position, created_at"""),
                    {"character_id": character_id},
                )
                reference_rows = result.all()
                
                if not reference_rows:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Character ID {character_id} has no reference images. "
                               "Select a character with reference images or generate text-to-video."
                    )
                
                if reference_rows:
                    settings = get_settings()
                    temp_dir = settings.temp_dir
                    prepared_dir = temp_dir / "prepared_references"
                    
                    raw_paths = [Path(r._asdict()["file_path"]) for r in reference_rows]
                    prepared_paths = []
                    for raw_path in raw_paths:
                        result_data = prepare_reference_for_conditioning(
                            source_path=raw_path,
                            out_dir=prepared_dir,
                            width=config.width,
                            height=config.height,
                        )
                        prepared_paths.append(Path(result_data["path"]))
                    
                    async with ComfyUIAdapter() as adapter:
                        uploaded_names = await upload_reference_images_to_comfyui(adapter, prepared_paths)
                        reference_images = uploaded_names

            # Build workflow based on type
            if workflow_id == "wan22_ti2v":
                from local_ai_video_studio.workflows.wan22_ti2v import (
                    build_wan22_ti2v_workflow_ext,
                    validate_workflow,
                )
                workflow_nodes, summary = build_wan22_ti2v_workflow_ext(
                    **config.to_builder_params(),
                    reference_images=reference_images or None,
                    filename_prefix=f"video/lavs_project_{project_id}",
                )
                
                errors = validate_workflow(workflow_nodes)
                if errors:
                    raise HTTPException(status_code=400, detail=f"Invalid workflow: {errors}")
                
                mapped_workflow = workflow_nodes
                input_data = config.to_api_response()
                input_data["reference_images"] = reference_images
                input_data["builder_summary"] = summary
            else:
                # Legacy template workflows
                input_data = config.to_api_response()
                input_data["reference_images"] = reference_images
                mapped_workflow = workflow_registry.map_inputs(workflow, input_data)

            # Insert job
            now = datetime.now(timezone.utc)
            result = await db.execute(
                text("""INSERT INTO generation_jobs
                   (project_id, scene_id, workflow_id, prompt, status, progress,
                    input_data, created_at)
                   VALUES (:project_id, :scene_id, :workflow_id, :prompt, :status, :progress,
                           :input_data, :created_at)"""),
                {
                    "project_id": project_id,
                    "scene_id": scene_id,
                    "workflow_id": workflow_id,
                    "prompt": prompt,
                    "status": "queued",
                    "progress": 0,
                    "input_data": json.dumps(input_data),
                    "created_at": now,
                },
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
                    text("UPDATE generation_jobs SET comfyui_prompt_id = :comfyui_prompt_id, status = 'running', started_at = :started_at WHERE id = :id"),
                    {"comfyui_prompt_id": comfyui_prompt_id, "started_at": now, "id": job_id},
                )
                await db.commit()

                # Register prompt_id for WebSocket progress tracking
                manager.register_prompt(comfyui_prompt_id, job_id)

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


# =============================================================================
# WebSocket Progress Tracking
# =============================================================================

from fastapi import WebSocket, WebSocketDisconnect
from typing import Set
import asyncio

class ConnectionManager:
    """Manages WebSocket connections for real-time progress updates"""
    
    def __init__(self):
        # Map of job_id -> set of WebSocket connections
        self.active_connections: Dict[int, Set[WebSocket]] = {}
        # Map of prompt_id -> job_id for ComfyUI event routing
        self.prompt_to_job: Dict[str, int] = {}
    
    async def connect(self, websocket: WebSocket, job_id: int):
        await websocket.accept()
        if job_id not in self.active_connections:
            self.active_connections[job_id] = set()
        self.active_connections[job_id].add(websocket)
    
    def disconnect(self, websocket: WebSocket, job_id: int):
        if job_id in self.active_connections:
            self.active_connections[job_id].discard(websocket)
            if not self.active_connections[job_id]:
                del self.active_connections[job_id]
    
    async def send_progress(self, job_id: int, progress: int, message: str = "", status: str = "running"):
        if job_id in self.active_connections:
            message_data = {
                "job_id": job_id,
                "progress": progress,
                "message": message,
                "status": status,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            disconnected = set()
            for connection in self.active_connections[job_id]:
                try:
                    await connection.send_json(message_data)
                except Exception:
                    disconnected.add(connection)
            
            # Clean up disconnected connections
            for conn in disconnected:
                self.active_connections[job_id].discard(conn)
    
    async def send_comfyui_event(self, prompt_id: str, event_type: str, data: dict):
        """Route ComfyUI WebSocket events to the appropriate job connections"""
        job_id = self.prompt_to_job.get(prompt_id)
        if job_id:
            progress = data.get("progress", 0)
            message = data.get("message", "")
            await self.send_progress(job_id, progress, message, event_type)
    
    def register_prompt(self, prompt_id: str, job_id: int):
        self.prompt_to_job[prompt_id] = job_id
    
    def unregister_prompt(self, prompt_id: str):
        self.prompt_to_job.pop(prompt_id, None)

manager = ConnectionManager()


@router.websocket("/ws/progress/{job_id}")
async def websocket_progress(websocket: WebSocket, job_id: int):
    """WebSocket endpoint for real-time generation progress updates"""
    await manager.connect(websocket, job_id)
    try:
        # Send initial status
        async with get_db() as db:
            result = await db.execute(text("SELECT * FROM generation_jobs WHERE id = :job_id"), {"job_id": job_id})
            row = result.fetchone()
            if row:
                await websocket.send_json({
                    "job_id": job_id,
                    "progress": row.progress or 0,
                    "message": "Connected to progress stream",
                    "status": row.status,
                    "timestamp": datetime.now(timezone.utc).isoformat()
                })
        
        # Keep connection alive
        while True:
            # Wait for client messages (ping/pong) or timeout
            try:
                await asyncio.wait_for(websocket.receive_text(), timeout=30.0)
            except asyncio.TimeoutError:
                # Send heartbeat
                await websocket.send_json({"type": "heartbeat"})
    except WebSocketDisconnect:
        manager.disconnect(websocket, job_id)
    except Exception as e:
        manager.disconnect(websocket, job_id)
        print(f"WebSocket error for job {job_id}: {e}")


@router.websocket("/ws/comfyui")
async def websocket_comfyui(websocket: WebSocket):
    """WebSocket endpoint that proxies ComfyUI events to job-specific connections"""
    await websocket.accept()
    try:
        async with ComfyUIAdapter() as adapter:
            # Connect to ComfyUI WebSocket
            comfyui_ws_url = adapter.settings.COMFYUI_BASE_URL.replace("http://", "ws://") + "/ws"
            
            async with websockets.connect(comfyui_ws_url) as comfyui_ws:
                # Subscribe to ComfyUI events
                await comfyui_ws.send(json.dumps({
                    "type": "subscribe",
                    "data": {"events": ["execution_start", "execution_success", "execution_cached", "progress"]}
                }))
                
                # Forward ComfyUI events to our clients
                while True:
                    try:
                        msg = await asyncio.wait_for(comfyui_ws.recv(), timeout=1.0)
                        event = json.loads(msg)
                        
                        # Handle different ComfyUI event types
                        if event.get("type") == "status":
                            # Queue status update
                            pass
                        elif event.get("type") == "progress":
                            # Node execution progress
                            prompt_id = event.get("data", {}).get("prompt_id")
                            if prompt_id:
                                progress = event.get("data", {}).get("progress", 0)
                                max_progress = event.get("data", {}).get("max_progress", 100)
                                if max_progress > 0:
                                    progress_pct = int((progress / max_progress) * 100)
                                    await manager.send_comfyui_event(prompt_id, "progress", {
                                        "progress": progress_pct,
                                        "message": f"Executing node {event.get('data', {}).get('node', '')}"
                                    })
                        elif event.get("type") in ["execution_start", "execution_success", "execution_cached"]:
                            prompt_id = event.get("data", {}).get("prompt_id")
                            if prompt_id:
                                if event.get("type") == "execution_start":
                                    await manager.send_comfyui_event(prompt_id, "running", {
                                        "progress": 0,
                                        "message": "Generation started"
                                    })
                                else:
                                    await manager.send_comfyui_event(prompt_id, "completed", {
                                        "progress": 100,
                                        "message": "Generation completed"
                                    })
                        
                    except asyncio.TimeoutError:
                        # Check if client is still connected
                        try:
                            await websocket.send_json({"type": "heartbeat"})
                        except Exception:
                            break
                    except Exception as e:
                        print(f"ComfyUI WebSocket error: {e}")
                        break
                        
    except WebSocketDisconnect:
        pass
    except Exception as e:
        print(f"ComfyUI WebSocket connection error: {e}")
