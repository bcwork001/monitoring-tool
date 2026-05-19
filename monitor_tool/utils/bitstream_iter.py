"""
Utilities for iterating over Procedura BitStream storage.

This module abstracts the low-level index management required to read
data from the append-only BitStream structure.
"""
from typing import Iterator, Dict, Any, Optional, Protocol, Callable

from monitor_tool.utils.logger import logger
from monitor_tool.exceptions import BitStreamReadError

# Define a Protocol for BitStream/RuntimeRAM for type checking
class StorageInterface(Protocol):
    def _discover_max_index(self) -> int: ...
    def read(self, idx: int) -> Optional[Dict[str, Any]]: ...

def reverse_event_stream(
    storage: StorageInterface, 
    limit: int = 100, 
    filter_func: Optional[Callable[[Dict[str, Any]], bool]] = None
) -> Iterator[Dict[str, Any]]:
    """
    Yields events from storage in reverse chronological order (newest first).

    Args:
        storage: The BitStream or DeltaRAM instance.
        limit (int): Maximum number of events to return.
        filter_func (Optional[Callable]): A function that returns True if the event should be included.

    Yields:
        Dict[str, Any]: The event data.
    """
    try:
        # Note: _discover_max_index is internal API of BitStream, but necessary here.
        # We wrap it to contain the dependency on internal implementation details.
        if not hasattr(storage, '_discover_max_index'):
            logger.warning("Storage object does not have _discover_max_index, assuming empty or incompatible.")
            return

        max_idx = storage._discover_max_index()
        logger.debug(f"BitStream max index discovered: {max_idx}")
        
    except Exception as e:
        logger.error(f"Failed to discover max index: {e}")
        raise BitStreamReadError(f"Could not initialize stream reading: {e}") from e

    count = 0
    idx = max_idx

    while idx >= 0 and count < limit:
        try:
            record = storage.read(idx)
        except Exception as e:
            logger.warning(f"Failed to read record at index {idx}: {e}")
            idx -= 1
            continue

        if record and isinstance(record, dict):
            if filter_func is None or filter_func(record):
                yield record
                count += 1
        
        idx -= 1
