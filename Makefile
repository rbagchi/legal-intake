.PHONY: install dev test lint demo clean help adversarial

help:
	@echo "Legal Intake Agent - Available targets:"
	@echo "  install    - Install dependencies"
	@echo "  dev        - Install dev dependencies"
	@echo "  test       - Run all tests"
	@echo "  lint       - Run linter, formatter, and type checker"
	@echo "  demo       - Run the API demo server"
	@echo "  adversarial- Run adversarial conversation test"
	@echo "  clean      - Remove generated files"

install:
	uv sync

dev:
	uv sync --all-groups

test:
	uv run pytest tests/ -v

lint:
	uv run ruff check src/ tests/ --fix
	uv run ruff format src/ tests/
	uv run radon cc src/ -a
	uv run ty check src/

demo:
	uv run uvicorn legal_intake.api.app:create_app --factory --reload --port 8000

adversarial:
	mkdir -p notebooks/output
	uv run papermill notebooks/adversarial_conversation.ipynb \
		notebooks/output/conversation_$(shell date +%Y%m%d_%H%M%S).ipynb \
		-p personality "informed" \
		-p max_turns 15

clean:
	rm -rf .pytest_cache .ruff_cache __pycache__ .venv
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
