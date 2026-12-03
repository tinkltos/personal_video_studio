#!/usr/bin/env python3
"""
Test script to verify workflow loading and ComfyUI connection
"""

import sys
import os

# Add the src directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from local_ai_video_studio.workflows import get_workflow_registry
from local_ai_video_studio.comfyui_adapter import ComfyUIAdapter

def test_workflow_loading():
    """Test workflow loading"""
    print("=" * 60)
    print("Testing Workflow Loading")
    print("=" * 60)
    
    registry = get_workflow_registry()
    
    print(f"\nLoaded workflows: {list(registry.workflows.keys())}")
    
    for workflow_id, workflow in registry.workflows.items():
        print(f"\n--- Workflow: {workflow_id} ---")
        print(f"Name: {workflow.name}")
        print(f"Type: {workflow.workflow_type}")
        print(f"Description: {workflow.description}")
    
    return registry

def test_comfyui_connection():
    """Test ComfyUI connection"""
    print("\n" + "=" * 60)
    print("Testing ComfyUI Connection")
    print("=" * 60)
    
    try:
        adapter = ComfyUIAdapter()
        result = await adapter.check_connection()
        
        print(f"\nConnected: {result['connected']}")
        if result['connected']:
            print(f"Server info: {result['server_info']}")
        else:
            print(f"Error: {result['error']}")
    except Exception as e:
        print(f"\nError: {e}")
    
    await adapter.close()

if __name__ == "__main__":
    import asyncio
    
    print("Starting workflow and ComfyUI tests...")
    
    # Test workflow loading
    registry = test_workflow_loading()
    
    # Test ComfyUI connection
    asyncio.run(test_comfyui_connection())
