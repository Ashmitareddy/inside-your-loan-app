# One command: `make all` rebuilds everything from data/raw (no network needed).
# `make fetch` re-fetches raw data (slow: Exodus asks for 30 s between requests).
PY = uv run python

.PHONY: all fetch clean-data analyse test lint web verify

all: clean-data analyse test

fetch:
	$(PY) -m pipeline.ingest.app_list
	$(PY) -m pipeline.ingest.exodus
	$(PY) -m pipeline.ingest.app_list --replace-missing

clean-data:
	$(PY) -m pipeline.ingest.android_permissions
	$(PY) -m pipeline.clean.parse_reports

analyse:
	$(PY) -m pipeline.analysis.metrics
	$(PY) -m pipeline.analysis.network
	$(PY) -m pipeline.analysis.claims

test:
	uv run pytest -q

lint:
	uv run ruff check .
	uv run ruff format --check .

web:
	cd web && npm ci && npm run build

verify:
	$(PY) -m verify.recompute
