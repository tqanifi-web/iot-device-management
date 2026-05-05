"""
Integration tests for handshake functionality with WebSocket manager.
Tests end-to-end handshake flow.
"""
import json
import pytest
from unittest.mock import Mock, MagicMock, patch

from config import HandshakeConfig
from handshake_manager import HandshakeManager
from ws_client import WebSocketManager


class TestHandshakeIntegration:
    """Integration tests for handshake with WebSocket."""

    def test_send_handshake_validation_failure(self):
        """Test that invalid handshake is not sent."""
        class MockLogger:
            def __init__(self):
                self.messages = []
            
            def log(self, message):
                self.messages.append(message)

        logger = MockLogger()
        config = HandshakeConfig()
        config.capabilities = []  # Invalid: empty capabilities
        manager = HandshakeManager(logger, config)
        
        send_function = Mock()
        result = manager.send_handshake(send_function)
        
        assert result is False
        send_function.assert_not_called()
        assert any("validation failed" in msg.lower() for msg in logger.messages)

    def test_send_handshake_success(self):
        """Test successful handshake send."""
        class MockLogger:
            def __init__(self):
                self.messages = []
            
            def log(self, message):
                self.messages.append(message)

        logger = MockLogger()
        manager = HandshakeManager(logger)
        
        send_function = Mock()
        result = manager.send_handshake(send_function)
        
        assert result is True
        send_function.assert_called_once()
        
        # Verify payload was sent
        call_args = send_function.call_args
        payload = call_args[0][0]
        assert payload["action"] == "handshake"
        assert payload["clientId"] == "iot-client-001"

    def test_handshake_response_callback(self):
        """Test that callback is called on successful handshake."""
        class MockLogger:
            def log(self, message):
                pass

        callback = Mock()
        logger = MockLogger()
        manager = HandshakeManager(logger, on_handshake_complete=callback)
        
        response_text = json.dumps({
            "action": "handshake",
            "status": "ok",
            "sessionId": "session-456",
        })
        
        manager.handle_server_response(response_text)
        
        callback.assert_called_once()
        call_args = callback.call_args
        response = call_args[0][0]
        assert response["sessionId"] == "session-456"

    def test_websocket_manager_on_open_callback(self):
        """Test WebSocket manager calls on_open callback."""
        class MockLogger:
            def log(self, message):
                pass

        logger = MockLogger()
        on_open_callback = Mock()
        
        ws_manager = WebSocketManager(
            logger=logger,
            on_open=on_open_callback,
        )
        
        # Simulate _on_open being called
        ws_manager._on_open(None)
        
        assert ws_manager.connected is True
        on_open_callback.assert_called_once()

    def test_auto_send_logic(self):
        """Test auto-send of handshake after connection."""
        class MockLogger:
            def __init__(self):
                self.messages = []
            
            def log(self, message):
                self.messages.append(message)

        logger = MockLogger()
        manager = HandshakeManager(logger)
        send_function = Mock()
        
        # Enable auto-send
        manager.config.auto_send_enabled = True
        
        # Trigger auto-send (simulated from UI)
        manager.send_handshake(send_function)
        
        assert send_function.called
        # Should have logged the send
        assert any("Sending handshake" in msg for msg in logger.messages)

    def test_handshake_state_after_response(self):
        """Test that connection state is updated after handshake response."""
        class MockLogger:
            def log(self, message):
                pass

        logger = MockLogger()
        manager = HandshakeManager(logger)
        
        # Initially not complete
        assert manager.is_connected() is False
        
        # Send and receive response
        response_text = json.dumps({
            "action": "handshake",
            "status": "ok",
            "sessionId": "session-789",
            "capabilities": ["ping", "subscribe", "echo"],
        })
        
        manager.handle_server_response(response_text)
        
        # Now complete
        assert manager.is_connected() is True
        state = manager.get_state()
        assert state["session_id"] == "session-789"
        assert state["is_handshake_complete"] is True

    def test_retry_logic(self):
        """Test handshake retry with exponential backoff."""
        class MockLogger:
            def __init__(self):
                self.messages = []
            
            def log(self, message):
                self.messages.append(message)

        logger = MockLogger()
        manager = HandshakeManager(logger)
        manager.config.max_retries = 2
        manager.config.retry_delay_seconds = 0.1
        
        send_function = Mock()
        
        # First retry
        result = manager.retry_handshake(send_function)
        assert result is True
        assert any("Retrying" in msg for msg in logger.messages)

    def test_reset_clears_state(self):
        """Test reset clears handshake state."""
        class MockLogger:
            def __init__(self):
                self.messages = []
            
            def log(self, message):
                self.messages.append(message)

        logger = MockLogger()
        manager = HandshakeManager(logger)
        
        # Set state
        response_text = json.dumps({
            "action": "handshake",
            "status": "ok",
            "sessionId": "session-001",
        })
        manager.handle_server_response(response_text)
        assert manager.is_connected() is True
        
        # Reset
        manager.reset()
        assert manager.is_connected() is False
        assert manager.state.session_id is None


class TestUIHandshakeIntegration:
    """Integration tests for UI with handshake manager."""

    def test_ui_sends_handshake_with_config(self):
        """Test UI can send handshake with updated configuration."""
        class MockLogger:
            def __init__(self):
                self.messages = []
            
            def log(self, message):
                self.messages.append(message)

        logger = MockLogger()
        manager = HandshakeManager(logger)
        
        # Simulate UI updating config
        manager.update_config(
            client_id="ui-client-001",
            token="ui-token-123"
        )
        
        # Create payload
        payload = manager.create_handshake_payload()
        assert payload["clientId"] == "ui-client-001"
        assert payload["token"] == "ui-token-123"

    def test_ui_handles_disconnection(self):
        """Test that disconnection resets handshake state."""
        class MockLogger:
            def __init__(self):
                self.messages = []
            
            def log(self, message):
                self.messages.append(message)

        logger = MockLogger()
        manager = HandshakeManager(logger)
        
        # Complete handshake
        response_text = json.dumps({
            "action": "handshake",
            "status": "ok",
            "sessionId": "session-123",
        })
        manager.handle_server_response(response_text)
        assert manager.is_connected() is True
        
        # Simulate disconnection
        manager.reset()
        assert manager.is_connected() is False
        assert any("reset" in msg.lower() for msg in logger.messages)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
