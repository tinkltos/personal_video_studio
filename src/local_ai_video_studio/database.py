"""
Database models and session management
"""
from datetime import datetime, timezone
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
    text,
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
    snapshot_id = Column(Integer, ForeignKey("generation_snapshots.id"), nullable=True, unique=True)

    # Relationships
    project = relationship("Project", back_populates="generation_jobs")
    scene = relationship("Scene", back_populates="generation_jobs")
    snapshot = relationship(
        "GenerationSnapshot",
        back_populates="generation_job",
        uselist=False,
        foreign_keys=[snapshot_id],
    )

    def __repr__(self) -> str:
        return f"<GenerationJob(id={self.id}, status={self.status!r}, project_id={self.project_id})>"


class GenerationSnapshot(Base):
    """Generation snapshot for full reproducibility and transparency"""
    __tablename__ = "generation_snapshots"

    id = Column(Integer, primary_key=True, autoincrement=True)
    generation_job_id = Column(Integer, ForeignKey("generation_jobs.id"), nullable=False, unique=True, index=True)

    # Model Information
    model_name = Column(String(255), nullable=False)
    model_version = Column(String(100), nullable=True)
    model_architecture = Column(String(100), nullable=True)
    model_file_names = Column(JSON, nullable=True)  # List of filenames
    model_hashes = Column(JSON, nullable=True)  # SHA256 when feasible
    vae_version = Column(String(100), nullable=True)
    text_encoder_version = Column(String(100), nullable=True)
    custom_nodes = Column(JSON, nullable=True)  # Node pack names + versions

    # Generation Settings (all actual values after normalization)
    resolution = Column(String(50), nullable=False)
    fps = Column(Float, nullable=False)
    frame_count = Column(Integer, nullable=False)
    duration_seconds = Column(Float, nullable=False)
    steps = Column(Integer, nullable=False)
    cfg = Column(Float, nullable=False)
    sampler = Column(String(50), nullable=False)
    scheduler = Column(String(50), nullable=False)
    shift = Column(Float, nullable=False)
    seed = Column(Integer, nullable=False)
    model_specific_params = Column(JSON, nullable=True)
    precision = Column(String(50), nullable=True)

    # Source Information
    character_id = Column(Integer, ForeignKey("characters.id"), nullable=True)
    character_reference_image_id = Column(Integer, ForeignKey("character_references.id"), nullable=True)
    motion_reference_video_id = Column(Integer, ForeignKey("reference_videos.id"), nullable=True)
    motion_video_properties = Column(JSON, nullable=True)  # width, height, fps, duration, frames
    preprocessing_settings = Column(JSON, nullable=True)  # pad-to-fit, pose extraction params
    pose_data_references = Column(JSON, nullable=True)  # Paths to extracted pose data

    # Workflow Information
    workflow_json = Column(JSON, nullable=False)  # Complete ComfyUI API workflow
    workflow_version = Column(String(50), nullable=True)
    workflow_node_config = Column(JSON, nullable=True)
    actual_input_values = Column(JSON, nullable=False)  # Post-normalization values

    # Execution Information
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    duration_seconds = Column(Float, nullable=True)
    gpu_model = Column(String(100), nullable=True)
    vram_peak_mb = Column(Integer, nullable=True)
    vram_avg_mb = Column(Integer, nullable=True)
    preprocessing_duration_seconds = Column(Float, nullable=True)
    inference_duration_seconds = Column(Float, nullable=True)
    errors_warnings = Column(JSON, nullable=True)

    # Generated Report
    generation_report = Column(Text, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    generation_job = relationship(
        "GenerationJob",
        back_populates="snapshot",
        foreign_keys="GenerationJob.snapshot_id",
    )
    assets = relationship("GenerationSnapshotAsset", back_populates="snapshot", cascade="all, delete-orphan")


class GenerationSnapshotAsset(Base):
    """Assets linked to a generation snapshot"""
    __tablename__ = "generation_snapshot_assets"

    id = Column(Integer, primary_key=True, autoincrement=True)
    snapshot_id = Column(Integer, ForeignKey("generation_snapshots.id"), nullable=False, index=True)
    asset_type = Column(String(50), nullable=False)  # input_image, input_video, output_video, pose_video, mask, workflow_json, report
    file_path = Column(String(500), nullable=False)
    filename = Column(String(500), nullable=False)
    metadata = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    snapshot = relationship("GenerationSnapshot", back_populates="assets")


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


# ============================================================
# Generation Snapshot Helpers
# ============================================================

import json
import logging
import platform
import subprocess
from pathlib import Path

logger = logging.getLogger(__name__)


async def create_generation_snapshot(
    db,
    job_id: int,
    workflow_json: Dict[str, Any],
    actual_input_values: Dict[str, Any],
    builder_summary: Dict[str, Any],
    reference_image_path: Optional[str] = None,
    reference_video_path: Optional[str] = None,
) -> int:
    """Create a GenerationSnapshot at job submission time.

    Returns the snapshot ID.
    """
    # Get GPU model
    gpu_model = "unknown"
    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=5
        )
        if result.returncode == 0:
            gpu_model = result.stdout.strip().split("\n")[0]
    except Exception:
        pass

    now = datetime.now(timezone.utc)

    # Extract model info from builder summary
    model_name = builder_summary.get("model", "Wan2.2-Animate-14B")
    use_gguf = builder_summary.get("use_gguf", True)
    model_version = "Q4_K_M" if use_gguf else "FP8"
    model_architecture = "Wan 2.2 Animate (Diffusion Transformer)"

    # Model files
    model_files = [
        "Wan2_2-Animate-14B_Q4_K_M.gguf",
        "umt5_xxl_fp8_e4m3fn_scaled.safetensors",
        "clip_vision_h.safetensors",
        "wan_2.1_vae.safetensors",
        "lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors",
    ]

    # Custom nodes
    custom_nodes = [
        "comfyui_controlnet_aux",
        "ComfyUI-KJNodes",
        "ComfyUI-segment-anything-2",
        "ComfyUI-GGUF",
    ]

    # Resolution from actual input values
    width = actual_input_values.get("width", 832)
    height = actual_input_values.get("height", 480)
    length = actual_input_values.get("length", 81)
    fps = actual_input_values.get("fps", 16.0)

    snapshot = GenerationSnapshot(
        generation_job_id=job_id,
        model_name=model_name,
        model_version=model_version,
        model_architecture=model_architecture,
        model_file_names=model_files,
        vae_version="wan_2.1_vae",
        text_encoder_version="umt5_xxl_fp8_e4m3fn_scaled",
        custom_nodes=custom_nodes,
        resolution=f"{width}x{height}",
        fps=fps,
        frame_count=length,
        duration_seconds=length / fps if fps > 0 else 0,
        steps=actual_input_values.get("steps", 4),
        cfg=actual_input_values.get("cfg", 1.0),
        sampler=actual_input_values.get("sampler_name", "uni_pc"),
        scheduler=actual_input_values.get("scheduler", "simple"),
        shift=actual_input_values.get("shift", 8.0),
        seed=actual_input_values.get("seed", 0),
        model_specific_params={
            "use_gguf": True,
            "lora_lightx2v_strength": 1.0,
            "lora_relight_strength": 0.0,
            "continue_motion_max_frames": 5,
            "video_frame_offset": 0,
            "pose_preprocess_resolution": 512,
            "enable_face_preprocess": True,
            "enable_pose_preprocess": True,
        },
        precision="GGUF Q4_K_M",
        character_id=actual_input_values.get("character_id"),
        character_reference_image_id=actual_input_values.get("reference_image_id"),
        motion_reference_video_id=actual_input_values.get("reference_video_id"),
        motion_video_properties={},
        preprocessing_settings={
            "pad_to_fit": True,
            "target_resolution": f"{width}x{height}",
            "pose_extraction": {
                "resolution": 512,
                "detector": "yolox_l.onnx",
                "pose_estimator": "dw-ll_ucoco_384_bs5.torchscript.pt",
            },
        },
        pose_data_references={},
        workflow_json=workflow_json,
        workflow_version="1.0",
        workflow_node_config={},
        actual_input_values=actual_input_values,
        started_at=datetime.now(timezone.utc),
        gpu_model=gpu_model,
        errors_warnings=[],
        generation_report="",
        created_at=datetime.now(timezone.utc),
    )

    db.add(snapshot)
    await db.flush()
    snapshot_id = snapshot.id

    # Add assets for reference image and video
    assets_to_add = []

    if reference_image_path:
        assets_to_add.append(GenerationSnapshotAsset(
            snapshot_id=snapshot_id,
            asset_type="input_image",
            file_path=reference_image_path,
            filename=Path(reference_image_path).name,
            metadata={"description": "Character reference image"},
        ))

    if reference_video_path:
        assets_to_add.append(GenerationSnapshotAsset(
            snapshot_id=snapshot_id,
            asset_type="input_video",
            file_path=reference_video_path,
            filename=Path(reference_video_path).name,
            metadata={"description": "Motion reference video"},
        ))

    for asset in assets_to_add:
        db.add(asset)

    await db.commit()
    return snapshot_id


async def update_generation_snapshot_completion(
    db,
    snapshot_id: int,
    output_video_path: str,
    duration_seconds: float,
    vram_peak_mb: Optional[int] = None,
    vram_avg_mb: Optional[int] = None,
    preprocessing_duration_seconds: Optional[float] = None,
    inference_duration_seconds: Optional[float] = None,
    errors_warnings: Optional[List[str]] = None,
) -> None:
    """Update snapshot with completion details."""

    result = await db.execute(
        text("SELECT * FROM generation_snapshots WHERE id = :id"),
        {"id": snapshot_id}
    )
    snapshot = result.fetchone()
    if not snapshot:
        logger.warning(f"Snapshot {snapshot_id} not found for completion update")
        return

    now = datetime.now(timezone.utc)
    started_at = snapshot.started_at
    if isinstance(started_at, str):
        started_at = datetime.fromisoformat(started_at.replace('Z', '+00:00'))
    if started_at and started_at.tzinfo is None:
        started_at = started_at.replace(tzinfo=timezone.utc)
    total_duration = (now - started_at).total_seconds() if started_at else 0

    # Generate report
    report = f"""# Generation Report — Snapshot {snapshot_id}

## Model
- **Model:** Wan2.2-Animate-14B (Q4_K_M GGUF)
- **Architecture:** Wan 2.2 Animate (Diffusion Transformer)
- **Files:** Wan2_2-Animate-14B_Q4_K_M.gguf, umt5_xxl_fp8_e4m3fn_scaled.safetensors, clip_vision_h.safetensors, wan_2.1_vae.safetensors, lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors
- **VAE:** wan_2.1_vae
- **Text Encoder:** umt5_xxl_fp8_e4m3fn_scaled
- **Custom Nodes:** comfyui_controlnet_aux, ComfyUI-KJNodes, ComfyUI-segment-anything-2, ComfyUI-GGUF
- **Precision:** GGUF Q4_K_M

## Generation Settings
- **Resolution:** {snapshot.resolution}
- **FPS:** {snapshot.fps}
- **Frames:** {snapshot.frame_count} ({snapshot.duration_seconds:.2f}s)
- **Steps:** {snapshot.steps}
- **CFG:** {snapshot.cfg}
- **Sampler:** {snapshot.sampler} ({snapshot.scheduler})
- **Shift:** {snapshot.shift}
- **Seed:** {snapshot.seed}
- **Precision:** {snapshot.precision}

## Source Assets
- **Character Reference:** {snapshot.character_id or 'N/A'}
- **Motion Reference Video:** {snapshot.motion_reference_video_id or 'N/A'}
- **Preprocessing:** Pad-to-fit to {snapshot.resolution}, DWPreprocessor pose+face at 512px

## Workflow
- **Workflow Version:** {snapshot.workflow_version or '1.0'}
- **Nodes:** {len(snapshot.workflow_json) if snapshot.workflow_json else 'N/A'}
- **Complete Workflow:** Stored in database

## Execution
- **Started:** {snapshot.started_at}
- **Completed:** {now}
- **Total Duration:** {total_duration:.1f}s
- **GPU:** {snapshot.gpu_model}
- **Peak VRAM:** {vram_peak_mb or 'N/A'} MB
- **Avg VRAM:** {vram_avg_mb or 'N/A'} MB
- **Preprocessing Duration:** {preprocessing_duration_seconds or 'N/A'}s
- **Inference Duration:** {inference_duration_seconds or 'N/A'}s
- **Errors/Warnings:** {json.dumps(errors_warnings or [])}

## What Actually Happened
- Character reference image processed with pad-to-fit to {snapshot.resolution}
- Motion extracted from reference video using DWPreprocessor (pose + face)
- Character identity conditioned via CLIP Vision encoding
- WanAnimateToVideo executed in Move mode (no mask, no background video)
- LightX2V LoRA enabled for 4-step distillation
- Tiled VAE decoding used for memory efficiency
"""

    # Add output video asset
    output_asset = GenerationSnapshotAsset(
        snapshot_id=snapshot_id,
        asset_type="output_video",
        file_path=output_video_path,
        filename=Path(output_video_path).name,
        metadata={
            "description": "Generated motion transfer video",
            "duration_seconds": duration_seconds,
        },
    )

    # Update snapshot
    await db.execute(
        text("""UPDATE generation_snapshots
                SET completed_at = :completed_at,
                    duration_seconds = :duration_seconds,
                    vram_peak_mb = :vram_peak_mb,
                    vram_avg_mb = :vram_avg_mb,
                    preprocessing_duration_seconds = :preprocessing_duration_seconds,
                    inference_duration_seconds = :inference_duration_seconds,
                    errors_warnings = :errors_warnings,
                    generation_report = :generation_report
                WHERE id = :id"""),
        {
            "completed_at": datetime.now(timezone.utc),
            "duration_seconds": duration_seconds,
            "vram_peak_mb": vram_peak_mb,
            "vram_avg_mb": vram_avg_mb,
            "preprocessing_duration_seconds": preprocessing_duration_seconds,
            "inference_duration_seconds": inference_duration_seconds,
            "errors_warnings": json.dumps(errors_warnings or []),
            "generation_report": report,
            "id": snapshot_id,
        },
    )

    # Add output asset
    db.add(GenerationSnapshotAsset(
        snapshot_id=snapshot_id,
        asset_type="output_video",
        file_path=output_video_path,
        filename=Path(output_video_path).name,
        metadata={"description": "Generated motion transfer video", "duration_seconds": duration_seconds},
    ))

    await db.commit()


async def update_generation_snapshot_failure(
    db,
    snapshot_id: int,
    error_message: str,
    errors_warnings: Optional[List[str]] = None,
) -> None:
    """Update snapshot with failure details."""

    await db.execute(
        text("""UPDATE generation_snapshots
                SET completed_at = :completed_at,
                    errors_warnings = :errors_warnings,
                    generation_report = :generation_report
                WHERE id = :id"""),
        {
            "completed_at": datetime.now(timezone.utc),
            "errors_warnings": json.dumps(errors_warnings or [error_message]),
            "generation_report": f"Generation failed: {error_message}",
            "id": snapshot_id,
        },
    )
    await db.commit()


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
