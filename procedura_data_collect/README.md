# Procedura Worldstate Data Collection

This folder contains the data collection script and sample data for Procedura worldstate snapshots.

## Contents

- **collect_worldstates.py** — Main script (Phase 1: preset locations; Phase 2: random coordinates)
- **README_COLLECT.md** — Full usage and options (English)
- **preset_locations.json** — 24 preset locations for Phase 1
- **raw_phase1_22x3.json** — 66 samples (22 locations × 3)
- **raw_phase1_2x10.json** — 20 samples (2 locations × 10)
- **raw_phase2_50.json** — Phase 2 random-coord samples

## Quick start

From the **repository root** (parent of this folder):

```bash
# Phase 1 (2 locations, 1 sample each)
uv run python procedura_data_collect/collect_worldstates.py \
  --locations-file procedura_data_collect/preset_locations.json \
  --mode full --samples-per-location 1 --max-locations 2 \
  --reinit-each-sample -o procedura_data_collect/out_phase1.json

# Phase 2 (set PROCEDURA_AGENT_URL to port 33001, then)
uv run python procedura_data_collect/collect_worldstates.py \
  --phase2-only -n 2 -o procedura_data_collect/out_phase2.json
```

See **README_COLLECT.md** for configuration, ports (33002 vs 33001), and full options.
