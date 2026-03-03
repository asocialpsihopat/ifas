# Instructions for OpenCode

You are tasked with generating a complete Python project for the Insomnia Feedback Analysis System.

## Input Files (context)

Review these files carefully — they contain all requirements:

- `REQUIREMENTS.md` – functional and non-functional requirements
- `ARCHITECTURE.md` – C4 architecture, data flow, component diagrams
- `TECH_STACK.md` – detailed technology stack with versions
- `MVP_SCOPE.md` – what must be included in the MVP
- `FUTURE_PLANS.md` – future extensions (for architectural awareness)
- `sample.csv` – a sample CSV file with real feedback (shortened version to illustrate the format and content)

## Project Generation Requirements

### 1. Code Quality & Style
- All code comments and docstrings must be in **Russian**
- All user-facing documentation (README, ARCHITECTURE, etc.) must be in **Russian**
- Follow PEP 8, use type hints, use async/await where appropriate
- Use dependency injection for testability
- Handle errors gracefully with structured logging

### 2. Technology Stack (with versions)

**System packages (from Debian 13/trixie repositories):**
- Python 3.13.x (default in Debian 13)
- PostgreSQL 17 with pgvector 0.8.0-1
- FastAPI 0.115.11-4
- python3-openai 1.69.0-1
- sphinx-celery 2.0.0 (for documentation)

**Python packages (from PyPI, latest stable as of Spring 2026):**
- aiogram >=3.4.0 (not in Debian repos)
- prometheus-client >=0.20.0 (only Rust version in Debian, need Python package)
- structlog >=24.0.0 (not in Debian repos)
- python-json-logger >=2.0.0 (not in Debian repos)
- sqlalchemy >=2.0.30 (compatible with Debian 13)
- alembic >=1.13.0
- pytest, pytest-asyncio, pytest-cov, responses, aioresponses

**Redis:**
- Use official Redis repository for Debian 13 (Redis 8.4.x) as per Redis versioning best practices [citation:7]

### 3. Git Workflow
After each code generation iteration, you MUST:
1. Stage all changes (`git add .`)
2. Generate a descriptive commit message summarizing what was implemented in this iteration
3. Commit with message: `"OpenCode iteration: [brief description]"`

Example:
```bash
git commit -m "OpenCode iteration: added database models and alembic migrations"
```

This ensures traceability and allows rolling back if needed.

### 4. Docker & Deployment
- Provide multi-stage Dockerfile for production (based on Debian 13 slim)
- Provide docker-compose.yml with services: app, db (postgres+pgvector), redis, celery worker
- Use environment variables for configuration
- Include manual deployment instructions in README.md

### 5. Testing
- Unit tests for core logic
- Integration tests with mocked APIs
- Tests requiring actual LLM calls must be marked as manual (`@pytest.mark.external`) and excluded from CI
- Target coverage: 95%

### 6. Documentation
- Sphinx documentation setup (source, makefile)
- C4 model diagrams in ARCHITECTURE.md (PlantUML or Mermaid text format)
- Configuration examples: `.env.example`, `config/prompts.yaml`, `config/settings.yaml`

### 7. CI/CD
- Forgejo Actions workflow (`.forgejo/workflows/tests.yml`) to run tests on push
- No automatic deployment (manual only)

## Output Format
Generate all project files in a structured manner. I will review and test locally, then we can iterate if needed.
