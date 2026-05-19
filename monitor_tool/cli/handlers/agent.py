"""
Handlers for Agent Communication commands.
"""
import json
import logging

from monitor_tool.core.agent_client import AgentSocketClient

logger = logging.getLogger(__name__)

def handle_login(args):
    """Executes the login flow."""
    client = AgentSocketClient(args.url)
    
    # Client is now synchronous/blocking
    try:
        success = client.login(args.user, args.secret)
        if success:
            print(json.dumps({"status": "ok", "msg": "Login successful"}))
    except Exception as e:
        # Exceptions are logged by client, we just exit clean for CLI
        # Or re-raise to hit the global exception handler in main.py?
        # main.py catches MonitorToolError and logs it.
        raise e

from pathlib import Path
from datetime import datetime
from typing import Any
from monitor_tool.core.storage_writer import StorageWriter

def handle_command(args):
    """Executes a generic command on the agent."""
    client = AgentSocketClient(args.url)
    
    # Execute (Synchronous)
    try:
        result = client.run_sync(args.command_name, args.command_args, args.user, args.secret)
        
        # Output
        print(json.dumps(result, indent=2))
        
        # Persistence
        # 1. Storage Writer (DeltaRAM & BitStream)
        writer = StorageWriter() 
        writer.write_result(args.command_name, args.command_args, result)
        
        # 2. Save to Local JSON File
        _save_local_json(args.command_name, result)
        
    except Exception as e:
        logger.error(f"Command execution failed: {e}")
        raise e

def _save_local_json(command_name: str, result: Any) -> None:
    """Saves the command result to a local JSON file."""
    output_dir = Path("cli_output")
    output_dir.mkdir(exist_ok=True)
    
    timestamp = datetime.now().isoformat().replace(":", "-")
    safe_cmd_name = "".join(c for c in command_name if c.isalnum() or c in ('_', '-'))
    
    filename = f"cmd_{safe_cmd_name}_{timestamp}.json"
    file_path = output_dir / filename
    
    try:
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2)
        print(f"Result also saved to local disk: {file_path.absolute()}")
    except Exception as e:
        logger.warning(f"Failed to save result to local disk: {e}")
