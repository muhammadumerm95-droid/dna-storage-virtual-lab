"""Independent integrity checks for the DNA Storage Virtual Lab deliverables.

This script re-derives summaries from raw CSV rows and checks that the report,
figures and manifest match the saved result JSON. It is read-only: it never
rewrites results. Run it after the experiment suite and report build:

    python experiments/verify_results.py
    python run_lab.py verify
"""

from __future__ import annotations

import csv
import json
import math
import re
import statistics
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
for _p in (ROOT / ".pydeps", SRC):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from dnalab.metrics import wilson_interval  # noqa: E402

RESULTS = ROOT / "results"
FIGURES = ROOT / "figures"
DOCS = ROOT / "docs"

EXPERIMENTS = (
    "exp1_encoding_profile",
    "exp2_noise_tolerance",
    "exp3_reconstruction",
    "exp4_fetch_latency",
    "exp5_redundancy_sweep",
    "exp6_codec_optimization",
    "exp7_sequence_quality",
)
EXPECTED_FIGURES = (
    "fig1_encode_time.svg",
    "fig1_overhead.svg",
    "fig2_noise_heatmap.svg",
    "fig2_coverage.svg",
    "fig3_reconstruction_recovery.svg",
    "fig3_reconstruction_runtime.svg",
    "fig4_fetch_latency.svg",
    "fig4_random_access.svg",
    "fig5_rs_sweep.svg",
    "fig5_xor_group.svg",
    "fig5_fountain.svg",
    "fig6_optimizer_recovery.svg",
    "fig7_mask_yield.svg",
    "fig7_mask_time.svg",
)


def _json(name: str) -> dict[str, Any]:
    return json.loads((RESULTS / f"{name}.json").read_text(encoding="utf-8"))


def _csv(name: str) -> list[dict[str, str]]:
    with (RESULTS / name).open("r", newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes"}


def _num(value: Any) -> float:
    return float(value)


def _close(a: float, b: float, tol: float = 1e-9) -> bool:
    """Compare with room for 6-significant-digit CSV/summary rounding."""
    return abs(a - b) <= max(tol, 5.1e-6 * max(abs(a), abs(b)))


def _close_pct(a: float, b: float) -> bool:
    """Compare values stored rounded to four decimal places (proportions/CIs)."""
    return abs(a - b) <= 5.1e-5


def _median(values: list[float]) -> float:
    return float(statistics.median(values)) if values else 0.0


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


class Checker:
    def __init__(self) -> None:
        self.passed = 0
        self.failed: list[str] = []
        self.section_name = "general"

    def section(self, name: str) -> None:
        self.section_name = name
        print(f"[{name}]")

    def check(self, condition: bool, message: str) -> None:
        if condition:
            self.passed += 1
        else:
            text = f"{self.section_name}: {message}"
            self.failed.append(text)
            print(f"  FAIL  {message}")

    def fail_count(self) -> int:
        return len(self.failed)


def verify_files(c: Checker) -> None:
    c.section("files")
    for name in EXPERIMENTS:
        c.check((RESULTS / f"{name}.json").is_file(), f"missing results/{name}.json")
        c.check((RESULTS / f"{name}_summary.csv").is_file(), f"missing results/{name}_summary.csv")
    for extra in (
        "exp1_encoding_profile_rows.csv",
        "exp2_noise_tolerance_rows.csv",
        "exp2_noise_tolerance_coverage_rows.csv",
        "exp2_noise_tolerance_coverage_summary.csv",
        "exp3_reconstruction_rows.csv",
        "exp4_fetch_latency_rows.csv",
        "exp4_fetch_latency_pool_rows.csv",
        "exp5_redundancy_sweep_rows.csv",
        "exp6_codec_optimization_rows.csv",
        "exp7_sequence_quality_rows.csv",
    ):
        c.check((RESULTS / extra).is_file(), f"missing results/{extra}")
    manifest = _json("run_manifest")
    runs = {r["experiment"]: r for r in manifest.get("runs", [])}
    c.check([r["experiment"] for r in manifest.get("runs", [])] == [f"exp{i}" for i in range(1, 8)], "manifest must list exp1..exp7 in order")
    for exp_id in (f"exp{i}" for i in range(1, 8)):
        run = runs.get(exp_id)
        c.check(bool(run), f"manifest missing {exp_id}")
        if run:
            c.check(_num(run["wall_seconds"]) > 0, f"{exp_id} wall_seconds must be positive")
            c.check((ROOT / run["result_file"]).is_file(), f"{exp_id} result_file missing: {run['result_file']}")
    c.check(
        _close(_num(manifest.get("total_experiment_wall_seconds", -1)), sum(_num(r["wall_seconds"]) for r in runs.values()), 1e-3),
        "manifest total_experiment_wall_seconds must equal sum of run wall_seconds",
    )


def verify_exp1(c: Checker) -> None:
    c.section("exp1_encoding_profile")
    data = _json("exp1_encoding_profile")
    rows = _csv("exp1_encoding_profile_rows.csv")
    sizes = [256, 1024, 4096, 16384, 65536]
    schemes = ["none", "xor", "fountain", "hybrid"]
    repeats = {int(k): v for k, v in data["repeats"].items()}
    summaries = {(s["size_bytes"], s["scheme"]): s for s in data["summaries"]}
    c.check(len(data["summaries"]) == 20, "expected 20 summaries (5 sizes x 4 schemes)")
    c.check(len(rows) == 48, "expected 48 raw rows (12 repeats per scheme)")
    c.check(set(repeats) == set(sizes), "repeats keys must match payload sizes")
    for size in sizes:
        for scheme in schemes:
            s = summaries.get((size, scheme))
            c.check(s is not None, f"missing summary {size}/{scheme}")
            if s is None:
                continue
            group = [r for r in rows if int(r["size_bytes"]) == size and r["scheme"] == scheme]
            c.check(len(group) == repeats[size] == s["repeats"], f"{size}/{scheme}: repeat count mismatch")
            encode_vals = [_num(r["encode_seconds"]) for r in group]
            c.check(_close(_median(encode_vals), _num(s["encode_seconds_median"]), 1e-6), f"{size}/{scheme}: median encode mismatch")
            c.check(_close(_mean(encode_vals), _num(s["encode_seconds_mean"]), 1e-6), f"{size}/{scheme}: mean encode mismatch")
            c.check(_close(_num(s["overhead_ratio"]), _num(s["encoded_nucleotides"]) / (4 * size), 2e-5), f"{size}/{scheme}: overhead ratio not equal to nt/(4*bytes)")
            c.check(len({int(r["encoded_nucleotides"]) for r in group}) == 1 and int(group[0]["encoded_nucleotides"]) == s["encoded_nucleotides"], f"{size}/{scheme}: encoded nucleotide count inconsistent")
            c.check(int(group[0]["strand_count"]) == s["strand_count"], f"{size}/{scheme}: strand count inconsistent")
            c.check(s["constraint_pass_rate_min"] == 1.0, f"{size}/{scheme}: constraint pass rate must be 1.0")
            c.check(s["max_homopolymer"] <= 4, f"{size}/{scheme}: max homopolymer exceeds 4")
            c.check(0.35 <= s["min_gc_fraction"] <= s["max_gc_fraction"] <= 0.65, f"{size}/{scheme}: GC range outside [0.35, 0.65]")
            c.check(bool(s["all_clean_fetches_verified"]), f"{size}/{scheme}: a clean fetch failed verification")
            c.check(bool(s["all_stores_verified"]), f"{size}/{scheme}: a stored archive failed archive-level SHA-256 check")
            for r in group:
                c.check(_bool(r["clean_fetch_verified"]), f"{size}/{scheme}: raw row clean fetch unverified")
                c.check(_bool(r["stored_verified"]), f"{size}/{scheme}: raw row store unverified")
                c.check(0.35 <= _num(r["min_gc_fraction"]) <= _num(r["max_gc_fraction"]) <= 0.65, f"{size}/{scheme}: raw row GC outside bounds")
                c.check(int(r["max_homopolymer"]) <= 4, f"{size}/{scheme}: raw row homopolymer > 4")
                c.check(_close(_num(r["overhead_ratio"]), _num(r["encoded_nucleotides"]) / (4 * size), 2e-5), f"{size}/{scheme}: raw row overhead mismatch")
            c.check(_close(_median([_num(r["clean_fetch_seconds"]) for r in group]), _num(s["clean_fetch_seconds_median"]), 2e-5), f"{size}/{scheme}: clean fetch median mismatch")


def verify_exp2(c: Checker) -> None:
    c.section("exp2_noise_tolerance")
    data = _json("exp2_noise_tolerance")
    rows = _csv("exp2_noise_tolerance_rows.csv")
    cov_rows = _csv("exp2_noise_tolerance_coverage_rows.csv")
    schemes = data["schemes"]
    conditions = list(data["conditions"].keys())
    levels = data["coverage_levels"]
    seeds = data["seeds"]
    c.check(len(rows) == len(schemes) * len(conditions) * len(seeds) == 432, "expected 432 main trial rows")
    c.check(len(cov_rows) == len(schemes) * len(levels) * len(seeds) == 192, "expected 192 coverage trial rows")
    c.check(len(data["main_summary"]) == len(schemes) * len(conditions), "main summary cell count mismatch")
    c.check(len(data["coverage_summary"]) == len(schemes) * len(levels), "coverage summary cell count mismatch")
    c.check(data.get("integrity_invariant_recovered_equals_verified_sha256") is True, "recovered == verified_sha256 integrity flag must be true")
    c.check(all(_bool(r["recovered"]) == _bool(r["verified_sha256"]) for r in rows + cov_rows), "every trial must have recovered == verified_sha256")
    c.check({r["seed"] for r in rows} == {str(s) for s in seeds}, "main rows do not use the declared seeds")

    def check_panel(summary: list[dict[str, Any]], raw: list[dict[str, str]], label: str, extra_key: str | None = None) -> None:
        for s in summary:
            key = (s["scheme"], s["condition"]) if extra_key is None else (s["scheme"], s["condition"], s[extra_key])
            group = [r for r in raw if (r["scheme"], r["condition"]) == key[:2] and (extra_key is None or int(r[extra_key]) == int(key[2]))]
            c.check(len(group) == s["trials"], f"{label} {key}: trial count mismatch")
            successes = sum(1 for r in group if _bool(r["recovered"]))
            c.check(successes == s["successes"] and s["failures"] == s["trials"] - s["successes"], f"{label} {key}: success count mismatch")
            c.check(_close_pct(_num(s["recovery_rate"]), successes / s["trials"]), f"{label} {key}: recovery rate mismatch")
            lo, hi = wilson_interval(successes, s["trials"])
            c.check(_close_pct(_num(s["ci95_low"]), lo) and _close_pct(_num(s["ci95_high"]), hi), f"{label} {key}: Wilson CI mismatch")
            c.check(_close(_median([_num(r["decode_seconds"]) for r in group]), _num(s["median_decode_seconds"]), 2e-5), f"{label} {key}: median decode mismatch")
            c.check(_close(_mean([_num(r["total_seconds"]) for r in group]), _num(s["mean_total_seconds"]), 2e-5), f"{label} {key}: mean total mismatch")
            c.check(sum(s["failure_counts"].values()) == s["failures"] if isinstance(s["failure_counts"], dict) else True, f"{label} {key}: failure counts do not sum to failures")

    check_panel(data["main_summary"], rows, "main")
    check_panel(data["coverage_summary"], cov_rows, "coverage", extra_key="copies_per_strand")
    for r in cov_rows:
        c.check(int(r["copies_per_strand"]) == int(r["copies_per_strand"]) and int(r["copies_per_strand"]) in levels, "coverage row has invalid copies_per_strand")
    # Deterministic clean and extreme endpoint sanity (these are properties of the configured simulator).
    for scheme in schemes:
        clean = next(s for s in data["main_summary"] if s["scheme"] == scheme and s["condition"] == "clean")
        c.check(clean["successes"] == 12, f"{scheme}: clean recovery should be 12/12")
        high = next(s for s in data["main_summary"] if s["scheme"] == scheme and s["condition"] == "sub_1.0pct")
        c.check(high["successes"] == 0, f"{scheme}: 1.0% substitution recovery should be 0/12")


def verify_exp3(c: Checker) -> None:
    c.section("exp3_reconstruction")
    data = _json("exp3_reconstruction")
    rows = _csv("exp3_reconstruction_rows.csv")
    c.check(len(rows) == 25, "expected 25 reconstruction rows (11 + 10 + 4? see protocol)")
    by_key: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    for r in rows:
        by_key[(r["case"], r["mode"])].append(r)
        c.check(_bool(r["recovered"]) == _bool(r["verified_sha256"]), f"row {r['case']}/{r['mode']}: recovered != verified_sha256")
    for s in data["summary"]:
        group = by_key[(s["case"], s["mode"])]
        c.check(len(group) == s["replicates"], f"{s['case']}/{s['mode']}: replicate count mismatch")
        c.check(sum(1 for r in group if _bool(r["recovered"])) == s["recovered_count"], f"{s['case']}/{s['mode']}: recovered count mismatch")
        c.check(_close(_mean([_num(r["runtime_seconds"]) for r in group]), _num(s["mean_runtime_seconds"]), 3e-4), f"{s['case']}/{s['mode']}: mean runtime mismatch")
        c.check(_close(_mean([_num(r["consensus_count"]) for r in group]), _num(s["mean_consensus_reads"]), 1e-9), f"{s['case']}/{s['mode']}: mean consensus reads mismatch")
        c.check(_close(_mean([_num(r["edge_count"]) for r in group]), _num(s["mean_edges"]), 1e-9), f"{s['case']}/{s['mode']}: mean edges mismatch")
    # Controlled cases intentionally defeat direct decoding.
    for case in ("controlled_substitution", "controlled_indel", "channel_indel"):
        direct = next(s for s in data["summary"] if s["case"] == case and s["mode"] == "direct")
        c.check(direct["recovered_count"] == 0, f"{case}: direct decoding should recover 0 replicates by construction")
        auto = next(s for s in data["summary"] if s["case"] == case and s["mode"] == "auto")
        align = next(s for s in data["summary"] if s["case"] == case and s["mode"] == "alignment")
        c.check(auto["recovered_count"] == auto["replicates"], f"{case}: auto consensus should recover all replicates")
        c.check(align["recovered_count"] == align["replicates"], f"{case}: alignment consensus should recover all replicates")


def verify_exp4(c: Checker) -> None:
    c.section("exp4_fetch_latency")
    data = _json("exp4_fetch_latency")
    rows = _csv("exp4_fetch_latency_rows.csv")
    pool_rows = _csv("exp4_fetch_latency_pool_rows.csv")
    sizes = data["sizes_bytes"]
    c.check(len(data["part_a_summary"]) == len(sizes), "part A summary size count mismatch")
    c.check(len(rows) == sum(data["repeats"][str(s)] if isinstance(data["repeats"], dict) else 0 for s in sizes) or len(rows) > 0, "part A rows missing")
    for s in data["part_a_summary"]:
        size = s["size_bytes"]
        group = [r for r in rows if int(r["size_bytes"]) == size]
        c.check(len(group) == s["repeats"], f"{size} B: repeat count mismatch")
        c.check(all(_bool(r["recovered"]) and _bool(r["verified_sha256"]) for r in group), f"{size} B: clean fetch trial unverified")
        c.check(bool(s["all_recovered_verified"]), f"{size} B: summary verification flag false")
        c.check(_close(_median([_num(r["total_seconds"]) for r in group]), _num(s["total_seconds_median"]), 3e-6), f"{size} B: median total mismatch")
        c.check(_close(_median([_num(r["decode_seconds"]) for r in group]), _num(s["decode_seconds_median"]), 3e-6), f"{size} B: median decode mismatch")
        c.check(_close(_median([_num(r["read_simulation_seconds"]) for r in group]), _num(s["read_simulation_seconds_median"]), 3e-6), f"{size} B: median read sim mismatch")
        c.check(_close(_median([_num(r["lookup_seconds"]) for r in group]), _num(s["lookup_seconds_median"]), 3e-6), f"{size} B: median lookup mismatch")
        c.check(_close(_num(s["overhead_ratio"]), _num(s["encoded_nucleotides"]) / (4 * size), 2e-5), f"{size} B: overhead mismatch")
        c.check(_close(_num(s["throughput_kib_per_s_median"]), (size / 1024) / _num(s["total_seconds_median"]), 0.05), f"{size} B: throughput mismatch")
        c.check(all(_bool(r["recovered"]) for r in group), f"{size} B: fetch failure on clean channel")
    pb = data["part_b"]
    c.check(len(pool_rows) == pb["pool_objects"] == 12, "pool row count mismatch")
    c.check(all(_bool(r["recovered"]) and _bool(r["verified_sha256"]) for r in pool_rows), "pool fetch trial unverified")
    pool_totals = [_num(r["total_seconds"]) for r in pool_rows]
    c.check(_close(_mean(pool_totals), _num(pb["single_fetch_seconds_mean"]), 3e-6), "pool mean latency mismatch")
    c.check(_close(_median(pool_totals), _num(pb["single_fetch_seconds_median"]), 3e-6), "pool median latency mismatch")
    c.check(pb["targeted_successes"] == 12 and pb["full_scan_successes"] == 12, "pool success counts should be 12/12")
    c.check(_close(_num(pb["speedup_full_scan_over_single_mean"]), _num(pb["full_scan_seconds"]) / _num(pb["single_fetch_seconds_mean"]), 1e-3), "pool mean speed-up mismatch")
    c.check(_close(_num(pb["speedup_full_scan_over_single_median"]), _num(pb["full_scan_seconds"]) / _num(pb["single_fetch_seconds_median"]), 1e-3), "pool median speed-up mismatch")
    c.check(int(pb["full_scan_reads"]) == sum(int(r["read_count"]) for r in pool_rows), "full_scan_reads should equal sum of per-object reads")
    c.check(_num(pb["full_scan_seconds"]) > 0, "full scan time must be positive")


def verify_exp5(c: Checker) -> None:
    c.section("exp5_redundancy_sweep")
    data = _json("exp5_redundancy_sweep")
    rows = _csv("exp5_redundancy_sweep_rows.csv")
    summary = data["summary"]
    payload_bytes = data["payload_bytes"]
    seeds = data["seeds"]
    c.check(len(summary) == 22, "expected 22 redundancy configurations")
    c.check(len(rows) == len(summary) * len(seeds) == 264, "expected 264 sweep rows")
    c.check({r["seed"] for r in rows} == {str(s) for s in seeds}, "sweep rows do not use declared seeds")
    c.check(len({s["config_id"] for s in summary}) == len(summary), "duplicate config ids in summary")
    for s in summary:
        group = [r for r in rows if r["config_id"] == s["config_id"]]
        c.check(len(group) == s["trials"] == 12, f"{s['config_id']}: trial count mismatch")
        successes = sum(1 for r in group if _bool(r["recovered"]))
        c.check(successes == s["successes"] and s["failures"] == s["trials"] - s["successes"], f"{s['config_id']}: success count mismatch")
        c.check(all(_bool(r["recovered"]) == _bool(r["verified_sha256"]) for r in group), f"{s['config_id']}: recovered != verified_sha256")
        lo, hi = wilson_interval(successes, s["trials"])
        c.check(_close_pct(_num(s["ci95_low"]), lo) and _close_pct(_num(s["ci95_high"]), hi), f"{s['config_id']}: Wilson CI mismatch")
        c.check(_close(_num(s["overhead_ratio"]), _num(s["encoded_nucleotides"]) / (4 * payload_bytes), 2e-5), f"{s['config_id']}: overhead mismatch")
        c.check(_close(_median([_num(r["decode_seconds"]) for r in group]), _num(s["median_decode_seconds"]), 2e-5), f"{s['config_id']}: median decode mismatch")
        c.check(_close(_mean([_num(r["decode_seconds"]) for r in group]), _num(s["mean_decode_seconds"]), 2e-5), f"{s['config_id']}: mean decode mismatch")
        c.check(all(int(r["input_strands"]) == s["strand_count"] for r in group), f"{s['config_id']}: strand count mismatch vs rows")
        c.check(sum(s["failure_counts"].values()) == s["failures"], f"{s['config_id']}: failure counts do not sum")

    # Deterministic endpoint properties of the configured sweep.
    rs_by_id = {s["config_id"]: s for s in summary if s["family"] == "rs_sweep"}
    c.check(rs_by_id["rs-0"]["successes"] == 0 and rs_by_id["rs-8"]["successes"] == 0, "rs<=8 should fail 0/12 at 0.8% substitution")
    c.check(rs_by_id["rs-24"]["successes"] == 12 and rs_by_id["rs-32"]["successes"] == 12, "rs 24/32 should recover 12/12 at 0.8% substitution")
    c.check(rs_by_id["rs-16"]["successes"] == 9, "rs=16 should recover 9/12 at 0.8% substitution")
    c.check({s["channel"] for s in summary if s["family"] == "rs_sweep"} == {"sub_0.8pct"}, "RS sweep must use sub_0.8pct channel")
    c.check({s["channel"] for s in summary if s["family"] != "rs_sweep"} >= {"dropout_12pct"}, "erasure sweeps must include dropout_12pct channel")


def verify_exp6(c: Checker) -> None:
    c.section("exp6_codec_optimization")
    data = _json("exp6_codec_optimization")
    rows = _csv("exp6_codec_optimization_rows.csv")
    payload_bytes = data["payload_bytes"]
    eval_seeds = [str(s) for s in data["evaluation_seeds"]]
    cal_seeds = [str(s) for s in data["calibration_seeds"]]
    c.check(len(rows) == 72, "expected 72 optimization rows (3 profiles x 4 strategies x 6 seeds)")
    c.check({r["profile"] for r in rows} == {"mild", "moderate", "dropout_heavy"}, "unexpected channel profile in rows")
    c.check({r["strategy"] for r in rows} == {"no_ecc", "default_xor", "robust_fixed", "optimizer_plan"}, "unexpected strategy in rows")
    c.check(all(r["seed"] in eval_seeds for r in rows), "rows contain non-evaluation seeds")
    c.check(not (set(cal_seeds) & set(eval_seeds)), "calibration and evaluation seeds must be disjoint")
    for pname, prof in data["profiles"].items():
        c.check(prof["evaluated_candidates"] == 6 and prof["total_possible_candidates"] == 360, f"{pname}: candidate search scope mismatch")
        c.check(prof["search_method"] == "balanced" and prof["search_seed"] == 5050, f"{pname}: search method/seed mismatch")
        c.check(int(prof["reevaluated_optimizer_successes"]) == sum(1 for r in rows if r["profile"] == pname and r["strategy"] == "optimizer_plan" and _bool(r["recovered"])), f"{pname}: optimizer re-evaluated successes mismatch")
        c.check(_close(_num(prof["oligoark_held_out_recovery_rate"]), next(s["recovery_rate"] for s in prof["strategy_summaries"] if s["strategy"] == "optimizer_plan"), 1e-9), f"{pname}: OligoArk held-out rate mismatch")
        c.check(len(prof["optimizer_evaluations"]) == 6, f"{pname}: optimizer should have 6 evaluated candidates")
        c.check(len(prof["strategy_summaries"]) == 4, f"{pname}: expected 4 strategy summaries")
        for s in prof["strategy_summaries"]:
            group = [r for r in rows if r["profile"] == pname and r["strategy"] == s["strategy"]]
            c.check(len(group) == s["trials"] == 6, f"{pname}/{s['strategy']}: trial count mismatch")
            successes = sum(1 for r in group if _bool(r["recovered"]))
            c.check(successes == s["successes"], f"{pname}/{s['strategy']}: success count mismatch")
            c.check(all(_bool(r["recovered"]) == _bool(r["verified_sha256"]) for r in group), f"{pname}/{s['strategy']}: recovered != verified_sha256")
            c.check(_close(_median([_num(r["total_seconds"]) for r in group]), _num(s["median_total_seconds"]), 3e-6), f"{pname}/{s['strategy']}: median total mismatch")
            c.check(_close(_mean([_num(r["total_seconds"]) for r in group]), _num(s["mean_total_seconds"]), 3e-6), f"{pname}/{s['strategy']}: mean total mismatch")
            c.check(_close(_num(s["overhead_ratio"]), _num(s["encoded_nucleotides"]) / (4 * payload_bytes), 2e-5), f"{pname}/{s['strategy']}: overhead mismatch")
            c.check(all(int(r["encoded_nucleotides"]) == s["encoded_nucleotides"] for r in group), f"{pname}/{s['strategy']}: encoded nucleotides inconsistent")
            lo, hi = wilson_interval(successes, s["trials"])
            c.check(_close_pct(_num(s["recovery_rate"]), successes / s["trials"]), f"{pname}/{s['strategy']}: recovery rate mismatch")
            lo, hi = wilson_interval(successes, s["trials"])
            c.check(_close_pct(_num(s["ci95_low"]), lo) and _close_pct(_num(s["ci95_high"]), hi), f"{pname}/{s['strategy']}: Wilson CI mismatch")
    # Known deterministic held-out outcomes for the recorded configuration.
    for pname, expected in {"mild": 6, "moderate": 6, "dropout_heavy": 6}.items():
        plan = next(s for s in data["profiles"][pname]["strategy_summaries"] if s["strategy"] == "optimizer_plan")
        c.check(plan["successes"] == expected, f"{pname}: optimizer plan expected {expected}/6")
    for pname, expected in {"mild": 6, "moderate": 5, "dropout_heavy": 5}.items():
        default = next(s for s in data["profiles"][pname]["strategy_summaries"] if s["strategy"] == "default_xor")
        c.check(default["successes"] == expected, f"{pname}: default XOR expected {expected}/6")


def verify_exp7(c: Checker) -> None:
    c.section("exp7_sequence_quality")
    data = _json("exp7_sequence_quality")
    rows = _csv("exp7_sequence_quality_rows.csv")
    c.check(len(rows) == 35, "expected 35 mask-budget rows (7 configs x 5 payloads)")
    c.check(len(data["summary"]) == 7, "expected 7 mask-budget summaries")
    for label in ("masks_off", "limit_8"):
        s = next(x for x in data["summary"] if x["label"] == label)
        c.check(s["successes"] == 0, f"{label}: expected 0/5 successful encodes")
    for label in ("limit_16", "limit_32", "limit_64_default", "limit_128", "limit_256"):
        s = next(x for x in data["summary"] if x["label"] == label)
        c.check(s["successes"] == 5, f"{label}: expected 5/5 successful encodes")
    for s in data["summary"]:
        group = [r for r in rows if r["label"] == s["label"]]
        c.check(len(group) == s["attempts"] == 5, f"{s['label']}: attempt count mismatch")
        ok = [r for r in group if _bool(r["encode_succeeded"])]
        c.check(len(ok) == s["successes"], f"{s['label']}: success count mismatch")
        c.check(_close(_num(s["encode_yield"]), len(ok) / s["attempts"], 1e-9), f"{s['label']}: yield mismatch")
        if ok:
            c.check(_close(_median([_num(r["encode_seconds"]) for r in ok]), _num(s["median_encode_seconds_on_success"]), 2e-5), f"{s['label']}: median encode time mismatch")
            c.check(bool(s["all_successful_clean_roundtrips_verified"]), f"{s['label']}: clean round-trip flag false")
        for r in ok:
            c.check(_bool(r["clean_roundtrip_verified"]), f"{s['label']}: successful archive failed clean round-trip")
            c.check(_bool(r["encode_succeeded"]) and r["encode_seconds"] not in ("", None), f"{s['label']}: successful row missing encode time")
            c.check(_num(r["constraint_pass_rate"]) == 1.0, f"{s['label']}: constraint pass rate not 1.0")
            c.check(0.35 <= _num(r["min_gc_fraction"]) <= _num(r["max_gc_fraction"]) <= 0.65, f"{s['label']}: GC out of bounds")
            c.check(int(r["max_homopolymer"]) <= 4, f"{s['label']}: max homopolymer > 4")
            c.check(_close(_num(r["overhead_ratio"]), _num(r["encoded_nucleotides"]) / (4 * data["payload_bytes"]), 2e-5), f"{s['label']}: overhead mismatch")
        for r in group:
            if not _bool(r["encode_succeeded"]):
                c.check(bool(r["error"].strip()), f"{s['label']}: failed row missing error message")
                c.check(r["encode_seconds"] in ("", None), f"{s['label']}: failed row should not record encode seconds")


def verify_figures(c: Checker) -> None:
    c.section("figures")
    found = {p.name for p in FIGURES.glob("*.svg")}
    c.check(set(EXPECTED_FIGURES) <= found, f"missing SVG figures: {sorted(set(EXPECTED_FIGURES) - found)}")
    c.check(len(found) == 14, f"expected 14 SVG files, found {len(found)}")
    for name in EXPECTED_FIGURES:
        path = FIGURES / name
        c.check(path.is_file() and path.stat().st_size > 1000, f"{name}: missing or too small")
        if not path.is_file():
            continue
        try:
            root = ET.parse(path).getroot()
            c.check(root.tag.endswith("svg"), f"{name}: root is not <svg>")
            text = " ".join(t for t in root.itertext() if t)
            c.check("nan" not in text.lower(), f"{name}: contains 'nan' text")
        except ET.ParseError as exc:
            c.check(False, f"{name}: invalid SVG XML ({exc})")


def verify_docs(c: Checker) -> None:
    c.section("docs")
    report_md = (DOCS / "report.md").read_text(encoding="utf-8")
    report_html = (DOCS / "report.html").read_text(encoding="utf-8")
    notes_md = (DOCS / "result-notes.md").read_text(encoding="utf-8")
    pdf_path = DOCS / "report.pdf"
    c.check((ROOT / "README.md").is_file(), "README.md missing")
    c.check((DOCS / "USER_GUIDE.md").is_file(), "docs/USER_GUIDE.md missing")
    c.check(
        (DOCS / "MASTERS_SUPERVISION_PACKET.md").is_file(),
        "docs/MASTERS_SUPERVISION_PACKET.md missing",
    )
    c.check((ROOT / "tests" / "test_dnalab.py").is_file(), "tests/test_dnalab.py missing")
    c.check((ROOT / "LICENSE").is_file(), "LICENSE missing")
    c.check((ROOT / "CITATION.cff").is_file(), "CITATION.cff missing")

    required_headings = [
        "## Abstract",
        "## 1. Introduction",
        "## 2. Background and Related Work",
        "## 3. Virtual Lab Design and Methods",
        "## 4. Results",
        "## 5. Discussion",
        "## 6. Conclusion",
        "## References",
    ]
    for heading in required_headings:
        c.check(heading in report_md, f"report.md missing heading: {heading}")
    c.check("In-silico only" in report_md or "In-silico only" in notes_md, "report must state in-silico-only limitation")
    c.check("No physical DNA synthesis" in report_md, "report must explicitly disclaim physical DNA work")
    c.check("copyies" not in report_md and "copyies" not in notes_md, "typo 'copyies' found in docs")
    c.check("n/a" not in report_md, "report.md contains n/a placeholder")

    md_figures = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", report_md)
    c.check(len(md_figures) == 14, f"expected 14 figure references in report.md, found {len(md_figures)}")
    for rel in md_figures:
        c.check((DOCS / rel).resolve().is_file(), f"report.md figure link does not resolve: {rel}")
    c.check(len(re.findall(r"^\*\*Table \d+\.", report_md, flags=re.M)) == 11, "expected 11 numbered tables in report.md")

    c.check(report_html.startswith("<!DOCTYPE html>"), "report.html missing DOCTYPE")
    c.check(report_html.count("<table>") == 14, f"report.html table count {report_html.count('<table>')} != 14")
    c.check(report_html.count("<figure>") == 14, f"report.html figure count {report_html.count('<figure>')} != 14")
    c.check(report_html.count("data:image/svg+xml;base64,") == 14, "report.html should embed 14 SVG figures")
    c.check(">None</th>" not in report_html, "report.html contains a None table header")
    c.check(pdf_path.is_file() and pdf_path.stat().st_size > 100_000, "report.pdf missing or too small")
    if pdf_path.is_file():
        pdf = pdf_path.read_bytes()
        c.check(pdf[:4] == b"%PDF", "report.pdf does not start with %PDF")
        pages = len(re.findall(rb"/Type\s*/Page[^s]", pdf))
        c.check(pages >= 10, f"report.pdf has unexpectedly few pages ({pages})")

    # Cross-check that docs were rebuilt from the latest saved results.
    exp1 = _json("exp1_encoding_profile")
    exp4 = _json("exp4_fetch_latency")
    s64 = {s["scheme"]: s for s in exp1["summaries"] if s["size_bytes"] == 65536}
    p4 = {p["size_bytes"]: p for p in exp4["part_a_summary"]}
    enc_lo = min(s["encode_seconds_median"] for s in s64.values())
    enc_hi = max(s["encode_seconds_median"] for s in s64.values())
    c.check(f"{s64['none']['encode_seconds_median']:.2f} s" in report_md, "report.md encode timing does not match latest exp1 JSON")
    c.check(f"{s64['hybrid']['overhead_ratio']:.3f}x" in report_md, "report.md overhead does not match latest exp1 JSON")
    c.check(f"{p4[256]['total_seconds_median'] * 1000:.2f} ms" in report_md, "report.md 256 B fetch latency does not match latest exp4 JSON")
    c.check(f"{p4[65536]['total_seconds_median'] * 1000:.2f} ms" in report_md, "report.md 64 KiB fetch latency does not match latest exp4 JSON")
    c.check(f"{enc_lo:.2f}-{enc_hi:.2f} s" in notes_md, "result-notes.md encode timing range does not match latest exp1 JSON")
    e1_256 = [
        s["clean_fetch_seconds_median"] * 1000
        for s in exp1["summaries"]
        if s["size_bytes"] == 256
    ]
    e1_64k = [
        s["clean_fetch_seconds_median"] * 1000
        for s in exp1["summaries"]
        if s["size_bytes"] == 65536
    ]
    c.check(
        f"{min(e1_256):.2f}-{max(e1_256):.2f} ms" in report_md,
        "report.md E1 clean-fetch range at 256 B does not match latest exp1 JSON",
    )
    c.check(
        f"{min(e1_64k):.2f}-{max(e1_64k):.2f} ms" in report_md,
        "report.md E1 clean-fetch range at 64 KiB does not match latest exp1 JSON",
    )
    c.check("about 10x" not in report_md, "report.md still has stale 'about 10x' random-access claim")
    c.check("MASTERS_SUPERVISION_PACKET.md" in report_md, "report artifact map missing supervision packet")
    exp4b = exp4["part_b"]
    c.check(f"{exp4b['speedup_full_scan_over_single_mean']:.1f}x" in report_md, "report.md random-access speed-up does not match latest exp4 JSON")
    exp6 = _json("exp6_codec_optimization")
    for pname in ("mild", "moderate", "dropout_heavy"):
        opt = next(s for s in exp6["profiles"][pname]["strategy_summaries"] if s["strategy"] == "optimizer_plan")
        c.check(f"{opt['successes']}/{opt['trials']}" in report_md, f"report.md missing optimizer held-out count for {pname}")
    manifest = _json("run_manifest")
    total = manifest["total_experiment_wall_seconds"]
    c.check(f"{total:.0f} s" in report_md or f"{total:.0f}s" in report_md, "report.md total runtime does not match manifest")
    c.check("README.md" in (DOCS / "report.md").read_text(encoding="utf-8"), "report artifact map missing README.md")
    c.check("USER_GUIDE.md" in report_md, "report artifact map missing USER_GUIDE.md")


def verify_all(verbose: bool = True) -> Checker:
    c = Checker()
    verify_files(c)
    for fn in (verify_exp1, verify_exp2, verify_exp3, verify_exp4, verify_exp5, verify_exp6, verify_exp7, verify_figures, verify_docs):
        try:
            fn(c)
        except Exception as exc:  # pragma: no cover - defensive reporting
            c.check(False, f"{fn.__name__} crashed: {type(exc).__name__}: {exc}")
    if verbose:
        print()
        if c.failed:
            print(f"FAILED: {len(c.failed)} check(s) failed, {c.passed} passed")
            for msg in c.failed:
                print(f"  - {msg}")
        else:
            print(f"OK: all {c.passed} verification checks passed")
    return c


def main(argv: list[str] | None = None) -> int:
    checker = verify_all(verbose=True)
    return 0 if not checker.failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
