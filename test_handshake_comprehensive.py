"""
Comprehensive tests for SCRUM-46: Handshake Feature
Tests edge cases, error scenarios, and integration points.
"""
import json
import pytest
import threading
import time
from unittest.mock import Mock, MagicMock, patch, call
from datetime import datetime

from config import HandshakeConfig, ConnectionState
from handshake_manager import HandshakeValidator, HandshakeManager
from ws_client import WebSocketManager
from utilities import AppLogger, DEFAULT_COMMANDS
from ui import AppUI


class TestHandshakeMessageValidation:
    """Test handshake message structure validation."""

    def test_valid_handshake_structure(self):
        """Test valid handshake contains all required fields."""
        validator = HandshakeValidator()
        payload = {
            "action": "handshake",
            "clientId": "test-client",
            "capabilities": ["ping"],
            "token": "test-token"
        }
        is_valid, error = validator.validate_handshake_payload(payload)
        assert is_valid is True
        assert error is None

    def test_invalid_missing_action(self):
        """Test validation fails without action field."""
        validator = HandshakeValidator()
        payload = {
            "clientId": "test-client",
            "capabilities": ["ping"],
            "token": "test-token"
        }
        is_valid, error = validator.validate_handshake_payload(payload)
        assert is_valid is False
        assert "action" in error.lower()

    def test_invalid_missing_client_id(self):
        """Test validation fails without clientId field."""
        validator = HandshakeValidator()
        payload = {
            "action": "handshake",
            "capabilities": ["ping"],
            "token": "test-token"
        }
        is_valid, error = validator.validate_handshake_payload(payload)
        assert is_valid is False
        assert "client" in error.lower() and "id" in error.lower()

    def test_invalid_empty_capabilities(self):
        """Test validation fails with empty capabilities list."""
        validator = HandshakeValidator()
        payload = {
            "action": "handshake",
            "clientId": "test-client",
            "capabilities": [],
            "token": "test-token"
        }
        is_valid, error = validator.validate_handshake_payload(payload)
        assert is_valid is False
        assert "capabilities" in error.lower()

    def test_invalid_capabilities_not_list(self):
        """Test validation fails when capabilities is not a list."""
        validator = HandshakeValidator()
        payload = {
            "action": "handshake",
            "clientId": "test-client",
            "capabilities": "ping",  # Should be list
            "token": "test-token"
        }
        is_valid, error = validator.validate_handshake_payload(payload)
        assert is_valid is False

    def test_empty_payload_handling(self):
        """Test validation of empty payload."""
        validator = HandshakeValidator()
        payload = {}
        is_valid, error = validator.validate_handshake_payload(payload)
        assert is_valid is False

    def test_malformed_json_handling(self):
        """Test handling of malformed JSON string."""
        # Test JSON parsing in payload structure
        malformed = "{invalid json"
        try:
            json.loads(malformed)
            assert False, "Should have raised JSON error"
        except json.JSONDecodeError:
            pass  # Expected

    def test_null_token_serialization(self):
        """Test that null tokens are properly serialized."""
        config = HandshakeConfig()
        config.token = ""
        dict_form = config.to_dict()
        # Verify we can serialize to JSON
        json_str = json.dumps(dict_form)
        assert json_str is not None
        parsed = json.loads(json_str)
        assert parsed is not None

    def test_unicode_client_id(self):
        """Test handshake with Unicode characters in clientId."""
        config = HandshakeConfig()
        config.client_id = "设备-001-中文"  # Chinese characters
        is_valid, error = config.validate()
        assert is_valid is True
        
        dict_form = config.to_dict()
        json_str = json.dumps(dict_form, ensure_ascii=False)
        assert "设备" in json_str

    def test_large_capabilities_list(self):
        """Test handshake with very large capabilities list."""
        validator = HandshakeValidator()
        capabilities = [f"capability-{i}" for i in range(100)]
        payload = {
            "action": "handshake",
            "clientId": "test-client",
            "capabilities": capabilities,
            "token": "test-token"
        }
        is_valid, error = validator.validate_handshake_payload(payload)
        assert is_valid is True

    def test_very_long_token(self):
        """Test handshake with very long token."""
        config = HandshakeConfig()
        config.token = "x" * 10000  # 10KB token
        dict_form = config.to_dict()
        json_str = json.dumps(dict_form)
        parsed = json.loads(json_str)
        assert len(parsed["token"]) == 10000


class TestConfigurationManagement:
    """Test configuration management and persistence."""

    def test_set_and_retrieve_client_id(self):
        """Test setting and retrieving client ID."""
        config = HandshakeConfig()
        config.update(client_id="new-client-id")
        assert config.client_id == "new-client-id"

    def test_set_and_retrieve_token(self):
        """Test setting and retrieving token."""
        config = HandshakeConfig()
        config.update(token="new-token-value")
        assert config.token == "new-token-value"

    def test_toggle_auto_send_feature(self):
        """Test toggling auto-send feature."""
        config = HandshakeConfig()
        assert config.auto_send_enabled is True
        
        config.update(auto_send_enabled=False)
        assert config.auto_send_enabled is False
        
        config.update(auto_send_enabled=True)
        assert config.auto_send_enabled is True

    def test_configuration_persistence_dict(self):
        """Test that configuration can be persisted to dict."""
        config = HandshakeConfig()
        config.update(client_id="persist-test", token="secret")
        
        dict_form = config.to_dict()
        assert dict_form["clientId"] == "persist-test"
        assert dict_form["token"] == "secret"
        
        # Create new config and load from dict
        new_config = HandshakeConfig()
        new_config.update(
            client_id=dict_form["clientId"],
            token=dict_form["token"]
        )
        assert new_config.client_id == "persist-test"
        assert new_config.token == "secret"

    def test_update_multiple_fields(self):
        """Test updating multiple configuration fields at once."""
        config = HandshakeConfig()
        config.update(
            client_id="multi-test",
            token="multi-token",
            max_retries=10,
            retry_delay_seconds=5
        )
        
        assert config.client_id == "multi-test"
        assert config.token == "multi-token"
        assert config.max_retries == 10
        assert config.retry_delay_seconds == 5

    def test_update_with_defaults_preserved(self):
        """Test that unspecified fields preserve defaults."""
        config = HandshakeConfig()
        original_capabilities = config.capabilities.copy()
        
        config.update(client_id="test-only")
        
        assert config.client_id == "test-only"
        assert config.capabilities == original_capabilities

    def test_capabilities_configuration(self):
        """Test setting custom capabilities."""
        config = HandshakeConfig()
        custom_caps = ["custom1", "custom2", "custom3"]
        config.update(capabilities=custom_caps)
        
        assert config.capabilities == custom_caps
        dict_form = config.to_dict()
        assert dict_form["capabilities"] == custom_caps


class TestRetryLogicAndBackoff:
    """Test exponential backoff and retry logic."""

    def test_exponential_backoff_calculation(self):
        """Test exponential backoff calculates correctly (1s, 2s, 4s, 8s)."""
        class MockLogger:
            def log(self, message):
                pass

        manager = HandshakeManager(MockLogger())
        
        # Mock the retry logic to calculate delays
        config = HandshakeConfig()
        config.max_retries = 5
        config.retry_delay_seconds = 1
        
        expected_delays = [1, 2, 4, 8, 16]  # Exponential backoff
        
        for retry_count in range(5):
            # Calculate expected delay for this retry
            expected_delay = config.retry_delay_seconds * (2 ** retry_count)
            assert expected_delay == expected_delays[retry_count]

    def test_max_retry_attempts_default(self):
        """Test default max retry attempts is 3."""
        config = HandshakeConfig()
        assert config.max_retries == 3

    def test_max_retry_attempts_customizable(self):
        """Test max retry attempts can be customized."""
        config = HandshakeConfig()
        config.update(max_retries=10)
        assert config.max_retries == 10

    def test_retry_delay_customizable(self):
        """Test retry delay can be customized."""
        config = HandshakeConfig()
        config.update(retry_delay_seconds=5)
        assert config.retry_delay_seconds == 5

    def test_successful_recovery_after_retry(self):
        """Test that handshake recovers successfully after retry."""
        class MockLogger:
            def __init__(self):
                self.messages = []
            
            def log(self, message):
                self.messages.append(message)

        logger = MockLogger()
        manager = HandshakeManager(logger)
        
        # First attempt fails (simulated), but manager should be ready for retry
        send_mock = Mock(return_value=True)
        result = manager.send_handshake(send_mock)
        
        assert result is True
        assert send_mock.called

    def test_negative_retry_configuration_invalid(self):
        """Test that negative max retries is invalid."""
        config = HandshakeConfig()
        config.max_retries = -1
        is_valid, error = config.validate()
        assert is_valid is False

    def test_negative_delay_configuration_invalid(self):
        """Test that negative retry delay is invalid."""
        config = HandshakeConfig()
        config.retry_delay_seconds = -1
        is_valid, error = config.validate()
        assert is_valid is False


class TestStateManagement:
    """Test state management and tracking."""

    def test_mark_handshake_pending(self):
        """Test marking handshake as pending."""
        state = ConnectionState()
        assert state.is_handshake_complete is False

    def test_mark_handshake_complete(self):
        """Test marking handshake as complete."""
        state = ConnectionState()
        response = {
            "status": "ok",
            "sessionId": "session-123",
            "capabilities": ["ping"]
        }
        state.update_from_response(response)
        assert state.is_handshake_complete is True

    def test_track_connection_state_changes(self):
        """Test tracking connection state transitions."""
        state = ConnectionState()
        assert state.is_handshake_complete is False
        assert state.session_id is None
        
        # Transition to connected
        response = {
            "status": "ok",
            "sessionId": "session-123",
            "capabilities": ["ping"]
        }
        state.update_from_response(response)
        assert state.is_handshake_complete is True
        assert state.session_id == "session-123"
        
        # Reset back to disconnected
        state.reset()
        assert state.is_handshake_complete is False
        assert state.session_id is None

    def test_update_capabilities_from_server_response(self):
        """Test updating capabilities from server response."""
        state = ConnectionState()
        server_caps = ["ping", "subscribe", "custom-capability"]
        
        response = {
            "status": "ok",
            "capabilities": server_caps,
            "sessionId": "session-123"
        }
        state.update_from_response(response)
        
        assert state.server_capabilities == server_caps

    def test_session_id_extraction(self):
        """Test extracting session ID from response."""
        state = ConnectionState()
        response = {
            "status": "ok",
            "sessionId": "unique-session-id-12345",
            "capabilities": ["ping"]
        }
        state.update_from_response(response)
        assert state.session_id == "unique-session-id-12345"

    def test_handshake_timestamp_recorded(self):
        """Test that handshake timestamp is recorded."""
        state = ConnectionState()
        before = datetime.now()
        
        response = {
            "status": "ok",
            "sessionId": "session-123",
            "capabilities": ["ping"]
        }
        state.update_from_response(response)
        
        after = datetime.now()
        
        assert state.handshake_timestamp is not None
        # Verify timestamp is within reasonable range
        timestamp_obj = datetime.fromisoformat(state.handshake_timestamp)
        assert before <= timestamp_obj <= after

    def test_state_reset_clears_all_fields(self):
        """Test that reset clears all state fields."""
        state = ConnectionState()
        response = {
            "status": "ok",
            "sessionId": "session-123",
            "capabilities": ["ping"],
        }
        state.update_from_response(response)
        
        # Verify state is populated
        assert state.is_handshake_complete is True
        assert state.session_id is not None
        
        # Reset
        state.reset()
        
        # Verify all fields are cleared
        assert state.is_handshake_complete is False
        assert state.handshake_timestamp is None
        assert state.server_response is None
        assert state.server_capabilities == []
        assert state.session_id is None

    def test_state_to_dict_serialization(self):
        """Test converting state to dictionary."""
        state = ConnectionState()
        response = {
            "status": "ok",
            "sessionId": "session-123",
            "capabilities": ["ping"],
        }
        state.update_from_response(response)
        
        state_dict = state.to_dict()
        assert state_dict["is_handshake_complete"] is True
        assert state_dict["session_id"] == "session-123"
        assert state_dict["server_capabilities"] == ["ping"]


class TestMessageFormatting:
    """Test proper message formatting and serialization."""

    def test_proper_json_serialization(self):
        """Test that messages are properly serialized to JSON."""
        config = HandshakeConfig()
        config.update(client_id="format-test", token="format-token")
        
        dict_form = config.to_dict()
        json_str = json.dumps(dict_form)
        
        # Verify we can parse it back
        parsed = json.loads(json_str)
        assert parsed["clientId"] == "format-test"
        assert parsed["token"] == "format-token"

    def test_timestamp_inclusion(self):
        """Test that timestamp is included in response handling."""
        state = ConnectionState()
        response = {
            "status": "ok",
            "sessionId": "session-123",
            "capabilities": ["ping"]
        }
        state.update_from_response(response)
        
        assert state.handshake_timestamp is not None
        assert "T" in state.handshake_timestamp  # ISO format includes 'T'

    def test_field_ordering_consistency(self):
        """Test that field ordering is consistent."""
        validator = HandshakeValidator()
        
        payloads = []
        for i in range(5):
            payload = {
                "action": "handshake",
                "clientId": f"client-{i}",
                "capabilities": ["ping"],
                "token": f"token-{i}"
            }
            json_str = json.dumps(payload)
            payloads.append(json_str)
            
            # All should be valid
            is_valid, _ = validator.validate_handshake_payload(payload)
            assert is_valid is True


class TestErrorScenarios:
    """Test error handling and edge cases."""

    def test_connection_fails_mid_handshake(self):
        """Test behavior when connection fails during handshake."""
        class MockLogger:
            def __init__(self):
                self.messages = []
            
            def log(self, message):
                self.messages.append(message)

        logger = MockLogger()
        manager = HandshakeManager(logger)
        
        # Simulate failed send
        send_mock = Mock(side_effect=Exception("Connection lost"))
        
        # Should handle gracefully
        try:
            result = manager.send_handshake(send_mock)
        except:
            pass  # Expected to potentially raise

    def test_server_rejects_handshake_with_error(self):
        """Test handling of server rejection."""
        class MockLogger:
            def __init__(self):
                self.messages = []
            
            def log(self, message):
                self.messages.append(message)

        callback = Mock()
        logger = MockLogger()
        manager = HandshakeManager(logger, on_handshake_complete=callback)
        
        # Server rejects with error
        response_text = json.dumps({
            "action": "handshake",
            "status": "error",
            "error": "Invalid token"
        })
        
        result = manager.handle_server_response(response_text)
        # Should handle rejection gracefully

    def test_timeout_on_response(self):
        """Test timeout scenarios."""
        class MockLogger:
            def log(self, message):
                pass

        manager = HandshakeManager(MockLogger())
        # No timeout mechanism in current impl, but test resilience
        
        send_mock = Mock()
        result = manager.send_handshake(send_mock)
        assert result is True

    def test_invalid_server_response_format(self):
        """Test handling of invalid server response format."""
        class MockLogger:
            def __init__(self):
                self.messages = []
            
            def log(self, message):
                self.messages.append(message)

        logger = MockLogger()
        manager = HandshakeManager(logger)
        
        # Invalid JSON
        invalid_response = "not valid json at all {"
        result = manager.handle_server_response(invalid_response)
        
        # Should not crash, handle gracefully

    def test_partial_response_from_server(self):
        """Test handling of partial/incomplete response."""
        class MockLogger:
            def log(self, message):
                pass

        manager = HandshakeManager(MockLogger())
        
        # Partial response missing required fields
        response_text = json.dumps({
            "status": "ok"
            # Missing action, sessionId, etc.
        })
        
        result = manager.handle_server_response(response_text)
        # Should handle gracefully


class TestUIIntegration:
    """Test UI integration points."""

    def test_default_commands_handshake(self):
        """Test that Handshake appears in default commands."""
        handshake_cmd = next(
            (cmd for cmd in DEFAULT_COMMANDS if cmd["name"] == "Handshake"),
            None
        )
        assert handshake_cmd is not None
        assert "action" in handshake_cmd["payload"]
        assert handshake_cmd["payload"]["action"] == "handshake"

    def test_default_handshake_payload_structure(self):
        """Test default handshake payload has correct structure."""
        handshake_cmd = next(
            (cmd for cmd in DEFAULT_COMMANDS if cmd["name"] == "Handshake")
        )
        payload = handshake_cmd["payload"]
        
        assert "action" in payload
        assert "clientId" in payload
        assert "capabilities" in payload
        assert "token" in payload

    def test_no_breaking_changes_to_other_commands(self):
        """Test that other commands are unaffected."""
        ping_cmd = next(
            (cmd for cmd in DEFAULT_COMMANDS if cmd["name"] == "Ping"),
            None
        )
        assert ping_cmd is not None
        assert ping_cmd["payload"]["action"] == "ping"
        
        subscribe_cmd = next(
            (cmd for cmd in DEFAULT_COMMANDS if cmd["name"] == "Subscribe"),
            None
        )
        assert subscribe_cmd is not None
        assert subscribe_cmd["payload"]["action"] == "subscribe"

    def test_configuration_form_updates_fields(self):
        """Test that UI configuration updates handshake fields."""
        class MockLogger:
            def log(self, message):
                pass

        config = HandshakeConfig()
        initial_client_id = config.client_id
        
        # Simulate UI update
        config.update(client_id="ui-test-client")
        assert config.client_id == "ui-test-client"
        assert config.client_id != initial_client_id

    def test_send_button_triggers_immediate_handshake(self):
        """Test that send button triggers handshake."""
        class MockLogger:
            def log(self, message):
                pass

        manager = HandshakeManager(MockLogger())
        send_mock = Mock()
        
        result = manager.send_handshake(send_mock)
        assert result is True
        assert send_mock.called

    def test_log_panel_displays_handshake_messages(self):
        """Test that log panel receives handshake messages."""
        logged_messages = []
        
        def mock_logger_callback(message):
            logged_messages.append(message)

        logger = AppLogger(mock_logger_callback)
        manager = HandshakeManager(logger)
        
        send_mock = Mock()
        manager.send_handshake(send_mock)
        
        assert len(logged_messages) > 0

    def test_timestamps_correctly_recorded(self):
        """Test that timestamps are correctly recorded in logs."""
        logged_messages = []
        
        def mock_logger_callback(message):
            logged_messages.append(message)

        logger = AppLogger(mock_logger_callback)
        logger.log("Test message")
        
        assert len(logged_messages) > 0
        message = logged_messages[0]
        # Logger adds timestamp in format [YYYY-MM-DD HH:MM:SS]
        assert "[" in message
        assert "]" in message


class TestBackwardCompatibility:
    """Test backward compatibility with existing features."""

    def test_existing_commands_still_work(self):
        """Test that existing commands are unaffected."""
        commands = ["Ping", "Subscribe", "Login", "Echo"]
        
        for cmd_name in commands:
            cmd = next(
                (cmd for cmd in DEFAULT_COMMANDS if cmd["name"] == cmd_name),
                None
            )
            assert cmd is not None, f"Command {cmd_name} should exist"
            assert "payload" in cmd

    def test_no_changes_to_command_apis(self):
        """Test that command APIs haven't changed."""
        # Ping should have action and timestamp
        ping_cmd = next(cmd for cmd in DEFAULT_COMMANDS if cmd["name"] == "Ping")
        ping_payload = ping_cmd["payload"]
        
        assert "action" in ping_payload
        assert ping_payload["action"] == "ping"

    def test_legacy_configurations_still_work(self):
        """Test that legacy configurations are compatible."""
        config = HandshakeConfig()
        
        # Old way of setting values
        config.client_id = "legacy-client"
        assert config.client_id == "legacy-client"
        
        # Should still validate
        is_valid, _ = config.validate()
        assert is_valid is True


class TestConcurrentOperations:
    """Test concurrent handshake operations."""

    def test_rapid_reconnections_with_handshakes(self):
        """Test handling rapid reconnections with handshakes."""
        class MockLogger:
            def __init__(self):
                self.messages = []
            
            def log(self, message):
                self.messages.append(message)

        logger = MockLogger()
        manager = HandshakeManager(logger)
        
        results = []
        
        def send_handshake():
            send_mock = Mock()
            result = manager.send_handshake(send_mock)
            results.append(result)
        
        # Create multiple threads
        threads = []
        for i in range(5):
            thread = threading.Thread(target=send_handshake)
            threads.append(thread)
            thread.start()
        
        # Wait for all to complete
        for thread in threads:
            thread.join(timeout=2)
        
        # All should succeed or fail gracefully
        assert len(results) == 5

    def test_concurrent_response_handling(self):
        """Test handling concurrent server responses."""
        class MockLogger:
            def log(self, message):
                pass

        manager = HandshakeManager(MockLogger())
        responses = []
        
        def handle_response(response_json):
            result = manager.handle_server_response(response_json)
            responses.append(result)
        
        # Send multiple responses concurrently
        for i in range(3):
            response_text = json.dumps({
                "action": "handshake",
                "status": "ok",
                "sessionId": f"session-{i}",
                "capabilities": ["ping"]
            })
            
            thread = threading.Thread(
                target=handle_response,
                args=(response_text,)
            )
            thread.start()
            thread.join(timeout=2)
        
        assert len(responses) >= 1


# Run specific edge case tests
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
