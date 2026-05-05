"""
Configuration management for IoT Device Management Client.
Provides dynamic configuration for handshake and other features.
"""
from datetime import datetime
import json
from typing import Any, Dict, Optional


class HandshakeConfig:
    """Manages handshake configuration with dynamic field support."""

    def __init__(self):
        """Initialize handshake configuration with defaults."""
        self.client_id = "iot-client-001"
        self.capabilities = ["ping", "subscribe", "echo", "handshake"]
        self.token = ""
        self.auto_send_enabled = True
        self.max_retries = 3
        self.retry_delay_seconds = 2

    def to_dict(self) -> Dict[str, Any]:
        """Convert configuration to dictionary for handshake payload."""
        return {
            "clientId": self.client_id,
            "capabilities": self.capabilities,
            "token": self.token if self.token else None,
        }

    def update(self, **kwargs) -> None:
        """Update configuration fields dynamically."""
        allowed_fields = {
            "client_id",
            "capabilities",
            "token",
            "auto_send_enabled",
            "max_retries",
            "retry_delay_seconds",
        }
        for key, value in kwargs.items():
            if key in allowed_fields:
                setattr(self, key, value)
            else:
                raise ValueError(f"Unknown configuration field: {key}")

    def validate(self) -> tuple[bool, Optional[str]]:
        """Validate handshake configuration.
        
        Returns:
            tuple: (is_valid, error_message)
        """
        if not self.client_id or not self.client_id.strip():
            return False, "Client ID cannot be empty"

        if not isinstance(self.capabilities, list):
            return False, "Capabilities must be a list"

        if not self.capabilities:
            return False, "Capabilities list cannot be empty"

        if self.max_retries < 0:
            return False, "Max retries cannot be negative"

        if self.retry_delay_seconds < 0:
            return False, "Retry delay cannot be negative"

        return True, None


class ConnectionState:
    """Manages connection state and handshake response data."""

    def __init__(self):
        """Initialize connection state."""
        self.is_handshake_complete = False
        self.handshake_timestamp: Optional[str] = None
        self.server_response: Optional[Dict[str, Any]] = None
        self.server_capabilities: list = []
        self.session_id: Optional[str] = None

    def update_from_response(self, response: Dict[str, Any]) -> None:
        """Update state based on handshake server response.
        
        Args:
            response: Server's handshake response
        """
        self.server_response = response
        self.is_handshake_complete = response.get("status") == "ok"
        self.handshake_timestamp = datetime.now().isoformat()
        self.server_capabilities = response.get("capabilities", [])
        self.session_id = response.get("sessionId")

    def reset(self) -> None:
        """Reset connection state."""
        self.is_handshake_complete = False
        self.handshake_timestamp = None
        self.server_response = None
        self.server_capabilities = []
        self.session_id = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert state to dictionary for logging."""
        return {
            "is_handshake_complete": self.is_handshake_complete,
            "handshake_timestamp": self.handshake_timestamp,
            "session_id": self.session_id,
            "server_capabilities": self.server_capabilities,
        }
