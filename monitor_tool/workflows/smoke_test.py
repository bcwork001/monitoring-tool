"""
Tier 1 Smoke Test Workflow (Logic).
Matches Section 7.1 of Procedura Design Doc.
"""
import time
import logging
from typing import Dict, Any
from monitor_tool.core.agent_client import AgentSocketClient
from monitor_tool.workflows.registry import workflow

logger = logging.getLogger(__name__)

@workflow(
    name="smoke-test",
    description="Run Tier 1 smoke test with auto-reset",
    extra_args={"max_retries": {"type": int, "default": 3, "help": "Max retries for reset loop"}}
)
def execute_smoke_test(
    url: str, 
    user: str, 
    secret: str, 
    max_retries: int = 3
) -> Dict[str, Any]:
    """
    Executes the Smoke Test with Auto-Reset logic.
    
    Returns:
        Dict with "status" (pass/fail) and execution "log".
    """
    client = AgentSocketClient(url)
    logs = []
    
    def _log(msg):
        print(f"[SMOKE_TEST] {msg}", flush=True)  # Guaranteed terminal output
        logger.info(msg)
        logs.append(msg)

    _log(f"Starting Smoke Test against {url} (Retries: {max_retries})")
    
    try:
        # 1. Login
        client.login(user, secret)
        _log("Login successful.")
        
        for attempt in range(max_retries + 1):
            _log(f"--- Attempt {attempt + 1} ---")
            
            # 2. Get Snapshot (summary only)
            result = client.run_sync("worldstate_snapshot", ["--terse"], user, secret)
            
            # 3. Check Entities
            entities = result.get("entities", [])
            _log(f"Entities found: {len(entities)}")
            
            if len(entities) > 0:
                _log("[SUCCESS] World is healthy.")
                return {"status": "pass", "attempts": attempt + 1, "logs": logs}
            
            # 4. Empty World Handling
            if attempt < max_retries:
                _log("[WARNING] Empty World detected! Triggering Reset Loop...")
                
                # The Reset Sequence
                _log("-> reset_worldstate")
                client.run_sync("reset_worldstate", [], user, secret)
                
                _log("-> init_engine_block (Wait 5s)")
                client.run_sync("init_engine_block", [], user, secret, ack_timeout=180.0)
                time.sleep(5) 
                
                _log("-> init_worldstate (Wait 5s)")
                client.run_sync("init_worldstate", [], user, secret, ack_timeout=180.0)
                time.sleep(5)
            else:
                _log("[ERROR] Max retries exhausted. World is still empty.")
                
    except Exception as e:
        _log(f"[EXCEPTION] Critical failure: {e}")
        return {"status": "error", "error": str(e), "logs": logs}
        
    return {"status": "fail", "logs": logs}
