"""
Session Management for iSCSI Target
Handles iSCSI sessions and connection state
"""
from typing import Dict, Optional
from enum import Enum
from utils.logger import logger


class SessionState(Enum):
    """iSCSI Session States"""
    FREE = "FREE"
    SECURITY_NEGOTIATION = "SECURITY_NEGOTIATION"
    LOGIN_NEGOTIATION = "LOGIN_NEGOTIATION"
    FULL_FEATURE = "FULL_FEATURE"
    LOGOUT_REQUESTED = "LOGOUT_REQUESTED"


class ISCSISession:
    """Represents an iSCSI session"""
    
    _session_counter = 0
    
    def __init__(self, initiator_name: str = None):
        ISCSISession._session_counter += 1
        self.session_id = ISCSISession._session_counter
        self.initiator_name = initiator_name
        self.target_name = "iqn.2025-01.com.iscsi:target"  # Default target name
        self.state = SessionState.FREE
        
        # Session parameters
        self.isid = None  # Initiator Session ID
        self.tsih = self.session_id  # Target Session Identifying Handle
        
        # Command sequencing
        self.cmdsn = 0  # Command Sequence Number
        self.expcmdsn = 1  # Expected Command Sequence Number
        self.maxcmdsn = 1  # Maximum Command Sequence Number
        
        # Connection parameters
        self.max_connections = 1
        self.initial_r2t = True
        self.immediate_data = True
        self.max_burst_length = 262144  # 256KB
        self.first_burst_length = 65536  # 64KB
        self.max_recv_data_segment_length = 8192
        
        logger.info(f"Session #{self.session_id} created")
    
    def transition_to(self, new_state: SessionState):
        """Transition session to a new state"""
        old_state = self.state
        self.state = new_state
        logger.debug(f"Session #{self.session_id}: {old_state.value} -> {new_state.value}")
    
    def increment_cmdsn(self):
        """Increment command sequence number"""
        self.cmdsn += 1
        return self.cmdsn
    
    def is_valid_cmdsn(self, cmdsn: int) -> bool:
        """Check if command sequence number is valid"""
        return self.expcmdsn <= cmdsn <= self.maxcmdsn
    
    def __str__(self):
        return (f"Session(id={self.session_id}, "
                f"initiator={self.initiator_name}, "
                f"state={self.state.value})")


class SessionManager:
    """Manages all iSCSI sessions"""
    
    def __init__(self):
        self.sessions: Dict[int, ISCSISession] = {}
        logger.info("Session Manager initialized")
    
    def create_session(self, initiator_name: str = None) -> ISCSISession:
        """Create a new session"""
        session = ISCSISession(initiator_name)
        self.sessions[session.session_id] = session
        logger.info(f"Created {session}")
        return session
    
    def get_session(self, session_id: int) -> Optional[ISCSISession]:
        """Get session by ID"""
        return self.sessions.get(session_id)
    
    def remove_session(self, session_id: int):
        """Remove a session"""
        if session_id in self.sessions:
            session = self.sessions[session_id]
            logger.info(f"Removing {session}")
            del self.sessions[session_id]
    
    def get_active_sessions(self) -> int:
        """Get count of active sessions"""
        return len(self.sessions)


# Global session manager
session_manager = SessionManager()