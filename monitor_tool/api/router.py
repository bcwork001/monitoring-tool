from fastapi import APIRouter, HTTPException, Body, BackgroundTasks
from typing import Dict, Any, Optional
import json
from datetime import datetime
from pathlib import Path
from pydantic import BaseModel

from monitor_tool.api.models import CommandRequest
from monitor_tool.core.agent_client import AgentSocketClient
from monitor_tool.core.settings import settings
from monitor_tool.core.storage_writer import StorageWriter
from monitor_tool.workflows import WorkflowRegistry

router = APIRouter()


# Dynamic request model for workflows
class WorkflowRequest(BaseModel):
    url: Optional[str] = None
    user: Optional[str] = None
    secret: Optional[str] = None
    # Extra args will be passed as **kwargs

@router.get("/health")
def health():
    return {"status": "ok", "service": "monitor-tool-api"}

@router.get("/workflows")
def list_workflows():
    """List all available workflows."""
    return {
        name: {"description": info.description, "extra_args": list(info.extra_args.keys())}
        for name, info in WorkflowRegistry.all().items()
    }

@router.post("/workflow/{workflow_name}")
def run_workflow(workflow_name: str, req: Dict[str, Any] = Body(default={})):
    """
    Execute any registered workflow by name.
    """
    workflow_info = WorkflowRegistry.get(workflow_name)
    if not workflow_info:
        raise HTTPException(status_code=404, detail=f"Workflow '{workflow_name}' not found")
    
    # Extract standard args
    url = req.get("url") or settings.agent_url
    user = req.get("user") or settings.agent_user
    secret = req.get("secret") or settings.agent_secret
    
    # Extract extra args
    extra_kwargs = {}
    for arg_name, arg_config in workflow_info.extra_args.items():
        if arg_name in req:
            extra_kwargs[arg_name] = req[arg_name]
        elif "default" in arg_config:
            extra_kwargs[arg_name] = arg_config["default"]
    
    try:
        # Note: Workflows are currently synchronous and complex, so we don't auto-background them easily
        # without further refactoring. For now, we only background the simple 'command' endpoint persistence.
        result = WorkflowRegistry.execute(workflow_name, url, user, secret, **extra_kwargs)
        if result.get("status") == "error":
            raise HTTPException(status_code=500, detail=result)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Keep backwards compatible endpoint
@router.post("/smoke-test")
def smoke_test(req: Dict[str, Any] = Body(default={})):
    """Backwards compatible smoke-test endpoint."""
    return run_workflow("smoke-test", req)

def _save_api_json(command: str, result: Any):
    """Refactored helper to save JSON output from API calls."""
    try:
        output_dir = Path("api_output") # Distinguish from cli_output
        output_dir.mkdir(exist_ok=True)
        
        timestamp = datetime.now().isoformat().replace(":", "-")
        safe_cmd = "".join(c for c in command if c.isalnum() or c in ('_', '-'))
        filename = f"api_{safe_cmd}_{timestamp}.json"
        
        with open(output_dir / filename, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2)
    except Exception as e:
        # Just log error, don't crash the background task thread
        print(f"Error saving API JSON: {e}")

@router.post("/command")
def run_command(req: CommandRequest = Body(...), background_tasks: BackgroundTasks = None):
    url = req.url or settings.agent_url
    user = req.user or settings.agent_user
    secret = req.secret or settings.agent_secret
    
    try:
        client = AgentSocketClient(url)
        client.login(user, secret)
        result = client.run_sync(req.command, req.args, user, secret)
        
        # Enqueue persistence tasks
        if background_tasks:
            writer = StorageWriter()
            background_tasks.add_task(writer.write_result, req.command, req.args, result)
            background_tasks.add_task(_save_api_json, req.command, result)
            
        return {"command": req.command, "result": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
