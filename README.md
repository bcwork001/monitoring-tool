# Procedura Monitor Tool

---

## 🏗️ Architecture Overview

The project is structured into four specialized layers to ensure separation of concerns and ease of maintenance:

```
monitor_tool/ (root)
├── monitor_tool/   # Main Application
│   ├── core/       # Clients, settings, base classes
│   ├── api/        # FastAPI service
│   ├── cli/        # Command-line interface
│   └── workflows/  # Auto-discovered workflow modules ⭐
├── procedura_sdk/  # Internal SDK (merged)
└── stack/          # Core Data Structures (merged)
    ├── modules/
    └── utils/
```

1.  **Core Layer (`/core`)**: Centralized business logic, reusable clients (`AgentSocketClient`), data readers (`ChainStateReader`), and global configuration (`Settings`).
2.  **API Layer (`/api`)**: A standalone **FastAPI** service for remote monitoring and automation, featuring versioned standard endpoints (`/api/v1`).
3.  **CLI Layer (`/cli`)**: A feature-rich command-line interface for manual inspection, debugging, and administrative tasks.
4.  **Workflows (`/workflows`)**: Auto-discovered workflow modules using the `@workflow` decorator. Add new workflows without modifying CLI or API code!

---

## 🚀 Key Features

### 1. Automated Smoke Test & Reset Loop (Tier 1)
-   **Self-Healing**: Automatically detects "Empty World" states.
-   **Reset Loop**: Gracefully handles failures by triggering a standard recovery sequence: `Reset` -> `Init Engine` -> `Init World` -> `Retry`.
-   **Logic Source**: Implements Figure 4 of the *Procedura Design Doc*.

### 2. Standalone API Service
-   **Industry Standard**: Decoupled from CLI logic using independent entry points.
-   **Interactive Docs**: Built-in Swagger UI for exploring and testing endpoints.
-   **Dynamic Workflows**: `GET /api/v1/workflows` lists all available workflows.

### 3. Modular Storage Inspection
-   **Binary Decoding**: Native support for decoding Procedura Chain State files (Base85 + Zstandard).
-   **Event Tracking**: Specialized readers for local event streams.

---

## 🛠️ Getting Started

### Prerequisites
-   [UV](https://github.com/astral-sh/uv) (Recommended) or Python 3.10+

### Configuration
The tool uses a centralized settings system (`pydantic-settings`). Configure via environment variables or a `.env` file. All variables must be prefixed with `PROCEDURA_`.

**Example `.env` file:**
```env
# Agent Connection Settings
PROCEDURA_AGENT_URL=wss://your-server.com:33001
PROCEDURA_USER=admin
PROCEDURA_SECRET=secret

# API Server Settings
PROCEDURA_API_HOST=0.0.0.0
PROCEDURA_API_PORT=9000
PROCEDURA_API_RELOAD=True
```

### Running the CLI
```bash
# General help
uv run monitor-tool --help

# Run smoke test (auto-uses .env defaults)
uv run monitor-tool smoke-test

# Run with custom settings
uv run monitor-tool smoke-test --url wss://your-server.com:33001 --user admin --retries 5

# Run agent commands
uv run monitor-tool run status
```

### Running the API Server
```bash
# Launch the standalone API service
uv run monitor-tool-api
```

- **Interactive Documentation**: `http://localhost:9000/docs` (Swagger UI)
- **List Workflows**: `GET /api/v1/workflows`
- **Run Workflow**: `POST /api/v1/workflow/{workflow-name}`

---

## ➕ Adding New Workflows

Adding a new workflow is simple with the **Registry Pattern**:

### Step 1: Create the workflow file

```python
# monitor_tool/workflows/my_health_check.py

from typing import Dict, Any
from monitor_tool.workflows.registry import workflow
from monitor_tool.core.agent_client import AgentSocketClient

@workflow(
    name="health-check",
    description="Custom health check workflow",
    extra_args={
        "timeout": {"type": int, "default": 30, "help": "Timeout in seconds"},
        "verbose": {"type": bool, "default": False, "help": "Enable verbose output"}
    }
)
def execute_health_check(
    url: str, 
    user: str, 
    secret: str, 
    timeout: int = 30,
    verbose: bool = False
) -> Dict[str, Any]:
    """Your workflow logic here."""
    client = AgentSocketClient(url)
    client.login(user, secret)
    
    # Your checks...
    result = client.run_sync("status", [], user, secret, ack_timeout=float(timeout))
    
    return {"status": "pass", "data": result}
```

### Step 2: Register in `__init__.py`

```python
# monitor_tool/workflows/__init__.py

from monitor_tool.workflows import smoke_test
from monitor_tool.workflows import my_health_check  # Add this line
```

### That's it! ✨

Your workflow is now available:
- **CLI**: `uv run monitor-tool health-check --timeout 60`
- **API**: `POST /api/v1/workflow/health-check`

---

## 📝 License
MIT © 2025 Procedura Corp.
