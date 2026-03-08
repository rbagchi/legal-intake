# ADR-005: SQLite for Local Development

**Date:** 2026-03-01  
**Status:** Accepted  
**Author:** Ranjan

## Context

The system needs to persist:
- Session state (phase, quality score, etc.)
- Conversation messages
- Intake data (contact, issue, domain)

## Decision

We use **SQLite** for local development with SQLAlchemy ORM:
- Simple setup (single file, no server)
- Good for development/small scale
- Easy backup and migration

Tables:
- `sessions` - Session metadata
- `messages` - Conversation history  
- `intake_data` - Structured data per session

## Consequences

### Positive
- Zero configuration needed
- Easy to inspect with `sqlite3`
- Good for local development
- Migrations via Alembic possible

### Negative
- Not suitable for production scale
- No concurrent writes support
- Single file can grow large

## Alternatives Considered

1. **PostgreSQL**: Better for production but requires setup
2. **In-memory**: Loses persistence between restarts
3. **JSON files**: No query capability, harder to maintain

## Future

When scaling to production, migrate to PostgreSQL. The SQLAlchemy layer abstracts this.
