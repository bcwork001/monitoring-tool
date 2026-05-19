"""
Handlers for Local Storage Inspection commands.
"""
import json
import os

from monitor_tool.core.events_reader import StackEventsReader
from monitor_tool.core.chain_reader import ChainStateReader

def handle_events(args):
    """Executes the events query."""
    reader = StackEventsReader(world_root=args.root)
    events = reader.get_recent_events(limit=args.limit, command_filter=args.filter_cmd)
    print(json.dumps(events, indent=2, default=str))

def handle_inspect(args):
    """Executes the chain file inspection."""
    reader = ChainStateReader()
    
    if os.path.isdir(args.path):
        files = reader.discover_files(args.path)
        print(json.dumps({"files_found": files}, indent=2))
    else:
        data = reader.read_file(args.path)
        print(json.dumps(data, indent=2))
