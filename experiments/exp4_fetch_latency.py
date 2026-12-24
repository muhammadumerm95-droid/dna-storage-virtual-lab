"""Experiment 4 - fetch/decode latency scaling and random access vs full-pool scan."""

from __future__ import annotations

import time
from typing import Any

from common import RESULTS, save_experiment
from dnalab import VirtualLab, deterministic_payload, make_config
from dnalab.metrics import mean, median, stdev, write_csv
from oligoark.simulator import SimulationConfig

NAME = "exp4_fetch_latency"
SIZES = (256, 1024, 4096, 16384, 65536)
REPEATS = {256: 5, 1024: 5, 4096: 5, 16384: 3, 65536: 2}
POOL_OBJECTS = 12
POOL_OBJECT_BYTES = 4096


def _part_a() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    rows: list[dict[str, Any]] = []
    summaries: list[dict[str, Any]] = []
    lab = VirtualLab()
    for size in SIZES:
        payload = deterministic_payload(size, seed=4000 + size)
        oid = f"size-{size}"
        stored = lab.store(payload, oid, config=make_config("xor"))
        group: list[dict[str, Any]] = []
        for rep in range(REPEATS[size]):
            res = lab.fetch(oid, SimulationConfig(seed=7000 + rep))
            row = {
                "size_bytes": size,
                "repeat": rep,
                "seed": 7000 + rep,
                "recovered": res.recovered,
                "verified_sha256": res.verified_sha256,
                "input_strands": res.input_strands,
                "read_count": res.read_count,
                "lookup_seconds": res.lookup_seconds,
                "read_simulation_seconds": res.read_simulation_seconds,
                "decode_seconds": res.decode_seconds,
                "total_seconds": res.total_seconds,
                "throughput_kib_per_s": round(size / 1024 / max(res.total_seconds, 1e-9), 2),
                "decode_throughput_kib_per_s": round(size / 1024 / max(res.decode_seconds, 1e-9), 2),
            }
            rows.append(row)
            group.append(row)

        total_med = median(r["total_seconds"] for r in group)
        decode_med = median(r["decode_seconds"] for r in group)
        read_med = median(r["read_simulation_seconds"] for r in group)
        lookup_med = median(r["lookup_seconds"] for r in group)
        summaries.append(
            {
                "size_bytes": size,
                "strands": stored.strand_count,
                "encoded_nucleotides": stored.encoded_nucleotides,
                "overhead_ratio": stored.overhead_ratio,
                "repeats": REPEATS[size],
                "total_seconds_median": round(total_med, 6),
                "total_seconds_mean": round(mean(r["total_seconds"] for r in group), 6),
                "total_seconds_stdev": round(stdev(r["total_seconds"] for r in group), 6),
                "lookup_seconds_median": round(lookup_med, 6),
                "read_simulation_seconds_median": round(read_med, 6),
                "decode_seconds_median": round(decode_med, 6),
                "decode_seconds_mean": round(mean(r["decode_seconds"] for r in group), 6),
                "decode_fraction_of_total": round(decode_med / total_med, 4) if total_med else 0.0,
                "throughput_kib_per_s_median": round(median(r["throughput_kib_per_s"] for r in group), 2),
                "decode_throughput_kib_per_s_median": round(median(r["decode_throughput_kib_per_s"] for r in group), 2),
                "all_recovered_verified": all(r["recovered"] and r["verified_sha256"] for r in group),
            }
        )
        print(
            f"  [exp4A] {size:>6} B strands={stored.strand_count:>4} total_med={total_med * 1000:.2f} ms "
            f"decode_med={decode_med * 1000:.2f} ms read_med={read_med * 1000:.2f} ms",
            flush=True,
        )
    return rows, summaries


def _part_b() -> dict[str, Any]:
    lab = VirtualLab()
    object_ids: list[str] = []
    for i in range(POOL_OBJECTS):
        # Distinct payloads of the same size, so each object has a different SHA-256.
        payload = deterministic_payload(POOL_OBJECT_BYTES, seed=4242 + i)
        oid = f"doc-{i:02d}"
        lab.store(payload, oid, config=make_config("xor"))
        object_ids.append(oid)

    targeted: list[dict[str, Any]] = []
    for i, oid in enumerate(object_ids):
        res = lab.fetch(oid, SimulationConfig(seed=500 + i))
        targeted.append(
            {
                "object_id": oid,
                "seed": 500 + i,
                "recovered": res.recovered,
                "verified_sha256": res.verified_sha256,
                "input_strands": res.input_strands,
                "read_count": res.read_count,
                "lookup_seconds": res.lookup_seconds,
                "read_simulation_seconds": res.read_simulation_seconds,
                "decode_seconds": res.decode_seconds,
                "total_seconds": res.total_seconds,
            }
        )

    scan_start = time.perf_counter()
    successes, scan_seconds, scan_reads = lab.fetch_all(SimulationConfig(seed=600))
    wall = time.perf_counter() - scan_start
    single_mean = mean(r["total_seconds"] for r in targeted)
    single_median = median(r["total_seconds"] for r in targeted)
    result = {
        "pool_objects": POOL_OBJECTS,
        "object_bytes": POOL_OBJECT_BYTES,
        "object_strands": lab.get(object_ids[0]).strand_count,
        "targeted_fetches": targeted,
        "targeted_successes": sum(1 for r in targeted if r["recovered"]),
        "single_fetch_seconds_mean": round(single_mean, 6),
        "single_fetch_seconds_median": round(single_median, 6),
        "full_scan_successes": successes,
        "full_scan_seconds": round(scan_seconds, 6),
        "full_scan_wall_seconds": round(wall, 6),
        "full_scan_reads": scan_reads,
        "speedup_full_scan_over_single_mean": round(scan_seconds / single_mean, 3),
        "speedup_full_scan_over_single_median": round(scan_seconds / single_median, 3),
        "pool_stats": lab.pool_stats(),
    }
    print(
        f"  [exp4B] objects={POOL_OBJECTS}x{POOL_OBJECT_BYTES}B single_mean={single_mean * 1000:.2f} ms "
        f"full_scan={scan_seconds * 1000:.2f} ms speedup={result['speedup_full_scan_over_single_mean']}x",
        flush=True,
    )
    return result


def run() -> dict[str, Any]:
    started = time.perf_counter()
    rows, summaries = _part_a()
    part_b = _part_b()
    summary = {
        "experiment": NAME,
        "description": "Part A: clean-channel fetch latency scaling for the default XOR archive (payload size vs lookup, read simulation and decode time). Part B: targeted single-object fetch vs a naive sequential scan of a 12-object pool.",
        "sizes_bytes": list(SIZES),
        "repeats": {str(k): v for k, v in REPEATS.items()},
        "part_a_summary": summaries,
        "part_b": part_b,
        "part_a_rows_file": f"{NAME}_rows.csv",
        "part_b_rows_file": f"{NAME}_pool_rows.csv",
        "wall_seconds": round(time.perf_counter() - started, 3),
    }
    save_experiment(NAME, summary, rows, row_file=f"{NAME}_rows.csv")
    write_csv(RESULTS / f"{NAME}_summary.csv", summaries)
    write_csv(RESULTS / f"{NAME}_pool_rows.csv", part_b["targeted_fetches"])
    return summary


if __name__ == "__main__":
    run()
