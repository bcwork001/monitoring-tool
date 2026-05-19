import logging
from typing import Optional

class MonitorBase:
    """
    Base class for all monitor tool components (Services, Clients, etc.).
    
    This acts as the standardized foundation for the application.
    Currently provides:
    - Automatic, context-aware logging via `self.log`.
    """
    _log: Optional[logging.Logger] = None

    @property
    def log(self) -> logging.Logger:
        """
        Returns a logger named after the specific class (e.g., monitor_tool.core.inspector.ChainInspector).
        """
        if self._log is None:
            self._log = logging.getLogger(
                f"{self.__class__.__module__}.{self.__class__.__name__}"
            )
        return self._log
