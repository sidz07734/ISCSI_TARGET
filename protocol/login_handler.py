"""
iSCSI Login/Logout Protocol Handler
Implements login negotiation and session establishment
"""
from protocol.iscsi_pdu import (
    ISCSIPDUHeader, ISCSIOpCode, LoginStage, 
    ISCSIStatus, ISCSI_HEADER_SIZE
)
from core.session import SessionState, session_manager
from utils.logger import logger
from typing import Dict, Tuple


class LoginParameters:
    """Parsed login parameters from text data"""
    
    def __init__(self):
        self.initiator_name = None
        self.target_name = None
        self.session_type = "Normal"  # Normal or Discovery
        self.auth_method = "None"
        self.header_digest = "None"
        self.data_digest = "None"
        self.max_recv_data_segment_length = 8192
        self.max_burst_length = 262144
        self.first_burst_length = 65536
        self.default_time_2_wait = 2
        self.default_time_2_retain = 20
        self.max_outstanding_r2t = 1
        self.initial_r2t = "Yes"
        self.immediate_data = "Yes"
    
    @staticmethod
    def parse_from_text(text_data: bytes) -> 'LoginParameters':
        """Parse login parameters from text data"""
        params = LoginParameters()
        
        try:
            text = text_data.decode('utf-8').strip('\x00')
            pairs = text.split('\x00')
            
            for pair in pairs:
                if '=' not in pair:
                    continue
                    
                key, value = pair.split('=', 1)
                key = key.strip()
                value = value.strip()
                
                if key == "InitiatorName":
                    params.initiator_name = value
                elif key == "TargetName":
                    params.target_name = value
                elif key == "SessionType":
                    params.session_type = value
                elif key == "AuthMethod":
                    params.auth_method = value
                elif key == "HeaderDigest":
                    params.header_digest = value
                elif key == "DataDigest":
                    params.data_digest = value
                elif key == "MaxRecvDataSegmentLength":
                    params.max_recv_data_segment_length = int(value)
                elif key == "MaxBurstLength":
                    params.max_burst_length = int(value)
                elif key == "FirstBurstLength":
                    params.first_burst_length = int(value)
                elif key == "DefaultTime2Wait":
                    params.default_time_2_wait = int(value)
                elif key == "DefaultTime2Retain":
                    params.default_time_2_retain = int(value)
                elif key == "MaxOutstandingR2T":
                    params.max_outstanding_r2t = int(value)
                elif key == "InitialR2T":
                    params.initial_r2t = value
                elif key == "ImmediateData":
                    params.immediate_data = value
                    
        except Exception as e:
            logger.error(f"Error parsing login parameters: {e}")
        
        return params
    
    def to_text(self) -> bytes:
        """Convert parameters to text format"""
        pairs = [
            f"TargetName={self.target_name}",
            f"AuthMethod={self.auth_method}",
            f"HeaderDigest={self.header_digest}",
            f"DataDigest={self.data_digest}",
            f"MaxRecvDataSegmentLength={self.max_recv_data_segment_length}",
            f"MaxBurstLength={self.max_burst_length}",
            f"FirstBurstLength={self.first_burst_length}",
            f"DefaultTime2Wait={self.default_time_2_wait}",
            f"DefaultTime2Retain={self.default_time_2_retain}",
            f"MaxOutstandingR2T={self.max_outstanding_r2t}",
            f"InitialR2T={self.initial_r2t}",
            f"ImmediateData={self.immediate_data}",
        ]
        
        text = '\x00'.join(pairs) + '\x00'
        return text.encode('utf-8')


class LoginHandler:
    """Handles iSCSI login process"""
    
    def __init__(self, connection_handler):
        self.connection = connection_handler
        self.session = None
        self.current_stage = LoginStage.SECURITY_NEGOTIATION
        self.next_stage = LoginStage.LOGIN_OPERATIONAL_NEGOTIATION
        self.isid = 0
        self.tsih = 0
        self.cid = 0  # Connection ID
        self.statsn = 0
        
    def handle_login_request(self, pdu_header: ISCSIPDUHeader, data_segment: bytes):
        """Process login request PDU"""
        logger.info(f"Connection #{self.connection.connection_id} processing LOGIN_REQUEST")
        
        # Extract login request fields
        transit = bool(pdu_header.flags & 0x80)
        cont = bool(pdu_header.flags & 0x40)
        current_stage = (pdu_header.flags >> 2) & 0x03
        next_stage = pdu_header.flags & 0x03
        
        logger.debug(f"Login: Transit={transit}, Continue={cont}, "
                    f"CSG={current_stage}, NSG={next_stage}")
        
        # Parse login parameters
        params = LoginParameters.parse_from_text(data_segment[:pdu_header.data_segment_length])
        
        logger.info(f"Initiator: {params.initiator_name}")
        logger.info(f"Target: {params.target_name}")
        logger.info(f"SessionType: {params.session_type}")
        
        # Create or get session
        if self.tsih == 0:  # New session
            self.session = session_manager.create_session(params.initiator_name)
            self.session.target_name = params.target_name or "iqn.2025-01.com.iscsi:target"
            self.tsih = self.session.tsih
            self.connection.session = self.session
            
            logger.info(f"Created new session TSIH={self.tsih}")
        
        # Process based on current stage
        if current_stage == LoginStage.SECURITY_NEGOTIATION:
            status = self._handle_security_negotiation(params, transit)
        elif current_stage == LoginStage.LOGIN_OPERATIONAL_NEGOTIATION:
            status = self._handle_operational_negotiation(params, transit)
        else:
            status = ISCSIStatus.INITIATOR_ERROR
        
        # Send login response
        self._send_login_response(pdu_header, params, status, transit, next_stage)
        
        # Update session state if login complete
        if transit and next_stage == LoginStage.FULL_FEATURE_PHASE and status == ISCSIStatus.SUCCESS:
            self.session.transition_to(SessionState.FULL_FEATURE)
            logger.info(f"Session #{self.session.session_id} entered FULL_FEATURE phase")
    
    def _handle_security_negotiation(self, params: LoginParameters, transit: bool) -> int:
        """Handle security negotiation stage"""
        # We only support AuthMethod=None for now
        if params.auth_method == "None":
            logger.info("Security negotiation: AuthMethod=None (accepted)")
            return ISCSIStatus.SUCCESS
        else:
            logger.warning(f"Security negotiation: AuthMethod={params.auth_method} (rejected)")
            return ISCSIStatus.AUTHENTICATION_FAILURE
    
    def _handle_operational_negotiation(self, params: LoginParameters, transit: bool) -> int:
        """Handle operational parameter negotiation stage"""
        logger.info("Operational negotiation in progress")
        
        # Accept all operational parameters (simplified for now)
        if self.session:
            self.session.max_recv_data_segment_length = params.max_recv_data_segment_length
            self.session.max_burst_length = params.max_burst_length
            self.session.first_burst_length = params.first_burst_length
        
        return ISCSIStatus.SUCCESS
    
    def _send_login_response(self, request_header: ISCSIPDUHeader, 
                            params: LoginParameters, status: int,
                            transit: bool, next_stage: int):
        """Send login response PDU"""
        response_header = ISCSIPDUHeader()
        response_header.opcode = ISCSIOpCode.LOGIN_RESPONSE
        response_header.final = True
        response_header.flags = 0
        
        # Set Transit and NSG if transitioning
        if transit and status == ISCSIStatus.SUCCESS:
            response_header.flags |= 0x80  # Transit bit
            response_header.flags |= (next_stage & 0x03)  # Next stage
            
            # Set current stage in response
            if next_stage == LoginStage.LOGIN_OPERATIONAL_NEGOTIATION:
                response_header.flags |= (LoginStage.SECURITY_NEGOTIATION << 2)
            elif next_stage == LoginStage.FULL_FEATURE_PHASE:
                response_header.flags |= (LoginStage.LOGIN_OPERATIONAL_NEGOTIATION << 2)
        else:
            # Stay in current stage
            current_stage = (request_header.flags >> 2) & 0x03
            response_header.flags |= (current_stage << 2)
        
        response_header.initiator_task_tag = request_header.initiator_task_tag
        response_header.statsn = self.statsn
        self.statsn += 1
        response_header.expcmdsn = self.session.expcmdsn if self.session else 1
        response_header.maxcmdsn = self.session.maxcmdsn if self.session else 1
        
        # Set status class and detail
        response_header.flags |= ((status & 0x03) << 0)  # Status detail in byte 36-39
        
        # TSIH (Target Session Identifying Handle)
        # For login response, put TSIH in bytes 14-15
        tsih_bytes = self.tsih.to_bytes(2, 'big')
        
        # Prepare response data
        response_params = LoginParameters()
        response_params.target_name = params.target_name or "iqn.2025-01.com.iscsi:target"
        response_params.auth_method = "None"
        response_params.header_digest = "None"
        response_params.data_digest = "None"
        
        response_data = response_params.to_text()
        response_header.data_segment_length = len(response_data)
        
        # Send response
        self.connection.send_pdu(response_header, response_data)
        logger.info(f"Sent LOGIN_RESPONSE: status={status}, TSIH={self.tsih}")
    
    def handle_logout_request(self, pdu_header: ISCSIPDUHeader, data_segment: bytes):
        """Process logout request PDU"""
        logger.info(f"Connection #{self.connection.connection_id} processing LOGOUT_REQUEST")
        
        # Send logout response
        response_header = ISCSIPDUHeader()
        response_header.opcode = ISCSIOpCode.LOGOUT_RESPONSE
        response_header.final = True
        response_header.flags = 0x80
        response_header.initiator_task_tag = pdu_header.initiator_task_tag
        response_header.statsn = self.statsn
        self.statsn += 1
        response_header.expcmdsn = self.session.expcmdsn if self.session else 1
        response_header.maxcmdsn = self.session.maxcmdsn if self.session else 1
        
        self.connection.send_pdu(response_header)
        logger.info("Sent LOGOUT_RESPONSE")
        
        # Clean up session
        if self.session:
            session_manager.remove_session(self.session.session_id)
            self.session = None
        
        # Close connection
        self.connection.close()