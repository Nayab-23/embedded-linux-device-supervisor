PYTHON ?= python3
VENV ?= .venv
PIP := $(VENV)/bin/pip
PYTEST := $(VENV)/bin/pytest
UVICORN := $(VENV)/bin/uvicorn

.PHONY: install test run lint

install:
	$(PYTHON) -m venv $(VENV)
	$(PIP) install --upgrade pip
	$(PIP) install -r requirements-dev.txt

test:
	$(PYTEST)

run:
	$(UVICORN) backend.app:app --host $${ELS_HOST:-0.0.0.0} --port $${ELS_PORT:-8000}

lint:
	$(PYTHON) -m compileall backend tests
