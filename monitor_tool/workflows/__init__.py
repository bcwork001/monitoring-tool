"""
Workflows package.

All workflow modules are auto-imported here so their @workflow decorators register automatically.
"""
# Auto-import all workflow modules to trigger registration
from monitor_tool.workflows import smoke_test

# Re-export registry for external use
from monitor_tool.workflows.registry import WorkflowRegistry, workflow

__all__ = ["WorkflowRegistry", "workflow"]
