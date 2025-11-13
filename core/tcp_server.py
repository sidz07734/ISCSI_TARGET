"""
TCP Server - Foundation for iSCSI Target
Handles TCP connections and basic socket operations
"""
import socket
import threading
from typing import Dict, Optional
from utils.logger import logger
from protocol.iscsi_pdu import ISCSIPDUHeader, ISCSIOpCode, ISCSI_HEADER_SIZE


class ConnectionHandler:
    """Handles individual client connections"""
    
    def __init__(self, conn: socket.socket, addr: tuple, connection_id: int):
        self.conn = conn
        self.addr = addr
        self.connection_id = connection_id
        self.is_active = True
        self.thread = None
        self.session = None
        self.login_handler = None
        self.send_lock = threading.Lock()  # Lock for thread-safe sending
        
        logger.info(f"Connection #{connection_id} established from {addr[0]}:{addr[1]}")
    
    def start(self):
        """Start handling the connection in a separate thread"""
        from protocol.login_handler import LoginHandler
        self.login_handler = LoginHandler(self)
        
        self.thread = threading.Thread(target=self._handle_connection, daemon=True)
        self.thread.start()
    
    def _handle_connection(self):
        """Main connection handling loop"""
        try:
            while self.is_active:
                # Receive PDU header first (48 bytes)
                header_data = self._recv_exactly(ISCSI_HEADER_SIZE)
                
                if not header_data:
                    logger.debug(f"Connection #{self.connection_id} closed by client")
                    break
                
                # Parse PDU header
                try:
                    pdu_header = ISCSIPDUHeader.from_bytes(header_data)
                    logger.debug(f"Connection #{self.connection_id} received PDU: {pdu_header}")
                    
                    # Receive data segment if present
                    data_segment = b''
                    if pdu_header.data_segment_length > 0:
                        # Data segment length is padded to 4-byte boundary
                        padded_length = ((pdu_header.data_segment_length + 3) // 4) * 4
                        data_segment = self._recv_exactly(padded_length)
                        if not data_segment:
                            break
                    
                    # Process the PDU
                    self._process_pdu(pdu_header, data_segment)
                    
                except ValueError as e:
                    logger.error(f"Connection #{self.connection_id} PDU parse error: {e}")
                    break
                except Exception as e:
                    logger.error(f"Connection #{self.connection_id} processing error: {e}")
                    break
                
        except Exception as e:
            logger.error(f"Connection #{self.connection_id} error: {e}")
        finally:
            self.close()
    
    def _recv_exactly(self, num_bytes: int) -> bytes:
        """Receive exactly num_bytes from socket"""
        data = b''
        while len(data) < num_bytes and self.is_active:
            try:
                chunk = self.conn.recv(num_bytes - len(data))
                if not chunk:
                    return b''
                data += chunk
            except socket.error as e:
                logger.error(f"Connection #{self.connection_id} recv error: {e}")
                return b''
        return data
    
    def _process_pdu(self, pdu_header: ISCSIPDUHeader, data_segment: bytes):
        """Process received PDU"""
        opcode = pdu_header.opcode
        
        try:
            opcode_name = ISCSIOpCode(opcode).name
        except ValueError:
            opcode_name = f"UNKNOWN(0x{opcode:02x})"
        
        logger.debug(f"Connection #{self.connection_id} processing {opcode_name} PDU")
        
        # Route to appropriate handler
        if opcode == ISCSIOpCode.LOGIN_REQUEST:
            self.login_handler.handle_login_request(pdu_header, data_segment)
        elif opcode == ISCSIOpCode.LOGOUT_REQUEST:
            self.login_handler.handle_logout_request(pdu_header, data_segment)
        elif opcode == ISCSIOpCode.SCSI_COMMAND:
            # Import here to avoid circular dependency
            from scsi.scsi_commands import SCSICommandHandler
            scsi_handler = SCSICommandHandler(self)
            scsi_handler.handle_scsi_command(pdu_header, data_segment)
        elif opcode == ISCSIOpCode.NOP_OUT:
            self._handle_nop_out(pdu_header, data_segment)
        else:
            logger.warning(f"Unhandled opcode: {opcode_name}")
    
    def _handle_nop_out(self, pdu_header: ISCSIPDUHeader, data_segment: bytes):
        """Handle NOP-Out (ping) request"""
        logger.debug("Handling NOP-Out")
        
        # Send NOP-In response
        response_header = ISCSIPDUHeader()
        response_header.opcode = ISCSIOpCode.NOP_IN
        response_header.final = True
        response_header.initiator_task_tag = pdu_header.initiator_task_tag
        response_header.target_transfer_tag = 0xffffffff
        response_header.statsn = self.login_handler.statsn if self.login_handler else 0
        response_header.expcmdsn = self.session.expcmdsn if self.session else 1
        response_header.maxcmdsn = self.session.maxcmdsn if self.session else 1
        
        self.send_pdu(response_header, data_segment)
        logger.debug("Sent NOP-In response")
    
    def send_pdu(self, pdu_header: ISCSIPDUHeader, data: bytes = b''):
        """Send PDU to client - Thread safe"""
        if not self.is_active:
            return
        
        with self.send_lock:  # Ensure only one thread sends at a time
            try:
                # Send header
                self.conn.sendall(pdu_header.to_bytes())
                
                # Send data if present (with padding)
                if data:
                    # Pad data to 4-byte boundary
                    padded_length = ((len(data) + 3) // 4) * 4
                    padded_data = data + b'\x00' * (padded_length - len(data))
                    self.conn.sendall(padded_data)
                    
                logger.debug(f"Connection #{self.connection_id} sent PDU: {pdu_header}")
            except socket.error as e:
                logger.error(f"Connection #{self.connection_id} send error: {e}")
                self.close()
            except Exception as e:
                logger.error(f"Connection #{self.connection_id} unexpected send error: {e}")
                self.close()
    
    def close(self):
        """Close the connection"""
        if self.is_active:
            self.is_active = False
            try:
                self.conn.shutdown(socket.SHUT_RDWR)
            except:
                pass
            try:
                self.conn.close()
                logger.info(f"Connection #{self.connection_id} closed")
            except Exception as e:
                logger.error(f"Error closing connection #{self.connection_id}: {e}")


class TCPServer:
    """
    TCP Server for iSCSI Target
    Listens for incoming connections and manages client sessions
    """
    
    def __init__(self, host: str = '0.0.0.0', port: int = 3260):
        self.host = host
        self.port = port
        self.server_socket: Optional[socket.socket] = None
        self.is_running = False
        self.connections: Dict[int, ConnectionHandler] = {}
        self.connection_counter = 0
        self.accept_thread = None
        self.connections_lock = threading.Lock()
    
    def start(self):
        """Start the TCP server"""
        try:
            # Create TCP socket
            self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            
            # Set socket options
            self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
            
            # Set TCP no delay for lower latency
            self.server_socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            
            # Bind to address
            self.server_socket.bind((self.host, self.port))
            
            # Listen for connections (backlog of 100)
            self.server_socket.listen(100)
            
            self.is_running = True
            logger.info(f"iSCSI Target Server started on {self.host}:{self.port}")
            
            # Start accepting connections in a separate thread
            self.accept_thread = threading.Thread(target=self._accept_connections, daemon=True)
            self.accept_thread.start()
            
        except Exception as e:
            logger.critical(f"Failed to start server: {e}")
            raise
    
    def _accept_connections(self):
        """Accept incoming connections"""
        while self.is_running:
            try:
                # Accept new connection
                conn, addr = self.server_socket.accept()
                
                # Set socket options for the client connection
                conn.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
                conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                
                # Create connection handler
                with self.connections_lock:
                    self.connection_counter += 1
                    handler = ConnectionHandler(conn, addr, self.connection_counter)
                    self.connections[self.connection_counter] = handler
                
                # Start handling the connection
                handler.start()
                
            except Exception as e:
                if self.is_running:
                    logger.error(f"Error accepting connection: {e}")
    
    def stop(self):
        """Stop the TCP server"""
        logger.info("Shutting down iSCSI Target Server...")
        self.is_running = False
        
        # Close all active connections
        with self.connections_lock:
            for conn_id, handler in list(self.connections.items()):
                handler.close()
        
        # Close server socket
        if self.server_socket:
            try:
                self.server_socket.close()
            except:
                pass
        
        logger.info("Server stopped")
    
    def get_active_connections(self) -> int:
        """Get number of active connections"""
        with self.connections_lock:
            active = sum(1 for handler in self.connections.values() if handler.is_active)
        return active