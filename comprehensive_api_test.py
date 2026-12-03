#!/usr/bin/env python3
"""
Comprehensive API Functional Test Suite
Tests all CRUD operations and documents results
"""
import asyncio
import httpx
import json
import sys
from datetime import datetime

BASE_URL = "http://localhost:8000/api"

class TestResult:
    def __init__(self, name, passed, details="", error=None):
        self.name = name
        self.passed = passed
        self.details = details
        self.error = error

class APITester:
    def __init__(self):
        self.client = httpx.AsyncClient(base_url=BASE_URL, timeout=30.0)
        self.results = []
        self.test_project_id = None
        self.test_character_id = None
        self.test_scene_id = None
        self.test_video_id = None
        
    async def test_projects_crud(self):
        """Test Project CRUD operations"""
        print("\n=== PROJECTS CRUD TESTS ===")
        
        # Create project
        print("\n1. Create Project...")
        try:
            response = await self.client.post(
                "/projects",
                json={
                    "name": "QA Test Project",
                    "description": "Test project for QA audit",
                    "resolution": "1920x1080",
                    "format": "mp4"
                }
            )
            if response.status_code == 201:
                project = response.json()
                self.test_project_id = project["id"]
                print(f"   ✓ PASS: Created project ID={project['id']}")
                self.results.append(TestResult("Projects/Create", True, f"ID={project['id']}"))
            else:
                print(f"   ✗ FAIL: Status {response.status_code}, Body: {response.text}")
                self.results.append(TestResult("Projects/Create", False, f"Status {response.status_code}"))
        except Exception as e:
            print(f"   ✗ FAIL: Exception {e}")
            self.results.append(TestResult("Projects/Create", False, str(e)))
        
        # List projects
        print("\n2. List Projects...")
        try:
            response = await self.client.get("/projects")
            if response.status_code == 200:
                projects = response.json()
                print(f"   ✓ PASS: Retrieved {len(projects)} projects")
                self.results.append(TestResult("Projects/List", True, f"Count={len(projects)}"))
            else:
                print(f"   ✗ FAIL: Status {response.status_code}")
                self.results.append(TestResult("Projects/List", False, f"Status {response.status_code}"))
        except Exception as e:
            print(f"   ✗ FAIL: Exception {e}")
            self.results.append(TestResult("Projects/List", False, str(e)))
        
        # Get specific project
        print("\n3. Get Project by ID...")
        try:
            response = await self.client.get(f"/projects/{self.test_project_id}")
            if response.status_code == 200:
                project = response.json()
                print(f"   ✓ PASS: Retrieved project '{project['name']}'")
                self.results.append(TestResult("Projects/Get", True, f"Name={project['name']}"))
            else:
                print(f"   ✗ FAIL: Status {response.status_code}")
                self.results.append(TestResult("Projects/Get", False, f"Status {response.status_code}"))
        except Exception as e:
            print(f"   ✗ FAIL: Exception {e}")
            self.results.append(TestResult("Projects/Get", False, str(e)))
        
        # Update project
        print("\n4. Update Project...")
        try:
            response = await self.client.put(
                f"/projects/{self.test_project_id}",
                json={
                    "name": "QA Test Project Updated",
                    "description": "Updated description",
                    "resolution": "3840x2160",
                    "format": "mp4"
                }
            )
            if response.status_code == 200:
                project = response.json()
                print(f"   ✓ PASS: Updated project, new name='{project['name']}'")
                self.results.append(TestResult("Projects/Update", True, f"New name={project['name']}"))
            else:
                print(f"   ✗ FAIL: Status {response.status_code}")
                self.results.append(TestResult("Projects/Update", False, f"Status {response.status_code}"))
        except Exception as e:
            print(f"   ✗ FAIL: Exception {e}")
            self.results.append(TestResult("Projects/Update", False, str(e)))
        
        # Delete project
        print("\n5. Delete Project...")
        try:
            response = await self.client.delete(f"/projects/{self.test_project_id}")
            if response.status_code == 200:
                print(f"   ✓ PASS: Project deleted")
                self.results.append(TestResult("Projects/Delete", True))
            else:
                print(f"   ✗ FAIL: Status {response.status_code}")
                self.results.append(TestResult("Projects/Delete", False, f"Status {response.status_code}"))
        except Exception as e:
            print(f"   ✗ FAIL: Exception {e}")
            self.results.append(TestResult("Projects/Delete", False, str(e)))
        
        # Test 404 for non-existent project
        print("\n6. Get Non-existent Project (404)...")
        try:
            response = await self.client.get("/projects/99999")
            if response.status_code == 404:
                print(f"   ✓ PASS: Correctly returned 404")
                self.results.append(TestResult("Projects/Get404", True))
            else:
                print(f"   ✗ FAIL: Expected 404, got {response.status_code}")
                self.results.append(TestResult("Projects/Get404", False, f"Expected 404, got {response.status_code}"))
        except Exception as e:
            print(f"   ✗ FAIL: Exception {e}")
            self.results.append(TestResult("Projects/Get404", False, str(e)))

    async def test_characters_crud(self):
        """Test Character CRUD operations"""
        print("\n=== CHARACTERS CRUD TESTS ===")
        
        # First create a project if we don't have one
        if not self.test_project_id:
            print("\nNo test project found, creating one...")
            response = await self.client.post(
                "/projects",
                json={"name": "Character Test Project", "description": "For character testing"}
            )
            if response.status_code == 201:
                self.test_project_id = response.json()["id"]
                print(f"Created project ID={self.test_project_id}")
        
        # Create character (THIS IS THE CRITICAL TEST - previously returned 500)
        print("\n1. Create Character with JSON fields...")
        try:
            # Use form data for character creation
            import urllib.parse
            data = {
                "name": "Test Character QA",
                "description": "A test character for QA",
                "appearance": json.dumps({"eye_color": "blue", "hair_color": "brown"}),
                "visual_style": json.dumps({"art_style": "anime", "quality": "high"})
            }
            response = await self.client.post(
                f"/projects/{self.test_project_id}/characters",
                data=data
            )
            if response.status_code == 201:
                character = response.json()
                self.test_character_id = character["id"]
                print(f"   ✓ PASS: Created character ID={character['id']}")
                print(f"   Appearance: {character.get('appearance')}")
                print(f"   Visual Style: {character.get('visual_style')}")
                self.results.append(TestResult("Characters/Create", True, f"ID={character['id']}"))
            else:
                print(f"   ✗ FAIL: Status {response.status_code}")
                print(f"   Response: {response.text}")
                self.results.append(TestResult("Characters/Create", False, f"Status {response.status_code}"))
        except Exception as e:
            print(f"   ✗ FAIL: Exception {e}")
            import traceback
            traceback.print_exc()
            self.results.append(TestResult("Characters/Create", False, str(e)))
        
        # List characters
        print("\n2. List Characters...")
        try:
            response = await self.client.get("/characters")
            if response.status_code == 200:
                characters = response.json()
                print(f"   ✓ PASS: Retrieved {len(characters)} characters")
                self.results.append(TestResult("Characters/List", True, f"Count={len(characters)}"))
            else:
                print(f"   ✗ FAIL: Status {response.status_code}")
                self.results.append(TestResult("Characters/List", False, f"Status {response.status_code}"))
        except Exception as e:
            print(f"   ✗ FAIL: Exception {e}")
            self.results.append(TestResult("Characters/List", False, str(e)))
        
        # Get specific character
        if self.test_character_id:
            print(f"\n3. Get Character by ID ({self.test_character_id})...")
            try:
                response = await self.client.get(f"/projects/{self.test_project_id}/characters/{self.test_character_id}")
                if response.status_code == 200:
                    character = response.json()
                    print(f"   ✓ PASS: Retrieved character '{character['name']}'")
                    self.results.append(TestResult("Characters/Get", True, f"Name={character['name']}"))
                else:
                    print(f"   ✗ FAIL: Status {response.status_code}")
                    self.results.append(TestResult("Characters/Get", False, f"Status {response.status_code}"))
            except Exception as e:
                print(f"   ✗ FAIL: Exception {e}")
                self.results.append(TestResult("Characters/Get", False, str(e)))
        
        # Test 404 for non-existent character
        print("\n4. Get Non-existent Character (404)...")
        try:
            response = await self.client.get(f"/projects/{self.test_project_id}/characters/99999")
            if response.status_code == 404:
                print(f"   ✓ PASS: Correctly returned 404")
                self.results.append(TestResult("Characters/Get404", True))
            else:
                print(f"   ✗ FAIL: Expected 404, got {response.status_code}")
                self.results.append(TestResult("Characters/Get404", False, f"Expected 404, got {response.status_code}"))
        except Exception as e:
            print(f"   ✗ FAIL: Exception {e}")
            self.results.append(TestResult("Characters/Get404", False, str(e)))

    async def test_scenes_crud(self):
        """Test Scene CRUD operations"""
        print("\n=== SCENES CRUD TESTS ===")
        
        if not self.test_project_id:
            print("\nNo test project found")
            return
        
        # Create scene
        print("\n1. Create Scene...")
        try:
            response = await self.client.post(
                f"/projects/{self.test_project_id}/scenes",
                json={
                    "name": "Test Scene",
                    "description": "A test scene description",
                    "action": "Character walks into room",
                    "camera_direction": "Wide shot",
                    "duration": 5.0,
                    "characters": [self.test_character_id] if self.test_character_id else []
                }
            )
            if response.status_code == 201:
                scene = response.json()
                self.test_scene_id = scene["id"]
                print(f"   ✓ PASS: Created scene ID={scene['id']}")
                self.results.append(TestResult("Scenes/Create", True, f"ID={scene['id']}"))
            else:
                print(f"   ✗ FAIL: Status {response.status_code}")
                print(f"   Response: {response.text}")
                self.results.append(TestResult("Scenes/Create", False, f"Status {response.status_code}"))
        except Exception as e:
            print(f"   ✗ FAIL: Exception {e}")
            self.results.append(TestResult("Scenes/Create", False, str(e)))
        
        # List scenes
        print("\n2. List Scenes...")
        try:
            response = await self.client.get(f"/projects/{self.test_project_id}/scenes")
            if response.status_code == 200:
                scenes = response.json()
                print(f"   ✓ PASS: Retrieved {len(scenes)} scenes")
                self.results.append(TestResult("Scenes/List", True, f"Count={len(scenes)}"))
            else:
                print(f"   ✗ FAIL: Status {response.status_code}")
                self.results.append(TestResult("Scenes/List", False, f"Status {response.status_code}"))
        except Exception as e:
            print(f"   ✗ FAIL: Exception {e}")
            self.results.append(TestResult("Scenes/List", False, str(e)))

    async def test_comfyui_status(self):
        """Test ComfyUI connection status"""
        print("\n=== COMFYUI STATUS TEST ===")
        
        print("\n1. Get ComfyUI Status...")
        try:
            response = await self.client.get("/comfyui/status")
            if response.status_code == 200:
                status = response.json()
                print(f"   Connected: {status.get('connected')}")
                if status.get('connected'):
                    server_info = status.get('server_info', {})
                    system = server_info.get('system', {})
                    print(f"   ComfyUI Version: {system.get('comfyui_version')}")
                    print(f"   GPU: {server_info.get('devices', [{}])[0].get('name')}")
                    print(f"   ✓ PASS: ComfyUI connected")
                    self.results.append(TestResult("ComfyUI/Status", True, "Connected"))
                else:
                    error = status.get('error', 'Unknown')
                    print(f"   ✗ FAIL: Not connected - {error}")
                    self.results.append(TestResult("ComfyUI/Status", False, f"Not connected: {error}"))
            else:
                print(f"   ✗ FAIL: Status {response.status_code}")
                self.results.append(TestResult("ComfyUI/Status", False, f"Status {response.status_code}"))
        except Exception as e:
            print(f"   ✗ FAIL: Exception {e}")
            self.results.append(TestResult("ComfyUI/Status", False, str(e)))

    async def test_error_handling(self):
        """Test error handling for various scenarios"""
        print("\n=== ERROR HANDLING TESTS ===")
        
        # Test invalid project creation (missing required field)
        print("\n1. Create Project without name (validation)...")
        try:
            response = await self.client.post(
                "/projects",
                json={"description": "Missing name"}
            )
            if response.status_code in [400, 422]:
                print(f"   ✓ PASS: Correctly rejected invalid request (status {response.status_code})")
                self.results.append(TestResult("Error/InvalidProject", True, f"Status {response.status_code}"))
            else:
                print(f"   ✗ FAIL: Expected 400/422, got {response.status_code}")
                self.results.append(TestResult("Error/InvalidProject", False, f"Expected 400/422, got {response.status_code}"))
        except Exception as e:
            print(f"   ✗ FAIL: Exception {e}")
            self.results.append(TestResult("Error/InvalidProject", False, str(e)))
        
        # Test character creation with invalid JSON
        if self.test_project_id:
            print("\n2. Create Character with invalid JSON...")
            try:
                import urllib.parse
                data = {
                    "name": "Invalid Character",
                    "description": "Test",
                    "appearance": "not valid json {",
                    "visual_style": "{}"
                }
                response = await self.client.post(
                    f"/projects/{self.test_project_id}/characters",
                    data=data
                )
                # Should handle invalid JSON gracefully (either reject or use None)
                print(f"   Status: {response.status_code}")
                if response.status_code in [201, 400]:
                    print(f"   ✓ PASS: Handled invalid JSON")
                    self.results.append(TestResult("Error/InvalidJSON", True, f"Status {response.status_code}"))
                else:
                    print(f"   ✗ FAIL: Unexpected status {response.status_code}")
                    self.results.append(TestResult("Error/InvalidJSON", False, f"Status {response.status_code}"))
            except Exception as e:
                print(f"   ✗ FAIL: Exception {e}")
                self.results.append(TestResult("Error/InvalidJSON", False, str(e)))

    async def run_all_tests(self):
        """Run all tests"""
        print("=" * 60)
        print("COMPREHENSIVE API FUNCTIONAL TEST SUITE")
        print(f"Started: {datetime.now().isoformat()}")
        print("=" * 60)
        
        await self.test_projects_crud()
        await self.test_characters_crud()
        await self.test_scenes_crud()
        await self.test_comfyui_status()
        await self.test_error_handling()
        
        # Print summary
        print("\n" + "=" * 60)
        print("TEST SUMMARY")
        print("=" * 60)
        
        passed = sum(1 for r in self.results if r.passed)
        failed = sum(1 for r in self.results if not r.passed)
        
        for result in self.results:
            status = "✓ PASS" if result.passed else "✗ FAIL"
            print(f"{status}: {result.name}")
            if result.details:
                print(f"       {result.details}")
            if result.error:
                print(f"       Error: {result.error}")
        
        print(f"\nTotal: {len(self.results)} tests")
        print(f"Passed: {passed}")
        print(f"Failed: {failed}")
        
        await self.client.aclose()
        
        return passed, failed

async def main():
    tester = APITester()
    passed, failed = await tester.run_all_tests()
    
    # Exit with error if any tests failed
    sys.exit(0 if failed == 0 else 1)

if __name__ == "__main__":
    asyncio.run(main())
