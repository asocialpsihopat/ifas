.PHONY: install test lint clean docker-up docker-down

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

docker-up:
	docker-compose up -d

docker-down:
	docker-compose down

docker-logs:
	docker-compose logs -f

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
