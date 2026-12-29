.PHONY: datasets run analyze position position-run position-analyze speed speed-run speed-analyze trail trail-run trail-analyze projection projection-run projection-analyze check lint test

STUDY = uv run --frozen python -m src

datasets:
	$(STUDY) datasets $(PROJECT)

run:
	$(STUDY) run $(MODELS) $(ARGS)

analyze:
	$(STUDY) analyze

position:
	$(STUDY) position build $(ARGS)

position-run:
	$(STUDY) run $(MODELS) --suite position $(ARGS)

position-analyze:
	$(STUDY) position analyze

speed:
	$(STUDY) speed build $(ARGS)

speed-run:
	$(STUDY) run $(MODELS) --suite speed --concurrency 1 $(ARGS)

speed-analyze:
	$(STUDY) speed analyze

trail:
	$(STUDY) trail import

trail-run:
	$(STUDY) run $(MODELS) --suite trail $(ARGS)

trail-analyze:
	$(STUDY) trail analyze

projection:
	$(STUDY) projection build

projection-run:
	$(STUDY) projection run $(CONDITIONS) --model $(or $(MODEL),raven-1) $(ARGS)

projection-analyze:
	$(STUDY) projection analyze

check: lint test
	$(STUDY) check

test:
	uv run --frozen pytest -q tests

lint:
	uv run --frozen ruff check
	uv run --frozen ruff format --check
