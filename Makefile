.PHONY: dev backend-dev frontend-dev migrate test lint build clean help

# Default target
help: ## Show this help message
	@echo "Voxora SaaS - Development Commands"
	@echo "===================================="
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

# ---------------------------------------------------------------------------
# Development
# ---------------------------------------------------------------------------

dev: ## Start full stack with docker-compose
	docker compose up --build

dev-detach: ## Start full stack in background
	docker compose up --build -d

down: ## Stop all containers
	docker compose down

backend-dev: ## Run backend with hot-reload (SQLite, no Docker)
	cd backend && python scripts/dev_bootstrap.py && uvicorn voxora.main:app --host 0.0.0.0 --port 8000 --reload

frontend-dev: ## Run frontend dev server (local, no Docker)
	cd frontend && pnpm dev

worker-dev: ## Run arq worker locally
	cd backend && arq voxora.workers.worker_settings.WorkerSettings

# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------

migrate: ## Apply Alembic migrations to the SQLite database
	cd backend && alembic upgrade head

dev-bootstrap: ## Create/reset local SQLite DB with demo seed data
	cd backend && py -3.13 scripts/dev_bootstrap.py --reset

migrate-create: ## Create a new migration (usage: make migrate-create MSG="add users table")
	cd backend && alembic revision --autogenerate -m "$(MSG)"

migrate-downgrade: ## Rollback last migration
	cd backend && alembic downgrade -1

# ---------------------------------------------------------------------------
# Testing
# ---------------------------------------------------------------------------

test: ## Run all tests
	cd backend && pytest -v --cov=app --cov-report=term-missing

test-watch: ## Run tests in watch mode
	cd backend && ptw -- -v

test-frontend: ## Run frontend tests
	cd frontend && npm test

# ---------------------------------------------------------------------------
# Linting & Formatting
# ---------------------------------------------------------------------------

lint: ## Run all linters
	cd backend && ruff check . && mypy app/
	cd frontend && npm run lint

format: ## Auto-format code
	cd backend && ruff format . && ruff check --fix .
	cd frontend && npm run format

# ---------------------------------------------------------------------------
# Build & Deploy
# ---------------------------------------------------------------------------

build: ## Build Docker images
	docker build -t voxora-backend:latest ./backend
	docker build -t voxora-frontend:latest ./frontend

build-push: ## Build and push to registry
	docker build -t gcr.io/voxora-prod/backend:latest ./backend
	docker build -t gcr.io/voxora-prod/frontend:latest ./frontend
	docker push gcr.io/voxora-prod/backend:latest
	docker push gcr.io/voxora-prod/frontend:latest

# ---------------------------------------------------------------------------
# Infrastructure
# ---------------------------------------------------------------------------

infra-plan: ## Terraform plan
	cd infra/terraform && terraform plan

infra-apply: ## Terraform apply
	cd infra/terraform && terraform apply

# ---------------------------------------------------------------------------
# Cleanup
# ---------------------------------------------------------------------------

clean: ## Remove all build artifacts and containers
	docker compose down -v --remove-orphans
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .pytest_cache -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .mypy_cache -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .ruff_cache -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name node_modules -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .next -exec rm -rf {} + 2>/dev/null || true
	rm -rf backend/dist frontend/out
