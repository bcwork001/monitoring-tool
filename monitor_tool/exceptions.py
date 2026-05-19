class MonitorToolError(Exception):
    """Base exception for all monitor tool errors."""
    pass

class AgentConnectionError(MonitorToolError):
    """Raised when connection to the Procedura agent fails."""
    pass

class AuthenticationError(MonitorToolError):
    """Raised when login fails or credentials are missing."""
    pass

class CommandExecutionError(MonitorToolError):
    """Raised when a remote command fails or returns an error status."""
    pass

class DataValidationError(MonitorToolError):
    """Raised when data validation fails (e.g. invalid world state)."""
    pass

class BitStreamReadError(MonitorToolError):
    """Raised when reading from the BitStream fails."""
    pass
