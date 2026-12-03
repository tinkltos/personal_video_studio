#!/usr/bin/env python3
"""
Fixed API Functional Test Suite - Tests all CRUD operations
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
        
    async def setup_test_project(self):
        """Create a test project that won't be deleted"""
        print("\n=== Setting up test project ===")
        response = await self.client.post(
            "/projects",
            json={
                "name": "QA Test Project Fixed",
                "description": "Test project for fixed API audit",
                "resolution": "1920x1080",
                "format": "mp4"
            }
        )
        if response.status_code == 201:
            project = response.json()
            self.test_project_id = project["id"]
            print(f"✓ Created test project ID={project['id']}")
            return True
        else:
            print(f"✗ Failed to create test project: {response.status_code}")
            return False
    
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
            response = await self.client.get("/projects/1")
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
                "/projects/1",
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
        
        # Test 404 for non-existent project
        print("\n5. Get Non-existent Project (404)...")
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
        """Test Character CRUD operations (CRITICAL - previously 500 error)"""
        print("\n=== CHARACTERS CRUD TESTS ===")
        
        if not self.test_project_id:
            print("\nNo test project found, creating one...")
            await self.setup_test_project()
        
        print(f"\nUsing test project ID: {self.test_project_id}")
        
        # Create character with JSON fields (THIS IS THE CRITICAL TEST)
        print("\n1. Create Character with JSON fields...")
        try:
            data = {
                "name": "Test Character QA FIXED",
                "description": "A test character for QA - JSON fields fixed",
                "appearance": json.dumps({"eye_color": "blue", "hair_color": "brown", "height": "tall"}),
                "visual_style": json.dumps({"art_style": "anime", "quality": "high", "lighting": "cinematic"})
            }
            response = await self.client.post(
                f"/projects/{self.test_project_id}/characters",
                data=data
            )
            if response.status_code == 201:
                character = response.json()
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
        print("\n3. Get Character by ID...")
        try:
            response = await self.client.get(f"/projects/{self.test_project_id}/characters/1")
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
        """Test Scene CRUD operations (CRITICAL - previously 500 error)"""
        print("\n=== SCENES CRUD TESTS ===")
        
        if not self.test_project_id:
            print("\nNo test project found")
            return
        
        print(f"Using test project ID: {self.test_project_id}")
        
        # Create scene (THIS IS THE CRITICAL TEST)
        print("\n1. Create Scene...")
        try:
            response = await self.client.post(
                f"/projects/{self.test_project_id}/scenes",
                json={
                    "name": "Test Scene FIXED",
                    "description": "A test scene description - FIXED",
                    "action": "Character walks into room",
                    "camera_direction": "Wide shot",
                    "duration": 5.0,
                    "characters": [1]  # Use existing character ID
                }
            )
            if response.status_code == 201:
                scene = response.json()
                print(f"   ✓ PASS: Created scene ID={scene['id']}")
                print(f"   Characters: {scene.get('characters')}")
                self.results.append(TestResult("Scenes/Create", True, f"ID={scene['id']}"))
            else:
                print(f"   ✗ FAIL: Status {response.status_code}")
                print(f"   Response: {response.text}")
                self.results.append(TestResult("Scenes/Create", False, f"Status {response.status_code}"))
        except Exception as e:
            print(f"   ✗ FAIL: Exception {e}")
            import traceback
            traceback.print_exc()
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
        
        # Update scene
        print("\n3. Update Scene...")
        try:
            response = await self.client.put(
                "/scenes/1",
                json={
                    "name": "Test Scene Updated",
                    "description": "Updated scene description",
                    "action": "Character exits room",
                    "camera_direction": "Medium shot",
                    "duration": 3.0,
                    "characters": []
                }
            )
            if response.status_code == 200:
                scene = response.json()
                print(f"   ✓ PASS: Updated scene, new name='{scene['name']}'")
                self.results.append(TestResult("Scenes/Update", True, f"Name={scene['name']}"))
            else:
                print(f"   ✗ FAIL: Status {response.status_code}")
                print(f"   Response: {response.text}")
                self.results.append(TestResult("Scenes/Update", False, f"Status {response.status_code}"))
        except Exception as e:
            print(f"   ✗ FAIL: Exception {e}")
            self.results.append(TestResult("Scenes/Update", False, str(e)))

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
        
        # Test ComfyUI stats
        print("\n2. Get ComfyUI Stats...")
        try:
            response = await self.client.get("/comfyui/stats")
            if response.status_code == 200:
                stats = response.json()
                print(f"   ✓ PASS: Retrieved ComfyUI stats")
                self.results.append(TestResult("ComfyUI/Stats", True))
            else:
                print(f"   ✗ FAIL: Status {response.status_code}, Response: {response.text}")
                self.results.append(TestResult("ComfyUI/Stats", False, f"Status {response.status_code}"))
        except Exception as e:
            print(f"   ✗ FAIL: Exception {e}")
            self.results.append(TestResult("ComfyUI/Stats", False, str(e)))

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
                print(f"   Status: {response.status_code}")
                if response.status_code in [201, 400]:
                    print(f"   ✓ PASS: Handled invalid JSON gracefully")
                    self.results.append(TestResult("Error/InvalidJSON", True, f"Status {response.status_code}"))
                else:
                    print(f"   ✗ FAIL: Unexpected status {response.status_code}")
                    self.results.append(TestResult("Error/InvalidJSON", False, f"Status {response.status_code}"))
            except Exception as e:
                print(f"   ✗ FAIL: Exception {e}")
                self.results.append(TestResult("Error/InvalidJSON", False, str(e)))

    async def run_all_tests(self):
        """Run all tests"""
        print("=" * 70)
        print("COMPREHENSIVE API FUNCTIONAL TEST SUITE - FIXED VERSION")
        print(f"Started: {datetime.now().isoformat()}")
        print("=" * 70)
        
        # Setup
        await self.setup_test_project()
        
        # Run tests
        await self.test_projects_crud()
        await self.test_characters_crud()
        await self.test_scenes_crud()
        await self.test_comfyui_status()
        await self.test_error_handling()
        
        # Print summary
        print("\n" + "=" * 70)
        print("TEST SUMMARY")
        print("=" * 70)
        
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
