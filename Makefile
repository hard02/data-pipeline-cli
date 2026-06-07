.PHONY: install install-dev test lint typecheck coverage clean demo help

PYTHON := python3
PIP    := pip3
SRC    := src
TESTS  := tests

help:  ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'

install:  ## Install runtime dependencies
	$(PIP) install -e .

install-dev:  ## Install all dependencies including dev tools
	$(PIP) install -e ".[dev,stats]"

test:  ## Run all tests
	pytest $(TESTS)/ -v

test-unit:  ## Run only unit tests
	pytest $(TESTS)/unit/ -v

test-integration:  ## Run only integration tests
	pytest $(TESTS)/integration/ -v

test-e2e:  ## Run only e2e tests
	pytest $(TESTS)/e2e/ -v

test-negative:  ## Run negative/error path tests
	pytest $(TESTS)/negative/ -v

coverage:  ## Run tests with full coverage report
	pytest $(TESTS)/ --cov=$(SRC) --cov-report=html --cov-report=term-missing
	@echo "HTML coverage report: htmlcov/index.html"

lint:  ## Run ruff linter
	ruff check $(SRC)/ $(TESTS)/

lint-fix:  ## Run ruff linter and auto-fix
	ruff check --fix $(SRC)/ $(TESTS)/

format:  ## Format code with ruff
	ruff format $(SRC)/ $(TESTS)/

typecheck:  ## Run mypy type checker
	mypy $(SRC)/ --ignore-missing-imports

clean:  ## Remove build artifacts and caches
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	rm -rf .pytest_cache .mypy_cache .ruff_cache htmlcov .coverage
	rm -rf dist build *.egg-info

demo:  ## Run full pipeline demo with example data
	@echo "=== DataPipeline CLI Demo ==="
	datapipeline pipeline-run examples/sales.csv \
		--config configs/pipeline_config.yaml \
		--owner "demo-user" \
		--steward "data-team"

demo-report:  ## Generate all report formats for example data
	datapipeline report examples/sales.csv --type quality --format markdown
	datapipeline report examples/sales.csv --type governance --format html
	datapipeline lineage examples/sales.csv
	datapipeline audit --limit 20
