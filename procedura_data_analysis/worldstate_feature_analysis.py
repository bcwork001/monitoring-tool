#!/usr/bin/env python3
"""
World State Data Mining and Feature Analysis
--------------------------------------------
Analyzes LLM-generated world state payloads for:
  1. Baseline feature distributions (descriptive statistics)
  2. Mutual exclusion & co-occurrence (climate vs structures/tags)
  3. Rule-based anomaly detection (CSC/GIC violations)

How this satisfies the task:
  - Step 1: Extracts structures (environment.structures), climate_zone (climate_baseline),
    natural_features (environment.natural_features); plots top-10 bar charts and saves
    frequency CSVs (baseline feature distribution).
  - Step 2: Builds co-occurrence matrices: climate_zone x structure presence, and
    climate_zone x environment_lore.tags (parsed from string); saves heatmaps and CSVs.
    Contradictions (e.g. Temperate zone with "tropical" in tags) are listed in
    step2_climate_tag_contradictions.csv.
  - Step 3: Rule A (CSC): structures empty but lore.structural non-empty (ghost objects).
    Rule B (GIC): Temperate/Cold zone but tags contain equatorial/tropical/jungle.
    Exports anomalies_report.csv.

Data paths (actual JSON): result.environment.structures, .natural_features,
  .climate_baseline.climate_zone; result.tags (string); result.lore.structural.
  result.environment.infrastructure is NOT used (Lead Engineer directive).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
# Input: set to raw_phase2_count_55.json for 55 samples, or raw_phase2_continue_100.json.
#        Or pass path as first CLI arg: python worldstate_feature_analysis.py raw_phase2_count_55.json
SCRIPT_DIR = Path(__file__).resolve().parent
INPUT_JSON = SCRIPT_DIR / "raw_phase2_continue_100.json"
OUTPUT_DIR = SCRIPT_DIR / "analysis_output"
CHART_DPI = 150
SEED = 42

# Rule B: words that contradict "Temperate" or "Cold" climate_zone (GIC violation)
CLIMATE_HALLUCINATION_KEYWORDS = ("equatorial", "tropical", "jungle")

# Rule C (CSC-3): predator keywords in text when has_predators=False
PREDATOR_KEYWORDS = ["predator", "beast", "coyote", "bear", "alligator", "wolf", "wild boar"]
# Rule D (TCC-2): weather/tempo mismatch
HOT_KEYWORDS = ["scorching", "baking sun", "midday sun beats down", "heat", "sweat"]
CLEAR_KEYWORDS = ["clear blue sky", "sunny", "dust storm"]
# Rule E (GIC-1): water feature hallucination
WATER_NATURAL_KEYWORDS = ["river", "lake", "ocean", "stream", "wetland", "creek", "pond", "sea", "swamp"]


def load_worldstates(path: Path) -> list[dict]:
    """Load JSON list of world state objects. Each has lat, lon, result."""
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        data = [data]
    return data


def safe_get(obj: dict, *keys: str, default=None):
    for key in keys:
        if isinstance(obj, dict) and key in obj:
            obj = obj[key]
        else:
            return default
    return obj


def parse_tags_string(tags_val) -> list[str]:
    """
    environment_lore.tags can be a string representation of a list, e.g.:
    '["Agrarian", "Sustainable", "Decentralized"]' or '["coast", "equatorial", "tropical"]'.
    Parse to list of strings; return [] if invalid or not a string.
    """
    if tags_val is None:
        return []
    if isinstance(tags_val, list):
        return [str(t).strip() for t in tags_val]
    if not isinstance(tags_val, str):
        return []
    s = tags_val.strip()
    if not s:
        return []
    try:
        parsed = json.loads(s)
        return [str(x).strip() for x in parsed] if isinstance(parsed, list) else []
    except json.JSONDecodeError:
        # Fallback: extract quoted tokens
        return re.findall(r'"([^"]*)"', s)


def get_environment(row: dict) -> dict:
    """Return result.environment (avoid touching .infrastructure)."""
    return safe_get(row, "result", "environment") or {}


def get_structures(env: dict) -> dict:
    """result.environment.structures (dict of struct_* -> {name: ...})."""
    return env.get("structures") or {}


def get_natural_features(env: dict) -> list:
    """result.environment.natural_features (list of strings)."""
    return env.get("natural_features") or []


def get_climate_zone(env: dict) -> str:
    """result.environment.climate_baseline.climate_zone."""
    baseline = env.get("climate_baseline") or {}
    return (baseline.get("climate_zone") or "").strip()


def get_lore_structural(row: dict) -> list:
    """
    LLM-hallucinated structures. Tries paths in order (schema-drift fallback):
    1. result.lore.structural
    2. result.environment.lore.structural
    3. result.environment_lore.lore.structural
    4. result.environment.environment_lore.lore.structural
    Returns [] if none exist or value is not a list.
    """
    result = safe_get(row, "result") or {}
    env = result.get("environment") or {}
    env_lore = env.get("environment_lore") or {}
    result_env_lore = result.get("environment_lore") or {}

    for candidate in (
        safe_get(result, "lore", "structural"),
        safe_get(env, "lore", "structural"),
        safe_get(result_env_lore, "lore", "structural"),
        safe_get(env_lore, "lore", "structural"),
    ):
        if candidate is not None and isinstance(candidate, list):
            return candidate
    return []


def get_lore_tags_parsed(row: dict) -> list[str]:
    """
    Tags (string or list) parsed to list of strings. Tries paths in order (schema-drift fallback):
    1. result.tags
    2. result.environment.tags
    3. result.environment_lore.tags
    4. result.environment.environment_lore.tags
    Returns [] if none exist.
    """
    result = safe_get(row, "result") or {}
    env = result.get("environment") or {}
    env_lore = env.get("environment_lore") or {}
    result_env_lore = result.get("environment_lore") or {}

    for tags_val in (
        result.get("tags"),
        env.get("tags"),
        result_env_lore.get("tags"),
        env_lore.get("tags"),
    ):
        if tags_val is not None:
            parsed = parse_tags_string(tags_val)
            if parsed is not None:
                return parsed
    return []


def get_env_scalar(row: dict) -> dict:
    """env_scalar (schema drift: result.env_scalar or result.environment.env_scalar)."""
    result = safe_get(row, "result") or {}
    return result.get("env_scalar") or safe_get(result, "environment", "env_scalar") or {}


def get_current_weather(row: dict) -> dict:
    """current_weather (schema drift: result.current_weather or result.environment.current_weather)."""
    result = safe_get(row, "result") or {}
    return result.get("current_weather") or safe_get(result, "environment", "current_weather") or {}


def get_desc_local(row: dict) -> str:
    """desc_local (schema drift: result.desc_local or result.environment.desc_local)."""
    result = safe_get(row, "result") or {}
    return result.get("desc_local") or safe_get(result, "environment", "desc_local") or ""


def get_hazards(row: dict) -> str:
    """hazards from environment_lore.environment.hazards (schema drift fallback)."""
    result = safe_get(row, "result") or {}
    env = result.get("environment") or {}
    env_lore = env.get("environment_lore") or result.get("environment_lore") or {}
    env_inner = env_lore.get("environment") or {}
    return env_inner.get("hazards") or ""


def get_lore_water_features(row: dict) -> list:
    """waterFeatures from lore.environmental (schema drift fallback)."""
    result = safe_get(row, "result") or {}
    lore = result.get("lore") or (result.get("environment_lore") or {}).get("lore") or safe_get(result, "environment", "environment_lore", "lore") or safe_get(result, "environment", "lore") or {}
    environmental = lore.get("environmental") or {}
    return environmental.get("waterFeatures") or []


# ---------------------------------------------------------------------------
# Step 1: Baseline Feature Distribution (Descriptive Statistics)
# ---------------------------------------------------------------------------
def step1_baseline_distributions(rows: list[dict]) -> None:
    """
    Extract and flatten:
    - Top 10 Built Structures (environment.structures)
    - Climate Zones (climate_baseline.climate_zone)
    - Top 10 Natural Features (environment.natural_features)
    Save bar chart PNGs and summary CSVs.
    """
    all_structures = []
    climate_zones = []
    all_natural = []

    for r in rows:
        env = get_environment(r)
        for sid, s in get_structures(env).items():
            name = (s.get("name") or "").strip()
            if name:
                all_structures.append(name)
        zone = get_climate_zone(env)
        if zone:
            climate_zones.append(zone)
        for n in get_natural_features(env):
            if isinstance(n, str) and n.strip():
                all_natural.append(n.strip())

    # Counts
    struct_counts = pd.Series(all_structures).value_counts()
    climate_counts = pd.Series(climate_zones).value_counts()
    natural_counts = pd.Series(all_natural).value_counts()

    top10_structures = struct_counts.head(10)
    top10_natural = natural_counts.head(10)

    # Save CSVs
    struct_counts.to_csv(OUTPUT_DIR / "step1_structures_frequency.csv", header=["count"])
    climate_counts.to_csv(OUTPUT_DIR / "step1_climate_zone_frequency.csv", header=["count"])
    natural_counts.to_csv(OUTPUT_DIR / "step1_natural_features_frequency.csv", header=["count"])

    # Bar charts
    fig, axes = plt.subplots(1, 3, figsize=(14, 5))

    top10_structures.sort_values().plot.barh(ax=axes[0], color="steelblue", edgecolor="navy", alpha=0.85)
    axes[0].set_title("Top 10 Built Structures (environment.structures)")
    axes[0].set_xlabel("Count")
    axes[0].tick_params(axis="y", labelsize=8)

    climate_counts.sort_values().plot.bar(ax=axes[1], color="teal", edgecolor="darkgreen", alpha=0.85)
    axes[1].set_title("Climate Zones (climate_baseline.climate_zone)")
    axes[1].set_ylabel("Count")
    plt.setp(axes[1].xaxis.get_majorticklabels(), rotation=45, ha="right")

    top10_natural.sort_values().plot.barh(ax=axes[2], color="forestgreen", edgecolor="darkgreen", alpha=0.85)
    axes[2].set_title("Top 10 Natural Features (natural_features)")
    axes[2].set_xlabel("Count")
    axes[2].tick_params(axis="y", labelsize=8)

    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / "step1_baseline_distributions.png", dpi=CHART_DPI, bbox_inches="tight")
    plt.close()
    print("Step 1 done: baseline distributions -> step1_*.csv and step1_baseline_distributions.png")


# ---------------------------------------------------------------------------
# Step 2: Co-occurrence (Climate vs Structures, Climate vs Tags)
# ---------------------------------------------------------------------------
def step2_cooccurrence(rows: list[dict]) -> None:
    """
    - Co-occurrence: climate_zone vs presence of each structure type.
    - Co-occurrence: climate_zone vs environment_lore.tags (parsed).
    - Highlights potential contradictions (e.g. tropical tag in Temperate zone).
    """
    # Build per-row: index, climate_zone, structure names list, tags list
    records = []
    for i, r in enumerate(rows):
        env = get_environment(r)
        zone = get_climate_zone(env)
        struct_names = [v.get("name", "").strip() for v in get_structures(env).values() if (v.get("name") or "").strip()]
        tags = get_lore_tags_parsed(r)
        records.append({"row_index": i, "climate_zone": zone, "structure_names": struct_names, "tags": tags})

    df = pd.DataFrame(records)

    # Unique structures and tags for matrix columns
    all_structs = set()
    for names in df["structure_names"]:
        all_structs.update(names)
    all_structs = sorted(all_structs)

    all_tags = set()
    for tlist in df["tags"]:
        all_tags.update(tlist)
    all_tags = sorted(all_tags)

    # Binary matrix: climate_zone (rows) x structure (columns)
    struct_presence = []
    for zone in df["climate_zone"].unique():
        if not zone:
            continue
        subset = df[df["climate_zone"] == zone]
        row = {}
        for s in all_structs:
            row[s] = sum(1 for names in subset["structure_names"] if s in names)
        row["_climate_zone"] = zone
        struct_presence.append(row)

    if struct_presence and all_structs:
        df_struct = pd.DataFrame(struct_presence).set_index("_climate_zone")
        df_struct.to_csv(OUTPUT_DIR / "step2_cooccurrence_climate_vs_structures.csv")
        if df_struct.size > 0:
            fig, ax = plt.subplots(figsize=(max(8, len(all_structs) * 0.5), max(4, len(df_struct) * 0.4)))
            sns.heatmap(df_struct, annot=True, fmt="d", cmap="YlOrRd", ax=ax, cbar_kws={"label": "Count"})
            ax.set_title("Co-occurrence: Climate Zone vs Structures (environment.structures)")
            plt.xticks(rotation=45, ha="right")
            plt.tight_layout()
            plt.savefig(OUTPUT_DIR / "step2_heatmap_climate_vs_structures.png", dpi=CHART_DPI, bbox_inches="tight")
            plt.close()

    # Binary matrix: climate_zone (rows) x tag (columns)
    tag_presence = []
    for zone in df["climate_zone"].unique():
        if not zone:
            continue
        subset = df[df["climate_zone"] == zone]
        row = {}
        for t in all_tags:
            row[t] = sum(1 for tlist in subset["tags"] if t in tlist)
        row["_climate_zone"] = zone
        tag_presence.append(row)

    if tag_presence and all_tags:
        df_tag = pd.DataFrame(tag_presence).set_index("_climate_zone")
        df_tag.to_csv(OUTPUT_DIR / "step2_cooccurrence_climate_vs_tags.csv")
        if df_tag.size > 0:
            fig, ax = plt.subplots(figsize=(max(8, len(all_tags) * 0.4), max(4, len(df_tag) * 0.4)))
            sns.heatmap(df_tag, annot=True, fmt="d", cmap="Blues", ax=ax, cbar_kws={"label": "Count"})
            ax.set_title("Co-occurrence: Climate Zone vs environment_lore.tags")
            plt.xticks(rotation=45, ha="right")
            plt.tight_layout()
            plt.savefig(OUTPUT_DIR / "step2_heatmap_climate_vs_tags.png", dpi=CHART_DPI, bbox_inches="tight")
            plt.close()

    # Contradiction report: e.g. Temperate/Cold zone but tags contain equatorial/tropical/jungle
    contradiction_rows = []
    for _, rec in df.iterrows():
        zone = (rec["climate_zone"] or "").strip()
        if zone not in ("Temperate", "Cold"):
            continue
        tags_lower = " ".join(t.lower() for t in rec["tags"])
        for kw in CLIMATE_HALLUCINATION_KEYWORDS:
            if kw in tags_lower:
                contradiction_rows.append({
                    "row_index": rec["row_index"],
                    "climate_zone": zone,
                    "contradicting_tag_keyword": kw,
                    "tags": "|".join(rec["tags"]),
                })
                break

    if contradiction_rows:
        pd.DataFrame(contradiction_rows).to_csv(OUTPUT_DIR / "step2_climate_tag_contradictions.csv", index=False)

    print("Step 2 done: co-occurrence CSVs/PNGs and (if any) step2_climate_tag_contradictions.csv")


# ---------------------------------------------------------------------------
# Step 3: Anomaly Detection (Rule-based)
# ---------------------------------------------------------------------------
def step3_anomaly_detection(rows: list[dict]) -> None:
    """
    Rule A (CSC): structures empty but lore.structural non-empty (ghost objects).
    Rule B (GIC): Temperate/Cold zone but tags contain equatorial/tropical/jungle.
    Rule C (CSC-3): has_predators=False but text mentions predator keywords.
    Rule D (TCC-2): Weather/tempo mismatch (cold temp + hot keywords, or rain/snow + clear keywords).
    Rule E (GIC-1): No physical water in natural_features but lore has waterFeatures.
    Export anomalies to anomalies_report.csv.
    """
    anomalies = []

    for i, r in enumerate(rows):
        env = get_environment(r)
        structures = get_structures(env)
        lore_structural = get_lore_structural(r)
        climate_zone = get_climate_zone(env)
        tags = get_lore_tags_parsed(r)
        tags_lower = " ".join(t.lower() for t in tags)

        env_scalar = get_env_scalar(r)
        current_weather = get_current_weather(r)
        desc_local = get_desc_local(r).lower()
        hazards = get_hazards(r).lower()
        natural_features = get_natural_features(env)
        water_features = get_lore_water_features(r)

        rule_a = False
        rule_b = False
        rule_c = False
        rule_d = False
        rule_e = False
        rule_a_desc = ""
        rule_b_desc = ""
        rule_c_desc = ""
        rule_d_desc = ""
        rule_e_desc = ""

        # Rule A: Ghost Objects (CSC)
        if len(structures) == 0 and len(lore_structural) >= 1:
            rule_a = True
            rule_a_desc = f"structures=0 but lore.structural has {len(lore_structural)} item(s)"

        # Rule B: Climate Hallucination (GIC)
        if climate_zone in ("Temperate", "Cold"):
            for kw in CLIMATE_HALLUCINATION_KEYWORDS:
                if kw in tags_lower:
                    rule_b = True
                    rule_b_desc = f"climate_zone={climate_zone} but tags contain '{kw}'"
                    break

        # Rule C: Threat/Predator Disconnect (CSC-3)
        has_predators = env_scalar.get("has_predators")
        if has_predators is False:
            combined_text = desc_local + " " + hazards
            found_predators = [kw for kw in PREDATOR_KEYWORDS if kw in combined_text]
            if found_predators:
                rule_c = True
                rule_c_desc = f"has_predators=False but text mentions: {', '.join(found_predators)}"

        # Rule D: Weather/Tempo Mismatch (TCC-2)
        temperature = current_weather.get("temperature")
        sky = (current_weather.get("sky") or "").lower()
        if temperature is not None and temperature < 0:
            found_hot = [kw for kw in HOT_KEYWORDS if kw in desc_local]
            if found_hot:
                rule_d = True
                rule_d_desc = f"Temp {temperature}C but text mentions: {', '.join(found_hot)}"
        elif sky in ["rain", "snow"]:
            found_clear = [kw for kw in CLEAR_KEYWORDS if kw in desc_local]
            if found_clear:
                rule_d = True
                rule_d_desc = f"Sky is '{sky}' but text mentions: {', '.join(found_clear)}"

        # Rule E: Hydrology Hallucination (GIC-1)
        natural_features_lower = [str(f).lower() for f in natural_features]
        has_physical_water = any(kw in f for f in natural_features_lower for kw in WATER_NATURAL_KEYWORDS)
        if not has_physical_water and len(water_features) >= 1:
            rule_e = True
            hallucinated_waters = [wf.get("name", "Unknown") for wf in water_features if isinstance(wf, dict)]
            rule_e_desc = f"No physical water features but LLM hallucinated: {', '.join(hallucinated_waters)}"

        if rule_a or rule_b or rule_c or rule_d or rule_e:
            anomalies.append({
                "row_index": i,
                "lat": r.get("lat"),
                "lon": r.get("lon"),
                "climate_zone": climate_zone,
                "structures_count": len(structures),
                "lore_structural_count": len(lore_structural),
                "rule_a_ghost_objects_csc": rule_a,
                "rule_a_description": rule_a_desc,
                "rule_b_climate_hallucination_gic": rule_b,
                "rule_b_description": rule_b_desc,
                "rule_c_predator_disconnect_csc3": rule_c,
                "rule_c_description": rule_c_desc,
                "rule_d_weather_mismatch_tcc2": rule_d,
                "rule_d_description": rule_d_desc,
                "rule_e_hydrology_hallucination_gic1": rule_e,
                "rule_e_description": rule_e_desc,
                "tags": "|".join(tags),
            })

    adf = pd.DataFrame(anomalies)
    adf.to_csv(OUTPUT_DIR / "anomalies_report.csv", index=False)
    print(f"Step 3 done: {len(adf)} anomalies -> anomalies_report.csv")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    global OUTPUT_DIR
    import argparse
    parser = argparse.ArgumentParser(description="World State feature analysis (distributions, co-occurrence, anomalies)")
    parser.add_argument("input", nargs="?", default=None, help="Input JSON path (default: raw_phase2_continue_100.json)")
    parser.add_argument("--output-dir", "-o", type=str, default=None, help="Output directory for CSVs/PNGs (default: analysis_output)")
    parser.add_argument("--phase", "-p", choices=("phase1", "phase2", "all"), default="all",
                        help="Filter by collection_phase: phase1, phase2, or all (default: all). Input must have collection_phase tag.")
    args = parser.parse_args()

    path = Path(args.input) if args.input else INPUT_JSON
    if not path.is_absolute():
        path = SCRIPT_DIR / path
    if not path.exists():
        print(f"Input file not found: {path}", file=sys.stderr)
        sys.exit(1)

    out_dir = Path(args.output_dir) if args.output_dir else OUTPUT_DIR
    if not out_dir.is_absolute():
        out_dir = SCRIPT_DIR / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR = out_dir

    rows = load_worldstates(path)
    if args.phase != "all":
        before = len(rows)
        rows = [r for r in rows if r.get("collection_phase") == args.phase]
        print(f"Loaded {len(rows)} world state(s) from {path.name} (filtered to {args.phase}, was {before})")
    else:
        print(f"Loaded {len(rows)} world state(s) from {path.name}")

    step1_baseline_distributions(rows)
    step2_cooccurrence(rows)
    step3_anomaly_detection(rows)

    print("All outputs saved under:", OUTPUT_DIR)


if __name__ == "__main__":
    main()
