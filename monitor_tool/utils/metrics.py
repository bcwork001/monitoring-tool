import time
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

from typing import Any, Dict, Optional

class MetricsTracker:
    def __init__(self):
        self.metrics = {
            "session_id": datetime.now().strftime("%Y%m%d_%H%M%S"),
            "events": []
        }
        self.current_event = None

    def start_command(self, command: str, args: list):
        """Starts tracking a new command execution."""
        self.current_event = {
            "command": command,
            "args": self._redact_list(args),
            "start_time": time.time(),
            "timestamps": {
                "start": datetime.now().isoformat()
            },
            "metrics": {}
        }
    
    def record_ack(self):
        """Records the time when the agent acknowledged the command (network latency)."""
        if self.current_event:
            now = time.time()
            self.current_event["timestamps"]["ack"] = datetime.now().isoformat()
            self.current_event["metrics"]["network_latency_ms"] = (now - self.current_event["start_time"]) * 1000

    def record_io_start(self):
        """Records start of local IO/Persistence."""
        if self.current_event:
            self.current_event["_io_start"] = time.time()

    def record_io_end(self):
        """Records end of local IO/Persistence."""
        if self.current_event and "_io_start" in self.current_event:
            duration = (time.time() - self.current_event["_io_start"]) * 1000
            self.current_event["metrics"]["io_latency_ms"] = duration
            del self.current_event["_io_start"]

    def finalize(self, success: bool, result_payload: Optional[Dict] = None):
        """Finalizes the event, calculates totals, and persists."""
        if not self.current_event:
            return

        now = time.time()
        self.current_event["success"] = success
        self.current_event["timestamps"]["final"] = datetime.now().isoformat()
        
        total_duration = (now - self.current_event["start_time"]) * 1000
        self.current_event["metrics"]["total_duration_ms"] = total_duration

        if result_payload:
            # Calculate payload size
            try:
                payload_json = json.dumps(result_payload)
                self.current_event["metrics"]["response_size_bytes"] = len(payload_json)
            except:
                self.current_event["metrics"]["response_size_bytes"] = 0

        # Add to session events
        self.metrics["events"].append(self.current_event)
        
        # Persist
        self._save_metrics()
        
        # Reset current event
        self.current_event = None

    def _save_metrics(self):
        # 1. Save to disk (human readable)
        output_dir = Path("metrics_logs")
        output_dir.mkdir(exist_ok=True)
        
        filename = f"session_{self.metrics['session_id']}.json"
        with open(output_dir / filename, "w", encoding="utf-8") as f:
            json.dump(self.metrics, f, indent=2)

    def _redact_list(self, args: list) -> list:
        """Simple redaction for argument list."""
        redacted = []
        for arg in args:
            # Heuristic: redact if looks like a key or long hash
            if len(arg) > 50 or "key" in arg.lower() or "token" in arg.lower():
                redacted.append("[REDACTED]")
            else:
                redacted.append(arg)
        return redacted
