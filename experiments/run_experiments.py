"""Run the full DNA Storage Virtual Lab experiment suite.

Usage (from the project root, with PYTHONPATH=.pydeps;src or via run_lab.py):
    python experiments/run_experiments.py
    python experiments/run_experiments.py --only exp1 exp4
"""

from __future__ import annotations

import argparse
import importlib
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from common import RESULTS, ensure_dirs, environment_info, now_iso, write_json  # noqa: E402

EXPERIMENTS = [
    ("exp1", "exp1_encoding_profile", "Encoding cost, overhead, and sequence quality by payload size and redundancy scheme"),
    ("exp2", "exp2_noise_tolerance", "Noise-tolerance matrix of redundancy schemes and read-coverage sub-study"),
    ("exp3", "exp3_reconstruction", "Direct decoding vs consensus reconstruction on substitution/indel reads"),
    ("exp4", "exp4_fetch_latency", "Fetch latency scaling and random access vs full-pool scan"),
    ("exp5", "exp5_redundancy_sweep", "Redundancy parameter sweeps under targeted channel stress"),
    ("exp6", "exp6_codec_optimization", "Held-out fixed codecs vs OligoArk's calibrated optimizer plan"),
    ("exp7", "exp7_sequence_quality", "GC/homopolymer constraint enforcement and mask-search budget ablation"),
]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", nargs="*", default=None, help="Experiment ids to run, e.g. exp1 exp4")
    args = parser.parse_args(argv)

    ensure_dirs()
    selected = EXPERIMENTS
    if args.only:
        wanted = {x.lower() for x in args.only}
        selected = [item for item in EXPERIMENTS if item[0] in wanted]
        unknown = wanted - {item[0] for item in EXPERIMENTS}
        if unknown:
            parser.error(f"unknown experiment id(s): {sorted(unknown)}")

    suite_started = time.perf_counter()
    manifest_path = RESULTS / "run_manifest.json"
    runs_by_id: dict[str, dict[str, Any]] = {}
    if manifest_path.exists():
        try:
            previous = json.loads(manifest_path.read_text(encoding="utf-8"))
            for item in previous.get("runs", []):
                if item.get("experiment") in {e[0] for e in EXPERIMENTS}:
                    runs_by_id[item["experiment"]] = item
        except (ValueError, OSError):
            runs_by_id = {}
    manifest: dict[str, Any] = {
        "suite_last_invoked": now_iso(),
        "environment": environment_info(),
        "runs": [],
    }
    for exp_id, module_name, description in selected:
        print(f"\n=== {exp_id}: {description} ===", flush=True)
        started = time.perf_counter()
        started_iso = now_iso()
        module = importlib.import_module(module_name)
        result = module.run()
        elapsed = time.perf_counter() - started
        runs_by_id[exp_id] = {
            "experiment": exp_id,
            "module": module_name,
            "description": description,
            "started": started_iso,
            "finished": now_iso(),
            "wall_seconds": round(elapsed, 3),
            "result_file": f"results/{module_name}.json",
            "reported_wall_seconds": result.get("wall_seconds"),
        }
        manifest["runs"] = [runs_by_id[e[0]] for e in EXPERIMENTS if e[0] in runs_by_id]
        manifest["last_updated"] = now_iso()
        manifest["total_experiment_wall_seconds"] = round(
            sum(float(r["wall_seconds"]) for r in manifest["runs"]), 3
        )
        write_json(manifest_path, manifest)
        print(f"=== {exp_id} finished in {elapsed:.2f} s ===", flush=True)

    manifest["runs"] = [runs_by_id[e[0]] for e in EXPERIMENTS if e[0] in runs_by_id]
    manifest["suite_finished_last_invocation"] = now_iso()
    manifest["last_invocation_wall_seconds"] = round(time.perf_counter() - suite_started, 3)
    manifest["total_experiment_wall_seconds"] = round(sum(float(r["wall_seconds"]) for r in manifest["runs"]), 3)
    manifest["environment_at_end"] = environment_info()
    write_json(manifest_path, manifest)
    print(f"\nSelected experiments finished in {manifest['last_invocation_wall_seconds']} s.")
    print(f"Total recorded experiment wall time: {manifest['total_experiment_wall_seconds']} s.")
    print(f"Results are in {RESULTS}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
