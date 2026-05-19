#!/usr/bin/env python3
"""
Procedura Monitor Tool CLI
=======================================
Unified entry point. Routes commands to specific handlers.
"""
import os
import sys
import logging

# Setup path if running directly
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from monitor_tool.exceptions import MonitorToolError
from monitor_tool.cli.parser import get_parser
from monitor_tool.cli.handlers import agent, storage, workflows
from monitor_tool.utils.logger import MonitorToolLogging
from monitor_tool.workflows import WorkflowRegistry

logger = logging.getLogger(__name__)

def main():
    # 1. Setup Logging
    MonitorToolLogging.configure_cli()

    # 2. Parse Arguments
    parser = get_parser()
    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    try:
        # 3. Route Commands
        
        # Fixed commands
        if args.command == "login":
            agent.handle_login(args)
        elif args.command == "run":
            agent.handle_command(args)
        elif args.command == "events":
            storage.handle_events(args)
        elif args.command == "inspect":
            storage.handle_inspect(args)
        elif args.command == "serve":
            workflows.handle_serve(args)
        
        # Dynamic workflow commands (auto-discovered)
        elif args.command in WorkflowRegistry.all():
            workflows.handle_workflow(args)
        
        else:
            logger.error(f"Unknown command: {args.command}")
            parser.print_help()
            sys.exit(1)

    except MonitorToolError as e:
        logger.error(f"Operation failed: {e}")
        sys.exit(1)
    except KeyboardInterrupt:
        logger.info("Operation cancelled by user.")
        sys.exit(130)
    except Exception as e:
        logger.exception(f"Unexpected error: {e}")
        sys.exit(2)

if __name__ == "__main__":
    main()
