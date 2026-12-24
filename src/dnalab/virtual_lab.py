"""Core of the DNA Storage Virtual Lab.

The lab is a thin, instrumented layer on top of OligoArk 0.6.0:

    store(payload) -> ArchiveConfig -> OligoArk archive_bytes() -> oligo pool
    fetch(object_id) -> indexed strand lookup -> seeded channel simulation
                     -> OligoArk recover_bytes()/recover_from_reads() -> SHA-256 gate

Every phase is timed with time.perf_counter().  Timings are wall-clock
measurements of this Python process; they are not physical DNA latencies.
"""

from __future__ import annotations

import hashlib
import json
import math
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from oligoark.archive import (
    ArchiveConfig,
    DNAArchive,
    archive_bytes,
    archive_statistics,
    recover_bytes,
    recover_from_reads,
)
from oligoark.reconstruct import GraphConsensusReconstructor, TraceConsensusReconstructor
from oligoark.simulator import SimulationConfig, simulate_channel

#: Ideal 2-bit/base encoding uses four nucleotides per byte.
IDEAL_BASES_PER_BYTE = 4

DEFAULT_SCHEMES = ("none", "xor", "fountain", "hybrid")


def deterministic_payload(size: int, seed: int = 0) -> bytes:
    """Return a reproducible pseudo-random payload of exactly ``size`` bytes."""
    if size < 0:
        raise ValueError("size must be non-negative")
    return hashlib.shake_256(f"dnalab-payload-v1:{seed}:{size}".encode()).digest(size)


@dataclass(frozen=True)
class LabSettings:
    """Default encoder settings shared by the lab and all experiments."""

    chunk_size: int = 96
    rs_nsym: int = 8
    parity_group_size: int = 8
    adaptive_masks: bool = True
    fountain_redundancy: float = 0.25
    fountain_seed: int = 1
    fountain_max_degree: int = 4
    min_gc_fraction: float = 0.35
    max_gc_fraction: float = 0.65
    max_homopolymer: int = 4
    mask_search_limit: int = 64


DEFAULT_SETTINGS = LabSettings()


def make_config(scheme: str = "xor", **overrides: Any) -> ArchiveConfig:
    """Build an OligoArk ``ArchiveConfig`` from lab defaults plus overrides.

    ``scheme`` selects the archive redundancy strategy: ``none``, ``xor``,
    ``fountain`` or ``hybrid``.  Keyword overrides are passed verbatim to
    ``ArchiveConfig`` (e.g. ``chunk_size=48``, ``rs_nsym=0``).
    """
    if scheme not in DEFAULT_SCHEMES:
        raise ValueError(f"scheme must be one of {DEFAULT_SCHEMES}")
    s = DEFAULT_SETTINGS
    params: dict[str, Any] = {
        "chunk_size": s.chunk_size,
        "rs_nsym": s.rs_nsym,
        "parity_group_size": s.parity_group_size,
        "adaptive_masks": s.adaptive_masks,
        "redundancy_scheme": scheme,
        "fountain_redundancy": s.fountain_redundancy,
        "fountain_seed": s.fountain_seed,
        "fountain_max_degree": s.fountain_max_degree,
        "min_gc_fraction": s.min_gc_fraction,
        "max_gc_fraction": s.max_gc_fraction,
        "max_homopolymer": s.max_homopolymer,
        "mask_search_limit": s.mask_search_limit,
    }
    params.update(overrides)
    return ArchiveConfig(**params)


def _overhead_ratio(encoded_nucleotides: int, payload_bytes: int) -> float:
    ideal = IDEAL_BASES_PER_BYTE * max(1, payload_bytes)
    return encoded_nucleotides / ideal


@dataclass
class PoolRecord:
    """One object held in the in-silico oligo pool."""

    object_id: str
    payload: bytes
    archive: DNAArchive
    config: ArchiveConfig
    payload_sha256: str
    encode_seconds: float
    write_seconds: float
    stats: dict[str, Any]
    stored_at: str

    @property
    def strands(self) -> list[str]:
        return self.archive.strands

    @property
    def strand_count(self) -> int:
        return len(self.archive.strands)

    @property
    def nucleotides(self) -> int:
        return sum(len(s) for s in self.archive.strands)

    def summary(self) -> dict[str, Any]:
        return {
            "object_id": self.object_id,
            "payload_bytes": len(self.payload),
            "payload_sha256": self.payload_sha256,
            "redundancy_scheme": self.config.redundancy_scheme,
            "strand_count": self.strand_count,
            "encoded_nucleotides": self.nucleotides,
            "overhead_ratio": round(_overhead_ratio(self.nucleotides, len(self.payload)), 4),
            "encode_seconds": self.encode_seconds,
            "write_seconds": self.write_seconds,
            "stored_at": self.stored_at,
            "stats": self.stats,
        }


@dataclass
class StoreResult:
    object_id: str
    payload_bytes: int
    encode_seconds: float
    pool_write_seconds: float
    store_seconds: float
    strand_count: int
    data_strands: int
    parity_strands: int
    fountain_strands: int
    encoded_nucleotides: int
    overhead_ratio: float
    logical_bits_per_nucleotide: float
    mean_gc_fraction: float
    min_gc_fraction: float
    max_gc_fraction: float
    max_homopolymer: int
    constraint_pass_rate: float
    redundancy_scheme: str
    payload_sha256: str
    verified: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class FetchResult:
    object_id: str
    recovered: bool
    verified_sha256: bool
    error: str | None
    lookup_seconds: float
    read_simulation_seconds: float
    decode_seconds: float
    total_seconds: float
    read_count: int
    input_strands: int
    reconstructor: str | None
    graph_reconstruction_used: bool
    consensus_reads: int
    payload_sha256: str | None
    payload_bytes: int
    payload: bytes | None = field(default=None, repr=False, compare=False)
    recovery_report: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data.pop("payload", None)
        return data


class VirtualLab:
    """An in-silico DNA archive with indexed store / fetch / decode operations."""

    def __init__(self, persist_dir: str | Path | None = None) -> None:
        self.objects: dict[str, PoolRecord] = {}
        self.persist_dir = Path(persist_dir) if persist_dir is not None else None
        if self.persist_dir is not None:
            (self.persist_dir / "pool").mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------ store
    def store(
        self,
        data: bytes,
        object_id: str | None = None,
        config: ArchiveConfig | None = None,
        scheme: str = "xor",
    ) -> StoreResult:
        """Encode ``data`` as DNA strands and register them in the oligo pool.

        Measured phases:
          * ``encode_seconds``     -- OligoArk ``archive_bytes`` (framing, RS, masks, redundancy)
          * ``pool_write_seconds`` -- pool registration and optional JSON persistence
        """
        if not isinstance(data, (bytes, bytearray)):
            raise TypeError("data must be bytes or bytearray")
        payload = bytes(data)
        if object_id is None:
            n = 1
            while f"obj-{n:04d}" in self.objects:
                n += 1
            object_id = f"obj-{n:04d}"
        if object_id in self.objects:
            raise ValueError(f"object_id already exists: {object_id}")
        cfg = config or make_config(scheme=scheme)

        t0 = time.perf_counter()
        archive = archive_bytes(payload, cfg)
        encode_seconds = time.perf_counter() - t0

        w0 = time.perf_counter()
        stats_obj = archive_statistics(archive)
        stats = stats_obj.to_dict()
        sha = hashlib.sha256(payload).hexdigest()
        record = PoolRecord(
            object_id=object_id,
            payload=payload,
            archive=archive,
            config=cfg,
            payload_sha256=sha,
            encode_seconds=encode_seconds,
            write_seconds=0.0,
            stats=stats,
            stored_at=time.strftime("%Y-%m-%dT%H:%M:%S"),
        )
        self.objects[object_id] = record
        if self.persist_dir is not None:
            self._persist_record(record)
        write_seconds = time.perf_counter() - w0
        record.write_seconds = write_seconds

        nucleotides = sum(len(s) for s in archive.strands)
        stored_sha = str(archive.metadata.get("sha256", ""))
        return StoreResult(
            object_id=object_id,
            payload_bytes=len(payload),
            encode_seconds=round(encode_seconds, 8),
            pool_write_seconds=round(write_seconds, 8),
            store_seconds=round(encode_seconds + write_seconds, 8),
            strand_count=len(archive.strands),
            data_strands=int(archive.metadata.get("data_strands", 0)),
            parity_strands=int(archive.metadata.get("parity_strands", 0)),
            fountain_strands=int(archive.metadata.get("fountain_strands", 0)),
            encoded_nucleotides=nucleotides,
            overhead_ratio=round(_overhead_ratio(nucleotides, len(payload)), 6),
            logical_bits_per_nucleotide=float(stats.get("logical_bits_per_nucleotide", 0.0)),
            mean_gc_fraction=float(stats.get("mean_gc_fraction", 0.0)),
            min_gc_fraction=float(stats.get("min_gc_fraction", 0.0)),
            max_gc_fraction=float(stats.get("max_gc_fraction", 0.0)),
            max_homopolymer=int(stats.get("max_homopolymer", 0)),
            constraint_pass_rate=float(stats.get("constraint_pass_rate", 0.0)),
            redundancy_scheme=cfg.redundancy_scheme,
            payload_sha256=sha,
            verified=(stored_sha == sha),
        )

    def _persist_record(self, record: PoolRecord) -> None:
        assert self.persist_dir is not None
        pool_dir = self.persist_dir / "pool"
        (pool_dir / f"{record.object_id}.json").write_text(record.archive.to_json(), encoding="utf-8")
        index_path = self.persist_dir / "index.json"
        index = {k: v.summary() for k, v in self.objects.items()}
        index_path.write_text(json.dumps(index, indent=2), encoding="utf-8")

    # ------------------------------------------------------------------ fetch
    def _decode(
        self,
        record: PoolRecord,
        reads: list[str],
        decode: str,
        threshold: float,
    ) -> tuple[bytes | None, str | None, bool, int, dict[str, Any] | None]:
        """Return (payload, label, graph_used, consensus_reads, report)."""
        archive = record.archive
        if decode == "direct":
            try:
                payload = recover_bytes(archive, reads)
                return payload, "direct", False, 0, None
            except ValueError as exc:
                return None, "direct", False, 0, {"error": str(exc)}

        if decode == "auto":
            reconstructor = None
            label = "auto(graph-default)"
            try:
                payload, report = recover_from_reads(
                    archive, reads, similarity_threshold=threshold, reconstructor=reconstructor
                )
                return (
                    payload,
                    report.reconstruction_strategy or "direct",
                    report.graph_reconstruction_used,
                    report.consensus_reads,
                    report.to_dict(),
                )
            except ValueError as exc:
                return None, "auto(graph-default)", False, 0, {"error": str(exc)}

        if decode == "medoid":
            reconstructor = GraphConsensusReconstructor(threshold=threshold, consensus_mode="medoid")
            label = "graph+medoid"
        elif decode == "alignment":
            reconstructor = GraphConsensusReconstructor(threshold=threshold, consensus_mode="alignment")
            label = "graph+alignment"
        elif decode == "trace":
            thresholds = (
                min(0.99, threshold + 0.04),
                threshold,
                max(0.0, threshold - 0.04),
            )
            reconstructor = TraceConsensusReconstructor(thresholds=thresholds)
            label = "graph+trace"
        else:
            raise ValueError("decode must be one of direct, auto, medoid, alignment, trace")

        try:
            payload, report = recover_from_reads(
                archive, reads, similarity_threshold=threshold, reconstructor=reconstructor
            )
            return (
                payload,
                report.reconstruction_strategy or label,
                report.graph_reconstruction_used,
                report.consensus_reads,
                report.to_dict(),
            )
        except ValueError as exc:
            return None, label, False, 0, {"error": str(exc)}

    def fetch(
        self,
        object_id: str,
        channel: SimulationConfig | None = None,
        decode: str = "direct",
        threshold: float = 0.90,
    ) -> FetchResult:
        """Random-access fetch: look up one object, simulate reads, decode and verify."""
        channel = channel or SimulationConfig(seed=1)
        t0 = time.perf_counter()
        record = self.objects[object_id]
        strands = list(record.archive.strands)  # only this object's oligos are retrieved
        lookup_seconds = time.perf_counter() - t0

        r0 = time.perf_counter()
        reads = simulate_channel(strands, channel)
        read_seconds = time.perf_counter() - r0

        d0 = time.perf_counter()
        payload, label, graph_used, consensus_reads, report = self._decode(
            record, reads, decode, threshold
        )
        decode_seconds = time.perf_counter() - d0

        ok = False
        if payload is not None:
            digest = hashlib.sha256(payload).hexdigest()
            ok = digest == record.payload_sha256 and payload == record.payload
        total = lookup_seconds + read_seconds + decode_seconds
        return FetchResult(
            object_id=object_id,
            recovered=ok,
            verified_sha256=ok,
            error=None if ok else str((report or {}).get("error", "SHA-256 verification failed")),
            lookup_seconds=round(lookup_seconds, 8),
            read_simulation_seconds=round(read_seconds, 8),
            decode_seconds=round(decode_seconds, 8),
            total_seconds=round(total, 8),
            read_count=len(reads),
            input_strands=len(strands),
            reconstructor=label,
            graph_reconstruction_used=graph_used,
            consensus_reads=consensus_reads,
            payload_sha256=hashlib.sha256(payload).hexdigest() if payload is not None else None,
            payload_bytes=len(payload) if payload is not None else 0,
            payload=payload if ok else None,
            recovery_report=report,
        )

    def fetch_all(
        self,
        channel: SimulationConfig | None = None,
        decode: str = "direct",
        channel_seed: int = 1,
    ) -> tuple[int, float, int]:
        """Naive full-pool decode baseline: fetch every object sequentially.

        Returns (success_count, total_seconds, total_reads). Each object gets a
        deterministic per-object seed when ``channel.seed`` is reused.
        """
        base = channel or SimulationConfig(seed=channel_seed)
        start = time.perf_counter()
        successes = 0
        reads = 0
        for idx, oid in enumerate(self.objects):
            cfg = SimulationConfig(
                substitution_rate=base.substitution_rate,
                insertion_rate=base.insertion_rate,
                deletion_rate=base.deletion_rate,
                dropout_rate=base.dropout_rate,
                duplicate_rate=base.duplicate_rate,
                copies_per_strand=base.copies_per_strand,
                seed=base.seed + idx,
            )
            res = self.fetch(oid, cfg, decode=decode)
            successes += int(res.recovered)
            reads += res.read_count
        return successes, time.perf_counter() - start, reads

    # ------------------------------------------------------------------ misc
    def get(self, object_id: str) -> PoolRecord:
        return self.objects[object_id]

    def remove(self, object_id: str) -> None:
        self.objects.pop(object_id, None)
        if self.persist_dir is not None:
            p = self.persist_dir / "pool" / f"{object_id}.json"
            if p.exists():
                p.unlink()

    def list_objects(self) -> list[dict[str, Any]]:
        return [r.summary() for r in self.objects.values()]

    def pool_stats(self) -> dict[str, Any]:
        records = list(self.objects.values())
        return {
            "objects": len(records),
            "total_payload_bytes": sum(len(r.payload) for r in records),
            "total_strands": sum(r.strand_count for r in records),
            "total_nucleotides": sum(r.nucleotides for r in records),
        }

    def export_fasta(self, object_id: str, path: str | Path, wrap: int = 80) -> Path:
        record = self.objects[object_id]
        out: list[str] = []
        for idx, strand in enumerate(record.strands):
            kind = "data"
            if idx >= int(record.archive.metadata.get("data_strands", 0)):
                kind = "parity/fountain"
            out.append(f">obj={object_id} strand={idx} kind={kind} len={len(strand)}")
            for i in range(0, len(strand), wrap):
                out.append(strand[i : i + wrap])
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("\n".join(out) + "\n", encoding="utf-8")
        return p
