"""
ComfyUI Adapter Service
Handles communication with ComfyUI server
"""
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urljoin

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from local_ai_video_studio.config import get_settings
from local_ai_video_studio.database import (
    ComfyUIConnection,
    GenerationJob,
    Workflow,
)


class ComfyUIError(Exception):
    """Base exception for ComfyUI errors"""
    pass


class ComfyUIConnectionError(ComfyUIError):
    """Exception for ComfyUI connection errors"""
    pass


class ComfyUITimeoutError(ComfyUIError):
    """Exception for ComfyUI timeout errors"""
    pass


class ComfyUIAdapter:
    """Adapter for ComfyUI server communication"""

    def __init__(self, session: Optional[AsyncSession] = None):
        self.settings = get_settings()
        self.session = session
        self.client = httpx.AsyncClient(
            base_url=self.settings.COMFYUI_BASE_URL,
            timeout=self.settings.COMFYUI_TIMEOUT,
            follow_redirects=True,
        )

    async def check_connection(self) -> Dict[str, Any]:
        """
        Check if ComfyUI server is reachable

        Returns:
            Dict with connection status and server info
        """
        try:
            # Try to get server info
            response = await self.client.get("/system_stats")

            if response.status_code == 200:
                data = response.json()
                return {
                    "connected": True,
                    "server_info": data,
                    "error": None,
                }

            return {
                "connected": False,
                "server_info": None,
                "error": f"Unexpected status code: {response.status_code}",
            }

        except httpx.TimeoutException as e:
            return {
                "connected": False,
                "server_info": None,
                "error": f"Connection timeout: {str(e)}",
            }
        except httpx.RequestError as e:
            return {
                "connected": False,
                "server_info": None,
                "error": f"Request error: {str(e)}",
            }
        except Exception as e:
            return {
                "connected": False,
                "server_info": None,
                "error": f"Unexpected error: {str(e)}",
            }

    async def get_server_stats(self) -> Dict[str, Any]:
        """
        Get server statistics

        Returns:
            Dict with GPU and system information
        """
        try:
            response = await self.client.get("/system_stats")

            if response.status_code == 200:
                return {
                    "connected": True,
                    "data": response.json(),
                }

            return {
                "connected": False,
                "data": None,
            }

        except Exception as e:
            return {
                "connected": False,
                "data": None,
                "error": str(e),
            }

    async def get_object_info(self) -> Dict[str, Any]:
        """
        Get ComfyUI object info (available nodes and inputs)

        Returns:
            Dict with node class information
        """
        try:
            response = await self.client.get("/object_info")

            if response.status_code == 200:
                return {
                    "connected": True,
                    "data": response.json(),
                }

            return {
                "connected": False,
                "data": None,
            }

        except Exception as e:
            return {
                "connected": False,
                "data": None,
                "error": str(e),
            }

    async def upload_image(self, image_path: Path) -> Dict[str, Any]:
        """
        Upload an image to ComfyUI

        Args:
            image_path: Path to the image file

        Returns:
            Dict with upload result and image name
        """
        try:
            with open(image_path, "rb") as f:
                files = {"image": (image_path.name, f, "image/jpeg")}
                response = await self.client.post("/upload/image", files=files)

            if response.status_code == 200:
                data = response.json()
                return {
                    "success": True,
                    "data": data,
                }

            return {
                "success": False,
                "error": f"Upload failed: {response.status_code}",
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
            }

    async def submit_workflow(
        self,
        workflow: Dict[str, Any],
        prompt_data: Optional[Dict[str, Any]] = None,
    ) -> Tuple[Dict[str, Any], str]:
        """
        Submit a workflow to ComfyUI

        Args:
            workflow: Workflow JSON
            prompt_data: Prompt parameters (currently unused as workflow should contain all parameters)

        Returns:
            Tuple of (response_data, comfyui_prompt_id)
        """
        import logging
        import os
        
        logger = logging.getLogger(__name__)
        
        try:
            payload = {
                "prompt": workflow,
                "client_id": str(self.client.headers.get("X-Client-ID", "local-ai-video-studio")),
            }

            # --- payload summary (logged at INFO, full JSON on disk) -----------
            # The full prompt is written to logs/wan22_payload_<prompt_id>.json
            # *after* the response, because only then is the real ComfyUI
            # prompt_id known. Naming the file from the workflow itself is not
            # possible (a node graph carries no prompt_id), which previously
            # made every submission collide on wan22_payload_unknown.json.
            model_names = []
            for node in workflow.values():
                if not isinstance(node, dict):
                    continue
                inputs = node.get("inputs", {})
                class_type = node.get("class_type")
                if class_type == "UNETLoader":
                    model_names.append(f"unet: {inputs.get('unet_name', 'unknown')}")
                elif class_type == "CLIPLoader":
                    model_names.append(f"clip: {inputs.get('clip_name', 'unknown')}")
                elif class_type == "VAELoader":
                    model_names.append(f"vae: {inputs.get('vae_name', 'unknown')}")

            uploaded_images = [
                str(node.get("inputs", {}).get("image", ""))
                for node in workflow.values()
                if isinstance(node, dict)
                and node.get("class_type") == "LoadImage"
                and node.get("inputs", {}).get("image")
            ]

            logger.info(
                f"Submitting workflow to ComfyUI - models: {', '.join(model_names)}, "
                f"uploaded images: {uploaded_images}"
            )
            logger.debug(
                f"Sending payload to ComfyUI: {json.dumps(payload, indent=2)[:1000]}..."
            )

            response = await self.client.post("/prompt", json=payload)

            if response.status_code == 200:
                try:
                    data = response.json()
                    prompt_id = data.get("prompt_id")

                    if not prompt_id:
                        raise ComfyUIError("No prompt_id returned from server")

                    # Persist the exact prompt that was accepted by ComfyUI,
                    # keyed by the real prompt_id so submissions never collide.
                    try:
                        # Walk up to the repo root (the parent of the package
                        # dir) instead of a fixed number of `parent` hops: the
                        # flat `src/local_ai_video_studio` layout means that
                        # path depends on where the checkout lives, and in a
                        # git worktree the 4-hop version escaped the root.
                        log_dir = Path(__file__).resolve().parent.parent.parent / "logs"
                        log_dir.mkdir(parents=True, exist_ok=True)
                        log_file_path = log_dir / f"wan22_payload_{prompt_id}.json"
                        with open(log_file_path, "w") as f:
                            json.dump(payload, f, indent=2, ensure_ascii=False)
                    except Exception as log_err:
                        logger.warning(f"Could not write payload log file: {log_err}")

                    return data, prompt_id
                except Exception as e:
                    import logging
                    logger = logging.getLogger(__name__)
                    logger.error(f"Error parsing response: {e}")
                    logger.error(f"Response status: {response.status_code}")
                    logger.error(f"Response headers: {response.headers}")
                    logger.error(f"Response text length: {len(response.text)}")
                    logger.error(f"Response text preview: {response.text[:500]}")
                    raise ComfyUIError(f"Failed to parse ComfyUI response: {e}")

            raise ComfyUIError(f"Unexpected status code: {response.status_code}")

        except httpx.TimeoutException:
            raise ComfyUITimeoutError("Workflow submission timeout")
        except httpx.RequestError as e:
            raise ComfyUIError(f"Request error: {str(e)}")
        except Exception as e:
            raise ComfyUIError(f"Unexpected error: {str(e)}")

    async def wait_for_result(
        self,
        prompt_id: str,
        poll_interval: int = 2,
        timeout: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Wait for workflow execution to complete

        Args:
            prompt_id: ComfyUI prompt ID
            poll_interval: Seconds between polls
            timeout: Maximum wait time in seconds

        Returns:
            Dict with workflow result
        """
        import asyncio
        
        timeout = timeout or self.settings.COMFYUI_TIMEOUT
        start_time = time.time()
        history_url = self.settings.COMFYUI_BASE_URL

        while True:
            # Check timeout
            elapsed = time.time() - start_time
            if elapsed > timeout:
                raise ComfyUITimeoutError(f"Timeout waiting for result (elapsed: {elapsed:.1f}s)")

            try:
                response = await self.client.get(f"/history/{prompt_id}")

                if response.status_code == 200:
                    data = response.json()

                    if prompt_id in data:
                        return data[prompt_id]

            except httpx.RequestError as e:
                raise ComfyUIError(f"History request error: {str(e)}")

            # Wait before next poll (async sleep)
            await asyncio.sleep(poll_interval)

    async def get_workflow_history(self, prompt_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Get workflow history

        Args:
            prompt_id: Optional specific prompt ID

        Returns:
            Dict with workflow history
        """
        try:
            if prompt_id:
                response = await self.client.get(f"/history/{prompt_id}")
            else:
                response = await self.client.get("/history")

            if response.status_code == 200:
                return response.json()

            raise ComfyUIError(f"Unexpected status code: {response.status_code}")

        except httpx.RequestError as e:
            raise ComfyUIError(f"Request error: {str(e)}")

    async def get_workflow_result(self, comfyui_prompt_id: str) -> Dict[str, Any]:
        """
        Get result for a specific workflow execution

        Args:
            comfyui_prompt_id: ComfyUI prompt ID

        Returns:
            Dict with workflow result
        """
        try:
            response = await self.client.get(f"/history/{comfyui_prompt_id}")

            if response.status_code == 200:
                data = response.json()

                if comfyui_prompt_id in data:
                    return data[comfyui_prompt_id]

            raise ComfyUIError(f"No result found for prompt ID: {comfyui_prompt_id}")

        except httpx.RequestError as e:
            raise ComfyUIError(f"Request error: {str(e)}")

    async def get_workflow_status(
        self,
        comfyui_prompt_id: str,
    ) -> Dict[str, Any]:
        """
        Get status of a workflow execution

        Args:
            comfyui_prompt_id: ComfyUI prompt ID

        Returns:
            Dict with workflow status
        """
        try:
            response = await self.client.get(f"/history/{comfyui_prompt_id}")

            if response.status_code == 200:
                data = response.json()

                if comfyui_prompt_id in data:
                    return data[comfyui_prompt_id]

            return {"status": "not_found"}

        except Exception as e:
            return {"status": "error", "error": str(e)}

    async def cancel_prompt(self, comfyui_prompt_id: str) -> Dict[str, Any]:
        """
        Cancel a running workflow

        Args:
            comfyui_prompt_id: ComfyUI prompt ID

        Returns:
            Dict with cancellation result
        """
        try:
            response = await self.client.post(
                "/prompt",
                json={"prompt_id": comfyui_prompt_id, "action": "cancel"},
            )

            if response.status_code == 200:
                return {"success": True}

            return {"success": False, "error": f"Failed to cancel: {response.status_code}"}

        except Exception as e:
            return {"success": False, "error": str(e)}

    async def get_queue_info(self) -> Dict[str, Any]:
        """
        Get queue information

        Returns:
            Dict with queue status
        """
        try:
            response = await self.client.get("/history")

            if response.status_code == 200:
                return {
                    "queue_length": len(response.json()),
                    "status": "success",
                }

            return {"status": "error", "error": f"Unexpected status code: {response.status_code}"}

        except Exception as e:
            return {"status": "error", "error": str(e)}

    async def fetch_image(self, image_name: str) -> bytes:
        """
        Fetch an image from ComfyUI

        Args:
            image_name: Name of the image file

        Returns:
            Image bytes
        """
        try:
            response = await self.client.get(f"/view?filename={image_name}")

            if response.status_code == 200:
                return response.content

            raise ComfyUIError(f"Failed to fetch image: {response.status_code}")

        except httpx.RequestError as e:
            raise ComfyUIError(f"Request error: {str(e)}")

    async def close(self) -> None:
        """Close the HTTP client"""
        if self.client:
            await self.client.aclose()

    async def __aenter__(self):
        """Async context manager entry"""
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        await self.close()
