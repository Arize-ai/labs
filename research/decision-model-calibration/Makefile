.PHONY: check lint

# Rebuilds analysis/ from results/ and labels/, reruns the independent checks, and fails on any difference.
check: lint
	uv run --frozen dmc check

lint:
	uv run --frozen ruff check
	uv run --frozen ruff format --check
