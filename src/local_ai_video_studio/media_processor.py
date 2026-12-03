"""
Media processing utilities
Handles video and image processing using FFmpeg
"""
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image

from local_ai_video_studio.config import get_settings


class MediaProcessorError(Exception):
    """Base exception for media processing errors"""
    pass


def _fraction_to_float(value: Any) -> float:
    """Convert an ffprobe rational (e.g. ``"24/1"``, ``"30000/1001"``) to float.

    ffmpeg/ffprobe report frame rates and durations as rational strings. Passing
    those straight to ``float()`` raises ``ValueError``, which is why every
    reference-video upload used to fail with "could not convert string to float".
    """
    if value is None:
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)

    text = str(value).strip()
    if not text:
        return 0.0

    try:
        return float(text)
    except ValueError:
        pass

    if "/" in text:
        numerator, _, denominator = text.partition("/")
        try:
            num = float(numerator.strip())
            den = float(denominator.strip())
            return num / den if den != 0 else 0.0
        except (ValueError, ZeroDivisionError):
            return 0.0

    return 0.0


class MediaProcessor:
    """Processor for media files"""

    def __init__(self):
        self.settings = get_settings()
        self.temp_dir = self.settings.temp_dir

    def get_ffmpeg_command(self, command: str) -> str:
        """Get the FFmpeg executable path"""
        return self.settings.ffmpeg_path if command == "ffmpeg" else self.settings.ffprobe_path

    async def get_video_info(self, video_path: Path) -> Dict[str, Any]:
        """
        Get video information using FFprobe

        Args:
            video_path: Path to the video file

        Returns:
            Dict with video metadata
        """
        try:
            cmd = [
                self.get_ffmpeg_command("ffprobe"),
                "-v", "quiet",
                "-print_format", "json",
                "-show_format",
                "-show_streams",
                str(video_path),
            ]

            import subprocess
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                check=True,
            )

            data = json.loads(result.stdout)

            # Extract relevant information
            video_stream = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)

            if video_stream:
                return {
                    "duration": _fraction_to_float(data.get("format", {}).get("duration", 0)),
                    "width": int(video_stream.get("width", 0)),
                    "height": int(video_stream.get("height", 0)),
                    "fps": _fraction_to_float(video_stream.get("r_frame_rate", "0/1")),
                    "codec": video_stream.get("codec_name"),
                    "bit_rate": video_stream.get("bit_rate"),
                }

            return {
                "duration": 0,
                "width": 0,
                "height": 0,
                "fps": 0,
                "codec": None,
                "bit_rate": None,
            }

        except subprocess.CalledProcessError as e:
            raise MediaProcessorError(f"FFprobe error: {e.stderr}")
        except json.JSONDecodeError as e:
            raise MediaProcessorError(f"JSON decode error: {e}")
        except Exception as e:
            raise MediaProcessorError(f"Unexpected error: {str(e)}")

    async def generate_thumbnail(
        self,
        video_path: Path,
        output_path: Optional[Path] = None,
        time: float = 1.0,
        size: Tuple[int, int] = (320, 180),
    ) -> Path:
        """
        Generate a thumbnail from a video

        Args:
            video_path: Path to the video file
            output_path: Optional path for the thumbnail
            time: Time in seconds to capture
            size: Thumbnail size (width, height)

        Returns:
            Path to the generated thumbnail
        """
        try:
            if output_path is None:
                output_path = self.temp_dir / f"thumb_{video_path.stem}_{int(time)}.jpg"

            cmd = [
                self.get_ffmpeg_command("ffmpeg"),
                "-i", str(video_path),
                "-ss", str(time),
                "-vframes", "1",
                "-vf", f"scale={size[0]}:{size[1]}:force_original_aspect_ratio=decrease",
                "-q:v", "2",
                "-y",
                str(output_path),
            ]

            import subprocess
            subprocess.run(cmd, check=True, capture_output=True)

            return output_path

        except subprocess.CalledProcessError as e:
            raise MediaProcessorError(f"Thumbnail generation error: {e.stderr}")
        except Exception as e:
            raise MediaProcessorError(f"Unexpected error: {str(e)}")

    async def extract_frames(
        self,
        video_path: Path,
        output_dir: Optional[Path] = None,
        frame_interval: float = 1.0,
        max_frames: int = 10,
    ) -> List[Path]:
        """
        Extract frames from a video

        Args:
            video_path: Path to the video file
            output_dir: Optional directory for frames
            frame_interval: Seconds between frames
            max_frames: Maximum number of frames to extract

        Returns:
            List of paths to extracted frames
        """
        try:
            if output_dir is None:
                output_dir = self.temp_dir / f"frames_{video_path.stem}"

            output_dir.mkdir(parents=True, exist_ok=True)

            cmd = [
                self.get_ffmpeg_command("ffmpeg"),
                "-i", str(video_path),
                "-vf", f"fps={1/frame_interval}",
                "-q:v", "2",
                "-y",
                str(output_dir / "frame_%04d.jpg"),
            ]

            import subprocess
            subprocess.run(cmd, check=True, capture_output=True)

            # Find all extracted frames
            frames = sorted(output_dir.glob("frame_*.jpg"))

            # Limit to max_frames
            if len(frames) > max_frames:
                frames = frames[:max_frames]

            return frames

        except subprocess.CalledProcessError as e:
            raise MediaProcessorError(f"Frame extraction error: {e.stderr}")
        except Exception as e:
            raise MediaProcessorError(f"Unexpected error: {str(e)}")

    async def resize_image(
        self,
        image_path: Path,
        output_path: Optional[Path] = None,
        width: Optional[int] = None,
        height: Optional[int] = None,
    ) -> Path:
        """
        Resize an image

        Args:
            image_path: Path to the image file
            output_path: Optional path for the resized image
            width: Target width
            height: Target height

        Returns:
            Path to the resized image
        """
        try:
            if output_path is None:
                output_path = self.temp_dir / f"resized_{image_path.stem}.jpg"

            img = Image.open(image_path)

            # Resize
            if width and height:
                img = img.resize((width, height), Image.Resampling.LANCZOS)
            elif width:
                img.thumbnail((width, 9999), Image.Resampling.LANCZOS)
            elif height:
                img.thumbnail((9999, height), Image.Resampling.LANCZOS)

            img.save(output_path, quality=95)

            return output_path

        except Exception as e:
            raise MediaProcessorError(f"Image resize error: {str(e)}")

    async def extract_audio(
        self,
        video_path: Path,
        output_path: Optional[Path] = None,
    ) -> Path:
        """
        Extract audio from a video

        Args:
            video_path: Path to the video file
            output_path: Optional path for the audio file

        Returns:
            Path to the extracted audio
        """
        try:
            if output_path is None:
                output_path = self.temp_dir / f"audio_{video_path.stem}.wav"

            cmd = [
                self.get_ffmpeg_command("ffmpeg"),
                "-i", str(video_path),
                "-vn",
                "-acodec", "pcm_s16le",
                "-ar", "44100",
                "-y",
                str(output_path),
            ]

            import subprocess
            subprocess.run(cmd, check=True, capture_output=True)

            return output_path

        except subprocess.CalledProcessError as e:
            raise MediaProcessorError(f"Audio extraction error: {e.stderr}")
        except Exception as e:
            raise MediaProcessorError(f"Unexpected error: {str(e)}")

    def validate_video(self, video_path: Path) -> bool:
        """
        Validate if a file is a valid video

        Args:
            video_path: Path to the file

        Returns:
            True if valid video
        """
        video_extensions = {".mp4", ".mov", ".avi", ".mkv", ".webm"}
        return video_path.suffix.lower() in video_extensions

    def validate_image(self, image_path: Path) -> bool:
        """
        Validate if a file is a valid image

        Args:
            image_path: Path to the file

        Returns:
            True if valid image
        """
        image_extensions = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp"}
        return image_path.suffix.lower() in image_extensions

    async def create_video_preview(
        self,
        video_path: Path,
        output_path: Optional[Path] = None,
    ) -> Path:
        """
        Create a video preview by extracting a few seconds

        Args:
            video_path: Path to the video file
            output_path: Optional path for the preview

        Returns:
            Path to the preview video
        """
        try:
            if output_path is None:
                output_path = self.temp_dir / f"preview_{video_path.stem}.mp4"

            cmd = [
                self.get_ffmpeg_command("ffmpeg"),
                "-i", str(video_path),
                "-t", "5",
                "-c:v", "libx264",
                "-crf", "23",
                "-preset", "medium",
                "-c:a", "aac",
                "-y",
                str(output_path),
            ]

            import subprocess
            subprocess.run(cmd, check=True, capture_output=True)

            return output_path

        except subprocess.CalledProcessError as e:
            raise MediaProcessorError(f"Video preview creation error: {e.stderr}")
        except Exception as e:
            raise MediaProcessorError(f"Unexpected error: {str(e)}")
