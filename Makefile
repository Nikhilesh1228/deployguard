.PHONY: install lint format typecheck test check run migrate compose-up compose-down

install:
	python -m pip install -e ".[dev]"

lint:
	python -m ruff check .

format:
	python -m ruff check . --fix
	python -m ruff format .

typecheck:
	python -m mypy app

test:
	python -m pytest

check: lint typecheck test

run:
	uvicorn app.main:app --reload

migrate:
	alembic upgrade head

compose-up:
	docker compose up --build -d

compose-down:
	docker compose down

