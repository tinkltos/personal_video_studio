# Local AI Video Studio

Локальная студия для генерации видео: Mac (UI + backend) подключается к
ComfyUI на GPU-сервере по сети. Проекты, персонажи, сцены и сториборд живут в
SQLite; рендер выполняет Wan 2.2 TI2V-5B на удалённом ComfyUI.

> **📚 Полная документация — в [docs/](docs/README.md)**

---

## Быстрый старт

### Требования

| Что | Версия | Как проверить |
|-----|--------|---------------|
| Python | 3.14+ | `python3 --version` |
| Node.js | 18+ | `node --version` |
| FFmpeg | любая свежая | `ffmpeg -version` |
| ComfyUI | запущен и доступен по сети | `curl http://<host>:8188/system_stats` |

Зависимости Python ставятся один раз:

```bash
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
```

`requirements.txt` не входит в репозиторий — сформируйте его из `pyproject.toml`:

```bash
sed -n '/^dependencies = \[/,/^\]/p' pyproject.toml \
  | grep -o '"[a-zA-Z0-9_.-]*>=[^"]*"' | tr -d '"' > requirements.txt
```

В этом рабочем дереве `venv/` и `frontend/node_modules` уже настроены. При
чистном клонировании `start.sh` сам вызовет `npm install` для frontend.

### Запуск одной командой

```bash
./start.sh
```

Откройте **http://localhost:5173**. Всё: backend и frontend поднимаются в фоне,
пишут логи в `logs/`, и переживают закрытие терминала.

```
==> starting Local AI Video Studio
  starting backend :8000
  backend ready -> http://localhost:8000/api/comfyui/status
  starting frontend :5173
  frontend ready -> http://localhost:5173/

  Ready.
    UI       http://localhost:5173
    API docs http://localhost:8000/docs
```

### Остальные команды

| Команда | Что делает |
|---------|------------|
| `./start.sh` | запустить backend + frontend |
| `./start.sh --status` | показать, что живо (по реальным портам) |
| `./start.sh --stop` | остановить оба |
| `./start.sh --restart` | стоп, затем старт |
| `./start.sh --backend` | только backend |
| `./start.sh --frontend` | только frontend |

Порты можно переназначить без правки скрипта:

```bash
BACKEND_PORT=8001 FRONTEND_PORT=5174 ./start.sh
```

---

## Первая генерация

1. **Projects** → `+ New Project`.
2. **Characters** → `+ New Character`, загрузите 1–3 фото персонажа
   (`Choose images`) → `Create`.
   > Референсы автоматически проходят pad-to-fit: портрет 1166×1349
   > вписывается в 832×480 **без обрезки**. Раньше применялся center-crop,
   > который оставлял от персонажа ~50% высоты — это и было источником
   > артефактов идентичности.
3. **Storyboard** → `+ New Scene`, опишите сцену, выберите персонажа → `Create`.
4. **Configuration** → выберите проект, сцену и персонажа. Проверьте
   **832×480 / 49 кадров** → `Submit Generation`.
5. **Queue** — следите за статусом (`running` → `completed`).
6. **Media Gallery** — готовое видео с превью и кнопкой Download.

### Почему именно 832×480

Измерено на живом сервере (ComfyUI 0.46.0, `wan2.2_ti2v_5B_fp16`, RTX 5070
12GB) при фиксированных промпт/seed/длина/steps — доля чистых кадров:

| Разрешение | Seeds 0 / 7 / 42 | Чистых |
|------------|------------------|--------|
| 256×256    | шум / шум / шум  | 0/3 |
| 512×288    | шум / шум / шум  | 0/3 |
| 576×320    | шум / чисто / шум | 2/3 |
| **832×480** | **чисто / чисто / чисто** | **3/3** |

Поэтому пресеты ниже 480p убраны из кода, а дефолт установлен в 832×480 и в
backend, и во frontend — чтобы форма не предлагала то, что backend не одобряет.
Доступные пресеты: `832x480`, `960x544`, `1280x704`.

---

## Диагностика ComfyUI

Если нужно проверить пайплайн вручную, минуя UI:

```bash
PYTHONPATH=$PWD/src venv/bin/python wan22_probe.py smoke          # t2v, 5 кадров
PYTHONPATH=$PWD/src venv/bin/python wan22_probe.py ref            # с референсом
PYTHONPATH=$PWD/src venv/bin/python wan22_probe.py ref --length 81 --steps 20
```

Скрипт строит workflow **тем же** билдером, что и приложение, поэтому не может
разойтись с реальной отправкой. Результат последнего прогона: `status success`,
ноль Wan 2.1-нод, VRAM-пик ~12.4GB.

Коды возврата: `0` success, `2` невалидная длина/нет референса, `3` ComfyUI
отклонил submit, `4` prompt не завершился за отведённое время.

---

## Тесты

```bash
# Backend (55 тестов)
PYTHONPATH=$PWD/src venv/bin/python -m pytest tests/ -q

# Frontend (45 тестов)
cd frontend && npx --no-install vitest run

# Типы и сборка
cd frontend && npx --no-install tsc --noEmit && npm run build
```

Актуальный статус: **55 passed** (pytest), **45 passed** (vitest), `tsc --noEmit`
чист, `vite build` успешен.

---

## API

Base URL: `http://localhost:8000/api`. Интерактивные документы —
**http://localhost:8000/docs**.

| Группа | Эндпоинты |
|--------|-----------|
| Projects | `GET/POST /projects` · `GET/PUT/DELETE /projects/{id}` · `GET/POST /projects/{id}/scenes` · `GET/POST /projects/{id}/characters` · `GET/POST /projects/{id}/generation-jobs` · `GET/POST /projects/{id}/reference-photos` · `GET/POST /projects/{id}/reference-videos` |
| Characters | `GET /characters` · `GET/PUT/DELETE /characters/{id}` · `GET/POST /characters/{id}/references` · `DELETE /characters/{id}/references/{ref_id}` |
| Scenes | `GET/PUT/DELETE /scenes/{id}` |
| Generation | `GET /generation-jobs/{id}` · `GET /generation-jobs/{id}/cancel` |
| Media | `GET /media` · `GET/DELETE /media/{id}` · `GET /media/{id}/download` |
| ComfyUI | `GET /comfyui/status` · `POST /comfyui/generate` · `GET /comfyui/object_info` · `GET /comfyui/result/{job_id}` · `GET /comfyui/stats` |
| Workflows | `GET /workflows` · `GET /workflows/{id}` |
| Reference videos | `DELETE /reference-videos/{id}` |

> Сцен и персонажей как глобальных коллекций `GET /scenes` / `GET /characters`
> **не существует** — они всегда scoped по проекту. Frontend-клиент агрегирует
> их по всем проектам, когда проект не выбран.

---

## Конфигурация

Файл `.env` в корне репозитория. **Не пересоздавайте и не коммитьте его** —
он уже настроен под ваш ComfyUI. Пример контракта: [.env.example](.env.example).

| Переменная | По умолчанию | Смысл |
|------------|--------------|-------|
| `COMFYUI_BASE_URL` | `http://localhost:8188` | адрес GPU-сервера |
| `COMFYUI_TIMEOUT` | `300` | таймаут запроса к ComfyUI |
| `DATABASE_URL` | `sqlite+aiosqlite:///./local_ai_video_studio.db` | БД |
| `BACKEND_PORT` | `8000` | порт backend |
| `MEDIA_ROOT` | `./media` | хранилище медиа |
| `FRONTEND_URL` | `http://localhost:5173` | CORS origin |
| `FFMPEG_PATH` / `FFPROBE_PATH` | `ffmpeg` / `ffprobe` | пути к ffmpeg |

Проверить связь с ComfyUI:

```bash
curl http://192.168.0.108:8188/system_stats
```

---

## Troubleshooting

**Порт занят**
```bash
./start.sh --status          # кто держит 8000 / 5173
lsof -nP -iTCP:8000 -sTCP:LISTEN
./start.sh --restart
```

**Backend не встаёт**
```bash
tail -n 50 logs/backend.log
```
Частая причина — отключённый ComfyUI; проверяйте
`curl http://<host>:8188/system_stats`.

**Frontend не встаёт / `npm error ENOENT package.json`**
`npm run dev` обязан запускаться из `frontend/`. `start.sh` делает это сам — не
запускайте npm из корня репозитория.

**«Failed to load generation queue»**
Страница Queue берёт задания через `/projects/{id}/generation-jobs`.
Убедитесь, что backend отвечает: `curl localhost:8000/api/projects`.

**Генерация завершается, но видео нет в галерее**
Проверьте `logs/backend.log` на предмет ошибок скачивания результата с ComfyUI.
Отправленный payload всегда сохраняется в `logs/wan22_payload_<prompt_id>.json` —
это первый артефакт, который стоит посмотреть.

---

## Структура

```
local-ai-video-studio/
├── start.sh                 # запуск всего одной командой
├── wan22_probe.py           # диагностика ComfyUI-пайплайна
├── pyproject.toml
├── frontend/                # React + Vite + MUI
│   ├── src/pages/           # страницы приложения
│   ├── src/components/      # UI-компоненты
│   └── src/api/             # API-клиент
├── src/local_ai_video_studio/
│   ├── app.py               # точка входа FastAPI
│   ├── api/routes.py        # эндпоинты
│   ├── workflows/           # билдеры ComfyUI-workflow
│   ├── comfyui_adapter.py   # интеграция с ComfyUI
│   ├── media_processor.py   # pad-to-fit, превью, ffmpeg
│   └── generation_worker.py # фоновый воркер генерации
├── tests/                   # pytest (55)
├── media/                   # медиа пользователя (gitignored)
├── logs/                    # логи + payload'ы сабмитов (gitignored)
└── local_ai_video_studio.db # SQLite (gitignored, НЕ пересоздавать)
```

---

**Последнее обновление:** December 4, 2026
**Версия:** 1.1