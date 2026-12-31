# ImageLab

[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](https://opensource.org/licenses/Apache-2.0)

A web application for visual, block-based image processing. ImageLab lets users drag and connect Google Blockly blocks to build image processing pipelines without writing code. A React frontend provides the editor and preview, while a Python/FastAPI backend executes the pipelines with OpenCV.

## Features

- Block-based image processing using Google Blockly — no coding required
- Server-side image processing with OpenCV in Python: blurring, filtering, thresholding, geometric transforms, and more
- Drag-and-connect blocks to build image processing pipelines
- Real-time preview of processing results
- Interactive visual canvas tools: ROI bounding box selector, step-diff split/difference slider, and sub-pixel inspector loupe
- Batch processing for images and videos, with frame-by-frame Blockly pipelines and silent MP4 output
- Modern React + FastAPI web app

## Prerequisites

- [Node.js](https://nodejs.org/) 20.19+ or 22.12+ (required by Vite 7)
- Python 3.12+
- [PostgreSQL](https://www.postgresql.org/download/)
- [uv](https://github.com/astral-sh/uv) - Python package installer
  ```bash
  pip install uv
  ```

## Getting Started

### Backend

```bash
cd imagelab-backend
cp .env.example .env
uv sync --extra dev
uv run uvicorn app.main:app --reload --port 4100
```

Run the backend commands from `imagelab-backend/`: the Alembic configuration and batch job directory are resolved relative to that directory.

### Frontend

```bash
cd imagelab-frontend
cp .env.example .env
npm ci
npm run dev
```

| Service  | Port |
|----------|------|
| Frontend | 3100 |
| Backend  | 4100 |

## Running Tests

```bash
# Backend
cd imagelab-backend && uv run pytest

# Frontend
cd imagelab-frontend && npm run test
```

## Pipeline API

The React app uses the FastAPI backend to execute pipelines and inspect intermediate images.

- `POST /api/v1/pipeline/executions` executes the submitted pipeline and returns the final image, per-step thumbnails, timings, and an `execution_id`.
- `GET /api/v1/pipeline/executions/{execution_id}/steps/inspect?block_id=...` returns the full-resolution image for one cached step.

The legacy `/api/pipeline/execute` endpoint has been removed. Full-resolution step images are cached in backend memory with a TTL and max-entry bound; clients should keep the lightweight thumbnails from the execution response and fetch full-resolution step images only when selected.

## Project Structure

```
imagelab/
  imagelab-frontend/     # React + Vite frontend
  imagelab-backend/      # Python FastAPI backend
  docs/                  # Project documentation site
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for the setup, the checks to run before a pull request, and how to add an operator.

## Code of Conduct

This project follows the [Contributor Covenant](CODE_OF_CONDUCT.md).

## License

[Apache 2.0](LICENSE)

## Author

[Oshan Mudannayake](mailto:oshan.ivantha@gmail.com)

For questions or queries about this project, please reach out via email.