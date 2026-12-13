# Switchback task runner. Every target is re-runnable from scratch (BigQuery sandbox
# tables expire, so nothing may depend on state that was built by hand).
SHELL := /bin/bash
.SHELLFLAGS := -o pipefail -ec
DATAFORM := npx --yes @dataform/cli@3.1.5

.PHONY: setup ingest check-expiry ingest-status test-integration models backtest simulate evaluate export site deploy test lint feasibility doctor

setup:  ## Install Python and site dependencies
	uv sync
	cd site && npm ci

doctor:  ## Check prerequisites (prints key names only, never values)
	uv run switchback doctor

feasibility:  ## Phase 0 spikes: BigQuery sandbox, BigQuery ML, Dataform, openFDA, Gemini
	uv run switchback feasibility

ingest:  ## Phase 2: download, validate, stage and batch-load every source (re-runnable, cached)
	PYTHONUNBUFFERED=1 uv run switchback ingest

check-expiry:  ## Warn if any raw_* table expires within 14 days (sandbox 60-day expiry)
	uv run switchback check-expiry --warn-days 14

ingest-status:  ## Progress of long ingest runs, measured from files on disk
	uv run switchback ingest-status

test-integration:  ## Load a fixture into a scratch BigQuery dataset, then drop it
	uv run pytest -m integration

models:  ## Phase 3: build all Dataform tables and assertions from scratch (needs resolve-firms)
	uv run switchback build-models

backtest:  ## Phase 5: run the analysis on real data (needs the analysis-v1.1 tag, clean tree)
	caffeinate -i uv run switchback backtest

simulate:  ## Phase 6: name check, cohort, timing check, then the Monte Carlo grid (clean tree)
	uv run switchback simulate names
	uv run switchback simulate cohort
	caffeinate -i uv run switchback simulate timing
	caffeinate -i uv run switchback simulate grid

evaluate:  ## Phase 6: metrics and power curves from the COMPLETE grid
	uv run switchback evaluate

export:  ## Phase 8: results files -> site/public/data/*.json
	uv run switchback export-site

site:  ## Build the static site
	cd site && npm run build

deploy:  ## Phase 8
	@echo "deploy: implemented in Phase 8"; exit 1

test:  ## Unit tests (no network)
	uv run pytest

lint:  ## Python, SQL and site linters
	uv run ruff format --check .
	uv run ruff check .
	uv run mypy
	cd dataform && $(DATAFORM) compile .
	cd site && npm run lint && npm run format:check
