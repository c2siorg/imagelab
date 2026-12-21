---
layout: post
title: ImageLab Development Setup
---

> This guide was originally published for the retired Electron client. It has been updated for the current React + FastAPI application.

ImageLab has two sub-projects:

- `imagelab-frontend/` — React, TypeScript, Vite, and Blockly
- `imagelab-backend/` — Python, FastAPI, and OpenCV

The browser builds and previews pipelines. A separate Python backend executes them with OpenCV; the frontend does not run image processing itself.

## 1. Prerequisites

- Node.js 20.19+ or 22.12+ (required by Vite 7)
- Python 3.12+
- PostgreSQL
- [uv](https://docs.astral.sh/uv/)

## 2. Set up the backend

Run backend commands from `imagelab-backend/`; the Alembic configuration and batch job directory are resolved relative to that directory.

```bash
cd imagelab-backend
cp .env.example .env
uv sync --extra dev
uv run uvicorn app.main:app --reload --port 4100
```

Database migrations run when the backend starts. If PostgreSQL is unavailable, the API starts in a reduced mode: pipeline execution works, but persistence, sharing, and macro features do not.

## 3. Set up the frontend

In a second terminal:

```bash
cd imagelab-frontend
cp .env.example .env
npm ci
npm run dev
```

The frontend runs at <http://localhost:3100> and calls the API at `VITE_API_URL` (default: `http://localhost:4100`).

## 4. Run tests and checks

```bash
# Backend
cd imagelab-backend
uv run pytest -v
uv run ruff check .
uv run ruff format --check .

# Frontend
cd imagelab-frontend
npm test
npm run lint
npx prettier --check "src/**/*.{ts,tsx,js,jsx,json,css}"
npm run build
```

## 5. Code layout

- `imagelab-frontend/src/blocks/` — Blockly block definitions, categories, themes, and extensions
- `imagelab-frontend/src/components/` — editor, preview, and dialog components
- `imagelab-frontend/src/hooks/` — workspace, pipeline execution, preview, and persistence hooks
- `imagelab-frontend/src/utils/` — workspace serialization, validation, and pure helpers
- `imagelab-backend/app/routers/` — FastAPI routes
- `imagelab-backend/app/operators/` — OpenCV operator classes grouped by category
- `imagelab-backend/app/services/` — graph compiler, pipeline executor, batch runner, and Python exporter
- `imagelab-backend/app/models/` — request, response, graph, and database models
- `imagelab-backend/tests/` — pytest suites

For the full contributor workflow, read the repository's [CONTRIBUTING.md](https://github.com/c2siorg/imagelab/blob/main/CONTRIBUTING.md) and [README.md](https://github.com/c2siorg/imagelab/blob/main/README.md).

## 6. Adding a new image processing operation

1. Add an operator class under `imagelab-backend/app/operators/<category>/` and register it in `imagelab-backend/app/operators/registry.py`.
2. Add the block definition under `imagelab-frontend/src/blocks/definitions/` and add the block to `imagelab-frontend/src/data/operatorDocs.ts`.
3. If the operator changes channel count or accepts specific channel counts, update the channel metadata in both the backend graph compiler and frontend graph validation.
4. Add or update the Python export template in the backend exporter.
5. Add backend operator/pipeline tests and frontend block/validation tests.

## 7. Updating these docs

The documentation site uses Jekyll. To run it locally:

1. Install Ruby and Jekyll.
2. Run `bundle install` in the `docs/` directory.
3. Run `bundle exec jekyll serve --livereload`.
4. Visit `localhost:4000`.
