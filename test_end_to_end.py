#!/usr/bin/env python3
"""
End-to-End Test Script
Tests the complete workflow from API to ComfyUI
"""

import sys
import os
import asyncio
import json

# Add the src directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from local_ai_video_studio.workflows import get_workflow_registry
from local_ai_video_studio.comfyui_adapter import ComfyUIAdapter
from local_ai_video_studio.database import get_db, init_db_if_needed, Workflow

async def test_comfyui_connection():
    """Test ComfyUI connection"""
    print("\n" + "=" * 60)
    print("TEST 1: ComfyUI Connection")
    print("=" * 60)
    
    try:
        adapter = ComfyUIAdapter()
        result = await adapter.check_connection()
        
        print(f"\n✓ Connected: {result['connected']}")
        if result['connected']:
            print(f"✓ Server info: {result['server_info']}")
            return True
        else:
            print(f"✗ Error: {result['error']}")
            return False
    except Exception as e:
        print(f"✗ Error: {e}")
        return False
    finally:
        await adapter.close()

async def test_workflow_loading():
    """Test workflow loading"""
    print("\n" + "=" * 60)
    print("TEST 2: Workflow Loading")
    print("=" * 60)
    
    try:
        registry = get_workflow_registry()
        
        print(f"\n✓ Loaded {len(registry.workflows)} workflows:")
        
        for workflow_id, workflow in registry.workflows.items():
            print(f"\n  - {workflow_id}: {workflow.name}")
            print(f"    Type: {workflow.workflow_type}")
            print(f"    Description: {workflow.description}")
            if workflow.input_mapping:
                print(f"    Input mapping: {workflow.input_mapping}")
        
        return True
    except Exception as e:
        print(f"✗ Error: {e}")
        return False

async def test_workflow_submission():
    """Test workflow submission to ComfyUI"""
    print("\n" + "=" * 60)
    print("TEST 3: Workflow Submission")
    print("=" * 60)
    
    try:
        registry = get_workflow_registry()
        
        # Get the first workflow
        workflow_id = list(registry.workflows.keys())[0]
        workflow = registry.get_workflow(workflow_id)
        
        if not workflow:
            print(f"✗ Workflow {workflow_id} not found")
            return False
        
        print(f"\n✓ Using workflow: {workflow.name}")
        
        # Map inputs
        mapped_workflow = registry.map_inputs(workflow, {
            "prompt": "A beautiful sunset over the ocean",
            "seed": 42,
            "width": 512,
            "height": 512,
        })
        
        print(f"✓ Mapped workflow keys: {list(mapped_workflow.keys())}")
        
        # Submit to ComfyUI
        adapter = ComfyUIAdapter()
        comfyui_result, comfyui_prompt_id = await adapter.submit_workflow(
            mapped_workflow["prompt"],
            {"seed": 42, "width": 512, "height": 512},
        )
        
        print(f"✓ ComfyUI prompt ID: {comfyui_prompt_id}")
        print(f"✓ Response: {json.dumps(comfyui_result, indent=2)[:200]}...")
        
        await adapter.close()
        return True
    except Exception as e:
        print(f"✗ Error: {e}")
        import traceback
        traceback.print_exc()
        return False

async def test_database():
    """Test database initialization"""
    print("\n" + "=" * 60)
    print("TEST 4: Database Initialization")
    print("=" * 60)
    
    try:
        await init_db_if_needed()
        print("✓ Database initialized")
        
        async with get_db() as db:
            # Check workflows table
            result = await db.execute("SELECT COUNT(*) FROM workflows")
            count = result.fetchone()[0]
            print(f"✓ Workflows in database: {count}")
        
        return True
    except Exception as e:
        print(f"✗ Error: {e}")
        import traceback
        traceback.print_exc()
        return False

async def main():
    """Run all tests"""
    print("\n" + "=" * 60)
    print("LOCAL AI VIDEO STUDIO - END-TO-END TEST")
    print("=" * 60)
    
    tests = [
        ("Database Initialization", test_database),
        ("ComfyUI Connection", test_comfyui_connection),
        ("Workflow Loading", test_workflow_loading),
        ("Workflow Submission", test_workflow_submission),
    ]
    
    results = []
    
    for test_name, test_func in tests:
        try:
            result = await test_func()
            results.append((test_name, result))
        except Exception as e:
            print(f"\n✗ Test failed with exception: {e}")
            import traceback
            traceback.print_exc()
            results.append((test_name, False))
    
    # Print summary
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✓ PASSED" if result else "✗ FAILED"
        print(f"{status}: {test_name}")
    
    print(f"\nTotal: {passed}/{total} tests passed")
    
    return passed == total

if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
