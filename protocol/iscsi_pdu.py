"""
iSCSI PDU (Protocol Data Unit) definitions
Based on RFC 3720
"""
from enum import IntEnum
import struct


class ISCSIOpCode(IntEnum):
    """iSCSI Operation Codes"""
    # Initiator opcodes
    NOP_OUT = 0x00
    SCSI_COMMAND = 0x01
    SCSI_TASK_MGMT = 0x02
    LOGIN_REQUEST = 0x03
    TEXT_REQUEST = 0x04
    SCSI_DATA_OUT = 0x05
    LOGOUT_REQUEST = 0x06
    SNACK_REQUEST = 0x10
    
    # Target opcodes
    NOP_IN = 0x20
    SCSI_RESPONSE = 0x21
    SCSI_TASK_MGMT_RESPONSE = 0x22
    LOGIN_RESPONSE = 0x23
    TEXT_RESPONSE = 0x24
    SCSI_DATA_IN = 0x25
    LOGOUT_RESPONSE = 0x26
    R2T = 0x31
    ASYNC_MESSAGE = 0x32
    REJECT = 0x3f


class LoginStage(IntEnum):
    """iSCSI Login Stages"""
    SECURITY_NEGOTIATION = 0
    LOGIN_OPERATIONAL_NEGOTIATION = 1
    FULL_FEATURE_PHASE = 3


class ISCSIStatus(IntEnum):
    """iSCSI Status Codes"""
    SUCCESS = 0x00
    TARGET_MOVED_TEMPORARILY = 0x01
    TARGET_MOVED_PERMANENTLY = 0x02
    INITIATOR_ERROR = 0x02
    AUTHENTICATION_FAILURE = 0x03
    AUTHORIZATION_FAILURE = 0x04
    NOT_FOUND = 0x05
    TARGET_REMOVED = 0x06
    UNSUPPORTED_VERSION = 0x07
    TOO_MANY_CONNECTIONS = 0x08
    MISSING_PARAMETER = 0x09
    SESSION_TYPE_NOT_SUPPORTED = 0x0b
    SESSION_DOES_NOT_EXIST = 0x0c


# Constants
ISCSI_HEADER_SIZE = 48  # Basic Header Segment (BHS)
ISCSI_VERSION = 0x00  # iSCSI draft version 20


class ISCSIPDUHeader:
    """
    iSCSI PDU Header (48 bytes - Basic Header Segment)
    
    Structure:
    Byte 0: I bit (6) | Opcode (0-5)
    Byte 1: Flags (opcode specific)
    Bytes 2-3: Opcode specific
    Byte 4: TotalAHSLength
    Bytes 5-7: DataSegmentLength (24-bit big-endian)
    Bytes 8-15: LUN or opcode-specific
    Bytes 16-19: Initiator Task Tag
    Bytes 20-47: Opcode-specific fields
    """
    
    def __init__(self):
        self.opcode = 0
        self.immediate = False
        self.final = False
        self.flags = 0
        self.total_ahs_length = 0
        self.data_segment_length = 0
        self.lun = 0
        self.initiator_task_tag = 0
        self.target_transfer_tag = 0xffffffff
        self.cmdsn = 0
        self.expstatsn = 0
        self.statsn = 0
        self.expcmdsn = 0
        self.maxcmdsn = 0
        
    @classmethod
    def from_bytes(cls, data: bytes):
        """Parse PDU header from bytes"""
        if len(data) < ISCSI_HEADER_SIZE:
            raise ValueError(f"PDU header too short: {len(data)} bytes")
        
        header = cls()
        
        # Byte 0: I bit and Opcode
        byte0 = data[0]
        header.immediate = bool(byte0 & 0x40)
        header.opcode = byte0 & 0x3f
        
        # Byte 1: Flags
        header.flags = data[1]
        header.final = bool(data[1] & 0x80)
        
        # Bytes 4-7: TotalAHSLength and DataSegmentLength
        header.total_ahs_length = data[4]
        header.data_segment_length = struct.unpack('!I', b'\x00' + data[5:8])[0]
        
        # Bytes 8-15: LUN (64-bit)
        header.lun = struct.unpack('!Q', data[8:16])[0]
        
        # Bytes 16-19: Initiator Task Tag
        header.initiator_task_tag = struct.unpack('!I', data[16:20])[0]
        
        # Bytes 20-23: Target Transfer Tag (or other fields depending on opcode)
        header.target_transfer_tag = struct.unpack('!I', data[20:24])[0]
        
        # Bytes 24-27: StatSN or CmdSN
        header.statsn = struct.unpack('!I', data[24:28])[0]
        header.cmdsn = struct.unpack('!I', data[24:28])[0]
        
        # Bytes 28-31: ExpStatSN or ExpCmdSN
        header.expstatsn = struct.unpack('!I', data[28:32])[0]
        header.expcmdsn = struct.unpack('!I', data[28:32])[0]
        
        # Bytes 32-35: MaxCmdSN
        header.maxcmdsn = struct.unpack('!I', data[32:36])[0]
        
        return header
    
    def to_bytes(self) -> bytes:
        """Convert header to bytes"""
        header = bytearray(ISCSI_HEADER_SIZE)
        
        # Byte 0: I bit and Opcode
        header[0] = (int(self.immediate) << 6) | (self.opcode & 0x3f)
        
        # Byte 1: Flags
        header[1] = self.flags | (int(self.final) << 7)
        
        # Bytes 4-7: TotalAHSLength and DataSegmentLength
        header[4] = self.total_ahs_length
        ds_bytes = struct.pack('!I', self.data_segment_length)
        header[5:8] = ds_bytes[1:4]  # 24-bit big-endian
        
        # Bytes 8-15: LUN
        header[8:16] = struct.pack('!Q', self.lun)
        
        # Bytes 16-19: Initiator Task Tag
        header[16:20] = struct.pack('!I', self.initiator_task_tag)
        
        # Bytes 20-23: Target Transfer Tag
        header[20:24] = struct.pack('!I', self.target_transfer_tag)
        
        # Bytes 24-27: StatSN
        header[24:28] = struct.pack('!I', self.statsn)
        
        # Bytes 28-31: ExpCmdSN
        header[28:32] = struct.pack('!I', self.expcmdsn)
        
        # Bytes 32-35: MaxCmdSN
        header[32:36] = struct.pack('!I', self.maxcmdsn)
        
        return bytes(header)
    
    def __str__(self):
        """String representation for debugging"""
        return (f"ISCSIPDUHeader(opcode={hex(self.opcode)}, "
                f"immediate={self.immediate}, final={self.final}, "
                f"task_tag={self.initiator_task_tag})")