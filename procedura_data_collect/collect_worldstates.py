#!/usr/bin/env python3
"""
Data Collection Script for Procedura World States.

Collects worldstate snapshots from a Procedura agent server via WebSocket.
Supports two collection modes:
- Phase 1: Preset locations with catalog-based initialization
- Phase 2: Random coordinates with coordinate-based initialization

Output: JSON file with collected worldstate snapshots.
Process log: optional file with run stats (success / server_error / malformed_json).
"""
import argparse
import json
import logging
import math
import os
import random
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

# Load .env if present (optional)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# Ensure project root is on path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from procedura_sdk import RemoteAgent

# -----------------------------------------------------------------------------
# Configuration Constants
# -----------------------------------------------------------------------------
DEFAULT_MIN_LAT = 24.5
DEFAULT_MAX_LAT = 49.5
DEFAULT_MIN_LON = -125.0
DEFAULT_MAX_LON = -66.5

# Phase 2: Continental US bbox (exact from spec)
PHASE2_MIN_LAT = 24.396308
PHASE2_MAX_LAT = 49.384358
PHASE2_MIN_LON = -125.0
PHASE2_MAX_LON = -66.934570

# Timeouts (seconds)
ACK_TIMEOUT = 600.0
FINAL_TIMEOUT = 2400.0
INIT_ACK_TIMEOUT = 1200.0  # Phase 1 init commands
INIT_FINAL_TIMEOUT = 2400.0  # Phase 1 init commands
PHASE2_ACK_TIMEOUT = 1200.0  # Phase 2
PHASE2_FINAL_TIMEOUT = 2400.0  # Phase 2

DELAY_BETWEEN_REQUESTS_S = 0.5
DEFAULT_OUTPUT = "raw_worldstates_500.json"
DEFAULT_SAMPLES = 500


# Error code constants for precise stats (server_error breakdown)
ERR_502 = "502"
ERR_500 = "500"
ERR_503 = "503"
ERR_TIMEOUT_ACK = "timeout_ack"
ERR_TIMEOUT_FINAL = "timeout_final"
ERR_CONNECTION = "connection"
ERR_OTHER = "error_other"


@dataclass
class RunStats:
    """Counts: success, malformed_json, and precise server_error breakdown."""
    success: int = 0
    malformed_json: int = 0
    error_502: int = 0
    error_500: int = 0
    error_503: int = 0
    error_timeout_ack: int = 0
    error_timeout_final: int = 0
    error_connection: int = 0
    error_other: int = 0

    @property
    def server_error(self) -> int:
        return (
            self.error_502 + self.error_500 + self.error_503
            + self.error_timeout_ack + self.error_timeout_final
            + self.error_connection + self.error_other
        )

    def to_dict(self) -> dict:
        return {
            "success": self.success,
            "malformed_json": self.malformed_json,
            "server_error": self.server_error,
            "error_502": self.error_502,
            "error_500": self.error_500,
            "error_503": self.error_503,
            "error_timeout_ack": self.error_timeout_ack,
            "error_timeout_final": self.error_timeout_final,
            "error_connection": self.error_connection,
            "error_other": self.error_other,
        }


def _classify_error(exception: Exception | None, response: dict | None) -> str:
    """Classify failure into one of ERR_* codes. Prefer response code, then exception message."""
    if isinstance(response, dict) and response.get("status") == "error":
        code = (response.get("code") or "").upper()
        msg = (response.get("message") or "").lower()
        if "ACK_TIMEOUT" in code or "ack" in msg:
            return ERR_TIMEOUT_ACK
        if "FINAL_TIMEOUT" in code or "final" in msg:
            return ERR_TIMEOUT_FINAL
        if "502" in str(response):
            return ERR_502
        if "500" in str(response):
            return ERR_500
        if "503" in str(response):
            return ERR_503
        return ERR_OTHER
    if exception is not None:
        s = str(exception).strip()
        if "502" in s:
            return ERR_502
        if "500" in s:
            return ERR_500
        if "503" in s:
            return ERR_503
        if "timeout" in s.lower() or "timed out" in s.lower():
            return ERR_TIMEOUT_FINAL  # generic timeout
        if "connection" in s.lower() or "refused" in s.lower() or "connect" in s.lower():
            return ERR_CONNECTION
    return ERR_OTHER


def _increment_error_stat(stats: RunStats, error_code: str) -> None:
    """Increment the matching error counter in stats."""
    if error_code == ERR_502:
        stats.error_502 += 1
    elif error_code == ERR_500:
        stats.error_500 += 1
    elif error_code == ERR_503:
        stats.error_503 += 1
    elif error_code == ERR_TIMEOUT_ACK:
        stats.error_timeout_ack += 1
    elif error_code == ERR_TIMEOUT_FINAL:
        stats.error_timeout_final += 1
    elif error_code == ERR_CONNECTION:
        stats.error_connection += 1
    else:
        stats.error_other += 1


logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)s %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


def get_config():
    """Read URL, user, secret from environment (PROCEDURA_*)."""
    url = os.getenv("PROCEDURA_AGENT_URL", "ws://localhost:8000")
    user = os.getenv("PROCEDURA_USER", "admin")
    secret = os.getenv("PROCEDURA_SECRET", "secret")
    return url, user, secret


def generate_coordinates(n: int, min_lat: float, max_lat: float, min_lon: float, max_lon: float):
    """Generate n random (lat, lon) pairs within the bounding box."""
    return [
        (random.uniform(min_lat, max_lat), random.uniform(min_lon, max_lon))
        for _ in range(n)
    ]


def wgs84_to_web_mercator(lat: float, lon: float) -> tuple[str, str]:
    """
    Convert WGS84 (lat, lon) to EPSG:3857 Web Mercator X, Y.
    Returns (x_str, y_str) with integer values as strings for change_anchor.
    """
    R = 6378137.0  # Earth radius in meters (EPSG:3857)
    x = R * math.radians(lon)
    y = R * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))
    return str(int(round(x))), str(int(round(y)))


def load_preset_locations(path: Path) -> list[dict]:
    """Load preset locations from JSON. Each item: name, file (catalog), lat, lon."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        data = [data]
    out = []
    for i, entry in enumerate(data):
        name = entry.get("name") or entry.get("location_name") or f"location_{i+1}"
        out.append({
            "name": name,
            "lat": entry.get("lat"),
            "lon": entry.get("lon"),
            "file": entry.get("file"),  # e.g. las_vegas.md
            "args": entry.get("args", ["--terse"]),
        })
    return out


def run_command(
    agent: RemoteAgent,
    module: str,
    args: list[str],
    *,
    ack_timeout: float = ACK_TIMEOUT,
    final_timeout: float = FINAL_TIMEOUT,
) -> tuple[dict | None, str | None]:
    """Run a single agent command. Returns (result_dict, error_code). On success result is set and error_code is None."""
    err_code = None
    try:
        result = agent.run(module, args, ack_timeout=ack_timeout, final_timeout=final_timeout)
        if isinstance(result, dict) and result.get("status") == "error":
            err_code = _classify_error(None, result)
            logger.warning("Command %s returned error [%s]: %s", module, err_code, result.get("message", result))
            return None, err_code
        return result, None
    except Exception as e:
        err_code = _classify_error(e, None)
        logger.warning("Command %s failed [%s]: %s", module, err_code, e)
        return None, err_code


def _is_valid_snapshot_result(result) -> bool:
    """True if result looks like a valid worldstate snapshot (dict with expected structure)."""
    if not isinstance(result, dict):
        return False
    if result.get("status") == "error":
        return False
    # Expect at least "environment" or "meta" or similar from worldstate
    return "environment" in result or "meta" in result or "result" in result


def collect_one(agent: RemoteAgent, args: list[str], lat: float | None, lon: float | None, label: str = "") -> dict | None:
    """Run worldstate_snapshot for one sample. Returns result dict or None on failure."""
    try:
        result = agent.run("worldstate_snapshot", args, ack_timeout=ACK_TIMEOUT, final_timeout=FINAL_TIMEOUT)
        if isinstance(result, dict) and result.get("status") == "error":
            logger.warning("Server returned error for %s: %s", label or "request", result.get("message", result))
            return None
        return result
    except Exception as e:
        logger.warning("Request failed %s: %s", label or f"(lat={lat}, lon={lon})", e)
        return None


def _write_progress(progress_path: Path, port_key: str, current: int, total: int, collected_count: int, stats: RunStats, url: str) -> None:
    """Write/update progress JSON so user can monitor. Preserves other port keys if present."""
    data = {}
    if progress_path.exists():
        try:
            data = json.loads(progress_path.read_text(encoding="utf-8"))
        except Exception:
            pass
    data[port_key] = {
        "url": url,
        "current": current,
        "total": total,
        "collected": collected_count,
        "stats": stats.to_dict(),
        "updated_at": datetime.now().isoformat(),
    }
    progress_path.parent.mkdir(parents=True, exist_ok=True)
    progress_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def run_phase2(
    url: str,
    user: str,
    secret: str,
    n_samples: int,
    out_path: Path,
    *,
    stats: RunStats | None = None,
    delay: float = DELAY_BETWEEN_REQUESTS_S,
    init_engine_once: bool = True,
    progress_path: Path | None = None,
    port_key: str | None = None,
) -> RunStats:
    """
    Run Phase 2 (random US coords) against one agent URL. Saves to out_path after each sample (interrupt-safe).
    Updates stats with precise error breakdown. Optionally writes progress_path for monitoring.
    """
    if stats is None:
        stats = RunStats()
    collected = []
    out_path.parent.mkdir(parents=True, exist_ok=True)

    def save():
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(collected, f, indent=2, ensure_ascii=False)
        if progress_path and port_key:
            _write_progress(progress_path, port_key, r + 1, n_samples, len(collected), stats, url)

    logger.info("Connecting to %s as %s", url, user)
    if progress_path and port_key:
        _write_progress(progress_path, port_key, 0, n_samples, 0, stats, url)
    agent = RemoteAgent(url)
    credential = f"{user}:{secret}"
    try:
        agent.login_password(credential)
        logger.info("Login successful.")
    except Exception as e:
        logger.error("Login failed: %s", e)
        _increment_error_stat(stats, _classify_error(e, None))
        if progress_path and port_key:
            _write_progress(progress_path, port_key, 0, n_samples, 0, stats, url)
        return stats

    coords = generate_coordinates(n_samples, PHASE2_MIN_LAT, PHASE2_MAX_LAT, PHASE2_MIN_LON, PHASE2_MAX_LON)
    phase2_delay_min = 5
    phase2_delay_max = 8
    phase2_retries = 2
    phase2_delay_after_fail = 30

    for r, (lat, lon) in enumerate(coords):
        x_str, y_str = wgs84_to_web_mercator(lat, lon)
        logger.info("Phase 2: %d/%d — WGS84 (%.4f, %.4f) → Mercator (%s, %s)", r + 1, n_samples, lat, lon, x_str, y_str)
        success = False
        for attempt in range(phase2_retries + 1):
            try:
                rc, err_code = run_command(agent, "change_anchor", [x_str, y_str, "0"],
                                          ack_timeout=PHASE2_ACK_TIMEOUT, final_timeout=PHASE2_FINAL_TIMEOUT)
                if rc is None:
                    if attempt < phase2_retries:
                        logger.warning("Phase 2 sample %d attempt %d: change_anchor failed [%s], retrying in %ds", r + 1, attempt + 1, err_code, phase2_delay_after_fail)
                        time.sleep(phase2_delay_after_fail)
                        continue
                    _increment_error_stat(stats, err_code or ERR_OTHER)
                    break
                if delay > 0:
                    time.sleep(delay)

                rc, err_code = run_command(agent, "init_worldstate", [],
                                          ack_timeout=PHASE2_ACK_TIMEOUT, final_timeout=PHASE2_FINAL_TIMEOUT)
                if rc is None:
                    if attempt < phase2_retries:
                        logger.warning("Phase 2 sample %d attempt %d: init_worldstate failed [%s], retrying in %ds", r + 1, attempt + 1, err_code, phase2_delay_after_fail)
                        time.sleep(phase2_delay_after_fail)
                        continue
                    _increment_error_stat(stats, err_code or ERR_OTHER)
                    break
                if delay > 0:
                    time.sleep(delay)

                result, err_code = run_command(agent, "worldstate_snapshot", ["--terse"],
                                              ack_timeout=PHASE2_ACK_TIMEOUT, final_timeout=PHASE2_FINAL_TIMEOUT)
                if result is not None and not (isinstance(result, dict) and result.get("status") == "error"):
                    if _is_valid_snapshot_result(result):
                        collected.append({
                            "phase": "random",
                            "random_index": r + 1,
                            "lat": lat,
                            "lon": lon,
                            "mercator_x": x_str,
                            "mercator_y": y_str,
                            "index": len(collected) + 1,
                            "result": result,
                        })
                        save()
                        stats.success += 1
                        success = True
                        break
                    else:
                        stats.malformed_json += 1
                        logger.warning("Phase 2 sample %d: worldstate_snapshot returned malformed response", r + 1)
                        if attempt < phase2_retries:
                            time.sleep(phase2_delay_after_fail)
                            continue
                        break
                if attempt < phase2_retries:
                    logger.warning("Phase 2 sample %d attempt %d: worldstate_snapshot error [%s], retrying in %ds", r + 1, attempt + 1, err_code, phase2_delay_after_fail)
                    time.sleep(phase2_delay_after_fail)
                    continue
                _increment_error_stat(stats, err_code or ERR_OTHER)
                break
            except Exception as e:
                err = _classify_error(e, None)
                if attempt < phase2_retries:
                    logger.warning("Phase 2 sample %d attempt %d failed [%s]: %s, retrying in %ds", r + 1, attempt + 1, err, e, phase2_delay_after_fail)
                    time.sleep(phase2_delay_after_fail)
                    continue
                _increment_error_stat(stats, err)
                break

        if not success and (r < n_samples - 1):
            logger.info("Phase 2: waiting %ds after failure before next sample", phase2_delay_after_fail)
            time.sleep(phase2_delay_after_fail)
        if progress_path and port_key and not success:
            _write_progress(progress_path, port_key, r + 1, n_samples, len(collected), stats, url)

        if r < n_samples - 1:
            d = random.uniform(phase2_delay_min, phase2_delay_max)
            logger.info("Phase 2: waiting %.1fs before next sample", d)
            time.sleep(d)

    save()
    logger.info("Saved %d successful samples to %s | %s", len(collected), out_path, json.dumps(stats.to_dict(), ensure_ascii=False))
    return stats


def main():
    parser = argparse.ArgumentParser(
        description="Collect Procedura worldstate snapshots for analysis.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("-n", "--samples", type=int, default=DEFAULT_SAMPLES,
                        help=f"Number of samples to collect (default: {DEFAULT_SAMPLES})")
    parser.add_argument("-o", "--output", default=DEFAULT_OUTPUT,
                        help=f"Output JSON file (default: {DEFAULT_OUTPUT})")
    parser.add_argument("--delay", type=float, default=DELAY_BETWEEN_REQUESTS_S,
                        help="Seconds to wait between requests")
    
    # Phase 1: Preset locations
    parser.add_argument("--locations-file", type=Path, default=None,
                        help="JSON file with preset locations (name, file, lat, lon)")
    parser.add_argument("--mode", choices=("full", "snapshot_only"), default="full",
                        help="'full' = init_anchor + init_worldstate + snapshot; 'snapshot_only' = snapshot only")
    parser.add_argument("--samples-per-location", type=int, default=1,
                        help="Samples per location (default 1)")
    parser.add_argument("--start-location", type=int, default=None, metavar="N",
                        help="Start from Nth location (1-based)")
    parser.add_argument("--max-locations", type=int, default=None,
                        help="Limit to first N locations")
    parser.add_argument("--reinit-each-sample", action="store_true",
                        help="Re-run init_anchor+init_worldstate before each snapshot (each sample = new init)")
    parser.add_argument("--init-engine-once", action="store_true", default=True,
                        help="Run init_engine_block once at start (default: True)")
    parser.add_argument("--no-init-engine-once", action="store_false", dest="init_engine_once")
    parser.add_argument("--reset-between", action="store_true", default=True,
                        help="Run reset_worldstate between locations (default: True)")
    parser.add_argument("--no-reset-between", action="store_false", dest="reset_between")
    
    # Phase 2: Random coordinates
    parser.add_argument("--phase2-only", action="store_true",
                        help="Phase 2 only: random US coords with change_anchor + init_worldstate + snapshot")
    parser.add_argument("--phase2-dual-ports", action="store_true",
                        help="Phase 2 on two ports (33001 and 33002), 100 samples each; overrides -o with stem_33001.json / stem_33002.json")
    parser.add_argument("--phase2-samples", type=int, default=100,
                        help="Samples per port when using --phase2-dual-ports (default: 100)")
    parser.add_argument("--log-file", type=Path, default=None,
                        help="Append process log (stats summary) to this file")
    
    args = parser.parse_args()

    url, user, secret = get_config()

    # ----- Phase 2 dual-port: run on 33001 and 33002, 100 each, write process log -----
    if getattr(args, "phase2_dual_ports", False):
        base_url = url.rstrip("/")
        # Derive two URLs: port 33001 and 33002 (swap from current URL if it has one)
        if ":33001" in base_url:
            url1, url2 = base_url, base_url.replace(":33001", ":33002")
        elif ":33002" in base_url:
            url1, url2 = base_url.replace(":33002", ":33001"), base_url
        else:
            # No 33001/33002 in URL: assume scheme://host[:port], use same host with :33001 and :33002
            after_slash = base_url.split("//", 1)[-1]
            host = after_slash.split("/")[0].split(":")[0]
            scheme = base_url.split("//")[0]
            url1 = f"{scheme}//{host}:33001"
            url2 = f"{scheme}//{host}:33002"
        n_per_port = max(1, getattr(args, "phase2_samples", 100))
        out_stem = Path(args.output)
        if out_stem.suffix.lower() == ".json":
            out_stem = out_stem.with_suffix("")
        out1 = out_stem.parent / f"{out_stem.name}_33001.json"
        out2 = out_stem.parent / f"{out_stem.name}_33002.json"
        log_path = getattr(args, "log_file", None) or (out_stem.parent / f"collect_process_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt")
        log_path = Path(log_path)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        progress_path = log_path.parent / "collect_progress.json"
        fh = logging.FileHandler(log_path, encoding="utf-8")
        fh.setFormatter(logging.Formatter("[%(asctime)s] %(levelname)s %(message)s", datefmt="%Y-%m-%d %H:%M:%S"))
        logger.addHandler(fh)
        logger.info("Phase 2 dual-port: %s (%d samples) and %s (%d samples); log=%s progress=%s", url1, n_per_port, url2, n_per_port, log_path, progress_path)
        stats1 = run_phase2(url1, user, secret, n_per_port, out1, init_engine_once=args.init_engine_once, delay=args.delay, progress_path=progress_path, port_key="33001")
        stats2 = run_phase2(url2, user, secret, n_per_port, out2, init_engine_once=args.init_engine_once, delay=args.delay, progress_path=progress_path, port_key="33002")
        summary = {
            "started_at": datetime.now().isoformat(),
            "url_33001": url1,
            "url_33002": url2,
            "samples_per_port": n_per_port,
            "port_33001": stats1.to_dict(),
            "port_33002": stats2.to_dict(),
            "total": {
                "success": stats1.success + stats2.success,
                "malformed_json": stats1.malformed_json + stats2.malformed_json,
                "server_error": stats1.server_error + stats2.server_error,
                "error_502": stats1.error_502 + stats2.error_502,
                "error_500": stats1.error_500 + stats2.error_500,
                "error_503": stats1.error_503 + stats2.error_503,
                "error_timeout_ack": stats1.error_timeout_ack + stats2.error_timeout_ack,
                "error_timeout_final": stats1.error_timeout_final + stats2.error_timeout_final,
                "error_connection": stats1.error_connection + stats2.error_connection,
                "error_other": stats1.error_other + stats2.error_other,
            },
        }
        with open(log_path, "a", encoding="utf-8") as f:
            f.write("\n--- summary ---\n")
            f.write(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
        logger.info("Dual-port summary: %s", json.dumps(summary["total"]))
        logger.removeHandler(fh)
        return 0

    # ----- Phase 2 single URL: random only, with stats and optional log file -----
    if args.phase2_only:
        out_path = Path(args.output)
        run_stats = RunStats()
        log_path = getattr(args, "log_file", None)
        if log_path:
            log_path = Path(log_path)
            log_path.parent.mkdir(parents=True, exist_ok=True)
            fh = logging.FileHandler(log_path, encoding="utf-8")
            fh.setFormatter(logging.Formatter("[%(asctime)s] %(levelname)s %(message)s", datefmt="%Y-%m-%d %H:%M:%S"))
            logger.addHandler(fh)
        n_phase2 = max(1, args.samples)
        run_phase2(url, user, secret, n_phase2, out_path, stats=run_stats, delay=args.delay, init_engine_once=args.init_engine_once)
        if log_path:
            with open(log_path, "a", encoding="utf-8") as f:
                f.write("\n--- summary ---\n")
                f.write(json.dumps({"success": run_stats.success, "server_error": run_stats.server_error, "malformed_json": run_stats.malformed_json}, indent=2) + "\n")
            logger.removeHandler(fh)
        logger.info("Saved %d successful samples to %s (success=%d server_error=%d malformed_json=%d)",
                    run_stats.success, out_path, run_stats.success, run_stats.server_error, run_stats.malformed_json)
        return 0

    # ----- Phase 1 or legacy: need connected agent -----
    logger.info("Connecting to %s as %s", url, user)
    agent = RemoteAgent(url)
    credential = f"{user}:{secret}"
    try:
        agent.login_password(credential)
        logger.info("Login successful.")
    except Exception as e:
        logger.error("Login failed: %s", e)
        sys.exit(1)

    collected = []
    expected_samples = args.samples
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    run_stats = RunStats()

    log_path = getattr(args, "log_file", None)
    fh = None
    if log_path:
        log_path = Path(log_path)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        fh = logging.FileHandler(log_path, encoding="utf-8")
        fh.setFormatter(logging.Formatter("[%(asctime)s] %(levelname)s %(message)s", datefmt="%Y-%m-%d %H:%M:%S"))
        logger.addHandler(fh)

    def save_collected():
        """Write current collected list to output file (so interrupt keeps partial data)."""
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(collected, f, indent=2, ensure_ascii=False)

    if args.locations_file is not None:
        # Phase 1: Preset locations with catalog-based initialization
        if not args.locations_file.exists():
            logger.error("Locations file not found: %s", args.locations_file)
            sys.exit(1)
        
        locations = load_preset_locations(args.locations_file)
        if args.start_location is not None and args.start_location > 1:
            locations = locations[args.start_location - 1:]
            logger.info("Starting from location %d (%d locations)", args.start_location, len(locations))
        if args.max_locations is not None:
            locations = locations[:args.max_locations]
        
        n_total = len(locations)
        start_index = (args.start_location - 1) if (args.start_location and args.start_location > 1) else 0
        n_per_loc = max(1, args.samples_per_location)
        expected_samples = n_total * n_per_loc
        
        logger.info("Phase 1: %d locations × %d samples = %d total", n_total, n_per_loc, expected_samples)
        
        if args.mode == "full" and args.init_engine_once:
            logger.info("Running init_engine_block once...")
            run_command(agent, "init_engine_block", [],
                       ack_timeout=INIT_ACK_TIMEOUT, final_timeout=INIT_FINAL_TIMEOUT)
            if args.delay > 0:
                time.sleep(args.delay)
        
        sample_index = 0
        for i, loc in enumerate(locations):
            for k in range(n_per_loc):
                sample_index += 1
                reinit = args.reinit_each_sample and (args.mode == "full" and loc.get("file"))
                
                if reinit or (k == 0):
                    if args.mode == "full" and loc.get("file"):
                        catalog_file = loc["file"]
                        if k == 0:
                            logger.info("Location %d/%d — %s (sample %d/%d)", i + 1, n_total, loc["name"], k + 1, n_per_loc)
                        else:
                            logger.info("  Reinit for sample %d/%d at %s", k + 1, n_per_loc, loc["name"])
                        
                        run_command(agent, "init_anchor_from_catalog", [catalog_file, "--with-world-init"],
                                   ack_timeout=INIT_ACK_TIMEOUT, final_timeout=INIT_FINAL_TIMEOUT)
                        if args.delay > 0:
                            time.sleep(args.delay)
                        
                        run_command(agent, "init_worldstate", [],
                                   ack_timeout=INIT_ACK_TIMEOUT, final_timeout=INIT_FINAL_TIMEOUT)
                        if args.delay > 0:
                            time.sleep(args.delay)
                        snapshot_args = ["--terse"]
                    else:
                        snapshot_args = loc["args"]
                else:
                    snapshot_args = ["--terse"]
                
                result = collect_one(agent, snapshot_args, loc.get("lat"), loc.get("lon"),
                                    label=f"{loc['name']} #{k+1}")
                if result is not None:
                    collected.append({
                        "name": loc["name"],
                        "file": loc.get("file"),
                        "lat": loc.get("lat"),
                        "lon": loc.get("lon"),
                        "location_index": start_index + i + 1,
                        "sample_in_location": k + 1,
                        "index": sample_index,
                        "result": result,
                    })
                    save_collected()
                
                if args.mode == "full" and args.reinit_each_sample and loc.get("file"):
                    run_command(agent, "reset_worldstate", [], ack_timeout=ACK_TIMEOUT, final_timeout=FINAL_TIMEOUT)
                if args.delay > 0 and (k < n_per_loc - 1 or i < n_total - 1):
                    time.sleep(args.delay)
            
            if args.mode == "full" and args.reset_between and i < n_total - 1:
                logger.info("  reset_worldstate (next location)")
                run_command(agent, "reset_worldstate", [], ack_timeout=ACK_TIMEOUT, final_timeout=FINAL_TIMEOUT)
                if args.delay > 0:
                    time.sleep(args.delay)
    else:
        # Random coordinates mode (legacy, use --phase2-only instead)
        logger.warning("Random coord mode without --phase2-only is deprecated. Use --phase2-only instead.")
        coords = generate_coordinates(args.samples, DEFAULT_MIN_LAT, DEFAULT_MAX_LAT, DEFAULT_MIN_LON, DEFAULT_MAX_LON)
        for i, (lat, lon) in enumerate(coords):
            if (i + 1) % 50 == 0 or i == 0:
                logger.info("Progress: %d / %d", i + 1, args.samples)
            result = collect_one(agent, ["--terse", "--lat", str(lat), "--lon", str(lon)], lat, lon)
            if result is not None:
                collected.append({"lat": lat, "lon": lon, "index": i + 1, "result": result})
                save_collected()
            if args.delay > 0 and i < args.samples - 1:
                time.sleep(args.delay)

    save_collected()
    logger.info("Saved %d successful samples to %s", len(collected), out_path)
    if len(collected) < expected_samples:
        logger.warning("Some requests failed: %d / %d", len(collected), expected_samples)
    if fh is not None:
        logger.removeHandler(fh)
    return 0


if __name__ == "__main__":
    sys.exit(main())
