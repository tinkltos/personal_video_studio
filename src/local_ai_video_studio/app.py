"""
FastAPI application for Local AI Video Studio
"""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from local_ai_video_studio.api.routes import router, frontend_router
from local_ai_video_studio.config import get_settings
from local_ai_video_studio.database import init_db
from local_ai_video_studio.generation_worker import GenerationWorker
from local_ai_video_studio.utils import ensure_directories, validate_ffmpeg


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    # Startup
    settings = get_settings()

    # Initialize database (additive: CREATE TABLE IF NOT EXISTS only)
    await init_db()

    # Ensure directories exist
    ensure_directories()

    # Validate FFmpeg
    is_valid, error_msg = validate_ffmpeg()
    if not is_valid:
        print(f"⚠️  FFmpeg validation warning: {error_msg}")
    else:
        print("✅ FFmpeg validation passed")

    # Start the generation worker so submitted jobs actually complete.
    worker = GenerationWorker()
    app.state.generation_worker = worker
    await worker.start()

    print(f"🚀 {settings.APP_NAME} starting on {settings.HOST}:{settings.BACKEND_PORT}")

    yield

    # Shutdown
    await worker.stop()
    print("Shutting down...")


# Create FastAPI app
app = FastAPI(
    title="Local AI Video Studio",
    description="Local-first AI Video Studio connecting Mac to ComfyUI GPU server",
    version="0.1.0",
    lifespan=lifespan,
)

# Configure CORS
settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(router)
app.include_router(frontend_router)

# Mount static files
media_root = get_settings().media_root
if media_root.exists():
    app.mount("/media", StaticFiles(directory=str(media_root)), name="media")

uploads_root = get_settings().upload_dir
if uploads_root.exists():
    app.mount("/uploads", StaticFiles(directory=str(uploads_root)), name="uploads")


async def main():
    """Run the application"""
    settings = get_settings()

    import uvicorn

    uvicorn.run(
        "local_ai_video_studio.app:app",
        host=settings.HOST,
        port=settings.BACKEND_PORT,
        reload=settings.DEBUG,
        log_level=settings.LOG_LEVEL.lower(),
    )


if __name__ == "__main__":
    import asyncio

    asyncio.run(main())
