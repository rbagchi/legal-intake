# Legal Intake API Documentation

**Base URL:** `http://localhost:8000/api/v1`

## Overview

Multi-agent legal intake system that collects client information across multiple phases:
- Contact collection (name, email, phone, preferred contact)
- Issue classification (legal domain identification)
- Domain-specific information gathering
- Review and completion

## Authentication

Currently no authentication required (development mode). Production should add OAuth/API keys.

## Endpoints

---

### Health Check

**GET** `/health`

Basic health check - service is running.

**Response:**
```json
{
  "status": "healthy",
  "version": "0.1.0"
}
```

---

### Readiness Check

**GET** `/health/ready`

Deep health check - includes dependency status.

**Response:**
```json
{
  "status": "healthy",
  "service": "legal-intake-api",
  "components": {
    "database": {
      "status": "healthy",
      "message": "Database connection successful"
    },
    "llm": {
      "status": "healthy", 
      "message": "LLM configured"
    }
  }
}
```

---

### Liveness Check

**GET** `/health/live`

Simple liveness probe.

**Response:**
```json
{
  "status": "alive",
  "service": "legal-intake-api"
}
```

---

### Metrics

**GET** `/metrics`

Performance metrics from the metrics collector.

**Response:**
```json
{
  "timings": {
    "api_request": {
      "count": 100,
      "avg_ms": 45.2,
      "min_ms": 12.0,
      "max_ms": 250.0
    }
  },
  "counters": {
    "total_sessions": 50,
    "completed_sessions": 45
  }
}
```

---

### List Sessions

**GET** `/sessions`

List all intake sessions with pagination.

**Query Parameters:**
| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| limit | int | 50 | Max results to return |
| offset | int | 0 | Offset for pagination |
| status | string | all | Filter: all, active, complete |
| phase | string | all | Filter by phase |

**Response:**
```json
{
  "sessions": [
    {
      "session_id": "abc-123",
      "phase": "complete",
      "turn_count": 12,
      "quality_score": 85,
      "created_at": "2026-03-08T10:00:00"
    }
  ],
  "total": 50,
  "limit": 50,
  "offset": 0
}
```

---

### Start Session

**POST** `/session/start`

Start a new intake session.

**Request Body:**
```json
{
  "initial_message": "Hi"
}
```

**Response:**
```json
{
  "session_id": "abc-123",
  "message": "Hi, I'm the legal intake assistant...",
  "phase": "contact"
}
```

---

### Send Message

**POST** `/session/{session_id}/message`

Send a message to an active session.

**Path Parameters:**
- `session_id` - The session UUID

**Request Body:**
```json
{
  "message": "Jordan Mitchell"
}
```

**Response:**
```json
{
  "session_id": "abc-123",
  "agent_message": "What's the best email to reach you?",
  "phase": "contact",
  "turn_count": 1
}
```

**Possible phases:**
- `contact` - Collecting contact information
- `classification` - Identifying legal domain
- `domain` - Gathering domain-specific info
- `review` - Reviewing collected information
- `complete` - Intake finished

---

### Get Session

**GET** `/session/{session_id}`

Get session status and data.

**Response:**
```json
{
  "session_id": "abc-123",
  "phase": "domain",
  "turn_count": 8,
  "quality_score": 75,
  "confidence_score": 0.85,
  "contact_data": {
    "full_name": "Jordan Mitchell",
    "email": "jordan@email.com"
  },
  "issue_data": {
    "legal_domain": "personal_injury",
    "issue_summary": "Car accident..."
  }
}
```

---

### Delete Session

**DELETE** `/session/{session_id}`

Delete a session and all associated data.

**Response:**
```json
{
  "deleted": true,
  "session_id": "abc-123"
}
```

---

### Get Messages

**GET** `/session/{session_id}/messages`

Get conversation history for a session.

**Response:**
```json
[
  {
    "role": "agent",
    "content": "Hi, I'm the legal intake assistant...",
    "turn": 0
  },
  {
    "role": "user", 
    "content": "Jordan Mitchell",
    "turn": 0.5
  }
]
```

---

## Phases

### Contact Phase
Collects: name, email, phone, preferred_contact

### Classification Phase
Collects: issue_summary, legal_domain (e.g., personal_injury, landlord_tenant)

### Domain Phase
Domain-specific fields (see `config/agents/domains/`)

### Review Phase
Shows summary, asks for confirmation

### Complete Phase
Intake finished

## Error Responses

| Status | Description |
|--------|-------------|
| 400 | Bad request - invalid input |
| 404 | Session not found |
| 500 | Internal server error |
| 503 | LLM service unavailable |

Example error:
```json
{
  "error": "LLM service unavailable",
  "detail": "No valid LLM provider configured",
  "type": "llm_error"
}
```
