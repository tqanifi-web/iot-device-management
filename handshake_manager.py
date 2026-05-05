"""
Handshake message manager for IoT Device Management Client.
Handles handshake creation, validation, sending, and response processing.
"""
import json
import threading
import time
from datetime import datetime
from typing import Any, Callable, Dict, Optional

from config import HandshakeConfig, ConnectionState


class HandshakeValidator:
    """Validates handshake messages before transmission."""

    @staticmethod
    def validate_handshake_payload(payload: Dict[str, Any]) -> tuple[bool, Optional[str]]:
        """Validate handshake message payload.
        
        Args:
            payload: Handshake message to validate
            
        Returns:
            tuple: (is_valid, error_message)
        """
        if not isinstance(payload, dict):
            return False, "Handshake payload must be a dictionary"

        if "action" not in payload or payload["action"] != "handshake":
            return False, "Payload must have action='handshake'"

        if "clientId" not in payload or not payload["clientId"]:
            return False, "Payload must contain non-empty clientId"

        if "capabilities" not in payload or not isinstance(payload["capabilities"], list):
            return False, "Payload must contain capabilities as a list"

        if not payload["capabilities"]:
            return False, "Capabilities list cannot be empty"

        return True, None

    @staticmethod
    def validate_server_response(response: Dict[str, Any]) -> tuple[bool, Optional[str]]:
        """Validate server's handshake response.
        
        Args:
            response: Server response to validate
            
        Returns:
            tuple: (is_valid, error_message)
        """
        if not isinstance(response, dict):
            return False, "Server response must be a dictionary"

        if "status" not in response:
            return False, "Server response must contain status field"

        status = response.get("status", "").lower()
        if status not in ["ok", "success"]:
            return False, f"Server handshake rejected: {response.get('message', 'Unknown error')}"

        return True, None


class HandshakeManager:
    """Manages handshake message lifecycle including sending, retries, and state updates."""

    def __init__(
        self,
        logger,
        config: Optional[HandshakeConfig] = None,
        on_handshake_complete: Optional[Callable[[Dict[str, Any]], None]] = None,
    ):
        """Initialize handshake manager.
        
        Args:
            logger: AppLogger instance for logging
            config: HandshakeConfig instance (creates default if None)
            on_handshake_complete: Callback when handshake completes
        """
        self.logger = logger
        self.config = config or HandshakeConfig()
        self.state = ConnectionState()
        self.on_handshake_complete = on_handshake_complete
        self.validator = HandshakeValidator()
        self._retry_count = 0
        self._handshake_in_progress = False

    def create_handshake_payload(self) -> Dict[str, Any]:
        """Create a handshake message payload.
        
        Returns:
            dict: Handshake message ready to send
        """
        payload = {
            "action": "handshake",
            "timestamp": datetime.now().isoformat(),
        }
        payload.update(self.config.to_dict())
        return payload

    def send_handshake(self, send_function: Callable[[Dict[str, Any]], None]) -> bool:
        """Send handshake message with validation.
        
        Args:
            send_function: Function to call to send the payload (e.g., ws_manager.send_json)
            
        Returns:
            bool: True if handshake was sent successfully
        """
        if self._handshake_in_progress:
            self.logger.log("Handshake is already in progress.")
            return False

        payload = self.create_handshake_payload()

        # Validate payload before sending
        is_valid, error_msg = self.validator.validate_handshake_payload(payload)
        if not is_valid:
            self.logger.log(f"Handshake validation failed: {error_msg}")
            return False

        self._handshake_in_progress = True
        self._retry_count = 0

        self.logger.log("Sending handshake message...")
        self.logger.log(f"Handshake payload: {json.dumps(payload, indent=2)}")

        try:
            send_function(payload)
            return True
        except Exception as exc:
            self.logger.log(f"Handshake send error: {exc}")
            self._handshake_in_progress = False
            return False

    def handle_server_response(self, response_text: str) -> bool:
        """Process server's handshake response.
        
        Args:
            response_text: Raw response text from server
            
        Returns:
            bool: True if response was a valid handshake response
        """
        try:
            response = json.loads(response_text)
        except json.JSONDecodeError:
            # Not a JSON response, not a handshake response
            return False

        # Check if this is a handshake response
        if response.get("action") != "handshake":
            return False

        self.logger.log("Received handshake response from server:")
        self.logger.log(f"Response: {json.dumps(response, indent=2)}")

        # Validate response
        is_valid, error_msg = self.validator.validate_server_response(response)
        if not is_valid:
            self.logger.log(f"Handshake response validation failed: {error_msg}")
            self._handshake_in_progress = False
            return True  # We consumed the response

        # Update state
        self.state.update_from_response(response)
        self.logger.log(
            f"Handshake completed successfully. Session ID: {self.state.session_id}"
        )
        self.logger.log(f"Connection state: {json.dumps(self.state.to_dict(), indent=2)}")

        self._handshake_in_progress = False

        if self.on_handshake_complete:
            self.on_handshake_complete(response)

        return True

    def retry_handshake(
        self, send_function: Callable[[Dict[str, Any]], None]
    ) -> bool:
        """Retry handshake with exponential backoff.
        
        Args:
            send_function: Function to call to send the payload
            
        Returns:
            bool: True if retry was attempted and sent
        """
        if self._retry_count >= self.config.max_retries:
            self.logger.log(
                f"Handshake max retries exceeded ({self.config.max_retries})"
            )
            self._handshake_in_progress = False
            return False

        self._retry_count += 1
        delay = self.config.retry_delay_seconds * self._retry_count

        self.logger.log(
            f"Retrying handshake in {delay} seconds (attempt {self._retry_count}/{self.config.max_retries})..."
        )

        def delayed_retry():
            time.sleep(delay)
            self.send_handshake(send_function)

        thread = threading.Thread(target=delayed_retry, daemon=True)
        thread.start()
        return True

    def is_connected(self) -> bool:
        """Check if handshake is complete and connection is valid.
        
        Returns:
            bool: True if handshake is complete
        """
        return self.state.is_handshake_complete

    def reset(self) -> None:
        """Reset handshake state for new connection."""
        self.state.reset()
        self._retry_count = 0
        self._handshake_in_progress = False
        self.logger.log("Handshake state reset.")

    def get_state(self) -> Dict[str, Any]:
        """Get current connection state.
        
        Returns:
            dict: Current connection state
        """
        return self.state.to_dict()

    def update_config(self, **kwargs) -> None:
        """Update handshake configuration.
        
        Args:
            **kwargs: Configuration fields to update
        """
        try:
            self.config.update(**kwargs)
            is_valid, error_msg = self.config.validate()
            if not is_valid:
                self.logger.log(f"Configuration validation failed: {error_msg}")
                return
            self.logger.log("Handshake configuration updated.")
        except ValueError as exc:
            self.logger.log(f"Configuration update error: {exc}")
