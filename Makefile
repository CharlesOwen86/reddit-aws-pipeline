PYTHON ?= python3
COMPOSE ?= docker compose

.PHONY: help install test lint fmt up down extract transform

help:
	@echo "install     pip install requirements-dev.txt"
	@echo "test        pytest"
	@echo "lint        ruff check"
	@echo "fmt         ruff format"
	@echo "up          docker compose up (Airflow Celery)"
	@echo "down        docker compose down"
	@echo "extract     run Reddit extract locally"
	@echo "transform   run pandas Glue-equivalent on a local CSV"

install:
	$(PYTHON) -m pip install --upgrade pip
	$(PYTHON) -m pip install -r requirements-dev.txt

test:
	$(PYTHON) -m pytest

lint:
	$(PYTHON) -m ruff check .

fmt:
	$(PYTHON) -m ruff format .

up:
	test -f .env || cp .env.example .env
	test -f config/config.ini || cp config/config.ini.example config/config.ini
	mkdir -p logs plugins data/output
	$(COMPOSE) up --build -d

down:
	$(COMPOSE) down

extract:
	$(PYTHON) -m pipelines.extract_pipeline

transform:
	$(PYTHON) -c "from etls.glue_transform import transform_csv; print(transform_csv('data/input/sample_posts.csv', 'data/output/sample_transformed.csv'))"
