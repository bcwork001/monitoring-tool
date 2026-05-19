"""
Client module for Procedura Agent communication.

This module provides the AgentSocketClient, which handles the WebSocket
connection lifecycle and command dispatching to the remote agent.
"""
from typing import Dict, Any, List

from monitor_tool.core.base import MonitorBase
from monitor_tool.exceptions import (
    AgentConnectionError, 
    AuthenticationError, 
    CommandExecutionError
)

try:
    from procedura_sdk import RemoteAgent
except ImportError:
    RemoteAgent = None

class AgentSocketClient(MonitorBase):
    """
    Socket-based client for Procedura Agent.
    
    Wraps `procedura_sdk.RemoteAgent` which handles the WebSocket connection
    and asyncio loop internally. Thus, this client exposes a SYNCHRONOUS API.
    """

    def __init__(self, url: str):
        """
        Args:
            url: The WebSocket URL of the agent (e.g., ws://localhost:8000).
        """
        if RemoteAgent is None:
            raise ImportError("procedura_sdk is not installed or found.")
            
        self.url = url
        self._agent = RemoteAgent(url)
        self.log.debug(f"Initialized AgentSocketClient with url={url}")

    def login(self, username: str, secret: str, ack_timeout: float = 60.0) -> bool:
        """
        Authenticates with the agent using 'login_password' flow.
        Blocking call.

        Args:
            username: The username to login with.
            secret: The password/secret for the user.
            ack_timeout: Timeout in seconds waiting for ACK (default 60s).

        Returns:
            bool: True if successful.

        Raises:
            AgentConnectionError: Network issues.
            AuthenticationError: Invalid credentials.
        """
        self.log.info(f"Attempting login for user: {username}")
        try:
            # Construct credential string "user:password"
            credential = f"{username}:{secret}"
            
            # Use run() directly instead of login_password() to pass ack_timeout
            # login_password internally uses: ["--replace", "--device=cli", "--ttl=3600"]
            args = [credential, "--replace", "--device=cli", "--ttl=3600"]
            result = self._agent.run("login_password", args, ack_timeout=ack_timeout)
            
            if result.get("status") == "error":
                raise AuthenticationError(f"Login failed: {result.get('message')}")
                
            return True

        except Exception as e:
            self.log.error(f"Login failed: {e}")
            raise AgentConnectionError(f"Login connection failed: {e}") from e


    def execute_command(self, 
                            command: str, 
                            args: List[str], 
                            username: str, 
                            secret: str,
                            ack_timeout: float = 10.0,
                            final_timeout: float = 600.0) -> Dict[str, Any]:
        """
        Executes a command on the remote agent.
        Blocking call.
        
        Args:
            command: The command name to execute.
            args: List of arguments for the command.
            username: Username (for logging, token is used internally).
            secret: Secret (for logging, token is used internally).
            ack_timeout: Timeout in seconds waiting for ACK from server (default 10s).
            final_timeout: Timeout in seconds waiting for final result (default 600s).
        """
        self.log.info(f"Executing command: {command} {args}")
        
        try:
            # The SDK handles auth automatically if token is saved from login.
            # But if we want to be stateless or explicit... 
            # RemoteAgent uses saved token.
            # For this CLI, we assume login was called or token exists.
            
            # NOTE: args.user/secret are ignored here because RemoteAgent uses 
            # the internal token state. This is a slight divergence from the arguments,
            # but matches SDK behavior.
            
            result = self._agent.run(command, args, ack_timeout=ack_timeout, final_timeout=final_timeout)
            
            if isinstance(result, dict) and result.get("status") == "error":
                 # Some commands return error status in dict
                raise CommandExecutionError(f"Remote error: {result.get('message') or result}")

            return result

        except Exception as e:
            self.log.error(f"Command execution failed: {e}")
            raise CommandExecutionError(f"Execution failed: {e}") from e

    def run_sync(self, 
                 command: str, 
                 args: List[str], 
                 username: str, 
                 secret: str,
                 ack_timeout: float = 10.0,
                 final_timeout: float = 600.0) -> Dict[str, Any]:
        """
        Alias for execute_command (since execute_command IS sync now).
        Kept for compatibility with handler.
        
        Args:
            ack_timeout: Timeout in seconds waiting for ACK from server (default 10s).
            final_timeout: Timeout in seconds waiting for final result (default 600s).
        """
        return self.execute_command(command, args, username, secret, ack_timeout=ack_timeout, final_timeout=final_timeout)
