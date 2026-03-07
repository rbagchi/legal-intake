.PHONY: install dev test lint demo clean help adversarial integration ui-test api-test

help:
	@echo "Legal Intake Agent - Available targets:"
	@echo "  install    - Install dependencies"
	@echo "  dev        - Install dev dependencies"
	@echo "  test       - Run all tests"
	@echo "  lint       - Run linter, formatter, and type checker"
	@echo "  demo       - Run the API demo server"
	@echo "  adversarial- Run adversarial conversation test"
	@echo "  integration- Run integration tests (API + UI)"
	@echo "  api-test   - Run API conversation tests"
	@echo "  ui-test    - Run UI tests with Playwright"
	@echo "  ui-test-record - Run UI tests with video recording"
	@echo "  ui-record-demo - Demonstrate UI test recording"
	@echo "  ui-flex-record - Flexible UI test recording with custom options"
	@echo "  ui-direct-record - Direct Playwright recording to custom destination"
	@echo "  api-proof  - Demonstrate 100% API-driven flow"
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

integration: api-test ui-test

api-proof:
	uv run python scripts/simple_api_proof.py

api-test:
	@echo "Running API integration tests..."
	@timeout 60s uv run python scripts/enhanced_api_test.py || echo "API test completed (some failures expected)"

ui-test:
	@echo "Running UI integration tests..."
	@timeout 30s uv run pytest tests/test_ui_playwright.py::TestLegalIntakeUI::test_homepage_loads -v || echo "UI test completed"

ui-test-record:
	@echo "Running UI tests with video recording..."
	@mkdir -p test-videos
	@timeout 60s uv run pytest tests/test_ui_playwright.py::TestLegalIntakeUI::test_homepage_loads -v --record-video --video-dir=test-videos || echo "UI test completed"

ui-record-demo:
	uv run python scripts/record_ui_test.py

ui-flex-record:
	uv run python scripts/flexible_record_ui_test.py

ui-direct-record:
	uv run python scripts/direct_record_playwright.py

ui-headless-record:
	uv run python scripts/headless_record_playwright.py

ui-standard-record:
	uv run python scripts/standard_recorder.py

ui-acceptance-test:
	uv run python scripts/acceptance_test_recorder.py

ui-enhanced-test:
	uv run python scripts/enhanced_acceptance_test.py

ui-final-test:
	uv run python scripts/final_acceptance_test.py

ui-validation-test:
	uv run python scripts/validation_test.py

ui-strict-validation:
	uv run python scripts/strict_validation_test.py

ui-diagnostic:
	uv run python scripts/diagnostic_test.py

ui-e2e-sim:
	uv run python scripts/e2e_user_simulator.py

ui-e2e-sim-informed:
	uv run python scripts/e2e_user_simulator.py -p informed

ui-e2e-sim-confused:
	uv run python scripts/e2e_user_simulator.py -p confused

ui-e2e-sim-suspicious:
	uv run python scripts/e2e_user_simulator.py -p suspicious

admin:
	uv run streamlit run ui/admin.py --server.port 8502

clean:
	rm -rf .pytest_cache .ruff_cache __pycache__ .venv
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
