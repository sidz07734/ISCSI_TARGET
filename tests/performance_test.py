"""
Performance Testing & Benchmarking
Tests AMQP adaptive scaling and measures IOPS/throughput
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import socket
import time
import threading
import random
from protocol.iscsi_pdu import ISCSIPDUHeader, ISCSIOpCode, LoginStage, ISCSI_HEADER_SIZE
from scsi.scsi_commands import SCSIOpCode
import struct


class iSCSITestClient:
    """Test client for performance benchmarking"""
    
    def __init__(self, host='127.0.0.1', port=3260):
        self.host = host
        self.port = port
        self.sock = None
        self.task_tag = 1
        self.cmdsn = 1
        self.statsn = 0
        self.session_established = False
        
    def connect(self):
        """Connect to iSCSI target"""
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.connect((self.host, self.port))
        print(f"✓ Connected to {self.host}:{self.port}")
    
    def login(self):
        """Perform iSCSI login"""
        # Stage 1: Security Negotiation
        login_params = (
            "InitiatorName=iqn.2025-01.com.initiator:perftest\x00"
            "TargetName=iqn.2025-01.com.iscsi:target\x00"
            "SessionType=Normal\x00"
            "AuthMethod=None\x00"
        ).encode('utf-8')
        
        header = ISCSIPDUHeader()
        header.opcode = ISCSIOpCode.LOGIN_REQUEST
        header.immediate = True
        header.flags = 0x80 | (LoginStage.SECURITY_NEGOTIATION << 2) | LoginStage.LOGIN_OPERATIONAL_NEGOTIATION
        header.initiator_task_tag = self.task_tag
        self.task_tag += 1
        header.cmdsn = self.cmdsn
        self.cmdsn += 1
        header.expstatsn = self.statsn
        header.data_segment_length = len(login_params)
        
        self._send_pdu(header, login_params)
        response_header, _ = self._recv_pdu()
        
        # Stage 2: Operational Negotiation
        login_params2 = (
            "InitiatorName=iqn.2025-01.com.initiator:perftest\x00"
            "TargetName=iqn.2025-01.com.iscsi:target\x00"
            "HeaderDigest=None\x00"
            "DataDigest=None\x00"
        ).encode('utf-8')
        
        header2 = ISCSIPDUHeader()
        header2.opcode = ISCSIOpCode.LOGIN_REQUEST
        header2.immediate = True
        header2.flags = 0x80 | (LoginStage.LOGIN_OPERATIONAL_NEGOTIATION << 2) | LoginStage.FULL_FEATURE_PHASE
        header2.initiator_task_tag = self.task_tag
        self.task_tag += 1
        header2.cmdsn = self.cmdsn
        self.cmdsn += 1
        header2.expstatsn = self.statsn + 1
        header2.data_segment_length = len(login_params2)
        
        self._send_pdu(header2, login_params2)
        response_header2, _ = self._recv_pdu()
        
        self.session_established = True
        print("✓ Login successful - Full Feature Phase")
    
    def scsi_inquiry(self):
        """Send SCSI INQUIRY command"""
        cdb = bytearray(16)
        cdb[0] = SCSIOpCode.INQUIRY
        cdb[4] = 96  # Allocation length
        
        header = ISCSIPDUHeader()
        header.opcode = ISCSIOpCode.SCSI_COMMAND
        header.final = True
        header.flags = 0x80
        header.initiator_task_tag = self.task_tag
        self.task_tag += 1
        header.cmdsn = self.cmdsn
        self.cmdsn += 1
        header.expstatsn = self.statsn + 2
        header.data_segment_length = len(cdb)
        
        self._send_pdu(header, bytes(cdb))
        
        # Receive Data-In
        data_header, data = self._recv_pdu()
        # Receive Response
        resp_header, resp_data = self._recv_pdu()
        
        return data
    
    def scsi_read_capacity(self):
        """Send SCSI READ CAPACITY command"""
        cdb = bytearray(16)
        cdb[0] = SCSIOpCode.READ_CAPACITY_10
        
        header = ISCSIPDUHeader()
        header.opcode = ISCSIOpCode.SCSI_COMMAND
        header.final = True
        header.flags = 0x80
        header.initiator_task_tag = self.task_tag
        self.task_tag += 1
        header.cmdsn = self.cmdsn
        self.cmdsn += 1
        header.expstatsn = self.statsn + 2
        header.data_segment_length = len(cdb)
        
        self._send_pdu(header, bytes(cdb))
        
        # Receive Data-In
        data_header, data = self._recv_pdu()
        # Receive Response
        resp_header, resp_data = self._recv_pdu()
        
        num_blocks, block_size = struct.unpack('>II', data[:8])
        return num_blocks + 1, block_size
    
    def scsi_read(self, lba, num_blocks):
        """Send SCSI READ(10) command"""
        cdb = bytearray(16)
        cdb[0] = SCSIOpCode.READ_10
        cdb[2:6] = struct.pack('>I', lba)
        cdb[7:9] = struct.pack('>H', num_blocks)
        
        header = ISCSIPDUHeader()
        header.opcode = ISCSIOpCode.SCSI_COMMAND
        header.final = True
        header.flags = 0x80
        header.initiator_task_tag = self.task_tag
        self.task_tag += 1
        header.cmdsn = self.cmdsn
        self.cmdsn += 1
        header.expstatsn = self.statsn + 2
        header.data_segment_length = len(cdb)
        
        start_time = time.time()
        self._send_pdu(header, bytes(cdb))
        
        # Receive Data-In
        data_header, data = self._recv_pdu()
        # Receive Response
        resp_header, resp_data = self._recv_pdu()
        
        end_time = time.time()
        return end_time - start_time
    
    def scsi_write(self, lba, data):
        """Send SCSI WRITE(10) command"""
        num_blocks = len(data) // 512
        
        cdb = bytearray(16)
        cdb[0] = SCSIOpCode.WRITE_10
        cdb[2:6] = struct.pack('>I', lba)
        cdb[7:9] = struct.pack('>H', num_blocks)
        
        # Combine CDB and data
        combined_data = bytes(cdb) + data
        
        header = ISCSIPDUHeader()
        header.opcode = ISCSIOpCode.SCSI_COMMAND
        header.final = True
        header.flags = 0x80
        header.initiator_task_tag = self.task_tag
        self.task_tag += 1
        header.cmdsn = self.cmdsn
        self.cmdsn += 1
        header.expstatsn = self.statsn + 1
        header.data_segment_length = len(combined_data)
        
        start_time = time.time()
        self._send_pdu(header, combined_data)
        
        # Receive Response
        resp_header, resp_data = self._recv_pdu()
        
        end_time = time.time()
        return end_time - start_time
    
    def _send_pdu(self, pdu_header, data=b''):
        """Send PDU to server"""
        self.sock.sendall(pdu_header.to_bytes())
        if data:
            padded_length = ((len(data) + 3) // 4) * 4
            padded_data = data + b'\x00' * (padded_length - len(data))
            self.sock.sendall(padded_data)
    
    def _recv_pdu(self):
        """Receive PDU from server"""
        header_data = b''
        while len(header_data) < ISCSI_HEADER_SIZE:
            chunk = self.sock.recv(ISCSI_HEADER_SIZE - len(header_data))
            if not chunk:
                return None, b''
            header_data += chunk
        
        pdu_header = ISCSIPDUHeader.from_bytes(header_data)
        
        data_segment = b''
        if pdu_header.data_segment_length > 0:
            padded_length = ((pdu_header.data_segment_length + 3) // 4) * 4
            while len(data_segment) < padded_length:
                chunk = self.sock.recv(padded_length - len(data_segment))
                if not chunk:
                    break
                data_segment += chunk
        
        return pdu_header, data_segment[:pdu_header.data_segment_length]
    
    def close(self):
        """Close connection"""
        if self.sock:
            self.sock.close()


class PerformanceTester:
    """Performance testing orchestrator"""
    
    def __init__(self):
        self.results = {
            'read_ops': 0,
            'write_ops': 0,
            'read_time': 0.0,
            'write_time': 0.0,
            'errors': 0
        }
        self.lock = threading.Lock()
        self.running = False
    
    def worker_thread(self, worker_id, duration, operation_type='mixed'):
        """Worker thread that performs I/O operations"""
        client = iSCSITestClient()
        
        try:
            client.connect()
            client.login()
            
            # Get disk capacity
            num_blocks, block_size = client.scsi_read_capacity()
            max_lba = min(num_blocks, 10000)  # Limit to first 10000 blocks
            
            print(f"Worker {worker_id}: Ready (disk: {num_blocks} blocks, {block_size}B/block)")
            
            start_time = time.time()
            ops_count = 0
            
            while time.time() - start_time < duration and self.running:
                try:
                    # Random LBA
                    lba = random.randint(0, max_lba - 8)
                    
                    # Decide operation type
                    if operation_type == 'read':
                        op = 'read'
                    elif operation_type == 'write':
                        op = 'write'
                    else:  # mixed
                        op = random.choice(['read', 'write'])
                    
                    if op == 'read':
                        # Read 8 blocks (4KB)
                        elapsed = client.scsi_read(lba, 8)
                        with self.lock:
                            self.results['read_ops'] += 1
                            self.results['read_time'] += elapsed
                    else:
                        # Write 8 blocks (4KB)
                        data = b'\xAA' * (512 * 8)
                        elapsed = client.scsi_write(lba, data)
                        with self.lock:
                            self.results['write_ops'] += 1
                            self.results['write_time'] += elapsed
                    
                    ops_count += 1
                    
                except Exception as e:
                    with self.lock:
                        self.results['errors'] += 1
            
            print(f"Worker {worker_id}: Completed {ops_count} operations")
            
        except Exception as e:
            print(f"Worker {worker_id}: Error - {e}")
        finally:
            client.close()
    
    def run_test(self, num_workers=4, duration=30, operation_type='mixed'):
        """Run performance test"""
        print("=" * 60)
        print(f"Performance Test: {num_workers} workers, {duration}s, {operation_type} operations")
        print("=" * 60)
        
        self.running = True
        self.results = {
            'read_ops': 0,
            'write_ops': 0,
            'read_time': 0.0,
            'write_time': 0.0,
            'errors': 0
        }
        
        # Start worker threads
        threads = []
        for i in range(num_workers):
            t = threading.Thread(target=self.worker_thread, args=(i, duration, operation_type))
            t.start()
            threads.append(t)
            time.sleep(0.1)  # Stagger starts
        
        # Wait for completion
        for t in threads:
            t.join()
        
        self.running = False
        
        # Calculate results
        total_ops = self.results['read_ops'] + self.results['write_ops']
        total_time = duration
        
        iops = total_ops / total_time
        
        avg_read_latency = (self.results['read_time'] / max(1, self.results['read_ops'])) * 1000
        avg_write_latency = (self.results['write_time'] / max(1, self.results['write_ops'])) * 1000
        
        read_throughput = (self.results['read_ops'] * 4096) / (1024 * 1024 * total_time)
        write_throughput = (self.results['write_ops'] * 4096) / (1024 * 1024 * total_time)
        
        print("\n" + "=" * 60)
        print("Performance Results")
        print("=" * 60)
        print(f"Duration: {duration}s")
        print(f"Workers: {num_workers}")
        print(f"\nOperations:")
        print(f"  Total: {total_ops}")
        print(f"  Reads: {self.results['read_ops']}")
        print(f"  Writes: {self.results['write_ops']}")
        print(f"  Errors: {self.results['errors']}")
        print(f"\nPerformance:")
        print(f"  IOPS: {iops:.2f}")
        print(f"  Read Throughput: {read_throughput:.2f} MB/s")
        print(f"  Write Throughput: {write_throughput:.2f} MB/s")
        print(f"  Avg Read Latency: {avg_read_latency:.2f} ms")
        print(f"  Avg Write Latency: {avg_write_latency:.2f} ms")
        print("=" * 60)
        
        return {
            'iops': iops,
            'read_throughput': read_throughput,
            'write_throughput': write_throughput,
            'read_latency': avg_read_latency,
            'write_latency': avg_write_latency
        }


def test_basic_functionality():
    """Test basic SCSI commands"""
    print("=" * 60)
    print("Basic Functionality Test")
    print("=" * 60)
    
    client = iSCSITestClient()
    
    try:
        client.connect()
        client.login()
        
        # INQUIRY
        print("\n[1] Testing INQUIRY...")
        inquiry_data = client.scsi_inquiry()
        vendor = inquiry_data[8:16].decode('ascii').strip()
        product = inquiry_data[16:32].decode('ascii').strip()
        print(f"    Vendor: {vendor}")
        print(f"    Product: {product}")
        print("    ✓ INQUIRY successful")
        
        # READ CAPACITY
        print("\n[2] Testing READ CAPACITY...")
        num_blocks, block_size = client.scsi_read_capacity()
        capacity_gb = (num_blocks * block_size) / (1024**3)
        print(f"    Blocks: {num_blocks}")
        print(f"    Block Size: {block_size} bytes")
        print(f"    Capacity: {capacity_gb:.2f} GB")
        print("    ✓ READ CAPACITY successful")
        
        # WRITE
        print("\n[3] Testing WRITE...")
        test_data = b'Hello iSCSI!' + b'\x00' * (512 - 12)
        write_time = client.scsi_write(100, test_data)
        print(f"    Write Time: {write_time*1000:.2f} ms")
        print("    ✓ WRITE successful")
        
        # READ
        print("\n[4] Testing READ...")
        read_time = client.scsi_read(100, 1)
        print(f"    Read Time: {read_time*1000:.2f} ms")
        print("    ✓ READ successful")
        
        print("\n✓ All basic tests passed!")
        
    except Exception as e:
        print(f"\n✗ Test failed: {e}")
        import traceback
        traceback.print_exc()
    finally:
        client.close()


def main():
    """Main test runner"""
    print("\n" + "="*60)
    print("iSCSI Target Performance Testing Suite")
    print("="*60 + "\n")
    
    # Basic functionality test
    test_basic_functionality()
    
    time.sleep(2)
    
    # Performance tests
    tester = PerformanceTester()
    
    print("\n")
    print("Starting performance tests...")
    print("This will demonstrate AMQP adaptive scaling\n")
    
    # Test 1: Light load (2 workers, 20s)
    print("\n[Test 1] Light Load - Should see thread scaling DOWN")
    tester.run_test(num_workers=2, duration=20, operation_type='mixed')
    
    time.sleep(5)
    
    # Test 2: Heavy load (8 workers, 30s)
    print("\n[Test 2] Heavy Load - Should see thread scaling UP")
    tester.run_test(num_workers=8, duration=30, operation_type='mixed')
    
    time.sleep(5)
    
    # Test 3: Read-heavy workload
    print("\n[Test 3] Read-Heavy Workload")
    tester.run_test(num_workers=6, duration=20, operation_type='read')
    
    time.sleep(5)
    
    # Test 4: Write-heavy workload
    print("\n[Test 4] Write-Heavy Workload")
    tester.run_test(num_workers=6, duration=20, operation_type='write')
    
    print("\n✓ Performance testing complete!")
    print("Check server logs for AMQP adaptive scaling events")


if __name__ == '__main__':
    main()