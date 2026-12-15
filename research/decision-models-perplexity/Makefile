.PHONY: datasets run analyze figures check verify lint

STUDY = uv run --frozen python -m src

datasets:
	$(STUDY) datasets

run:
	$(STUDY) run $(MODELS)

analyze:
	$(STUDY) analyze

figures:
	$(STUDY) figures

# What CI runs: keyless, needs no data.
check: lint

# Rebuild analysis/ from the saved answers and byte-compare. Needs a local data/.
verify: lint
	$(STUDY) check

lint:
	uv run --frozen ruff check
	uv run --frozen ruff format --check
