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


def detect_multi_panel_image(
    image_path: Path,
    min_panel_area_ratio: float = 0.05,
) -> List[Dict[str, Any]]:
    """
    Detect multi-panel/multi-view images (character turnarounds, model sheets).

    Uses heuristics to detect panel-like regions:
    - Analyzes row/column uniformity (modality)
    - Identifies panel boundaries via grid-like patterns
    - Returns list of bounding boxes for detected panels

    Args:
        image_path: Path to the image file
        min_panel_area_ratio: Minimum area ratio for a valid panel (default 0.05 = 5%)

    Returns:
        List of dicts with 'bbox' (x, y, w, h) and 'center' (cx, cy) for each panel
    """
    from PIL import Image
    import numpy as np
    from collections import Counter

    try:
        with Image.open(image_path) as img:
            # Convert to RGB if necessary (handle alpha)
            if img.mode in ("RGBA", "PA"):
                # For RGBA, get dominant color from RGB channels
                rgb = np.array(img.convert("RGB"))
            else:
                rgb = np.array(img)

            if len(rgb.shape) != 3 or rgb.shape[2] != 3:
                return []

            h, w = rgb.shape[:2]
            pixels = rgb.reshape(-1, 3)

            # Find modal (dominant) color
            pixel_counts = Counter(map(tuple, pixels))
            if len(pixel_counts) == 0:
                return []
            modal_color = np.array(pixel_counts.most_common(1)[0][0])
            modal_threshold = 30  # Allow some variation

            # Create mask of "background" pixels (close to modal color)
            color_diff = np.abs(pixels - modal_color).sum(axis=1)
            is_background = color_diff <= modal_threshold * 3

            # Reshape back to image
            bg_mask = is_background.reshape(h, w)

            # Detect rows/columns that are predominantly background
            row_bg_ratio = bg_mask.mean(axis=1)
            col_bg_ratio = bg_mask.mean(axis=0)

            # Find panel boundaries
            # A panel is surrounded by background on at least 2 sides
            row_thresholds = row_bg_ratio >= 0.6
            col_thresholds = col_bg_ratio >= 0.6

            # Find transitions
            row_boundaries = np.where(np.diff(row_thresholds.astype(int)) != 0)[0]
            col_boundaries = np.where(np.diff(col_thresholds.astype(int)) != 0)[0]

            panels = []

            # If we have clear grid structure
            if len(row_boundaries) >= 4 and len(col_boundaries) >= 4:
                # Extract panel regions
                row_edges = sorted([0] + list(row_boundaries) + [h])
                col_edges = sorted([0] + list(col_boundaries) + [w])

                for i in range(len(row_edges) - 2):
                    for j in range(len(col_edges) - 2):
                        y1, y2 = row_edges[i], row_edges[i + 2]
                        x1, x2 = col_edges[j], col_edges[j + 2]

                        panel_h = y2 - y1
                        panel_w = x2 - x1
                        panel_area = panel_h * panel_w

                        if panel_area >= min_panel_area_ratio * (w * h):
                            panels.append({
                                "bbox": (x1, y1, panel_w, panel_h),
                                "center": (x1 + panel_w // 2, y1 + panel_h // 2),
                                "area": panel_area,
                            })

            # Also check for simple single-panel image
            if len(panels) == 0:
                # Check if image has strong content (not primarily background)
                content_ratio = 1 - bg_mask.mean()
                if content_ratio > 0.3:
                    # Single panel - the whole image
                    panels.append({
                        "bbox": (0, 0, w, h),
                        "center": (w // 2, h // 2),
                        "area": w * h,
                    })

            return panels

    except Exception:
        return []


def prepare_reference_for_conditioning(
    source_path: Path,
    out_dir: Path,
    width: int,
    height: int,
    max_bytes: int = 10 * 1024 * 1024,  # 10MB default
) -> Dict[str, Any]:
    """
    Prepare a reference image for Wan 2.2 TI2V conditioning.

    Applies pad-to-fit resize to match target aspect ratio without cropping.
    Uses LANCZOS resampling and pads with dominant background color.

    Args:
        source_path: Path to the source image
        out_dir: Output directory for the processed image
        width: Target width
        height: Target height
        max_bytes: Maximum output size in bytes (default 10MB)

    Returns:
        Dict with keys:
            - 'path': Path to the processed image
            - 'original_size': (width, height) tuple
            - 'mode': Image mode used
            - 'padded': True if padding was applied
            - 'aspect_ratio_change': Dict with 'original', 'target', 'scale_factor'
            - 'panels_detected': List of panel bbox if multi-panel detected
    """
    from PIL import Image
    import numpy as np
    from collections import Counter

    if not source_path.exists():
        raise MediaProcessorError(f"Source image not found: {source_path}")

    out_dir.mkdir(parents=True, exist_ok=True)

    try:
        with Image.open(source_path) as img:
            original_mode = img.mode
            original_size = img.size
            orig_w, orig_h = original_size

            # Calculate target aspect ratio
            target_aspect = width / height
            orig_aspect = orig_w / orig_h

            aspect_changed = abs(target_aspect - orig_aspect) > 0.01

            # Find dominant color for padding
            if original_mode in ("RGBA", "PA"):
                # For transparent images, check if there's significant alpha
                alpha = np.array(img.split()[-1]) if img.mode == "RGBA" else None
                has_alpha = alpha is not None and alpha.mean() < 255 * 0.9
            else:
                has_alpha = False

            # Get RGB data for dominant color calculation
            rgb_img = img.convert("RGB") if img.mode in ("RGBA", "PA", "P") else img
            rgb_array = np.array(rgb_img)
            pixels = rgb_array.reshape(-1, 3)

            # Find dominant color
            pixel_counts = Counter(map(tuple, pixels))
            if len(pixel_counts) > 0:
                dominant_rgb = np.array(pixel_counts.most_common(1)[0][0])
            else:
                dominant_rgb = np.array([255, 255, 255])

            # Calculate scale factor to fit within target while preserving aspect
            scale = min(width / orig_w, height / orig_h)
            new_w = int(orig_w * scale)
            new_h = int(orig_h * scale)

            # Ensure dimensions are multiples of 32 for Wan
            new_w = max(32, (new_w // 32) * 32)
            new_h = max(32, (new_h // 32) * 32)

            # Resize with LANCZOS
            resized = img.resize((new_w, new_h), Image.Resampling.LANCZOS)

            # Create output image with padding
            if has_alpha:
                # Preserve alpha channel
                output_img = Image.new("RGBA", (width, height), (*dominant_rgb.tolist(), 255))
                resized = resized.convert("RGBA")
            else:
                output_img = Image.new("RGB", (width, height), tuple(dominant_rgb.tolist()))
                if resized.mode == "RGBA":
                    resized = resized.convert("RGB")

            # Center the image
            pad_x = (width - new_w) // 2
            pad_y = (height - new_h) // 2
            output_img.paste(resized, (pad_x, pad_y))

            # Generate output path
            stem = source_path.stem
            suffix = source_path.suffix.lower()
            out_format = "PNG" if has_alpha else "JPEG"
            out_path = out_dir / f"{stem}_padded_{width}x{height}.{out_format.lower().replace('jpeg', 'jpg')}"

            # Check for multi-panel images
            panels = detect_multi_panel_image(source_path)

            # quality is only meaningful for JPEG; passing it to the PNG
            # encoder is ignored and emits no compression at all.
            save_kwargs = {"quality": 95} if out_format == "JPEG" else {}
            output_img.save(out_path, format=out_format, **save_kwargs)

            # Check file size
            actual_size = out_path.stat().st_size
            if actual_size > max_bytes and out_format != "JPEG":
                # Save as JPEG to reduce size
                jpeg_path = out_dir / f"{stem}_padded_{width}x{height}.jpg"
                output_img.convert("RGB").save(jpeg_path, "JPEG", quality=85)
                out_path = jpeg_path

            return {
                "path": str(out_path),
                "original_size": original_size,
                "mode": original_mode,
                "padded": aspect_changed or (new_w != width) or (new_h != height),
                "aspect_ratio_change": {
                    "original": orig_aspect,
                    "target": target_aspect,
                    "scale_factor": scale,
                },
                "panels_detected": panels,
            }

    except Exception as e:
        raise MediaProcessorError(f"Failed to prepare reference image: {str(e)}")
