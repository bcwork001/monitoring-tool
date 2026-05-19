"""
Service module for reading Procedura Chain State files.

This module provides the ChainStateReader class, designed to traverse,
read, and decode the hierarchical "chain" JSON files used by the Stack system.
"""
import os
import glob
import json
from typing import Dict, Any, List, Optional

from monitor_tool.core.base import MonitorBase
from monitor_tool.utils.compression import decode_payload
from monitor_tool.exceptions import BitStreamReadError, DataValidationError

class ChainStateReader(MonitorBase):
    """
    Reader for Procedura Chain State files.
    
    This class is responsible for:
    1. Parsing the Chain JSON file structure.
    2. Decoding compressed payloads (Base85 + Zstd) within the chain.
    """

    def read_file(self, filepath: str) -> Dict[str, Any]:
        """
        Reads a single chain file and decodes its contents.

        Args:
            filepath (str): Absolute path to the .json file.

        Returns:
            Dict[str, Any]: The parsed data structure with decoded payloads.

        Raises:
            BitStreamReadError: If file IO fails.
        """
        self.log.debug(f"Reading chain file: {filepath}")
        
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except Exception as e:
            self.log.error(f"IO Error reading {filepath}: {e}")
            raise BitStreamReadError(f"Failed to read chain file: {filepath}") from e

        return self._decode_chain_structure(data, filepath)

    def discover_files(self, root_dir: str) -> List[str]:
        """
        Recursively finds all valid chain files under a directory.
        
        It looks for a specific 'chain' subdirectory structure first,
        falling back to a generic JSON scan.
        
        Args:
            root_dir (str): The root directory to start searching from.
            
        Returns:
            List[str]: Sorted list of absolute file paths.
        """
        if not os.path.isdir(root_dir):
            self.log.warning(f"Root path not found: {root_dir}")
            return []

        # Strategy 1: Look for specific 'chain' folder structure
        pattern = os.path.join(root_dir, "**", "chain", "*.json")
        files = sorted(glob.glob(pattern, recursive=True))
        
        # Strategy 2: Fallback to all JSONs
        if not files:
            self.log.debug("No 'chain' subdirectory structure found. Integrating all JSON files.")
            files = sorted(glob.glob(os.path.join(root_dir, "**", "*.json"), recursive=True))
            
        self.log.info(f"Discovered {len(files)} chain files in {root_dir}")
        return files

    def _decode_chain_structure(self, data: Dict[str, Any], filepath: str) -> Dict[str, Any]:
        """
        Internal method to process the raw JSON structure and decode payloads.
        """
        result = {
            "source": filepath,
            "status": "parsed",
            "dbits": []
        }

        # The 'dbits' list contains the actual data blocks
        for dbit in data.get('dbits', []):
            try:
                processed_bit = self._process_dbit(dbit)
                if processed_bit:
                    result["dbits"].append(processed_bit)
            except Exception as e:
                self.log.warning(f"Skipping malformed dbit in {filepath}: {e}")
                
        return result

    def _process_dbit(self, dbit: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Helper to process a single data bit."""
        lbit0_data_str = dbit.get('lbit0_data')
        if not lbit0_data_str:
            return None

        # Parse the inner JSON string
        try:
            if isinstance(lbit0_data_str, str):
                lbit0_data = json.loads(lbit0_data_str)
            else:
                lbit0_data = lbit0_data_str
        except json.JSONDecodeError:
            return {"_raw": lbit0_data_str, "_error": "JSON parse error"}

        # Check for compression
        payload_b85 = lbit0_data.get('payload')
        if lbit0_data.get('c') and payload_b85:
            try:
                decoded = decode_payload(payload_b85)
                lbit0_data['payload_decoded'] = decoded
                lbit0_data['_decoded'] = True
            except DataValidationError as e:
                self.log.warning(f"Payload decode failed: {e}")
                lbit0_data['_error'] = str(e)
        
        return lbit0_data
