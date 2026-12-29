# DNA Storage Virtual Lab

### A reproducible in-silico testbed for DNA data storage on OligoArk 0.6.0

**Author:** muhammadumerm95-droid  
**Repository:** https://github.com/muhammadumerm95-droid/dna-storage-virtual-lab  
**Release v1.0.0:** https://github.com/muhammadumerm95-droid/dna-storage-virtual-lab/releases/tag/v1.0.0  
**Date:** December 2026

---

## What it is

A pure-software DNA data-storage laboratory. It encodes bytes into sequence-constrained DNA
strands, stores archives in an indexed oligo pool, simulates a noisy sequencing channel,
fetches one chosen object, and decodes it with direct or graph-consensus methods. A recovery
is counted **only** when the decoded bytes equal the original payload and their SHA-256
digest matches.

**Engine:** OligoArk 0.6.0 (MIT) for framing, Reed-Solomon, adaptive masks, XOR/fountain/hybrid
redundancy, channel simulation, consensus reconstructors and the codec optimizer.  
**This project:** indexed virtual pool, random-access fetch path, SHA-256 gate, timing and
statistics, seven experiments, 14 SVG figures, report, CLI, 1,948-check verifier, 8 unit tests,
CI workflow and release.

---

## What was measured (seven experiments)

| ID | Question | Headline result (in-silico) |
| :--- | :--- | :--- |
| E1 | Encode scaling, overhead, sequence quality | 64 KiB: 13.62 s (none, 1.281x) to 18.42 s (hybrid, 1.764x); all 20 size-scheme cells met constraints and cleanly recovered |
| E2 | Noise tolerance and read coverage | 1.0% substitution: 0/12 for all schemes (rs=8); 15% dropout: XOR and hybrid 4/12, none/fountain 0/12; 8 copies did not fix dropout |
| E3 | Direct vs consensus decoding | Direct 0/5, medoid 2/5, auto/alignment/trace 5/5; consensus costs hundreds-thousands of ms |
| E4 | Fetch latency and random access | 2.56 ms (256 B) to 503.84 ms (64 KiB); targeted fetch 30.5 ms vs 341.8 ms full scan = 11.2x (software index only) |
| E5 | Redundancy parameter sweeps | 0.8% sub: rs=24 -> 12/12 at 1.462x; 12% dropout: hybrid g4+f0.5 -> 12/12 at 2.371x; fountain 2.0 -> 12/12 at 3.933x |
| E6 | Held-out codec optimizer | Mild: default XOR 6/6 at 1.44x beats optimizer 6/6 at 2.23x on cost; moderate: optimizer 6/6 vs default 5/6; dropout-heavy: optimizer 6/6 at 1.60x |
| E7 | Mask-search budget | Masks off / limit 8: 0/5; limits 16-256: 5/5; median encode 0.065 s (limit 16) to 0.915 s (limit 256) |

**Reproducibility:** recorded suite wall time 355 s of experiment time; deterministic counts
for fixed seeds; 1,948/1,948 verifier checks; GitHub Actions green (Python 3.12).

---

## Honest scope and limitations

- **No wet-lab work:** no DNA synthesis, storage, PCR or sequencing. All results are simulated.
- **Small samples:** 12 seeds/cell (E2, E5), 6 held-out seeds (E6), 5 payloads (E7), 2
  replicates plus 1 simulated set (E3). Wilson intervals are wide; small differences are not
  statistically settled.
- **Simple channel:** independent per-base substitutions/indels plus whole-strand dropout;
  no PCR bias, burst errors or length-dependent loss.
- **Software retrieval:** the 11.2x random-access result is a Python dictionary lookup, not a
  model of primer hybridisation.
- **Single implementation and machine:** timing is pure-Python single-threaded and varies
  with load. The work does not introduce a new codec or theorem.
- **Not a finished MSc thesis or peer-reviewed paper:** it is a reproducible pilot/testbed.

---

## Possible MSc directions

1. **A - Benchmarks and codec selection (software-only, most feasible):** pre-registered
   study with 50-200 seeds/cell, multiple payload classes, realistic channel variants, strong
   baselines and a simple selection rule.
2. **B - Simulation-to-wet-lab validation (needs a lab):** calibrate the simulator to public
   sequencing data and/or design a small pool experiment with a lab partner.
3. **C - Retrieval and systems (software-only):** primer/address model with mismatch and
   dropout, pool scaling to hundreds/thousands of objects, index-loss recovery, cost model.

**Ask:** Is one of these directions a fit for your group, and would you be able to supervise
an MSc project starting [term/year]? I would welcome a 15-minute online meeting.
