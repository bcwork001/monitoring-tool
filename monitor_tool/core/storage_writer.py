"""
Service module for writing Execution Results to Procedura Stack Storage.

Handles writing to:
1. DeltaRAM (Runtime State)
2. BitStream (Execution Logs)
"""
import logging
import os
import json
from datetime import datetime
from datetime import datetime
from typing import Any, Dict, Optional

# Direct import from local stack package
try:
    from stack.modules.delta_ram import DeltaRAM
except ImportError:
    DeltaRAM = None

try:
    from stack.modules.bitstream import BitStream
except ImportError:
    BitStream = None

logger = logging.getLogger(__name__)

class StorageWriter:
    """
    Handles persistence of command results to the Stack storage layers.
    """
    
    def __init__(self, world_id: Optional[str] = None):
        # Default to environment variable or "0000" if not set
        self.world_id = world_id or os.getenv("PROCEDURA_WORLD_ID", "0000")
        
    def write_result(self, command: str, args: list, result: Any) -> None:
        """
        Writes the command result to DeltaRAM and BitStream.
        
        Args:
            command: The name of the command executed.
            args: The arguments passed to the command.
            result: The result payload returned from the agent.
        """
        timestamp = datetime.now().isoformat()
        
        # 1. Write to DeltaRAM (Runtime State)
        self._write_delta_ram(command, result, timestamp)
        
        # 2. Write to BitStream (Execution Log)
        self._write_bitstream(command, args, result, timestamp)

    def _write_delta_ram(self, command: str, result: Any, timestamp: str) -> None:
        if not DeltaRAM:
            logger.warning("DeltaRAM module not found. Skipping RuntimeRAM storage.")
            return

        try:
            logger.info(f"Storing result in RuntimeRAM (World: {self.world_id})")
            ram = DeltaRAM(world_id=self.world_id)
            
            key = f"{command}_{timestamp}"
            ram.set(key, result)
            
            commit_idx = ram.commit()
            logger.info(f"Data persisted to DeltaRAM. Commit Index: {commit_idx}")
            
        except Exception as e:
            logger.error(f"Failed to write to DeltaRAM: {e}")

    def _write_bitstream(self, command: str, args: list, result: Any, timestamp: str) -> None:
        if not BitStream:
            logger.warning("BitStream module not found. Skipping BitStream storage.")
            return

        try:
            # Use the same world_id for execution logs
            bs = BitStream(world_id=self.world_id)
            
            bs_payload = {
                "command": command,
                "args": args,
                "timestamp": timestamp,
                "result": result
            }
            
            ref = bs.write_compressed(bs_payload)
            logger.info(f"Result saved to BitStream (ref: {ref})")
            
        except Exception as e:
            logger.error(f"Failed to write to BitStream: {e}")
