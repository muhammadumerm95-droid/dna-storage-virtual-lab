"""Experiment 1 - encoding cost, overhead and sequence quality across payload sizes."""

from __future__ import annotations

import time
from typing import Any

from common import RESULTS, save_experiment
from dnalab import VirtualLab, deterministic_payload, make_config
from dnalab.metrics import mean, median, stdev, write_csv
from oligoark.simulator import SimulationConfig

NAME = "exp1_encoding_profile"
SIZES = (256, 1024, 4096, 16384, 65536)
SCHEMES = ("none", "xor", "fountain", "hybrid")
REPEATS = {256: 3, 1024: 3, 4096: 3, 16384: 2, 65536: 1}


def run() -> dict[str, Any]:
    started = time.perf_counter()
    rows: list[dict[str, Any]] = []
    summaries: list[dict[str, Any]] = []

    for size in SIZES:
        for scheme in SCHEMES:
            cfg = make_config(scheme)
            repeats = REPEATS[size]
            group: list[dict[str, Any]] = []
            for rep in range(repeats):
                seed = 1000 + rep
                payload = deterministic_payload(size, seed=seed)
                lab = VirtualLab()
                oid = f"{scheme}-{size}-r{rep}"
                stored = lab.store(payload, oid, config=cfg)
                fetch = lab.fetch(oid, SimulationConfig(seed=7000 + size + rep))
                row = {
                    "size_bytes": size,
                    "scheme": scheme,
                    "repeat": rep,
                    "seed": seed,
                    "strand_count": stored.strand_count,
                    "data_strands": stored.data_strands,
                    "parity_strands": stored.parity_strands,
                    "fountain_strands": stored.fountain_strands,
                    "encoded_nucleotides": stored.encoded_nucleotides,
                    "overhead_ratio": stored.overhead_ratio,
                    "logical_bits_per_nucleotide": stored.logical_bits_per_nucleotide,
                    "mean_gc_fraction": stored.mean_gc_fraction,
                    "min_gc_fraction": stored.min_gc_fraction,
                    "max_gc_fraction": stored.max_gc_fraction,
                    "max_homopolymer": stored.max_homopolymer,
                    "constraint_pass_rate": stored.constraint_pass_rate,
                    "encode_seconds": stored.encode_seconds,
                    "pool_write_seconds": stored.pool_write_seconds,
                    "store_seconds": stored.store_seconds,
                    "encode_kib_per_s": round(size / 1024 / max(stored.encode_seconds, 1e-9), 3),
                    "clean_fetch_seconds": fetch.total_seconds,
                    "clean_decode_seconds": fetch.decode_seconds,
                    "clean_read_simulation_seconds": fetch.read_simulation_seconds,
                    "clean_fetch_verified": fetch.verified_sha256,
                    "payload_sha256": stored.payload_sha256,
                    "stored_verified": stored.verified,
                }
                rows.append(row)
                group.append(row)

            first = group[0]
            summaries.append(
                {
                    "size_bytes": size,
                    "scheme": scheme,
                    "repeats": repeats,
                    "strand_count": first["strand_count"],
                    "data_strands": first["data_strands"],
                    "parity_strands": first["parity_strands"],
                    "fountain_strands": first["fountain_strands"],
                    "encoded_nucleotides": first["encoded_nucleotides"],
                    "overhead_ratio": first["overhead_ratio"],
                    "logical_bits_per_nucleotide": first["logical_bits_per_nucleotide"],
                    "encode_seconds_mean": round(mean(r["encode_seconds"] for r in group), 6),
                    "encode_seconds_median": round(median(r["encode_seconds"] for r in group), 6),
                    "encode_seconds_stdev": round(stdev(r["encode_seconds"] for r in group), 6),
                    "store_seconds_median": round(median(r["store_seconds"] for r in group), 6),
                    "encode_kib_per_s_median": round(median(r["encode_kib_per_s"] for r in group), 3),
                    "clean_fetch_seconds_median": round(median(r["clean_fetch_seconds"] for r in group), 6),
                    "clean_decode_seconds_median": round(median(r["clean_decode_seconds"] for r in group), 6),
                    "mean_gc_fraction": round(mean(r["mean_gc_fraction"] for r in group), 6),
                    "min_gc_fraction": min(r["min_gc_fraction"] for r in group),
                    "max_gc_fraction": max(r["max_gc_fraction"] for r in group),
                    "max_homopolymer": max(r["max_homopolymer"] for r in group),
                    "constraint_pass_rate_min": min(r["constraint_pass_rate"] for r in group),
                    "all_clean_fetches_verified": all(r["clean_fetch_verified"] for r in group),
                    "all_stores_verified": all(r["stored_verified"] for r in group),
                }
            )
            print(
                f"  [exp1] {size:>6} B {scheme:<8} strands={first['strand_count']:>4} "
                f"overhead={first['overhead_ratio']:.3f} encode={median(r['encode_seconds'] for r in group):.3f}s",
                flush=True,
            )

    summary = {
        "experiment": NAME,
        "description": "Encoding/store profile across payload sizes and redundancy schemes (default codec: chunk=96, rs_nsym=8, parity_group=8, fountain_redundancy=0.25).",
        "sizes_bytes": list(SIZES),
        "schemes": list(SCHEMES),
        "repeats": {str(k): v for k, v in REPEATS.items()},
        "rows_file": f"{NAME}_rows.csv",
        "summaries": summaries,
        "wall_seconds": round(time.perf_counter() - started, 3),
    }
    save_experiment(NAME, summary, rows, row_file=f"{NAME}_rows.csv")
    write_csv(RESULTS / f"{NAME}_summary.csv", summaries)
    return summary


if __name__ == "__main__":
    run()
