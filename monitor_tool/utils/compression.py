"""
Compression utilities for decoding Procedura state payloads.

This module handles the specific compression stack used by Procedura:
Base85 encoding wrapping Zstandard compression.
"""
import base64
import json
import zstandard as zstd
from typing import Any, Dict

from monitor_tool.utils.logger import logger
from monitor_tool.exceptions import DataValidationError

def decode_payload(b85_str: str) -> Dict[str, Any]:
    """
    Decodes a Base85-encoded, Zstd-compressed JSON string.

    Args:
        b85_str (str): The input string (Base85 encoded).

    Returns:
        Dict[str, Any]: The decoded and parsed JSON dictionary.

    Raises:
        DataValidationError: If decoding or decompression fails.
    """
    if not b85_str:
        return {}

    try:
        # Step 1: Base85 Decode
        compressed_data = base64.b85decode(b85_str)
        
        # Step 2: Zstd Decompress
        dctx = zstd.ZstdDecompressor()
        decompressed_data = dctx.decompress(compressed_data)
        
        # Step 3: JSON Parse
        return json.loads(decompressed_data)

    except (ValueError, zstd.ZstdError) as e:
        logger.error(f"Failed to decompress payload: {e}")
        raise DataValidationError(f"Decompression failed: {e}") from e
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse JSON from decompressed payload: {e}")
        raise DataValidationError(f"Invalid JSON in payload: {e}") from e
