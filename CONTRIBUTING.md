# Contributing to ImageLab

Thank you for your interest in contributing to ImageLab! This guide will help you get started.

## Getting Started

1. **Fork** the repository on GitHub.
2. **Clone** your fork locally:
   ```bash
   git clone https://github.com/<your-username>/imagelab.git
   cd imagelab
   ```
3. **Create a branch** for your work:
   ```bash
   git checkout -b feature/your-feature-name
   ```

## Development Setup

ImageLab has two sub-projects. Depending on what you are working on, you may need to set up one or both of them.

### Frontend

The React + Vite frontend.

```bash
cd imagelab-frontend
cp .env.example .env
npm ci
npm run dev
```

The frontend development server runs on port **3100**.

### Backend

The Python FastAPI backend that provides image processing services.

```bash
cd imagelab-backend
cp .env.example .env
uv sync --extra dev
uv run uvicorn app.main:app --reload --port 4100
```

The backend API runs on port **4100**. Run backend commands from `imagelab-backend/`: the Alembic configuration and batch job directory are resolved relative to that directory.

## Development Workflow

1. Make your changes in the appropriate sub-project.
2. Test your changes thoroughly.
3. Lint your code to ensure it follows the project style guidelines.
4. Write clear, descriptive commit messages.
5. Push your branch to your fork and open a Pull Request against the `main` branch.

### Pre-Commit Checklist

Before pushing your changes, run:

```bash
# Frontend
cd imagelab-frontend
npm run lint
npx prettier --check "src/**/*.{ts,tsx,js,jsx,json,css}"
npm test

# Backend
cd imagelab-backend
uv run ruff check .
uv run ruff format --check .
uv run pytest
```

## Adding an Operator

An operator is a backend class plus a Blockly block. The two are linked by one type string, such as `blurring_stackblur`. The commit that added [Stack Blur](https://github.com/c2siorg/imagelab/commit/ab447a0) is a complete example.

**Backend** (`imagelab-backend/`)

1. Add a class that extends `BaseOperator` in `app/operators/<category>/` and implement `compute(image)`. Block fields arrive in `self.params`.
2. Map the type string to the class in `app/operators/registry.py`.
3. For the Python export, add a template with `@register("<type>")` in `app/services/python_exporter/templates.py` and a display name to `OPERATOR_NAMES` in `generator.py` next to it.
4. Add tests in `tests/operators/<category>/`.

**Frontend** (`imagelab-frontend/`)

1. Define the block in `src/blocks/definitions/<category>.blocks.ts`. Its `type` is the type string, and its field names are the parameter names.
2. Add it to the toolbox in `src/blocks/categories.ts`.
3. Describe it in `src/data/operatorDocs.ts`.
4. Add tests in `tests/blocks/`.

If the operator changes the number of channels, or only accepts some, also update the channel metadata in the backend graph compiler and the frontend graph validation.

To run only the tests you are working on:

```bash
# Backend
cd imagelab-backend
uv run pytest tests/operators/blurring/test_stack_blur.py

# Frontend
cd imagelab-frontend
npm test -- tests/blocks/stackBlurBlock.test.ts
```

## Code Style

- **JavaScript/TypeScript:** We use ESLint and Prettier for linting and formatting. Run `npm run lint` where available to check your code.
- **Testing:** The frontend uses Vitest for unit testing (`imagelab-frontend/`); the backend uses pytest (`imagelab-backend/`).
- **Python:** Follow PEP 8 conventions for backend code.

## Reporting Bugs / Requesting Features

We use GitHub issue templates to track bugs and feature requests. When opening a new issue, please select the appropriate template:

- **Bug Report** -- for reporting bugs or unexpected behavior.
- **Feature Request** -- for suggesting new features or improvements.

Fill out the template as completely as possible to help us understand and address the issue.

## License

By contributing to ImageLab, you agree that your contributions will be licensed under the [Apache License 2.0](LICENSE).