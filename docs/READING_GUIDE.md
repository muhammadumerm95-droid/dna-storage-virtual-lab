# DNA Storage Virtual Lab — Reading Guide and Complete Walkthrough

This guide explains the whole project in plain language: the problem, the DNA-storage
background, how the encoding/decoding algorithms work, what every experiment did,
what the figures and tables show, what the references are for, and what can and cannot
be claimed. Read this before reading the full journal-style report (`docs/report.md`)
or the raw files.

> **One-sentence summary.** We built an in-silico (pure software) DNA data-storage
> laboratory on top of the released OligoArk 0.6.0 package, ran seven controlled
> experiments on encoding, noise tolerance, consensus reconstruction, fetch latency,
> redundancy tuning, held-out codec selection and sequence constraints, and gated
> every successful recovery by an exact SHA-256 match.
>
> **Scope boundary.** No DNA was synthesised, stored, amplified or sequenced.
> Every number is a simulated software measurement, not a wet-lab measurement.

---

## 0. How to read this repository in about three hours

| Step | Read | Time | Goal |
| ---: | :--- | ---: | :--- |
| 1 | This guide, Sections 1-4 | 35 min | Build the mental model and vocabulary |
| 2 | `README.md` | 10 min | See the deliverables and headline numbers |
| 3 | `docs/report.md` Sections 1-3 and Table 1 | 20 min | Understand the research questions and protocol |
| 4 | This guide, Sections 5-7 (or report Section 4) | 45 min | Learn each experiment and its result |
| 5 | Report Tables 2-11 and Figures 1-14 | 20 min | Connect numbers to graphs |
| 6 | `docs/result-notes.md` | 15 min | Review the compact interpretation and caveats |
| 7 | Open one JSON and one CSV in `results/` | 15 min | See how raw data becomes summaries |
| 8 | `src/dnalab/virtual_lab.py` and one experiment file | 20 min | See the actual working code |
| 9 | Section 11 self-check questions | 15 min | Confirm you can explain the work |

A detailed table of the 14 figures is in Section 6, and the references are explained
in Section 10.

---

## 1. The project in one page

**Why DNA storage?** Digital data is growing faster than conventional storage can
cheaply preserve it for decades. DNA is attractive because it is extremely dense
(hundreds of petabytes per gram in theory) and can last a long time under the right
conditions. But storing data in DNA is not like writing to a hard drive. It requires:

1. **Encoding** bytes into DNA strands (sequences of the letters A, C, G, T).
2. **Writing** (synthesising) those strands as an oligo pool.
3. **Reading** (sequencing) the pool, which produces noisy copies of strands.
4. **Decoding** the noisy reads back into the original bytes.

Real synthesis and sequencing are slow, expensive and error-prone. Before spending
lab time, a software testbed lets us study the algorithmic trade-offs: how much
redundancy is needed, which error-correction method handles which noise type, how
fast fetching and decoding are, and how many reads/strands are required.

**What this project built.** A Python virtual lab (`dnalab`) wrapped around
OligoArk 0.6.0. The lab:

- encodes payloads into constrained DNA strands and stores them in an indexed
  in-memory oligo pool;
- simulates a noisy sequencing channel (substitutions, insertions, deletions,
  whole-strand dropout, read copies);
- fetches one chosen object and attempts decoding using five strategies;
- accepts a result **only** when the recovered bytes equal the original bytes and
  their SHA-256 digest matches;
- runs seven reproducible experiments, writes raw and summary data, generates 14 SVG
  figures, builds a journal-style report and result notes, and verifies its own
  results.

**What was found (the short version).**

- Encoding and clean-channel fetch time grow linearly with payload size.
- **Substitution errors** (wrong bases inside a strand) are handled by the inner
  Reed-Solomon code; increasing its parity budget creates a sharp reliability
  threshold.
- **Whole-strand dropout** (a strand disappears entirely) is handled only by outer
  erasure redundancy (XOR parity, fountain symbols or hybrid coding); inner RS is
  useless because the whole strand is absent.
- **Throwing more reads/copies at a strand does not fix dropout**, because dropout
  removes all copies of that strand.
- **Graph consensus reconstruction** can rescue reads that direct decoding rejects,
  especially for indels, but it costs much more runtime; alignment/trace beat medoid
  for indels.
- **Indexed random access** is much cheaper than decoding the whole pool in software
  (11.2x for 12 objects), but this does not model PCR primer retrieval.
- A **calibrated codec optimizer** can improve held-out reliability or reduce
  overhead in some channel regimes, but it lost to a simple default in the mild case
  and was evaluated on only six held-out seeds.
- Strict sequence constraints (GC content and homopolymers) make **adaptive masks
  mandatory** for high-entropy random data; increasing the mask-search budget raises
  success from 0/5 to 5/5 before adding mostly extra encode time.

---

## 2. Plain-language glossary

| Term | Meaning | Why it matters here |
| :--- | :--- | :--- |
| **Nucleotide / base** | One of A, C, G, T in a DNA strand | The DNA alphabet. A byte is 8 bits; ideal 2 bits/base gives 4 bases per byte. |
| **Strand / oligo** | One short DNA string stored in the pool | One archive consists of many strands. |
| **Pool** | Collection of all strands for all stored objects | Our pool is a Python data structure, not a chemical tube. |
| **Object** | One stored payload identified by an `object_id` | Random access fetches one object's strands. |
| **2 bits/base ideal** | Every base carries 2 bits, so a byte ideally needs 4 bases | Baseline for storage overhead calculations. |
| **Overhead ratio** | Encoded nucleotides divided by the ideal `4 x payload_bytes` | `1.76x` means 76% more DNA than the ideal minimum. |
| **Logical bits/nt** | Payload bits divided by actual encoded nucleotides | Inverts overhead: higher is denser. |
| **Chunk** | A block of payload bytes (default 96 B) | The archive splits long payloads into chunks before framing/encoding. |
| **Frame** | A per-strand record containing an index, counts, flags, prefix, CRC and chunk data | Embedded by OligoArk inside each strand before DNA conversion. |
| **Reed-Solomon (RS)** | An error-correcting code over bytes that adds parity symbols to each frame | Inner protection against substitutions within a strand. `rs_nsym` is the number of RS parity symbols. |
| **CRC** | Checksum used to detect accidental corruption | Part of the framing; helps reject damaged frames. |
| **Adaptive mask** | Reversible transformation of the payload searched until the resulting DNA satisfies constraints | Helps meet strict GC/homopolymer rules; search limit is a time/quality trade-off. |
| **GC fraction** | Fraction of bases that are G or C | Default allowed range 0.35-0.65. Imbalance harms synthesis/sequencing in real systems. |
| **Homopolymer** | Consecutive identical bases (e.g. `AAAAA`) | Default max run is 4; long runs are hard to synthesise/sequence accurately. |
| **XOR parity group** | One parity strand computed as the XOR of a group of data chunks | Outer erasure protection: can regenerate one missing chunk per group. Group size trades overhead against recovery. |
| **Fountain symbol** | Extra XOR combination of data chunks generated from a seed | Outer erasure protection; needs enough independent symbols to reconstruct missing chunks. |
| **Hybrid scheme** | Archive-level XOR parity plus fountain symbols | Combines both outer protections at the highest overhead. |
| **Dropout** | A whole strand is missing from the reads | All copies of that strand disappear together. Needs erasure coding. |
| **Substitution** | One base is replaced by another (e.g. A -> G) | Per-base noise inside a strand; handled by inner RS. |
| **Insertion / deletion (indel)** | An extra base appears or a base is missing | Shifts the sequence; direct decoding often fails; consensus may repair. |
| **Copies per strand** | How many noisy reads are produced for a strand that survives dropout | More reads can help consensus, but cannot resurrect a dropped strand. |
| **Direct decoding** | Decode the reads as-is with OligoArk `recover_bytes` | Cheapest mode; no consensus step. |
| **Consensus reconstruction** | Build corrected read(s) from a cluster of similar reads before decoding | Can rescue sets where every individual read is damaged. |
| **Auto / medoid / alignment / trace** | Four graph-consensus options: default graph reconstructor, representative existing read, alignment-based consensus, iterative trace refinement | Compared on identical read sets in Experiment 3. |
| **SHA-256** | Cryptographic hash used as a strict fingerprint | Recovery succeeds only if the decoded bytes exactly match the original and digest. |
| **Seed** | Fixed number controlling pseudo-random generation | Makes payloads and noise reproducible. |
| **Deterministic payload** | Payload bytes generated by SHAKE-256 from a seed | Allows exact reproduction without storing large input files. |
| **Wilson 95% interval** | A confidence interval for a success rate that behaves well near 0% and 100% | Prevents over-interpreting `12/12` or `0/12` with small samples. |
| **Calibration vs held-out seeds** | Optimizer sees calibration seeds; evaluation uses disjoint unseen seeds | Tests whether tuning generalises. |
| **In-silico** | Performed entirely in software | Every claim in this project is in-silico. |

---

## 3. How the system works: algorithms and data flow

### 3.1 The loop

```text
payload bytes
   |  store()
   v
OligoArk archive_bytes(payload, config)
   - split into chunks
   - frame each strand (index, counts, flags, CRC, chunk data)
   - add inner Reed-Solomon parity
   - search adaptive masks until GC/homopolymer constraints are met
   - add outer redundancy: none / XOR parity / fountain / hybrid
   - convert bytes to DNA bases (2 bits per base)
   v
indexed in-silico pool: object_id -> archive + metadata + SHA-256 + timings
   |
   |  fetch(object_id, channel, decode_mode)
   v
1. lookup only this object's strands (random access)
2. simulate_channel(strands, channel) -> noisy reads
3. decode:
     direct       -> recover_bytes(archive, reads)
     auto         -> recover_from_reads(archive, reads)   [default graph]
     medoid       -> graph consensus + medoid
     alignment    -> graph consensus + alignment
     trace        -> graph consensus + trace
4. accept only if bytes == original AND SHA-256 == stored SHA-256
```

The wrapper code is in `src/dnalab/virtual_lab.py`. Memory timing uses
`time.perf_counter()` at each phase: lookup, read simulation, decode, and total.

### 3.2 Encoding pipeline in detail

Default lab settings (`LabSettings`):

| Parameter | Default | Meaning |
| :--- | ---: | :--- |
| `chunk_size` | 96 bytes | Payload bytes per chunk |
| `rs_nsym` | 8 | RS parity symbols per frame (inner code) |
| `parity_group_size` | 8 | Number of data chunks per XOR parity strand |
| `adaptive_masks` | true | Enable mask search for sequence constraints |
| `fountain_redundancy` | 0.25 | Extra fountain symbols as a fraction of data |
| `fountain_seed` | 1 | Seed for fountain symbol generation |
| `fountain_max_degree` | 4 | Maximum degree of fountain combinations |
| `min_gc_fraction` / `max_gc_fraction` | 0.35 / 0.65 | Allowed GC-content range |
| `max_homopolymer` | 4 | Maximum identical-base run |
| `mask_search_limit` | 64 | Maximum mask candidates searched |

**Step by step:**

1. **Chunking.** A payload is split into chunks (default 96 B). A 1 KiB payload
   needs about 11 data chunks, which is why most 1 KiB archives have 11 data strands.
2. **Framing.** Each strand carries a small header (strand index, total data-strand
   count, flags), a payload prefix, a CRC, and the chunk data. This is why even the
   "none" scheme is above the ideal 4 bases/byte: framing alone adds overhead.
3. **Inner Reed-Solomon coding.** Each frame gets RS parity symbols over GF(256).
   RS is good at repairing a bounded number of corrupted bytes *inside a frame*.
   Conceptually, more parity symbols means more byte errors can be corrected, at
   the cost of more bases per strand. If a whole strand is missing, its inner RS
   parity is missing with it.
4. **Adaptive masking.** Some payload patterns would produce DNA with too many G/C
   bases or long runs like `AAAAA`. OligoArk tries reversible mask candidates until
   the strand satisfies the GC/homopolymer constraints. If no candidate within the
   limit works, encoding raises `SequenceConstraintError` rather than emitting an
   invalid strand. Experiment 7 shows this is essential for high-entropy random
   payloads.
5. **DNA conversion.** Bytes are converted to bases with a 2-bit-per-base code,
   subject to the sequence constraints.
6. **Outer redundancy.** Archive-level redundancy protects against missing chunks or
   strands:
   - **None:** only inner RS + framing; smallest overhead, no outer erasure recovery.
   - **XOR parity:** one parity strand per group of chunks; the parity is the XOR of
     the chunks in that group. If one chunk in a group is missing and the rest are
     available, XOR the remaining chunks with the parity to reconstruct it. Small
     groups (e.g. 2) need many parity strands (high overhead) but each group can
     tolerate a missing member more easily; large groups save overhead but a single
     parity cannot cover multiple losses in the group.
   - **Fountain:** extra XOR combinations of chunks generated from a seed (LT-style).
     If enough independent fountain symbols survive, the missing chunks can be
     solved for. Higher redundancy fractions add more symbols and raise overhead.
   - **Hybrid:** both XOR parity groups and fountain symbols. Highest overhead,
     broadest protection in the noisy-channel panel.
7. **Pool registration.** The archive, original payload, config, SHA-256, OligoArk
   statistics and timings are stored under `object_id`. Optional JSON persistence
   writes the archive and index to disk.

### 3.3 Why two layers of error protection are needed

| Noise type | What it damages | Correct layer | Evidence |
| :--- | :--- | :--- | :--- |
| Base substitutions | Individual bases/bytes inside a strand | **Inner RS** can repair within its parity budget | With rs=8, 1.0% substitutions caused all schemes to fail (0/12); raising RS to 24 made the 0.8% stress test recover 12/12 |
| Whole-strand dropout | Entire strand and all its copies | **Outer XOR/fountain/hybrid** can rebuild missing chunks | At 15% dropout, only XOR and hybrid recovered (4/12 each); none and fountain were 0/12 |
| Indels | Sequence length/alignment, often every read | **Multi-read consensus** before inner decoding | Direct decoding 0/5; alignment/trace/auto consensus 5/5 in E3 |
| Mixed dropout + substitution | Both layers at once | Need both inner RS and outer erasure coding | Hybrid best under mixed channels; read copies alone did not fix dropout |

A useful way to remember it: **inner code protects a strand that is present but
damaged; outer code recreates a strand/chunk that is absent.**

Why did XOR/fountain not save the 1.0% substitution case? Because outer codes need
enough decodable chunks to work with. When the per-base substitution load overwhelms
the inner RS inside many strands at once, too many chunks become unusable, and the
outer code is also overwhelmed.

### 3.4 The simulated noisy channel

OligoArk's `simulate_channel(strands, SimulationConfig)` works per strand:

1. With probability `dropout_rate`, the strand is dropped entirely (all copies gone).
2. Otherwise, `copies_per_strand` noisy reads are generated. Each read can have
   independent per-base deletion, insertion and substitution events at the configured
   rates (plus an optional duplicate read).
3. Reads are shuffled.

In E2, the main panel uses one read copy per strand and varies dropout and
substitution rates. The coverage sub-study keeps the harsh mixed condition
(20% dropout + 0.5% substitution) and varies copies from 1 to 8.

This is deliberately simple and transparent. It is **not** a calibrated model of
PCR bias, synthesis truncation, storage decay or any real sequencing instrument.

### 3.5 Decoding modes

- **Direct** — call `recover_bytes(archive, reads)` on the reads as produced. Fast,
  no consensus. Works when enough reads are individually decodable or inner RS can
  repair them.
- **Auto** — call `recover_from_reads(archive, reads)` with the default graph
  reconstructor and threshold 0.90.
- **Medoid** — build a similarity graph of reads (after optional filtering); for each
  cluster choose an existing read as the representative (medoid), append consensus
  reads to the original reads, then decode.
- **Alignment** — build a column-wise alignment consensus for each cluster; can
  handle indels because it aligns reads before voting on bases.
- **Trace** — iterative trace-based consensus across three similarity thresholds
  (`threshold + 0.04`, `threshold`, `threshold - 0.04`); can produce more than one
  consensus read per cluster and costs the most runtime.

A similarity graph's edges count how many pairs of reads are similar enough to be
linked. In E3, 6 controlled substitution reads gave 15 edges (`C(6,2)`), and 8
controlled indel reads gave 28 edges (`C(8,2)`), i.e. the pairs all passed the
threshold. Consensus reads are passed alongside the originals to the archive decoder.

### 3.6 The SHA-256 gate and strict recovery

`VirtualLab.fetch()` returns `recovered = True` only when:

- decoding produced a payload, and
- `SHA-256(payload)` equals the stored payload SHA-256, and
- the bytes equal the stored original payload.

On failure, `payload` is `None`. This prevents a partially corrupted or truncated
result from being counted as success. Recovery counts everywhere use this strict
event.

### 3.7 What is our code vs OligoArk

| Component | Source |
| :--- | :--- |
| Framing, adaptive masks, inner RS, XOR/fountain/hybrid encoding, `recover_bytes`, `recover_from_reads`, channel simulator, graph/trace reconstructors, optimizer | **OligoArk 0.6.0** |
| Indexed virtual oligo pool, random-access fetch path, phase timings, SHA-256 gate, deterministic payloads, lab default config, experiment suite, statistics/Wilson CIs, SVG charts, report generator, result notes, CLI, verifier, unit tests | **This project (`dnalab`)** |

The contribution of this project is an independent, instrumented evaluation of
OligoArk's mechanisms - not a new codec or a new theorem.

---

## 4. How the measurements and statistics work

### 4.1 Deterministic inputs and seeds

Payloads are generated with SHAKE-256 from a seed and exact size
(`deterministic_payload(size, seed)`). Channel noise uses fixed `SimulationConfig`
seeds. Given the same code version and seeds, the same bytes, strands, noise events
and recovery outcomes should occur; timings will vary with machine load.

### 4.2 Overhead, density and throughput

- **Overhead ratio** = encoded nucleotides / (4 x payload bytes). Example: 1,024 B
  payload with 7,744 nucleotides gives `7744 / 4096 = 1.891x` (hybrid).
- **Logical bits per nucleotide** = (payload bytes x 8) / encoded nucleotides.
  Example: `8192 / 7744 = 1.058 bits/nt`.
- **Total throughput (KiB/s)** = payload size in KiB / total fetch time in seconds.
- **Decode share** = decode seconds / total fetch seconds.
- **Random-access speed-up** = full-pool scan seconds / mean single targeted fetch
  seconds (E4).

Why is overhead always above 1.0x? Because even the no-redundancy archive contains
framing headers, CRC, RS parity and chunk rounding; redundancy schemes add more
strands/symbols on top. Small payloads pay a larger proportional framing tax.

### 4.3 Recovery counts and Wilson confidence intervals

A recovery result like `9/12` means 9 successful SHA-256-verified recoveries out of 12
independent channel seeds. Percentages are descriptive; the 95% Wilson interval
shows the uncertainty due to the small sample:

| Observed | Wilson 95% interval | Interpretation |
| :---: | :---: | :--- |
| 12/12 | about 76-100% | Wide; consistent with a true rate as low as ~76% |
| 9/12 | 47-91% | Wide; could be a coin flip or fairly reliable |
| 6/12 | 25-75% | Very uncertain |
| 0/12 | 0-24% | Failure on these seeds, but true rate could still be up to ~24% |

Therefore: do not treat a one- or two-trial difference as established. E2 and E5 use
12 seeds per cell; E6 uses 6 held-out seeds; E3 uses 2 controlled replicates per
case type plus 1 channel-simulated set; E7 uses 5 payloads.

### 4.4 Reading a data cell: an example

For E2, Table 3 cell `XOR parity / Drop 10% + sub 0.5% = 3/12` means: a 2 KiB
archive using XOR parity was sent through a channel with 10% whole-strand dropout
and 0.5% per-base substitution, repeated with seeds 101-112; 3 of the 12 runs decoded
to bytes with a matching SHA-256. That is evidence XOR gives partial protection in
that mixed regime, but with a wide Wilson interval it is not a precise rate.

### 4.5 CSVs, JSON and verification

- Each `results/expK_*.json` contains the experiment metadata, configuration,
  per-trial rows and aggregated summaries.
- `_rows.csv` contains one row per trial (flat columns); `_summary.csv` contains
  aggregated rows per cell/config.
- `results/run_manifest.json` records environment, timestamps, wall seconds and
  result paths.
- Per-trial CSV floats are written with 6 significant digits, while JSON summaries
  are computed from full-precision values; `verify_results.py` accounts for this
  tolerance while requiring counts, seeds and SHA-256 flags to match exactly.
- `run_lab.py verify` re-derives summaries from raw rows, checks Wilson CIs, counts,
  overhead arithmetic, manifest consistency, SVG XML validity and report/HTML/PDF
  consistency, then reports `OK: all 1948 verification checks passed` for this run.

---

## 5. The seven experiments, one by one

### E1 — Encoding cost, storage overhead and sequence quality

- **Question:** How do payload size and redundancy scheme affect encoding time,
  overhead, logical density and sequence-constraint satisfaction?
- **Setup:** payload sizes 256 B, 1 KiB, 4 KiB, 16 KiB, 64 KiB x four schemes
  (none, XOR, fountain, hybrid). Repeats: 3 for 256 B-4 KiB, 2 for 16 KiB, 1 for
  64 KiB. Default codec settings. Each archive is fetched once on a clean channel.
- **Data/figures:** Table 2; Figures 1 (encode time, log-log) and 2 (overhead);
  `results/exp1_encoding_profile.json`.

**Results to remember:**

- Encode time is linear in payload size. At 64 KiB: none 13.62 s, XOR 14.89 s,
  fountain 16.20 s, hybrid 18.42 s. Hybrid costs more because it builds two
  redundancy layers; the pure-Python encoder also spends time searching masks.
- Overhead converges at large size to 1.281x (none), 1.443x (XOR), 1.602x (fountain),
  1.764x (hybrid) - equivalently 1.561 down to 1.134 logical bits/nt.
- At 256 B, overhead is higher (1.316x none to 2.277x hybrid) because headers and
  parity are amortised over only 3-5 strands.
- All 20 size-scheme cells satisfied GC 0.35-0.65 and homopolymer <= 4 on every
  strand, and every clean fetch returned the original payload.
- Median clean fetch time across schemes ranged from 1.40-2.38 ms at 256 B to
  451.35-654.39 ms at 64 KiB.

**What it proves:** storage cost is predictable and linear; overhead is mostly
framing plus the chosen redundancy; constraints can be met for all tested payloads
with default masks.

**Caveats:** only one 64 KiB encode per scheme (no spread); pure-Python timings are
machine-dependent; payloads are random high-entropy bytes.

---

### E2 — Noise tolerance and read coverage

- **Question:** How do none, XOR, fountain and hybrid compare across substitution,
  dropout and mixed channels? Does giving each strand more read copies compensate
  for strand dropout?
- **Setup:** 2 KiB payload, 4 schemes x 9 channel conditions x 12 seeds (101-112),
  one copy per strand, direct decoding. Conditions: clean; dropout 5/10/15%;
  substitution 0.2/0.5/1.0%; dropout 10% + sub 0.5%; dropout 20% + sub 0.5%.
  Coverage sub-study repeats the hardest mixed condition with copies 1, 2, 4, 8
  (still 12 seeds each, 4 schemes).
- **Data/figures:** Tables 3 (counts), 4 (XOR decode time), 5 (coverage); Figures 3
  (recovery heatmap) and 4 (coverage); `results/exp2_noise_tolerance*.json`.

**Main recovery counts (Table 3; each cell is x/12):**

| Scheme | Clean | Drop 5% | Drop 10% | Drop 15% | Sub 0.2% | Sub 0.5% | Sub 1.0% | Drop10+Sub0.5 | Drop20+Sub0.5 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| None | 12 | 3 | 2 | 0 | 11 | 2 | 0 | 0 | 0 |
| XOR parity | 12 | 10 | 7 | 4 | 12 | 8 | 0 | 3 | 0 |
| Fountain | 12 | 7 | 3 | 0 | 12 | 4 | 0 | 1 | 0 |
| Hybrid | 12 | 11 | 9 | 4 | 12 | 9 | 0 | 7 | 3 |

**Three regimes to remember:**

1. **Clean:** all 12/12.
2. **Substitutions:** none starts dropping at 0.5% (2/12) and fails completely at
   1.0% (0/12). XOR and hybrid retain 8/12 and 9/12 at 0.5%, but every scheme is
   0/12 at 1.0%; the inner RS budget (rs=8) is overwhelmed. Adding outer redundancy
   alone cannot fix an inner frame code that fails across strands.
3. **Whole-strand dropout:** at 15% dropout only XOR and hybrid recover (4/12 each);
   none and fountain (default 0.25 fountain redundancy) collapse to 0/12. Under
   mixed 10% dropout + 0.5% substitution, hybrid is best (7/12), then XOR 3/12,
   fountain 1/12, none 0/12. Under 20% dropout + 0.5% substitution, only hybrid
   recovers anything (3/12).

**Decode time also rises with noise (Table 4, XOR archive):** median decode was
9.23 ms on clean reads, 71.10 ms at 0.5% substitutions, and 375.38 ms at 1.0%
substitutions (all 12 failed after RS/CRC attempts). Failed decodes can be more
expensive than successful ones because the decoder keeps trying to repair frames.

**Read coverage does not replace erasure coding (Table 5):**

| Scheme | 1 copy | 2 copies | 4 copies | 8 copies |
| :--- | :---: | :---: | :---: | :---: |
| None | 0/12 | 0/12 | 0/12 | 0/12 |
| XOR parity | 0/12 | 0/12 | 4/12 | 2/12 |
| Fountain | 0/12 | 0/12 | 0/12 | 0/12 |
| Hybrid | 3/12 | 2/12 | 5/12 | 4/12 |

**Why?** Under this simulator, dropout removes the strand and all its copies
together. Multiple copies only help when the strand survives but its reads are
individually damaged. The non-monotonic numbers (XOR 4/12 at 4 copies, 2/12 at 8)
are explained by RNG coupling: changing `copies_per_strand` changes how many random
draws are consumed, so copy levels are not paired on the same dropout realisations.
Treat this as a qualitative structural result, not a precise ranking of copy
numbers. This is one of the explicit limitations in the report.

**Figures/Tables:** Table 3 heatmap style; Table 4 decode-time burden; Table 5 and
Figure 4 coverage; Figure 3 colour-codes recovery rate.

---

### E3 — Direct decoding versus consensus reconstruction

- **Question:** When every individual read is damaged, can consensus across reads
  rescue the payload, and at what runtime cost?
- **Setup:** a 48-byte single-strand archive (`chunk_size=48`, `rs_nsym=0`, scheme
  none, mask limit 128) so the only data is one chunk on one strand. Three case
  types:
  - controlled substitutions: 6 reads, 3 substitutions each, 2 payload replicates;
  - controlled indels: 8 reads, 1 insertion + 1 deletion each, 2 replicates;
  - channel-simulated indels: seed 121, sub 0.05%, insertion 0.15%, deletion 0.15%,
    6 copies, 1 trial.
  Five decoding modes on identical read sets: direct, auto, medoid, alignment,
  trace. Threshold 0.90.
- **Data/figures:** Table 6; Figures 5 (recovery) and 6 (runtime, log scale);
  `results/exp3_reconstruction.json`.

**Results:**

| Case type | Direct | Auto | Medoid | Alignment | Trace |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Controlled substitution (2 sets) | 0/2 | 2/2 | 2/2 | 2/2 | 2/2 |
| Controlled indel (2 sets) | 0/2 | 2/2 | 0/2 | 2/2 | 2/2 |
| Channel-simulated indel (1 set) | 0/1 | 1/1 | 0/1 | 1/1 | 1/1 |

- Overall: direct 0/5; medoid 2/5; auto, alignment and trace 5/5.
- Direct is fast (~6-46 ms mean) but fails because every case was constructed so
  no single read was directly decodable.
- Consensus modes take hundreds to thousands of ms: e.g. controlled substitution
  auto ~1,098 ms, medoid ~856 ms, alignment ~1,051 ms, trace ~2,641 ms; controlled
  indel auto ~1,805 ms, medoid ~1,539 ms, alignment ~1,839 ms, trace ~4,383 ms.
  Trace was roughly 2-3x slower than alignment.
- Medoid handles substitutions (it returns an existing read, whose length is right)
  but fails indels because it inherits length changes. Alignment and trace build
  corrected sequences and recover all five sets.
- Graph edges: 15 for 6-read sets and 28 for 8-read sets, i.e. all read pairs were
  linked at the threshold.

**What it proves:** consensus expands the set of recoverable read patterns at a
large runtime cost; alignment is the best of the compared graph modes when indels
matter; trace gives no extra recovery here and costs more.

**Caveats:** single-strand archive, 2 replicates for controlled cases, one
channel-simulated trial; runtime grows with pairwise read comparisons; no wet-lab
read distributions. Do not claim universal superiority from 5 sets.

---

### E4 — Fetch latency, throughput and random access

- **Question:** How does end-to-end fetch latency scale with payload size, what is
  the decode share, and how much does targeted access save compared with scanning
  the whole pool?
- **Setup:**
  - Part A: default XOR archives of 256 B, 1 KiB, 4 KiB, 16 KiB, 64 KiB, 2-5 clean
    fetch repeats per size; phases timed: lookup, read simulation, decode, total.
  - Part B: a pool of 12 distinct 4 KiB objects (49 strands each, default XOR).
    Each object is fetched individually; a naive full-pool scan (`fetch_all`) decodes
    all 12 sequentially.
- **Data/figures:** Table 7; Figures 7 (latency components, log-log) and 8 (random
  access); `results/exp4_fetch_latency*.json`.

**Part A results (median total):**

| Payload | Strands | Total fetch | Decode share | Total throughput |
| ---: | ---: | ---: | ---: | ---: |
| 256 B | 4 | 2.56 ms | 61% | 97.6 KiB/s |
| 1 KiB | 13 | 7.37 ms | 60% | 135.7 KiB/s |
| 4 KiB | 49 | 28.66 ms | 58% | 139.6 KiB/s |
| 16 KiB | 193 | 112.30 ms | 59% | 142.5 KiB/s |
| 64 KiB | 769 | 503.84 ms | 61% | 127.1 KiB/s |

Lookup is negligible (at most 0.007 ms), read simulation is roughly one third of the
time, and decoding is about 58-61%. Total latency scales linearly with size.

**Part B results:**

- Targeted fetch: 12/12 successes, mean 30.49 ms, median 29.64 ms.
- Full sequential scan: 12/12 successes, 341.79 ms, 588 reads.
- Speed-up: **11.21x** on mean single-fetch latency (about 11.2x in the report).

**What it proves:** indexed access keeps software fetch cost proportional to the
target object, not the pool size.

**Caveat:** the lookup is a Python dictionary keyed by object id. Real DNA random
access needs PCR primers/hybridisation and has biochemical overhead that is not
modelled. Treat 11.2x as an upper bound for the software indexing effect, not a
prediction of lab random-access latency.

---

### E5 — Redundancy parameter sweeps

- **Question:** How do RS parity budget, XOR group size, fountain redundancy and
  hybrid combinations trade overhead against recovery under targeted stress?
- **Setup:** 1 KiB payload, 12 channel seeds (301-312), direct decoding, 22
  configurations under targeted channels:
  - RS parity sweep (scheme none, rs_nsym 0/4/8/16/24/32) under 0.8% per-base
    substitution;
  - XOR group-size sweep (groups 2/3/4/6/8/12) under 12% whole-strand dropout;
  - fountain redundancy sweep (0.25/0.5/1.0/2.0/3.0) under 12% dropout;
  - three hybrid combinations (g3+f1.0, g4+f0.5, g6+f1.0) under 12% dropout;
  - default XOR baseline under both channels.
- **Data/figures:** Table 8; Figures 9 (RS), 10 (XOR group size), 11 (fountain);
  `results/exp5_redundancy_sweep.json`.

**Key results:**

- **RS threshold under 0.8% substitution:** rs=0, 4, 8 all 0/12; rs=16 9/12 (Wilson
  47-91%) at 1.376x overhead; rs=24 and rs=32 both 12/12 at 1.462x and 1.548x.
  Overhead rises moderately (1.204x at rs=0 to 1.548x at rs=32) while recovery jumps
  sharply. Intuition: RS parity budget must match the number of corrupted bytes per
  frame; below the threshold, frames fail across the board.
- **XOR group size under 12% dropout:** group 2 gives 10/12 at 2.011x overhead;
  group 3 and 4 both 7/12 (1.771x, 1.650x); group 6 and 8 both 6/12 (1.530x); group
  12 gives 4/12 at 1.410x. Default XOR (group 8) gives 6/12 at 1.530x. Smaller
  groups cost more parity strands but each loss is contained within a smaller group.
- **Fountain redundancy under 12% dropout:** 0.25 -> 4/12 at 1.650x; 0.5 -> 6/12 at
  2.011x; 1.0 -> 10/12 at 2.611x; 2.0 -> 12/12 at 3.933x; 3.0 -> 12/12 at 5.254x.
  More fountain symbols improve recovery but cost much more overhead.
- **Hybrid combinations under 12% dropout:** g4 + 0.5x fountain gives 12/12 at
  2.371x overhead (best efficiency in this sweep); g6 + 1.0x gives 12/12 at 2.852x;
  g3 + 1.0x gives 11/12 at 3.092x. Hybrid balances both layers better than fountain
  alone at comparable or higher overhead.

**Caveats:** one payload and 12 seeds per point; confidence intervals are wide, and
some adjacent points (e.g. XOR g3 vs g4) tie. Treat it as a map of mechanisms and
thresholds, not exact optimum settings for every workload.

---

### E6 — Held-out codec optimization

- **Question:** Does OligoArk's calibrated optimizer pick better codecs than fixed
  baselines on seeds it has never seen?
- **Setup:** 768 B payload, three channel profiles:
  - mild: 0.2% substitution / 2% dropout;
  - moderate: 0.2% substitution / 4% dropout;
  - dropout-heavy: 0.1% substitution / 6% dropout.
  Optimizer calibrates on seeds 9101-9103 and evaluates on disjoint seeds 2026-2031
  (six trials per strategy). Search: 6 of 360 candidate plans, balanced method,
  seed 5050. Fixed baselines re-evaluated on the same seeds: no ECC (rs=0, none),
  default XOR (chunk 96, rs 8, group 8) and robust fixed hybrid (chunk 48, rs 24,
  group 3, fountain 0.5). Overhead and runtime include re-encoding each trial.
- **Data/figures:** Table 9; Figure 12; `results/exp6_codec_optimization.json`.

**Results (held-out recovery, 6 seeds per row):**

| Profile | No ECC | Default XOR | Robust hybrid | Optimizer plan |
| :--- | :---: | :---: | :---: | :---: |
| Mild (0.2% sub / 2% drop) | 0/6 | 6/6, 1.441x | 6/6, 3.555x | 6/6, 2.229x |
| Moderate (0.2% sub / 4% drop) | 0/6 | 5/6, 1.441x | 5/6, 3.555x | 6/6, 2.229x |
| Dropout-heavy (0.1% sub / 6% drop) | 0/6 | 5/6, 1.441x | 6/6, 3.555x | 6/6, 1.602x |

**Selected optimizer plans:**

- Mild and moderate: chunk 64 B, `rs_nsym=24`, XOR, parity group 3, graph
  reconstruction (16 strands).
- Dropout-heavy: chunk 96 B, `rs_nsym=8`, XOR, parity group 5, direct decoding
  (10 strands).

**Interpretation:**

- In the **mild** profile, the simple default already achieves 6/6 at 1.44x
  overhead; the optimizer also gets 6/6 but spends 2.23x (about 55% more overhead)
  for no reliability gain. The default dominates on cost.
- In the **moderate** profile, the optimizer gains one extra recovery (6/6 vs 5/6)
  at 2.23x overhead, compared with 1.44x for the default.
- In the **dropout-heavy** profile, the optimizer finds a lean XOR plan (group 5)
  that gets 6/6 at 1.60x, almost as cheap as default (1.44x) and far cheaper than
  robust hybrid (3.55x) while matching its 6/6.

**Caveats:** calibration used only 3 seeds and the search evaluated 6 of 360
candidates; a different search budget or profile could pick different plans. Six
evaluation seeds give wide intervals (6/6 is compatible with a true rate near 60%).
The honest conclusion is that optimizer value is regime-dependent and must be
compared against strong defaults under a clear overhead/runtime objective.

---

### E7 — Sequence-quality constraints and mask-search budget

- **Question:** How much does enforcing GC/homopolymer constraints cost in encode
  yield and time, and what mask-search budget is needed?
- **Setup:** five random high-entropy 1 KiB payloads (seeds 201-205), default XOR
  settings, GC 0.35-0.65, max homopolymer 4. Configurations: adaptive masks off;
  search limit 8, 16, 32, 64 (default), 128, 256. Failed encodes raise
  `SequenceConstraintError`; successes are checked for constraint compliance and
  clean round-trip.
- **Data/figures:** Table 10; Figures 13 (yield) and 14 (encode time);
  `results/exp7_sequence_quality.json`.

**Results:**

| Configuration | Yield | Median encode on success | GC range | Max run |
| :--- | :---: | ---: | :---: | :---: |
| Masks off | 0/5 | - | - | - |
| Limit 8 | 0/5 | - | - | - |
| Limit 16 | 5/5 | 0.065 s | 0.470-0.543 | 4 |
| Limit 32 | 5/5 | 0.115 s | 0.480-0.512 | 4 |
| Limit 64 (default) | 5/5 | 0.243 s | 0.492-0.506 | 4 |
| Limit 128 | 5/5 | 0.482 s | 0.496-0.502 | 4 |
| Limit 256 | 5/5 | 0.915 s | 0.498-0.500 | 4 |

**Interpretation:** without adaptive masks, raw high-entropy data cannot meet the
strict GC/homopolymer constraints (0/5). A tiny budget of 8 candidates is also
insufficient (0/5). From 16 candidates upward all five payloads succeed, and encode
time grows roughly linearly with the search limit because each candidate must be
evaluated. The default limit 64 sits on the flat part of the yield curve and buys
extra headroom at extra time. The GC range narrows toward 0.5 as the budget grows.

**Caveat:** results are specific to random high-entropy 1 KiB payloads; structured
or compressed data may behave differently. Encode seconds vary across suite runs
with machine load; yield (0/5 vs 5/5) was stable.

---

## 6. Figure-by-figure reading guide

All 14 figures are SVG files generated from the JSON results by
`src/dnalab/svgcharts.py` and `src/dnalab/charts.py`; the report embeds them.

| Report Fig. | File in `figures/` | What it plots | What to notice |
| ---: | :--- | :--- | :--- |
| 1 | `fig1_encode_time.svg` | Encode seconds vs payload size for 4 schemes (log-log) | Straight lines = linear scaling; ordering none < XOR < fountain < hybrid; 64 KiB at 13.6-18.4 s |
| 2 | `fig1_overhead.svg` | Overhead ratio vs payload size | Drops from small-payload framing tax and flattens: ~1.28-1.76x at 64 KiB |
| 3 | `fig2_noise_heatmap.svg` | Recovery rate heatmap: schemes x channel conditions | Clean all 12/12; substitutions hurt all at 1%; dropout separates outer-erasure schemes; hybrid best in mixed |
| 4 | `fig2_coverage.svg` | Recovery vs copies (1/2/4/8) under 20% dropout + 0.5% sub | None/fountain stay at 0; XOR/hybrid fluctuate (RNG coupling); more reads cannot fix dropout |
| 5 | `fig3_reconstruction_recovery.svg` | Recovery by decode mode for 3 case types | Direct fails everywhere; medoid fails indels; auto/alignment/trace recover all |
| 6 | `fig3_reconstruction_runtime.svg` | Mean runtime by decode mode (log scale, ms) | Direct is tens of ms; consensus is hundreds to thousands of ms; trace slowest |
| 7 | `fig4_fetch_latency.svg` | Clean fetch time components vs payload size (log-log) | Linear growth; read simulation ~1/3 and decode ~60%; lookup invisible |
| 8 | `fig4_random_access.svg` | Targeted fetch vs sequential full scan | 30.5 ms vs 341.8 ms: 11.2x faster in software-index model |
| 9 | `fig5_rs_sweep.svg` | Recovery vs RS parity budget (0.8% substitution) | 0/12 at rs 0/4/8, jump to 9/12 at 16, 12/12 at 24/32; overhead rises slowly |
| 10 | `fig5_xor_group.svg` | Recovery vs XOR group size (12% dropout) | Small groups (2) recover best (10/12) at highest overhead (2.01x); large groups cheaper but weaker |
| 11 | `fig5_fountain.svg` | Recovery vs fountain redundancy fraction (12% dropout) | 4/12 at 0.25 to 12/12 at 2.0, with overhead 1.65x to 3.93x |
| 12 | `fig6_optimizer_recovery.svg` | Held-out recovery for fixed codecs and optimizer across 3 profiles | Optimizer ties/beats; default dominates mild case on overhead; robust hybrid costs 3.55x |
| 13 | `fig7_mask_yield.svg` | Encoding yield vs mask-search limit | 0/5 for off and 8; 5/5 from 16 upward |
| 14 | `fig7_mask_time.svg` | Encode seconds vs mask-search limit (successes) | Roughly linear rise 0.065 s -> 0.915 s as limit grows 16 -> 256 |

How to read figures generally: check axis type (log-log means straight lines imply
power-law/linear scaling), read the legend (keep scheme colours consistent), and
connect each plotted point to its table row and JSON summary. Figures show patterns;
tables give exact counts and confidence intervals.

---

## 7. The argument chain: claim → evidence → caveat

| Claim | Evidence | Caveat |
| :--- | :--- | :--- |
| Encoding and fetch time scale linearly with payload size, and overhead converges with size | E1 Table 2, Figs 1-2; E4 Table 7, Fig 7 | Pure-Python single machine; 1-3 encode repeats, 2-5 fetch repeats; timings vary between runs |
| Per-base substitution errors are handled by inner RS; whole-strand dropout is handled by outer erasure coding | E2 Table 3 (sub vs dropout patterns); E5 RS sweep and XOR/fountain sweeps; E6 plan choices | Simulator noise is simple and independent per base; 12 seeds per cell; thresholds specific to payload/channel settings |
| Read coverage is not a substitute for erasure coding | E2 Table 5 / Fig 4: 8 copies still 0/12 for none/fountain | Copies are not paired with dropout realisations (RNG coupling); qualitative mechanism is the robust part |
| Consensus reconstruction rescues reads that direct decoding rejects, at a runtime cost | E3 Table 6, Figs 5-6: direct 0/5 vs alignment/trace/auto 5/5 | Small controlled read sets (2 replicates + 1 simulated set); single-strand archive; threshold fixed at 0.90 |
| Indexed random access is much cheaper than full-pool decoding in software | E4 Part B: 30.5 ms vs 341.8 ms, 11.2x | Index is a Python dict; no primer hybridisation, PCR bias or physical retrieval; upper bound on software access benefit |
| Optimizer helps in some regimes but not universally | E6 Table 9: mild default dominates overhead; moderate/dropout optimizer gets 6/6 | Only 6 evaluation seeds, 3 calibration seeds, 6 of 360 candidate plans; results specific to stated profiles/weights |
| Adaptive masks are mandatory under strict GC/homopolymer constraints on random data | E7 Table 10, Figs 13-14: 0/5 off or limit 8, 5/5 limit >=16 | High-entropy 1 KiB payloads only; mask timing varies by machine; structured data may differ |

**Practical recommendations (Table 11 - software-level guidance, not wet-lab specs):**

- clean/light noise -> default XOR + direct decoding;
- substitution-dominated -> increase RS parity (rs 16-24 around 0.8% substitution),
  keep direct decoding, consider consensus only with multi-copy reads;
- whole-strand dropout -> smaller XOR groups and/or hybrid with 0.5-1.0x fountain;
- indels with multi-copy reads -> alignment/auto graph consensus (trace only if
  alignment is insufficient);
- many objects -> object-indexed pool, fetch only the target;
- strict constraints on high-entropy data -> adaptive masks, limit at least 16-64;
- automated codec selection -> calibrate on disjoint seeds, evaluate held out,
  compare against default and robust baselines under an overhead budget.

---

## 8. What you can and cannot claim

**You CAN say:**

- "We built an in-silico DNA data-storage virtual lab on OligoArk 0.6.0 and ran
  seven reproducible experiments with SHA-256-verified recovery."
- "Within this simulator and these seeds, RS parity defended against substitution
  noise while XOR/fountain/hybrid redundancy defended against whole-strand dropout;
  read copies alone did not replace erasure coding."
- "Graph consensus rescued substitution- and indel-damaged read sets where direct
  decoding failed, at a large runtime cost."
- "Indexed software fetch was 11.2x cheaper than decoding a 12-object pool in our
  testbed; this is an upper bound on software retrieval benefit."
- "Our results are reproducible from fixed seeds and an automated 1948-check
  verifier."
- "These findings suggest testable hypotheses for real DNA storage experiments."

**You CANNOT say (without new evidence):**

- that any of this was physically synthesised, stored or sequenced;
- physical density, retention time, synthesis cost or sequencing latency claims;
- that 11.2x random access predicts PCR-based lab retrieval speed-ups;
- that one redundancy scheme is universally best for all channels/payloads;
- that small differences (e.g. 6/12 vs 7/12) are statistically established;
- that the work introduces a new coding algorithm or theorem (the codes and
  optimizer come from OligoArk and the cited literature);
- that it is a fully powered MSc thesis rather than a reproducible pilot/testbed.

**Sample honest description:** "I built a reproducible in-silico DNA storage
testbed on OligoArk 0.6.0 and evaluated seven controlled experiments comparing
redundancy schemes and decoding strategies under simulated noise, with strict
SHA-256 recovery verification. The pilot shows clear mechanism-level trade-offs, but
it uses small seed counts, a single implementation and idealised channels; it is a
basis for a larger study, not wet-lab evidence."

---

## 9. Data, code and document map

### Results (`results/`)

| File pattern | Contents |
| :--- | :--- |
| `exp1_encoding_profile.json`, `_rows.csv`, `_summary.csv` | E1 raw rows and summaries |
| `exp2_noise_tolerance.json`, `exp2_noise_tolerance_{rows,summary}.csv`, `exp2_noise_tolerance_coverage_{rows,summary}.csv` | E2 main panel + coverage sub-study |
| `exp3_reconstruction.json`, `_rows.csv`, `_summary.csv` | E3 per-case/per-mode outcomes and runtimes |
| `exp4_fetch_latency.json`, `_rows.csv`, `_summary.csv`, `_pool_rows.csv` | E4 size scaling + pool random access |
| `exp5_redundancy_sweep.json`, `_rows.csv`, `_summary.csv` | E5 22 configurations x 12 trials |
| `exp6_codec_optimization.json`, `_rows.csv`, `_summary.csv` | E6 optimizer plans + fixed baselines |
| `exp7_sequence_quality.json`, `_rows.csv`, `_summary.csv` | E7 mask-budget ablation |
| `run_manifest.json` | Environment (Python 3.13.18, OligoArk 0.6.0, Windows, 8 CPUs), per-experiment wall times, file paths |
| `suite_console.log` | Captured output of the recorded full suite run |
| `demo_export/` | Example FASTA and JSON export from the demo command |

Quick look inside a JSON (PowerShell):

```powershell
python -c "import json; d=json.load(open('results/exp1_encoding_profile.json')); print(list(d.keys())); print(d['summaries'][0])"
```

The recorded suite run took **355.2 s** of experiment time (the `all` command took
357.52 s including report and verify).

### Code and scripts

| Path | What it does |
| :--- | :--- |
| `src/dnalab/virtual_lab.py` | Core `VirtualLab`: encode/store into indexed pool, noisy fetch, five decode modes, SHA-256 gate, timing, persistence, FASTA export, default `LabSettings` |
| `src/dnalab/metrics.py` | mean/median/stdev/percentile, Wilson interval, CSV/JSON writing, markdown tables |
| `src/dnalab/svgcharts.py` | Dependency-free SVG line charts, bar charts, heatmaps |
| `src/dnalab/charts.py` | Builds all 14 figures from `results/*.json` |
| `src/dnalab/report.py` | Builds `docs/report.md`, `report.html`, `report.pdf`, `result-notes.md` |
| `src/dnalab/cli.py`, `run_lab.py` | Commands: `demo`, `experiments`, `report`, `verify`, `all` |
| `experiments/common.py` | Shared paths, environment info, JSON/CSV helpers |
| `experiments/run_experiments.py` | Runs all seven experiments or selected ones (`--only exp4 exp5`) and merges the manifest |
| `experiments/exp1_...py` to `exp7_...py` | One module per experiment; each writes JSON + CSV rows/summary |
| `experiments/verify_results.py` | Independent integrity checker (re-derives from raw rows, checks counts, CIs, overheads, manifest, figures, docs) |
| `tests/test_dnalab.py` | 8 fast unit tests: metrics, payloads, config validation, clean round-trips, SHA failure behaviour, duplicate IDs, persistence/FASTA |
| `.github/workflows/verify.yml` | CI: install OligoArk, run unit tests, demo, verify saved results |

Run commands (from the repo root, with `python` on PATH or using
`C:\Program Files\LibreOffice\program\python.exe` as in this workspace):

```powershell
python run_lab.py demo --size 1024 --scheme hybrid
python run_lab.py experiments --only exp4 exp5
python run_lab.py report
python run_lab.py verify
python run_lab.py all
```

### Documents (`docs/`)

| File | Use |
| :--- | :--- |
| `README.md` (repo root) | Overview, quickstart, headline results, layout, licence |
| `docs/report.md` / `.html` / `.pdf` | Journal-style report: abstract, intro, background, methods, results, discussion, limitations, conclusion, references, appendices, 14 figures, 11 tables |
| `docs/result-notes.md` | Compact headline numbers + per-experiment notes + caveats + reproduction checklist |
| `docs/USER_GUIDE.md` | Installation, CLI/library usage, experiment protocols, output reference, extending the lab |
| `docs/MASTERS_SUPERVISION_PACKET.md` | Publication steps, MSc directions and supervisor outreach guidance |
| `docs/READING_GUIDE.md` | This walkthrough |

---

## 10. References explained

The report has 11 references. They fall into three groups.

### Foundational DNA-storage papers (background and motivation)

| Ref | Citation | What it is / why cited |
| :---: | :--- | :--- |
| [1] | Church, Gao & Kosuri, *Science* 337, 1628 (2012) | Early demonstration of storing digital information in synthetic DNA; establishes the concept. |
| [2] | Goldman et al., *Nature* 494, 77-80 (2013) | Early practical high-capacity DNA encoding with error-tolerance and overlapping reads; shows file encoding/decoding in DNA. |
| [3] | Grass, Heckel, Puddu, Paunescu & Stark, *Angew. Chem. Int. Ed.* 54, 2552-2555 (2015) | Silica encapsulation plus error-correcting codes; shows robust preservation and recovery after accelerated aging. |
| [4] | Erlich & Zielinski, *Science* 355, 950-954 (2017) | DNA Fountain: fountain/LT coding plus constraint screening for robust, high-density storage; basis for the fountain redundancy idea tested here. |
| [5] | Organick et al., *Nature Biotechnology* 36, 242-248 (2018) | Random access to individual files in a large DNA pool using PCR primers; motivates E4's random-access question (though our lab does not model PCR). |

### Coding theory and statistics (methods)

| Ref | Citation | What it is / why cited |
| :---: | :--- | :--- |
| [6] | Reed & Solomon, *J. Soc. Ind. Appl. Math.* 8, 300-304 (1960) | Original Reed-Solomon code paper; inner RS parity in OligoArk is named after this error-correcting code. |
| [7] | Luby, *FOCS* 2002, 271-280 | LT codes, the fountain-code foundation; background for OligoArk's fountain redundancy. |
| [8] | Wilson, *J. Am. Stat. Assoc.* 22, 209-212 (1927) | Original Wilson score method; we use Wilson 95% intervals for recovery proportions with few trials. |

### Software and documentation actually used

| Ref | Citation | What it is / why cited |
| :---: | :--- | :--- |
| [9] | OligoArk 0.6.0 (MIT), GitHub `sauravsingla/OligoArk`, PyPI `oligoark==0.6.0` | The engine: archive format, RS/masks/redundancy, channel simulator, reconstructors, optimizer, validation. |
| [10] | OligoArk repository `docs/` (version 0.6.0) | Architecture, configuration, benchmarking and reproducibility notes used to design the lab. |
| [11] | OligoArk source modules `archive.py`, `simulator.py`, `optimizer.py`, `reconstruct.py`, `policy.py`, `validation.py` (0.6.0) | The concrete implementation we wrapped and evaluated. |

Reference access date recorded in the report: 24 December 2026.

---

## 11. Self-check questions

If you can answer these, you understand the project well enough to describe it
accurately to anyone.

1. **What is the ideal DNA-to-bits relationship?**
   2 bits per nucleotide -> 4 nucleotides per byte. Overhead is measured relative
   to that ideal.
2. **What does an overhead of 1.764x mean for the 64 KiB hybrid archive?**
   The archive uses 76.4% more nucleotides than the ideal 4-per-byte minimum
   (mainly framing, RS parity, XOR parity and fountain strands).
3. **Name the four schemes and their differences.**
   None (no archive redundancy), XOR parity (per-group parity strands), fountain
   (extra seeded XOR combinations), hybrid (both XOR and fountain). All include
   inner RS parity and framing.
4. **Why did every scheme fail at 1.0% substitution in E2 even with XOR/fountain?**
   At that load the per-frame inner RS (rs=8) is overwhelmed across too many
   strands, so the outer erasure codes do not have enough decodable chunks to work
   with.
5. **Why did 8 copies per strand not save archives under 20% dropout?**
   Dropout removes the entire strand together with all of its reads; copies can
   mitigate per-read errors but cannot replace erasure coding.
6. **What is the difference between RS and XOR/fountain in one line?**
   RS protects inside a present strand; XOR/fountain replace chunks/strands that are
   missing.
7. **Why did medoid consensus fail indels while alignment succeeded?**
   Medoid picks an existing read (inheriting insertion/deletion length changes);
   alignment builds a column-wise consensus that corrects the length differences.
8. **What does 12/12 with a 95% Wilson interval of about 76-100% mean?**
   We saw 12 successes in 12 trials; the interval shows a true rate as low as ~76%
   is statistically compatible with that sample. Small samples give wide intervals.
9. **Is the 11.2x random-access speed-up a prediction of real lab retrieval?**
   No. It is a Python dictionary lookup over an in-silico pool. PCR primers,
   hybridisation and retrieval bias are not modelled; it is an upper bound on the
   software indexing effect.
10. **Did the optimizer always win?**
    No. In the mild profile the default XOR got 6/6 at 1.44x while the optimizer got
    6/6 at 2.23x. It helped in the moderate (6/6 vs 5/6) and dropout-heavy (6/6 at
    1.60x vs default 5/6 at 1.44x and robust hybrid 3.55x) profiles, but only 6
    seeds and 6 of 360 candidate plans were evaluated.
11. **Why are adaptive masks necessary?**
    With strict GC/homopolymer limits, high-entropy random payloads cannot be
    encoded validly without searching for a reversible mask: 0/5 when masks were off
    or limited to 8; 5/5 with limit >=16.
12. **What exactly counts as a successful recovery?**
    The decoder returns bytes, those bytes equal the stored payload, and their
    SHA-256 matches the stored digest. Failed trials return no payload.
13. **Were any wet-lab experiments performed?**
    No. No synthesis, storage, PCR or sequencing; all results are simulated software
    measurements.
14. **What are the default lab settings?**
    Chunk 96 B; rs_nsym 8; XOR parity group 8; fountain redundancy 0.25 (seed 1,
    max degree 4); adaptive masks on with search limit 64; GC 0.35-0.65; max
    homopolymer 4.
15. **How many checks verify the recorded results?**
    1,948 verification checks passed in `run_lab.py verify`; 8 unit tests also pass.

---

## 12. One-paragraph version to memorise

"This work is an in-silico DNA data-storage virtual lab built on OligoArk 0.6.0. It
encodes bytes into constrained DNA strands, stores them in an indexed oligo pool,
simulates noisy sequencing channels, fetches objects randomly and decodes them with
direct or graph-consensus methods, accepting a result only when the bytes match the
original SHA-256. Seven experiments show linear storage/fetch scaling, a clear split
between inner Reed-Solomon protection against base substitutions and outer
XOR/fountain/hybrid protection against whole-strand dropout, that read multiplicity
does not replace erasure coding, that consensus rescues indel-damaged reads at a
runtime cost, that indexed software random access saves 11.2x over full-pool decoding
in a 12-object test, that a calibrated optimizer helps only in some channel regimes,
and that adaptive masks are essential for GC/homopolymer constraints. All results are
simulated software measurements with small seed counts and wide confidence intervals;
they are a reproducible pilot, not wet-lab evidence or a complete master's thesis."
