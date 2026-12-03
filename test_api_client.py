#!/usr/bin/env python3
"""
Test frontend API client connectivity
"""
import asyncio
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from local_ai_video_studio.api.client import api


async def test_api():
    """Test API client methods"""
    print("=" * 60)
    print("Testing Frontend API Client")
    print("=" * 60)

    # Test 1: Health check
    print("\n1. Testing health check...")
    try:
        result = await api.root()
        print(f"✅ Health check: {result}")
    except Exception as e:
        print(f"❌ Health check failed: {e}")
        import traceback
        traceback.print_exc()

    # Test 2: Get projects
    print("\n2. Testing get_projects...")
    try:
        result = await api.get_projects()
        print(f"✅ Get projects: {len(result) if isinstance(result, list) else 'Success'}")
    except Exception as e:
        print(f"❌ Get projects failed: {e}")
        import traceback
        traceback.print_exc()

    # Test 3: Get characters
    print("\n3. Testing get_characters...")
    try:
        result = await api.get_characters()
        print(f"✅ Get characters: {len(result) if isinstance(result, list) else 'Success'}")
    except Exception as e:
        print(f"❌ Get characters failed: {e}")
        import traceback
        traceback.print_exc()

    # Test 4: Get workflows
    print("\n4. Testing get_workflows...")
    try:
        result = await api.get_workflows()
        print(f"✅ Get workflows: {len(result) if isinstance(result, list) else 'Success'}")
    except Exception as e:
        print(f"❌ Get workflows failed: {e}")
        import traceback
        traceback.print_exc()

    # Test 5: Create project
    print("\n5. Testing create_project...")
    try:
        result = await api.create_project(
            name="QA Test Project",
            description="Automated QA test project"
        )
        print(f"✅ Create project: {result}")
    except Exception as e:
        print(f"❌ Create project failed: {e}")
        import traceback
        traceback.print_exc()

    # Test 6: Get characters
    print("\n6. Testing get_characters again...")
    try:
        result = await api.get_characters()
        print(f"✅ Get characters: {len(result) if isinstance(result, list) else 'Success'}")
    except Exception as e:
        print(f"❌ Get characters failed: {e}")
        import traceback
        traceback.print_exc()

    print("\n" + "=" * 60)
    print("API Client Test Complete")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(test_api())
