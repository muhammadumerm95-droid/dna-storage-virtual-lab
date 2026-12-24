"""Experiment 5 - redundancy parameter sweeps under targeted DNA channel stress."""

from __future__ import annotations

import time
from collections import Counter
from typing import Any

from common import RESULTS, save_experiment
from dnalab import VirtualLab, deterministic_payload, make_config
from dnalab.metrics import mean, median, wilson_interval, write_csv
from oligoark.simulator import SimulationConfig

NAME = "exp5_redundancy_sweep"
PAYLOAD_BYTES = 1024
PAYLOAD_SEED = 505
SEEDS = tuple(range(301, 313))  # 12 seeds
CHANNELS: dict[str, dict[str, float]] = {
    "sub_0.8pct": {"substitution_rate": 0.008},
    "dropout_12pct": {"dropout_rate": 0.12},
}


def _spec_list() -> list[dict[str, Any]]:
    specs: list[dict[str, Any]] = []

    # 1) Reed-Solomon parity strength under base-substitution noise (no erasure scheme).
    for rs in (0, 4, 8, 16, 24, 32):
        specs.append(
            {
                "config_id": f"rs-{rs}",
                "family": "rs_sweep",
                "label": f"rs_nsym={rs}",
                "scheme": "none",
                "channel": "sub_0.8pct",
                "overrides": {"rs_nsym": rs},
            }
        )

    # 2) XOR parity group size under 12% whole-strand dropout.
    for group in (2, 3, 4, 6, 8, 12):
        specs.append(
            {
                "config_id": f"xor-g{group}",
                "family": "parity_group_sweep",
                "label": f"parity_group={group}",
                "scheme": "xor",
                "channel": "dropout_12pct",
                "overrides": {"parity_group_size": group},
            }
        )

    # 3) Fountain (LT/XOR-style) redundancy multiplier under 12% dropout.
    for f in (0.25, 0.5, 1.0, 2.0, 3.0):
        specs.append(
            {
                "config_id": f"fountain-{f:g}",
                "family": "fountain_sweep",
                "label": f"fountain_redundancy={f:g}",
                "scheme": "fountain",
                "channel": "dropout_12pct",
                "overrides": {"fountain_redundancy": f},
            }
        )

    # 4) Hybrid XOR + fountain combinations.
    for group, f in ((3, 1.0), (4, 0.5), (6, 1.0)):
        specs.append(
            {
                "config_id": f"hybrid-g{group}-f{f:g}",
                "family": "hybrid_combo",
                "label": f"hybrid: group={group}, fountain={f:g}",
                "scheme": "hybrid",
                "channel": "dropout_12pct",
                "overrides": {"parity_group_size": group, "fountain_redundancy": f},
            }
        )

    # 5) Default XOR codec as a reference in both channels.
    for channel in ("sub_0.8pct", "dropout_12pct"):
        specs.append(
            {
                "config_id": f"default-{channel}",
                "family": "baseline",
                "label": "default XOR (group=8, rs=8)",
                "scheme": "xor",
                "channel": channel,
                "overrides": {},
            }
        )
    return specs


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


def run() -> dict[str, Any]:
    started = time.perf_counter()
    payload = deterministic_payload(PAYLOAD_BYTES, seed=PAYLOAD_SEED)
    lab = VirtualLab()
    specs = _spec_list()

    # Store one object per unique ArchiveConfig.
    stored_cache: dict[tuple[Any, ...], dict[str, Any]] = {}
    for spec in specs:
        cfg = make_config(spec["scheme"], **spec["overrides"])
        key = (
            cfg.redundancy_scheme,
            cfg.chunk_size,
            cfg.rs_nsym,
            cfg.parity_group_size,
            cfg.fountain_redundancy,
        )
        if key not in stored_cache:
            oid = f"cfg-{len(stored_cache):02d}"
            st = lab.store(payload, oid, config=cfg)
            stored_cache[key] = {
                "object_id": oid,
                "config": {
                    "chunk_size": cfg.chunk_size,
                    "rs_nsym": cfg.rs_nsym,
                    "parity_group_size": cfg.parity_group_size,
                    "adaptive_masks": cfg.adaptive_masks,
                    "redundancy_scheme": cfg.redundancy_scheme,
                    "fountain_redundancy": cfg.fountain_redundancy,
                    "fountain_seed": cfg.fountain_seed,
                    "fountain_max_degree": cfg.fountain_max_degree,
                },
                "strand_count": st.strand_count,
                "data_strands": st.data_strands,
                "parity_strands": st.parity_strands,
                "fountain_strands": st.fountain_strands,
                "encoded_nucleotides": st.encoded_nucleotides,
                "overhead_ratio": st.overhead_ratio,
                "logical_bits_per_nucleotide": st.logical_bits_per_nucleotide,
                "encode_seconds": st.encode_seconds,
                "constraint_pass_rate": st.constraint_pass_rate,
            }
        spec["store"] = stored_cache[key]

    rows: list[dict[str, Any]] = []
    summaries: list[dict[str, Any]] = []
    for spec in specs:
        channel_params = CHANNELS[spec["channel"]]
        store = spec["store"]
        spec["config"] = store["config"]
        grp: list[dict[str, Any]] = []
        for seed in SEEDS:
            res = lab.fetch(
                store["object_id"],
                SimulationConfig(seed=seed, **channel_params),
                decode="direct",
            )
            row = {
                "config_id": spec["config_id"],
                "family": spec["family"],
                "label": spec["label"],
                "scheme": spec["config"]["redundancy_scheme"],
                "channel": spec["channel"],
                "chunk_size": spec["config"]["chunk_size"],
                "rs_nsym": spec["config"]["rs_nsym"],
                "parity_group_size": spec["config"]["parity_group_size"],
                "fountain_redundancy": spec["config"]["fountain_redundancy"],
                "seed": seed,
                "recovered": res.recovered,
                "verified_sha256": res.verified_sha256,
                "decode_seconds": res.decode_seconds,
                "total_seconds": res.total_seconds,
                "read_count": res.read_count,
                "input_strands": res.input_strands,
                "error_class": _error_class(res.error),
                "error": (res.error or "")[:160],
            }
            rows.append(row)
            grp.append(row)

        n = len(grp)
        successes = sum(1 for r in grp if r["recovered"])
        lo, hi = wilson_interval(successes, n)
        failures = Counter(r["error_class"] for r in grp if not r["recovered"])
        summaries.append(
            {
                "config_id": spec["config_id"],
                "family": spec["family"],
                "label": spec["label"],
                "channel": spec["channel"],
                "scheme": spec["config"]["redundancy_scheme"],
                "chunk_size": spec["config"]["chunk_size"],
                "rs_nsym": spec["config"]["rs_nsym"],
                "parity_group_size": spec["config"]["parity_group_size"],
                "fountain_redundancy": spec["config"]["fountain_redundancy"],
                "strand_count": store["strand_count"],
                "data_strands": store["data_strands"],
                "parity_strands": store["parity_strands"],
                "fountain_strands": store["fountain_strands"],
                "encoded_nucleotides": store["encoded_nucleotides"],
                "overhead_ratio": store["overhead_ratio"],
                "logical_bits_per_nucleotide": store["logical_bits_per_nucleotide"],
                "encode_seconds": store["encode_seconds"],
                "trials": n,
                "successes": successes,
                "failures": n - successes,
                "recovery_rate": round(successes / n, 4),
                "ci95_low": round(lo, 4),
                "ci95_high": round(hi, 4),
                "median_decode_seconds": round(median(r["decode_seconds"] for r in grp), 6),
                "mean_decode_seconds": round(mean(r["decode_seconds"] for r in grp), 6),
                "failure_counts": dict(failures),
            }
        )
        print(
            f"  [exp5] {spec['config_id']:<22} {spec['channel']:<16} {successes:>2}/{n} "
            f"overhead={store['overhead_ratio']:.3f} strands={store['strand_count']}",
            flush=True,
        )

    summary = {
        "experiment": NAME,
        "description": "One-factor-at-a-time redundancy sweeps at a fixed 1 KiB payload: Reed-Solomon parity under 0.8% base substitutions; XOR parity group size, fountain redundancy and hybrid combinations under 12% whole-strand dropout.",
        "payload_bytes": PAYLOAD_BYTES,
        "payload_seed": PAYLOAD_SEED,
        "payload_sha256": lab.get(next(iter(lab.objects))).payload_sha256,
        "seeds": list(SEEDS),
        "channels": CHANNELS,
        "decode_mode": "direct",
        "summary": summaries,
        "rows_file": f"{NAME}_rows.csv",
        "wall_seconds": round(time.perf_counter() - started, 3),
    }
    save_experiment(NAME, summary, rows, row_file=f"{NAME}_rows.csv")
    write_csv(RESULTS / f"{NAME}_summary.csv", summaries)
    return summary


if __name__ == "__main__":
    run()
