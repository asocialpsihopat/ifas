.PHONY: install test lint clean docker-up docker-down export-onnx

install:
	pip install -e ".[dev]"

test:
	pytest tests/ -v --cov=app --cov-report=term-missing

test-no-cov:
	pytest tests/ -v

lint:
	ruff check app/ tests/

typecheck:
	mypy app/

clean:
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	rm -rf .pytest_cache .coverage htmlcov

export-onnx:
	HF_HOME=./hf_cache python3 tools/export_onnx.py --output-dir ./onnx_cache --check-existing

dev-up:
	docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d

dev-down:
	docker compose -f docker-compose.yml -f docker-compose.dev.yml down

dev-logs:
	docker compose -f docker-compose.yml -f docker-compose.dev.yml logs -f

dev-build:
	docker compose -f docker-compose.yml -f docker-compose.dev.yml build

prod-up:
	docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d

prod-down:
	docker compose -f docker-compose.yml -f docker-compose.prod.yml down

prod-logs:
	docker compose -f docker-compose.yml -f docker-compose.prod.yml logs -f

prod-build:
	docker compose -f docker-compose.yml -f docker-compose.prod.yml build

migrate:
	alembic upgrade head

migrate-create:
	alembic revision --autogenerate -m "$(MESSAGE)"

run:
	uvicorn app.core.main:app --reload

run-worker:
	celery -A app.workers.celery worker --loglevel=info --concurrency=4

run-bot:
	python -m app.bot.main
