import logging
import logging.config
import sys
from typing import Any, Dict

class MonitorToolLogging:
    """
    Centralized logging configuration class.
    Forces all logs through the root logger to ensure terminal visibility
    regardless of framework interception (Uvicorn/FastAPI).
    """
    
    DEFAULT_FORMAT = "[%(asctime)s] [%(levelname)s] [%(name)s]: %(message)s"
    DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

    @classmethod
    def get_config(cls, stream: str = "ext://sys.stderr") -> Dict[str, Any]:
        """Provides a robust unified logging configuration."""
        return {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {
                "standard": {
                    "format": cls.DEFAULT_FORMAT,
                    "datefmt": cls.DATE_FORMAT,
                },
            },
            "handlers": {
                "console": {
                    "class": "logging.StreamHandler",
                    "formatter": "standard",
                    "stream": stream,
                },
            },
            "loggers": {
                "": {  # Root logger - the ultimate sink
                    "handlers": ["console"],
                    "level": "INFO",
                },
                "monitor_tool": {
                    "level": "INFO",
                    "propagate": True,  # Let it flow to the root console handler
                },
                "uvicorn": {
                    "level": "INFO",
                    "propagate": True,
                },
            },
        }

    @classmethod
    def configure_cli(cls):
        """Configure for CLI (stderr)."""
        logging.config.dictConfig(cls.get_config(stream="ext://sys.stderr"))

    @classmethod
    def get_api_log_config(cls) -> Dict[str, Any]:
        """Configure for API/Uvicorn (stdout)."""
        return cls.get_config(stream="ext://sys.stdout")

def setup_logger(name: str = "monitor_tool") -> logging.Logger:
    """Standard logger factory."""
    return logging.getLogger(name)

# Default instance for the project
logger = setup_logger()
function_logger = logger
