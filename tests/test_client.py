"""
Simple TCP Test Client
Tests basic connectivity to the iSCSI Target Server
"""
import socket
import time


def test_connection():
    """Test TCP connection to server"""
    print("=" * 60)
    print("iSCSI Target Server - TCP Test Client")
    print("=" * 60)
    
    host = '127.0.0.1'
    port = 3260
    
    try:
        # Create socket
        print(f"\nConnecting to {host}:{port}...")
        client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        client.connect((host, port))
        print("✓ Connected successfully!")
        
        # Send test message
        message = b"Hello iSCSI Target!"
        print(f"\nSending: {message.decode()}")
        client.sendall(message)
        
        # Receive response
        response = client.recv(8192)
        print(f"Received: {response.decode()}")
        
        # Wait a bit
        time.sleep(1)
        
        # Close connection
        client.close()
        print("\n✓ Connection closed")
        print("\nTest completed successfully!")
        
    except ConnectionRefusedError:
        print("✗ Connection refused. Is the server running?")
    except Exception as e:
        print(f"✗ Error: {e}")


if __name__ == '__main__':
    test_connection()