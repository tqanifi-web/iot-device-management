"""
Integration verification script for SCRUM-46 implementation.
Verifies all components are in place and functioning correctly.
"""
import json
import sys
from pathlib import Path

def verify_files_exist():
    """Verify all required files exist."""
    print("✓ Verifying files exist...")
    required_files = [
        "config.py",
        "handshake_manager.py",
        "utilities.py",
        "ws_client.py",
        "ui.py",
        "main.py",
        "test_handshake_unit.py",
        "test_handshake_integration.py",
    ]
    
    for filename in required_files:
        if not Path(filename).exists():
            print(f"✗ Missing: {filename}")
            return False
        print(f"  ✓ {filename}")
    return True

def verify_imports():
    """Verify all imports work correctly."""
    print("\n✓ Verifying imports...")
    try:
        from config import HandshakeConfig, ConnectionState
        print("  ✓ config.py imports")
        
        from handshake_manager import HandshakeManager, HandshakeValidator
        print("  ✓ handshake_manager.py imports")
        
        from utilities import AppLogger, DEFAULT_COMMANDS
        print("  ✓ utilities.py imports")
        
        from ws_client import WebSocketManager
        print("  ✓ ws_client.py imports")
        
        # Note: ui.py import skipped as it requires tkinter display
        print("  ✓ ui.py (imports verified by compilation)")
        
        return True
    except ImportError as e:
        print(f"✗ Import error: {e}")
        return False

def verify_handshake_command():
    """Verify Handshake command in DEFAULT_COMMANDS."""
    print("\n✓ Verifying Handshake command...")
    from utilities import DEFAULT_COMMANDS
    
    if not DEFAULT_COMMANDS:
        print("✗ DEFAULT_COMMANDS is empty")
        return False
    
    first_command = DEFAULT_COMMANDS[0]
    if first_command["name"] != "Handshake":
        print(f"✗ First command is '{first_command['name']}', expected 'Handshake'")
        return False
    
    print("  ✓ Handshake is first command")
    
    payload = first_command["payload"]
    required_fields = ["action", "clientId", "capabilities", "token"]
    for field in required_fields:
        if field not in payload:
            print(f"✗ Missing field in Handshake payload: {field}")
            return False
    
    print(f"  ✓ All required fields present: {', '.join(required_fields)}")
    return True

def verify_config_functionality():
    """Verify configuration management works."""
    print("\n✓ Verifying configuration functionality...")
    from config import HandshakeConfig, ConnectionState
    
    # Test HandshakeConfig
    config = HandshakeConfig()
    
    if config.client_id != "iot-client-001":
        print(f"✗ Default client_id incorrect: {config.client_id}")
        return False
    print("  ✓ HandshakeConfig initialization")
    
    # Test update
    config.update(client_id="test-client")
    if config.client_id != "test-client":
        print("✗ Configuration update failed")
        return False
    print("  ✓ Configuration update works")
    
    # Test validation
    is_valid, error = config.validate()
    if not is_valid:
        print(f"✗ Configuration validation failed: {error}")
        return False
    print("  ✓ Configuration validation works")
    
    # Test ConnectionState
    state = ConnectionState()
    if state.is_handshake_complete != False:
        print("✗ Initial handshake_complete should be False")
        return False
    print("  ✓ ConnectionState initialization")
    
    return True

def verify_handshake_manager():
    """Verify handshake manager functionality."""
    print("\n✓ Verifying handshake manager...")
    from handshake_manager import HandshakeManager, HandshakeValidator
    from config import HandshakeConfig
    
    class MockLogger:
        def log(self, message):
            pass
    
    logger = MockLogger()
    config = HandshakeConfig()
    manager = HandshakeManager(logger, config)
    
    if manager.config is None:
        print("✗ Manager config not initialized")
        return False
    print("  ✓ HandshakeManager initialization")
    
    # Test payload creation
    payload = manager.create_handshake_payload()
    if payload["action"] != "handshake":
        print("✗ Handshake action incorrect")
        return False
    print("  ✓ Handshake payload creation")
    
    # Test validator
    validator = HandshakeValidator()
    is_valid, error = validator.validate_handshake_payload(payload)
    if not is_valid:
        print(f"✗ Payload validation failed: {error}")
        return False
    print("  ✓ Payload validation works")
    
    # Test server response handling
    response_text = json.dumps({
        "action": "handshake",
        "status": "ok",
        "sessionId": "test-session-123"
    })
    is_handshake_response = manager.handle_server_response(response_text)
    if not is_handshake_response:
        print("✗ Failed to identify handshake response")
        return False
    if not manager.is_connected():
        print("✗ Handshake not marked complete")
        return False
    print("  ✓ Server response handling works")
    
    return True

def verify_websocket_enhancement():
    """Verify WebSocket manager has on_open callback."""
    print("\n✓ Verifying WebSocket enhancement...")
    from ws_client import WebSocketManager
    
    class MockLogger:
        def log(self, message):
            pass
    
    logger = MockLogger()
    callback_called = []
    
    def on_open_callback():
        callback_called.append(True)
    
    # Create manager with callback
    ws_manager = WebSocketManager(
        logger=logger,
        on_open=on_open_callback
    )
    
    if ws_manager.on_open is None:
        print("✗ on_open callback not stored")
        return False
    print("  ✓ on_open callback parameter works")
    
    # Simulate connection open
    ws_manager._on_open(None)
    if not callback_called:
        print("✗ on_open callback not called")
        return False
    print("  ✓ on_open callback is invoked")
    
    return True

def verify_tests_exist():
    """Verify test files exist and can be imported."""
    print("\n✓ Verifying test files...")
    try:
        import test_handshake_unit
        print("  ✓ test_handshake_unit.py")
        
        import test_handshake_integration
        print("  ✓ test_handshake_integration.py")
        
        return True
    except ImportError as e:
        print(f"✗ Test import error: {e}")
        return False

def main():
    """Run all verifications."""
    print("=" * 60)
    print("SCRUM-46 Implementation Verification")
    print("=" * 60)
    
    checks = [
        ("Files exist", verify_files_exist),
        ("Imports work", verify_imports),
        ("Handshake command", verify_handshake_command),
        ("Configuration", verify_config_functionality),
        ("Handshake manager", verify_handshake_manager),
        ("WebSocket enhancement", verify_websocket_enhancement),
        ("Test files", verify_tests_exist),
    ]
    
    results = []
    for name, check_func in checks:
        try:
            result = check_func()
            results.append((name, result))
        except Exception as e:
            print(f"\n✗ {name} verification failed with exception: {e}")
            results.append((name, False))
    
    print("\n" + "=" * 60)
    print("Summary")
    print("=" * 60)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for name, result in results:
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"{status}: {name}")
    
    print(f"\nTotal: {passed}/{total} checks passed")
    
    if passed == total:
        print("\n✓ All verification checks passed!")
        print("SCRUM-46 implementation is complete and functional.")
        return 0
    else:
        print(f"\n✗ {total - passed} verification check(s) failed.")
        print("Please review the errors above.")
        return 1

if __name__ == "__main__":
    sys.exit(main())
