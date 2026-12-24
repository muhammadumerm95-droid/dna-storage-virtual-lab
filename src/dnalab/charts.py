"""Build all SVG figures for the DNA Storage Virtual Lab from saved results."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from . import svgcharts as sc

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "results"
FIGURES = ROOT / "figures"

SCHEME_LABELS = {"none": "None", "xor": "XOR parity", "fountain": "Fountain", "hybrid": "Hybrid"}
SCHEME_ORDER = ("none", "xor", "fountain", "hybrid")
CONDITION_LABELS = {
    "clean": "clean",
    "dropout_5pct": "drop 5%",
    "dropout_10pct": "drop 10%",
    "dropout_15pct": "drop 15%",
    "sub_0.2pct": "sub 0.2%",
    "sub_0.5pct": "sub 0.5%",
    "sub_1.0pct": "sub 1.0%",
    "drop10_sub0.5": "drop10+sub0.5",
    "drop20_sub0.5": "drop20+sub0.5",
}
MODE_ORDER = ("direct", "auto", "medoid", "alignment", "trace")
MODE_LABELS = {
    "direct": "Direct",
    "auto": "Auto (default graph)",
    "medoid": "Graph + medoid",
    "alignment": "Graph + alignment",
    "trace": "Graph + trace",
}


def _load(name: str) -> dict[str, Any]:
    return json.loads((RESULTS / f"{name}.json").read_text(encoding="utf-8"))


def _size_label(n: int) -> str:
    if n >= 1024:
        return f"{n // 1024} KiB"
    return f"{n} B"


def chart_encoding(exp1: dict[str, Any]) -> list[Path]:
    paths: list[Path] = []
    summaries = exp1["summaries"]
    sizes = list(exp1["sizes_bytes"])
    series_time = []
    series_overhead = []
    for scheme in SCHEME_ORDER:
        rows = sorted((s for s in summaries if s["scheme"] == scheme), key=lambda s: sizes.index(s["size_bytes"]))
        series_time.append((SCHEME_LABELS[scheme], [r["encode_seconds_median"] for r in rows]))
        series_overhead.append((SCHEME_LABELS[scheme], [r["overhead_ratio"] for r in rows]))
    paths.append(
        sc.line_chart(
            FIGURES / "fig1_encode_time.svg",
            "Encoding time scales linearly with payload size",
            "Payload size (bytes, log scale)",
            "Pure-Python encode time (s, log scale)",
            sizes,
            series_time,
            logx=True,
            logy=True,
            note="Default codec (chunk=96, rs=8, parity group=8, fountain redundancy=0.25); median of 1-3 repeats. Wall-clock software timing, not DNA synthesis.",
            width=960,
            height=560,
        )
    )
    paths.append(
        sc.grouped_bar_chart(
            FIGURES / "fig1_overhead.svg",
            "Storage overhead by redundancy scheme",
            [_size_label(s) for s in sizes],
            series_overhead,
            y_label="Encoded nucleotides / (4 x payload bytes)",
            y_max=2.6,
            value_fmt="{:.2f}",
            note="Overhead includes framing, Reed-Solomon parity, masking and whole-strand XOR/fountain redundancy.",
            width=980,
            height=600,
        )
    )
    return paths


def chart_noise(exp2: dict[str, Any]) -> list[Path]:
    paths: list[Path] = []
    conds = list(exp2["conditions"].keys())
    col_labels = [CONDITION_LABELS.get(c, c) for c in conds]
    values: list[list[float]] = []
    for scheme in SCHEME_ORDER:
        row = []
        for c in conds:
            item = next(s for s in exp2["main_summary"] if s["scheme"] == scheme and s["condition"] == c)
            row.append(item["recovery_rate"])
        values.append(row)
    paths.append(
        sc.heatmap(
            FIGURES / "fig2_noise_heatmap.svg",
            "Recovery rate by redundancy scheme and simulated channel condition",
            [SCHEME_LABELS[s] for s in SCHEME_ORDER],
            col_labels,
            values,
            fmt="{:.0%}",
            note="2 KiB payload, 12 seeds per cell, one read copy per strand, direct decoding; SHA-256 verified. d = whole-strand dropout, sub = base substitution rate.",
            width=1020,
        )
    )
    cov = exp2["coverage_summary"]
    levels = list(exp2["coverage_levels"])
    series = []
    for scheme in SCHEME_ORDER:
        ys = []
        for lv in levels:
            item = next(s for s in cov if s["scheme"] == scheme and s["copies_per_strand"] == lv)
            ys.append(item["recovery_rate"] * 100)
        series.append((SCHEME_LABELS[scheme], ys))
    paths.append(
        sc.line_chart(
            FIGURES / "fig2_coverage.svg",
            "Extra read copies do not replace erasure coding",
            "copies_per_strand (sequenced reads per stored strand)",
            "Recovery rate (%)",
            levels,
            series,
            y_suffix="%",
            note="Channel: 20% dropout + 0.5% substitution; 2 KiB payload; 12 seeds per point; direct decoding. Note: dropout removes all copies of a strand.",
            width=940,
            height=560,
            value_labels=True,
        )
    )
    return paths


def chart_reconstruction(exp3: dict[str, Any]) -> list[Path]:
    paths: list[Path] = []
    summary = exp3["summary"]
    cases = ["controlled_substitution", "controlled_indel", "channel_indel"]
    case_labels = ["Controlled\nsubstitution".replace("\n", " "), "Controlled indel", "Simulated indel"]
    rate_series = []
    time_series = []
    for mode in MODE_ORDER:
        rates = []
        times = []
        for case in cases:
            item = next(s for s in summary if s["case"] == case and s["mode"] == mode)
            rates.append(item["recovery_rate"] * 100)
            times.append(item["mean_runtime_seconds"])
        rate_series.append((MODE_LABELS[mode], rates))
        time_series.append((MODE_LABELS[mode], times))
    paths.append(
        sc.grouped_bar_chart(
            FIGURES / "fig3_reconstruction_recovery.svg",
            "Consensus reconstruction rescues reads that direct decoding rejects",
            case_labels,
            rate_series,
            y_label="Recovery rate (%)",
            y_max=112,
            value_fmt="{:.0f}%",
            note="Controlled substitution: 2 replicates x 6 reads x 3 substitutions. Controlled indel: 2 replicates x 8 reads x (1 insertion + 1 deletion). Simulated indel: 1 run, seed 121, 6 reads. Threshold 0.90; SHA-256 verified.",
            width=1000,
            height=600,
        )
    )
    paths.append(
        sc.grouped_bar_chart(
            FIGURES / "fig3_reconstruction_runtime.svg",
            "Runtime cost of consensus reconstruction (log scale)",
            case_labels,
            time_series,
            y_label="Mean wall-clock runtime (s, log scale)",
            logy=True,
            value_fmt="{:.2f}s",
            note="Single-threaded pure-Python wall-clock time per read set; failed direct decodes are cheap, trace consensus is the slowest mode.",
            width=1000,
            height=600,
        )
    )
    return paths


def chart_fetch(exp4: dict[str, Any]) -> list[Path]:
    paths: list[Path] = []
    part_a = exp4["part_a_summary"]
    xs = [p["size_bytes"] for p in part_a]
    series = [
        ("Total fetch", [p["total_seconds_median"] * 1000 for p in part_a]),
        ("Decode", [p["decode_seconds_median"] * 1000 for p in part_a]),
        ("Read simulation", [p["read_simulation_seconds_median"] * 1000 for p in part_a]),
    ]
    paths.append(
        sc.line_chart(
            FIGURES / "fig4_fetch_latency.svg",
            "Clean-channel fetch latency scales linearly with payload size",
            "Payload size (bytes, log scale)",
            "Median latency (ms, log scale)",
            xs,
            series,
            logx=True,
            logy=True,
            note="Default XOR archive; 2-5 repeats per size; pure-Python wall-clock. Lookup is below 0.01 ms and not visible at this scale. Decode is ~60% of fetch time.",
            width=960,
            height=560,
        )
    )
    pb = exp4["part_b"]
    paths.append(
        sc.grouped_bar_chart(
            FIGURES / "fig4_random_access.svg",
            "Random access avoids a linear full-pool decode",
            ["Targeted fetch (1 object)", f"Sequential scan ({pb['pool_objects']} objects)"],
            [("Mean latency (ms)", [pb["single_fetch_seconds_mean"] * 1000, pb["full_scan_seconds"] * 1000])],
            y_label="Latency (ms)",
            value_fmt="{:.1f} ms",
            note=f"Pool of {pb['pool_objects']} objects x {pb['object_bytes'] // 1024} KiB, default XOR, clean channel. Targeted single-object fetch is {pb['speedup_full_scan_over_single_mean']:.1f}x faster than decoding the whole pool.",
            width=860,
            height=540,
        )
    )
    return paths


def chart_sweep(exp5: dict[str, Any]) -> list[Path]:
    paths: list[Path] = []
    summary = exp5["summary"]

    def rows_for(family: str) -> list[dict[str, Any]]:
        return [s for s in summary if s["family"] == family]

    # Reed-Solomon sweep
    rs_rows = sorted(rows_for("rs_sweep"), key=lambda s: s["rs_nsym"])
    paths.append(
        sc.line_chart(
            FIGURES / "fig5_rs_sweep.svg",
            "Reed-Solomon parity requirement under 0.8% base substitution noise",
            "rs_nsym (Reed-Solomon parity symbols per frame)",
            "Recovery rate (%)",
            [s["rs_nsym"] for s in rs_rows],
            [("Recovery rate (scheme=none, 12 seeds)", [s["recovery_rate"] * 100 for s in rs_rows])],
            y_suffix="%",
            note="1 KiB payload, chunk_size=96, no XOR/fountain redundancy, direct decoding. Overhead ratio rises from 1.20 (rs=0) to 1.55 (rs=32).",
            width=940,
            height=540,
            value_labels=True,
        )
    )

    # XOR parity-group sweep
    group_rows = sorted(rows_for("parity_group_sweep"), key=lambda s: s["parity_group_size"])
    paths.append(
        sc.line_chart(
            FIGURES / "fig5_xor_group.svg",
            "Smaller XOR parity groups improve whole-strand dropout recovery",
            "parity_group_size (data strands per XOR parity strand)",
            "Recovery rate (%)",
            [s["parity_group_size"] for s in group_rows],
            [("Recovery rate (scheme=xor, 12 seeds)", [s["recovery_rate"] * 100 for s in group_rows])],
            y_suffix="%",
            note="Channel: 12% whole-strand dropout; 1 KiB payload; rs_nsym=8; direct decoding. Overhead ratio: 2.01 (group=2), 1.77 (3), 1.65 (4), 1.53 (6, 8), 1.41 (12).",
            width=940,
            height=540,
            value_labels=True,
        )
    )

    # Fountain redundancy sweep
    f_rows = sorted(rows_for("fountain_sweep"), key=lambda s: s["fountain_redundancy"])
    paths.append(
        sc.line_chart(
            FIGURES / "fig5_fountain.svg",
            "Fountain redundancy buys dropout recovery at higher overhead",
            "fountain_redundancy (extra symbols as a fraction of data strands)",
            "Recovery rate (%)",
            [s["fountain_redundancy"] for s in f_rows],
            [("Recovery rate (scheme=fountain, 12 seeds)", [s["recovery_rate"] * 100 for s in f_rows])],
            y_suffix="%",
            note="Channel: 12% whole-strand dropout; 1 KiB payload; rs_nsym=8; direct decoding. Overhead ratio: 1.65 (0.25), 2.01 (0.5), 2.61 (1.0), 3.93 (2.0), 5.25 (3.0).",
            width=940,
            height=540,
            value_labels=True,
        )
    )
    return paths


def chart_optimizer(exp6: dict[str, Any]) -> list[Path]:
    paths: list[Path] = []
    profiles = exp6["profiles"]
    order = ["mild", "moderate", "dropout_heavy"]
    pretty = {
        "mild": "Mild (0.2% sub / 2% drop)",
        "moderate": "Moderate (0.2% sub / 4% drop)",
        "dropout_heavy": "Dropout-heavy (0.1% sub / 6% drop)",
    }
    strategies = ["no_ecc", "default_xor", "robust_fixed", "optimizer_plan"]
    labels = {
        "no_ecc": "No ECC",
        "default_xor": "Default XOR",
        "robust_fixed": "Robust fixed hybrid",
        "optimizer_plan": "Optimizer plan",
    }
    series = []
    for st in strategies:
        vals = []
        for p in order:
            item = next(s for s in profiles[p]["strategy_summaries"] if s["strategy"] == st)
            vals.append(item["recovery_rate"] * 100)
        series.append((labels[st], vals))
    paths.append(
        sc.grouped_bar_chart(
            FIGURES / "fig6_optimizer_recovery.svg",
            "Held-out recovery: calibrated optimizer plan vs fixed codecs",
            [pretty[p] for p in order],
            series,
            y_label="Held-out recovery (%)",
            y_max=112,
            value_fmt="{:.0f}%",
            note="768 B payload; 3 calibration seeds (9101-9103) and 6 disjoint evaluation seeds (2026-2031) per profile; direct or graph decoding as selected by the plan. Overhead: no ECC 1.20, default 1.44, optimizer 2.23 (mild/moderate) and 1.60 (dropout-heavy), robust fixed 3.55.",
            width=1020,
            height=620,
        )
    )
    return paths


def chart_quality(exp7: dict[str, Any]) -> list[Path]:
    paths: list[Path] = []
    summary = exp7["summary"]
    active = [s for s in summary if s["mask_search_limit"] is not None]
    categories = [str(s["mask_search_limit"]) for s in active]
    yields = [s["encode_yield"] * 100 for s in active]
    times = [s["median_encode_seconds_on_success"] or 0.0 for s in active]
    paths.append(
        sc.grouped_bar_chart(
            FIGURES / "fig7_mask_yield.svg",
            "Mask-search budget: encoding yield on random 1 KiB payloads",
            categories,
            [("Encode yield (%)", yields)],
            y_label="Successful encodes (%)",
            y_max=112,
            value_fmt="{:.0f}%",
            note="5 random payloads per budget. Adaptive masks disabled yields 0/5 and is omitted. All successful encodes satisfy GC 0.35-0.65 and max homopolymer 4 and round-trip cleanly.",
            width=920,
            height=540,
        )
    )
    paths.append(
        sc.grouped_bar_chart(
            FIGURES / "fig7_mask_time.svg",
            "Mask-search cost grows roughly linearly with search limit",
            categories,
            [("Median encode time (s)", times)],
            y_label="Encode time on success (s)",
            value_fmt="{:.2f}s",
            note="Pure-Python wall-clock encode time (archive_bytes) for the successful 1 KiB payloads; the cost is mask trial evaluation, not redundancy.",
            width=920,
            height=540,
        )
    )
    return paths


def build_all(verbose: bool = True) -> list[Path]:
    FIGURES.mkdir(parents=True, exist_ok=True)
    builders = [
        ("exp1_encoding_profile", chart_encoding),
        ("exp2_noise_tolerance", chart_noise),
        ("exp3_reconstruction", chart_reconstruction),
        ("exp4_fetch_latency", chart_fetch),
        ("exp5_redundancy_sweep", chart_sweep),
        ("exp6_codec_optimization", chart_optimizer),
        ("exp7_sequence_quality", chart_quality),
    ]
    paths: list[Path] = []
    for result_name, builder in builders:
        result_file = RESULTS / f"{result_name}.json"
        if not result_file.exists():
            if verbose:
                print(f"  [charts] skipping {result_name}: {result_file} not found")
            continue
        made = builder(_load(result_name))
        paths.extend(made)
        if verbose:
            for p in made:
                print(f"  [charts] wrote {p.relative_to(ROOT)}")
    return paths


if __name__ == "__main__":
    build_all()
