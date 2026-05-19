"""
CLI Argument Parser definition.

Automatically discovers and registers workflows from the registry.
"""
import argparse

from monitor_tool.core.settings import settings
from monitor_tool.workflows import WorkflowRegistry

def create_parser() -> argparse.ArgumentParser:
    """
    Creates and configures the ArgumentParser for the application.
    Workflows are auto-discovered from the registry.
    """
    parser = argparse.ArgumentParser(description="Procedura Monitor Tool")
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # --- Group 1: Agent Communication ---
    
    # Login Command
    cmd_login = subparsers.add_parser("login", help="Test agent authentication")
    _add_agent_args(cmd_login)

    # Run Command
    cmd_run = subparsers.add_parser("run", help="Run a command on the agent")
    cmd_run.add_argument("command_name", help="Procedura command to run (e.g. status)")
    cmd_run.add_argument("command_args", nargs="*", help="Arguments for the command")
    _add_agent_args(cmd_run)

    # --- Group 2: Storage Inspection ---

    # Events Command
    cmd_events = subparsers.add_parser("events", help="Read local Stack events")
    cmd_events.add_argument("--limit", type=int, default=20, help="Number of events")
    cmd_events.add_argument("--filter-cmd", help="Filter by command name")
    cmd_events.add_argument("--root", help="Override world root path")

    # Inspect Command
    cmd_inspect = subparsers.add_parser("inspect", help="Inspect Chain State file")
    cmd_inspect.add_argument("path", help="File or Directory path")

    # --- Group 3: Workflows (Auto-discovered) ---
    for name, info in WorkflowRegistry.all().items():
        cmd = subparsers.add_parser(name, help=info.description)
        _add_agent_args(cmd)
        
        # Add extra arguments defined in the workflow
        for arg_name, arg_config in info.extra_args.items():
            cmd.add_argument(
                f"--{arg_name.replace('_', '-')}",
                type=arg_config.get("type", str),
                default=arg_config.get("default"),
                help=arg_config.get("help", "")
            )

    # Serve Command (API)
    cmd_serve = subparsers.add_parser("serve", help="Start the FastAPI Monitor Server")
    cmd_serve.add_argument("--host", default="0.0.0.0", help="Host to bind to")
    cmd_serve.add_argument("--port", type=int, default=9000, help="Port to bind to")

    return parser

def _add_agent_args(parser: argparse.ArgumentParser):
    """Helper to add standard agent connection arguments."""
    parser.add_argument("--url", default=settings.agent_url, help="Agent WebSocket URL")
    parser.add_argument("--user", default=settings.agent_user, help="Username")
    parser.add_argument("--secret", default=settings.agent_secret, help="Secret/Password")

# Alias for compatibility
get_parser = create_parser
