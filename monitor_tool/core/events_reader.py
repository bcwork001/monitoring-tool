"""
Service module for reading Procedura Stack Events.

This module encapsulates the interaction with the append-only BitStream storage,
providing a high-level API to query recent system events.
"""
from typing import List, Dict, Any, Optional
import sys

# Direct import from local stack package
try:
    from stack.modules.bitstream import BitStream
    from procedura_sdk.metrics import EVENTS_WORLD_ID, DEFAULT_WORLD_ROOT
except ImportError:
    BitStream = None
    EVENTS_WORLD_ID = None
    DEFAULT_WORLD_ROOT = None

from monitor_tool.core.base import MonitorBase
from monitor_tool.utils.bitstream_iter import reverse_event_stream
from monitor_tool.exceptions import BitStreamReadError

class StackEventsReader(MonitorBase):
    """
    Reader for Procedura Stack Events (BitStream).
    
    This class abstracts the low-level BitStream storage and provides
    query capabilities (e.g. get recent events, filter by command).
    """

    def __init__(self, world_root: Optional[str] = None):
        """
        Initialize the reader.
        
        Args:
            world_root: Optional override for storage root. Defaults to SDK default.
        """
        self.world_root = world_root or DEFAULT_WORLD_ROOT
        
        if BitStream is None:
            self.log.error("Stack modules not found. Is the 'stack' directory adjacent?")
            # We don't raise here to allow instantiation, but methods will fail.

    def get_recent_events(self, limit: int = 20, command_filter: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Retrieves the N most recent events, optionally filtered.

        Args:
            limit: Maximum number of events to return.
            command_filter: Only return events with this 'cmd' name.

        Returns:
            List[Dict]: List of event records.
        """
        if BitStream is None:
            raise BitStreamReadError("Stack backend is unavailable.")

        self.log.info(f"Querying events from {self.world_root}/{EVENTS_WORLD_ID}")

        try:
            bs = BitStream(world_id=EVENTS_WORLD_ID, world_root=self.world_root)
        except Exception as e:
            self.log.error(f"Failed to open BitStream: {e}")
            raise BitStreamReadError(f"Storage open failed: {e}") from e

        # Define filter logic
        def _filter(record: Dict[str, Any]) -> bool:
            if command_filter and record.get("cmd") != command_filter:
                return False
            return True

        # Execute query
        try:
            iterator = reverse_event_stream(bs, limit=limit, filter_func=_filter)
            events = list(iterator)
            return events
        except Exception as e:
            self.log.error(f"Error during stream iteration: {e}")
            raise BitStreamReadError(f"Stream read failed: {e}") from e
