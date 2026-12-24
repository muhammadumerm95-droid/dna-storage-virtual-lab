# Fast Store, Fetch, and Decode in DNA Data Storage: A Controlled In-Silico Study with OligoArk 0.6.0

**DNA Storage Virtual Lab — Research Report**

**Prepared by:** muhammadumerm95-droid (independent computational study)  
**Date:** 25 December 2026  
**Software environment:** Python 3.13.18, OligoArk 0.6.0, Windows-11-10.0.26200-SP0, 8 logical CPUs  
**Code and data:** `research-on-DNA/` (source, raw results, figures, and reproduction scripts)

**Keywords:** DNA data storage; synthetic DNA; Reed-Solomon codes; erasure coding; fountain codes; consensus reconstruction; random access; in-silico benchmarking

---

## Abstract

**Background.** DNA is an attractive archival medium because of its extreme information density and durability, but writing, retrieving and decoding data in DNA is slow and error-prone compared with conventional storage. Evaluating which redundancy and reconstruction techniques are worth their overhead requires controlled, reproducible experiments that separate algorithmic behaviour from wet-lab variability.

**Objective.** To build an in-silico DNA data-storage laboratory on top of the OligoArk 0.6.0 framework and to quantify how quickly data can be encoded, stored, randomly fetched and decoded under error-free and noisy simulated channels.

**Methods.** The virtual lab turns byte payloads into constrained DNA strands with OligoArk's framing, adaptive masking and Reed-Solomon (RS) coding, stores them in an indexed in-silico oligo pool, and fetches objects through a seeded sequencing-channel simulator. We ran seven experiments covering payloads from 256 B to 65,536 B, four redundancy schemes (none, XOR parity, fountain, hybrid), substitution/insertion/deletion/dropout noise, five decoding strategies, 12-seed recovery panels, redundancy parameter sweeps, a held-out codec-optimizer comparison and a GC/homopolymer constraint ablation. Recovery was defined strictly as an exact SHA-256-verified byte match. All timings are pure-Python wall-clock measurements of the simulation software, not physical DNA latencies.

**Results.** Encoding scaled linearly with payload size: a 64 KiB payload needed 13.6 s without redundancy (4.7 KiB/s) and 18.4 s with hybrid redundancy (3.5 KiB/s), with storage overhead between 1.28x and 1.76x relative to the ideal two bits per nucleotide. Clean-channel fetch latency ranged from 2.56 ms at 256 B to 503.84 ms at 65,536 B; decode was about 61% of fetch time, and targeted random access to one of 12 pooled 4 KiB objects was 11.2x faster than a sequential full-pool decode. In a 2 KiB noise panel, clean recovery was 12/12 for all schemes, whereas under 15% whole-strand dropout only hybrid and XOR retained any recovery (4/12 and 4/12). A 0.8% substitution stress test separated RS parity budgets sharply (0/12 at rs<=8, 9/12 at rs=16, 12/12 at rs>=24). Under 12% dropout, a hybrid code (parity group 4, 0.5x fountain symbols) reached 100% at 2.37x overhead. Graph consensus rescued every controlled substitution and indel case where direct decoding failed; alignment consensus handled indels that defeated medoid consensus. On held-out seeds, OligoArk's calibrated optimizer improved recovery over the default codec in the moderate and dropout-heavy profiles (6/6 vs 5/6, and 6/6 vs 5/6) while spending 2.23x and 1.60x overhead respectively, whereas in the mild profile the default codec matched the optimizer at lower overhead. Disabling adaptive masks or giving them fewer than 16 mask candidates caused all random 1 KiB payload encodes to be rejected as constraint violations; budgets of 16 or more succeeded but increased encode time roughly linearly with the search limit.

**Conclusions.** Within this software testbed, Reed-Solomon coding is the effective defence against per-base substitution noise, XOR/fountain erasure redundancy is the effective defence against whole-strand loss, and read multiplicity alone does not replace erasure coding. Graph consensus should be reserved for noisy long-read regimes because its recovery benefit comes at a large runtime cost. A calibrated optimizer can buy reliability on unseen channel conditions, but it should be matched against a strong default on a stated cost/overhead budget. All findings are simulated software results and require wet-lab validation before physical DNA-storage claims are made.

---

## 1. Introduction

Synthetic DNA has emerged as a candidate archival storage medium because information can be encoded in the four-letter alphabet at high physical density and preserved for long periods under suitable conditions [1-4]. Demonstrations have progressed from proof-of-concept recovery of short messages [1,2] to robust chemical preservation with error-correcting codes [3], fountain-coded libraries [4] and random access to targeted files within large pools [5]. Practical systems must nevertheless solve a data-engineering problem as much as a chemistry problem: encoding, storing, retrieving and decoding must be fast, predictable and verifiable.

A DNA storage pipeline has four coupled stages: (i) encode bytes into DNA strands with framing, constraints on sequence composition and redundancy; (ii) physically synthesise and store an oligo pool; (iii) retrieve strands, usually by amplification or hybridisation capture with possible random access; and (iv) read the strands through a noisy sequencing channel and reconstruct the original bytes. Software simulations cannot predict synthesis or sequencing chemistry, but they can isolate the algorithmic trade-offs among redundancy, reconstruction and cost. This is especially useful when comparing design choices such as Reed-Solomon parity versus whole-strand erasure codes, or direct per-read decoding versus consensus reconstruction from many noisy reads.

OligoArk 0.6.0 [9] is a pure-Python DNA archival research framework that implements a complete software pipeline: byte-to-DNA framing with adaptive sequence constraints, Reed-Solomon parity, XOR parity groups, fountain/LT-style redundancy, a deterministic sequencing-channel simulator and graph/consensus reconstruction modes. Its documentation explicitly separates software-channel results from physical performance. We use OligoArk as the simulation engine and wrap it in an instrumented virtual lab that adds an indexed in-silico oligo pool, phase-level timing, a strict SHA-256 recovery gate, reproducible experiment harnesses and a reporting layer.

**Research questions.**

- **RQ1 (store).** How do payload size and redundancy scheme affect encoding time, storage overhead, logical density and sequence-quality constraint satisfaction?
- **RQ2 (noise tolerance).** How do none, XOR parity, fountain and hybrid redundancy compare across substitution, dropout and mixed channels, and does additional read coverage compensate for strand dropout?
- **RQ3 (decode).** Under which read-noise conditions does consensus reconstruction rescue data that direct decoding rejects, and at what runtime cost?
- **RQ4 (fetch).** How does end-to-end fetch latency scale with payload size, what fraction is decoding, and how much does targeted random access save relative to scanning the whole pool?
- **RQ5 (tuning).** How should RS parity, XOR parity-group size, fountain redundancy and mask-search budget be chosen, and what does a calibrated held-out optimizer choose compared with fixed codecs?

**Contributions.** (1) An open, dependency-light DNA storage virtual lab and experiment suite built on OligoArk 0.6.0. (2) A reproducible seven-experiment characterization of store, fetch and decode behaviour across 5 payload sizes, 4 redundancy schemes, 9+ noise conditions and 5 decode strategies, with confidence intervals and 14 figures. (3) Practical guidelines linking each noise mechanism to the redundancy and reconstruction technique that addresses it. (4) A generated journal-style report, result notes and full usage documentation. The remainder of this report describes the design (Section 2), methods (Section 3), results (Section 4) and interpretation and limitations (Section 5).

## 2. Background and Related Work

### 2.1 DNA data storage

DNA data storage maps digital bits to nucleotide sequences, synthesises those sequences as oligonucleotides, stores the resulting pool, and recovers the bits by sequencing and decoding. Early demonstrations encoded text or images into many short oligos and used addressing and redundancy to reconstruct the file [1,2]. Grass et al. showed that silica encapsulation combined with error-correcting codes could preserve data and allow recovery after accelerated aging [3]. Erlich and Zielinski introduced DNA Fountain, which combines Luby-transform/fountain coding [7] with screening for sequence constraints and achieved robust recovery at high net density [4]. Organick et al. demonstrated random access to individual files in a large DNA pool using PCR primers [5].

Physical DNA storage faces errors at every stage: synthesis truncation and substitution, PCR bias and dropout, and sequencing substitutions, insertions and deletions. Coding schemes therefore combine inner codes that protect individual strands (commonly Reed-Solomon codes [6] over bytes or bases) with outer erasure or fountain codes that recover missing strands. Reconstruction from multiple noisy reads of the same strand can further reduce errors before inner decoding, for example by alignment or graph-based consensus.

### 2.2 OligoArk 0.6.0

OligoArk (version 0.6.0, MIT licence) provides the reference implementation used here. Its archive format (`oligoark-archive-v1`) stores metadata including the payload SHA-256 and the archive configuration. Each strand is a framed record containing an index, total data-strand count, flags and a payload prefix protected by a CRC; frames are RS-encoded over GF(256), optionally protected by Reed-Solomon parity and adaptive payload masks, and finally converted to DNA with a 2-bit-per-base code constrained by GC-content and homopolymer limits [9,10]. Archive-level redundancy can be `none`, `xor` (parity strands over groups of chunks), `fountain` (XOR combinations of data chunks generated from a seed) or `hybrid`. Recovery decodes frames (using RS error correction when possible), applies XOR/fountain erasure decoding, concatenates chunks and verifies SHA-256. Reads produced by a noisy channel may also be passed through `recover_from_reads`, which clusters reads and builds consensus sequences with medoid, alignment or trace strategies before decoding [9,11].

### 2.3 Positioning of this work

OligoArk's own documentation includes smoke, controlled-reconstruction, held-out optimisation and publication-scale benchmark paths, and the software includes an optimizer that searches codec candidates on calibration seeds and freezes a plan for held-out evaluation. Our contribution is not a new codec but an independent, instrumented virtual lab built on the released package. It measures end-to-end store/fetch/decode behaviour in an explicit in-silico oligo pool, contrasts five decode strategies, sweeps the main redundancy parameters, and reports optimizer outcomes against fixed codecs with clearly bounded claims: every number here is a software measurement or software-channel simulation, not wet-lab performance.

## 3. Virtual Lab Design and Methods

### 3.1 Architecture and workflow

The laboratory is implemented as the `dnalab` Python package under `src/dnalab/`. `VirtualLab` wraps OligoArk archives in an indexed in-silico oligo pool and exposes instrumented `store` and `fetch` operations:

```text
payload bytes
   |  store(): archive_bytes(payload, ArchiveConfig)
   v
framed strands (OligoArk) -- adaptive masks, RS parity, XOR/fountain/hybrid redundancy
   |  in-silico pool: object_id -> {archive, config, SHA-256, timing, statistics}
   v
fetch(object_id, SimulationConfig):
  1. lookup target object only (random access; O(1) object selection)
  2. simulate_channel(object.strands, channel)  -> noisy reads
  3. decode: direct recover_bytes | graph/medoid | graph/alignment | graph/trace | auto
  4. accept payload only if SHA-256(recovered) == stored SHA-256
```

Every phase is timed with `time.perf_counter()`. The lab stores the original payload, archive strands, archive configuration, SHA-256 digest and OligoArk archive statistics for each object; optional JSON persistence can persist the archive and an index under a `pool/` directory. The pool is purely in-silico: strands are Python strings, not synthesised molecules.

### 3.2 Encoding and sequence constraints

The default archive configuration uses 96-byte chunks, 8 Reed-Solomon parity symbols, an XOR parity group of 8 data strands, a 0.25 fountain redundancy fraction and adaptive masks with a search limit of 64. Strands must satisfy a GC-content range of 0.35-0.65 and a maximum homopolymer run of 4. OligoArk's deterministic adaptive masking searches reversible mask candidates to satisfy these hard constraints; if no candidate within the limit satisfies them, encoding fails explicitly rather than emitting an invalid strand. In Experiment 7 we ablate the mask-search budget. All successful archives in this study passed the constraints and round-tripped on a clean channel.

### 3.3 Simulated channel and read coverage

Channel noise follows OligoArk's deterministic `simulate_channel`: for each strand, a dropout event removes the strand with probability `dropout_rate` (all copies are removed together); otherwise `copies_per_strand` reads are generated, each with independent per-base deletion, insertion and substitution events at the configured rates, plus an optional duplicate read. Reads are shuffled. This is a simple, transparent software channel, not a calibrated model of any sequencing instrument. Experiments use fixed seed sets and report exact trial counts and Wilson 95% confidence intervals [8] where recovery rates are aggregated.

### 3.4 Decoding strategies

Five decoding strategies are compared on identical read sets. **Direct** applies OligoArk's `recover_bytes` to the reads as sequenced; a read with an uncorrected frame error contributes nothing, and missing data chunks are filled only by archive-level redundancy. **Auto** calls `recover_from_reads` with the default graph reconstructor. **Medoid**, **alignment** and **trace** construct similarity graphs over reads and produce consensus reads, which are appended to the original reads before `recover_bytes`. Medoid consensus chooses an existing read as representative of a cluster; alignment consensus builds a column-wise alignment consensus; trace consensus iteratively refines trace estimates across several similarity thresholds. Consensus modes add runtime because they compute pairwise edit distances and alignments. We use a similarity threshold of 0.90 throughout and verify every recovered payload by SHA-256.

### 3.5 Experimental design

Table 1 summarises the seven experiments. All experiments use deterministic pseudo-random payloads generated with SHAKE-256 from a seed; the full suite took 355 s of recorded experiment wall time on the test machine. Timings are single-threaded pure-Python wall-clock values and depend on machine load; they are intended for relative comparison within this study rather than as absolute performance claims.

**Table 1. Experimental protocol.**

| ID | Question | Independent variables | Design and seeds | Primary outcomes |
| :--- | :--- | :--- | :--- | :--- |
| E1 | Encode/store scaling and quality | 5 payload sizes (256 B-64 KiB) x 4 schemes | 1-3 payload seeds per cell (seeds 1000+) | Encode time, strands, overhead, bits/nt, GC, homopolymer, clean fetch |
| E2 | Noise tolerance and read coverage | 4 schemes x 9 channel conditions; copies 1/2/4/8 | 2 KiB payload; 12 channel seeds (101-112) | SHA-256-verified recovery rate, decode time |
| E3 | Consensus rescue | 5 decode modes x 3 case types | 2 replicates for substitution and indel cases; 1 channel-simulated indel (seed 121) | Recovery, runtime, edges, consensus reads |
| E4 | Fetch latency and random access | 5 payload sizes; pooled objects | 2-5 repeats per size (seeds 7000+); 12 objects x 4 KiB | Lookup/read/decode/total time, throughput, scan speed-up |
| E5 | Redundancy tuning | RS parity, XOR group size, fountain redundancy, hybrid combos | 1 KiB payload; 12 seeds (301-312); 0.8% sub or 12% dropout | Recovery rate, 95% CI, overhead, encode time |
| E6 | Held-out codec optimization | 3 channel profiles x 4 strategies | 768 B payload; calibration seeds 9101-9103; evaluation seeds 2026-2031 | Held-out recovery, overhead, total runtime |
| E7 | Sequence-quality budget | Mask on/off; search limits 8-256 | 5 random 1 KiB payloads (seeds 201-205) | Encode yield, constraint compliance, encode time |

Recovery is always the strict event that the decoded bytes equal the original payload and their SHA-256 digest matches the stored digest. The virtual lab returns payload bytes only on success. For recovery rates we report raw counts alongside Wilson 95% confidence intervals; with 12 trials per cell, intervals are wide (for example 12/12 corresponds to roughly 76-100%), so differences of one or two trials are not over-interpreted.

## 4. Results

### 4.1 RQ1: Encoding cost, storage overhead and sequence quality (E1)

Encoding time scaled linearly with payload size for every redundancy scheme (Figure 1). At 65,536 B, the no-redundancy archive encoded in 13.62 s (4.7 KiB/s) and the hybrid archive in 18.42 s (3.5 KiB/s); the XOR archive took 14.89 s. The relative ordering was stable across sizes, with redundancy and mask search accounting for the extra work.

![Figure 1. Encoding time versus payload size for the four redundancy schemes (log-log axes). Median of 1-3 repeats; default codec settings.](../figures/fig1_encode_time.svg)

Overhead was dominated by framing at large payloads. At 65,536 B, the encoded nucleotide count was 1.281x the ideal four bases per byte without redundancy, 1.443x with XOR parity, 1.602x with fountain redundancy and 1.764x with hybrid redundancy (Figure 2, Table 2). Logical density consequently fell from 1.561 bits/nt to 1.134 bits/nt. Overhead at 256 B was higher (1.316x without redundancy, 2.277x hybrid) because the framing and parity cost is amortised over only a few strands.

![Figure 2. Storage overhead relative to the ideal four nucleotides per byte.](../figures/fig1_overhead.svg)

**Table 2. Encoding and clean-fetch profile by payload size and redundancy scheme (median encode time; clean fetch from the virtual lab).**

| Payload (B) | Scheme | Strands | Overhead | Bits/nt | Encode (s) | Clean fetch (ms) | Mean GC | Max run | Constraints |
| ---: | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| 256 | None | 3 | 1.316 | 1.519 | 0.041 | 1.40 | 0.500 | 4 | yes |
| 256 | XOR parity | 4 | 1.797 | 1.113 | 0.056 | 1.78 | 0.500 | 4 | yes |
| 256 | Fountain | 4 | 1.797 | 1.113 | 0.057 | 2.15 | 0.500 | 4 | yes |
| 256 | Hybrid | 5 | 2.277 | 0.878 | 0.079 | 2.38 | 0.500 | 4 | yes |
| 1,024 | None | 11 | 1.290 | 1.550 | 0.155 | 5.08 | 0.500 | 4 | yes |
| 1,024 | XOR parity | 13 | 1.530 | 1.307 | 0.183 | 6.24 | 0.500 | 4 | yes |
| 1,024 | Fountain | 14 | 1.650 | 1.212 | 0.192 | 6.86 | 0.500 | 4 | yes |
| 1,024 | Hybrid | 16 | 1.891 | 1.058 | 0.292 | 10.01 | 0.500 | 4 | yes |
| 4,096 | None | 43 | 1.283 | 1.558 | 0.864 | 27.50 | 0.500 | 4 | yes |
| 4,096 | XOR parity | 49 | 1.464 | 1.366 | 0.973 | 30.45 | 0.500 | 4 | yes |
| 4,096 | Fountain | 54 | 1.614 | 1.239 | 1.016 | 34.88 | 0.500 | 4 | yes |
| 4,096 | Hybrid | 60 | 1.794 | 1.115 | 1.039 | 29.45 | 0.500 | 4 | yes |
| 16,384 | None | 171 | 1.282 | 1.560 | 2.824 | 88.94 | 0.500 | 4 | yes |
| 16,384 | XOR parity | 193 | 1.447 | 1.382 | 2.742 | 96.13 | 0.500 | 4 | yes |
| 16,384 | Fountain | 214 | 1.605 | 1.246 | 3.149 | 102.87 | 0.500 | 4 | yes |
| 16,384 | Hybrid | 236 | 1.770 | 1.130 | 4.196 | 230.55 | 0.500 | 4 | yes |
| 65,536 | None | 683 | 1.281 | 1.561 | 13.616 | 458.85 | 0.500 | 4 | yes |
| 65,536 | XOR parity | 769 | 1.443 | 1.386 | 14.890 | 451.35 | 0.500 | 4 | yes |
| 65,536 | Fountain | 854 | 1.602 | 1.248 | 16.202 | 524.06 | 0.500 | 4 | yes |
| 65,536 | Hybrid | 940 | 1.764 | 1.134 | 18.419 | 654.39 | 0.500 | 4 | yes |

All 20 size-scheme cells passed the GC 0.35-0.65 / homopolymer <=4 constraints on every strand (maximum observed homopolymer run 4; mean GC fraction approximately 0.500). Every clean fetch returned the original payload with SHA-256 verification. Across schemes, median clean fetch time rose from 1.40-2.38 ms at 256 B to 451.35-654.39 ms at 64 KiB (Table 2); Section 4.4 analyses fetch latency for the default XOR archive in detail.

### 4.2 RQ2: Noise tolerance of redundancy schemes and read coverage (E2)

The 2 KiB panel shows three distinct regimes (Table 3, Figure 3). First, every scheme recovered 12/12 from clean reads. Second, substitution noise exposed the strength of the per-frame Reed-Solomon code: without archive-level redundancy, 11/12 recovered at 0.2% substitutions but only 2/12 at 0.5% and 0/12 at 1.0%; XOR and hybrid archives retained 8/12 and 9/12 at 0.5% respectively. Third, whole-strand dropout exposed the erasure schemes: at 15% dropout only hybrid (4/12) and XOR (4/12) achieved any recovery, while none and fountain dropped to 0/12. Under the mixed 10% dropout + 0.5% substitution condition, hybrid was strongest (7/12), followed by XOR (3/12), fountain (1/12) and none (0/12). Under the harshest mixed condition (20% dropout + 0.5% substitution), only hybrid recovered any trial (3/12).

**Table 3. SHA-256-verified recovery counts for a 2 KiB payload (12 seeds per cell, one read copy per strand, direct decoding).**

| Scheme | Clean | Dropout 5% | Dropout 10% | Dropout 15% | Sub 0.2% | Sub 0.5% | Sub 1.0% | Drop 10% + sub 0.5% | Drop 20% + sub 0.5% |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| None | 12/12 | 3/12 | 2/12 | 0/12 | 11/12 | 2/12 | 0/12 | 0/12 | 0/12 |
| XOR parity | 12/12 | 10/12 | 7/12 | 4/12 | 12/12 | 8/12 | 0/12 | 3/12 | 0/12 |
| Fountain | 12/12 | 7/12 | 3/12 | 0/12 | 12/12 | 4/12 | 0/12 | 1/12 | 0/12 |
| Hybrid | 12/12 | 11/12 | 9/12 | 4/12 | 12/12 | 9/12 | 0/12 | 7/12 | 3/12 |

![Figure 3. Recovery-rate heatmap across redundancy schemes and simulated channel conditions.](../figures/fig2_noise_heatmap.svg)

Recovery rate is only half of the decode story: noise also changes decoding cost. With XOR redundancy, median decode time was 9.2 ms on clean reads, but 71.1 ms at 0.5% substitutions and 375.4 ms at 1.0% substitutions, where every trial failed after RS/CRC/ECC attempts (Table 4). Fast decode therefore depends not only on payload size but also on staying below the substitution regime where the decoder must work through corrupted frames.

**Table 4. Decode time versus condition for the XOR archive (direct decoding, 12 trials per condition).**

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

Giving every strand more independent reads did not substitute for erasure coding under the mixed 20% dropout + 0.5% substitution channel (Table 5, Figure 4). Increasing copies from 1 to 8 left no-ECC at 0/12 and fountain at 0/12, while XOR and hybrid fluctuated between 0/12 and 5/12. The reason is structural: once a strand is dropped, all of its copies are absent, and recovering erased chunks still requires archive-level parity or fountain symbols. The fluctuation across copy counts (for example XOR 4/12 at 4 copies and 2/12 at 8 copies) reflects that each copy count consumes the seeded channel's random stream differently, so the 12 seeds are not paired across coverage levels; with 12 trials, differences of a few trials are within sampling noise. The practical conclusion is qualitative: read coverage mitigates per-read errors, not strand erasure.

**Table 5. Recovery counts under 20% dropout + 0.5% substitution as read coverage increases (12 seeds per cell).**

| Scheme | 1 copy | 2 copies | 4 copies | 8 copies |
| :--- | :---: | :---: | :---: | :---: |
| None | 0/12 | 0/12 | 0/12 | 0/12 |
| XOR parity | 0/12 | 0/12 | 4/12 | 2/12 |
| Fountain | 0/12 | 0/12 | 0/12 | 0/12 |
| Hybrid | 3/12 | 2/12 | 5/12 | 4/12 |

![Figure 4. Recovery rate versus copies per strand under the hardest mixed channel.](../figures/fig2_coverage.svg)

### 4.3 RQ3: Consensus reconstruction and indels (E3)

Direct decoding failed in all five controlled or channel-simulated cases because no read was an error-free, decodable copy of the single data strand (Table 6, Figure 5). Graph-based consensus rescued the data in every substitution case: auto, medoid, alignment and trace each recovered 2/2 replicate sets. For the controlled indel cases, medoid consensus failed 0/2 while alignment and trace each recovered 2/2, and auto recovered 2/2. The same pattern held for the channel-simulated indel set: direct and medoid failed, while auto, alignment and trace recovered the payload with SHA-256 verification. Trace consensus sometimes produced more than one consensus read per cluster, and alignment/trace were consistently slower than medoid.

**Table 6. Recovery and runtime of decoding modes on identical read sets (threshold 0.90).**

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

![Figure 5. Recovery rate by decoding mode for controlled substitution, controlled indel and channel-simulated indel cases.](../figures/fig3_reconstruction_recovery.svg)

![Figure 6. Runtime cost of each decoding mode on a logarithmic scale.](../figures/fig3_reconstruction_runtime.svg)

The practical lesson is that consensus reconstruction is not a free replacement for good redundancy. It pays off when multiple noisy reads of the same strand are available and per-read errors (especially indels) would otherwise discard every copy. Medoid consensus is the cheapest graph mode and handled substitution-only damage, but it inherits the length changes of indel-damaged reads; alignment or trace consensus is needed when indels are present. In our runs, trace consensus cost roughly two to three times as much as alignment consensus, so alignment is the better default when indel noise is expected.

### 4.4 RQ4: Fetch latency, throughput and random access (E4)

Clean-channel fetch latency scaled linearly with payload size (Table 7, Figure 7). A 256 B object fetched in 2.56 ms and a 64 KiB object in 503.84 ms; median throughput ranged from 97.6 to 142.5 KiB/s across sizes, while decode-only throughput ranged from 161.2 to 241.2 KiB/s. Object lookup was negligible (at most 0.0070 ms), read simulation accounted for roughly one third of the total, and decoding accounted for about 61% or less, depending on payload size.

**Table 7. Clean-channel fetch latency by payload size (default XOR archive; median of 2-5 repeats).**

| Payload (B) | Strands | Lookup (ms) | Read sim (ms) | Decode (ms) | Total (ms) | Decode share | Total KiB/s | Decode KiB/s |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 256 | 4 | 0.001 | 1.00 | 1.55 | 2.56 | 61% | 97.6 | 161.2 |
| 1,024 | 13 | 0.001 | 2.97 | 4.40 | 7.37 | 60% | 135.7 | 227.3 |
| 4,096 | 49 | 0.002 | 12.03 | 16.63 | 28.66 | 58% | 139.6 | 240.6 |
| 16,384 | 193 | 0.003 | 45.42 | 66.35 | 112.30 | 59% | 142.5 | 241.2 |
| 65,536 | 769 | 0.007 | 195.51 | 308.32 | 503.84 | 61% | 127.1 | 207.6 |

![Figure 7. Clean-channel fetch latency, decode time and read-simulation time versus payload size (log-log axes).](../figures/fig4_fetch_latency.svg)

Random access was tested in a pool of 12 distinct 4 KiB objects (49 strands each, default XOR). A targeted fetch of one object succeeded 12/12 times with mean latency 30.49 ms (median 29.64 ms). A naive sequential decode of all 12 objects took 341.8 ms and read 588 reads, so targeted retrieval was 11.2x faster than scanning the pool using the mean single-fetch latency (Figure 8). The lookup structure is indexed by object identifier; the in-silico pool does not model PCR primer hybridisation or mis-hybridisation, so this is an upper bound on the access-time benefit of indexed retrieval rather than a prediction of laboratory random-access latency.

![Figure 8. Targeted single-object fetch versus sequential full-pool decode.](../figures/fig4_random_access.svg)

### 4.5 RQ5: Redundancy tuning and held-out codec selection (E5 and E6)

Targeted stress tests isolated the role of each redundancy parameter (Table 8, Figures 9-11). Under a 0.8% per-base substitution channel with no archive-level parity, RS budgets of 0, 4 and 8 parity symbols all failed 0/12, rs=16 recovered 9/12 (47-91%), and rs=24 and rs=32 each recovered 12/12, with overhead rising from 1.204x to 1.548x. The threshold-like transition is consistent with RS error correction capacity: a few extra parity symbols per frame change the decoder from consistently overwhelmed to consistently correcting.

Under 12% whole-strand dropout, smaller XOR parity groups improved recovery at the cost of more parity strands: 10/12 (83%) at group size 2 (2.01x overhead), 7/12 (58%) at group size 3, 7/12 (58%) at group size 4, and 4-6 of 12 for group sizes 6-12. The default XOR codec (group 8, rs=8) recovered 6/12 (50%) under this channel. For the fountain scheme, raising the redundancy fraction from 0.25 to 2.0 increased recovery from 4/12 (33%) to 12/12, but overhead rose from 1.65x to 3.93x. Hybrid codes were the most efficient option in this sweep: parity group 4 with 0.5x fountain symbols recovered 12/12 at 2.37x overhead, and parity group 6 with 1.0x fountain symbols also recovered 12/12 at 2.85x.

**Table 8. Redundancy parameter sweeps at a 1 KiB payload, 12 seeds per configuration.**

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

![Figure 9. Recovery rate versus Reed-Solomon parity budget under 0.8% substitution noise.](../figures/fig5_rs_sweep.svg)

![Figure 10. Recovery rate versus XOR parity-group size under 12% whole-strand dropout.](../figures/fig5_xor_group.svg)

![Figure 11. Recovery rate versus fountain redundancy fraction under 12% whole-strand dropout.](../figures/fig5_fountain.svg)

Experiment 6 tested whether OligoArk's optimizer selects better codecs than fixed choices on unseen seeds (Table 9, Figure 12). Calibration used seeds 9101-9103 and evaluation used disjoint seeds 2026-2031 (six trials per bar). In the **mild** profile (0.2% substitution, 2% dropout), the default XOR codec and the fixed robust hybrid both recovered 6/6, and the optimizer plan also recovered 6/6 but with 2.23x overhead versus 1.44x for the default; here the default was the most efficient choice. In the **moderate** profile (0.2% substitution, 4% dropout), the default and robust fixed codecs each recovered 5/6 while the optimizer plan recovered 6/6 at 2.23x overhead. In the **dropout-heavy** profile (0.1% substitution, 6% dropout), the default recovered 5/6, the robust fixed codec recovered 6/6 at 3.55x overhead, and the optimizer plan selected a lighter XOR configuration (chunk 96, rs 8, parity group 5) that recovered 6/6 at 1.60x overhead. Thus the optimizer's value depends on the channel: it found a cheaper way to reach 6/6 in the dropout-heavy case and a more reliable plan in the moderate case, but in the mild case a strong simple default dominated it on overhead.

**Table 9. Held-out recovery on six evaluation seeds for fixed codecs and OligoArk's calibrated optimizer plan (768 B payload).**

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

![Figure 12. Held-out recovery for fixed codecs and the optimizer plan across three channel profiles.](../figures/fig6_optimizer_recovery.svg)

The optimizer's selected configurations were: mild and moderate - chunk size 64 B, rs_nsym 24, xor redundancy, parity group 3, reconstruction mode `graph` (16 strands); dropout-heavy - chunk size 96 B, rs_nsym 8, xor redundancy, parity group 5, reconstruction mode `direct` (10 strands). Each search evaluated 6 of 360 candidate plans with search method `balanced` and seed 5050. A six-candidate search cannot exhaust the design space, which reinforces the value of comparing its output against strong fixed baselines.

### 4.6 Sequence-quality constraints and mask-search budget (E7)

Hard GC/homopolymer constraints impose an encoding-yield cost that is easy to overlook (Table 10, Figures 13-14). Across five random 1 KiB payloads, disabling adaptive masks produced 0/5 successful encodes; a search limit of 8 also produced 0/5. Limits of 16, 32, 64, 128 and 256 all produced 5/5 valid archives, with every strand satisfying GC 0.35-0.65 and homopolymer <=4 and every successful archive round-tripping on a clean fetch. However, median encode time on success grew roughly linearly with the search limit, from 0.065 s at limit 16 to 0.915 s at limit 256 (default 64: 0.243 s). Since 16 already achieved full yield on these payloads, the larger default budgets primarily add a safety margin for unusually constrained payloads. This yield is specific to high-entropy random byte payloads; compressible or structured data may behave differently.

**Table 10. Encoding yield and sequence quality versus adaptive-mask budget (5 random 1 KiB payloads per configuration).**

| Configuration | Adaptive masks | Search limit | Encode yield | Median encode (s) | GC range | Max run | Clean round-trip |
| :--- | :--- | :---: | ---: | ---: | :---: | :---: | :---: |
| masks_off | off | - | 0/5 (0%) | - | - | - | - |
| limit_8 | on | 8 | 0/5 (0%) | - | - | - | - |
| limit_16 | on | 16 | 5/5 (100%) | 0.065 | 0.470-0.543 | 4 | yes |
| limit_32 | on | 32 | 5/5 (100%) | 0.115 | 0.480-0.512 | 4 | yes |
| limit_64_default | on | 64 | 5/5 (100%) | 0.243 | 0.492-0.506 | 4 | yes |
| limit_128 | on | 128 | 5/5 (100%) | 0.482 | 0.496-0.502 | 4 | yes |
| limit_256 | on | 256 | 5/5 (100%) | 0.915 | 0.498-0.500 | 4 | yes |

![Figure 13. Encoding yield versus mask-search limit for random 1 KiB payloads.](../figures/fig7_mask_yield.svg)

![Figure 14. Encode time versus mask-search limit (successful encodes).](../figures/fig7_mask_time.svg)

## 5. Discussion

### 5.1 Principal findings

1. **Store: linear and predictable, with overhead set by framing and redundancy.** Encoding time grew linearly with payload size, and overhead converged to roughly 1.28x (none), 1.44x (XOR), 1.60x (fountain) and 1.76x (hybrid) at 64 KiB. Small payloads pay a proportionally larger framing and parity tax. Because the encoder is pure Python, absolute throughput (roughly 3-5 KiB/s at 64 KiB in this build) is not representative of optimised or hardware-accelerated implementations; the linear scaling and relative scheme costs are the transferable observations.

2. **Noise mechanism determines the right redundancy.** Per-base substitution noise is handled inside each strand by Reed-Solomon parity; archive-level XOR/fountain redundancy does not repair a strand whose inner frame is irrecoverably damaged, which is why all schemes collapsed at 1.0% substitution. Whole-strand dropout is the mirror image: RS parity inside a missing strand is useless, and only XOR parity or fountain symbols can reconstruct missing chunks. Hybrid redundancy addresses both, at the highest overhead.

3. **Read coverage is not a substitute for erasure coding.** More copies of each strand help when reads are corrupted but present; they cannot recover a dropped strand because dropout removes all copies. Under 20% dropout + 0.5% substitution, even eight copies per strand left no-ECC and fountain at 0/12. Wet-lab workflows that rely on deep sequencing coverage must still include outer erasure coding or accept data loss when strands drop out.

4. **Consensus reconstruction expands the operating envelope at a runtime price.** Direct decoding is cheapest and adequate when at least one clean read per needed chunk exists or when inner RS can repair errors. When every read of a strand carries substitutions or indels, graph consensus can recover the original. Medoid consensus handled substitution-only damage but failed on indels; alignment consensus succeeded on both and was substantially faster than trace consensus in our runs.

5. **Random access is an algorithmic win.** Fetching one object touches only that object's strands and records; in a 12-object pool this was about 11.2x cheaper than decoding every object. The simulation does not model primer-based retrieval, so the real-world speed-up will be smaller and dominated by physical retrieval steps, but the experiment shows that indexed access keeps software fetch cost proportional to the requested object rather than the pool.

6. **Tuning is regime-dependent and confidence intervals matter.** RS parity needs to match the per-strand error load; XOR group size and fountain redundancy trade overhead for erasure tolerance. A calibrated optimizer improved held-out recovery in the moderate case and found a cheaper 6/6 plan in the dropout-heavy case, but was dominated by a strong default in the mild case. Given only 12 or 6 evaluation trials per condition, confidence intervals are wide; the optimizer should be used with a clear cost objective and compared against simple baselines.

### 5.2 Practical recommendations from the virtual lab

**Table 11. Suggested starting points derived from the experiments (software-level guidance, not wet-lab specifications).**

| Setting or requirement | Suggested starting point | Evidence |
| :--- | :--- | :--- |
| Clean or lightly noisy channel (sub < 0.2%, dropout < 2%) | Default XOR (chunk 96, rs 8, group 8), direct decoding | 12/12 clean and 12/12 at 0.2% substitution; 10/12 at 5% dropout; lowest overhead among protected options in E2/E6 mild |
| Substitution-dominated (0.5-1%) | Increase RS parity (rs >= 16-24 by 0.8%); keep direct decoding; consider consensus if reads are long and multi-copy | E5 RS sweep: 0/12 below rs=16, 9/12 at rs=16, 12/12 at rs>=24; E2 compression of recovery at 1% |
| Whole-strand dropout (5-15%) | XOR parity with smaller groups (2-4) and/or hybrid with 0.5-1.0x fountain symbols; avoid relying on sequencing depth | E5 group sweep and hybrid combos; E2 coverage sub-study |
| Indels in reads (multi-copy reads available) | Alignment or auto graph consensus before decoding; reserve trace if alignment is insufficient | E3: direct and medoid failed on indels; alignment/trace/auto recovered; alignment faster than trace |
| Many independent objects | Object-indexed pool, fetch only the target object's strands and records | E4: 11.2x lower latency than sequential 12-object decode |
| Strict GC/homopolymer constraints on high-entropy data | Adaptive masks enabled; search limit at least 16-64; budget encode time | E7: 0/5 yield with masks off or limit 8; 5/5 at limit >= 16; cost grows with limit |
| Automated codec selection | Calibrate on disjoint seeds, evaluate held-out, compare against default XOR and a robust hybrid baseline under an explicit overhead budget | E6: optimizer wins held-out recovery in moderate/dropout-heavy but costs more in mild |

### 5.3 Limitations and threats to validity

- **In-silico only.** No DNA was synthesised, stored, amplified or sequenced. The channel is a simple stochastic mutation model, not a physical error profile. Physical GC bias, synthesis truncation, PCR duplicates, chimera formation, strand loss during storage and sequencing context effects are not modelled. All claims are software claims.
- **Single implementation and testbed.** All measurements come from OligoArk 0.6.0 running under pure Python on one Windows machine with LibreOffice's bundled Python 3.13.18. Absolute timings and throughputs depend on hardware, interpreter and implementation choices; only relative comparisons within the same environment are meaningful. Other encoders or native implementations may show different constants.
- **Small trial counts.** E2/E5 use 12 seeds per cell and E6 uses 6 evaluation seeds. Wilson intervals for 12/12 or 0/12 are wide, and one- or two-trial differences should not be treated as statistically established. Timings are medians/means over few repeats and varied between suite runs, especially for mask-search timing (E7).
- **Payload distribution.** Payloads are deterministic pseudo-random bytes (high entropy). Real files may be compressible, structured or differently distributed, which could affect masking yield and encode time. No compression layer was applied.
- **Metadata assumptions.** The SHA-256 digest and archive configuration are treated as known to the decoder, consistent with OligoArk's archive format. Overhead accounting includes strands and framing but not external metadata storage or physical indexing tags.
- **Simulation coupling across coverage levels.** Changing `copies_per_strand` changes how many random draws the simulator consumes, so coverage levels in E2 are not paired on identical dropout events. The coverage result is therefore interpreted only at the level of structural mechanism, not precise per-seed deltas.
- **Optimizer scope.** Experiment 6 evaluated 6 of 360 candidate plans in the search space. Different search budgets, channel profiles or weights could select different codecs; the reported outcomes are specific to the stated profiles and workload weights.

### 5.4 Reproducibility

All experiments are deterministic given the saved code version and seeds. The full suite can be rerun from `research-on-DNA/` with `python run_lab.py all` (or `python experiments/run_experiments.py` with `PYTHONPATH=.pydeps;src;experiments`). Raw per-trial rows, summary JSON/CSV files, figures and this report are regenerated from the results. The run manifest records Python and OligoArk versions, platform, CPU count, per-experiment wall times and timestamps. The experiment suite's recorded wall time for the run reported here was 355 s.

## 6. Conclusion

We built an in-silico DNA storage virtual lab on OligoArk 0.6.0 and used it to measure how payload size, redundancy scheme, channel noise and reconstruction strategy affect encoding, fetching and decoding. Encoding and clean fetch latency scale linearly with payload size; index-based random access avoids linear pool scans; RS parity defends against base substitution while XOR/fountain/hybrid redundancy defends against strand dropout; read multiplicity alone cannot replace erasure coding; and graph consensus rescues otherwise undecodable substitution and indel reads at a meaningful runtime cost. Adaptive masks are necessary to meet sequence-quality constraints on random payloads, with a tunable encode-time cost. A calibrated codec optimizer can improve held-out recovery but should be checked against strong fixed baselines under a stated overhead budget. These software findings provide a structured starting point for choosing redundancy and decoding strategies, and they define clear hypotheses for future wet-lab validation and for benchmarking faster implementations.

## References

[1] Church, G. M., Gao, Y. & Kosuri, S. Next-generation digital information storage in DNA. *Science* **337**, 1628 (2012).

[2] Goldman, N. et al. Towards practical, high-capacity, low-maintenance information storage in synthesized DNA. *Nature* **494**, 77-80 (2013).

[3] Grass, R. N., Heckel, R., Puddu, M., Paunescu, D. & Stark, W. J. Robust chemical preservation of digital information on DNA in silica with error-correcting codes. *Angewandte Chemie International Edition* **54**, 2552-2555 (2015).

[4] Erlich, Y. & Zielinski, D. DNA Fountain enables a robust and efficient storage architecture. *Science* **355**, 950-954 (2017).

[5] Organick, L. et al. Random access in large-scale DNA data storage. *Nature Biotechnology* **36**, 242-248 (2018).

[6] Reed, I. S. & Solomon, G. Polynomial codes over certain finite fields. *Journal of the Society for Industrial and Applied Mathematics* **8**, 300-304 (1960).

[7] Luby, M. LT codes. In *Proceedings of the 43rd Annual IEEE Symposium on Foundations of Computer Science (FOCS)*, 271-280 (2002).

[8] Wilson, E. B. Probable inference, the law of succession, and statistical inference. *Journal of the American Statistical Association* **22**, 209-212 (1927).

[9] OligoArk: AI-native DNA archival storage research framework. Software version 0.6.0, MIT licence. Repository: https://github.com/sauravsingla/OligoArk (accessed 24 December 2026); package: https://pypi.org/project/oligoark/0.6.0/.

[10] OligoArk documentation: architecture, configuration, benchmarking and reproducibility notes (repository `docs/` directory, version 0.6.0, accessed 24 December 2026).

[11] OligoArk source modules `archive.py`, `simulator.py`, `optimizer.py`, `reconstruct.py`, `policy.py` and `validation.py` (version 0.6.0), as installed from PyPI.

## Appendix A. Artifact map

| Path | Contents |
| :--- | :--- |
| `README.md` | Project overview, quickstart, headline results and documentation index |
| `docs/report.md`, `report.html`, `report.pdf` | Journal-style report (Markdown source, self-contained HTML and printable PDF if generated) |
| `docs/result-notes.md` | Generated result notes with detailed tables, interpretation and caveats |
| `docs/USER_GUIDE.md` | Installation, CLI/library usage, experiment protocol, output reference and extension guide |
| `docs/MASTERS_SUPERVISION_PACKET.md` | Guidance for publishing the pilot and approaching an MSc supervisor |
| `src/dnalab/virtual_lab.py` | VirtualLab, PoolRecord, StoreResult, FetchResult, config factory and deterministic payloads |
| `src/dnalab/metrics.py`, `svgcharts.py`, `charts.py`, `report.py` | Statistics/IO helpers, dependency-free SVG charts, chart builder and report builder |
| `src/dnalab/cli.py`, `run_lab.py` | Command-line interface (`demo`, `experiments`, `report`, `verify`, `all`) |
| `experiments/exp1..exp7_*.py` | Experiment modules; each writes JSON plus CSV rows/summary to `results/` |
| `experiments/run_experiments.py`, `build_report.py`, `verify_results.py` | Suite orchestrator, report/chart builder and results verifier |
| `tests/test_dnalab.py` | Unit tests for metrics, payloads, configuration, persistence and clean round-trips |
| `results/*.json`, `results/*.csv` | Raw per-trial rows, summaries and run manifest |
| `figures/*.svg` | 14 vector figures regenerated from results |

## Appendix B. Run environment and manifest

| Item | Value |
| :--- | :--- |
| Python | 3.13.18 |
| Python executable | C:\Program Files\LibreOffice\program\python-core-3.13.18 |
| OligoArk | 0.6.0 |
| Platform | Windows-11-10.0.26200-SP0 |
| Processor | Intel64 Family 6 Model 142 Stepping 12, GenuineIntel |
| Logical CPUs | 8 |
| Suite measurement start | 2026-12-25T04:04:37+0500 |

| Experiment | Module | Wall time (s) | Finished |
| :--- | :--- | ---: | :--- |
| exp1 | exp1_encoding_profile | 108.54 | 2026-12-25T04:06:26+0500 |
| exp2 | exp2_noise_tolerance | 98.22 | 2026-12-25T04:08:04+0500 |
| exp3 | exp3_reconstruction | 37.69 | 2026-12-25T04:08:42+0500 |
| exp4 | exp4_fetch_latency | 33.59 | 2026-12-25T04:09:15+0500 |
| exp5 | exp5_redundancy_sweep | 17.00 | 2026-12-25T04:09:32+0500 |
| exp6 | exp6_codec_optimization | 50.68 | 2026-12-25T04:10:23+0500 |
| exp7 | exp7_sequence_quality | 9.51 | 2026-12-25T04:10:32+0500 |

*All measurements in this report are simulated software results produced by the DNA Storage Virtual Lab on OligoArk. No physical DNA synthesis, storage or sequencing was performed.*
