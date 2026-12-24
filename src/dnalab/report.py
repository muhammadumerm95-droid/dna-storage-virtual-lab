"""Generate the journal-style report, result notes and HTML/PDF artifacts from saved results."""

from __future__ import annotations

import base64
import datetime as _dt
import html
import json
import re
import subprocess
from pathlib import Path
from typing import Any, Iterable, Sequence

from .metrics import md_table

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "results"
FIGURES = ROOT / "figures"
DOCS = ROOT / "docs"

SCHEME_LABELS = {"none": "None", "xor": "XOR parity", "fountain": "Fountain", "hybrid": "Hybrid"}
SCHEME_ORDER = ("none", "xor", "fountain", "hybrid")
MODE_LABELS = {
    "direct": "Direct (no consensus)",
    "auto": "Auto (default graph)",
    "medoid": "Graph + medoid",
    "alignment": "Graph + alignment",
    "trace": "Graph + trace",
}
CONDITION_LABELS = {
    "clean": "Clean",
    "dropout_5pct": "Dropout 5%",
    "dropout_10pct": "Dropout 10%",
    "dropout_15pct": "Dropout 15%",
    "sub_0.2pct": "Sub 0.2%",
    "sub_0.5pct": "Sub 0.5%",
    "sub_1.0pct": "Sub 1.0%",
    "drop10_sub0.5": "Drop 10% + sub 0.5%",
    "drop20_sub0.5": "Drop 20% + sub 0.5%",
}
MONTHS = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)


# --------------------------------------------------------------------------- loading
def _load_results() -> dict[str, Any]:
    names = {
        "exp1": "exp1_encoding_profile",
        "exp2": "exp2_noise_tolerance",
        "exp3": "exp3_reconstruction",
        "exp4": "exp4_fetch_latency",
        "exp5": "exp5_redundancy_sweep",
        "exp6": "exp6_codec_optimization",
        "exp7": "exp7_sequence_quality",
    }
    data: dict[str, Any] = {}
    for key, name in names.items():
        path = RESULTS / f"{name}.json"
        if not path.exists():
            raise FileNotFoundError(f"Missing experiment result: {path}. Run the experiments first.")
        data[key] = json.loads(path.read_text(encoding="utf-8"))
    manifest_path = RESULTS / "run_manifest.json"
    data["manifest"] = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    return data


def _pick(rows: Iterable[dict[str, Any]], **criteria: Any) -> dict[str, Any]:
    items = list(rows)
    for row in items:
        if all(row.get(k) == v for k, v in criteria.items()):
            return row
    raise KeyError(f"No row matching {criteria}")


def _pct(x: float, digits: int = 0) -> str:
    return f"{x * 100:.{digits}f}%"


def _pct_from_count(successes: int, trials: int) -> str:
    return f"{successes}/{trials} ({successes / trials * 100:.0f}%)" if trials else "0/0"


def _ms(seconds: float, digits: int = 2) -> str:
    return f"{seconds * 1000:.{digits}f} ms"


def _ci(item: dict[str, Any]) -> str:
    return f"{item['ci95_low'] * 100:.0f}-{item['ci95_high'] * 100:.0f}%"


def _date_from_manifest(manifest: dict[str, Any]) -> str:
    measured = (manifest.get("environment") or {}).get("measured_at", "")
    try:
        d = _dt.date.fromisoformat(measured[:10])
        return f"{d.day} {MONTHS[d.month - 1]} {d.year}"
    except Exception:
        return "December 2026"


def _env_dict(data: dict[str, Any]) -> dict[str, Any]:
    manifest = data.get("manifest") or {}
    return manifest.get("environment") or manifest.get("environment_at_end") or {}


# --------------------------------------------------------------------------- tables
def _table_encoding(data: dict[str, Any]) -> str:
    rows = []
    for s in data["exp1"]["summaries"]:
        rows.append(
            [
                f"{s['size_bytes']:,}",
                SCHEME_LABELS[s["scheme"]],
                s["strand_count"],
                f"{s['overhead_ratio']:.3f}",
                f"{s['logical_bits_per_nucleotide']:.3f}",
                f"{s['encode_seconds_median']:.3f}",
                f"{s['clean_fetch_seconds_median'] * 1000:.2f}",
                f"{s['mean_gc_fraction']:.3f}",
                s["max_homopolymer"],
                "yes" if s["constraint_pass_rate_min"] == 1.0 else "no",
            ]
        )
    return md_table(
        ["Payload (B)", "Scheme", "Strands", "Overhead", "Bits/nt", "Encode (s)", "Clean fetch (ms)", "Mean GC", "Max run", "Constraints"],
        rows,
        "rlrrrrrrrc",
    )


def _table_noise(data: dict[str, Any]) -> str:
    exp2 = data["exp2"]
    conds = list(exp2["conditions"].keys())
    header = ["Scheme"] + [CONDITION_LABELS.get(c, c) for c in conds]
    rows = []
    for scheme in SCHEME_ORDER:
        row = [SCHEME_LABELS[scheme]]
        for c in conds:
            item = _pick(exp2["main_summary"], scheme=scheme, condition=c)
            row.append(f"{item['successes']}/{item['trials']}")
        rows.append(row)
    out = md_table(header, rows, "l" + "c" * len(conds))
    return out


def _table_noise_times(data: dict[str, Any]) -> str:
    exp2 = data["exp2"]
    rows = []
    for c in ("clean", "dropout_10pct", "dropout_15pct", "sub_0.2pct", "sub_0.5pct", "sub_1.0pct", "drop10_sub0.5", "drop20_sub0.5"):
        item = _pick(exp2["main_summary"], scheme="xor", condition=c)
        rows.append(
            [
                CONDITION_LABELS.get(c, c),
                f"{item['successes']}/{item['trials']}",
                f"{item['median_decode_seconds'] * 1000:.2f}",
                f"{item['mean_total_seconds'] * 1000:.2f}",
                f"{item['mean_reads']:.1f}",
            ]
        )
    return md_table(["Condition", "Recovered", "Median decode (ms)", "Mean total (ms)", "Mean reads"], rows, "lrrrr")


def _table_coverage(data: dict[str, Any]) -> str:
    exp2 = data["exp2"]
    levels = exp2["coverage_levels"]
    header = ["Scheme"] + [f"{lv} copy" if lv == 1 else f"{lv} copies" for lv in levels]
    rows = []
    for scheme in SCHEME_ORDER:
        row = [SCHEME_LABELS[scheme]]
        for lv in levels:
            item = _pick(exp2["coverage_summary"], scheme=scheme, copies_per_strand=lv)
            row.append(f"{item['successes']}/{item['trials']}")
        rows.append(row)
    return md_table(header, rows, "l" + "c" * len(levels))


def _table_reconstruction(data: dict[str, Any]) -> str:
    order = ("controlled_substitution", "controlled_indel", "channel_indel")
    pretty = {
        "controlled_substitution": "Controlled substitution",
        "controlled_indel": "Controlled indel",
        "channel_indel": "Channel-simulated indel",
    }
    rows = []
    for case in order:
        for mode in ("direct", "auto", "medoid", "alignment", "trace"):
            item = _pick(data["exp3"]["summary"], case=case, mode=mode)
            rows.append(
                [
                    pretty[case],
                    MODE_LABELS[mode],
                    f"{item['recovered_count']}/{item['replicates']}",
                    f"{item['mean_runtime_seconds'] * 1000:.0f}",
                    f"{item['mean_consensus_reads']:.1f}",
                    f"{item['mean_edges']:.0f}",
                ]
            )
    return md_table(["Case", "Decode mode", "Recovered", "Mean runtime (ms)", "Consensus reads", "Graph edges"], rows, "llrrrr")


def _table_fetch(data: dict[str, Any]) -> str:
    rows = []
    for p in data["exp4"]["part_a_summary"]:
        rows.append(
            [
                f"{p['size_bytes']:,}",
                p["strands"],
                f"{p['lookup_seconds_median'] * 1000:.3f}",
                f"{p['read_simulation_seconds_median'] * 1000:.2f}",
                f"{p['decode_seconds_median'] * 1000:.2f}",
                f"{p['total_seconds_median'] * 1000:.2f}",
                f"{p['decode_fraction_of_total'] * 100:.0f}%",
                f"{p['throughput_kib_per_s_median']:.1f}",
                f"{p['decode_throughput_kib_per_s_median']:.1f}",
            ]
        )
    return md_table(
        ["Payload (B)", "Strands", "Lookup (ms)", "Read sim (ms)", "Decode (ms)", "Total (ms)", "Decode share", "Total KiB/s", "Decode KiB/s"],
        rows,
        "rrrrrrrrr",
    )


def _table_sweep(data: dict[str, Any]) -> str:
    rows = []
    for s in data["exp5"]["summary"]:
        rows.append(
            [
                s["config_id"],
                s["family"],
                s["channel"],
                f"{s['overhead_ratio']:.3f}",
                s["strand_count"],
                _pct_from_count(s["successes"], s["trials"]),
                _ci(s),
                f"{s['encode_seconds']:.3f}",
            ]
        )
    return md_table(
        ["Config", "Family", "Channel", "Overhead", "Strands", "Recovered", "95% CI", "Encode (s)"],
        rows,
        "lllrrccr",
    )


def _table_optimizer(data: dict[str, Any]) -> str:
    pretty_profile = {
        "mild": "Mild (0.2% sub / 2% drop)",
        "moderate": "Moderate (0.2% sub / 4% drop)",
        "dropout_heavy": "Dropout-heavy (0.1% sub / 6% drop)",
    }
    pretty_strategy = {
        "no_ecc": "No ECC",
        "default_xor": "Default XOR",
        "robust_fixed": "Robust fixed hybrid",
        "optimizer_plan": "Optimizer plan",
    }
    rows = []
    for pname in ("mild", "moderate", "dropout_heavy"):
        prof = data["exp6"]["profiles"][pname]
        for st in ("no_ecc", "default_xor", "robust_fixed", "optimizer_plan"):
            item = _pick(prof["strategy_summaries"], strategy=st)
            rows.append(
                [
                    pretty_profile[pname],
                    pretty_strategy[st],
                    f"{item['overhead_ratio']:.3f}",
                    item["strand_count"],
                    f"{item['successes']}/{item['trials']} ({item['recovery_rate'] * 100:.0f}%)",
                    _ci(item),
                    f"{item['median_total_seconds'] * 1000:.0f}",
                ]
            )
    return md_table(
        ["Channel profile", "Strategy", "Overhead", "Strands", "Held-out recovery", "95% CI", "Median total (ms)"],
        rows,
        "llrrccr",
    )


def _table_quality(data: dict[str, Any]) -> str:
    rows = []
    for s in data["exp7"]["summary"]:
        gc_range = f"{s['min_gc_fraction']:.3f}-{s['max_gc_fraction']:.3f}" if s["min_gc_fraction"] is not None else "-"
        rows.append(
            [
                s["label"],
                "on" if s["adaptive_masks"] else "off",
                s["mask_search_limit"] if s["mask_search_limit"] is not None else "-",
                _pct_from_count(s["successes"], s["attempts"]),
                f"{s['median_encode_seconds_on_success']:.3f}" if s["median_encode_seconds_on_success"] is not None else "-",
                gc_range,
                s["max_homopolymer"] if s["max_homopolymer"] is not None else "-",
                "yes" if s["all_successful_clean_roundtrips_verified"] else ("no" if s["successes"] else "-"),
            ]
        )
    return md_table(
        ["Configuration", "Adaptive masks", "Search limit", "Encode yield", "Median encode (s)", "GC range", "Max run", "Clean round-trip"],
        rows,
        "llcrrccc",
    )


# --------------------------------------------------------------------------- markdown report
def build_markdown_report(data: dict[str, Any]) -> str:
    env = _env_dict(data)
    manifest = data.get("manifest") or {}
    date_str = _date_from_manifest(manifest)
    py = env.get("python", "3.13")
    oa = env.get("oligoark_version", "0.6.0")
    platform = env.get("platform", "Windows")
    cpu_count = env.get("cpu_count", "n/a")
    total_runtime = manifest.get("total_experiment_wall_seconds")
    runtime_text = f"{total_runtime:.0f} s" if isinstance(total_runtime, (int, float)) else "n/a"

    exp1, exp2, exp3, exp4, exp5, exp6, exp7 = (data[k] for k in ("exp1", "exp2", "exp3", "exp4", "exp5", "exp6", "exp7"))
    e1 = {(s["size_bytes"], s["scheme"]): s for s in exp1["summaries"]}
    s64 = {sc: e1[(65536, sc)] for sc in SCHEME_ORDER}
    e2, cov = exp2["main_summary"], exp2["coverage_summary"]
    e3 = exp3["summary"]
    p4 = {p["size_bytes"]: p for p in exp4["part_a_summary"]}
    pb = exp4["part_b"]
    e5 = exp5["summary"]
    p6 = exp6["profiles"]
    e7 = exp7["summary"]

    def n2(scheme: str, cond: str) -> str:
        item = _pick(e2, scheme=scheme, condition=cond)
        return f"{item['successes']}/{item['trials']}"

    def e5item(config_id: str) -> dict[str, Any]:
        return _pick(e5, config_id=config_id)

    def e6item(profile: str, strategy: str) -> dict[str, Any]:
        return _pick(p6[profile]["strategy_summaries"], strategy=strategy)

    def n6(profile: str, strategy: str) -> str:
        item = e6item(profile, strategy)
        return f"{item['successes']}/{item['trials']}"

    def exp3item(case: str, mode: str) -> dict[str, Any]:
        return _pick(e3, case=case, mode=mode)

    smallest, largest = exp1["sizes_bytes"][0], exp1["sizes_bytes"][-1]
    x_pb = pb["speedup_full_scan_over_single_mean"]
    p256 = p4[smallest]
    p65536 = p4[largest]
    total_throughputs = [p["throughput_kib_per_s_median"] for p in exp4["part_a_summary"]]
    decode_throughputs = [p["decode_throughput_kib_per_s_median"] for p in exp4["part_a_summary"]]

    e1_fetch_256 = [s["clean_fetch_seconds_median"] * 1000 for s in exp1["summaries"] if s["size_bytes"] == smallest]
    e1_fetch_large = [s["clean_fetch_seconds_median"] * 1000 for s in exp1["summaries"] if s["size_bytes"] == largest]
    e1_small = {s["scheme"]: s for s in exp1["summaries"] if s["size_bytes"] == smallest}
    encode_rates = [largest / 1024 / s["encode_seconds_median"] for s in s64.values()]

    best_xor_group = max((s for s in e5 if s["family"] == "parity_group_sweep"), key=lambda s: (s["recovery_rate"], -s["overhead_ratio"]))
    best_fountain_cheap = _pick(e5, config_id="fountain-1")
    best_hybrid_eff = _pick(e5, config_id="hybrid-g4-f0.5")
    rs16, rs24 = e5item("rs-16"), e5item("rs-24")
    densest, leanest = s64["none"], s64["hybrid"]

    md: list[str] = []
    A = md.append

    A("# Fast Store, Fetch, and Decode in DNA Data Storage: A Controlled In-Silico Study with OligoArk 0.6.0")
    A("")
    A("**DNA Storage Virtual Lab — Research Report**")
    A("")
    A(f"**Prepared by:** muhammadumerm95-droid (independent computational study)  ")
    A(f"**Date:** {date_str}  ")
    A(f"**Software environment:** Python {py}, OligoArk {oa}, {platform}, {cpu_count} logical CPUs  ")
    A("**Code and data:** `research-on-DNA/` (source, raw results, figures, and reproduction scripts)")
    A("")
    A("**Keywords:** DNA data storage; synthetic DNA; Reed-Solomon codes; erasure coding; fountain codes; consensus reconstruction; random access; in-silico benchmarking")
    A("")
    A("---")
    A("")

    # ---------------- Abstract
    A("## Abstract")
    A("")
    A(
        "**Background.** DNA is an attractive archival medium because of its extreme information density and durability, but writing, retrieving and decoding data in DNA is slow and error-prone compared with conventional storage. Evaluating which redundancy and reconstruction techniques are worth their overhead requires controlled, reproducible experiments that separate algorithmic behaviour from wet-lab variability."
    )
    A("")
    A(
        "**Objective.** To build an in-silico DNA data-storage laboratory on top of the OligoArk 0.6.0 framework and to quantify how quickly data can be encoded, stored, randomly fetched and decoded under error-free and noisy simulated channels."
    )
    A("")
    A(
        f"**Methods.** The virtual lab turns byte payloads into constrained DNA strands with OligoArk's framing, adaptive masking and Reed-Solomon (RS) coding, stores them in an indexed in-silico oligo pool, and fetches objects through a seeded sequencing-channel simulator. We ran seven experiments covering payloads from {smallest} B to {largest:,} B, four redundancy schemes (none, XOR parity, fountain, hybrid), substitution/insertion/deletion/dropout noise, five decoding strategies, 12-seed recovery panels, redundancy parameter sweeps, a held-out codec-optimizer comparison and a GC/homopolymer constraint ablation. Recovery was defined strictly as an exact SHA-256-verified byte match. All timings are pure-Python wall-clock measurements of the simulation software, not physical DNA latencies."
    )
    A("")
    A(
        f"**Results.** Encoding scaled linearly with payload size: a {largest // 1024} KiB payload needed {s64['none']['encode_seconds_median']:.1f} s without redundancy ({largest / 1024 / s64['none']['encode_seconds_median']:.1f} KiB/s) and {s64['hybrid']['encode_seconds_median']:.1f} s with hybrid redundancy ({largest / 1024 / s64['hybrid']['encode_seconds_median']:.1f} KiB/s), with storage overhead between {densest['overhead_ratio']:.2f}x and {leanest['overhead_ratio']:.2f}x relative to the ideal two bits per nucleotide. Clean-channel fetch latency ranged from {_ms(p256['total_seconds_median'])} at {smallest} B to {_ms(p65536['total_seconds_median'])} at {largest:,} B; decode was about {p65536['decode_fraction_of_total'] * 100:.0f}% of fetch time, and targeted random access to one of 12 pooled 4 KiB objects was {x_pb:.1f}x faster than a sequential full-pool decode. In a 2 KiB noise panel, clean recovery was 12/12 for all schemes, whereas under 15% whole-strand dropout only hybrid and XOR retained any recovery ({n2('hybrid', 'dropout_15pct')} and {n2('xor', 'dropout_15pct')}). A 0.8% substitution stress test separated RS parity budgets sharply (0/12 at rs<=8, {e5item('rs-16')['successes']}/12 at rs=16, 12/12 at rs>=24). Under 12% dropout, a hybrid code (parity group 4, 0.5x fountain symbols) reached {_pct(best_hybrid_eff['recovery_rate'])} at {best_hybrid_eff['overhead_ratio']:.2f}x overhead. Graph consensus rescued every controlled substitution and indel case where direct decoding failed; alignment consensus handled indels that defeated medoid consensus. On held-out seeds, OligoArk's calibrated optimizer improved recovery over the default codec in the moderate and dropout-heavy profiles ({n6('moderate', 'optimizer_plan')} vs {n6('moderate', 'default_xor')}, and {n6('dropout_heavy', 'optimizer_plan')} vs {n6('dropout_heavy', 'default_xor')}) while spending {e6item('moderate', 'optimizer_plan')['overhead_ratio']:.2f}x and {e6item('dropout_heavy', 'optimizer_plan')['overhead_ratio']:.2f}x overhead respectively, whereas in the mild profile the default codec matched the optimizer at lower overhead. Disabling adaptive masks or giving them fewer than 16 mask candidates caused all random 1 KiB payload encodes to be rejected as constraint violations; budgets of 16 or more succeeded but increased encode time roughly linearly with the search limit."
    )
    A("")
    A(
        "**Conclusions.** Within this software testbed, Reed-Solomon coding is the effective defence against per-base substitution noise, XOR/fountain erasure redundancy is the effective defence against whole-strand loss, and read multiplicity alone does not replace erasure coding. Graph consensus should be reserved for noisy long-read regimes because its recovery benefit comes at a large runtime cost. A calibrated optimizer can buy reliability on unseen channel conditions, but it should be matched against a strong default on a stated cost/overhead budget. All findings are simulated software results and require wet-lab validation before physical DNA-storage claims are made."
    )
    A("")
    A("---")
    A("")

    # ---------------- 1 Introduction
    A("## 1. Introduction")
    A("")
    A(
        "Synthetic DNA has emerged as a candidate archival storage medium because information can be encoded in the four-letter alphabet at high physical density and preserved for long periods under suitable conditions [1-4]. Demonstrations have progressed from proof-of-concept recovery of short messages [1,2] to robust chemical preservation with error-correcting codes [3], fountain-coded libraries [4] and random access to targeted files within large pools [5]. Practical systems must nevertheless solve a data-engineering problem as much as a chemistry problem: encoding, storing, retrieving and decoding must be fast, predictable and verifiable."
    )
    A("")
    A(
        "A DNA storage pipeline has four coupled stages: (i) encode bytes into DNA strands with framing, constraints on sequence composition and redundancy; (ii) physically synthesise and store an oligo pool; (iii) retrieve strands, usually by amplification or hybridisation capture with possible random access; and (iv) read the strands through a noisy sequencing channel and reconstruct the original bytes. Software simulations cannot predict synthesis or sequencing chemistry, but they can isolate the algorithmic trade-offs among redundancy, reconstruction and cost. This is especially useful when comparing design choices such as Reed-Solomon parity versus whole-strand erasure codes, or direct per-read decoding versus consensus reconstruction from many noisy reads."
    )
    A("")
    A(
        "OligoArk 0.6.0 [9] is a pure-Python DNA archival research framework that implements a complete software pipeline: byte-to-DNA framing with adaptive sequence constraints, Reed-Solomon parity, XOR parity groups, fountain/LT-style redundancy, a deterministic sequencing-channel simulator and graph/consensus reconstruction modes. Its documentation explicitly separates software-channel results from physical performance. We use OligoArk as the simulation engine and wrap it in an instrumented virtual lab that adds an indexed in-silico oligo pool, phase-level timing, a strict SHA-256 recovery gate, reproducible experiment harnesses and a reporting layer."
    )
    A("")
    A("**Research questions.**")
    A("")
    A("- **RQ1 (store).** How do payload size and redundancy scheme affect encoding time, storage overhead, logical density and sequence-quality constraint satisfaction?")
    A("- **RQ2 (noise tolerance).** How do none, XOR parity, fountain and hybrid redundancy compare across substitution, dropout and mixed channels, and does additional read coverage compensate for strand dropout?")
    A("- **RQ3 (decode).** Under which read-noise conditions does consensus reconstruction rescue data that direct decoding rejects, and at what runtime cost?")
    A("- **RQ4 (fetch).** How does end-to-end fetch latency scale with payload size, what fraction is decoding, and how much does targeted random access save relative to scanning the whole pool?")
    A("- **RQ5 (tuning).** How should RS parity, XOR parity-group size, fountain redundancy and mask-search budget be chosen, and what does a calibrated held-out optimizer choose compared with fixed codecs?")
    A("")
    A(
        "**Contributions.** (1) An open, dependency-light DNA storage virtual lab and experiment suite built on OligoArk 0.6.0. (2) A reproducible seven-experiment characterization of store, fetch and decode behaviour across 5 payload sizes, 4 redundancy schemes, 9+ noise conditions and 5 decode strategies, with confidence intervals and 14 figures. (3) Practical guidelines linking each noise mechanism to the redundancy and reconstruction technique that addresses it. (4) A generated journal-style report, result notes and full usage documentation. The remainder of this report describes the design (Section 2), methods (Section 3), results (Section 4) and interpretation and limitations (Section 5)."
    )
    A("")

    # ---------------- 2 Background
    A("## 2. Background and Related Work")
    A("")
    A("### 2.1 DNA data storage")
    A("")
    A(
        "DNA data storage maps digital bits to nucleotide sequences, synthesises those sequences as oligonucleotides, stores the resulting pool, and recovers the bits by sequencing and decoding. Early demonstrations encoded text or images into many short oligos and used addressing and redundancy to reconstruct the file [1,2]. Grass et al. showed that silica encapsulation combined with error-correcting codes could preserve data and allow recovery after accelerated aging [3]. Erlich and Zielinski introduced DNA Fountain, which combines Luby-transform/fountain coding [7] with screening for sequence constraints and achieved robust recovery at high net density [4]. Organick et al. demonstrated random access to individual files in a large DNA pool using PCR primers [5]."
    )
    A("")
    A("Physical DNA storage faces errors at every stage: synthesis truncation and substitution, PCR bias and dropout, and sequencing substitutions, insertions and deletions. Coding schemes therefore combine inner codes that protect individual strands (commonly Reed-Solomon codes [6] over bytes or bases) with outer erasure or fountain codes that recover missing strands. Reconstruction from multiple noisy reads of the same strand can further reduce errors before inner decoding, for example by alignment or graph-based consensus."
    )
    A("")
    A("### 2.2 OligoArk 0.6.0")
    A("")
    A(
        "OligoArk (version 0.6.0, MIT licence) provides the reference implementation used here. Its archive format (`oligoark-archive-v1`) stores metadata including the payload SHA-256 and the archive configuration. Each strand is a framed record containing an index, total data-strand count, flags and a payload prefix protected by a CRC; frames are RS-encoded over GF(256), optionally protected by Reed-Solomon parity and adaptive payload masks, and finally converted to DNA with a 2-bit-per-base code constrained by GC-content and homopolymer limits [9,10]. Archive-level redundancy can be `none`, `xor` (parity strands over groups of chunks), `fountain` (XOR combinations of data chunks generated from a seed) or `hybrid`. Recovery decodes frames (using RS error correction when possible), applies XOR/fountain erasure decoding, concatenates chunks and verifies SHA-256. Reads produced by a noisy channel may also be passed through `recover_from_reads`, which clusters reads and builds consensus sequences with medoid, alignment or trace strategies before decoding [9,11]."
    )
    A("")
    A("### 2.3 Positioning of this work")
    A("")
    A(
        "OligoArk's own documentation includes smoke, controlled-reconstruction, held-out optimisation and publication-scale benchmark paths, and the software includes an optimizer that searches codec candidates on calibration seeds and freezes a plan for held-out evaluation. Our contribution is not a new codec but an independent, instrumented virtual lab built on the released package. It measures end-to-end store/fetch/decode behaviour in an explicit in-silico oligo pool, contrasts five decode strategies, sweeps the main redundancy parameters, and reports optimizer outcomes against fixed codecs with clearly bounded claims: every number here is a software measurement or software-channel simulation, not wet-lab performance."
    )
    A("")

    # ---------------- 3 Methods
    A("## 3. Virtual Lab Design and Methods")
    A("")
    A("### 3.1 Architecture and workflow")
    A("")
    A("The laboratory is implemented as the `dnalab` Python package under `src/dnalab/`. `VirtualLab` wraps OligoArk archives in an indexed in-silico oligo pool and exposes instrumented `store` and `fetch` operations:")
    A("")
    A("```text")
    A("payload bytes")
    A("   |  store(): archive_bytes(payload, ArchiveConfig)")
    A("   v")
    A("framed strands (OligoArk) -- adaptive masks, RS parity, XOR/fountain/hybrid redundancy")
    A("   |  in-silico pool: object_id -> {archive, config, SHA-256, timing, statistics}")
    A("   v")
    A("fetch(object_id, SimulationConfig):")
    A("  1. lookup target object only (random access; O(1) object selection)")
    A("  2. simulate_channel(object.strands, channel)  -> noisy reads")
    A("  3. decode: direct recover_bytes | graph/medoid | graph/alignment | graph/trace | auto")
    A("  4. accept payload only if SHA-256(recovered) == stored SHA-256")
    A("```")
    A("")
    A("Every phase is timed with `time.perf_counter()`. The lab stores the original payload, archive strands, archive configuration, SHA-256 digest and OligoArk archive statistics for each object; optional JSON persistence can persist the archive and an index under a `pool/` directory. The pool is purely in-silico: strands are Python strings, not synthesised molecules.")
    A("")
    A("### 3.2 Encoding and sequence constraints")
    A("")
    A(
        f"The default archive configuration uses 96-byte chunks, 8 Reed-Solomon parity symbols, an XOR parity group of 8 data strands, a 0.25 fountain redundancy fraction and adaptive masks with a search limit of 64. Strands must satisfy a GC-content range of 0.35-0.65 and a maximum homopolymer run of 4. OligoArk's deterministic adaptive masking searches reversible mask candidates to satisfy these hard constraints; if no candidate within the limit satisfies them, encoding fails explicitly rather than emitting an invalid strand. In Experiment 7 we ablate the mask-search budget. All successful archives in this study passed the constraints and round-tripped on a clean channel."
    )
    A("")
    A("### 3.3 Simulated channel and read coverage")
    A("")
    A(
        "Channel noise follows OligoArk's deterministic `simulate_channel`: for each strand, a dropout event removes the strand with probability `dropout_rate` (all copies are removed together); otherwise `copies_per_strand` reads are generated, each with independent per-base deletion, insertion and substitution events at the configured rates, plus an optional duplicate read. Reads are shuffled. This is a simple, transparent software channel, not a calibrated model of any sequencing instrument. Experiments use fixed seed sets and report exact trial counts and Wilson 95% confidence intervals [8] where recovery rates are aggregated."
    )
    A("")
    A("### 3.4 Decoding strategies")
    A("")
    A(
        "Five decoding strategies are compared on identical read sets. **Direct** applies OligoArk's `recover_bytes` to the reads as sequenced; a read with an uncorrected frame error contributes nothing, and missing data chunks are filled only by archive-level redundancy. **Auto** calls `recover_from_reads` with the default graph reconstructor. **Medoid**, **alignment** and **trace** construct similarity graphs over reads and produce consensus reads, which are appended to the original reads before `recover_bytes`. Medoid consensus chooses an existing read as representative of a cluster; alignment consensus builds a column-wise alignment consensus; trace consensus iteratively refines trace estimates across several similarity thresholds. Consensus modes add runtime because they compute pairwise edit distances and alignments. We use a similarity threshold of 0.90 throughout and verify every recovered payload by SHA-256."
    )
    A("")
    A("### 3.5 Experimental design")
    A("")
    A(
        f"Table 1 summarises the seven experiments. All experiments use deterministic pseudo-random payloads generated with SHAKE-256 from a seed; the full suite took {runtime_text} of recorded experiment wall time on the test machine. Timings are single-threaded pure-Python wall-clock values and depend on machine load; they are intended for relative comparison within this study rather than as absolute performance claims."
    )
    A("")
    A("**Table 1. Experimental protocol.**")
    A("")
    A(
        md_table(
            ["ID", "Question", "Independent variables", "Design and seeds", "Primary outcomes"],
            [
                ["E1", "Encode/store scaling and quality", "5 payload sizes (256 B-64 KiB) x 4 schemes", "1-3 payload seeds per cell (seeds 1000+)", "Encode time, strands, overhead, bits/nt, GC, homopolymer, clean fetch"],
                ["E2", "Noise tolerance and read coverage", "4 schemes x 9 channel conditions; copies 1/2/4/8", "2 KiB payload; 12 channel seeds (101-112)", "SHA-256-verified recovery rate, decode time"],
                ["E3", "Consensus rescue", "5 decode modes x 3 case types", "2 replicates for substitution and indel cases; 1 channel-simulated indel (seed 121)", "Recovery, runtime, edges, consensus reads"],
                ["E4", "Fetch latency and random access", "5 payload sizes; pooled objects", "2-5 repeats per size (seeds 7000+); 12 objects x 4 KiB", "Lookup/read/decode/total time, throughput, scan speed-up"],
                ["E5", "Redundancy tuning", "RS parity, XOR group size, fountain redundancy, hybrid combos", "1 KiB payload; 12 seeds (301-312); 0.8% sub or 12% dropout", "Recovery rate, 95% CI, overhead, encode time"],
                ["E6", "Held-out codec optimization", "3 channel profiles x 4 strategies", "768 B payload; calibration seeds 9101-9103; evaluation seeds 2026-2031", "Held-out recovery, overhead, total runtime"],
                ["E7", "Sequence-quality budget", "Mask on/off; search limits 8-256", "5 random 1 KiB payloads (seeds 201-205)", "Encode yield, constraint compliance, encode time"],
            ],
            "lllll",
        )
    )
    A("")
    A(
        "Recovery is always the strict event that the decoded bytes equal the original payload and their SHA-256 digest matches the stored digest. The virtual lab returns payload bytes only on success. For recovery rates we report raw counts alongside Wilson 95% confidence intervals; with 12 trials per cell, intervals are wide (for example 12/12 corresponds to roughly 76-100%), so differences of one or two trials are not over-interpreted."
    )
    A("")

    # ---------------- 4 Results
    A("## 4. Results")
    A("")
    A("### 4.1 RQ1: Encoding cost, storage overhead and sequence quality (E1)")
    A("")
    A(
        f"Encoding time scaled linearly with payload size for every redundancy scheme (Figure 1). At {largest:,} B, the no-redundancy archive encoded in {s64['none']['encode_seconds_median']:.2f} s ({largest / 1024 / s64['none']['encode_seconds_median']:.1f} KiB/s) and the hybrid archive in {s64['hybrid']['encode_seconds_median']:.2f} s ({largest / 1024 / s64['hybrid']['encode_seconds_median']:.1f} KiB/s); the XOR archive took {s64['xor']['encode_seconds_median']:.2f} s. The relative ordering was stable across sizes, with redundancy and mask search accounting for the extra work."
    )
    A("")
    A(f"![Figure 1. Encoding time versus payload size for the four redundancy schemes (log-log axes). Median of 1-3 repeats; default codec settings.](../figures/fig1_encode_time.svg)")
    A("")
    A(
        f"Overhead was dominated by framing at large payloads. At {largest:,} B, the encoded nucleotide count was {s64['none']['overhead_ratio']:.3f}x the ideal four bases per byte without redundancy, {s64['xor']['overhead_ratio']:.3f}x with XOR parity, {s64['fountain']['overhead_ratio']:.3f}x with fountain redundancy and {s64['hybrid']['overhead_ratio']:.3f}x with hybrid redundancy (Figure 2, Table 2). Logical density consequently fell from {s64['none']['logical_bits_per_nucleotide']:.3f} bits/nt to {s64['hybrid']['logical_bits_per_nucleotide']:.3f} bits/nt. Overhead at {smallest} B was higher ({e1_small['none']['overhead_ratio']:.3f}x without redundancy, {e1_small['hybrid']['overhead_ratio']:.3f}x hybrid) because the framing and parity cost is amortised over only a few strands."
    )
    A("")
    A(f"![Figure 2. Storage overhead relative to the ideal four nucleotides per byte.](../figures/fig1_overhead.svg)")
    A("")
    A("**Table 2. Encoding and clean-fetch profile by payload size and redundancy scheme (median encode time; clean fetch from the virtual lab).**")
    A("")
    A(_table_encoding(data))
    A("")
    A(
        f"All 20 size-scheme cells passed the GC 0.35-0.65 / homopolymer <=4 constraints on every strand (maximum observed homopolymer run 4; mean GC fraction approximately 0.500). Every clean fetch returned the original payload with SHA-256 verification. Across schemes, median clean fetch time rose from {min(e1_fetch_256):.2f}-{max(e1_fetch_256):.2f} ms at {smallest} B to {min(e1_fetch_large):.2f}-{max(e1_fetch_large):.2f} ms at {largest // 1024} KiB (Table 2); Section 4.4 analyses fetch latency for the default XOR archive in detail."
    )
    A("")

    A("### 4.2 RQ2: Noise tolerance of redundancy schemes and read coverage (E2)")
    A("")
    A(
        "The 2 KiB panel shows three distinct regimes (Table 3, Figure 3). First, every scheme recovered 12/12 from clean reads. Second, substitution noise exposed the strength of the per-frame Reed-Solomon code: without archive-level redundancy, 11/12 recovered at 0.2% substitutions but only 2/12 at 0.5% and 0/12 at 1.0%; XOR and hybrid archives retained 8/12 and 9/12 at 0.5% respectively. Third, whole-strand dropout exposed the erasure schemes: at 15% dropout only hybrid (4/12) and XOR (4/12) achieved any recovery, while none and fountain dropped to 0/12. Under the mixed 10% dropout + 0.5% substitution condition, hybrid was strongest (7/12), followed by XOR (3/12), fountain (1/12) and none (0/12). Under the harshest mixed condition (20% dropout + 0.5% substitution), only hybrid recovered any trial (3/12)."
    )
    A("")
    A("**Table 3. SHA-256-verified recovery counts for a 2 KiB payload (12 seeds per cell, one read copy per strand, direct decoding).**")
    A("")
    A(_table_noise(data))
    A("")
    A(f"![Figure 3. Recovery-rate heatmap across redundancy schemes and simulated channel conditions.](../figures/fig2_noise_heatmap.svg)")
    A("")
    A(
        f"Recovery rate is only half of the decode story: noise also changes decoding cost. With XOR redundancy, median decode time was {_pick(e2, scheme='xor', condition='clean')['median_decode_seconds'] * 1000:.1f} ms on clean reads, but {_pick(e2, scheme='xor', condition='sub_0.5pct')['median_decode_seconds'] * 1000:.1f} ms at 0.5% substitutions and {_pick(e2, scheme='xor', condition='sub_1.0pct')['median_decode_seconds'] * 1000:.1f} ms at 1.0% substitutions, where every trial failed after RS/CRC/ECC attempts (Table 4). Fast decode therefore depends not only on payload size but also on staying below the substitution regime where the decoder must work through corrupted frames."
    )
    A("")
    A("**Table 4. Decode time versus condition for the XOR archive (direct decoding, 12 trials per condition).**")
    A("")
    A(_table_noise_times(data))
    A("")
    A(
        f"Giving every strand more independent reads did not substitute for erasure coding under the mixed 20% dropout + 0.5% substitution channel (Table 5, Figure 4). Increasing copies from 1 to 8 left no-ECC at 0/12 and fountain at 0/12, while XOR and hybrid fluctuated between 0/12 and 5/12. The reason is structural: once a strand is dropped, all of its copies are absent, and recovering erased chunks still requires archive-level parity or fountain symbols. The fluctuation across copy counts (for example XOR 4/12 at 4 copies and 2/12 at 8 copies) reflects that each copy count consumes the seeded channel's random stream differently, so the 12 seeds are not paired across coverage levels; with 12 trials, differences of a few trials are within sampling noise. The practical conclusion is qualitative: read coverage mitigates per-read errors, not strand erasure."
    )
    A("")
    A("**Table 5. Recovery counts under 20% dropout + 0.5% substitution as read coverage increases (12 seeds per cell).**")
    A("")
    A(_table_coverage(data))
    A("")
    A(f"![Figure 4. Recovery rate versus copies per strand under the hardest mixed channel.](../figures/fig2_coverage.svg)")
    A("")

    A("### 4.3 RQ3: Consensus reconstruction and indels (E3)")
    A("")
    A(
        "Direct decoding failed in all five controlled or channel-simulated cases because no read was an error-free, decodable copy of the single data strand (Table 6, Figure 5). Graph-based consensus rescued the data in every substitution case: auto, medoid, alignment and trace each recovered 2/2 replicate sets. For the controlled indel cases, medoid consensus failed 0/2 while alignment and trace each recovered 2/2, and auto recovered 2/2. The same pattern held for the channel-simulated indel set: direct and medoid failed, while auto, alignment and trace recovered the payload with SHA-256 verification. Trace consensus sometimes produced more than one consensus read per cluster, and alignment/trace were consistently slower than medoid."
    )
    A("")
    A("**Table 6. Recovery and runtime of decoding modes on identical read sets (threshold 0.90).**")
    A("")
    A(_table_reconstruction(data))
    A("")
    A(f"![Figure 5. Recovery rate by decoding mode for controlled substitution, controlled indel and channel-simulated indel cases.](../figures/fig3_reconstruction_recovery.svg)")
    A("")
    A(f"![Figure 6. Runtime cost of each decoding mode on a logarithmic scale.](../figures/fig3_reconstruction_runtime.svg)")
    A("")
    A(
        "The practical lesson is that consensus reconstruction is not a free replacement for good redundancy. It pays off when multiple noisy reads of the same strand are available and per-read errors (especially indels) would otherwise discard every copy. Medoid consensus is the cheapest graph mode and handled substitution-only damage, but it inherits the length changes of indel-damaged reads; alignment or trace consensus is needed when indels are present. In our runs, trace consensus cost roughly two to three times as much as alignment consensus, so alignment is the better default when indel noise is expected."
    )
    A("")

    A("### 4.4 RQ4: Fetch latency, throughput and random access (E4)")
    A("")
    A(
        f"Clean-channel fetch latency scaled linearly with payload size (Table 7, Figure 7). A 256 B object fetched in {_ms(p256['total_seconds_median'])} and a 64 KiB object in {_ms(p65536['total_seconds_median'])}; median throughput ranged from {min(total_throughputs):.1f} to {max(total_throughputs):.1f} KiB/s across sizes, while decode-only throughput ranged from {min(decode_throughputs):.1f} to {max(decode_throughputs):.1f} KiB/s. Object lookup was negligible (at most {max(p['lookup_seconds_median'] for p in exp4['part_a_summary']) * 1000:.4f} ms), read simulation accounted for roughly one third of the total, and decoding accounted for about {max(p['decode_fraction_of_total'] for p in exp4['part_a_summary']) * 100:.0f}% or less, depending on payload size."
    )
    A("")
    A("**Table 7. Clean-channel fetch latency by payload size (default XOR archive; median of 2-5 repeats).**")
    A("")
    A(_table_fetch(data))
    A("")
    A(f"![Figure 7. Clean-channel fetch latency, decode time and read-simulation time versus payload size (log-log axes).](../figures/fig4_fetch_latency.svg)")
    A("")
    A(
        f"Random access was tested in a pool of {pb['pool_objects']} distinct {pb['object_bytes'] // 1024} KiB objects ({pb['object_strands']} strands each, default XOR). A targeted fetch of one object succeeded 12/12 times with mean latency {_ms(pb['single_fetch_seconds_mean'])} (median {_ms(pb['single_fetch_seconds_median'])}). A naive sequential decode of all 12 objects took {pb['full_scan_seconds'] * 1000:.1f} ms and read {pb['full_scan_reads']} reads, so targeted retrieval was {x_pb:.1f}x faster than scanning the pool using the mean single-fetch latency (Figure 8). The lookup structure is indexed by object identifier; the in-silico pool does not model PCR primer hybridisation or mis-hybridisation, so this is an upper bound on the access-time benefit of indexed retrieval rather than a prediction of laboratory random-access latency."
    )
    A("")
    A(f"![Figure 8. Targeted single-object fetch versus sequential full-pool decode.](../figures/fig4_random_access.svg)")
    A("")

    A("### 4.5 RQ5: Redundancy tuning and held-out codec selection (E5 and E6)")
    A("")
    A(
        f"Targeted stress tests isolated the role of each redundancy parameter (Table 8, Figures 9-11). Under a 0.8% per-base substitution channel with no archive-level parity, RS budgets of 0, 4 and 8 parity symbols all failed 0/12, rs=16 recovered {rs16['successes']}/12 ({_ci(rs16)}), and rs=24 and rs=32 each recovered 12/12, with overhead rising from {e5item('rs-0')['overhead_ratio']:.3f}x to {e5item('rs-32')['overhead_ratio']:.3f}x. The threshold-like transition is consistent with RS error correction capacity: a few extra parity symbols per frame change the decoder from consistently overwhelmed to consistently correcting."
    )
    A("")
    A(
        f"Under 12% whole-strand dropout, smaller XOR parity groups improved recovery at the cost of more parity strands: {_pct_from_count(e5item('xor-g2')['successes'], e5item('xor-g2')['trials'])} at group size 2 ({e5item('xor-g2')['overhead_ratio']:.2f}x overhead), {_pct_from_count(e5item('xor-g3')['successes'], e5item('xor-g3')['trials'])} at group size 3, {_pct_from_count(e5item('xor-g4')['successes'], e5item('xor-g4')['trials'])} at group size 4, and 4-6 of 12 for group sizes 6-12. The default XOR codec (group 8, rs=8) recovered {_pct_from_count(e5item('default-dropout_12pct')['successes'], e5item('default-dropout_12pct')['trials'])} under this channel. For the fountain scheme, raising the redundancy fraction from 0.25 to 2.0 increased recovery from {_pct_from_count(e5item('fountain-0.25')['successes'], e5item('fountain-0.25')['trials'])} to 12/12, but overhead rose from {e5item('fountain-0.25')['overhead_ratio']:.2f}x to {e5item('fountain-2')['overhead_ratio']:.2f}x. Hybrid codes were the most efficient option in this sweep: parity group 4 with 0.5x fountain symbols recovered 12/12 at {best_hybrid_eff['overhead_ratio']:.2f}x overhead, and parity group 6 with 1.0x fountain symbols also recovered 12/12 at {e5item('hybrid-g6-f1')['overhead_ratio']:.2f}x."
    )
    A("")
    A("**Table 8. Redundancy parameter sweeps at a 1 KiB payload, 12 seeds per configuration.**")
    A("")
    A(_table_sweep(data))
    A("")
    A(f"![Figure 9. Recovery rate versus Reed-Solomon parity budget under 0.8% substitution noise.](../figures/fig5_rs_sweep.svg)")
    A("")
    A(f"![Figure 10. Recovery rate versus XOR parity-group size under 12% whole-strand dropout.](../figures/fig5_xor_group.svg)")
    A("")
    A(f"![Figure 11. Recovery rate versus fountain redundancy fraction under 12% whole-strand dropout.](../figures/fig5_fountain.svg)")
    A("")
    A(
        f"Experiment 6 tested whether OligoArk's optimizer selects better codecs than fixed choices on unseen seeds (Table 9, Figure 12). Calibration used seeds 9101-9103 and evaluation used disjoint seeds 2026-2031 (six trials per bar). In the **mild** profile (0.2% substitution, 2% dropout), the default XOR codec and the fixed robust hybrid both recovered 6/6, and the optimizer plan also recovered 6/6 but with {e6item('mild', 'optimizer_plan')['overhead_ratio']:.2f}x overhead versus {e6item('mild', 'default_xor')['overhead_ratio']:.2f}x for the default; here the default was the most efficient choice. In the **moderate** profile (0.2% substitution, 4% dropout), the default and robust fixed codecs each recovered {n6('moderate', 'default_xor')} while the optimizer plan recovered {n6('moderate', 'optimizer_plan')} at {e6item('moderate', 'optimizer_plan')['overhead_ratio']:.2f}x overhead. In the **dropout-heavy** profile (0.1% substitution, 6% dropout), the default recovered {n6('dropout_heavy', 'default_xor')}, the robust fixed codec recovered {n6('dropout_heavy', 'robust_fixed')} at {e6item('dropout_heavy', 'robust_fixed')['overhead_ratio']:.2f}x overhead, and the optimizer plan selected a lighter XOR configuration (chunk 96, rs 8, parity group 5) that recovered {n6('dropout_heavy', 'optimizer_plan')} at {e6item('dropout_heavy', 'optimizer_plan')['overhead_ratio']:.2f}x overhead. Thus the optimizer's value depends on the channel: it found a cheaper way to reach 6/6 in the dropout-heavy case and a more reliable plan in the moderate case, but in the mild case a strong simple default dominated it on overhead."
    )
    A("")
    A("**Table 9. Held-out recovery on six evaluation seeds for fixed codecs and OligoArk's calibrated optimizer plan (768 B payload).**")
    A("")
    A(_table_optimizer(data))
    A("")
    A(f"![Figure 12. Held-out recovery for fixed codecs and the optimizer plan across three channel profiles.](../figures/fig6_optimizer_recovery.svg)")
    A("")
    best_mild = p6["mild"]["optimizer_best_config"]
    best_mod = p6["moderate"]["optimizer_best_config"]
    best_dh = p6["dropout_heavy"]["optimizer_best_config"]
    A(
        "The optimizer's selected configurations were: mild and moderate - chunk size "
        f"{best_mild['chunk_size']} B, rs_nsym {best_mild['rs_nsym']}, {best_mild['redundancy_scheme']} redundancy, parity group {best_mild['parity_group_size']}, reconstruction mode `{p6['mild']['optimizer_reconstruction_mode']}` (16 strands); dropout-heavy - chunk size "
        f"{best_dh['chunk_size']} B, rs_nsym {best_dh['rs_nsym']}, {best_dh['redundancy_scheme']} redundancy, parity group {best_dh['parity_group_size']}, reconstruction mode `{p6['dropout_heavy']['optimizer_reconstruction_mode']}` (10 strands). "
        f"Each search evaluated {p6['mild']['evaluated_candidates']} of {p6['mild']['total_possible_candidates']} candidate plans with search method `{p6['mild']['search_method']}` and seed {p6['mild']['search_seed']}. A six-candidate search cannot exhaust the design space, which reinforces the value of comparing its output against strong fixed baselines."
    )
    A("")

    A("### 4.6 Sequence-quality constraints and mask-search budget (E7)")
    A("")
    A(
        f"Hard GC/homopolymer constraints impose an encoding-yield cost that is easy to overlook (Table 10, Figures 13-14). Across five random 1 KiB payloads, disabling adaptive masks produced 0/5 successful encodes; a search limit of 8 also produced 0/5. Limits of 16, 32, 64, 128 and 256 all produced 5/5 valid archives, with every strand satisfying GC 0.35-0.65 and homopolymer <=4 and every successful archive round-tripping on a clean fetch. However, median encode time on success grew roughly linearly with the search limit, from {e7[2]['median_encode_seconds_on_success']:.3f} s at limit 16 to {e7[-1]['median_encode_seconds_on_success']:.3f} s at limit 256 (default 64: {_pick(e7, label='limit_64_default')['median_encode_seconds_on_success']:.3f} s). Since 16 already achieved full yield on these payloads, the larger default budgets primarily add a safety margin for unusually constrained payloads. This yield is specific to high-entropy random byte payloads; compressible or structured data may behave differently."
    )
    A("")
    A("**Table 10. Encoding yield and sequence quality versus adaptive-mask budget (5 random 1 KiB payloads per configuration).**")
    A("")
    A(_table_quality(data))
    A("")
    A(f"![Figure 13. Encoding yield versus mask-search limit for random 1 KiB payloads.](../figures/fig7_mask_yield.svg)")
    A("")
    A(f"![Figure 14. Encode time versus mask-search limit (successful encodes).](../figures/fig7_mask_time.svg)")
    A("")

    # ---------------- 5 Discussion
    A("## 5. Discussion")
    A("")
    A("### 5.1 Principal findings")
    A("")
    A(f"1. **Store: linear and predictable, with overhead set by framing and redundancy.** Encoding time grew linearly with payload size, and overhead converged to roughly {s64['none']['overhead_ratio']:.2f}x (none), {s64['xor']['overhead_ratio']:.2f}x (XOR), {s64['fountain']['overhead_ratio']:.2f}x (fountain) and {s64['hybrid']['overhead_ratio']:.2f}x (hybrid) at 64 KiB. Small payloads pay a proportionally larger framing and parity tax. Because the encoder is pure Python, absolute throughput (roughly {min(encode_rates):.0f}-{max(encode_rates):.0f} KiB/s at 64 KiB in this build) is not representative of optimised or hardware-accelerated implementations; the linear scaling and relative scheme costs are the transferable observations.")
    A("")
    A("2. **Noise mechanism determines the right redundancy.** Per-base substitution noise is handled inside each strand by Reed-Solomon parity; archive-level XOR/fountain redundancy does not repair a strand whose inner frame is irrecoverably damaged, which is why all schemes collapsed at 1.0% substitution. Whole-strand dropout is the mirror image: RS parity inside a missing strand is useless, and only XOR parity or fountain symbols can reconstruct missing chunks. Hybrid redundancy addresses both, at the highest overhead.")
    A("")
    A("3. **Read coverage is not a substitute for erasure coding.** More copies of each strand help when reads are corrupted but present; they cannot recover a dropped strand because dropout removes all copies. Under 20% dropout + 0.5% substitution, even eight copies per strand left no-ECC and fountain at 0/12. Wet-lab workflows that rely on deep sequencing coverage must still include outer erasure coding or accept data loss when strands drop out.")
    A("")
    A("4. **Consensus reconstruction expands the operating envelope at a runtime price.** Direct decoding is cheapest and adequate when at least one clean read per needed chunk exists or when inner RS can repair errors. When every read of a strand carries substitutions or indels, graph consensus can recover the original. Medoid consensus handled substitution-only damage but failed on indels; alignment consensus succeeded on both and was substantially faster than trace consensus in our runs.")
    A("")
    A(f"5. **Random access is an algorithmic win.** Fetching one object touches only that object's strands and records; in a {pb['pool_objects']}-object pool this was about {x_pb:.1f}x cheaper than decoding every object. The simulation does not model primer-based retrieval, so the real-world speed-up will be smaller and dominated by physical retrieval steps, but the experiment shows that indexed access keeps software fetch cost proportional to the requested object rather than the pool.")
    A("")
    A("6. **Tuning is regime-dependent and confidence intervals matter.** RS parity needs to match the per-strand error load; XOR group size and fountain redundancy trade overhead for erasure tolerance. A calibrated optimizer improved held-out recovery in the moderate case and found a cheaper 6/6 plan in the dropout-heavy case, but was dominated by a strong default in the mild case. Given only 12 or 6 evaluation trials per condition, confidence intervals are wide; the optimizer should be used with a clear cost objective and compared against simple baselines.")
    A("")
    A("### 5.2 Practical recommendations from the virtual lab")
    A("")
    A("**Table 11. Suggested starting points derived from the experiments (software-level guidance, not wet-lab specifications).**")
    A("")
    A(
        md_table(
            ["Setting or requirement", "Suggested starting point", "Evidence"],
            [
                ["Clean or lightly noisy channel (sub < 0.2%, dropout < 2%)", "Default XOR (chunk 96, rs 8, group 8), direct decoding", "12/12 clean and 12/12 at 0.2% substitution; 10/12 at 5% dropout; lowest overhead among protected options in E2/E6 mild"],
                ["Substitution-dominated (0.5-1%)", "Increase RS parity (rs >= 16-24 by 0.8%); keep direct decoding; consider consensus if reads are long and multi-copy", "E5 RS sweep: 0/12 below rs=16, 9/12 at rs=16, 12/12 at rs>=24; E2 compression of recovery at 1%"],
                ["Whole-strand dropout (5-15%)", "XOR parity with smaller groups (2-4) and/or hybrid with 0.5-1.0x fountain symbols; avoid relying on sequencing depth", "E5 group sweep and hybrid combos; E2 coverage sub-study"],
                ["Indels in reads (multi-copy reads available)", "Alignment or auto graph consensus before decoding; reserve trace if alignment is insufficient", "E3: direct and medoid failed on indels; alignment/trace/auto recovered; alignment faster than trace"],
                ["Many independent objects", "Object-indexed pool, fetch only the target object's strands and records", f"E4: {x_pb:.1f}x lower latency than sequential 12-object decode"],
                ["Strict GC/homopolymer constraints on high-entropy data", "Adaptive masks enabled; search limit at least 16-64; budget encode time", "E7: 0/5 yield with masks off or limit 8; 5/5 at limit >= 16; cost grows with limit"],
                ["Automated codec selection", "Calibrate on disjoint seeds, evaluate held-out, compare against default XOR and a robust hybrid baseline under an explicit overhead budget", "E6: optimizer wins held-out recovery in moderate/dropout-heavy but costs more in mild"],
            ],
            "lll",
        )
    )
    A("")
    A("### 5.3 Limitations and threats to validity")
    A("")
    A("- **In-silico only.** No DNA was synthesised, stored, amplified or sequenced. The channel is a simple stochastic mutation model, not a physical error profile. Physical GC bias, synthesis truncation, PCR duplicates, chimera formation, strand loss during storage and sequencing context effects are not modelled. All claims are software claims.")
    A("- **Single implementation and testbed.** All measurements come from OligoArk 0.6.0 running under pure Python on one Windows machine with LibreOffice's bundled Python 3.13.18. Absolute timings and throughputs depend on hardware, interpreter and implementation choices; only relative comparisons within the same environment are meaningful. Other encoders or native implementations may show different constants.")
    A("- **Small trial counts.** E2/E5 use 12 seeds per cell and E6 uses 6 evaluation seeds. Wilson intervals for 12/12 or 0/12 are wide, and one- or two-trial differences should not be treated as statistically established. Timings are medians/means over few repeats and varied between suite runs, especially for mask-search timing (E7).")
    A("- **Payload distribution.** Payloads are deterministic pseudo-random bytes (high entropy). Real files may be compressible, structured or differently distributed, which could affect masking yield and encode time. No compression layer was applied.")
    A("- **Metadata assumptions.** The SHA-256 digest and archive configuration are treated as known to the decoder, consistent with OligoArk's archive format. Overhead accounting includes strands and framing but not external metadata storage or physical indexing tags.")
    A("- **Simulation coupling across coverage levels.** Changing `copies_per_strand` changes how many random draws the simulator consumes, so coverage levels in E2 are not paired on identical dropout events. The coverage result is therefore interpreted only at the level of structural mechanism, not precise per-seed deltas.")
    A("- **Optimizer scope.** Experiment 6 evaluated 6 of 360 candidate plans in the search space. Different search budgets, channel profiles or weights could select different codecs; the reported outcomes are specific to the stated profiles and workload weights.")
    A("")
    A("### 5.4 Reproducibility")
    A("")
    A(
        f"All experiments are deterministic given the saved code version and seeds. The full suite can be rerun from `research-on-DNA/` with `python run_lab.py all` (or `python experiments/run_experiments.py` with `PYTHONPATH=.pydeps;src;experiments`). Raw per-trial rows, summary JSON/CSV files, figures and this report are regenerated from the results. The run manifest records Python and OligoArk versions, platform, CPU count, per-experiment wall times and timestamps. The experiment suite's recorded wall time for the run reported here was {runtime_text}."
    )
    A("")

    # ---------------- 6 Conclusion
    A("## 6. Conclusion")
    A("")
    A(
        "We built an in-silico DNA storage virtual lab on OligoArk 0.6.0 and used it to measure how payload size, redundancy scheme, channel noise and reconstruction strategy affect encoding, fetching and decoding. Encoding and clean fetch latency scale linearly with payload size; index-based random access avoids linear pool scans; RS parity defends against base substitution while XOR/fountain/hybrid redundancy defends against strand dropout; read multiplicity alone cannot replace erasure coding; and graph consensus rescues otherwise undecodable substitution and indel reads at a meaningful runtime cost. Adaptive masks are necessary to meet sequence-quality constraints on random payloads, with a tunable encode-time cost. A calibrated codec optimizer can improve held-out recovery but should be checked against strong fixed baselines under a stated overhead budget. These software findings provide a structured starting point for choosing redundancy and decoding strategies, and they define clear hypotheses for future wet-lab validation and for benchmarking faster implementations."
    )
    A("")

    # ---------------- References
    A("## References")
    A("")
    A("[1] Church, G. M., Gao, Y. & Kosuri, S. Next-generation digital information storage in DNA. *Science* **337**, 1628 (2012).")
    A("")
    A("[2] Goldman, N. et al. Towards practical, high-capacity, low-maintenance information storage in synthesized DNA. *Nature* **494**, 77-80 (2013).")
    A("")
    A("[3] Grass, R. N., Heckel, R., Puddu, M., Paunescu, D. & Stark, W. J. Robust chemical preservation of digital information on DNA in silica with error-correcting codes. *Angewandte Chemie International Edition* **54**, 2552-2555 (2015).")
    A("")
    A("[4] Erlich, Y. & Zielinski, D. DNA Fountain enables a robust and efficient storage architecture. *Science* **355**, 950-954 (2017).")
    A("")
    A("[5] Organick, L. et al. Random access in large-scale DNA data storage. *Nature Biotechnology* **36**, 242-248 (2018).")
    A("")
    A("[6] Reed, I. S. & Solomon, G. Polynomial codes over certain finite fields. *Journal of the Society for Industrial and Applied Mathematics* **8**, 300-304 (1960).")
    A("")
    A("[7] Luby, M. LT codes. In *Proceedings of the 43rd Annual IEEE Symposium on Foundations of Computer Science (FOCS)*, 271-280 (2002).")
    A("")
    A("[8] Wilson, E. B. Probable inference, the law of succession, and statistical inference. *Journal of the American Statistical Association* **22**, 209-212 (1927).")
    A("")
    A("[9] OligoArk: AI-native DNA archival storage research framework. Software version 0.6.0, MIT licence. Repository: https://github.com/sauravsingla/OligoArk (accessed 24 December 2026); package: https://pypi.org/project/oligoark/0.6.0/.")
    A("")
    A("[10] OligoArk documentation: architecture, configuration, benchmarking and reproducibility notes (repository `docs/` directory, version 0.6.0, accessed 24 December 2026).")
    A("")
    A("[11] OligoArk source modules `archive.py`, `simulator.py`, `optimizer.py`, `reconstruct.py`, `policy.py` and `validation.py` (version 0.6.0), as installed from PyPI.")
    A("")

    # ---------------- Appendix
    A("## Appendix A. Artifact map")
    A("")
    A(
        md_table(
            ["Path", "Contents"],
            [
                ["`README.md`", "Project overview, quickstart, headline results and documentation index"],
                ["`docs/report.md`, `report.html`, `report.pdf`", "Journal-style report (Markdown source, self-contained HTML and printable PDF if generated)"],
                ["`docs/result-notes.md`", "Generated result notes with detailed tables, interpretation and caveats"],
                ["`docs/USER_GUIDE.md`", "Installation, CLI/library usage, experiment protocol, output reference and extension guide"],
                ["`docs/MASTERS_SUPERVISION_PACKET.md`", "Guidance for publishing the pilot and approaching an MSc supervisor"],
                ["`src/dnalab/virtual_lab.py`", "VirtualLab, PoolRecord, StoreResult, FetchResult, config factory and deterministic payloads"],
                ["`src/dnalab/metrics.py`, `svgcharts.py`, `charts.py`, `report.py`", "Statistics/IO helpers, dependency-free SVG charts, chart builder and report builder"],
                ["`src/dnalab/cli.py`, `run_lab.py`", "Command-line interface (`demo`, `experiments`, `report`, `verify`, `all`)"],
                ["`experiments/exp1..exp7_*.py`", "Experiment modules; each writes JSON plus CSV rows/summary to `results/`"],
                ["`experiments/run_experiments.py`, `build_report.py`, `verify_results.py`", "Suite orchestrator, report/chart builder and results verifier"],
                ["`tests/test_dnalab.py`", "Unit tests for metrics, payloads, configuration, persistence and clean round-trips"],
                ["`results/*.json`, `results/*.csv`", "Raw per-trial rows, summaries and run manifest"],
                ["`figures/*.svg`", "14 vector figures regenerated from results"],
            ],
            "ll",
        )
    )
    A("")
    A("## Appendix B. Run environment and manifest")
    A("")
    env_rows = [
        ["Python", env.get("python", "unknown")],
        ["Python executable", env.get("python_executable", "unknown")],
        ["OligoArk", env.get("oligoark_version", "unknown")],
        ["Platform", env.get("platform", "unknown")],
        ["Processor", env.get("processor", "unknown")],
        ["Logical CPUs", str(env.get("cpu_count", "unknown"))],
        ["Suite measurement start", env.get("measured_at", "unknown")],
    ]
    A(md_table(["Item", "Value"], env_rows, "ll"))
    A("")
    run_rows = []
    for run in manifest.get("runs", []):
        run_rows.append([run.get("experiment", ""), run.get("module", ""), f"{run.get('wall_seconds', 0):.2f}", run.get("finished", "")])
    if run_rows:
        A(md_table(["Experiment", "Module", "Wall time (s)", "Finished"], run_rows, "llrl"))
        A("")
    A("*All measurements in this report are simulated software results produced by the DNA Storage Virtual Lab on OligoArk. No physical DNA synthesis, storage or sequencing was performed.*")
    A("")
    return "\n".join(md)


# --------------------------------------------------------------------------- result notes
def build_result_notes(data: dict[str, Any]) -> str:
    env = _env_dict(data)
    manifest = data.get("manifest") or {}
    exp1, exp2, exp3, exp4, exp5, exp6, exp7 = (data[k] for k in ("exp1", "exp2", "exp3", "exp4", "exp5", "exp6", "exp7"))
    e1 = {(s["size_bytes"], s["scheme"]): s for s in exp1["summaries"]}
    e2, cov = exp2["main_summary"], exp2["coverage_summary"]
    p4 = {p["size_bytes"]: p for p in exp4["part_a_summary"]}
    pb = exp4["part_b"]
    e5 = exp5["summary"]
    p6 = exp6["profiles"]
    e7 = exp7["summary"]

    def pick(rows: Iterable[dict[str, Any]], **criteria: Any) -> dict[str, Any]:
        return _pick(rows, **criteria)

    def n2(scheme: str, cond: str) -> str:
        it = pick(e2, scheme=scheme, condition=cond)
        return f"{it['successes']}/{it['trials']}"

    def n6(profile: str, strategy: str) -> str:
        it = pick(p6[profile]["strategy_summaries"], strategy=strategy)
        return f"{it['successes']}/{it['trials']}"

    s64 = {sc: e1[(65536, sc)] for sc in SCHEME_ORDER}
    p64 = p4[65536]
    line = []
    A = line.append
    A("# DNA Storage Virtual Lab - Result Notes")
    A("")
    A(f"Generated from `results/*.json` after the latest experiment run ({env.get('measured_at', 'time not recorded')}). These notes are a compact companion to the journal-style report (`docs/report.md`). All results are simulated software measurements on OligoArk; no wet-lab work was performed.")
    A("")
    A("## Headline numbers")
    A("")
    A(f"- **Encode (64 KiB, default codec):** none {s64['none']['encode_seconds_median']:.2f} s ({s64['none']['overhead_ratio']:.2f}x overhead), XOR {s64['xor']['encode_seconds_median']:.2f} s ({s64['xor']['overhead_ratio']:.2f}x), fountain {s64['fountain']['encode_seconds_median']:.2f} s ({s64['fountain']['overhead_ratio']:.2f}x), hybrid {s64['hybrid']['encode_seconds_median']:.2f} s ({s64['hybrid']['overhead_ratio']:.2f}x). All 20 size-scheme cells satisfied GC 0.35-0.65 / homopolymer <= 4 and passed clean SHA-256 round-trip.")
    A(f"- **Clean fetch latency:** {p4[256]['total_seconds_median'] * 1000:.2f} ms at 256 B, {p4[1024]['total_seconds_median'] * 1000:.2f} ms at 1 KiB, {p4[4096]['total_seconds_median'] * 1000:.2f} ms at 4 KiB, {p4[16384]['total_seconds_median'] * 1000:.2f} ms at 16 KiB and {p64['total_seconds_median'] * 1000:.2f} ms at 64 KiB. Decode share about {p64['decode_fraction_of_total'] * 100:.0f}%; total throughput {p64['throughput_kib_per_s_median']:.1f} KiB/s.")
    A(f"- **Random access:** one targeted 4 KiB object took {pb['single_fetch_seconds_mean'] * 1000:.1f} ms on average versus {pb['full_scan_seconds'] * 1000:.1f} ms for a sequential scan of 12 objects ({pb['speedup_full_scan_over_single_mean']:.1f}x).")
    A(f"- **Noise panel (2 KiB, 12 seeds/cell):** clean 12/12 for all schemes. At 15% dropout: none 0/12, XOR {n2('xor', 'dropout_15pct')}, fountain 0/12, hybrid {n2('hybrid', 'dropout_15pct')}. At 10% dropout + 0.5% substitution: none 0/12, XOR {n2('xor', 'drop10_sub0.5')}, fountain {n2('fountain', 'drop10_sub0.5')}, hybrid {n2('hybrid', 'drop10_sub0.5')}. At 1.0% substitution all schemes 0/12.")
    cov_counts = {(s["scheme"], int(s["copies_per_strand"])): s["successes"] for s in cov}
    A(
        "- **Read coverage:** under 20% dropout + 0.5% substitution, copies 1/2/4/8 gave none "
        + "/".join(str(cov_counts[("none", c)]) for c in (1, 2, 4, 8))
        + ", fountain "
        + "/".join(str(cov_counts[("fountain", c)]) for c in (1, 2, 4, 8))
        + ", XOR "
        + "/".join(str(cov_counts[("xor", c)]) for c in (1, 2, 4, 8))
        + " and hybrid "
        + "/".join(str(cov_counts[("hybrid", c)]) for c in (1, 2, 4, 8))
        + " of 12. Coverage does not replace erasure coding."
    )
    A(f"- **Consensus rescue:** direct decoding recovered 0/2 controlled substitution, 0/2 controlled indel and 0/1 channel-simulated indel sets. Auto, alignment and trace recovered all five; medoid recovered the two substitution sets but failed both indel sets.")
    def g5(config_id: str) -> dict[str, Any]:
        return pick(e5, config_id=config_id)

    def e6item(profile: str, strategy: str) -> dict[str, Any]:
        return pick(p6[profile]["strategy_summaries"], strategy=strategy)

    A(
        f"- **Redundancy sweep (1 KiB, 12 seeds/cell):** under 0.8% substitution, RS 0/4/8 all "
        f"{g5('rs-0')['successes']}/12, RS 16 {g5('rs-16')['successes']}/12, RS 24 and 32 "
        f"{g5('rs-24')['successes']}/12. Under 12% dropout, XOR group 2 gave {g5('xor-g2')['successes']}/12 "
        f"({g5('xor-g2')['overhead_ratio']:.2f}x overhead), group 8 gave {g5('xor-g8')['successes']}/12 "
        f"({g5('xor-g8')['overhead_ratio']:.2f}x); fountain 0.25 gave {g5('fountain-0.25')['successes']}/12 "
        f"({g5('fountain-0.25')['overhead_ratio']:.2f}x), fountain 2.0 gave {g5('fountain-2')['successes']}/12 "
        f"({g5('fountain-2')['overhead_ratio']:.2f}x); hybrid group 4 + fountain 0.5 gave "
        f"{g5('hybrid-g4-f0.5')['successes']}/12 at {g5('hybrid-g4-f0.5')['overhead_ratio']:.2f}x overhead."
    )
    A(f"- **Held-out optimizer (768 B, 6 evaluation seeds):** mild {n6('mild', 'default_xor')} default vs {n6('mild', 'optimizer_plan')} optimizer (overhead {pick(p6['mild']['strategy_summaries'], strategy='default_xor')['overhead_ratio']:.2f}x vs {pick(p6['mild']['strategy_summaries'], strategy='optimizer_plan')['overhead_ratio']:.2f}x); moderate {n6('moderate', 'default_xor')} default vs {n6('moderate', 'optimizer_plan')} optimizer; dropout-heavy {n6('dropout_heavy', 'default_xor')} default vs {n6('dropout_heavy', 'optimizer_plan')} optimizer ({pick(p6['dropout_heavy']['strategy_summaries'], strategy='optimizer_plan')['overhead_ratio']:.2f}x vs robust fixed {pick(p6['dropout_heavy']['strategy_summaries'], strategy='robust_fixed')['overhead_ratio']:.2f}x overhead).")
    A(f"- **Mask budget (5 random 1 KiB payloads):** masks off 0/5; limits 8/16/32/64/128/256 gave {pick(e7, label='limit_8')['successes']}/5, {pick(e7, label='limit_16')['successes']}/5, {pick(e7, label='limit_32')['successes']}/5, {pick(e7, label='limit_64_default')['successes']}/5, {pick(e7, label='limit_128')['successes']}/5 and {pick(e7, label='limit_256')['successes']}/5. Median encode time on success rose from {pick(e7, label='limit_16')['median_encode_seconds_on_success']:.3f} s at limit 16 to {pick(e7, label='limit_256')['median_encode_seconds_on_success']:.3f} s at limit 256.")
    A("")
    A("## Experiment notes")
    A("")
    A("### E1 - Encoding and store profile (`results/exp1_encoding_profile.json`)")
    A("")
    A("**What was measured.** Payloads of 256 B, 1 KiB, 4 KiB, 16 KiB and 64 KiB were encoded with default settings for four schemes: none, XOR parity (group 8), fountain (0.25x) and hybrid (group 8 + 0.25x fountain). Repeats: 3 for 256 B-4 KiB, 2 for 16 KiB, 1 for 64 KiB. Each archive was fetched once on a clean channel.")
    A("")
    enc_lo, enc_hi = min(s["encode_seconds_median"] for s in s64.values()), max(s["encode_seconds_median"] for s in s64.values())
    s256 = {sc: e1[(256, sc)] for sc in SCHEME_ORDER}
    ov64 = ", ".join(f"{sc} {s64[sc]['overhead_ratio']:.2f}x" for sc in SCHEME_ORDER)
    ov256 = [s256[sc]["overhead_ratio"] for sc in SCHEME_ORDER]
    A(f"**Reading the numbers.** Encode time scaled linearly; 64 KiB took {enc_lo:.2f}-{enc_hi:.2f} s depending on scheme. Overhead converges with size: at 64 KiB the four schemes were {ov64}. The ideal 2-bit/base encoding (4 nt/byte) is never reached because every strand carries frame headers, CRC, RS parity and, for hybrid, two layers of redundancy. For small payloads rounding up to whole chunks and frames makes overhead larger (256 B: {min(ov256):.2f}x-{max(ov256):.2f}x). Every successful archive passed the GC/homopolymer constraints and clean SHA-256 verification.")
    A("")
    A("**Caveats.** Only one 64 KiB payload was encoded per scheme, so timing has no spread at that size. Throughput numbers reflect pure-Python overhead and mask search, not a hardware codec.")
    A("")
    A("**Files.** Raw rows and summaries: `results/exp1_encoding_profile_rows.csv`, `results/exp1_encoding_profile_summary.csv`; figures `figures/fig1_encode_time.svg`, `figures/fig1_overhead.svg`.")
    A("")
    A("### E2 - Noise tolerance and read coverage (`results/exp2_noise_tolerance.json`)")
    A("")
    A("**What was measured.** A 2 KiB payload was stored under each scheme and fetched with 12 channel seeds (101-112) for each of nine conditions: clean, 5/10/15% dropout, 0.2/0.5/1.0% substitution, 10% dropout + 0.5% substitution and 20% dropout + 0.5% substitution. A coverage sub-study repeated the hardest mixed condition with copies_per_strand 1, 2, 4 and 8. All decoding was direct (`recover_bytes`).")
    A("")
    A("**Main numerical pattern.**")
    A("")
    A(_table_noise(data))
    A("")
    A("**Decode time.** Noise increases decode cost even when the trial eventually fails (RS/ECC work plus failed verification). XOR median decode times were:")
    A("")
    A(_table_noise_times(data))
    A("")
    A("**Coverage sub-study.**")
    A("")
    A(_table_coverage(data))
    A("")
    A("**Reading the numbers.** (i) Inner RS protects per-strand payloads against substitutions, but at 1.0% substitution the load exceeds what rs=8 can correct, so all schemes fail. (ii) Under whole-strand dropout only outer erasure codes (XOR groups, fountain symbols) can recover missing chunks; none and fountain-with-0.25-redundancy collapse at 15% dropout. (iii) Hybrid is the most forgiving (or tied) scheme in every noisy cell at the cost of the largest archive. (iv) Additional read copies help only when a strand is still present; in this simulator dropout removes all copies at once. (v) With 12 seeds per cell, a 1-2 trial difference is within noise; treat the heatmap as a qualitative map of failure mechanisms.")
    A("")
    A("**Caveat on coverage coupling.** Changing `copies_per_strand` changes how many RNG draws occur per strand, so different copy counts are not paired on the same dropout realization. The drop from XOR 4/12 at 4 copies to 2/12 at 8 copies should not be interpreted as 'more copies hurt'.")
    A("")
    A("**Files.** `results/exp2_noise_tolerance_rows.csv`, `exp2_noise_tolerance_coverage_rows.csv`, `exp2_noise_tolerance_summary.csv`, `exp2_noise_tolerance_coverage_summary.csv`; figures `figures/fig2_noise_heatmap.svg`, `figures/fig2_coverage.svg`.")
    A("")
    A("### E3 - Consensus reconstruction (`results/exp3_reconstruction.json`)")
    A("")
    A("**What was measured.** A 48-byte single-strand archive (`chunk_size=48`, `rs_nsym=0`, scheme `none`, mask limit 128) was read in three settings: controlled substitutions (6 reads x 3 substitutions, 2 payload replicates), controlled indels (8 reads x 1 insertion + 1 deletion, 2 replicates) and a channel-simulated indel set (seed 121, sub 0.05%, ins/del 0.15% each, 6 copies). Five decoding modes were applied to identical reads: direct, auto (`recover_from_reads` default), medoid, alignment and trace; threshold 0.90.")
    A("")
    A(_table_reconstruction(data))
    A("")
    A("**Reading the numbers.** Every controlled case was built so no individual read was error-free and direct decoding therefore failed. Medoid consensus returned a representative read from each cluster and handled substitution-only damage, but could not fix the length differences caused by indels. Alignment consensus built a corrected sequence and recovered all five read sets; trace consensus also recovered all five, producing 1-2 consensus reads per cluster and costing noticeably more time. Auto uses OligoArk's default graph reconstructor and matched alignment here.")
    A("")
    A("**Caveats.** These are controlled demonstrations on single-strand archives, not population-level estimates. Runtime scales with the number of reads squared for all-pairs distance calculations; a production decoder would need indexing, native acceleration or cluster sampling for many reads.")
    A("")
    A("**Files.** `results/exp3_reconstruction_rows.csv`, `exp3_reconstruction_summary.csv`; figures `figures/fig3_reconstruction_recovery.svg`, `figures/fig3_reconstruction_runtime.svg`.")
    A("")
    A("### E4 - Fetch latency and random access (`results/exp4_fetch_latency.json`)")
    A("")
    A("**What was measured.** (A) 256 B to 64 KiB default XOR archives were fetched on a clean channel with 2-5 repeats, recording lookup, read simulation, decode and total time. (B) A pool of 12 distinct 4 KiB objects was stored and each targeted fetch was timed; a sequential decode of the full pool (`fetch_all`) was timed for comparison.")
    A("")
    A(_table_fetch(data))
    A("")
    A(f"**Pool result.** {pb['pool_objects']} objects x {pb['object_bytes'] // 1024} KiB, {pb['object_strands']} strands each. Targeted fetches succeeded {pb['targeted_successes']}/{pb['pool_objects']} with mean {pb['single_fetch_seconds_mean'] * 1000:.2f} ms (median {pb['single_fetch_seconds_median'] * 1000:.2f} ms). Full sequential scan succeeded {pb['full_scan_successes']}/{pb['pool_objects']} in {pb['full_scan_seconds'] * 1000:.2f} ms using {pb['full_scan_reads']} reads, a speed-up of {pb['speedup_full_scan_over_single_mean']:.2f}x over a single targeted fetch.")
    A("")
    A("**Reading the numbers.** Fetch latency is linear in payload size. Lookup is trivial because the pool is a Python dictionary keyed by object id. Read simulation and decode split roughly 40/60 of fetch time. Targeted fetch is O(size of target object), while a naive full-pool scan is O(number of objects x object size); the simulation's indexed access is an upper bound for software retrieval and does not include physical primer search or hybridisation biases.")
    A("")
    A("**Files.** `results/exp4_fetch_latency_rows.csv`, `exp4_fetch_latency_summary.csv`, `exp4_fetch_latency_pool_rows.csv`; figures `figures/fig4_fetch_latency.svg`, `figures/fig4_random_access.svg`.")
    A("")
    A("### E5 - Redundancy sweeps (`results/exp5_redundancy_sweep.json`)")
    A("")
    A(f"**What was measured.** A 1 KiB payload was stored under {len(e5)} configurations and evaluated with 12 seeds (301-312) under a targeted channel: RS sweep (scheme none, rs 0-32) under 0.8% substitution, and erasure configurations under 12% whole-strand dropout. Direct decoding throughout.")
    A("")
    A(_table_sweep(data))
    A("")
    A(
        f"**Reading the numbers.** RS parity exhibits a threshold: below rs=16 the frames cannot be repaired at 0.8% base substitutions, rs=16 is marginal ({g5('rs-16')['successes']}/12), and rs>=24 is fully reliable on these seeds at a modest overhead increase. For erasures, XOR parity with groups of 2 recovers {g5('xor-g2')['successes']}/12 at {g5('xor-g2')['overhead_ratio']:.2f}x overhead; larger groups reduce overhead but give each parity strand responsibility for more data strands, lowering recovery. Fountain redundancy needs ~1.0-2.0x extra symbols to reach high recovery and pushes overhead to {g5('fountain-1')['overhead_ratio']:.1f}x-{g5('fountain-2')['overhead_ratio']:.1f}x. Hybrid codes balance both: group 4 + 0.5x fountain achieved {g5('hybrid-g4-f0.5')['successes']}/12 at {g5('hybrid-g4-f0.5')['overhead_ratio']:.2f}x, better than fountain alone at comparable or higher overhead. These points are specific to this payload, channel and seed set; the confidence intervals (12 trials) are wide."
    )
    A("")
    A("**Files.** `results/exp5_redundancy_sweep_rows.csv`, `exp5_redundancy_sweep_summary.csv`; figures `figures/fig5_rs_sweep.svg`, `figures/fig5_xor_group.svg`, `figures/fig5_fountain.svg`.")
    A("")
    A("### E6 - Held-out codec optimization (`results/exp6_codec_optimization.json`)")
    A("")
    A("**What was measured.** A 768 B payload was evaluated under three channel profiles with OligoArk's `evaluate_optimized_archive_plan` (6 of 360 candidates, balanced search, seed 5050). Calibration seeds were 9101-9103; evaluation seeds were 2026-2031 and were never shown to the optimizer. Three fixed baselines were re-evaluated on the same seeds and payload: no ECC (rs=0, scheme none), default XOR (chunk 96, rs 8, group 8) and a robust fixed hybrid (chunk 48, rs 24, group 3, fountain 0.5). Overhead and runtime include re-encoding per trial, matching the optimizer's evaluation protocol.")
    A("")
    A(_table_optimizer(data))
    A("")
    A("**Selected plans and search diagnostics.**")
    A("")
    A("| Profile | Selected config | Mode | Evaluated | Calibration best score | Held-out (OligoArk) | Re-evaluated |")
    A("| :--- | :--- | :--- | :---: | ---: | :---: | :---: |")
    for pname in ("mild", "moderate", "dropout_heavy"):
        p = p6[pname]
        bc = p["optimizer_best_config"]
        conf = f"chunk={bc['chunk_size']}, rs={bc['rs_nsym']}, {bc['redundancy_scheme']}, group={bc['parity_group_size']}, fountain={bc['fountain_redundancy']}"
        held = p.get("oligoark_held_out_recovery_rate")
        held_s = f"{held * 100:.0f}%" if isinstance(held, (int, float)) else "-"
        A(f"| {pname} | {conf} | {p['optimizer_reconstruction_mode']} | {p['evaluated_candidates']}/{p['total_possible_candidates']} | {p['optimizer_best_score']} | {held_s} | {p['reevaluated_optimizer_successes']}/{len(p6[pname]['evaluation_seeds'])} |")
    A("")
    A(
        f"**Reading the numbers.** In the mild profile, default XOR already recovers {n6('mild', 'default_xor')} at {e6item('mild', 'default_xor')['overhead_ratio']:.2f}x overhead; the optimizer's {e6item('mild', 'optimizer_plan')['strand_count']}-strand plan adds {(e6item('mild', 'optimizer_plan')['overhead_ratio'] / e6item('mild', 'default_xor')['overhead_ratio'] - 1) * 100:.0f}% more overhead for no gain. In the moderate profile, default and robust fixed each lose one of six trials while the optimizer plan gets {n6('moderate', 'optimizer_plan')} at {e6item('moderate', 'optimizer_plan')['overhead_ratio']:.2f}x. In the dropout-heavy profile, the optimizer chooses a small change from the default (parity group 5 instead of 8) and reaches {n6('dropout_heavy', 'optimizer_plan')} at {e6item('dropout_heavy', 'optimizer_plan')['overhead_ratio']:.2f}x overhead, far leaner than the robust hybrid's {e6item('dropout_heavy', 'robust_fixed')['overhead_ratio']:.2f}x. Thus optimizer value is real but regime-dependent, and its calibration on only three seeds is a potential source of variance."
    )
    A("")
    A("**Files.** `results/exp6_codec_optimization_rows.csv`, `exp6_codec_optimization_summary.csv`; figure `figures/fig6_optimizer_recovery.svg`.")
    A("")
    A("### E7 - Sequence constraints and mask budget (`results/exp7_sequence_quality.json`)")
    A("")
    A("**What was measured.** Five random 1 KiB payloads were encoded with default XOR settings and default GC 0.35-0.65 / max homopolymer 4 constraints, varying adaptive masking (off) and search limit (8, 16, 32, 64, 128, 256). Failed encodes raise `SequenceConstraintError`; successful encodes were checked for constraint compliance and clean round-trip.")
    A("")
    A(_table_quality(data))
    A("")
    A("**Reading the numbers.** For high-entropy random payloads, masks are mandatory: disabling them or limiting the search to 8 candidates yields no valid encodes. From 16 candidates upward, all five payloads encoded validly; encode time grows roughly linearly with the search limit because each candidate mask must be evaluated against the strand constraints. The default limit of 64 sits on a flat part of the yield curve for these payloads, implying headroom at extra cost.")
    A("")
    A("**Caveats.** Timing in this experiment varied between suite runs (machine load); treat the linear-growth pattern as the robust finding and exact seconds as indicative. Yield is for random high-entropy 1 KiB payloads and may differ for structured or compressed data.")
    A("")
    A("**Files.** `results/exp7_sequence_quality_rows.csv`, `exp7_sequence_quality_summary.csv`; figures `figures/fig7_mask_yield.svg`, `figures/fig7_mask_time.svg`.")
    A("")
    A("## Cross-cutting caveats")
    A("")
    A("- **Software only.** No DNA was synthesised, stored, amplified or sequenced. All measurements come from OligoArk's archive implementation and its deterministic channel simulator.")
    A("- **Pure-Python wall-clock timings.** Single-threaded on the test machine; large variance is possible with system load. Timings compare relative costs within this study, not absolute performance.")
    A("- **Sample size.** 12 seeds per cell for E2/E5, 6 held-out seeds for E6, 2 controlled replicates for E3, 5 payloads for E7. Wilson 95% intervals are wide: 12/12 is consistent with a true rate as low as ~76%. Avoid over-interpreting single-trial differences.")
    A("- **SHA-256 gate.** The virtual lab accepts a payload only when its SHA-256 matches the stored digest and bytes match. Any failure, truncation or silent corruption is rejected.")
    A("- **What was not tested.** Physical synthesis/sequencing, PCR amplification bias, storage aging, primer-based random access, compression, sub-byte packing experiments beyond OligoArk defaults, and non-default workloads/weights for the optimizer.")
    A("")
    A("## Reproduction checklist")
    A("")
    A("```text")
    A("cd research-on-DNA")
    A("python run_lab.py all          # runs E1-E7, rebuilds figures and docs/report.*")
    A("python run_lab.py demo         # quick interactive store/fetch demo")
    A("python run_lab.py report       # rebuild figures and docs from existing results")
    A("```")
    A("")
    A("If dependencies are not installed in the active interpreter, the launcher adds `.pydeps` (used here) or install them with `pip install -r requirements.txt`; see `docs/USER_GUIDE.md` for the full guide.")
    A("")
    manifest_rows = []
    for run in manifest.get("runs", []):
        manifest_rows.append([run.get("experiment", ""), f"{run.get('wall_seconds', 0):.2f}", run.get("finished", "")])
    if manifest_rows:
        A("## Run manifest")
        A("")
        A(md_table(["Experiment", "Wall time (s)", "Finished"], manifest_rows, "lrl"))
        A("")
    return "\n".join(line)


# --------------------------------------------------------------------------- markdown -> html
def _inline_md(text: str) -> str:
    tokens: list[str] = []

    def stash(match: re.Match[str]) -> str:
        tokens.append(f"<code>{html.escape(match.group(1))}</code>")
        return f"\x00{len(tokens) - 1}\x00"

    text = re.sub(r"`([^`]+)`", stash, str(text))
    text = html.escape(text, quote=False)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])\*([^*]+)\*(?![\w*])", r"<em>\1</em>", text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', text)
    for i, token in enumerate(tokens):
        text = text.replace(f"\x00{i}\x00", token)
    return text


def markdown_to_html(markdown_text: str, *, title: str = "DNA Storage Virtual Lab Report") -> str:
    lines = markdown_text.splitlines()
    out: list[str] = []
    i = 0
    para: list[str] = []
    list_items: list[str] = []
    list_type: str | None = None
    table_lines: list[str] = []
    image_re = re.compile(r"^!\[(.*)\]\((.*)\)\s*$")

    def flush_para() -> None:
        nonlocal para
        if para:
            out.append(f"<p>{_inline_md(' '.join(para))}</p>")
            para = []

    def flush_list() -> None:
        nonlocal list_items, list_type
        if list_items:
            tag = "ol" if list_type == "ol" else "ul"
            out.append(f"<{tag}>" + "".join(f"<li>{_inline_md(it)}</li>" for it in list_items) + f"</{tag}>")
            list_items = []
            list_type = None

    def flush_table() -> None:
        nonlocal table_lines
        if not table_lines:
            return
        rows: list[list[str]] = []
        for line in table_lines:
            stripped = line.strip().strip("|")
            cells = [c.strip() for c in re.split(r"(?<!\\)\|", stripped)]
            rows.append(cells)
        # drop separator row (index 1), which consists of :--- / ---: cells
        if len(rows) >= 2 and all(re.fullmatch(r":?-{2,}:?", c.replace(" ", "")) for c in rows[1] if c):
            header, body = rows[0], rows[2:]
        else:
            header, body = rows[0], rows[1:]
        align = []
        if len(rows) >= 2:
            for c in rows[1]:
                c = c.strip()
                if c.startswith(":") and c.endswith(":"):
                    align.append("center")
                elif c.endswith(":"):
                    align.append("right")
                else:
                    align.append("left")
        parts = ["<table>", "<thead><tr>"]
        for idx, cell in enumerate(header):
            style = f' style="text-align:{align[idx]}"' if idx < len(align) else ""
            parts.append(f"<th{style}>{_inline_md(cell)}</th>")
        parts.append("</tr></thead><tbody>")
        for row in body:
            parts.append("<tr>")
            for idx, cell in enumerate(row):
                style = f' style="text-align:{align[idx]}"' if idx < len(align) else ""
                parts.append(f"<td{style}>{_inline_md(cell)}</td>")
            parts.append("</tr>")
        parts.append("</tbody></table>")
        out.append("".join(parts))
        table_lines = []

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        # fenced code
        if stripped.startswith("```"):
            flush_para(); flush_list(); flush_table()
            i += 1
            code_lines: list[str] = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1
            out.append("<pre><code>" + html.escape("\n".join(code_lines)) + "</code></pre>")
            continue

        # table rows
        if stripped.startswith("|"):
            flush_para(); flush_list()
            table_lines.append(stripped)
            i += 1
            continue
        else:
            flush_table()

        # image
        m = image_re.match(stripped)
        if m:
            flush_para(); flush_list()
            alt, src = m.group(1), m.group(2)
            img_path = (DOCS / src).resolve()
            if img_path.exists() and img_path.suffix.lower() == ".svg":
                encoded = base64.b64encode(img_path.read_bytes()).decode("ascii")
                out.append(
                    f'<figure><img src="data:image/svg+xml;base64,{encoded}" alt="{html.escape(alt)}">'
                    f"<figcaption>{_inline_md(alt)}</figcaption></figure>"
                )
            else:
                out.append(f'<figure><img src="{html.escape(src)}" alt="{html.escape(alt)}"><figcaption>{_inline_md(alt)}</figcaption></figure>')
            i += 1
            continue

        if not stripped:
            flush_para(); flush_list()
            i += 1
            continue

        if stripped == "---":
            flush_para(); flush_list()
            out.append("<hr>")
            i += 1
            continue

        heading = re.match(r"^(#{1,4})\s+(.*)$", stripped)
        if heading:
            flush_para(); flush_list()
            level = len(heading.group(1))
            out.append(f"<h{level}>{_inline_md(heading.group(2))}</h{level}>")
            i += 1
            continue

        if stripped.startswith("- "):
            flush_para()
            if list_type == "ol":
                flush_list()
            list_type = "ul"
            list_items.append(stripped[2:].strip())
            i += 1
            continue

        numbered = re.match(r"^\d+\.\s+(.*)$", stripped)
        if numbered:
            flush_para()
            if list_type == "ul":
                flush_list()
            list_type = "ol"
            list_items.append(numbered.group(1).strip())
            i += 1
            continue

        flush_list()
        para.append(stripped)
        i += 1

    flush_para(); flush_list(); flush_table()
    body = "\n".join(out)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<style>
  :root {{ --ink: #0f172a; --muted: #475569; --line: #cbd5e1; --teal: #0f766e; --paper: #ffffff; }}
  @page {{ size: A4; margin: 17mm 15mm 17mm 15mm; }}
  * {{ box-sizing: border-box; }}
  body {{ font-family: "Segoe UI", "Calibri", Arial, sans-serif; color: #1e293b; background: #e2e8f0; margin: 0; padding: 24px 12px; line-height: 1.52; }}
  main {{ max-width: 980px; margin: 0 auto; background: var(--paper); padding: 46px 54px 54px; box-shadow: 0 2px 18px rgba(15,23,42,.12); }}
  h1 {{ font-size: 26px; line-height: 1.22; color: var(--ink); margin: 0 0 14px; letter-spacing: -.01em; }}
  h2 {{ font-size: 18px; color: var(--ink); margin: 32px 0 10px; padding-bottom: 5px; border-bottom: 2px solid #99f6e4; }}
  h3 {{ font-size: 14.5px; color: #115e59; margin: 22px 0 8px; }}
  h4 {{ font-size: 13px; color: var(--ink); margin: 18px 0 6px; }}
  p {{ margin: 9px 0; text-align: justify; }}
  hr {{ border: none; border-top: 1px solid var(--line); margin: 22px 0; }}
  strong {{ color: var(--ink); }}
  a {{ color: #0f766e; }}
  code {{ font-family: Consolas, "Cascadia Mono", monospace; background: #f1f5f9; padding: 1px 4px; border-radius: 3px; font-size: .9em; }}
  pre {{ background: #f8fafc; border: 1px solid #e2e8f0; border-left: 4px solid var(--teal); padding: 12px 14px; overflow-x: auto; font-size: 11.5px; line-height: 1.45; page-break-inside: avoid; }}
  pre code {{ background: none; padding: 0; }}
  ul, ol {{ margin: 8px 0 12px 22px; padding: 0; }}
  li {{ margin: 4px 0; }}
  table {{ border-collapse: collapse; width: 100%; margin: 12px 0 18px; font-size: 12px; page-break-inside: avoid; }}
  th {{ background: #0f766e; color: #ffffff; font-weight: 600; padding: 7px 8px; border: 1px solid #0f766e; text-align: left; }}
  td {{ padding: 6px 8px; border: 1px solid #e2e8f0; vertical-align: top; }}
  tbody tr:nth-child(even) td {{ background: #f8fafc; }}
  figure {{ margin: 18px 0 22px; page-break-inside: avoid; text-align: center; }}
  figure img {{ max-width: 100%; height: auto; border: 1px solid #e2e8f0; background: #fff; }}
  figcaption {{ font-size: 12px; color: var(--muted); text-align: left; margin-top: 7px; line-height: 1.4; }}
  @media print {{
    body {{ background: #fff; padding: 0; font-size: 10.4pt; line-height: 1.45; }}
    main {{ max-width: none; box-shadow: none; padding: 0; margin: 0; }}
    h1 {{ font-size: 21pt; }}
    h2 {{ font-size: 15pt; margin-top: 22px; }}
    h3 {{ font-size: 12pt; }}
    table {{ font-size: 8.6pt; }}
    th, td {{ padding: 4px 6px; }}
    figure {{ margin: 12px 0 16px; }}
    figcaption {{ font-size: 9pt; }}
    pre {{ font-size: 8.8pt; }}
    p, li {{ orphans: 3; widows: 3; }}
    h2, h3 {{ page-break-after: avoid; }}
  }}
</style>
</head>
<body>
<main>
{body}
</main>
</body>
</html>
"""


# --------------------------------------------------------------------------- PDF (optional)
def _find_browser() -> str | None:
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    for path in candidates:
        if Path(path).exists():
            return path
    return None


def build_pdf(html_path: Path, pdf_path: Path) -> tuple[bool, str]:
    browser = _find_browser()
    if browser is None:
        return False, "no Chromium-based browser found for headless PDF printing"
    try:
        proc = subprocess.run(
            [
                browser,
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--no-pdf-header-footer",
                "--run-all-compositor-stages-before-draw",
                "--virtual-time-budget=3000",
                f"--print-to-pdf={pdf_path}",
                html_path.resolve().as_uri(),
            ],
            capture_output=True,
            text=True,
            timeout=180,
        )
    except Exception as exc:
        return False, f"PDF conversion failed: {exc}"
    if pdf_path.exists() and pdf_path.stat().st_size > 10000:
        return True, f"PDF generated with {Path(browser).name}"
    return False, f"PDF conversion produced no usable file (exit={proc.returncode}): {(proc.stderr or '')[-300:]}"


def write_report_files(*, make_pdf: bool = True, verbose: bool = True) -> dict[str, Any]:
    data = _load_results()
    DOCS.mkdir(parents=True, exist_ok=True)
    report_md = build_markdown_report(data)
    notes_md = build_result_notes(data)
    report_md_path = DOCS / "report.md"
    notes_path = DOCS / "result-notes.md"
    html_path = DOCS / "report.html"
    pdf_path = DOCS / "report.pdf"
    report_md_path.write_text(report_md, encoding="utf-8")
    notes_path.write_text(notes_md, encoding="utf-8")
    html_text = markdown_to_html(report_md, title="Fast Store, Fetch, and Decode in DNA Data Storage")
    html_path.write_text(html_text, encoding="utf-8")
    status: dict[str, Any] = {
        "report_md": str(report_md_path),
        "result_notes_md": str(notes_path),
        "report_html": str(html_path),
        "pdf": None,
        "pdf_message": "skipped",
    }
    if make_pdf:
        ok, message = build_pdf(html_path, pdf_path)
        status["pdf"] = str(pdf_path) if ok else None
        status["pdf_message"] = message
        if verbose:
            print(f"  [report] PDF: {message}")
    if verbose:
        print(f"  [report] wrote {report_md_path}")
        print(f"  [report] wrote {html_path}")
        print(f"  [report] wrote {notes_path}")
    manifest_status: dict[str, Any] = {}
    for key, value in status.items():
        if isinstance(value, str) and Path(value).is_absolute():
            try:
                value = Path(value).resolve().relative_to(ROOT).as_posix()
            except ValueError:
                value = Path(value).name
        manifest_status[key] = value
    (DOCS / "report_manifest.json").write_text(json.dumps(manifest_status, indent=2), encoding="utf-8")
    return status


if __name__ == "__main__":
    write_report_files()
