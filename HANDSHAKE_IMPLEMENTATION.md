# Handshake Message Implementation (SCRUM-46)

## Overview
This document describes the implementation of the handshake message feature for the IoT Device Management Client. The handshake mechanism establishes an initial communication contract between the client and server after WebSocket connection succeeds.

## Features Implemented

### 1. Handshake Message Structure
The handshake message is a JSON-based command sent after WebSocket connection:

```json
{
  "action": "handshake",
  "timestamp": "2026-03-27T12:00:00Z",
  "clientId": "iot-client-001",
  "capabilities": ["ping", "subscribe", "echo", "handshake"],
  "token": "optional-auth-token"
}
```

**Fields:**
- `action`: Always "handshake" for identification
- `timestamp`: ISO 8601 formatted timestamp of handshake
- `clientId`: Unique identifier for the client (configurable)
- `capabilities`: List of supported command types
- `token`: Optional authentication token (can be empty)

### 2. Auto-Send Logic
- **Automatic Trigger**: Handshake is automatically sent immediately after successful WebSocket connection
- **Toggle Option**: Can be disabled via "Auto-send handshake on connect" checkbox in UI
- **Manual Trigger**: "Send Handshake Now" button allows manual sending anytime
- **Connection Requirement**: Handshake can only be sent when WebSocket is connected

### 3. Default Commands Integration
Handshake is added as the first command in the default commands list:

```python
DEFAULT_COMMANDS = [
    {
        "name": "Handshake",
        "payload": {
            "action": "handshake",
            "clientId": "iot-client-001",
            "capabilities": ["ping", "subscribe", "echo", "handshake"],
            "token": "",
        },
    },
    # ... other commands
]
```

### 4. Message Validation
Before sending, all handshake messages are validated:

**Validation Checks:**
1. Payload must be a dictionary
2. `action` field must equal "handshake"
3. `clientId` must be non-empty string
4. `capabilities` must be a non-empty list

**Server Response Validation:**
1. Response must be JSON
2. Must contain `status` field
3. Status must be "ok" or "success"
4. If validation fails, detailed error message is logged

### 5. UI Logging Integration
All handshake activities are logged with timestamps in the log panel:

**Logged Events:**
```
[2026-03-27 14:23:45] Sending handshake message...
[2026-03-27 14:23:45] Handshake payload: {
  "action": "handshake",
  "timestamp": "2026-03-27T14:23:45.123456",
  "clientId": "iot-client-001",
  "capabilities": [...],
  "token": "..."
}
[2026-03-27 14:23:46] Received handshake response from server:
[2026-03-27 14:23:46] Response: {
  "action": "handshake",
  "status": "ok",
  "sessionId": "session-abc123",
  "capabilities": [...]
}
[2026-03-27 14:23:46] Handshake completed successfully. Session ID: session-abc123
[2026-03-27 14:23:46] Connection state: {...}
```

### 6. Server Response Handling
When server responds with a handshake response:

1. **Parsing**: Raw text is parsed as JSON
2. **Identification**: Response is checked for `action == "handshake"`
3. **Validation**: Server response format is validated
4. **State Update**: Connection state is updated with:
   - `is_handshake_complete`: Set to True
   - `session_id`: Captured from response
   - `server_capabilities`: List of capabilities supported by server
   - `handshake_timestamp`: ISO timestamp of completion
5. **Logging**: Response details are logged
6. **Callback**: Optional callback is triggered with response data

### 7. State Management
Connection state is maintained via the `ConnectionState` class:

```python
{
    "is_handshake_complete": True,
    "handshake_timestamp": "2026-03-27T14:23:46.123456",
    "session_id": "session-abc123",
    "server_capabilities": ["ping", "subscribe", "echo"]
}
```

**State Transitions:**
- **Initial**: `is_handshake_complete = False`
- **After Connection**: Handshake is auto-sent if enabled
- **After Successful Response**: `is_handshake_complete = True`
- **After Disconnection**: State is reset

### 8. Configuration Support
Configuration is managed by `HandshakeConfig` class and supports dynamic field updates:

```python
config.update(
    client_id="custom-client-123",
    token="auth-token-xyz",
    auto_send_enabled=True,
    max_retries=3,
    retry_delay_seconds=2
)
```

**UI Configuration Fields:**
- **Client ID**: Text input with default "iot-client-001"
- **Authentication Token**: Password field (masked)
- **Auto-send on Connect**: Checkbox (enabled by default)

Changes are applied before sending and persisted in memory for the session.

## Architecture

### New Files Created

1. **`config.py`**
   - `HandshakeConfig`: Manages handshake configuration
   - `ConnectionState`: Tracks connection state after handshake
   - Provides validation and dynamic field updates

2. **`handshake_manager.py`**
   - `HandshakeValidator`: Validates payloads and responses
   - `HandshakeManager`: Orchestrates handshake lifecycle
   - Handles validation, sending, retry logic, and state management

### Modified Files

1. **`utilities.py`**
   - Added Handshake to `DEFAULT_COMMANDS` list (first position)

2. **`ws_client.py`**
   - Added `on_open` callback parameter to `WebSocketManager.__init__`
   - Modified `_on_open` to call callback after connection established

3. **`ui.py`**
   - Added imports: `HandshakeManager`, `HandshakeConfig`
   - Added UI variables: `client_id_var`, `token_var`, `auto_handshake_var`
   - Initialized `HandshakeManager` instance
   - Passed `on_open` callback to `WebSocketManager`
   - Added `_build_handshake_config_section()` method
   - Updated grid layout to accommodate new section
   - Implemented:
     - `_on_websocket_open()`: Triggers auto-send if enabled
     - `_on_handshake_complete()`: Callback for successful handshake
     - `_send_handshake_manual()`: Manual handshake send
     - Updated `_handle_ws_message()`: Intercepts handshake responses
     - Updated `_handle_ws_status_change()`: Resets state on disconnect

## Configuration Structure

### Default Configuration
```python
HandshakeConfig {
    client_id: "iot-client-001",
    capabilities: ["ping", "subscribe", "echo", "handshake"],
    token: "",
    auto_send_enabled: True,
    max_retries: 3,
    retry_delay_seconds: 2
}
```

### Runtime Updates
Users can update configuration via UI before connection:
- **Client ID**: Unique identifier for this device
- **Token**: Optional authentication credential
- **Auto-send**: Enable/disable automatic handshake on connection

## Logging Strategy

### Log Format
All logs include timestamps: `[YYYY-MM-DD HH:MM:SS] Message`

### Key Log Points

1. **Handshake Send**
   ```
   [2026-03-27 14:23:45] Sending handshake message...
   [2026-03-27 14:23:45] Handshake payload: {...}
   ```

2. **Validation Errors**
   ```
   [2026-03-27 14:23:45] Handshake validation failed: {error details}
   ```

3. **Server Response**
   ```
   [2026-03-27 14:23:46] Received handshake response from server:
   [2026-03-27 14:23:46] Response: {...}
   [2026-03-27 14:23:46] Handshake completed successfully. Session ID: {...}
   ```

4. **State Updates**
   ```
   [2026-03-27 14:23:46] Connection state: {...}
   ```

5. **Errors and Retries**
   ```
   [2026-03-27 14:23:46] Handshake send error: {error}
   [2026-03-27 14:23:48] Retrying handshake in 2 seconds (attempt 1/3)...
   ```

### Log Integration
- Uses existing `AppLogger` class for consistency
- Logs are displayed in real-time in the "Logs" panel
- All timestamps are generated at log time for accuracy
- Both successful and error paths are logged

## Error Handling & Retry Logic

### Validation Errors
- Payload is validated before sending
- If invalid, send is aborted and error is logged
- User is informed via log panel

### Server Response Errors
- Response must have `status: "ok"` or `status: "success"`
- If rejected, error message is logged with reason
- State is NOT updated if response invalid

### Network/Connection Errors
- If send fails (exception), error is logged
- Retry mechanism can be triggered manually or programmatically

### Retry Logic
```python
retry_attempt = 1
max_retries = 3
retry_delay = 2 seconds

# Exponential backoff
actual_delay = retry_delay * retry_attempt
# Retry 1: 2 seconds
# Retry 2: 4 seconds
# Retry 3: 6 seconds
```

**Retry Triggering:**
- Can be called manually via `retry_handshake()` method
- Automatically scheduled with thread-based delay
- Each retry logs its attempt number

### Graceful Degradation
- If handshake fails, WebSocket connection remains active
- User can retry manually via "Send Handshake Now" button
- Other commands (Ping, Subscribe) still work without handshake

## Backward Compatibility

### No Breaking Changes
- Existing command formats unchanged
- Existing APIs unchanged
- HTTP client unaffected
- Default commands list extended, not modified

### Interoperability
- Handshake integrates seamlessly with existing commands
- Can be disabled by unchecking "Auto-send" option
- Manual send only when needed
- Old servers that don't support handshake continue to work

## Testing

### Unit Tests (`test_handshake_unit.py`)
- Configuration initialization and validation
- Connection state management
- Payload creation and validation
- Server response validation
- Manager initialization and methods

### Integration Tests (`test_handshake_integration.py`)
- End-to-end handshake flow
- Validation prevents invalid sends
- Callback execution
- Auto-send logic
- State updates on response
- Reset functionality
- UI integration scenarios

**Run Tests:**
```bash
pytest test_handshake_unit.py -v
pytest test_handshake_integration.py -v
```

## Usage Guide

### For End Users

1. **Enable Auto-send** (default):
   - Check the "Auto-send handshake on connect" checkbox
   - When connecting, handshake is sent automatically

2. **Configure Client ID and Token**:
   - Enter unique Client ID in "Client ID" field
   - Enter authentication token in "Authentication Token" field
   - Changes apply to next handshake

3. **Manual Send**:
   - Click "Send Handshake Now" button to send manually
   - Useful for re-authentication or testing

4. **Monitor in Logs**:
   - View all handshake activity in the "Logs" panel
   - See timestamps, payload, responses, and state updates

### For Developers

1. **Access State**:
   ```python
   state = handshake_manager.get_state()
   is_connected = handshake_manager.is_connected()
   ```

2. **Update Config**:
   ```python
   handshake_manager.update_config(
       client_id="new-id",
       token="new-token"
   )
   ```

3. **Trigger Retry**:
   ```python
   handshake_manager.retry_handshake(send_function)
   ```

4. **Handle Callback**:
   ```python
   def on_handshake_complete(response):
       print(f"Session ID: {response['sessionId']}")
   
   manager = HandshakeManager(logger, on_handshake_complete=on_handshake_complete)
   ```

## Future Enhancements

1. **Persistent Configuration**: Save config to file/database
2. **Multiple Retry Strategies**: Configurable backoff curves
3. **Handshake Timeout**: Fail if no response within timeout
4. **Server Agreement Validation**: Verify mutual capability support
5. **Session Persistence**: Maintain session across reconnections
6. **Event Hooks**: More granular callbacks for different stages
7. **Metrics Collection**: Track handshake success/failure rates
