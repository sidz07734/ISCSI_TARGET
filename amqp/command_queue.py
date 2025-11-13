"""
Adaptive Multi-Queue Processing (AMQP)
Novel feature: Separate queues for READ/WRITE/ADMIN commands with dynamic thread allocation
"""
import queue
import threading
import time
from enum import Enum
from typing import Callable, Any
from dataclasses import dataclass
from utils.logger import logger


class CommandType(Enum):
    """Command types for queue classification"""
    READ = "READ"
    WRITE = "WRITE"
    ADMIN = "ADMIN"


@dataclass
class QueuedCommand:
    """Represents a command in the queue"""
    command_type: CommandType
    handler: Callable
    args: tuple
    kwargs: dict
    timestamp: float
    connection_id: int


class CommandQueue:
    """Single queue for a specific command type"""
    
    def __init__(self, queue_type: CommandType, initial_threads: int = 2):
        self.queue_type = queue_type
        self.queue = queue.Queue(maxsize=1000)
        self.threads = []
        self.num_threads = initial_threads
        self.is_running = False
        self.lock = threading.Lock()
        
        # Performance metrics
        self.commands_processed = 0
        self.total_processing_time = 0.0
        self.queue_wait_time = 0.0
        
        logger.info(f"Created {queue_type.value} queue with {initial_threads} threads")
    
    def start(self):
        """Start worker threads"""
        self.is_running = True
        for i in range(self.num_threads):
            thread = threading.Thread(target=self._worker, daemon=True, name=f"{self.queue_type.value}-Worker-{i}")
            thread.start()
            self.threads.append(thread)
        
        logger.info(f"{self.queue_type.value} queue started with {self.num_threads} threads")
    
    def stop(self):
        """Stop worker threads"""
        self.is_running = False
        # Unblock all waiting threads
        for _ in range(self.num_threads):
            try:
                self.queue.put(None, block=False)
            except queue.Full:
                pass
        
        logger.info(f"{self.queue_type.value} queue stopped")
    
    def enqueue(self, command: QueuedCommand):
        """Add command to queue"""
        try:
            self.queue.put(command, block=False)
            logger.debug(f"Enqueued {self.queue_type.value} command from connection #{command.connection_id}")
        except queue.Full:
            logger.warning(f"{self.queue_type.value} queue full, dropping command")
    
    def _worker(self):
        """Worker thread that processes commands"""
        thread_name = threading.current_thread().name
        logger.debug(f"{thread_name} started")
        
        while self.is_running:
            try:
                # Get command from queue with timeout
                command = self.queue.get(timeout=1.0)
                
                if command is None:  # Poison pill for shutdown
                    break
                
                # Calculate queue wait time
                wait_time = time.time() - command.timestamp
                self.queue_wait_time += wait_time
                
                # Execute command
                start_time = time.time()
                try:
                    command.handler(*command.args, **command.kwargs)
                except Exception as e:
                    logger.error(f"Error executing {self.queue_type.value} command: {e}")
                
                # Update metrics
                processing_time = time.time() - start_time
                with self.lock:
                    self.commands_processed += 1
                    self.total_processing_time += processing_time
                
                self.queue.task_done()
                
            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"{thread_name} error: {e}")
        
        logger.debug(f"{thread_name} stopped")
    
    def get_metrics(self) -> dict:
        """Get queue performance metrics"""
        with self.lock:
            avg_processing_time = self.total_processing_time / max(1, self.commands_processed)
            avg_wait_time = self.queue_wait_time / max(1, self.commands_processed)
            
            return {
                'queue_type': self.queue_type.value,
                'queue_size': self.queue.qsize(),
                'num_threads': self.num_threads,
                'commands_processed': self.commands_processed,
                'avg_processing_time': avg_processing_time,
                'avg_wait_time': avg_wait_time
            }
    
    def scale_threads(self, new_thread_count: int):
        """Dynamically adjust number of worker threads"""
        if new_thread_count == self.num_threads:
            return
        
        with self.lock:
            old_count = self.num_threads
            
            if new_thread_count > self.num_threads:
                # Add threads
                for i in range(new_thread_count - self.num_threads):
                    thread_id = self.num_threads + i
                    thread = threading.Thread(
                        target=self._worker, 
                        daemon=True, 
                        name=f"{self.queue_type.value}-Worker-{thread_id}"
                    )
                    thread.start()
                    self.threads.append(thread)
            
            self.num_threads = new_thread_count
            logger.info(f"Scaled {self.queue_type.value} queue: {old_count} -> {new_thread_count} threads")


class AMQPManager:
    """
    Adaptive Multi-Queue Processing Manager
    Manages separate queues for READ/WRITE/ADMIN with adaptive thread scaling
    """
    
    def __init__(self, read_threads: int = 4, write_threads: int = 4, admin_threads: int = 2):
        self.queues = {
            CommandType.READ: CommandQueue(CommandType.READ, read_threads),
            CommandType.WRITE: CommandQueue(CommandType.WRITE, write_threads),
            CommandType.ADMIN: CommandQueue(CommandType.ADMIN, admin_threads)
        }
        
        self.is_running = False
        self.monitor_thread = None
        self.adaptive_scaling_enabled = True
        
        # Scaling parameters
        self.scale_check_interval = 5.0  # seconds
        self.high_load_threshold = 0.8  # 80% queue capacity
        self.low_load_threshold = 0.2   # 20% queue capacity
        self.max_threads_per_queue = 16
        self.min_threads_per_queue = 2
        
        logger.info("AMQP Manager initialized")
    
    def start(self):
        """Start all queues and monitoring"""
        logger.info("Starting AMQP Manager...")
        self.is_running = True
        
        # Start all queues
        for queue in self.queues.values():
            queue.start()
        
        # Start adaptive scaling monitor
        if self.adaptive_scaling_enabled:
            self.monitor_thread = threading.Thread(target=self._adaptive_scaling_monitor, daemon=True)
            self.monitor_thread.start()
            logger.info("Adaptive scaling monitor started")
        
        logger.info("AMQP Manager started")
    
    def stop(self):
        """Stop all queues"""
        logger.info("Stopping AMQP Manager...")
        self.is_running = False
        
        for queue in self.queues.values():
            queue.stop()
        
        logger.info("AMQP Manager stopped")
    
    def submit_command(self, command_type: CommandType, handler: Callable, 
                      connection_id: int, *args, **kwargs):
        """Submit a command to the appropriate queue"""
        command = QueuedCommand(
            command_type=command_type,
            handler=handler,
            args=args,
            kwargs=kwargs,
            timestamp=time.time(),
            connection_id=connection_id
        )
        
        queue = self.queues[command_type]
        queue.enqueue(command)
    
    def _adaptive_scaling_monitor(self):
        """Monitor queues and adapt thread counts based on load"""
        logger.info("Adaptive scaling monitor running")
        
        while self.is_running:
            time.sleep(self.scale_check_interval)
            
            for cmd_type, queue in self.queues.items():
                metrics = queue.get_metrics()
                queue_size = metrics['queue_size']
                queue_capacity = 1000  # Max queue size
                load_ratio = queue_size / queue_capacity
                
                current_threads = queue.num_threads
                new_threads = current_threads
                
                # Scale up if high load
                if load_ratio > self.high_load_threshold:
                    new_threads = min(current_threads + 2, self.max_threads_per_queue)
                    if new_threads > current_threads:
                        logger.info(f"High load detected on {cmd_type.value} queue "
                                  f"({load_ratio:.1%}) - scaling up to {new_threads} threads")
                
                # Scale down if low load
                elif load_ratio < self.low_load_threshold and current_threads > self.min_threads_per_queue:
                    new_threads = max(current_threads - 1, self.min_threads_per_queue)
                    if new_threads < current_threads:
                        logger.info(f"Low load detected on {cmd_type.value} queue "
                                  f"({load_ratio:.1%}) - scaling down to {new_threads} threads")
                
                if new_threads != current_threads:
                    queue.scale_threads(new_threads)
    
    def get_all_metrics(self) -> dict:
        """Get metrics from all queues"""
        metrics = {}
        for cmd_type, queue in self.queues.items():
            metrics[cmd_type.value] = queue.get_metrics()
        return metrics
    
    def print_metrics(self):
        """Print current queue metrics"""
        logger.info("=" * 60)
        logger.info("AMQP Performance Metrics")
        logger.info("=" * 60)
        
        metrics = self.get_all_metrics()
        for queue_name, queue_metrics in metrics.items():
            logger.info(f"\n{queue_name} Queue:")
            logger.info(f"  Queue Size: {queue_metrics['queue_size']}")
            logger.info(f"  Threads: {queue_metrics['num_threads']}")
            logger.info(f"  Commands Processed: {queue_metrics['commands_processed']}")
            logger.info(f"  Avg Processing Time: {queue_metrics['avg_processing_time']:.4f}s")
            logger.info(f"  Avg Wait Time: {queue_metrics['avg_wait_time']:.4f}s")
        
        logger.info("=" * 60)


# Global AMQP manager instance
amqp_manager = AMQPManager(read_threads=4, write_threads=4, admin_threads=2)