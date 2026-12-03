# Local AI Video Studio

> **⚠️ This README has been moved to [docs/README.md](docs/README.md)**

---

## Quick Links

- **[📖 Full Documentation](docs/README.md)** — Project overview and setup
- **[🏗️ Architecture](docs/ARCHITECTURE.md)** — System architecture
- **[📊 Implementation Status](docs/IMPLEMENTATION_STATUS.md)** — Current status
- **[🎬 First Video Readiness](docs/FIRST_VIDEO_READINESS.md)** — First video audit

---

## Project Status

**Status:** `BLOCKED` — Requires ComfyUI models installation

### Current State

| Component | Status | Notes |
|-----------|--------|-------|
| Backend | ✅ 100% | All API endpoints working |
| Frontend | ✅ 100% | All pages and components working |
| Database | ✅ 100% | SQLite with 15 projects, 11 characters, 9 scenes |
| ComfyUI Integration | ⚠️ 80% | Server online, no models installed |
| Documentation | ✅ 100% | Centralized in `docs/` |

---

## Quick Start

### Prerequisites

- Python 3.11+
- Node.js 18+
- FFmpeg
- ComfyUI server (192.168.0.108:8188)

### Installation

See [docs/README.md](docs/README.md) for detailed setup instructions.

### Running the Application

```bash
# Terminal 1 — Frontend
cd frontend
npm run dev

# Terminal 2 — Backend
cd src/local_ai_video_studio
uvicorn app:app --reload --host 0.0.0.0 --port 8000

# Terminal 3 — ComfyUI Server
# On remote server 192.168.0.108
python main.py --listen 192.168.0.108 --port 8188
```

---

## Features

### Stage A: Planning & Scripting
- ✅ Project management
- ✅ Scene planning
- ✅ Script management

### Stage B: Character Design
- ✅ Character creation
- ✅ Reference image upload
- ✅ Visual style definition

### Stage C: Scene Setup
- ✅ Scene creation
- ✅ Storyboard management
- ✅ Character assignment

### Stage D: Asset Generation
- ⚠️ Image generation (requires ComfyUI models)
- ⚠️ Video generation (requires ComfyUI models)

### Stage E: Video Production
- ⚠️ Video generation (requires ComfyUI models)
- ✅ Reference video management

### Stage F: Post-Processing
- ✅ Thumbnail generation
- ✅ Video processing (FFmpeg)
- ✅ Frame extraction

### Stage G: Review & Export
- ✅ Media gallery
- ✅ Generation queue
- ✅ Export functionality

---

## Project Structure

```
local-ai-video-studio/
├── frontend/                 # React frontend
│   ├── src/
│   │   ├── pages/           # Application pages
│   │   ├── components/      # Reusable components
│   │   ├── api/             # API client
│   │   └── store/           # Redux Toolkit
│   └── package.json
│
├── src/
│   └── local_ai_video_studio/  # Backend (FastAPI)
│       ├── api/              # API endpoints
│       ├── workflows/        # ComfyUI workflows
│       ├── database.py       # Database models
│       ├── comfyui_adapter.py  # ComfyUI integration
│       └── media_processor.py  # Media processing
│
├── media/                    # Media storage (gitignored)
├── docs/                     # Documentation
└── local_ai_video_studio.db  # SQLite database
```

---

## API Documentation

### Base URL
- Development: `http://localhost:8000/api`
- Production: `http://your-server.com/api`

### Endpoints

#### Projects
- `POST /api/projects` — Create project
- `GET /api/projects` — List projects
- `GET /api/projects/{id}` — Get project
- `PUT /api/projects/{id}` — Update project
- `DELETE /api/projects/{id}` — Delete project

#### Characters
- `POST /api/characters` — Create character
- `GET /api/characters` — List characters
- `GET /api/characters/{id}` — Get character
- `PUT /api/characters/{id}` — Update character
- `DELETE /api/characters/{id}` — Delete character

#### Scenes
- `POST /api/scenes` — Create scene
- `GET /api/scenes` — List scenes
- `GET /api/scenes/{id}` — Get scene
- `PUT /api/scenes/{id}` — Update scene
- `DELETE /api/scenes/{id}` — Delete scene

#### Generation
- `POST /api/generation/jobs` — Create generation job
- `GET /api/generation/jobs` — List jobs
- `GET /api/generation/jobs/{id}` — Get job

#### Media
- `GET /api/media/gallery` — List media
- `GET /api/media/gallery/{id}` — Get media

#### ComfyUI
- `GET /api/comfyui/health` — Health check
- `GET /api/comfyui/system_stats` — System stats
- `POST /api/comfyui/prompt` — Submit prompt

**Full API docs:** `http://localhost:8000/docs`

---

## Configuration

### Environment Variables

See [.env.example](.env.example) for all configuration options.

```bash
# Backend
BACKEND_PORT=8000
DATABASE_URL=sqlite:///./local_ai_video_studio.db

# ComfyUI
COMFYUI_BASE_URL=http://192.168.0.108:8188
COMFYUI_TIMEOUT=60
COMFYUI_RETRIES=3
```

---

## Troubleshooting

### Backend won't start
```bash
# Check port
lsof -i :8000

# Check logs
tail -n 50 logs/backend.log
```

### ComfyUI connection fails
```bash
# Test connection
curl http://192.168.0.108:8188/system_stats
```

### Frontend can't connect to backend
```bash
# Check backend is running
curl http://localhost:8000/api/health
```

---

## Recent Updates

### December 3, 2026

- ✅ Fixed MUI theme errors (`borderRadius` and `elevation`)
- ✅ Resolved API client integration issues in `ProjectContext`
- ✅ Improved sidebar navigation with grouped categories
- ✅ Enhanced global header with project context and ComfyUI status
- ✅ Fixed `useLocalStorage` hook call in `ProjectContext`
- ✅ All console errors resolved, application running smoothly

### Running Tests

```bash
# Backend tests
pytest src/local_ai_video_studio/tests/

# Frontend tests
cd frontend
npm test
```

### Code Style

```bash
# Backend
black src/local_ai_video_studio
isort src/local_ai_video_studio

# Frontend
cd frontend
npm run lint
```

---

## Contributing

See [docs/README.md](docs/README.md) for contribution guidelines.

---

## License

See [docs/README.md](docs/README.md) for license information.

---

## Contact

See [docs/README.md](docs/README.md) for contact information.

---

**Last Updated:** December 3, 2026  
**Version:** 1.0
