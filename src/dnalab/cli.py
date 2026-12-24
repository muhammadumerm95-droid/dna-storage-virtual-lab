"""Command-line interface for the DNA Storage Virtual Lab.

Commands:
    demo         Store a deterministic payload, show archive metrics, fetch under
                 clean and noisy conditions and print a short report.
    experiments  Run experiment modules and write results/.
    report       Build figures and docs/report.* + docs/result-notes.md from results.
    verify       Re-derive summaries from raw rows and check figures/docs against results.
    all          Run experiments, rebuild figures/reports, then run verify.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
EXPERIMENTS_DIR = ROOT / "experiments"


def _ensure_experiment_path() -> None:
    if str(EXPERIMENTS_DIR) not in sys.path:
        sys.path.insert(0, str(EXPERIMENTS_DIR))


def cmd_demo(args: argparse.Namespace) -> int:
    from .metrics import md_table
    from .virtual_lab import VirtualLab, deterministic_payload, make_config
    from oligoark.simulator import SimulationConfig

    payload = deterministic_payload(args.size, seed=args.seed)
    lab = VirtualLab(persist_dir=args.persist_dir)
    oid = "demo-object"
    stored = lab.store(payload, oid, config=make_config(args.scheme, **({"chunk_size": args.chunk_size} if args.chunk_size else {})))

    print("DNA Storage Virtual Lab - demo")
    print("==============================")
    print(f"Payload: {args.size} bytes, SHA-256 {stored.payload_sha256}")
    print(f"Scheme: {stored.redundancy_scheme} | strands: {stored.strand_count} "
          f"(data {stored.data_strands}, parity {stored.parity_strands}, fountain {stored.fountain_strands})")
    print(f"Encoded nucleotides: {stored.encoded_nucleotides} | overhead: {stored.overhead_ratio:.3f}x | "
          f"logical density: {stored.logical_bits_per_nucleotide:.3f} bits/nt")
    print(f"GC: mean {stored.mean_gc_fraction:.3f}, range {stored.min_gc_fraction:.3f}-{stored.max_gc_fraction:.3f} | "
          f"max homopolymer: {stored.max_homopolymer} | constraint pass rate: {stored.constraint_pass_rate:.0%}")
    print(f"Encode time: {stored.encode_seconds * 1000:.1f} ms | pool write: {stored.pool_write_seconds * 1000:.2f} ms")
    print()
    print("First 120 nt of strand 0:", stored_strand := lab.get(oid).archive.strands[0][:120])
    suffix = "object_id" in stored_strand.lower()
    print(f"(strand 0 full length: {len(lab.get(oid).archive.strands[0])} nt)")

    scenarios: list[dict[str, Any]] = [
        {"name": "clean", "decode": "direct", "channel": {}},
        {"name": "dropout 10%", "decode": "direct", "channel": {"dropout_rate": 0.10}},
        {"name": "substitution 0.5%", "decode": "direct", "channel": {"substitution_rate": 0.005}},
        {"name": "dropout 10% + substitution 0.5%", "decode": "direct", "channel": {"dropout_rate": 0.10, "substitution_rate": 0.005}},
        {"name": "dropout 10% + substitution 0.5%, copies=2", "decode": "direct", "channel": {"dropout_rate": 0.10, "substitution_rate": 0.005, "copies_per_strand": 2}},
    ]
    rows = []
    for idx, sc in enumerate(scenarios):
        channel = SimulationConfig(seed=args.seed + idx, **sc["channel"])
        res = lab.fetch(oid, channel, decode=sc["decode"], threshold=0.90)
        rows.append(
            [
                sc["name"],
                res.read_count,
                f"{res.read_simulation_seconds * 1000:.2f}",
                f"{res.decode_seconds * 1000:.2f}",
                f"{res.total_seconds * 1000:.2f}",
                "yes" if res.recovered else "no",
                (res.error or "")[:60],
            ]
        )
    print()
    print(md_table(["Scenario (single seed)", "Reads", "Read sim (ms)", "Decode (ms)", "Total (ms)", "Verified", "Error"], rows, "lrrrrll"))

    # Show that consensus reconstruction can be attempted when direct decoding fails.
    cout = lab.get(oid)
    reading = SimulationConfig(seed=args.seed + 3, dropout_rate=0.10, substitution_rate=0.005)
    res_auto = lab.fetch(oid, reading, decode="auto", threshold=0.90)
    print()
    print(f"Auto consensus attempt on the noisy mixed channel: recovered={res_auto.recovered}, "
          f"graph_used={res_auto.graph_reconstruction_used}, decode={res_auto.decode_seconds * 1000:.1f} ms")

    if args.export_dir:
        out_dir = Path(args.export_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        fasta = lab.export_fasta(oid, out_dir / f"{oid}.fasta")
        summary = {"store": stored.to_dict(), "demo_fetches": [r for r in rows], "object_summary": cout.summary()}
        (out_dir / f"{oid}.summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print(f"Exported FASTA: {fasta}")
        print(f"Exported JSON summary: {out_dir / (oid + '.summary.json')}")
    return 0


def cmd_experiments(args: argparse.Namespace) -> int:
    _ensure_experiment_path()
    from run_experiments import main as run_main

    argv: list[str] = []
    only = getattr(args, "only", None)
    if only:
        argv += ["--only", *only]
    return run_main(argv)


def cmd_report(args: argparse.Namespace) -> int:
    _ensure_experiment_path()
    from build_report import main as build_main

    argv: list[str] = []
    if args.no_pdf:
        argv.append("--no-pdf")
    return build_main(argv)


def cmd_verify(args: argparse.Namespace) -> int:
    _ensure_experiment_path()
    from verify_results import verify_all

    checker = verify_all(verbose=True)
    return 0 if not checker.failed else 1


def cmd_all(args: argparse.Namespace) -> int:
    rc = cmd_experiments(args)
    if rc != 0:
        return rc
    rc = cmd_report(args)
    if rc != 0:
        return rc
    return cmd_verify(args)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="dnalab", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    p_demo = sub.add_parser("demo", help="Run a quick in-silico store/fetch demo")
    p_demo.add_argument("--size", type=int, default=2048, help="Payload size in bytes (default: 2048)")
    p_demo.add_argument("--seed", type=int, default=42, help="Payload and channel base seed")
    p_demo.add_argument("--scheme", choices=("none", "xor", "fountain", "hybrid"), default="hybrid")
    p_demo.add_argument("--chunk-size", type=int, default=None, help="Optional chunk_size override")
    p_demo.add_argument("--persist-dir", default=None, help="Optional directory to persist the in-silico pool")
    p_demo.add_argument("--export-dir", default=None, help="Optional directory for FASTA and JSON exports")
    p_demo.set_defaults(func=cmd_demo)

    p_exp = sub.add_parser("experiments", help="Run the full experiment suite or selected experiments")
    p_exp.add_argument("--only", nargs="*", default=None, help="Experiment ids: exp1 ... exp7")
    p_exp.set_defaults(func=cmd_experiments)

    p_rep = sub.add_parser("report", help="Rebuild figures, report and result notes from saved results")
    p_rep.add_argument("--no-pdf", action="store_true", help="Skip PDF generation")
    p_rep.set_defaults(func=cmd_report)

    p_verify = sub.add_parser("verify", help="Cross-check results, figures and docs (read-only)")
    p_verify.set_defaults(func=cmd_verify)

    p_all = sub.add_parser("all", help="Run all experiments, rebuild figures/docs and verify")
    p_all.add_argument("--no-pdf", action="store_true", help="Skip PDF generation")
    p_all.set_defaults(func=cmd_all)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    started = time.perf_counter()
    rc = args.func(args)
    if args.command != "demo":
        print(f"\nCommand '{args.command}' finished in {time.perf_counter() - started:.2f} s")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
