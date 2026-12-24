"""Experiment 2 - recovery rate of redundancy schemes across in-silico noise channels."""

from __future__ import annotations

import time
from collections import Counter
from typing import Any

from common import RESULTS, save_experiment
from dnalab import VirtualLab, deterministic_payload, make_config
from dnalab.metrics import mean, median, wilson_interval, write_csv
from oligoark.simulator import SimulationConfig

NAME = "exp2_noise_tolerance"
PAYLOAD_BYTES = 2048
PAYLOAD_SEED = 42
SCHEMES = ("none", "xor", "fountain", "hybrid")
CONDITIONS: dict[str, dict[str, float]] = {
    "clean": {},
    "dropout_5pct": {"dropout_rate": 0.05},
    "dropout_10pct": {"dropout_rate": 0.10},
    "dropout_15pct": {"dropout_rate": 0.15},
    "sub_0.2pct": {"substitution_rate": 0.002},
    "sub_0.5pct": {"substitution_rate": 0.005},
    "sub_1.0pct": {"substitution_rate": 0.010},
    "drop10_sub0.5": {"dropout_rate": 0.10, "substitution_rate": 0.005},
    "drop20_sub0.5": {"dropout_rate": 0.20, "substitution_rate": 0.005},
}
SEEDS = tuple(range(101, 113))  # 12 held-out channel seeds
COVERAGE_CONDITION = "drop20_sub0.5"
COVERAGE_LEVELS = (1, 2, 4, 8)


def _error_class(message: str | None) -> str:
    if not message:
        return "ok"
    text = message.lower()
    if "missing data strand" in text:
        return "missing_data_strand_after_ecc"
    if "sha-256" in text:
        return "sha256_mismatch"
    if "not recoverable" in text:
        return "not_recoverable"
    return "other_decode_error"


def _fetch_rows(lab: VirtualLab, scheme: str, condition: str, params: dict[str, float], seeds: tuple[int, ...], copies: int) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for seed in seeds:
        cfg = SimulationConfig(seed=seed, copies_per_strand=copies, **params)
        res = lab.fetch(f"obj-{scheme}", cfg, decode="direct")
        out.append(
            {
                "experiment": NAME,
                "scheme": scheme,
                "condition": condition,
                "dropout_rate": params.get("dropout_rate", 0.0),
                "substitution_rate": params.get("substitution_rate", 0.0),
                "copies_per_strand": copies,
                "seed": seed,
                "recovered": res.recovered,
                "verified_sha256": res.verified_sha256,
                "decode_seconds": res.decode_seconds,
                "read_simulation_seconds": res.read_simulation_seconds,
                "total_seconds": res.total_seconds,
                "read_count": res.read_count,
                "input_strands": res.input_strands,
                "error_class": _error_class(res.error),
                "error": (res.error or "")[:160],
            }
        )
    return out


def _summarize(rows: list[dict[str, Any]], keys: tuple[str, ...]) -> list[dict[str, Any]]:
    grouped: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
    for row in rows:
        grouped.setdefault(tuple(row[k] for k in keys), []).append(row)
    summaries: list[dict[str, Any]] = []
    for key, grp in grouped.items():
        n = len(grp)
        successes = sum(1 for r in grp if r["recovered"])
        lo, hi = wilson_interval(successes, n)
        errors = Counter(r["error_class"] for r in grp if not r["recovered"])
        base = {k: v for k, v in zip(keys, key)}
        base.update(
            {
                "trials": n,
                "successes": successes,
                "failures": n - successes,
                "recovery_rate": round(successes / n, 4),
                "ci95_low": round(lo, 4),
                "ci95_high": round(hi, 4),
                "median_decode_seconds": round(median(r["decode_seconds"] for r in grp), 6),
                "mean_total_seconds": round(mean(r["total_seconds"] for r in grp), 6),
                "mean_reads": round(mean(r["read_count"] for r in grp), 2),
                "dominant_failure": errors.most_common(1)[0][0] if errors else "",
                "failure_counts": dict(errors),
            }
        )
        summaries.append(base)
    return summaries


def run() -> dict[str, Any]:
    started = time.perf_counter()
    payload = deterministic_payload(PAYLOAD_BYTES, seed=PAYLOAD_SEED)
    lab = VirtualLab()
    store: dict[str, dict[str, Any]] = {}
    for scheme in SCHEMES:
        stored = lab.store(payload, f"obj-{scheme}", config=make_config(scheme))
        store[scheme] = {
            "strand_count": stored.strand_count,
            "data_strands": stored.data_strands,
            "parity_strands": stored.parity_strands,
            "fountain_strands": stored.fountain_strands,
            "encoded_nucleotides": stored.encoded_nucleotides,
            "overhead_ratio": stored.overhead_ratio,
        }
        print(f"  [exp2] stored {scheme:<8} strands={stored.strand_count} overhead={stored.overhead_ratio:.3f}", flush=True)

    rows: list[dict[str, Any]] = []
    for scheme in SCHEMES:
        for condition, params in CONDITIONS.items():
            part = _fetch_rows(lab, scheme, condition, params, SEEDS, copies=1)
            rows.extend(part)
            ok = sum(1 for r in part if r["recovered"])
            print(f"  [exp2] {scheme:<8} {condition:<18} {ok:>2}/{len(part)} recovered", flush=True)

    main_summary = _summarize(rows, ("scheme", "condition"))

    # ---- read-coverage (copies_per_strand) sub-study under the hardest mixed channel
    coverage_rows: list[dict[str, Any]] = []
    params = CONDITIONS[COVERAGE_CONDITION]
    for scheme in SCHEMES:
        for copies in COVERAGE_LEVELS:
            part = _fetch_rows(lab, scheme, COVERAGE_CONDITION, params, SEEDS, copies=copies)
            coverage_rows.extend(part)
            ok = sum(1 for r in part if r["recovered"])
            print(f"  [exp2] coverage {scheme:<8} copies={copies} {ok:>2}/{len(part)} recovered", flush=True)
    coverage_summary = _summarize(coverage_rows, ("scheme", "condition", "copies_per_strand"))

    integrity_ok = all((r["recovered"] == r["verified_sha256"]) for r in rows + coverage_rows)
    # Every "recovered" trial must be an exact SHA-256 match by construction of VirtualLab.fetch.

    summary = {
        "experiment": NAME,
        "description": "Direct-decoding recovery rate vs redundancy scheme and simulated channel condition for a 2 KiB payload (single read copy per strand), plus a read-coverage sub-study under the hardest mixed channel.",
        "payload_bytes": PAYLOAD_BYTES,
        "payload_seed": PAYLOAD_SEED,
        "payload_sha256": lab.get("obj-xor").payload_sha256,
        "schemes": list(SCHEMES),
        "conditions": CONDITIONS,
        "seeds": list(SEEDS),
        "trials_per_cell": len(SEEDS),
        "decode_mode": "direct (recover_bytes)",
        "coverage_condition": COVERAGE_CONDITION,
        "coverage_levels": list(COVERAGE_LEVELS),
        "store": store,
        "main_summary": main_summary,
        "coverage_summary": coverage_summary,
        "integrity_invariant_recovered_equals_verified_sha256": integrity_ok,
        "rows_file": f"{NAME}_rows.csv",
        "coverage_rows_file": f"{NAME}_coverage_rows.csv",
        "wall_seconds": round(time.perf_counter() - started, 3),
    }
    save_experiment(NAME, summary, rows, row_file=f"{NAME}_rows.csv")
    write_csv(RESULTS / f"{NAME}_coverage_rows.csv", coverage_rows)
    write_csv(RESULTS / f"{NAME}_summary.csv", main_summary)
    write_csv(RESULTS / f"{NAME}_coverage_summary.csv", coverage_summary)
    return summary


if __name__ == "__main__":
    run()
