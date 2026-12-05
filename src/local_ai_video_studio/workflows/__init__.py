"""
Workflow registry module
Manages workflow definitions and templates
"""
import copy
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Callable
from uuid import uuid4

from local_ai_video_studio.config import get_settings

# Import Wan 2.2 workflow builders
try:
    from local_ai_video_studio.workflows.wan22_ti2v import (
        build_wan22_ti2v_workflow,
        build_wan22_ti2v_workflow_ext,
        get_wan22_ti2v_template,
        describe_workflow,
        validate_workflow,
        workflow_to_json,
    )
    from local_ai_video_studio.workflows.wan22_animate import (
        build_wan22_animate_workflow,
        build_wan22_animate_workflow_ext,
        get_wan22_animate_template,
        validate_workflow as validate_animate_workflow,
    )
    WAN22_AVAILABLE = True
except ImportError:
    WAN22_AVAILABLE = False
    print("Warning: Wan 2.2 workflow builder not available")


# Builder function registry for built-in workflows
_BUILTIN_BUILDERS = {
    "wan22_ti2v": lambda **params: build_wan22_ti2v_workflow(**params) if WAN22_AVAILABLE else None,
    "wan22_animate": lambda **params: build_wan22_animate_workflow(**params) if WAN22_AVAILABLE else None,
}


@dataclass
class WorkflowTemplate:
    """Workflow template dataclass"""
    name: str
    description: str
    workflow_type: str  # image, video
    workflow_json: Dict[str, Any]
    input_mapping: Optional[Dict[str, Any]] = None
    node_mapping: Optional[Dict[str, Any]] = None


class WorkflowRegistry:
    """Registry for workflow definitions"""

    def __init__(self, workflow_dir: Optional[Path] = None):
        self.workflows: Dict[str, WorkflowTemplate] = {}
        # Default to src/workflows directory, not media/workflows
        if workflow_dir is None:
            # Use the package workflows directory
            package_dir = Path(__file__).parent
            self.workflow_dir = package_dir
        else:
            self.workflow_dir = workflow_dir
        self._load_workflows()
        self._register_builtin_workflows()

    def _register_builtin_workflows(self) -> None:
        """Register built-in workflow builders"""
        if WAN22_AVAILABLE:
            try:
                workflow_json = get_wan22_ti2v_template()
                template = WorkflowTemplate(
                    name="wan22_ti2v",
                    description="Wan 2.2 Text-to-Video and Image-to-Video (5B model)",
                    workflow_type="video",
                    workflow_json=workflow_json,
                )
                self.workflows["wan22_ti2v"] = template
                print("Registered Wan 2.2 TI2V workflow")
            except Exception as e:
                print(f"Error registering Wan 2.2 workflow: {e}")

            try:
                workflow_json = get_wan22_animate_template()
                template = WorkflowTemplate(
                    name="wan22_animate",
                    description="Wan 2.2 Animate - Character Animation and Motion Transfer (14B model)",
                    workflow_type="video",
                    workflow_json=workflow_json,
                )
                self.workflows["wan22_animate"] = template
                print("Registered Wan 2.2 Animate workflow")
            except Exception as e:
                print(f"Error registering Wan 2.2 Animate workflow: {e}")

    def _load_workflows(self) -> None:
        """Load workflow templates from the workflow directory"""
        if not self.workflow_dir.exists():
            self.workflow_dir.mkdir(parents=True, exist_ok=True)
            return

        # Load JSON workflow files
        for workflow_file in self.workflow_dir.glob("*.json"):
            try:
                with open(workflow_file, "r") as f:
                    workflow_data = json.load(f)

                # Determine workflow type
                workflow_type = workflow_data.get("type", "image")

                # Get input mapping if available
                input_mapping = workflow_data.get("input_mapping")

                # Create template
                template = WorkflowTemplate(
                    name=workflow_data.get("name", workflow_file.stem),
                    description=workflow_data.get("description", ""),
                    workflow_type=workflow_type,
                    workflow_json=workflow_data,
                    input_mapping=input_mapping,
                )

                self.workflows[workflow_file.stem] = template
                print(f"Loaded workflow: {workflow_file.stem}")

            except Exception as e:
                print(f"Error loading workflow {workflow_file}: {e}")

    def get_workflow(self, workflow_id: str) -> Optional[WorkflowTemplate]:
        """Get a workflow by ID"""
        return self.workflows.get(workflow_id)

    def list_workflows(self, workflow_type: Optional[str] = None) -> List[WorkflowTemplate]:
        """List all workflows, optionally filtered by type"""
        if workflow_type:
            return [w for w in self.workflows.values() if w.workflow_type == workflow_type]
        return list(self.workflows.values())

    def create_workflow(
        self,
        name: str,
        description: str,
        workflow_type: str,
        workflow_json: Dict[str, Any],
        input_mapping: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Create a new workflow"""
        workflow_id = str(uuid4())

        template = WorkflowTemplate(
            name=name,
            description=description,
            workflow_type=workflow_type,
            workflow_json=workflow_json,
            input_mapping=input_mapping,
        )

        self.workflows[workflow_id] = template

        return workflow_id

    def save_workflow(
        self,
        workflow_id: str,
        workflow_json: Dict[str, Any],
        description: Optional[str] = None,
        input_mapping: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """Save or update a workflow"""
        if workflow_id not in self.workflows:
            return False

        self.workflows[workflow_id].workflow_json = workflow_json
        self.workflows[workflow_id].input_mapping = input_mapping
        if description:
            self.workflows[workflow_id].description = description

        return True

    def delete_workflow(self, workflow_id: str) -> bool:
        """Delete a workflow"""
        if workflow_id in self.workflows:
            del self.workflows[workflow_id]
            return True
        return False

    def get_default_image_workflow(self) -> Optional[WorkflowTemplate]:
        """Get the default image generation workflow"""
        image_workflows = [w for w in self.workflows.values() if w.workflow_type == "image"]
        if image_workflows:
            return image_workflows[0]
        return None

    def map_inputs(
        self,
        workflow: WorkflowTemplate,
        input_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Map input data to workflow nodes based on input_mapping

        Args:
            workflow: Workflow template
            input_data: Input data from user

        Returns:
            Mapped workflow with inputs populated
        """
        # Use deepcopy to avoid mutating the original template
        workflow_copy = copy.deepcopy(workflow.workflow_json)

        if not workflow.input_mapping:
            # Remove top-level keys that match input_data keys (except prompt)
            for input_key in list(input_data.keys()):
                if input_key != "prompt" and input_key in workflow_copy:
                    del workflow_copy[input_key]
            return workflow_copy

        # Handle both flat node maps and template format with "prompt" key
        # Check if this is a flat node map (node-id-keyed dict)
        is_flat_map = "prompt" not in workflow_copy and any(
            isinstance(v, dict) and "class_type" in v 
            for v in workflow_copy.values() if isinstance(v, dict)
        )
        
        if is_flat_map:
            # Flat node map: treat whole workflow as node map
            node_map = workflow_copy
        else:
            # Template format: use "prompt" key
            node_map = workflow_copy.get("prompt", {})
            if not node_map:
                return workflow_copy

        for node_id, mapping in workflow.input_mapping.items():
            if node_id in node_map:
                for input_key, value in mapping.items():
                    if value in input_data:
                        # Set on the node's inputs dict directly
                        if isinstance(node_map[node_id].get("inputs"), dict):
                            node_map[node_id]["inputs"][input_key] = input_data[value]
                        # Also set at node level for compatibility
                        node_map[node_id][input_key] = input_data[value]

        # Remove input_mapping from the copy as it's not needed for ComfyUI
        workflow_copy.pop("input_mapping", None)
        
        # Remove any top-level keys that were mapped from input_data (except prompt)
        for input_key in list(input_data.keys()):
            if input_key != "prompt" and input_key in workflow_copy:
                del workflow_copy[input_key]

        return workflow_copy


    def build_workflow(self, workflow_id: str, **params) -> Optional[Dict[str, Any]]:
        """Build a workflow for builtin builders.
        
        Args:
            workflow_id: The workflow identifier (e.g., "wan22_ti2v")
            **params: Parameters to pass to the builder function
            
        Returns:
            Built workflow dict or None if no builder available
        """
        builder = _BUILTIN_BUILDERS.get(workflow_id)
        if builder:
            return builder(**params)
        return None

    def get_workflow_template(self, workflow_id: str) -> Optional[Dict[str, Any]]:
        """Get a workflow template by ID (for legacy template-based workflows).
        
        Returns the workflow_json from the registry template.
        """
        workflow = self.workflows.get(workflow_id)
        if workflow:
            return workflow.workflow_json
        return None


# Global registry instance
_registry: Optional[WorkflowRegistry] = None


def get_workflow_registry() -> WorkflowRegistry:
    """Get the global workflow registry instance"""
    global _registry
    if _registry is None:
        _registry = WorkflowRegistry()
    return _registry


def create_default_image_workflow() -> Dict[str, Any]:
    """
    Create a default image generation workflow template

    Returns:
        Workflow JSON template
    """
    return {
        "name": "Simple Image Generation",
        "description": "A simple workflow for image generation",
        "type": "image",
        "input_mapping": {
            "5": {
                "text": "prompt",
            },
            "6": {
                "text": "negative_prompt",
            },
            "7": {
                "width": "width",
                "height": "height",
                "batch_size": "batch_size",
            },
            "1": {
                "seed": "seed",
                "steps": "steps",
                "cfg": "cfg",
                "sampler_name": "sampler_name",
                "scheduler": "scheduler",
            },
        },
        "prompt": {
            "3": {
                "class_type": "CheckpointLoaderSimple",
                "inputs": {
                    "ckpt_name": "v1-5-pruned-emaonly.safetensors",
                },
            },
            "4": {
                "class_type": "CLIPTextEncode",
                "inputs": {
                    "text": "",
                    "clip": ["3", 1],
                },
            },
            "5": {
                "class_type": "CLIPTextEncode",
                "inputs": {
                    "text": "low quality, blurry",
                    "clip": ["3", 1],
                },
            },
            "6": {
                "class_type": "EmptyLatentImage",
                "inputs": {
                    "width": 512,
                    "height": 512,
                    "batch_size": 1,
                },
            },
            "8": {
                "class_type": "KSampler",
                "inputs": {
                    "seed": 0,
                    "steps": 20,
                    "cfg": 8,
                    "sampler_name": "euler",
                    "scheduler": "normal",
                    "denoise": 1,
                    "model": ["3", 0],
                    "positive": ["4", 0],
                    "negative": ["5", 0],
                    "latent_image": ["6", 0],
                },
            },
            "9": {
                "class_type": "VAEDecode",
                "inputs": {
                    "samples": ["8", 0],
                    "vae": ["3", 2],
                },
            },
            "10": {
                "class_type": "SaveImage",
                "inputs": {
                    "images": ["9", 0],
                    "filename_prefix": "ComfyUI",
                },
            },
        },
    }


# Initialize with default workflow
def initialize_workflow_registry() -> None:
    """Initialize the workflow registry with default workflows"""
    registry = get_workflow_registry()
    default_workflow = create_default_image_workflow()

    # Only add if not already present
    if "default_image" not in registry.workflows:
        registry.create_workflow(
            name="Default Image Generation",
            description="Default workflow for image generation",
            workflow_type="image",
            workflow_json=default_workflow,
        )
