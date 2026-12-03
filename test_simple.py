import asyncio
from pathlib import Path
from local_ai_video_studio.database import init_db, get_db, Project

async def test_db(db_path):
    # Initialize database
    await init_db(db_path)

    # Test 1: Create a project
    async with get_db(db_path) as db:
        project = Project(
            name="Test Project",
            description="A test project",
            resolution="1920x1080",
            format="mp4"
        )
        db.add(project)
        await db.commit()
        await db.refresh(project)
        print(f"Test 1 - Created project with ID: {project.id}")

    # Test 2: Try to create another project
    async with get_db(db_path) as db:
        project2 = Project(
            name="Test Project 2",
            description="A second test project",
            resolution="1920x1080",
            format="mp4"
        )
        db.add(project2)
        await db.commit()
        await db.refresh(project2)
        print(f"Test 2 - Created project with ID: {project2.id}")

db_path = "venv/test_temp_simple.db"
try:
    asyncio.run(test_db(db_path))
finally:
    if Path(db_path).exists():
        Path(db_path).unlink()
