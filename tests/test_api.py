"""Tests for API endpoints."""

import os

import pytest
from fastapi.testclient import TestClient

os.environ["LLM_PROVIDER"] = "dumb"

from legal_intake.api.app import create_app


@pytest.fixture
def client():
    app = create_app()
    with TestClient(app, raise_server_exceptions=True) as test_client:
        yield test_client


class TestHealthEndpoint:
    def test_health_check(self, client):
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["version"] == "0.1.0"


class TestSessionEndpoints:
    def test_start_session(self, client):
        response = client.post("/api/v1/session/start", json={})
        assert response.status_code == 200
        data = response.json()
        assert "session_id" in data
        assert data["phase"] == "contact"
        assert "message" in data

    def test_start_session_with_message(self, client):
        response = client.post(
            "/api/v1/session/start",
            json={"initial_message": "My name is John Doe"},
        )
        assert response.status_code == 200
        data = response.json()
        assert "session_id" in data

    def test_send_message(self, client):
        start_response = client.post("/api/v1/session/start", json={})
        session_id = start_response.json()["session_id"]

        response = client.post(
            f"/api/v1/session/{session_id}/message",
            json={"message": "My name is John Doe"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["session_id"] == session_id
        assert "agent_message" in data
        assert "completion_percent" in data

    def test_send_message_session_not_found(self, client):
        response = client.post(
            "/api/v1/session/nonexistent/message",
            json={"message": "Hello"},
        )
        assert response.status_code == 404

    def test_send_message_empty(self, client):
        start_response = client.post("/api/v1/session/start", json={})
        session_id = start_response.json()["session_id"]

        response = client.post(
            f"/api/v1/session/{session_id}/message",
            json={"message": ""},
        )
        assert response.status_code == 422

    def test_get_session(self, client):
        start_response = client.post("/api/v1/session/start", json={})
        session_id = start_response.json()["session_id"]

        response = client.get(f"/api/v1/session/{session_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["session_id"] == session_id
        assert "phase" in data
        assert "turn_count" in data
        assert "completion_percent" in data

    def test_get_session_not_found(self, client):
        response = client.get("/api/v1/session/nonexistent")
        assert response.status_code == 404

    def test_delete_session(self, client):
        start_response = client.post("/api/v1/session/start", json={})
        session_id = start_response.json()["session_id"]

        response = client.delete(f"/api/v1/session/{session_id}")
        assert response.status_code == 200
        assert response.json()["status"] == "deleted"

        get_response = client.get(f"/api/v1/session/{session_id}")
        assert get_response.status_code == 404

    def test_delete_session_not_found(self, client):
        response = client.delete("/api/v1/session/nonexistent")
        assert response.status_code == 404


class TestRateLimiting:
    def test_health_bypasses_rate_limit(self, client):
        for _ in range(10):
            response = client.get("/api/v1/health")
            assert response.status_code == 200


class TestFullConversation:
    def test_complete_flow(self, client):
        start_response = client.post("/api/v1/session/start", json={})
        session_id = start_response.json()["session_id"]
        assert "session_id" in start_response.json()

        response = client.post(
            f"/api/v1/session/{session_id}/message",
            json={"message": "My name is John Doe"},
        )
        assert response.status_code == 200

        status_response = client.get(f"/api/v1/session/{session_id}")
        data = status_response.json()
        assert "phase" in data
        assert data["phase"] == "contact"

    def test_complete_landlord_tenant_flow(self, client):
        """Test complete landlord/tenant intake through API."""
        start_response = client.post("/api/v1/session/start", json={})
        assert start_response.status_code == 200
        session_id = start_response.json()["session_id"]

        contact_messages = [
            "My name is John Smith",
            "john@example.com",
            "555-123-4567",
            "email",
        ]

        for msg in contact_messages:
            response = client.post(
                f"/api/v1/session/{session_id}/message",
                json={"message": msg},
            )
            assert response.status_code == 200, f"Failed on message: {msg}"

        status = client.get(f"/api/v1/session/{session_id}").json()
        assert status["contact_data"], f"Contact data is empty: {status}"

        messages_response = client.get(f"/api/v1/session/{session_id}/messages")
        assert messages_response.status_code == 200
        messages = messages_response.json()
        assert len(messages) >= len(contact_messages) + 1
