"""
SCSI Command Implementation with AMQP Integration
Implements basic SCSI commands: INQUIRY, READ, WRITE, TEST UNIT READY
"""
import struct
from protocol.iscsi_pdu import ISCSIPDUHeader, ISCSIOpCode
from storage.disk_backend import storage_backend
from amqp.command_queue import amqp_manager, CommandType
from utils.logger import logger


class SCSIOpCode:
    """SCSI Command Operation Codes"""
    TEST_UNIT_READY = 0x00
    INQUIRY = 0x12
    READ_CAPACITY_10 = 0x25
    READ_10 = 0x28
    WRITE_10 = 0x2A
    READ_16 = 0x88
    WRITE_16 = 0x8A


class SCSIStatus:
    """SCSI Status Codes"""
    GOOD = 0x00
    CHECK_CONDITION = 0x02
    BUSY = 0x08


class SCSICommandHandler:
    """Handles SCSI commands with AMQP integration"""
    
    def __init__(self, connection_handler):
        self.connection = connection_handler
        self.session = connection_handler.session
    
    def handle_scsi_command(self, pdu_header: ISCSIPDUHeader, data_segment: bytes):
        """Process SCSI command PDU and route to AMQP queues"""
        logger.info(f"Connection #{self.connection.connection_id} processing SCSI_COMMAND")
        
        # Extract LUN (bytes 8-15 of PDU header)
        lun = pdu_header.lun
        
        # Extract CDB (Command Descriptor Block) from data segment
        if len(data_segment) < 16:
            logger.error("SCSI command data too short")
            return
        
        cdb = data_segment[:16]
        scsi_opcode = cdb[0]
        
        logger.debug(f"SCSI Command: opcode=0x{scsi_opcode:02x}, LUN={lun}")
        
        # Classify command and submit to appropriate queue
        if scsi_opcode == SCSIOpCode.READ_10 or scsi_opcode == SCSIOpCode.READ_16:
            # READ commands go to READ queue
            amqp_manager.submit_command(
                CommandType.READ,
                self._handle_read_10,
                self.connection.connection_id,
                pdu_header, lun, cdb
            )
        elif scsi_opcode == SCSIOpCode.WRITE_10 or scsi_opcode == SCSIOpCode.WRITE_16:
            # WRITE commands go to WRITE queue
            amqp_manager.submit_command(
                CommandType.WRITE,
                self._handle_write_10,
                self.connection.connection_id,
                pdu_header, lun, cdb, data_segment[16:]
            )
        else:
            # Admin commands (INQUIRY, TEST_UNIT_READY, etc.) go to ADMIN queue
            amqp_manager.submit_command(
                CommandType.ADMIN,
                self._dispatch_admin_command,
                self.connection.connection_id,
                pdu_header, lun, cdb, scsi_opcode
            )
    
    def _dispatch_admin_command(self, pdu_header: ISCSIPDUHeader, lun: int, cdb: bytes, scsi_opcode: int):
        """Dispatch admin commands"""
        if scsi_opcode == SCSIOpCode.TEST_UNIT_READY:
            self._handle_test_unit_ready(pdu_header, lun, cdb)
        elif scsi_opcode == SCSIOpCode.INQUIRY:
            self._handle_inquiry(pdu_header, lun, cdb)
        elif scsi_opcode == SCSIOpCode.READ_CAPACITY_10:
            self._handle_read_capacity_10(pdu_header, lun, cdb)
        else:
            logger.warning(f"Unsupported SCSI command: 0x{scsi_opcode:02x}")
            self._send_scsi_response(pdu_header, SCSIStatus.CHECK_CONDITION)
    
    def _handle_test_unit_ready(self, request_header: ISCSIPDUHeader, lun: int, cdb: bytes):
        """Handle TEST UNIT READY command"""
        logger.info("SCSI: TEST_UNIT_READY")
        
        # Check if LUN exists
        disk = storage_backend.get_disk(lun)
        
        if disk and disk.is_open:
            status = SCSIStatus.GOOD
        else:
            status = SCSIStatus.CHECK_CONDITION
        
        self._send_scsi_response(request_header, status)
    
    def _handle_inquiry(self, request_header: ISCSIPDUHeader, lun: int, cdb: bytes):
        """Handle INQUIRY command"""
        logger.info("SCSI: INQUIRY")
        
        # Build INQUIRY data (Standard INQUIRY data format)
        inquiry_data = bytearray(96)
        
        # Byte 0: Peripheral Device Type (0x00 = Direct Access Block Device)
        inquiry_data[0] = 0x00
        
        # Byte 1: RMB (Removable Media Bit) = 0
        inquiry_data[1] = 0x00
        
        # Byte 2: Version (0x05 = SPC-3)
        inquiry_data[2] = 0x05
        
        # Byte 3: Response Data Format (0x02)
        inquiry_data[3] = 0x02
        
        # Byte 4: Additional Length
        inquiry_data[4] = 91  # Total length - 5
        
        # Bytes 8-15: Vendor ID (8 bytes, ASCII, left-aligned, space-padded)
        vendor = b'ISCSI   '
        inquiry_data[8:16] = vendor
        
        # Bytes 16-31: Product ID (16 bytes, ASCII, left-aligned, space-padded)
        product = b'Virtual Disk    '
        inquiry_data[16:32] = product
        
        # Bytes 32-35: Product Revision (4 bytes, ASCII)
        revision = b'1.0 '
        inquiry_data[32:36] = revision
        
        # Send SCSI Data-In
        self._send_scsi_data_in(request_header, bytes(inquiry_data))
        
        # Send SCSI Response
        self._send_scsi_response(request_header, SCSIStatus.GOOD)
    
    def _handle_read_capacity_10(self, request_header: ISCSIPDUHeader, lun: int, cdb: bytes):
        """Handle READ CAPACITY (10) command"""
        logger.info("SCSI: READ_CAPACITY_10")
        
        disk = storage_backend.get_disk(lun)
        
        if not disk or not disk.is_open:
            self._send_scsi_response(request_header, SCSIStatus.CHECK_CONDITION)
            return
        
        num_blocks, block_size = disk.get_capacity()
        
        # READ CAPACITY (10) response format (8 bytes)
        response = struct.pack('>II', num_blocks - 1, block_size)
        
        logger.info(f"Capacity: {num_blocks} blocks, {block_size} bytes/block")
        
        # Send SCSI Data-In
        self._send_scsi_data_in(request_header, response)
        
        # Send SCSI Response
        self._send_scsi_response(request_header, SCSIStatus.GOOD)
    
    def _handle_read_10(self, request_header: ISCSIPDUHeader, lun: int, cdb: bytes):
        """Handle READ (10) command - Processed in READ queue"""
        # Extract parameters from CDB
        lba = struct.unpack('>I', cdb[2:6])[0]
        transfer_length = struct.unpack('>H', cdb[7:9])[0]
        
        logger.info(f"SCSI: READ_10 LBA={lba}, blocks={transfer_length}")
        
        disk = storage_backend.get_disk(lun)
        
        if not disk or not disk.is_open:
            self._send_scsi_response(request_header, SCSIStatus.CHECK_CONDITION)
            return
        
        try:
            # Read data from disk
            data = disk.read_blocks(lba, transfer_length)
            
            # Send SCSI Data-In
            self._send_scsi_data_in(request_header, data)
            
            # Send SCSI Response
            self._send_scsi_response(request_header, SCSIStatus.GOOD)
            
        except Exception as e:
            logger.error(f"READ_10 error: {e}")
            self._send_scsi_response(request_header, SCSIStatus.CHECK_CONDITION)
    
    def _handle_write_10(self, request_header: ISCSIPDUHeader, lun: int, cdb: bytes, write_data: bytes):
        """Handle WRITE (10) command - Processed in WRITE queue"""
        # Extract parameters from CDB
        lba = struct.unpack('>I', cdb[2:6])[0]
        transfer_length = struct.unpack('>H', cdb[7:9])[0]
        
        logger.info(f"SCSI: WRITE_10 LBA={lba}, blocks={transfer_length}")
        
        disk = storage_backend.get_disk(lun)
        
        if not disk or not disk.is_open:
            self._send_scsi_response(request_header, SCSIStatus.CHECK_CONDITION)
            return
        
        try:
            # Write data to disk
            disk.write_blocks(lba, write_data)
            
            # Send SCSI Response
            self._send_scsi_response(request_header, SCSIStatus.GOOD)
            
        except Exception as e:
            logger.error(f"WRITE_10 error: {e}")
            self._send_scsi_response(request_header, SCSIStatus.CHECK_CONDITION)
    
    def _send_scsi_data_in(self, request_header: ISCSIPDUHeader, data: bytes):
        """Send SCSI Data-In PDU"""
        response_header = ISCSIPDUHeader()
        response_header.opcode = ISCSIOpCode.SCSI_DATA_IN
        response_header.final = True
        response_header.flags = 0x80  # F bit
        response_header.initiator_task_tag = request_header.initiator_task_tag
        response_header.target_transfer_tag = 0xffffffff
        response_header.statsn = self.connection.login_handler.statsn
        response_header.expcmdsn = self.session.expcmdsn
        response_header.maxcmdsn = self.session.maxcmdsn
        response_header.data_segment_length = len(data)
        
        self.connection.send_pdu(response_header, data)
        logger.debug(f"Sent SCSI_DATA_IN ({len(data)} bytes)")
    
    def _send_scsi_response(self, request_header: ISCSIPDUHeader, status: int):
        """Send SCSI Response PDU"""
        response_header = ISCSIPDUHeader()
        response_header.opcode = ISCSIOpCode.SCSI_RESPONSE
        response_header.final = True
        response_header.flags = 0x80  # F bit
        response_header.initiator_task_tag = request_header.initiator_task_tag
        response_header.statsn = self.connection.login_handler.statsn
        self.connection.login_handler.statsn += 1
        response_header.expcmdsn = self.session.expcmdsn
        response_header.maxcmdsn = self.session.maxcmdsn
        
        # Response data (simplified)
        response_data = bytearray(48)
        response_data[0] = status  # SCSI status
        
        response_header.data_segment_length = len(response_data)
        
        self.connection.send_pdu(response_header, bytes(response_data))
        logger.debug(f"Sent SCSI_RESPONSE (status={status})")