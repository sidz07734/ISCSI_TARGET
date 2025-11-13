"""Storage package"""
from .disk_backend import VirtualDisk, StorageBackend, storage_backend

__all__ = ['VirtualDisk', 'StorageBackend', 'storage_backend']