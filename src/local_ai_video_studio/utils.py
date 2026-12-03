"""
Utility functions
"""
import subprocess
from pathlib import Path
from typing import Tuple, Optional

from local_ai_video_studio.config import get_settings


def validate_ffmpeg() -> Tuple[bool, Optional[str]]:
    """
    Validate FFmpeg and FFprobe executables are available.

    Returns:
        Tuple of (is_valid, error_message)
    """
    settings = get_settings()

    try:
        # Check ffmpeg
        result = subprocess.run(
            [settings.ffmpeg_path, "-version"],
            capture_output=True,
            text=True,
            timeout=5
        )
        if result.returncode != 0:
            return False, f"FFmpeg not found or not executable: {settings.ffmpeg_path}"

        # Check ffprobe
        result = subprocess.run(
            [settings.ffprobe_path, "-version"],
            capture_output=True,
            text=True,
            timeout=5
        )
        if result.returncode != 0:
            return False, f"FFprobe not found or not executable: {settings.ffprobe_path}"

        return True, None

    except FileNotFoundError as e:
        return False, f"Executable not found: {str(e)}"
    except subprocess.TimeoutExpired:
        return False, "FFmpeg validation timed out"
    except subprocess.CalledProcessError as e:
        return False, f"FFmpeg execution error: {e.stderr}"
    except Exception as e:
        return False, f"Unexpected error during FFmpeg validation: {str(e)}"


def ensure_directories() -> None:
    """
    Ensure all required directories exist.
    """
    settings = get_settings()

    Path(settings.media_root).mkdir(parents=True, exist_ok=True)
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
    Path(settings.temp_dir).mkdir(parents=True, exist_ok=True)
    Path(settings.thumbnail_dir).mkdir(parents=True, exist_ok=True)
    Path(settings.frames_path).mkdir(parents=True, exist_ok=True)


def check_directory_writable(path: Path) -> bool:
    """
    Check if a directory is writable.

    Args:
        path: Directory path to check

    Returns:
        True if directory is writable
    """
    try:
        test_file = path / ".write_test"
        test_file.touch()
        test_file.unlink()
        return True
    except (IOError, OSError):
        return False
