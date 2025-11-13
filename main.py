"""
iSCSI Target Server - Main Entry Point
"""
import sys
import signal
import time
from core.tcp_server import TCPServer
from storage.disk_backend import storage_backend
from amqp.command_queue import amqp_manager
from utils.logger import logger


def signal_handler(sig, frame):
    """Handle Ctrl+C gracefully"""
    logger.info("Interrupt received, shutting down...")
    
    # Print final metrics
    amqp_manager.print_metrics()
    
    # Cleanup
    amqp_manager.stop()
    storage_backend.close_all()
    if server:
        server.stop()
    sys.exit(0)


if __name__ == '__main__':
    # Register signal handler for graceful shutdown
    signal.signal(signal.SIGINT, signal_handler)
    
    try:
        logger.info("=" * 60)
        logger.info("iSCSI Target Server with AMQP")
        logger.info("Version: 1.0.0 - Week 7 (AMQP Fully Integrated)")
        logger.info("=" * 60)
        
        # Initialize storage
        logger.info("Initializing storage...")
        storage_backend.load_existing_luns()
        
        # Create default LUN 0 if it doesn't exist
        if storage_backend.get_disk(0) is None:
            logger.info("Creating default LUN 0 (1GB)...")
            storage_backend.create_lun(0, 1024 * 1024 * 1024)  # 1GB
        
        # Start AMQP Manager
        logger.info("Starting AMQP Manager...")
        amqp_manager.start()
        
        # Create and start server
        server = TCPServer(host='0.0.0.0', port=3260)
        server.start()
        
        logger.info("Server is running. Press Ctrl+C to stop.")
        logger.info("AMQP features enabled:")
        logger.info("  - Separate READ/WRITE/ADMIN queues")
        logger.info("  - Adaptive thread scaling")
        logger.info("  - Real-time performance monitoring")
        
        # Print metrics every 30 seconds
        last_metrics_time = time.time()
        while True:
            time.sleep(1)
            
            current_time = time.time()
            if current_time - last_metrics_time >= 30:
                amqp_manager.print_metrics()
                last_metrics_time = current_time
                    
    except Exception as e:
        logger.critical(f"Fatal error: {e}")
        amqp_manager.stop()
        storage_backend.close_all()
        if 'server' in locals():
            server.stop()
        sys.exit(1)