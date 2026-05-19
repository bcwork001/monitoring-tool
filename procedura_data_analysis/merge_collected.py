#!/usr/bin/env python3
"""
Merge multiple collected JSON files into one, with collection_phase and source_file tags.
Output: raw_merged_all.json (one array; each item has collection_phase and source_file).
"""
from __future__ import annotations

import json
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
OUTPUT_PATH = SCRIPT_DIR / "raw_merged_all.json"

# (path relative to script, collection_phase tag)
SOURCES = [
    ("raw_phase1_22x3.json", "phase1"),
    ("raw_phase1_2x10.json", "phase1"),
    ("raw_phase2_50.json", "phase2"),
    ("raw_phase2_continue_100.json", "phase2"),
]


def main():
    merged = []
    for rel_path, phase_tag in SOURCES:
        path = SCRIPT_DIR / rel_path
        if not path.exists():
            print(f"Skip (not found): {path}")
            continue
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, list):
            data = [data]
        for i, item in enumerate(data):
            rec = dict(item)
            rec["collection_phase"] = phase_tag
            rec["source_file"] = rel_path
            merged.append(rec)
        print(f"  {rel_path}: {len(data)} items -> collection_phase={phase_tag}")

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(merged, f, indent=2, ensure_ascii=False)

    print(f"Wrote {len(merged)} total records -> {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
