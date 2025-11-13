"""AMQP package - Adaptive Multi-Queue Processing"""
from .command_queue import AMQPManager, CommandType, amqp_manager

__all__ = ['AMQPManager', 'CommandType', 'amqp_manager']