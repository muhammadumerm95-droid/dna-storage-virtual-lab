"""Experiment 6 - held-out comparison of fixed codecs vs OligoArk's calibrated optimizer plan."""

from __future__ import annotations

import time
from typing import Any

from common import RESULTS, save_experiment
from dnalab import deterministic_payload, make_config
from dnalab.metrics import mean, median, wilson_interval, write_csv
from oligoark import (
    ChannelProfile,
    CodecSearchSpace,
    GraphConsensusReconstructor,
    TraceConsensusReconstructor,
    WorkloadProfile,
    archive_bytes,
    evaluate_optimized_archive_plan,
    recover_bytes,
    recover_from_reads,
)
from oligoark.simulator import SimulationConfig, simulate_channel

NAME = "exp6_codec_optimization"
PAYLOAD_BYTES = 768
PAYLOAD_SEED = 77
CALIBRATION_SEEDS = (9101, 9102, 9103)
EVALUATION_SEEDS = (2026, 2027, 2028, 2029, 2030, 2031)
PROFILES: dict[str, ChannelProfile] = {
    "mild": ChannelProfile(substitution_rate=0.002, dropout_rate=0.02),
    "moderate": ChannelProfile(substitution_rate=0.002, dropout_rate=0.04),
    "dropout_heavy": ChannelProfile(substitution_rate=0.001, dropout_rate=0.06),
}
SEARCH_SPACE = CodecSearchSpace(max_candidates=6, search_method="balanced", search_seed=5050)
WORKLOAD = WorkloadProfile(
    retention_years=50,
    accesses_per_year=0.2,
    mutability=0.0,
    retrieval_urgency=0.2,
    durability_priority=0.9,
    energy_priority=0.5,
)

BASELINES: list[dict[str, Any]] = [
    {
        "strategy": "no_ecc",
        "label": "No redundancy (rs=0, scheme=none)",
        "config": make_config("none", rs_nsym=0),
        "mode": "direct",
    },
    {
        "strategy": "default_xor",
        "label": "OligoArk default XOR (chunk=96, rs=8, group=8)",
        "config": make_config("xor"),
        "mode": "direct",
    },
    {
        "strategy": "robust_fixed",
        "label": "Fixed robust hybrid (chunk=48, rs=24, group=3, fountain=0.5)",
        "config": make_config(
            "hybrid", chunk_size=48, rs_nsym=24, parity_group_size=3, fountain_redundancy=0.5
        ),
        "mode": "direct",
    },
]


def _config_key(cfg: Any) -> dict[str, Any]:
    return {
        "chunk_size": cfg.chunk_size,
        "rs_nsym": cfg.rs_nsym,
        "parity_group_size": cfg.parity_group_size,
        "adaptive_masks": cfg.adaptive_masks,
        "redundancy_scheme": cfg.redundancy_scheme,
        "fountain_redundancy": cfg.fountain_redundancy,
    }


def _decode(archive: Any, reads: list[str], mode: str) -> bytes:
    if mode == "direct":
        return recover_bytes(archive, reads)
    if mode == "graph":
        out, _ = recover_from_reads(archive, reads, reconstructor=GraphConsensusReconstructor())
        return out
    if mode == "trace":
        out, _ = recover_from_reads(archive, reads, reconstructor=TraceConsensusReconstructor())
        return out
    raise ValueError(f"unsupported reconstruction mode: {mode}")


def _evaluate_config(
    payload: bytes,
    cfg: Any,
    channel: ChannelProfile,
    mode: str,
    seeds: tuple[int, ...],
    strategy: str,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for seed in seeds:
        t0 = time.perf_counter()
        archive = archive_bytes(payload, cfg)
        encode_seconds = time.perf_counter() - t0
        reads = simulate_channel(
            archive.strands,
            SimulationConfig(
                substitution_rate=channel.substitution_rate,
                insertion_rate=channel.insertion_rate,
                deletion_rate=channel.deletion_rate,
                dropout_rate=channel.dropout_rate,
                seed=seed,
            ),
        )
        d0 = time.perf_counter()
        ok = False
        error = ""
        try:
            out = _decode(archive, reads, mode)
            ok = out == payload
            if not ok:
                error = "payload mismatch"
        except ValueError as exc:
            error = str(exc)
        decode_seconds = time.perf_counter() - d0
        total_seconds = time.perf_counter() - t0
        rows.append(
            {
                "experiment": NAME,
                "strategy": strategy,
                "seed": seed,
                "recovered": ok,
                "verified_sha256": ok,
                "encode_seconds": round(encode_seconds, 6),
                "decode_seconds": round(decode_seconds, 6),
                "total_seconds": round(total_seconds, 6),
                "strand_count": len(archive.strands),
                "encoded_nucleotides": sum(len(s) for s in archive.strands),
                "overhead_ratio": round(sum(len(s) for s in archive.strands) / (4 * max(1, len(payload))), 6),
                "read_count": len(reads),
                "reconstruction_mode": mode,
                "error": error[:160],
            }
        )
    return rows


def run() -> dict[str, Any]:
    started = time.perf_counter()
    payload = deterministic_payload(PAYLOAD_BYTES, seed=PAYLOAD_SEED)
    rows: list[dict[str, Any]] = []
    per_profile: dict[str, Any] = {}

    for profile_name, channel in PROFILES.items():
        print(f"  [exp6] optimizer calibration for profile={profile_name} ...", flush=True)
        result = evaluate_optimized_archive_plan(
            payload,
            WORKLOAD,
            channel,
            calibration_seeds=CALIBRATION_SEEDS,
            evaluation_seeds=EVALUATION_SEEDS,
            search_space=SEARCH_SPACE,
        )
        res_dict = result.to_dict()
        plan = res_dict["plan"]
        opt = plan["optimization"]
        best_cfg_dict = opt["best_config"]
        best_cfg = make_config(
            best_cfg_dict["redundancy_scheme"],
            chunk_size=best_cfg_dict["chunk_size"],
            rs_nsym=best_cfg_dict["rs_nsym"],
            parity_group_size=best_cfg_dict["parity_group_size"],
            fountain_redundancy=best_cfg_dict["fountain_redundancy"],
            fountain_seed=best_cfg_dict.get("fountain_seed", 1),
            fountain_max_degree=best_cfg_dict.get("fountain_max_degree", 4),
            min_gc_fraction=best_cfg_dict.get("min_gc_fraction", 0.35),
            max_gc_fraction=best_cfg_dict.get("max_gc_fraction", 0.65),
            max_homopolymer=best_cfg_dict.get("max_homopolymer", 4),
            mask_search_limit=best_cfg_dict.get("mask_search_limit", 64),
        )
        best_mode = str(opt.get("reconstruction_mode", "direct"))

        strategies: list[dict[str, Any]] = [
            {"strategy": b["strategy"], "label": b["label"], "config": b["config"], "mode": b["mode"]}
            for b in BASELINES
        ]
        strategies.append(
            {
                "strategy": "optimizer_plan",
                "label": "OligoArk optimizer plan (calibrated, held-out evaluated)",
                "config": best_cfg,
                "mode": best_mode,
            }
        )

        profile_rows: list[dict[str, Any]] = []
        strategy_summaries: list[dict[str, Any]] = []
        for st in strategies:
            grp = _evaluate_config(payload, st["config"], channel, st["mode"], EVALUATION_SEEDS, st["strategy"])
            for r in grp:
                r["profile"] = profile_name
                r["strategy_label"] = st["label"]
            profile_rows.extend(grp)
            rows.extend(grp)
            n = len(grp)
            successes = sum(1 for r in grp if r["recovered"])
            lo, hi = wilson_interval(successes, n)
            strategy_summaries.append(
                {
                    "profile": profile_name,
                    "strategy": st["strategy"],
                    "strategy_label": st["label"],
                    "reconstruction_mode": st["mode"],
                    "config": _config_key(st["config"]),
                    "strand_count": grp[0]["strand_count"],
                    "encoded_nucleotides": grp[0]["encoded_nucleotides"],
                    "overhead_ratio": grp[0]["overhead_ratio"],
                    "trials": n,
                    "successes": successes,
                    "recovery_rate": round(successes / n, 4),
                    "ci95_low": round(lo, 4),
                    "ci95_high": round(hi, 4),
                    "median_encode_seconds": round(median(r["encode_seconds"] for r in grp), 6),
                    "median_decode_seconds": round(median(r["decode_seconds"] for r in grp), 6),
                    "median_total_seconds": round(median(r["total_seconds"] for r in grp), 6),
                    "mean_total_seconds": round(mean(r["total_seconds"] for r in grp), 6),
                }
            )
            print(
                f"  [exp6] {profile_name:<14} {st['strategy']:<15} {successes}/{n} "
                f"strands={grp[0]['strand_count']} overhead={grp[0]['overhead_ratio']:.3f}",
                flush=True,
            )

        optimizer_rows = [r for r in profile_rows if r["strategy"] == "optimizer_plan"]
        reeval_successes = sum(1 for r in optimizer_rows if r["recovered"])
        held_out = res_dict.get("held_out_recovery_rate")
        if held_out is not None and abs(float(held_out) - reeval_successes / len(EVALUATION_SEEDS)) > 1e-9:
            print(
                f"  [exp6] WARNING profile={profile_name}: OligoArk held_out={held_out} vs re-eval={reeval_successes}/{len(EVALUATION_SEEDS)}",
                flush=True,
            )

        evaluated = opt.get("evaluations") or []
        per_profile[profile_name] = {
            "channel": {
                "substitution_rate": channel.substitution_rate,
                "insertion_rate": channel.insertion_rate,
                "deletion_rate": channel.deletion_rate,
                "dropout_rate": channel.dropout_rate,
            },
            "calibration_seeds": list(CALIBRATION_SEEDS),
            "evaluation_seeds": list(EVALUATION_SEEDS),
            "optimizer_best_config": best_cfg_dict,
            "optimizer_reconstruction_mode": best_mode,
            "optimizer_best_score": opt.get("best_score"),
            "evaluated_candidates": opt.get("evaluated_candidates"),
            "total_possible_candidates": opt.get("total_possible_candidates"),
            "search_method": opt.get("search_method"),
            "search_seed": opt.get("search_seed"),
            "optimizer_rationale": opt.get("rationale"),
            "optimizer_evaluations": evaluated,
            "oligoark_held_out_recovery_rate": held_out,
            "oligoark_mean_runtime_seconds": res_dict.get("mean_runtime_seconds"),
            "reevaluated_optimizer_successes": reeval_successes,
            "strategy_summaries": strategy_summaries,
        }

    summary = {
        "experiment": NAME,
        "description": "Calibrate OligoArk's codec optimizer on calibration seeds, freeze the selected plan, and compare it on held-out evaluation seeds against three fixed codecs across three simulated channel profiles.",
        "payload_bytes": PAYLOAD_BYTES,
        "payload_seed": PAYLOAD_SEED,
        "payload_sha256": __import__("hashlib").sha256(payload).hexdigest(),
        "calibration_seeds": list(CALIBRATION_SEEDS),
        "evaluation_seeds": list(EVALUATION_SEEDS),
        "search_space": {
            "max_candidates": SEARCH_SPACE.max_candidates,
            "search_method": SEARCH_SPACE.search_method,
            "search_seed": SEARCH_SPACE.search_seed,
        },
        "workload": {
            "retention_years": WORKLOAD.retention_years,
            "accesses_per_year": WORKLOAD.accesses_per_year,
            "mutability": WORKLOAD.mutability,
            "retrieval_urgency": WORKLOAD.retrieval_urgency,
            "durability_priority": WORKLOAD.durability_priority,
            "energy_priority": WORKLOAD.energy_priority,
        },
        "profiles": per_profile,
        "rows_file": f"{NAME}_rows.csv",
        "wall_seconds": round(time.perf_counter() - started, 3),
    }
    save_experiment(NAME, summary, rows, row_file=f"{NAME}_rows.csv")
    flat_summaries = [s for p in per_profile.values() for s in p["strategy_summaries"]]
    write_csv(RESULTS / f"{NAME}_summary.csv", flat_summaries)
    return summary


if __name__ == "__main__":
    run()
