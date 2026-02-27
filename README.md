# Legal Intake Agent

Multi-agent legal intake system with ReACT pipeline.

## Overview

This system conducts structured legal intake interviews using three specialized agents:

1. **ContactAgent** - Gathers contact information
2. **ClassificationAgent** - Classifies the legal domain
3. **DomainAgent** - Collects domain-specific details

## Development

```bash
# Install dependencies
uv sync

# Run tests
uv run pytest

# Run linters
uv run ruff check src/
uv run black src/
```

## License

MIT
