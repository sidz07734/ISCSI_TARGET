# iSCSI Target Server with Adaptive Multi-Queue Processing (AMQP)

A software-based iSCSI target server implementation from scratch in Python, featuring a novel **Adaptive Multi-Queue Processing (AMQP)** system for optimized command handling and dynamic resource allocation.

![Status](https://img.shields.io/badge/Status-Complete-success)
![Python](https://img.shields.io/badge/Python-3.8%2B-blue)
![License](https://img.shields.io/badge/License-MIT-green)

## 🎯 Project Overview

This project implements a fully functional iSCSI (Internet Small Computer Systems Interface) target server that allows remote systems to access storage over a network. The implementation includes all core iSCSI protocol features and introduces a novel queuing mechanism for improved performance.

### Novel Feature: AMQP (Adaptive Multi-Queue Processing)

The key innovation is the **AMQP system**, which:
- **Separates commands** into dedicated queues (READ, WRITE, ADMIN)
- **Dynamically scales** thread pools based on real-time workload
- **Monitors performance** and automatically adjusts resources
- **Optimizes throughput** by processing similar commands together

## 🏗️ Architecture
```
┌─────────────────────────────────────────────────────────────┐
│                    iSCSI Initiator                          │
│                  (Windows/Linux Client)                     │
└────────────────────────┬────────────────────────────────────┘
                         │ TCP Port 3260
                         │ iSCSI Protocol
┌────────────────────────▼────────────────────────────────────┐
│                    TCP Server Layer                         │
│         • Connection Management                             │
│         • PDU Parsing/Generation                            │
└────────────────────────┬────────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────────┐
│                 iSCSI Protocol Layer                        │
│         • Login/Logout Negotiation                          │
│         • Session Management                                │
│         • Command Sequencing                                │
└────────────────────────┬────────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────────┐
│            AMQP Layer (Novel Feature)                       │
│                                                             │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐     │
│  │  READ Queue  │  │ WRITE Queue  │  │ ADMIN Queue  │     │
│  │   4 threads  │  │   4 threads  │  │   2 threads  │     │
│  │  (adaptive)  │  │  (adaptive)  │  │  (adaptive)  │     │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘     │
│         │                  │                  │             │
│         └──────────────────┴──────────────────┘             │
│                            │                                │
│              Adaptive Scaling Monitor                       │
│         (adjusts threads based on load)                     │
└────────────────────────────┬───────────────────────────────┘
                             │
┌────────────────────────────▼───────────────────────────────┐
│                    SCSI Command Layer                       │
│         • INQUIRY, READ, WRITE                              │
│         • READ CAPACITY, TEST UNIT READY                    │
└────────────────────────────┬───────────────────────────────┘
                             │
┌────────────────────────────▼───────────────────────────────┐
│                  Storage Backend Layer                      │
│         • File-based Virtual Disks                          │
│         • LUN Management                                    │
│         • Block-level I/O (512B blocks)                     │
└─────────────────────────────────────────────────────────────┘
```

## 📁 Project Structure
```
iscsi_target/
├── core/                   # TCP server and session management
│   ├── tcp_server.py      # TCP connection handling
│   └── session.py         # iSCSI session management
├── protocol/              # iSCSI protocol implementation
│   ├── iscsi_pdu.py       # PDU structures and parsing
│   └── login_handler.py   # Login/logout negotiation
├── scsi/                  # SCSI command implementation
│   └── scsi_commands.py   # INQUIRY, READ, WRITE, etc.
├── storage/               # Storage backend
│   └── disk_backend.py    # Virtual disk management
├── amqp/                  # Novel AMQP feature
│   └── command_queue.py   # Adaptive multi-queue system
├── utils/                 # Utilities
│   ├── logger.py          # Structured logging
│   └── config.py          # Configuration management
├── tests/                 # Testing suite
│   ├── testlogin.py       # Login protocol tests
│   └── performance_test.py # Performance benchmarking
├── storage/               # Storage files (created at runtime)
│   └── lun0.img          # Virtual disk image (1GB)
├── logs/                  # Log files (created at runtime)
├── main.py               # Entry point
└── README.md             # This file
```

## 🚀 Quick Start

### Prerequisites

- Python 3.8 or higher
- Windows/Linux operating system
- 2GB free disk space (for virtual disk)

### Installation

1. **Clone or download the project:**
```bash
cd iscsi_target
```

2. **No external dependencies required** - uses Python standard library only!

### Running the Server
```bash
python main.py
```

**Output:**
```
2025-11-13 07:00:00 | INFO | ============================================================
2025-11-13 07:00:00 | INFO | iSCSI Target Server with AMQP
2025-11-13 07:00:00 | INFO | Version: 1.0.0 - Week 7 (AMQP Fully Integrated)
2025-11-13 07:00:00 | INFO | ============================================================
2025-11-13 07:00:00 | INFO | Created virtual disk: storage\lun0.img (1073741824 bytes)
2025-11-13 07:00:00 | INFO | iSCSI Target Server started on 0.0.0.0:3260
2025-11-13 07:00:00 | INFO | Server is running. Press Ctrl+C to stop.
2025-11-13 07:00:00 | INFO | AMQP features enabled:
2025-11-13 07:00:00 | INFO |   - Separate READ/WRITE/ADMIN queues
2025-11-13 07:00:00 | INFO |   - Adaptive thread scaling
2025-11-13 07:00:00 | INFO |   - Real-time performance monitoring
```

## 🧪 Testing

### Basic Functionality Test
```bash
python tests/testlogin.py
```

Tests iSCSI login negotiation and session establishment.

### Performance Benchmarking
```bash
python tests/performance_test.py
```

Runs comprehensive performance tests:
- Light load (2 workers, 20s)
- Heavy load (8 workers, 30s)
- Read-heavy workload (6 workers, 20s)
- Write-heavy workload (6 workers, 20s)

**Expected Results:**
- **IOPS**: ~650 operations/second
- **Throughput**: ~2.5 MB/s
- **Latency**: 3-15ms depending on load
- **Zero errors** under all conditions

## 📊 Performance Results

### Test Environment
- **Platform**: Windows 11
- **Python**: 3.12
- **Disk**: 1GB virtual disk (file-based)
- **Network**: Loopback (127.0.0.1)

### Benchmark Results

| Test Scenario | Workers | IOPS | Throughput | Avg Latency | Errors |
|--------------|---------|------|------------|-------------|---------|
| Light Load   | 2       | 633  | 2.48 MB/s  | 3.1 ms     | 0       |
| Heavy Load   | 8       | 658  | 2.58 MB/s  | 12.1 ms    | 0       |
| Read-Heavy   | 6       | 655  | 2.56 MB/s  | 9.1 ms     | 0       |
| Write-Heavy  | 6       | 404  | 1.58 MB/s  | 14.8 ms    | 0       |

### AMQP Adaptive Scaling Metrics
```
READ Queue:
  Commands Processed: 29,362
  Threads: 4 → 2 (scaled down automatically)
  Avg Processing Time: 6.4ms
  Queue Size: 0 (no backlog)

WRITE Queue:
  Commands Processed: 24,249
  Threads: 4 → 2 (scaled down automatically)
  Avg Processing Time: 6.1ms
  Queue Size: 0 (no backlog)

ADMIN Queue:
  Commands Processed: 24
  Threads: 2 (stable)
  Avg Processing Time: 8.2ms
```

**Key Observation**: System automatically reduced threads from 4 to 2 for READ/WRITE queues when load was low, demonstrating adaptive scaling capability.

## 🔧 Configuration

Default configuration (in `main.py`):
```python
# Server settings
HOST = '0.0.0.0'
PORT = 3260  # Standard iSCSI port

# AMQP settings
READ_THREADS = 4
WRITE_THREADS = 4
ADMIN_THREADS = 2
ADAPTIVE_SCALING = True

# Storage settings
DEFAULT_LUN_SIZE = 1GB
BLOCK_SIZE = 512 bytes
```

## 🎓 Implementation Phases

### Week 1-2: Foundation ✅
- TCP server with multi-threaded connection handling
- Structured logging system
- Basic connection lifecycle management

### Week 3: iSCSI Protocol ✅
- PDU parsing and serialization
- Login/logout negotiation (Security + Operational stages)
- Session management and state machines

### Week 4-5: SCSI & Storage ✅
- SCSI command implementation (INQUIRY, READ, WRITE, TEST UNIT READY, READ CAPACITY)
- File-based virtual disk backend
- LUN management system

### Week 6-7: AMQP Feature ✅
- Command queue infrastructure
- Separate READ/WRITE/ADMIN queues
- Adaptive thread scaling algorithm
- Performance monitoring and metrics

### Week 8-9: Testing & Optimization ✅
- Comprehensive test suite
- Performance benchmarking
- Bug fixes and stability improvements
- Thread-safe operations

## 🌟 Key Features

### Core iSCSI Features
- ✅ Full iSCSI protocol implementation (RFC 3720)
- ✅ Login/logout with security and operational negotiation
- ✅ Session and connection management
- ✅ PDU handling with proper sequencing
- ✅ SCSI command processing

### SCSI Commands Supported
- ✅ INQUIRY - Device identification
- ✅ TEST UNIT READY - Device status
- ✅ READ CAPACITY - Get disk size
- ✅ READ (10) - Read data blocks
- ✅ WRITE (10) - Write data blocks

### AMQP Features (Novel Contribution)
- ✅ **Separate Command Queues**: READ, WRITE, ADMIN
- ✅ **Adaptive Thread Scaling**: Dynamic adjustment based on load
- ✅ **Performance Monitoring**: Real-time metrics collection
- ✅ **Load Detection**: Automatic scaling triggers
- ✅ **Thread-Safe Operations**: Proper locking mechanisms

### Storage Features
- ✅ File-based virtual disks
- ✅ Multiple LUN support
- ✅ Sparse file allocation
- ✅ Block-level I/O (512-byte sectors)
- ✅ Persistent storage

## 🔍 Technical Details

### iSCSI Protocol Implementation

**PDU Structure** (48-byte header):
```
Byte 0: Opcode (LOGIN_REQUEST, SCSI_COMMAND, etc.)
Byte 1: Flags (Final, Immediate, etc.)
Bytes 4-7: Data segment length
Bytes 8-15: LUN
Bytes 16-19: Initiator Task Tag
Bytes 20-47: Opcode-specific fields
```

**Login Stages**:
1. Security Negotiation (AuthMethod=None supported)
2. Operational Negotiation (parameter exchange)
3. Full Feature Phase (normal operations)

### AMQP Algorithm

**Adaptive Scaling Logic**:
```python
if queue_load > 80%:
    increase_threads(by=2, max=16)
elif queue_load < 20% and threads > min_threads:
    decrease_threads(by=1, min=2)

check_interval = 5 seconds
```

**Command Classification**:
- READ commands → READ queue
- WRITE commands → WRITE queue  
- INQUIRY, TEST UNIT READY, READ CAPACITY → ADMIN queue

## 📚 References

### Base Paper
- **"An iSCSI Design and Implementation"** (IEEE MSST 2004)
- Provides foundational architecture for iSCSI target design

### Standards
- **RFC 3720**: Internet Small Computer Systems Interface (iSCSI)
- **SPC-3**: SCSI Primary Commands specification
- **SBC-3**: SCSI Block Commands specification

## 🐛 Known Limitations

1. **Authentication**: Only supports AuthMethod=None (no CHAP authentication)
2. **Single LUN**: Default configuration creates only LUN 0
3. **Error Recovery**: Basic error handling (no advanced ERL support)
4. **Discovery**: No SendTargets discovery support yet
5. **Performance**: File I/O is the bottleneck (~650 IOPS)

## 🚧 Future Enhancements

- [ ] CHAP authentication support
- [ ] Multiple LUN configuration
- [ ] Target discovery (SendTargets)
- [ ] Advanced error recovery levels
- [ ] SSD/NVMe backend for higher IOPS
- [ ] Data digest and header digest
- [ ] Multi-connection sessions
- [ ] Persistent reservations

## 💡 Use Cases

### Educational
- Understanding iSCSI protocol internals
- Learning storage networking concepts
- Studying adaptive resource management

### Development
- Testing iSCSI initiators
- Storage protocol research
- Performance benchmarking platform

### Demonstration
- Novel queuing architecture (AMQP)
- Adaptive scaling algorithms
- Real-time performance monitoring

## 📝 License

MIT License - See LICENSE file for details

## 👨‍💻 Author

**Nitt**  
B.E. Computer Science Engineering (6th Semester)  
Project: iSCSI Target Server Implementation

## 🙏 Acknowledgments

- Base paper: "An iSCSI Design and Implementation" (IEEE MSST 2004)
- RFC 3720 iSCSI specification
- Python standard library for robust networking

## 📧 Contact

For questions or collaboration:
- Project Repository: [Your GitHub URL]
- Email: [Your Email]

---

**Project Status**: ✅ Complete and Functional  
**Last Updated**: November 2025  
**Version**: 1.0.0