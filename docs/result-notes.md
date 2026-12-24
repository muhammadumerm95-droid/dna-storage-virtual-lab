# DNA Storage Virtual Lab - Result Notes

Generated from `results/*.json` after the latest experiment run (2026-12-25T04:04:37+0500). These notes are a compact companion to the journal-style report (`docs/report.md`). All results are simulated software measurements on OligoArk; no wet-lab work was performed.

## Headline numbers

- **Encode (64 KiB, default codec):** none 13.62 s (1.28x overhead), XOR 14.89 s (1.44x), fountain 16.20 s (1.60x), hybrid 18.42 s (1.76x). All 20 size-scheme cells satisfied GC 0.35-0.65 / homopolymer <= 4 and passed clean SHA-256 round-trip.
- **Clean fetch latency:** 2.56 ms at 256 B, 7.37 ms at 1 KiB, 28.66 ms at 4 KiB, 112.30 ms at 16 KiB and 503.84 ms at 64 KiB. Decode share about 61%; total throughput 127.1 KiB/s.
- **Random access:** one targeted 4 KiB object took 30.5 ms on average versus 341.8 ms for a sequential scan of 12 objects (11.2x).
- **Noise panel (2 KiB, 12 seeds/cell):** clean 12/12 for all schemes. At 15% dropout: none 0/12, XOR 4/12, fountain 0/12, hybrid 4/12. At 10% dropout + 0.5% substitution: none 0/12, XOR 3/12, fountain 1/12, hybrid 7/12. At 1.0% substitution all schemes 0/12.
- **Read coverage:** under 20% dropout + 0.5% substitution, copies 1/2/4/8 gave none 0/0/0/0, fountain 0/0/0/0, XOR 0/0/4/2 and hybrid 3/2/5/4 of 12. Coverage does not replace erasure coding.
- **Consensus rescue:** direct decoding recovered 0/2 controlled substitution, 0/2 controlled indel and 0/1 channel-simulated indel sets. Auto, alignment and trace recovered all five; medoid recovered the two substitution sets but failed both indel sets.
- **Redundancy sweep (1 KiB, 12 seeds/cell):** under 0.8% substitution, RS 0/4/8 all 0/12, RS 16 9/12, RS 24 and 32 12/12. Under 12% dropout, XOR group 2 gave 10/12 (2.01x overhead), group 8 gave 6/12 (1.53x); fountain 0.25 gave 4/12 (1.65x), fountain 2.0 gave 12/12 (3.93x); hybrid group 4 + fountain 0.5 gave 12/12 at 2.37x overhead.
- **Held-out optimizer (768 B, 6 evaluation seeds):** mild 6/6 default vs 6/6 optimizer (overhead 1.44x vs 2.23x); moderate 5/6 default vs 6/6 optimizer; dropout-heavy 5/6 default vs 6/6 optimizer (1.60x vs robust fixed 3.55x overhead).
- **Mask budget (5 random 1 KiB payloads):** masks off 0/5; limits 8/16/32/64/128/256 gave 0/5, 5/5, 5/5, 5/5, 5/5 and 5/5. Median encode time on success rose from 0.065 s at limit 16 to 0.915 s at limit 256.

## Experiment notes

### E1 - Encoding and store profile (`results/exp1_encoding_profile.json`)

**What was measured.** Payloads of 256 B, 1 KiB, 4 KiB, 16 KiB and 64 KiB were encoded with default settings for four schemes: none, XOR parity (group 8), fountain (0.25x) and hybrid (group 8 + 0.25x fountain). Repeats: 3 for 256 B-4 KiB, 2 for 16 KiB, 1 for 64 KiB. Each archive was fetched once on a clean channel.

**Reading the numbers.** Encode time scaled linearly; 64 KiB took 13.62-18.42 s depending on scheme. Overhead converges with size: at 64 KiB the four schemes were none 1.28x, xor 1.44x, fountain 1.60x, hybrid 1.76x. The ideal 2-bit/base encoding (4 nt/byte) is never reached because every strand carries frame headers, CRC, RS parity and, for hybrid, two layers of redundancy. For small payloads rounding up to whole chunks and frames makes overhead larger (256 B: 1.32x-2.28x). Every successful archive passed the GC/homopolymer constraints and clean SHA-256 verification.

**Caveats.** Only one 64 KiB payload was encoded per scheme, so timing has no spread at that size. Throughput numbers reflect pure-Python overhead and mask search, not a hardware codec.

**Files.** Raw rows and summaries: `results/exp1_encoding_profile_rows.csv`, `results/exp1_encoding_profile_summary.csv`; figures `figures/fig1_encode_time.svg`, `figures/fig1_overhead.svg`.

### E2 - Noise tolerance and read coverage (`results/exp2_noise_tolerance.json`)

**What was measured.** A 2 KiB payload was stored under each scheme and fetched with 12 channel seeds (101-112) for each of nine conditions: clean, 5/10/15% dropout, 0.2/0.5/1.0% substitution, 10% dropout + 0.5% substitution and 20% dropout + 0.5% substitution. A coverage sub-study repeated the hardest mixed condition with copies_per_strand 1, 2, 4 and 8. All decoding was direct (`recover_bytes`).

**Main numerical pattern.**

| Scheme | Clean | Dropout 5% | Dropout 10% | Dropout 15% | Sub 0.2% | Sub 0.5% | Sub 1.0% | Drop 10% + sub 0.5% | Drop 20% + sub 0.5% |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| None | 12/12 | 3/12 | 2/12 | 0/12 | 11/12 | 2/12 | 0/12 | 0/12 | 0/12 |
| XOR parity | 12/12 | 10/12 | 7/12 | 4/12 | 12/12 | 8/12 | 0/12 | 3/12 | 0/12 |
| Fountain | 12/12 | 7/12 | 3/12 | 0/12 | 12/12 | 4/12 | 0/12 | 1/12 | 0/12 |
| Hybrid | 12/12 | 11/12 | 9/12 | 4/12 | 12/12 | 9/12 | 0/12 | 7/12 | 3/12 |

**Decode time.** Noise increases decode cost even when the trial eventually fails (RS/ECC work plus failed verification). XOR median decode times were:

| Condition | Recovered | Median decode (ms) | Mean total (ms) | Mean reads |
| :--- | ---: | ---: | ---: | ---: |
| Clean | 12/12 | 9.23 | 15.42 | 25.0 |
| Dropout 10% | 7/12 | 8.00 | 13.66 | 23.0 |
| Dropout 15% | 4/12 | 8.24 | 13.30 | 21.0 |
| Sub 0.2% | 12/12 | 13.59 | 23.31 | 25.0 |
| Sub 0.5% | 8/12 | 71.10 | 86.27 | 25.0 |
| Sub 1.0% | 0/12 | 375.38 | 405.26 | 25.0 |
| Drop 10% + sub 0.5% | 3/12 | 69.95 | 74.41 | 22.9 |
| Drop 20% + sub 0.5% | 0/12 | 40.71 | 55.81 | 20.2 |

**Coverage sub-study.**

| Scheme | 1 copy | 2 copies | 4 copies | 8 copies |
| :--- | :---: | :---: | :---: | :---: |
| None | 0/12 | 0/12 | 0/12 | 0/12 |
| XOR parity | 0/12 | 0/12 | 4/12 | 2/12 |
| Fountain | 0/12 | 0/12 | 0/12 | 0/12 |
| Hybrid | 3/12 | 2/12 | 5/12 | 4/12 |

**Reading the numbers.** (i) Inner RS protects per-strand payloads against substitutions, but at 1.0% substitution the load exceeds what rs=8 can correct, so all schemes fail. (ii) Under whole-strand dropout only outer erasure codes (XOR groups, fountain symbols) can recover missing chunks; none and fountain-with-0.25-redundancy collapse at 15% dropout. (iii) Hybrid is the most forgiving (or tied) scheme in every noisy cell at the cost of the largest archive. (iv) Additional read copies help only when a strand is still present; in this simulator dropout removes all copies at once. (v) With 12 seeds per cell, a 1-2 trial difference is within noise; treat the heatmap as a qualitative map of failure mechanisms.

**Caveat on coverage coupling.** Changing `copies_per_strand` changes how many RNG draws occur per strand, so different copy counts are not paired on the same dropout realization. The drop from XOR 4/12 at 4 copies to 2/12 at 8 copies should not be interpreted as 'more copies hurt'.

**Files.** `results/exp2_noise_tolerance_rows.csv`, `exp2_noise_tolerance_coverage_rows.csv`, `exp2_noise_tolerance_summary.csv`, `exp2_noise_tolerance_coverage_summary.csv`; figures `figures/fig2_noise_heatmap.svg`, `figures/fig2_coverage.svg`.

### E3 - Consensus reconstruction (`results/exp3_reconstruction.json`)

**What was measured.** A 48-byte single-strand archive (`chunk_size=48`, `rs_nsym=0`, scheme `none`, mask limit 128) was read in three settings: controlled substitutions (6 reads x 3 substitutions, 2 payload replicates), controlled indels (8 reads x 1 insertion + 1 deletion, 2 replicates) and a channel-simulated indel set (seed 121, sub 0.05%, ins/del 0.15% each, 6 copies). Five decoding modes were applied to identical reads: direct, auto (`recover_from_reads` default), medoid, alignment and trace; threshold 0.90.

| Case | Decode mode | Recovered | Mean runtime (ms) | Consensus reads | Graph edges |
| :--- | :--- | ---: | ---: | ---: | ---: |
| Controlled substitution | Direct (no consensus) | 0/2 | 32 | 0.0 | 0 |
| Controlled substitution | Auto (default graph) | 2/2 | 1098 | 1.0 | 15 |
| Controlled substitution | Graph + medoid | 2/2 | 856 | 1.0 | 15 |
| Controlled substitution | Graph + alignment | 2/2 | 1051 | 1.0 | 15 |
| Controlled substitution | Graph + trace | 2/2 | 2641 | 1.0 | 15 |
| Controlled indel | Direct (no consensus) | 0/2 | 46 | 0.0 | 0 |
| Controlled indel | Auto (default graph) | 2/2 | 1805 | 1.0 | 28 |
| Controlled indel | Graph + medoid | 0/2 | 1539 | 1.0 | 28 |
| Controlled indel | Graph + alignment | 2/2 | 1839 | 1.0 | 28 |
| Controlled indel | Graph + trace | 2/2 | 4383 | 2.0 | 28 |
| Channel-simulated indel | Direct (no consensus) | 0/1 | 6 | 0.0 | 0 |
| Channel-simulated indel | Auto (default graph) | 1/1 | 1345 | 1.0 | 15 |
| Channel-simulated indel | Graph + medoid | 0/1 | 967 | 1.0 | 15 |
| Channel-simulated indel | Graph + alignment | 1/1 | 1199 | 1.0 | 15 |
| Channel-simulated indel | Graph + trace | 1/1 | 3294 | 2.0 | 15 |

**Reading the numbers.** Every controlled case was built so no individual read was error-free and direct decoding therefore failed. Medoid consensus returned a representative read from each cluster and handled substitution-only damage, but could not fix the length differences caused by indels. Alignment consensus built a corrected sequence and recovered all five read sets; trace consensus also recovered all five, producing 1-2 consensus reads per cluster and costing noticeably more time. Auto uses OligoArk's default graph reconstructor and matched alignment here.

**Caveats.** These are controlled demonstrations on single-strand archives, not population-level estimates. Runtime scales with the number of reads squared for all-pairs distance calculations; a production decoder would need indexing, native acceleration or cluster sampling for many reads.

**Files.** `results/exp3_reconstruction_rows.csv`, `exp3_reconstruction_summary.csv`; figures `figures/fig3_reconstruction_recovery.svg`, `figures/fig3_reconstruction_runtime.svg`.

### E4 - Fetch latency and random access (`results/exp4_fetch_latency.json`)

**What was measured.** (A) 256 B to 64 KiB default XOR archives were fetched on a clean channel with 2-5 repeats, recording lookup, read simulation, decode and total time. (B) A pool of 12 distinct 4 KiB objects was stored and each targeted fetch was timed; a sequential decode of the full pool (`fetch_all`) was timed for comparison.

| Payload (B) | Strands | Lookup (ms) | Read sim (ms) | Decode (ms) | Total (ms) | Decode share | Total KiB/s | Decode KiB/s |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 256 | 4 | 0.001 | 1.00 | 1.55 | 2.56 | 61% | 97.6 | 161.2 |
| 1,024 | 13 | 0.001 | 2.97 | 4.40 | 7.37 | 60% | 135.7 | 227.3 |
| 4,096 | 49 | 0.002 | 12.03 | 16.63 | 28.66 | 58% | 139.6 | 240.6 |
| 16,384 | 193 | 0.003 | 45.42 | 66.35 | 112.30 | 59% | 142.5 | 241.2 |
| 65,536 | 769 | 0.007 | 195.51 | 308.32 | 503.84 | 61% | 127.1 | 207.6 |

**Pool result.** 12 objects x 4 KiB, 49 strands each. Targeted fetches succeeded 12/12 with mean 30.49 ms (median 29.64 ms). Full sequential scan succeeded 12/12 in 341.79 ms using 588 reads, a speed-up of 11.21x over a single targeted fetch.

**Reading the numbers.** Fetch latency is linear in payload size. Lookup is trivial because the pool is a Python dictionary keyed by object id. Read simulation and decode split roughly 40/60 of fetch time. Targeted fetch is O(size of target object), while a naive full-pool scan is O(number of objects x object size); the simulation's indexed access is an upper bound for software retrieval and does not include physical primer search or hybridisation biases.

**Files.** `results/exp4_fetch_latency_rows.csv`, `exp4_fetch_latency_summary.csv`, `exp4_fetch_latency_pool_rows.csv`; figures `figures/fig4_fetch_latency.svg`, `figures/fig4_random_access.svg`.

### E5 - Redundancy sweeps (`results/exp5_redundancy_sweep.json`)

**What was measured.** A 1 KiB payload was stored under 22 configurations and evaluated with 12 seeds (301-312) under a targeted channel: RS sweep (scheme none, rs 0-32) under 0.8% substitution, and erasure configurations under 12% whole-strand dropout. Direct decoding throughout.

| Config | Family | Channel | Overhead | Strands | Recovered | 95% CI | Encode (s) |
| :--- | :--- | :--- | ---: | ---: | :---: | :---: | ---: |
| rs-0 | rs_sweep | sub_0.8pct | 1.204 | 11 | 0/12 (0%) | 0-24% | 0.200 |
| rs-4 | rs_sweep | sub_0.8pct | 1.247 | 11 | 0/12 (0%) | 0-24% | 0.194 |
| rs-8 | rs_sweep | sub_0.8pct | 1.290 | 11 | 0/12 (0%) | 0-24% | 0.235 |
| rs-16 | rs_sweep | sub_0.8pct | 1.376 | 11 | 9/12 (75%) | 47-91% | 0.228 |
| rs-24 | rs_sweep | sub_0.8pct | 1.462 | 11 | 12/12 (100%) | 76-100% | 0.239 |
| rs-32 | rs_sweep | sub_0.8pct | 1.548 | 11 | 12/12 (100%) | 76-100% | 0.243 |
| xor-g2 | parity_group_sweep | dropout_12pct | 2.011 | 17 | 10/12 (83%) | 55-95% | 0.314 |
| xor-g3 | parity_group_sweep | dropout_12pct | 1.771 | 15 | 7/12 (58%) | 32-81% | 0.275 |
| xor-g4 | parity_group_sweep | dropout_12pct | 1.650 | 14 | 7/12 (58%) | 32-81% | 0.272 |
| xor-g6 | parity_group_sweep | dropout_12pct | 1.530 | 13 | 6/12 (50%) | 25-75% | 0.244 |
| xor-g8 | parity_group_sweep | dropout_12pct | 1.530 | 13 | 6/12 (50%) | 25-75% | 0.265 |
| xor-g12 | parity_group_sweep | dropout_12pct | 1.410 | 12 | 4/12 (33%) | 14-61% | 0.225 |
| fountain-0.25 | fountain_sweep | dropout_12pct | 1.650 | 14 | 4/12 (33%) | 14-61% | 0.260 |
| fountain-0.5 | fountain_sweep | dropout_12pct | 2.011 | 17 | 6/12 (50%) | 25-75% | 0.322 |
| fountain-1 | fountain_sweep | dropout_12pct | 2.611 | 22 | 10/12 (83%) | 55-95% | 0.446 |
| fountain-2 | fountain_sweep | dropout_12pct | 3.933 | 33 | 12/12 (100%) | 76-100% | 0.755 |
| fountain-3 | fountain_sweep | dropout_12pct | 5.254 | 44 | 12/12 (100%) | 76-100% | 0.929 |
| hybrid-g3-f1 | hybrid_combo | dropout_12pct | 3.092 | 26 | 11/12 (92%) | 65-99% | 0.544 |
| hybrid-g4-f0.5 | hybrid_combo | dropout_12pct | 2.371 | 20 | 12/12 (100%) | 76-100% | 0.445 |
| hybrid-g6-f1 | hybrid_combo | dropout_12pct | 2.852 | 24 | 12/12 (100%) | 76-100% | 0.501 |
| default-sub_0.8pct | baseline | sub_0.8pct | 1.530 | 13 | 0/12 (0%) | 0-24% | 0.265 |
| default-dropout_12pct | baseline | dropout_12pct | 1.530 | 13 | 6/12 (50%) | 25-75% | 0.265 |

**Reading the numbers.** RS parity exhibits a threshold: below rs=16 the frames cannot be repaired at 0.8% base substitutions, rs=16 is marginal (9/12), and rs>=24 is fully reliable on these seeds at a modest overhead increase. For erasures, XOR parity with groups of 2 recovers 10/12 at 2.01x overhead; larger groups reduce overhead but give each parity strand responsibility for more data strands, lowering recovery. Fountain redundancy needs ~1.0-2.0x extra symbols to reach high recovery and pushes overhead to 2.6x-3.9x. Hybrid codes balance both: group 4 + 0.5x fountain achieved 12/12 at 2.37x, better than fountain alone at comparable or higher overhead. These points are specific to this payload, channel and seed set; the confidence intervals (12 trials) are wide.

**Files.** `results/exp5_redundancy_sweep_rows.csv`, `exp5_redundancy_sweep_summary.csv`; figures `figures/fig5_rs_sweep.svg`, `figures/fig5_xor_group.svg`, `figures/fig5_fountain.svg`.

### E6 - Held-out codec optimization (`results/exp6_codec_optimization.json`)

**What was measured.** A 768 B payload was evaluated under three channel profiles with OligoArk's `evaluate_optimized_archive_plan` (6 of 360 candidates, balanced search, seed 5050). Calibration seeds were 9101-9103; evaluation seeds were 2026-2031 and were never shown to the optimizer. Three fixed baselines were re-evaluated on the same seeds and payload: no ECC (rs=0, scheme none), default XOR (chunk 96, rs 8, group 8) and a robust fixed hybrid (chunk 48, rs 24, group 3, fountain 0.5). Overhead and runtime include re-encoding per trial, matching the optimizer's evaluation protocol.

| Channel profile | Strategy | Overhead | Strands | Held-out recovery | 95% CI | Median total (ms) |
| :--- | :--- | ---: | ---: | :---: | :---: | ---: |
| Mild (0.2% sub / 2% drop) | No ECC | 1.198 | 8 | 0/6 (0%) | 0-39% | 161 |
| Mild (0.2% sub / 2% drop) | Default XOR | 1.441 | 9 | 6/6 (100%) | 61-100% | 173 |
| Mild (0.2% sub / 2% drop) | Robust fixed hybrid | 3.555 | 30 | 6/6 (100%) | 61-100% | 497 |
| Mild (0.2% sub / 2% drop) | Optimizer plan | 2.229 | 16 | 6/6 (100%) | 61-100% | 461 |
| Moderate (0.2% sub / 4% drop) | No ECC | 1.198 | 8 | 0/6 (0%) | 0-39% | 170 |
| Moderate (0.2% sub / 4% drop) | Default XOR | 1.441 | 9 | 5/6 (83%) | 44-97% | 176 |
| Moderate (0.2% sub / 4% drop) | Robust fixed hybrid | 3.555 | 30 | 5/6 (83%) | 44-97% | 544 |
| Moderate (0.2% sub / 4% drop) | Optimizer plan | 2.229 | 16 | 6/6 (100%) | 61-100% | 451 |
| Dropout-heavy (0.1% sub / 6% drop) | No ECC | 1.198 | 8 | 0/6 (0%) | 0-39% | 149 |
| Dropout-heavy (0.1% sub / 6% drop) | Default XOR | 1.441 | 9 | 5/6 (83%) | 44-97% | 167 |
| Dropout-heavy (0.1% sub / 6% drop) | Robust fixed hybrid | 3.555 | 30 | 6/6 (100%) | 61-100% | 490 |
| Dropout-heavy (0.1% sub / 6% drop) | Optimizer plan | 1.602 | 10 | 6/6 (100%) | 61-100% | 274 |

**Selected plans and search diagnostics.**

| Profile | Selected config | Mode | Evaluated | Calibration best score | Held-out (OligoArk) | Re-evaluated |
| :--- | :--- | :--- | :---: | ---: | :---: | :---: |
| mild | chunk=64, rs=24, xor, group=3, fountain=0.0 | graph | 6/360 | 0.2121441972 | 100% | 6/6 |
| moderate | chunk=64, rs=24, xor, group=3, fountain=0.0 | graph | 6/360 | 0.2113115145 | 100% | 6/6 |
| dropout_heavy | chunk=96, rs=8, xor, group=5, fountain=0.0 | direct | 6/360 | 0.3291644269 | 100% | 6/6 |

**Reading the numbers.** In the mild profile, default XOR already recovers 6/6 at 1.44x overhead; the optimizer's 16-strand plan adds 55% more overhead for no gain. In the moderate profile, default and robust fixed each lose one of six trials while the optimizer plan gets 6/6 at 2.23x. In the dropout-heavy profile, the optimizer chooses a small change from the default (parity group 5 instead of 8) and reaches 6/6 at 1.60x overhead, far leaner than the robust hybrid's 3.55x. Thus optimizer value is real but regime-dependent, and its calibration on only three seeds is a potential source of variance.

**Files.** `results/exp6_codec_optimization_rows.csv`, `exp6_codec_optimization_summary.csv`; figure `figures/fig6_optimizer_recovery.svg`.

### E7 - Sequence constraints and mask budget (`results/exp7_sequence_quality.json`)

**What was measured.** Five random 1 KiB payloads were encoded with default XOR settings and default GC 0.35-0.65 / max homopolymer 4 constraints, varying adaptive masking (off) and search limit (8, 16, 32, 64, 128, 256). Failed encodes raise `SequenceConstraintError`; successful encodes were checked for constraint compliance and clean round-trip.

| Configuration | Adaptive masks | Search limit | Encode yield | Median encode (s) | GC range | Max run | Clean round-trip |
| :--- | :--- | :---: | ---: | ---: | :---: | :---: | :---: |
| masks_off | off | - | 0/5 (0%) | - | - | - | - |
| limit_8 | on | 8 | 0/5 (0%) | - | - | - | - |
| limit_16 | on | 16 | 5/5 (100%) | 0.065 | 0.470-0.543 | 4 | yes |
| limit_32 | on | 32 | 5/5 (100%) | 0.115 | 0.480-0.512 | 4 | yes |
| limit_64_default | on | 64 | 5/5 (100%) | 0.243 | 0.492-0.506 | 4 | yes |
| limit_128 | on | 128 | 5/5 (100%) | 0.482 | 0.496-0.502 | 4 | yes |
| limit_256 | on | 256 | 5/5 (100%) | 0.915 | 0.498-0.500 | 4 | yes |

**Reading the numbers.** For high-entropy random payloads, masks are mandatory: disabling them or limiting the search to 8 candidates yields no valid encodes. From 16 candidates upward, all five payloads encoded validly; encode time grows roughly linearly with the search limit because each candidate mask must be evaluated against the strand constraints. The default limit of 64 sits on a flat part of the yield curve for these payloads, implying headroom at extra cost.

**Caveats.** Timing in this experiment varied between suite runs (machine load); treat the linear-growth pattern as the robust finding and exact seconds as indicative. Yield is for random high-entropy 1 KiB payloads and may differ for structured or compressed data.

**Files.** `results/exp7_sequence_quality_rows.csv`, `exp7_sequence_quality_summary.csv`; figures `figures/fig7_mask_yield.svg`, `figures/fig7_mask_time.svg`.

## Cross-cutting caveats

- **Software only.** No DNA was synthesised, stored, amplified or sequenced. All measurements come from OligoArk's archive implementation and its deterministic channel simulator.
- **Pure-Python wall-clock timings.** Single-threaded on the test machine; large variance is possible with system load. Timings compare relative costs within this study, not absolute performance.
- **Sample size.** 12 seeds per cell for E2/E5, 6 held-out seeds for E6, 2 controlled replicates for E3, 5 payloads for E7. Wilson 95% intervals are wide: 12/12 is consistent with a true rate as low as ~76%. Avoid over-interpreting single-trial differences.
- **SHA-256 gate.** The virtual lab accepts a payload only when its SHA-256 matches the stored digest and bytes match. Any failure, truncation or silent corruption is rejected.
- **What was not tested.** Physical synthesis/sequencing, PCR amplification bias, storage aging, primer-based random access, compression, sub-byte packing experiments beyond OligoArk defaults, and non-default workloads/weights for the optimizer.

## Reproduction checklist

```text
cd research-on-DNA
python run_lab.py all          # runs E1-E7, rebuilds figures and docs/report.*
python run_lab.py demo         # quick interactive store/fetch demo
python run_lab.py report       # rebuild figures and docs from existing results
```

If dependencies are not installed in the active interpreter, the launcher adds `.pydeps` (used here) or install them with `pip install -r requirements.txt`; see `docs/USER_GUIDE.md` for the full guide.

## Run manifest

| Experiment | Wall time (s) | Finished |
| :--- | ---: | :--- |
| exp1 | 108.54 | 2026-12-25T04:06:26+0500 |
| exp2 | 98.22 | 2026-12-25T04:08:04+0500 |
| exp3 | 37.69 | 2026-12-25T04:08:42+0500 |
| exp4 | 33.59 | 2026-12-25T04:09:15+0500 |
| exp5 | 17.00 | 2026-12-25T04:09:32+0500 |
| exp6 | 50.68 | 2026-12-25T04:10:23+0500 |
| exp7 | 9.51 | 2026-12-25T04:10:32+0500 |
