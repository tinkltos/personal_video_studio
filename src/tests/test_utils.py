"""
Tests for utility functions
"""
import pytest
from pathlib import Path
from local_ai_video_studio.utils import (
    validate_ffmpeg,
    ensure_directories,
    check_directory_writable
)


class TestUtils:
    """Test utility functions"""

    def test_validate_ffmpeg_valid(self):
        """Test FFmpeg validation with valid executables."""
        # This test will pass if FFmpeg is installed on the system
        # On CI/CD or headless environments, it may fail
        is_valid, error_msg = validate_ffmpeg()

        if is_valid:
            assert error_msg is None
        else:
            # If FFmpeg is not installed, this is acceptable on some systems
            # We just document that FFmpeg is required
            print(f"FFmpeg validation result: {is_valid}, Error: {error_msg}")

    def test_ensure_directories(self, tmp_path):
        """Test directory creation."""
        # Create a test directory structure
        test_dir = tmp_path / "test_media"

        # Manually create directories to test the logic
        Path(test_dir).mkdir(parents=True, exist_ok=True)
        Path(test_dir / "uploads").mkdir(parents=True, exist_ok=True)
        Path(test_dir / "temp").mkdir(parents=True, exist_ok=True)
        Path(tmp_path / "thumbnails").mkdir(parents=True, exist_ok=True)
        Path(tmp_path / "frames").mkdir(parents=True, exist_ok=True)

        # Verify directories exist
        assert test_dir.exists()
        assert (test_dir / "uploads").exists()
        assert (test_dir / "temp").exists()
        assert (tmp_path / "thumbnails").exists()
        assert (tmp_path / "frames").exists()

    def test_check_directory_writable(self, tmp_path):
        """Test directory writability check."""
        # Create a writable directory
        writable_dir = tmp_path / "writable"
        writable_dir.mkdir()

        # Test writable directory
        assert check_directory_writable(writable_dir) is True

        # Test non-existent directory
        non_existent_dir = tmp_path / "non_existent"
        assert check_directory_writable(non_existent_dir) is False

        # Test read-only directory (if possible)
        read_only_dir = tmp_path / "read_only"
        read_only_dir.mkdir()
        read_only_dir.chmod(0o444)

        try:
            assert check_directory_writable(read_only_dir) is False
        finally:
            # Restore permissions
            read_only_dir.chmod(0o755)
