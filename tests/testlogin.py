"""
Test iSCSI Login/Logout
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import socket
from protocol.iscsi_pdu import ISCSIPDUHeader, ISCSIOpCode, LoginStage, ISCSI_HEADER_SIZE


def send_pdu(sock, pdu_header, data=b''):
    """Send PDU to server"""
    # Send header
    sock.sendall(pdu_header.to_bytes())
    
    # Send data with padding
    if data:
        padded_length = ((len(data) + 3) // 4) * 4
        padded_data = data + b'\x00' * (padded_length - len(data))
        sock.sendall(padded_data)


def recv_pdu(sock):
    """Receive PDU from server"""
    # Receive header
    header_data = b''
    while len(header_data) < ISCSI_HEADER_SIZE:
        chunk = sock.recv(ISCSI_HEADER_SIZE - len(header_data))
        if not chunk:
            return None, b''
        header_data += chunk
    
    pdu_header = ISCSIPDUHeader.from_bytes(header_data)
    
    # Receive data segment if present
    data_segment = b''
    if pdu_header.data_segment_length > 0:
        padded_length = ((pdu_header.data_segment_length + 3) // 4) * 4
        while len(data_segment) < padded_length:
            chunk = sock.recv(padded_length - len(data_segment))
            if not chunk:
                break
            data_segment += chunk
    
    return pdu_header, data_segment[:pdu_header.data_segment_length]


def test_login_logout():
    """Test complete login/logout sequence"""
    print("=" * 60)
    print("iSCSI Login/Logout Test")
    print("=" * 60)
    
    host = '127.0.0.1'
    port = 3260
    
    try:
        # Connect
        print(f"\n[1] Connecting to {host}:{port}...")
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.connect((host, port))
        print("✓ Connected")
        
        # Stage 1: Security Negotiation
        print("\n[2] Sending LOGIN_REQUEST (Security Negotiation)...")
        login_params = (
            "InitiatorName=iqn.2025-01.com.initiator:test\x00"
            "TargetName=iqn.2025-01.com.iscsi:target\x00"
            "SessionType=Normal\x00"
            "AuthMethod=None\x00"
        ).encode('utf-8')
        
        login_header = ISCSIPDUHeader()
        login_header.opcode = ISCSIOpCode.LOGIN_REQUEST
        login_header.immediate = True
        login_header.final = False
        login_header.flags = 0x80 | (LoginStage.SECURITY_NEGOTIATION << 2) | LoginStage.LOGIN_OPERATIONAL_NEGOTIATION
        login_header.initiator_task_tag = 1
        login_header.cmdsn = 1
        login_header.expstatsn = 0
        login_header.data_segment_length = len(login_params)
        
        send_pdu(sock, login_header, login_params)
        print("✓ Sent LOGIN_REQUEST (Security)")
        
        # Receive response
        response_header, response_data = recv_pdu(sock)
        if response_header and response_header.opcode == ISCSIOpCode.LOGIN_RESPONSE:
            print(f"✓ Received LOGIN_RESPONSE")
            print(f"  Transit: {bool(response_header.flags & 0x80)}")
            print(f"  Response data: {response_data[:50]}...")
        else:
            print("✗ Failed to receive valid LOGIN_RESPONSE")
            return
        
        # Stage 2: Operational Negotiation
        print("\n[3] Sending LOGIN_REQUEST (Operational Negotiation)...")
        login_params2 = (
            "InitiatorName=iqn.2025-01.com.initiator:test\x00"
            "TargetName=iqn.2025-01.com.iscsi:target\x00"
            "HeaderDigest=None\x00"
            "DataDigest=None\x00"
            "MaxRecvDataSegmentLength=8192\x00"
            "ImmediateData=Yes\x00"
            "InitialR2T=Yes\x00"
        ).encode('utf-8')
        
        login_header2 = ISCSIPDUHeader()
        login_header2.opcode = ISCSIOpCode.LOGIN_REQUEST
        login_header2.immediate = True
        login_header2.final = False
        login_header2.flags = 0x80 | (LoginStage.LOGIN_OPERATIONAL_NEGOTIATION << 2) | LoginStage.FULL_FEATURE_PHASE
        login_header2.initiator_task_tag = 2
        login_header2.cmdsn = 2
        login_header2.expstatsn = 1
        login_header2.data_segment_length = len(login_params2)
        
        send_pdu(sock, login_header2, login_params2)
        print("✓ Sent LOGIN_REQUEST (Operational)")
        
        # Receive response
        response_header2, response_data2 = recv_pdu(sock)
        if response_header2 and response_header2.opcode == ISCSIOpCode.LOGIN_RESPONSE:
            print(f"✓ Received LOGIN_RESPONSE")
            print(f"  Transit: {bool(response_header2.flags & 0x80)}")
            transit = bool(response_header2.flags & 0x80)
            if transit:
                print("✓ Session established - Full Feature Phase")
            else:
                print("⚠ Still in negotiation")
        
        # Logout
        print("\n[4] Sending LOGOUT_REQUEST...")
        logout_header = ISCSIPDUHeader()
        logout_header.opcode = ISCSIOpCode.LOGOUT_REQUEST
        logout_header.immediate = True
        logout_header.final = True
        logout_header.flags = 0x80
        logout_header.initiator_task_tag = 3
        logout_header.cmdsn = 3
        logout_header.expstatsn = 2
        
        send_pdu(sock, logout_header)
        print("✓ Sent LOGOUT_REQUEST")
        
        # Receive logout response
        response_header3, _ = recv_pdu(sock)
        if response_header3 and response_header3.opcode == ISCSIOpCode.LOGOUT_RESPONSE:
            print("✓ Received LOGOUT_RESPONSE")
        
        sock.close()
        print("\n✓ Test completed successfully!")
        
    except Exception as e:
        print(f"\n✗ Test failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    test_login_logout()