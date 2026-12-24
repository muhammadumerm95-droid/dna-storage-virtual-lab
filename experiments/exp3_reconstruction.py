"""Experiment 3 - direct decoding vs consensus reconstruction on substitution/indel reads."""

from __future__ import annotations

import time
from typing import Any

from common import RESULTS, save_experiment
from dnalab import deterministic_payload
from dnalab.metrics import mean, write_csv
from oligoark import (
    ArchiveConfig,
    archive_bytes,
    compare_reconstruction_modes,
    recover_bytes,
    recover_from_reads,
)
from oligoark.simulator import SimulationConfig, simulate_channel

NAME = "exp3_reconstruction"
THRESHOLD = 0.90
MODES = ("direct", "auto", "medoid", "alignment", "trace")

SUB_PAYLOADS = (
    b"controlled substitution graph rescue evidence",
    b"second substitution consensus case okay",
)
INDEL_PAYLOADS = (
    b"controlled insertion deletion rescue evidence",
    b"indel consensus second replicate payload",
)
CHANNEL_INDEL_PAYLOAD = bytes((i * 37 + 11) % 256 for i in range(48))

ARCHIVE_CONFIG = ArchiveConfig(
    chunk_size=48,
    rs_nsym=0,
    parity_group_size=8,
    redundancy_scheme="none",
    adaptive_masks=True,
    mask_search_limit=128,
)


def _sub(seq: str, pos: int, base: str) -> str:
    return seq[:pos] + base + seq[pos + 1 :]


def _ins(seq: str, pos: int, base: str) -> str:
    return seq[:pos] + base + seq[pos:]


def _delete(seq: str, pos: int) -> str:
    return seq[:pos] + seq[pos + 1 :]


def _substitution_reads(original: str) -> list[str]:
    """Six reads, three substitutions each; every column is mutated in a minority of reads."""
    reads: list[str] = []
    for i in range(6):
        read = original
        for j in range(3):
            pos = 70 + i * 5 + j * 15
            alt = "ACGT"[(i + j) % 4]
            if original[pos] == alt:
                alt = "ACGT"[(i + j + 1) % 4]
            read = _sub(read, pos, alt)
        reads.append(read)
    return reads


def _indel_reads(original: str) -> list[str]:
    """Eight reads, each with one insertion and one deletion at a distinct column."""
    reads: list[str] = []
    for i in range(8):
        read = _ins(original, 62 + i * 9, "ACGT"[i % 4])
        read = _delete(read, 150 + i * 5)
        reads.append(read)
    return reads


def _evaluate(
    case: str,
    replicate: int,
    noise_type: str,
    payload: bytes,
    archive: Any,
    reads: list[str],
    *,
    direct_input_mode: str = "raw reads",
) -> list[dict[str, Any]]:
    """Run all five decode strategies on identical reads and return per-mode rows."""
    comp = compare_reconstruction_modes(archive, reads, threshold=THRESHOLD)

    # Direct decode, timed by us.
    t0 = time.perf_counter()
    direct_ok = False
    direct_failure: str | None = None
    try:
        out = recover_bytes(archive, reads)
        direct_ok = out == payload
        if not direct_ok:
            direct_failure = "payload mismatch"
    except ValueError as exc:
        direct_failure = str(exc)
    direct_seconds = time.perf_counter() - t0
    if direct_ok != comp.direct_recovered:
        raise RuntimeError("direct decoding inconsistency between lab timing and compare_reconstruction_modes")

    base = {
        "case": case,
        "replicate": replicate,
        "noise_type": noise_type,
        "payload_bytes": len(payload),
        "strand_length": len(archive.strands[0]),
        "strands": len(archive.strands),
        "read_count": len(reads),
        "read_length_min": min(len(r) for r in reads),
        "read_length_max": max(len(r) for r in reads),
        "threshold": THRESHOLD,
        "direct_input_mode": direct_input_mode,
    }

    rows: list[dict[str, Any]] = []
    rows.append(
        {
            **base,
            "mode": "direct",
            "recovered": bool(direct_ok),
            "verified_sha256": bool(direct_ok),
            "consensus_count": 0,
            "edge_count": 0,
            "node_count": 0,
            "component_count": 0,
            "cluster_count": 0,
            "reconstruction_strategy": "direct (recover_bytes)",
            "graph_reconstruction_used": False,
            "runtime_seconds": round(direct_seconds, 6),
            "reconstruction_runtime_seconds": 0.0,
            "failure": (direct_failure or "")[:200],
        }
    )

    for result in (comp.medoid, comp.alignment, comp.trace):
        ok = bool(result.recovered and result.verified_sha256)
        rows.append(
            {
                **base,
                "mode": result.mode,
                "recovered": ok,
                "verified_sha256": bool(result.verified_sha256),
                "consensus_count": result.consensus_count,
                "edge_count": result.edge_count,
                "node_count": result.node_count,
                "component_count": result.component_count,
                "cluster_count": len(result.cluster_sizes),
                "reconstruction_strategy": f"graph+{result.mode}",
                "graph_reconstruction_used": True,
                "runtime_seconds": round(result.total_runtime_seconds, 6),
                "reconstruction_runtime_seconds": round(result.reconstruction_runtime_seconds, 6),
                "failure": (result.failure or "")[:200],
            }
        )

    # OligoArk's default rescue entry point (auto).
    t0 = time.perf_counter()
    auto_ok = False
    auto_failure: str | None = None
    report: Any = None
    try:
        out, report = recover_from_reads(archive, reads, similarity_threshold=THRESHOLD)
        auto_ok = out == payload
        if not auto_ok:
            auto_failure = "payload mismatch"
    except ValueError as exc:
        auto_failure = str(exc)
    auto_seconds = time.perf_counter() - t0
    rows.append(
        {
            **base,
            "mode": "auto",
            "recovered": bool(auto_ok),
            "verified_sha256": bool(auto_ok),
            "consensus_count": int(getattr(report, "consensus_reads", 0)) if report else 0,
            "edge_count": int(getattr(report, "edge_count", 0)) if report else 0,
            "node_count": int(getattr(report, "graph_nodes", 0)) if report else 0,
            "component_count": int(getattr(report, "component_count", 0)) if report else 0,
            "cluster_count": len(getattr(report, "cluster_sizes", ())) if report else 0,
            "reconstruction_strategy": str(getattr(report, "reconstruction_strategy", "graph-default")) if report else "auto",
            "graph_reconstruction_used": bool(getattr(report, "graph_reconstruction_used", False)) if report else False,
            "runtime_seconds": round(auto_seconds, 6),
            "reconstruction_runtime_seconds": round(float(getattr(report, "reconstruction_runtime_seconds", 0.0)), 6) if report else 0.0,
            "failure": (auto_failure or "")[:200],
        }
    )
    return rows


def run() -> dict[str, Any]:
    started = time.perf_counter()
    rows: list[dict[str, Any]] = []

    # 1) Controlled substitution case: 6 reads x 3 substitutions.
    for rep, payload in enumerate(SUB_PAYLOADS, start=1):
        archive = archive_bytes(payload, ARCHIVE_CONFIG)
        original = archive.strands[0]
        reads = _substitution_reads(original)
        rows.extend(_evaluate("controlled_substitution", rep, "substitution", payload, archive, reads))
        print(f"  [exp3] controlled_substitution rep={rep} len={len(original)} reads={len(reads)}", flush=True)

    # 2) Controlled indel case: 8 reads x (1 insertion + 1 deletion).
    for rep, payload in enumerate(INDEL_PAYLOADS, start=1):
        archive = archive_bytes(payload, ARCHIVE_CONFIG)
        original = archive.strands[0]
        reads = _indel_reads(original)
        rows.extend(_evaluate("controlled_indel", rep, "insertion+deletion", payload, archive, reads))
        print(f"  [exp3] controlled_indel rep={rep} len={len(original)} reads={len(reads)}", flush=True)

    # 3) Channel-simulated indel case: no read is guaranteed error-free (seed 121, 6 reads).
    channel = SimulationConfig(
        substitution_rate=0.0005,
        insertion_rate=0.0015,
        deletion_rate=0.0015,
        copies_per_strand=6,
        seed=121,
    )
    archive = archive_bytes(CHANNEL_INDEL_PAYLOAD, ARCHIVE_CONFIG)
    reads = simulate_channel(archive.strands, channel)
    rows.extend(
        _evaluate(
            "channel_indel",
            1,
            "simulated: sub=0.05%, ins=0.15%, del=0.15%, copies=6",
            CHANNEL_INDEL_PAYLOAD,
            archive,
            reads,
            direct_input_mode="channel-simulated reads",
        )
    )
    print(f"  [exp3] channel_indel len={len(archive.strands[0])} reads={len(reads)}", flush=True)

    # Aggregate per (case, mode)
    summary_rows: list[dict[str, Any]] = []
    for case in ("controlled_substitution", "controlled_indel", "channel_indel"):
        for mode in MODES:
            grp = [r for r in rows if r["case"] == case and r["mode"] == mode]
            if not grp:
                continue
            ok = sum(1 for r in grp if r["recovered"])
            summary_rows.append(
                {
                    "case": case,
                    "mode": mode,
                    "replicates": len(grp),
                    "recovered_count": ok,
                    "recovery_rate": round(ok / len(grp), 4),
                    "mean_runtime_seconds": round(mean(r["runtime_seconds"] for r in grp), 6),
                    "median_runtime_seconds": round(sorted(r["runtime_seconds"] for r in grp)[len(grp) // 2], 6),
                    "mean_consensus_reads": round(mean(r["consensus_count"] for r in grp), 3),
                    "mean_edges": round(mean(r["edge_count"] for r in grp), 2),
                }
            )

    summary = {
        "experiment": NAME,
        "description": "Direct decoding vs graph-based consensus (auto, medoid, alignment, trace) on identical read sets for controlled substitution, controlled indel, and channel-simulated indel cases.",
        "archive_config": {
            "chunk_size": 48,
            "rs_nsym": 0,
            "parity_group_size": 8,
            "redundancy_scheme": "none",
            "adaptive_masks": True,
            "mask_search_limit": 128,
        },
        "threshold": THRESHOLD,
        "modes": list(MODES),
        "summary": summary_rows,
        "rows_file": f"{NAME}_rows.csv",
        "wall_seconds": round(time.perf_counter() - started, 3),
    }
    save_experiment(NAME, summary, rows, row_file=f"{NAME}_rows.csv")
    write_csv(RESULTS / f"{NAME}_summary.csv", summary_rows)
    return summary


if __name__ == "__main__":
    run()
