# Project Summary - iSCSI Target Server with AMQP

## Quick Overview

**Project**: iSCSI Target Server Implementation  
**Novel Feature**: Adaptive Multi-Queue Processing (AMQP)  
**Language**: Python 3.8+  
**Duration**: 8-10 weeks  
**Status**: Complete & Functional  

## What It Does

Creates a storage server that computers can connect to over a network (like a network-attached USB drive). The novel AMQP system intelligently manages commands using separate queues that automatically scale based on workload.

## Key Features

### Core Implementation
- ✅ Full iSCSI protocol (RFC 3720)
- ✅ SCSI commands (READ, WRITE, INQUIRY, etc.)
- ✅ File-based 1GB virtual disk
- ✅ Multi-threaded connection handling

### AMQP (Novel Feature)
- ✅ 3 separate queues: READ, WRITE, ADMIN
- ✅ Adaptive thread scaling (2-16 threads per queue)
- ✅ Real-time performance monitoring
- ✅ Automatic load balancing

## Performance Results

| Metric | Value |
|--------|-------|
| IOPS | ~650 ops/sec |
| Throughput | ~2.5 MB/s |
| Latency | 3-15ms |
| Concurrent Clients | 8+ supported |
| Reliability | 0 errors in 53,000+ ops |

## AMQP Demonstration

### Adaptive Scaling Proof
```
Initial State:
- READ Queue: 4 threads
- WRITE Queue: 4 threads

After Light Load (automatic):
- READ Queue: 2 threads ← Scaled down
- WRITE Queue: 2 threads ← Scaled down

Commands Processed:
- READ: 29,362 operations
- WRITE: 24,249 operations
- ADMIN: 24 operations
- Queue Wait Time: <1ms
```

## Quick Demo

**Terminal 1:**
```bash
python main.py
```

**Terminal 2:**
```bash
python tests/performance_test.py
```

Watch server logs for adaptive scaling and queue metrics.

## Architecture (Simple View)
```
Client → TCP Server → iSCSI Protocol → AMQP Queues → SCSI Layer → Virtual Disk
                                          ↓
                                    READ  WRITE  ADMIN
                                     ↕     ↕      ↕
                                  (adapts dynamically)
```

## Why AMQP Matters

**Problem**: Single queue systems can cause slow operations to block fast ones.

**Solution**: Separate queues + adaptive scaling = better performance and resource efficiency.

**Real-World Use**: Similar to NetApp, EMC storage systems and Linux I/O schedulers.

## Files Structure
```
iscsi_target/
├── main.py                    # Start here
├── amqp/command_queue.py     # Novel AMQP feature
├── core/tcp_server.py        # Networking
├── protocol/                 # iSCSI protocol
├── scsi/                     # SCSI commands
├── storage/                  # Virtual disk
└── tests/                    # Demos
```

## Quick Test
```bash
# Basic functionality
python tests/testlogin.py

# Performance benchmark
python tests/performance_test.py
```

## Key Talking Points

1. **Complete Implementation**: Built entire iSCSI stack from scratch
2. **Novel AMQP**: Unique adaptive queuing system
3. **Proven Performance**: 650 IOPS, zero errors, handles 8+ clients
4. **Adaptive Intelligence**: Automatic thread scaling based on load
5. **Production Concepts**: Similar to enterprise storage systems

## References

- Base Paper: "An iSCSI Design and Implementation" (IEEE MSST 2004)
- Standard: RFC 3720 (iSCSI)
- Concepts: NetApp storage, Linux CFQ scheduler

---

**Version**: 1.0.0  
**Date**: November 2025  
**Author**: SID