"""
Configuration management for the application.
"""
import os
import subprocess
from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings
from pydantic import Field, ConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = ConfigDict(
        env_prefix="",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",  # Ignore extra fields from .env file
    )

    # Backend Configuration
    APP_NAME: str = Field(default="Local AI Video Studio")
    APP_ENV: str = Field(default="development")
    DEBUG: bool = Field(default=True)
    LOG_LEVEL: str = Field(default="INFO")
    HOST: str = Field(default="0.0.0.0")
    BACKEND_PORT: int = Field(default=8000)
    DATABASE_URL: str = Field(default="sqlite+aiosqlite:///./local_ai_video_studio.db")
    SECRET_KEY: str = Field(default="change-this-secret-key-in-production")
    ALLOWED_ORIGINS: str = Field(default="*")

    # ComfyUI Configuration
    COMFYUI_BASE_URL: str = Field(default="http://localhost:8188")
    COMFYUI_API_KEY: str = Field(default="")
    COMFYUI_TIMEOUT: int = Field(default=300)
    COMFYUI_MAX_QUEUE_SIZE: int = Field(default=10)

    # Media Storage
    MEDIA_ROOT: str = Field(default="./media")
    UPLOAD_DIR: str = Field(default="./media/uploads")
    TEMP_DIR: str = Field(default="./media/temp")
    THUMBNAIL_PATH: str = Field(default="./thumbnails")
    FRAMES_PATH: str = Field(default="./frames")

    # Frontend Configuration
    FRONTEND_URL: str = Field(default="http://localhost:5173")
    VITE_API_URL: str = Field(default="http://localhost:8000")
    VITE_APP_TITLE: str = Field(default="Local AI Video Studio")

    # FFmpeg
    FFMPEG_PATH: str = Field(default="ffmpeg")
    FFPROBE_PATH: str = Field(default="ffprobe")
    ffmpeg_path: str = Field(default="ffmpeg")
    ffprobe_path: str = Field(default="ffprobe")

    def validate_ffmpeg(self) -> bool:
        """Validate FFmpeg and FFprobe executables are available."""
        try:
            # Check ffmpeg
            result = subprocess.run(
                [self.ffmpeg_path, "-version"],
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode != 0:
                return False

            # Check ffprobe
            result = subprocess.run(
                [self.ffprobe_path, "-version"],
                capture_output=True,
                text=True,
                timeout=5
            )
            return result.returncode == 0

        except (subprocess.TimeoutExpired, FileNotFoundError, subprocess.CalledProcessError):
            return False

    def ensure_directories(self) -> None:
        """Ensure all required directories exist."""
        Path(self.media_root).mkdir(parents=True, exist_ok=True)
        Path(self.upload_dir).mkdir(parents=True, exist_ok=True)
        Path(self.temp_dir).mkdir(parents=True, exist_ok=True)
        Path(self.thumbnail_dir).mkdir(parents=True, exist_ok=True)
        Path(self.frames_path).mkdir(parents=True, exist_ok=True)

    # Additional properties
    @property
    def media_root(self) -> Path:
        """Get the media root directory."""
        return Path(self.MEDIA_ROOT)

    @property
    def upload_dir(self) -> Path:
        """Get the upload directory."""
        return Path(self.UPLOAD_DIR)

    @property
    def thumbnail_dir(self) -> Path:
        """Get the thumbnail directory."""
        return Path(self.THUMBNAIL_PATH)

    @property
    def temp_dir(self) -> Path:
        """Get the temporary directory."""
        return Path(self.TEMP_DIR)

    @property
    def frames_path(self) -> Path:
        """Get the frames directory."""
        return Path(self.FRAMES_PATH)


# Global settings instance
_settings_instance: Optional[Settings] = None


def get_settings() -> Settings:
    """Get the global settings instance.

    Returns:
        Settings: The global settings instance.
    """
    global _settings_instance
    if _settings_instance is None:
        _settings_instance = Settings()
    return _settings_instance
