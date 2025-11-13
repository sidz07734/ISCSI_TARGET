"""
File-based Storage Backend
Implements virtual disk storage using regular files
"""
import os
from pathlib import Path
from typing import Optional
from utils.logger import logger


class VirtualDisk:
    """Represents a virtual disk backed by a file"""
    
    def __init__(self, disk_path: str, size_bytes: int = None):
        self.disk_path = Path(disk_path)
        self.size_bytes = size_bytes
        self.file_handle = None
        self.is_open = False
        
        # Disk geometry (simplified)
        self.block_size = 512  # Standard sector size
        self.num_blocks = 0
        
        if self.size_bytes:
            self.num_blocks = self.size_bytes // self.block_size
    
    def create(self, size_bytes: int):
        """Create a new virtual disk file"""
        self.size_bytes = size_bytes
        self.num_blocks = size_bytes // self.block_size
        
        # Create parent directory if needed
        self.disk_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Create sparse file
        with open(self.disk_path, 'wb') as f:
            f.seek(size_bytes - 1)
            f.write(b'\x00')
        
        logger.info(f"Created virtual disk: {self.disk_path} ({size_bytes} bytes, {self.num_blocks} blocks)")
    
    def open(self):
        """Open the virtual disk for I/O"""
        if not self.disk_path.exists():
            raise FileNotFoundError(f"Disk file not found: {self.disk_path}")
        
        self.file_handle = open(self.disk_path, 'r+b')
        self.is_open = True
        
        # Get actual size
        self.file_handle.seek(0, os.SEEK_END)
        self.size_bytes = self.file_handle.tell()
        self.num_blocks = self.size_bytes // self.block_size
        
        logger.info(f"Opened virtual disk: {self.disk_path} ({self.size_bytes} bytes, {self.num_blocks} blocks)")
    
    def close(self):
        """Close the virtual disk"""
        if self.file_handle:
            self.file_handle.close()
            self.is_open = False
            logger.info(f"Closed virtual disk: {self.disk_path}")
    
    def read_blocks(self, lba: int, num_blocks: int) -> bytes:
        """Read blocks from disk"""
        if not self.is_open:
            raise RuntimeError("Disk not open")
        
        if lba + num_blocks > self.num_blocks:
            raise ValueError(f"Read beyond disk capacity: LBA={lba}, blocks={num_blocks}")
        
        offset = lba * self.block_size
        length = num_blocks * self.block_size
        
        self.file_handle.seek(offset)
        data = self.file_handle.read(length)
        
        logger.debug(f"Read {num_blocks} blocks from LBA {lba} ({len(data)} bytes)")
        return data
    
    def write_blocks(self, lba: int, data: bytes):
        """Write blocks to disk"""
        if not self.is_open:
            raise RuntimeError("Disk not open")
        
        num_blocks = (len(data) + self.block_size - 1) // self.block_size
        
        if lba + num_blocks > self.num_blocks:
            raise ValueError(f"Write beyond disk capacity: LBA={lba}, blocks={num_blocks}")
        
        offset = lba * self.block_size
        
        self.file_handle.seek(offset)
        self.file_handle.write(data)
        self.file_handle.flush()
        
        logger.debug(f"Wrote {num_blocks} blocks to LBA {lba} ({len(data)} bytes)")
    
    def get_capacity(self) -> tuple:
        """Get disk capacity (num_blocks, block_size)"""
        return (self.num_blocks, self.block_size)


class StorageBackend:
    """Manages virtual disks for LUNs"""
    
    def __init__(self, storage_dir: str = './storage'):
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.disks = {}  # LUN -> VirtualDisk mapping
        
        logger.info(f"Storage backend initialized: {self.storage_dir}")
    
    def create_lun(self, lun: int, size_bytes: int):
        """Create a new LUN"""
        disk_path = self.storage_dir / f"lun{lun}.img"
        
        if lun in self.disks:
            raise ValueError(f"LUN {lun} already exists")
        
        disk = VirtualDisk(str(disk_path), size_bytes)
        disk.create(size_bytes)
        disk.open()
        
        self.disks[lun] = disk
        logger.info(f"Created LUN {lun}: {disk_path}")
    
    def get_disk(self, lun: int) -> Optional[VirtualDisk]:
        """Get disk for a LUN"""
        return self.disks.get(lun)
    
    def load_existing_luns(self):
        """Load existing LUN files from storage directory"""
        for disk_file in self.storage_dir.glob("lun*.img"):
            try:
                lun = int(disk_file.stem[3:])  # Extract LUN number from "lunX.img"
                
                disk = VirtualDisk(str(disk_file))
                disk.open()
                self.disks[lun] = disk
                
                logger.info(f"Loaded existing LUN {lun}: {disk_file}")
            except Exception as e:
                logger.error(f"Failed to load {disk_file}: {e}")
    
    def close_all(self):
        """Close all disks"""
        for lun, disk in self.disks.items():
            disk.close()
        self.disks.clear()


# Global storage backend
storage_backend = StorageBackend()