"""
Test iSCSI PDU parsing
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from protocol.iscsi_pdu import ISCSIPDUHeader, ISCSIOpCode, ISCSI_HEADER_SIZE


def test_pdu_header_creation():
    """Test creating and serializing PDU header"""
    print("=" * 60)
    print("iSCSI PDU Header Test")
    print("=" * 60)
    
    # Create a login request PDU header
    header = ISCSIPDUHeader()
    header.opcode = ISCSIOpCode.LOGIN_REQUEST
    header.immediate = True
    header.final = True
    header.initiator_task_tag = 0x12345678
    header.cmdsn = 1
    header.expstatsn = 0
    
    print(f"\nOriginal Header: {header}")
    print(f"  Opcode: {ISCSIOpCode(header.opcode).name}")
    print(f"  Immediate: {header.immediate}")
    print(f"  Final: {header.final}")
    print(f"  Task Tag: 0x{header.initiator_task_tag:08x}")
    
    # Serialize to bytes
    header_bytes = header.to_bytes()
    print(f"\nSerialized to {len(header_bytes)} bytes")
    print(f"First 16 bytes (hex): {header_bytes[:16].hex()}")
    
    # Parse back from bytes
    parsed_header = ISCSIPDUHeader.from_bytes(header_bytes)
    print(f"\nParsed Header: {parsed_header}")
    print(f"  Opcode: {ISCSIOpCode(parsed_header.opcode).name}")
    print(f"  Immediate: {parsed_header.immediate}")
    print(f"  Final: {parsed_header.final}")
    print(f"  Task Tag: 0x{parsed_header.initiator_task_tag:08x}")
    
    # Verify
    if (header.opcode == parsed_header.opcode and
        header.immediate == parsed_header.immediate and
        header.final == parsed_header.final and
        header.initiator_task_tag == parsed_header.initiator_task_tag):
        print("\n✓ PDU serialization/parsing test PASSED!")
    else:
        print("\n✗ PDU serialization/parsing test FAILED!")


if __name__ == '__main__':
    test_pdu_header_creation()