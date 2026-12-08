.PHONY: datasets run analyze figures check lint

STUDY = uv run --frozen python -m src

# Downloads the benchmarks and builds data/ and labels/.
datasets:
	$(STUDY) datasets

# Asks models every planned question that results/ doesn't answer. Usage: make run MODELS="jev luna"
run:
	$(STUDY) run $(MODELS)

# Rebuilds analysis/ from results/ and labels/.
analyze:
	$(STUDY) analyze

figures:
	$(STUDY) figures

# Rebuilds analysis/, reruns the independent checks, and fails on any difference from the committed files.
check: lint
	$(STUDY) check

lint:
	uv run --frozen ruff check
	uv run --frozen ruff format --check
