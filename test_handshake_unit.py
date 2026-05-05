"""
Unit tests for handshake functionality.
Tests configuration, validation, and handshake message creation.
"""
import json
import pytest
from datetime import datetime

from config import HandshakeConfig, ConnectionState
from handshake_manager import HandshakeValidator, HandshakeManager


class TestHandshakeConfig:
    """Test HandshakeConfig class."""

    def test_config_initialization(self):
        """Test default configuration values."""
        config = HandshakeConfig()
        assert config.client_id == "iot-client-001"
        assert config.token == ""
        assert config.auto_send_enabled is True
        assert config.max_retries == 3
        assert config.retry_delay_seconds == 2

    def test_config_to_dict(self):
        """Test converting config to dictionary."""
        config = HandshakeConfig()
        config.token = "test-token-123"
        result = config.to_dict()

        assert result["clientId"] == "iot-client-001"
        assert result["token"] == "test-token-123"
        assert "handshake" in result["capabilities"]

    def test_config_update(self):
        """Test updating configuration."""
        config = HandshakeConfig()
        config.update(client_id="custom-id", token="secret")

        assert config.client_id == "custom-id"
        assert config.token == "secret"

    def test_config_update_invalid_field(self):
        """Test updating with invalid field raises error."""
        config = HandshakeConfig()
        with pytest.raises(ValueError):
            config.update(invalid_field="value")

    def test_config_validation_success(self):
        """Test valid configuration passes validation."""
        config = HandshakeConfig()
        is_valid, error = config.validate()
        assert is_valid is True
        assert error is None

    def test_config_validation_empty_client_id(self):
        """Test validation fails with empty client ID."""
        config = HandshakeConfig()
        config.client_id = ""
        is_valid, error = config.validate()
        assert is_valid is False
        assert "Client ID" in error

    def test_config_validation_empty_capabilities(self):
        """Test validation fails with empty capabilities."""
        config = HandshakeConfig()
        config.capabilities = []
        is_valid, error = config.validate()
        assert is_valid is False
        assert "Capabilities" in error


class TestConnectionState:
    """Test ConnectionState class."""

    def test_state_initialization(self):
        """Test initial connection state."""
        state = ConnectionState()
        assert state.is_handshake_complete is False
        assert state.handshake_timestamp is None
        assert state.server_response is None
        assert state.session_id is None

    def test_state_update_from_response(self):
        """Test updating state from server response."""
        state = ConnectionState()
        response = {
            "status": "ok",
            "sessionId": "session-123",
            "capabilities": ["ping", "subscribe"],
        }
        state.update_from_response(response)

        assert state.is_handshake_complete is True
        assert state.session_id == "session-123"
        assert state.server_capabilities == ["ping", "subscribe"]
        assert state.handshake_timestamp is not None

    def test_state_reset(self):
        """Test resetting state."""
        state = ConnectionState()
        response = {"status": "ok", "sessionId": "session-123"}
        state.update_from_response(response)
        
        state.reset()
        
        assert state.is_handshake_complete is False
        assert state.session_id is None


class TestHandshakeValidator:
    """Test HandshakeValidator class."""

    def test_validate_valid_payload(self):
        """Test validation of valid payload."""
        payload = {
            "action": "handshake",
            "clientId": "client-1",
            "capabilities": ["ping", "subscribe"],
        }
        is_valid, error = HandshakeValidator.validate_handshake_payload(payload)
        assert is_valid is True
        assert error is None

    def test_validate_missing_action(self):
        """Test validation fails without action."""
        payload = {
            "clientId": "client-1",
            "capabilities": ["ping"],
        }
        is_valid, error = HandshakeValidator.validate_handshake_payload(payload)
        assert is_valid is False

    def test_validate_missing_client_id(self):
        """Test validation fails without clientId."""
        payload = {
            "action": "handshake",
            "capabilities": ["ping"],
        }
        is_valid, error = HandshakeValidator.validate_handshake_payload(payload)
        assert is_valid is False

    def test_validate_empty_capabilities(self):
        """Test validation fails with empty capabilities."""
        payload = {
            "action": "handshake",
            "clientId": "client-1",
            "capabilities": [],
        }
        is_valid, error = HandshakeValidator.validate_handshake_payload(payload)
        assert is_valid is False

    def test_validate_server_response_success(self):
        """Test validation of successful server response."""
        response = {
            "status": "ok",
            "sessionId": "session-1",
            "message": "Handshake accepted",
        }
        is_valid, error = HandshakeValidator.validate_server_response(response)
        assert is_valid is True
        assert error is None

    def test_validate_server_response_missing_status(self):
        """Test validation fails without status."""
        response = {"sessionId": "session-1"}
        is_valid, error = HandshakeValidator.validate_server_response(response)
        assert is_valid is False

    def test_validate_server_response_rejected(self):
        """Test validation fails on rejected status."""
        response = {
            "status": "rejected",
            "message": "Invalid token",
        }
        is_valid, error = HandshakeValidator.validate_server_response(response)
        assert is_valid is False
        assert "rejected" in error.lower()


class TestHandshakeManager:
    """Test HandshakeManager class."""

    def test_manager_initialization(self):
        """Test manager initialization."""
        class MockLogger:
            def log(self, message):
                pass

        logger = MockLogger()
        manager = HandshakeManager(logger)

        assert manager.config is not None
        assert manager.state is not None
        assert manager.validator is not None

    def test_create_handshake_payload(self):
        """Test creating handshake payload."""
        class MockLogger:
            def log(self, message):
                pass

        logger = MockLogger()
        config = HandshakeConfig()
        config.token = "test-token"
        manager = HandshakeManager(logger, config)

        payload = manager.create_handshake_payload()

        assert payload["action"] == "handshake"
        assert payload["clientId"] == "iot-client-001"
        assert payload["token"] == "test-token"
        assert "timestamp" in payload
        assert "capabilities" in payload

    def test_handle_non_handshake_response(self):
        """Test that non-handshake responses are ignored."""
        class MockLogger:
            def log(self, message):
                pass

        logger = MockLogger()
        manager = HandshakeManager(logger)

        other_response = json.dumps({"action": "ping", "message": "pong"})
        result = manager.handle_server_response(other_response)

        assert result is False  # Not a handshake response

    def test_handle_valid_handshake_response(self):
        """Test handling valid handshake response."""
        class MockLogger:
            def log(self, message):
                pass

        logger = MockLogger()
        manager = HandshakeManager(logger)

        response_text = json.dumps({
            "action": "handshake",
            "status": "ok",
            "sessionId": "session-123",
            "capabilities": ["ping", "subscribe"],
        })

        result = manager.handle_server_response(response_text)

        assert result is True
        assert manager.state.is_handshake_complete is True
        assert manager.state.session_id == "session-123"

    def test_reset(self):
        """Test resetting manager state."""
        class MockLogger:
            def log(self, message):
                pass

        logger = MockLogger()
        manager = HandshakeManager(logger)
        
        # Simulate handshake completion
        response_text = json.dumps({
            "action": "handshake",
            "status": "ok",
            "sessionId": "session-123",
        })
        manager.handle_server_response(response_text)
        
        # Reset
        manager.reset()
        
        assert manager.state.is_handshake_complete is False
        assert manager.state.session_id is None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
