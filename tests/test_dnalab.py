"""Fast unit tests for the DNA Storage Virtual Lab.

Run from the repository root with:
    python -m unittest discover -s tests -v

The tests need only OligoArk (see requirements.txt); they do not touch the
saved results in results/ or the generated documents in docs/.
"""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / ".pydeps", ROOT / "src"):
    if _p.is_dir() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from dnalab import VirtualLab, deterministic_payload, make_config  # noqa: E402
from dnalab.metrics import mean, median, percentile, summarize, wilson_interval  # noqa: E402
from oligoark.simulator import SimulationConfig  # noqa: E402


class MetricsTests(unittest.TestCase):
    def test_wilson_endpoints(self) -> None:
        lo, hi = wilson_interval(12, 12)
        self.assertAlmostEqual(lo, 0.7575, places=4)
        self.assertEqual(hi, 1.0)
        lo, hi = wilson_interval(0, 12)
        self.assertAlmostEqual(lo, 0.0, places=12)
        self.assertAlmostEqual(hi, 0.2425, places=4)
        self.assertEqual(wilson_interval(0, 0), (0.0, 0.0))

    def test_descriptive_helpers(self) -> None:
        vals = [1.0, 2.0, 3.0, 4.0]
        self.assertEqual(median(vals), 2.5)
        self.assertEqual(mean(vals), 2.5)
        self.assertEqual(percentile(vals, 50), 2.5)
        self.assertEqual(percentile(vals, 0), 1.0)
        self.assertEqual(percentile(vals, 100), 4.0)
        s = summarize(vals)
        self.assertEqual(s["n"], 4)
        self.assertEqual(s["min"], 1.0)
        self.assertEqual(s["max"], 4.0)


class PayloadAndConfigTests(unittest.TestCase):
    def test_payload_is_deterministic_and_exact_length(self) -> None:
        a = deterministic_payload(257, seed=11)
        b = deterministic_payload(257, seed=11)
        c = deterministic_payload(257, seed=12)
        self.assertEqual(len(a), 257)
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)
        self.assertEqual(len(deterministic_payload(0, seed=1)), 0)
        with self.assertRaises(ValueError):
            deterministic_payload(-1)

    def test_make_config_schemes_and_validation(self) -> None:
        for scheme in ("none", "xor", "fountain", "hybrid"):
            cfg = make_config(scheme)
            self.assertEqual(cfg.redundancy_scheme, scheme)
        custom = make_config("xor", chunk_size=48, rs_nsym=16)
        self.assertEqual(custom.chunk_size, 48)
        self.assertEqual(custom.rs_nsym, 16)
        with self.assertRaises(ValueError):
            make_config("not-a-scheme")


class VirtualLabTests(unittest.TestCase):
    def test_clean_roundtrip_for_all_schemes(self) -> None:
        payload = deterministic_payload(256, seed=5)
        expected_sha = hashlib.sha256(payload).hexdigest()
        for scheme in ("none", "xor", "fountain", "hybrid"):
            with self.subTest(scheme=scheme):
                lab = VirtualLab()
                stored = lab.store(payload, f"obj-{scheme}", config=make_config(scheme))
                self.assertTrue(stored.verified)
                self.assertEqual(stored.payload_sha256, expected_sha)
                self.assertEqual(stored.constraint_pass_rate, 1.0)
                self.assertLessEqual(stored.max_homopolymer, 4)
                res = lab.fetch(f"obj-{scheme}", SimulationConfig(seed=1), decode="direct")
                self.assertTrue(res.recovered)
                self.assertTrue(res.verified_sha256)
                self.assertEqual(res.payload, payload)
                self.assertAlmostEqual(
                    res.read_simulation_seconds + res.decode_seconds + res.lookup_seconds,
                    res.total_seconds,
                    places=6,
                )

    def test_failure_never_returns_unverified_payload(self) -> None:
        payload = deterministic_payload(1024, seed=9)
        lab = VirtualLab()
        lab.store(payload, "noisy", config=make_config("none"))
        channel = SimulationConfig(seed=7, dropout_rate=0.25, substitution_rate=0.01)
        res = lab.fetch("noisy", channel, decode="direct")
        self.assertEqual(res.recovered, res.verified_sha256)
        if not res.recovered:
            self.assertIsNone(res.payload)
            self.assertTrue(res.error)

    def test_duplicate_id_rejected_and_invalid_decode_rejected(self) -> None:
        lab = VirtualLab()
        lab.store(b"payload", "x", config=make_config("xor", chunk_size=48, rs_nsym=0))
        with self.assertRaises(ValueError):
            lab.store(b"other", "x")
        with self.assertRaises(ValueError):
            lab.fetch("x", SimulationConfig(seed=1), decode="bogus")

    def test_export_and_persistence(self) -> None:
        payload = deterministic_payload(128, seed=3)
        with tempfile.TemporaryDirectory() as tmp:
            lab = VirtualLab(persist_dir=tmp)
            lab.store(payload, "kept", config=make_config("xor", chunk_size=48, rs_nsym=0))
            index = json.loads((Path(tmp) / "index.json").read_text(encoding="utf-8"))
            self.assertIn("kept", index)
            self.assertTrue((Path(tmp) / "pool" / "kept.json").is_file())
            fasta = lab.export_fasta("kept", Path(tmp) / "kept.fasta")
            text = fasta.read_text(encoding="utf-8")
            self.assertTrue(text.startswith(">obj=kept "))
            self.assertIn("ACGT", text)
            summary = lab.get("kept").summary()
            self.assertEqual(summary["payload_bytes"], 128)
            self.assertEqual(summary["payload_sha256"], hashlib.sha256(payload).hexdigest())


if __name__ == "__main__":
    unittest.main(verbosity=2)
