import uvicorn
import json
from monitor_tool.core.settings import settings
from monitor_tool.workflows import WorkflowRegistry

def handle_workflow(args):
    """Generic handler for any registered workflow."""
    # Extract standard args
    url = args.url
    user = args.user
    secret = args.secret
    
    # Extract extra args based on workflow definition
    workflow_info = WorkflowRegistry.get(args.command)
    extra_kwargs = {}
    for arg_name in workflow_info.extra_args.keys():
        # argparse converts --max-retries to max_retries
        attr_name = arg_name.replace('-', '_')
        if hasattr(args, attr_name):
            extra_kwargs[arg_name] = getattr(args, attr_name)
    
    # Execute workflow
    result = WorkflowRegistry.execute(args.command, url, user, secret, **extra_kwargs)
    print(json.dumps(result, indent=2))

def handle_serve(args):
    """Starts the uvicorn server for the FastAPI app using CLI args."""
    from monitor_tool.utils.logger import MonitorToolLogging
    print(f"Starting Monitor Tool API on http://{args.host}:{args.port}")
    uvicorn.run(
        "monitor_tool.api.app:app", 
        host=args.host, 
        port=args.port, 
        reload=settings.api_reload, 
        log_config=MonitorToolLogging.get_api_log_config()
    )

def start_api():
    """Independent entry point for starting the API server using global settings."""
    from monitor_tool.utils.logger import MonitorToolLogging
    print(f"Starting Monitor Tool API on http://{settings.api_host}:{settings.api_port}")
    uvicorn.run(
        "monitor_tool.api.app:app", 
        host=settings.api_host, 
        port=settings.api_port, 
        reload=settings.api_reload, 
        log_config=MonitorToolLogging.get_api_log_config()
    )

# Keep old name for backwards compatibility
handle_smoke_test = handle_workflow
