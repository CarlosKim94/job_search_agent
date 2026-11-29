.PHONY: install backend-install frontend-install dev backend frontend test test-backend test-frontend build

VITE_API_BASE_URL ?= http://localhost:8000

# Install dependencies once from the repository root.
install: backend-install frontend-install

backend-install:
	uv sync --project backend

frontend-install:
	npm ci --prefix frontend

# Start the local API and Vite UI together. Press Ctrl-C to stop both.
dev:
	$(MAKE) --no-print-directory -j2 backend frontend

backend:
	uv run --project backend python -m backend.app.main

frontend:
	VITE_API_BASE_URL="$(VITE_API_BASE_URL)" npm run dev --prefix frontend

test: test-backend test-frontend

test-backend:
	uv run --project backend python -m unittest discover -s backend/tests

test-frontend:
	npm test --prefix frontend

build:
	npm run build --prefix frontend
