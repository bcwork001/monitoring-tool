# Procedura Worldstate Data Collection Script

This script collects worldstate snapshots from a Procedura agent server via WebSocket for analysis. It supports two collection modes:

- **Phase 1**: Preset locations with catalog-based initialization
- **Phase 2**: Random coordinates with coordinate-based initialization

## Prerequisites

- Python 3.8+
- Run with **`uv run python`** (or ensure `procedura_sdk` is installed and on `PYTHONPATH`)
- Access to a Procedura agent server (WebSocket URL)

**Ports:** Phase 1 uses **33002** (set in `.env` as `PROCEDURA_AGENT_URL`). Phase 2 uses **33001** (override when running: `PROCEDURA_AGENT_URL=wss://...33001`).

## Configuration

Set environment variables (or use `.env` file):

```bash
PROCEDURA_AGENT_URL=wss://your-server:port
PROCEDURA_USER=your_username
PROCEDURA_SECRET=your_secret
PROCEDURA_SSL_SKIP_VERIFY=1  # Optional: skip SSL verification
```

## Usage

### Phase 1: Preset Locations

Collect worldstate snapshots from predefined locations using catalog files:

```bash
uv run python collect_worldstates.py \
  --locations-file preset_locations.json \
  --mode full \
  --samples-per-location 3 \
  --output raw_phase1.json
```
(Phase 1 uses PROCEDURA_AGENT_URL from .env, typically port 33002.)

**Key Options:**
- `--locations-file`: JSON file with preset locations (name, file, lat, lon)
- `--mode full`: Full initialization (init_anchor + init_worldstate + snapshot)
- `--samples-per-location N`: Number of samples per location
- `--reinit-each-sample`: Re-run init for each sample (ensures each sample is a new world generation)
- `--start-location N`: Start from Nth location (1-based)
- `--max-locations N`: Limit to first N locations

**Example:**
```bash
# Collect 3 samples from each of 24 locations (72 total)
uv run python collect_worldstates.py \
  --locations-file preset_locations.json \
  --mode full \
  --samples-per-location 3 \
  --reinit-each-sample \
  --output raw_phase1_24x3.json
```

### Phase 2: Random Coordinates

Collect worldstate snapshots from random coordinates within the Continental US:

```bash
# Use port 33001 for Phase 2
PROCEDURA_AGENT_URL=wss://your-server:33001 uv run python collect_worldstates.py \
  --phase2-only \
  -n 100 \
  --output raw_phase2.json
```

**How it works:**
1. Generates random (lat, lon) within Continental US bbox
2. Converts WGS84 to EPSG:3857 Web Mercator coordinates
3. Runs: `change_anchor(X, Y, 0)` → `init_worldstate` → `worldstate_snapshot`
4. Each sample uses long timeouts (ack=600s, final=1200s) to handle slow LLM generation

**Example:**
```bash
# Collect 100 random coordinate samples (Windows PowerShell: set env then run)
# $env:PROCEDURA_AGENT_URL="wss://your-server:33001"
# uv run python collect_worldstates.py --phase2-only -n 100 --output raw_phase2_100.json
```

## Output Format

Each collected sample is saved as a JSON object with:

**Phase 1:**
```json
{
  "name": "Las Vegas",
  "file": "las_vegas.md",
  "lat": 36.1699,
  "lon": -115.1398,
  "location_index": 14,
  "sample_in_location": 1,
  "index": 1,
  "result": { ... }
}
```

**Phase 2:**
```json
{
  "phase": "random",
  "random_index": 1,
  "lat": 42.6888,
  "lon": -96.9350,
  "mercator_x": "-10790759",
  "mercator_y": "5264721",
  "index": 1,
  "result": { ... }
}
```

## Features

- **Incremental saving**: Data is saved after each sample, so interrupting the script preserves collected data
- **Error handling**: Failed samples are logged and skipped, allowing collection to continue
- **Configurable timeouts**: Long timeouts for init commands to handle slow LLM generation
- **Random delays**: Phase 2 includes random delays (5-8s) between samples to avoid server overload

## Timeouts

- **Phase 1 init commands**: ack=1200s, final=2400s
- **Phase 2 commands**: ack=1200s, final=2400s
- **Other commands**: ack=600s, final=2400s

## Quick test (2 samples each)

```bash
# Phase 1 (2 locations × 1 sample) — uses .env URL (port 33002)
uv run python collect_worldstates.py --locations-file preset_locations.json --mode full --samples-per-location 1 --max-locations 2 --reinit-each-sample --output test_phase1_2samples.json

# Phase 2 (2 random coords) — use port 33001
# PowerShell:
$env:PROCEDURA_AGENT_URL="wss://vt.vm.scorchedserver.com:33001"
uv run python collect_worldstates.py --phase2-only -n 2 --output test_phase2_2samples.json
```

## Notes

- Always use **`uv run python`** so the script finds `procedura_sdk` and dependencies.
- The script saves data incrementally, so you can safely interrupt and resume collection.
- Phase 2 requires the server to support `change_anchor` command with EPSG:3857 coordinates.
- For Phase 1, each location must have a corresponding catalog file (`.md`) for initialization.
