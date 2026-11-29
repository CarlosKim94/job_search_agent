.PHONY: install backend-install frontend-install dev backend frontend test test-backend test-frontend build

VITE_API_BASE_URL ?= http://localhost:8000
NVM_DIR ?= $(HOME)/.nvm

define with_node24
if [ -s "$(NVM_DIR)/nvm.sh" ]; then . "$(NVM_DIR)/nvm.sh" && nvm use 24 >/dev/null; fi; $(1)
endef

# Install dependencies once from the repository root.
install: backend-install frontend-install

backend-install:
	uv sync --project backend

frontend-install:
	@$(call with_node24,npm ci --prefix frontend)

# Start the local API and Vite UI together. Press Ctrl-C to stop both.
dev:
	$(MAKE) --no-print-directory -j2 backend frontend

backend:
	@if [ -f backend/.env ]; then uv run --project backend --env-file backend/.env python -m backend.app.main; else uv run --project backend python -m backend.app.main; fi

frontend:
	@$(call with_node24,VITE_API_BASE_URL="$(VITE_API_BASE_URL)" npm run dev --prefix frontend)

test: test-backend test-frontend

test-backend:
	uv run --project backend python -m unittest discover -s backend/tests

test-frontend:
	@$(call with_node24,npm test --prefix frontend)

build:
	@$(call with_node24,npm run build --prefix frontend)
