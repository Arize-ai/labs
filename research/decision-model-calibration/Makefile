.PHONY: datasets run analyze figures check lint

STUDY = uv run --frozen python -m src

datasets:
	$(STUDY) datasets

run:
	$(STUDY) run $(MODELS)

analyze:
	$(STUDY) analyze

figures:
	$(STUDY) figures

check: lint
	$(STUDY) check

lint:
	uv run --frozen ruff check
	uv run --frozen ruff format --check
