import asyncio
import sys
from pathlib import Path

# Add the current directory to sys.path to ensure 'src' is reachable
sys.path.append(str(Path.cwd()))

from src.local_ai_video_studio.database import init_db

async def main():
    try:
        await init_db()
        print("✅ Database initialized successfully.")
    except Exception as e:
        print(f"❌ Database initialization failed: {e}")

if __name__ == "__main__":
    asyncio.run(main())
