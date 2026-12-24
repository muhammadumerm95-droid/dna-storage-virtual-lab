"""Experiment 7 - GC/homopolymer constraints and mask-search budget ablation."""

from __future__ import annotations

import time
from typing import Any

from common import RESULTS, save_experiment
from dnalab import VirtualLab, deterministic_payload, make_config
from dnalab.metrics import mean, median, write_csv
from oligoark.simulator import SimulationConfig

NAME = "exp7_sequence_quality"
PAYLOAD_BYTES = 1024
SEEDS = (201, 202, 203, 204, 205)
CONFIGS: list[dict[str, Any]] = [
    {"label": "masks_off", "overrides": {"adaptive_masks": False}, "mask_search_limit": None},
    {"label": "limit_8", "overrides": {"mask_search_limit": 8}, "mask_search_limit": 8},
    {"label": "limit_16", "overrides": {"mask_search_limit": 16}, "mask_search_limit": 16},
    {"label": "limit_32", "overrides": {"mask_search_limit": 32}, "mask_search_limit": 32},
    {"label": "limit_64_default", "overrides": {}, "mask_search_limit": 64},
    {"label": "limit_128", "overrides": {"mask_search_limit": 128}, "mask_search_limit": 128},
    {"label": "limit_256", "overrides": {"mask_search_limit": 256}, "mask_search_limit": 256},
]


def run() -> dict[str, Any]:
    started = time.perf_counter()
    rows: list[dict[str, Any]] = []
    summaries: list[dict[str, Any]] = []

    for cfg_spec in CONFIGS:
        label = cfg_spec["label"]
        group: list[dict[str, Any]] = []
        for seed in SEEDS:
            payload = deterministic_payload(PAYLOAD_BYTES, seed=seed)
            lab = VirtualLab()
            row: dict[str, Any] = {
                "label": label,
                "mask_search_limit": cfg_spec["mask_search_limit"],
                "adaptive_masks": cfg_spec["overrides"].get("adaptive_masks", True),
                "seed": seed,
                "payload_bytes": PAYLOAD_BYTES,
                "encode_succeeded": False,
                "encode_seconds": None,
                "strand_count": None,
                "encoded_nucleotides": None,
                "overhead_ratio": None,
                "mean_gc_fraction": None,
                "min_gc_fraction": None,
                "max_gc_fraction": None,
                "max_homopolymer": None,
                "constraint_pass_rate": None,
                "clean_roundtrip_verified": None,
                "error": "",
            }
            t0 = time.perf_counter()
            try:
                stored = lab.store(payload, f"{label}-{seed}", config=make_config("xor", **cfg_spec["overrides"]))
                elapsed = time.perf_counter() - t0
                fetch = lab.fetch(f"{label}-{seed}", SimulationConfig(seed=8800 + seed))
                row.update(
                    {
                        "encode_succeeded": True,
                        "encode_seconds": round(stored.encode_seconds, 6),
                        "strand_count": stored.strand_count,
                        "encoded_nucleotides": stored.encoded_nucleotides,
                        "overhead_ratio": stored.overhead_ratio,
                        "mean_gc_fraction": stored.mean_gc_fraction,
                        "min_gc_fraction": stored.min_gc_fraction,
                        "max_gc_fraction": stored.max_gc_fraction,
                        "max_homopolymer": stored.max_homopolymer,
                        "constraint_pass_rate": stored.constraint_pass_rate,
                        "clean_roundtrip_verified": bool(fetch.recovered and fetch.verified_sha256),
                        "error": "",
                    }
                )
            except Exception as exc:  # SequenceConstraintError is expected for insufficient search budgets
                row["error"] = f"{type(exc).__name__}: {exc}"[:200]
            rows.append(row)
            group.append(row)

        ok = [r for r in group if r["encode_succeeded"]]
        summary = {
            "label": label,
            "mask_search_limit": cfg_spec["mask_search_limit"],
            "adaptive_masks": cfg_spec["overrides"].get("adaptive_masks", True),
            "attempts": len(group),
            "successes": len(ok),
            "encode_yield": round(len(ok) / len(group), 4),
            "median_encode_seconds_on_success": round(median(r["encode_seconds"] for r in ok), 6) if ok else None,
            "mean_encode_seconds_on_success": round(mean(r["encode_seconds"] for r in ok), 6) if ok else None,
            "mean_gc_fraction": round(mean(r["mean_gc_fraction"] for r in ok), 6) if ok else None,
            "min_gc_fraction": min(r["min_gc_fraction"] for r in ok) if ok else None,
            "max_gc_fraction": max(r["max_gc_fraction"] for r in ok) if ok else None,
            "max_homopolymer": max(r["max_homopolymer"] for r in ok) if ok else None,
            "min_constraint_pass_rate": min(r["constraint_pass_rate"] for r in ok) if ok else None,
            "all_successful_clean_roundtrips_verified": all(r["clean_roundtrip_verified"] for r in ok) if ok else None,
            "errors": sorted({r["error"] for r in group if r["error"]}),
        }
        summaries.append(summary)
        print(
            f"  [exp7] {label:<18} yield={len(ok)}/{len(group)} "
            f"median_encode={summary['median_encode_seconds_on_success']}",
            flush=True,
        )

    summary = {
        "experiment": NAME,
        "description": "Yield and cost of enforcing GC 0.35-0.65 and homopolymer<=4 constraints with OligoArk adaptive masks for random 1 KiB payloads across mask-search budgets.",
        "payload_bytes": PAYLOAD_BYTES,
        "payload_seeds": list(SEEDS),
        "constraints": {"min_gc_fraction": 0.35, "max_gc_fraction": 0.65, "max_homopolymer": 4},
        "summary": summaries,
        "rows_file": f"{NAME}_rows.csv",
        "wall_seconds": round(time.perf_counter() - started, 3),
    }
    save_experiment(NAME, summary, rows, row_file=f"{NAME}_rows.csv")
    write_csv(RESULTS / f"{NAME}_summary.csv", summaries)
    return summary


if __name__ == "__main__":
    run()
