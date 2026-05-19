"""
Workflow Registry - Central registration for all workflows.

Usage:
    @workflow(name="my-workflow", description="My awesome workflow")
    def execute_my_workflow(url: str, user: str, secret: str, **kwargs) -> Dict[str, Any]:
        ...
"""
from typing import Dict, Any, Callable, Optional
from dataclasses import dataclass, field

@dataclass
class WorkflowInfo:
    """Metadata for a registered workflow."""
    name: str
    description: str
    func: Callable
    extra_args: Dict[str, Any] = field(default_factory=dict)  # {arg_name: {"type": int, "default": 3, "help": "..."}}

class WorkflowRegistry:
    """Singleton registry for all workflows."""
    _instance = None
    _workflows: Dict[str, WorkflowInfo] = {}
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    @classmethod
    def register(cls, name: str, description: str, extra_args: Optional[Dict] = None):
        """Decorator to register a workflow function."""
        def decorator(func: Callable):
            cls._workflows[name] = WorkflowInfo(
                name=name,
                description=description,
                func=func,
                extra_args=extra_args or {}
            )
            return func
        return decorator
    
    @classmethod
    def get(cls, name: str) -> Optional[WorkflowInfo]:
        return cls._workflows.get(name)
    
    @classmethod
    def all(cls) -> Dict[str, WorkflowInfo]:
        return cls._workflows
    
    @classmethod
    def execute(cls, name: str, url: str, user: str, secret: str, **kwargs) -> Dict[str, Any]:
        """Execute a workflow by name."""
        workflow = cls.get(name)
        if not workflow:
            raise ValueError(f"Unknown workflow: {name}")
        return workflow.func(url, user, secret, **kwargs)


# Convenience decorator
def workflow(name: str, description: str, extra_args: Optional[Dict] = None):
    """
    Decorator to register a workflow.
    
    Args:
        name: CLI/API name (e.g., "smoke-test")
        description: Help text
        extra_args: Additional arguments {name: {"type": int, "default": 3, "help": "..."}}
    
    Example:
        @workflow("smoke-test", "Run Tier 1 smoke test", {"max_retries": {"type": int, "default": 3}})
        def execute_smoke_test(url, user, secret, max_retries=3):
            ...
    """
    return WorkflowRegistry.register(name, description, extra_args)
