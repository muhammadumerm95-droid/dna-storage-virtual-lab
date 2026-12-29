# DNA Storage Virtual Lab

An in-silico DNA data-storage workbench built in Python on top of
[OligoArk 0.6.0](https://pypi.org/project/oligoark/0.6.0/). It encodes arbitrary
bytes into constrained DNA strands, stores them in an indexed virtual oligo
pool, simulates noisy sequencing channels, performs random-access fetch and
verifies reconstruction with SHA-256.

> **Scope.** Every result in this repository is a *simulated software
> measurement*. No DNA was synthesised, stored, amplified or sequenced. Timings
> are single-threaded pure-Python wall-clock measurements and are useful for
> relative comparisons within this testbed, not as wet-lab or production
> performance claims.

## Highlights

- **Complete virtual-lab workflow:** encode -> store -> simulated noisy channel
  -> targeted fetch -> decode/reconstruct -> SHA-256 verification.
- **Four redundancy schemes:** none, XOR parity groups, fountain symbols and
  hybrid (XOR + fountain), plus Reed-Solomon parity via OligoArk.
- **Five decoding strategies:** direct `recover_bytes`, graph `auto`, and graph
  consensus with `medoid`, `alignment` and `trace` reconstructors.
- **Seven reproducible experiments** covering payload scaling, noise tolerance,
  consensus rescue, fetch latency, redundancy sweeps, held-out codec
  optimization and GC/homopolymer mask budgets.
- **Dependency-light deliverables:** raw JSON/CSV results, 14 dependency-free
  SVG figures, a journal-style report (Markdown, HTML and PDF), result notes
  and this documentation.

## Quickstart

From `research-on-DNA/`:

```powershell
# 1. Install the engine (already vendored under .pydeps in this workspace)
python -m pip install -r requirements.txt

# 2. Quick store/fetch demo with a 1 KiB payload
python run_lab.py demo --size 1024 --scheme hybrid

# 3. Rebuild figures, docs/report.md, docs/report.html, docs/report.pdf
#    and docs/result-notes.md from the saved results
python run_lab.py report

# 4. Verify saved results, figures and docs against each other (read-only)
python run_lab.py verify

# 5. Run all seven experiments, rebuild the report and finish with verification
python run_lab.py all

# 6. Re-run selected experiments only, or run the fast unit tests
python run_lab.py experiments --only exp4 exp5
python -m unittest discover -s tests -v
```

The recorded suite run used LibreOffice's bundled Python because the standard
`python` command was not on `PATH`:

```powershell
$root = "C:\path\to\research-on-DNA"
$env:PYTHONPATH = "$root\.pydeps;$root\src;$root\experiments"
& "C:\Program Files\LibreOffice\program\python.exe" "$root\run_lab.py" demo
& "C:\Program Files\LibreOffice\program\python.exe" "$root\run_lab.py" all
```

On a normal Python installation, plain `python run_lab.py ...` is equivalent.
The local `.pydeps/` directory used in the author's workspace is not committed;
see the user guide for the two installation options.

`run_lab.py` automatically adds `.pydeps/` and `src/` to `sys.path`, so an
untouched checkout works with either interpreter. See
[`docs/USER_GUIDE.md`](docs/USER_GUIDE.md) for full installation, library usage,
CLI reference, experiment protocols and extension notes.

If you use this pilot or its results, please cite the repository using
[`CITATION.cff`](CITATION.cff). The code is released under the
[MIT licence](LICENSE); OligoArk 0.6.0 is installed separately from PyPI (the
vendored `.pydeps/` copy in the author's workspace is not committed).

## Deliverables

| Deliverable | Location |
| --- | --- |
| Result notes | [`docs/result-notes.md`](docs/result-notes.md) |
| Journal-style report | [`docs/report.md`](docs/report.md), [`docs/report.html`](docs/report.html), [`docs/report.pdf`](docs/report.pdf) |
| Figures (14 SVG charts) | [`figures/`](figures/) |
| Raw and summary results | [`results/`](results/) (`exp1`-`exp7` JSON + CSV, `run_manifest.json`) |
| Program source | [`src/dnalab/`](src/dnalab/), [`experiments/`](experiments/), [`run_lab.py`](run_lab.py) |
| Tests and CI | [`tests/test_dnalab.py`](tests/test_dnalab.py), [`.github/workflows/verify.yml`](.github/workflows/verify.yml) |
| Integrity checker | [`experiments/verify_results.py`](experiments/verify_results.py) (`python run_lab.py verify`) |
| User guide | [`docs/USER_GUIDE.md`](docs/USER_GUIDE.md) |
| Plain-language reading guide and full walkthrough | [`docs/READING_GUIDE.md`](docs/READING_GUIDE.md) |
| Presentation deck, PDF, speaker notes and professor outreach pack | [`docs/presentation/`](docs/presentation/) |
| MSc supervision and publication packet | [`docs/MASTERS_SUPERVISION_PACKET.md`](docs/MASTERS_SUPERVISION_PACKET.md) |
| Licence and citation | [`LICENSE`](LICENSE), [`CITATION.cff`](CITATION.cff) |

## Headline findings (in-silico)

All numbers below come from the recorded suite run on 2026-12-25
(Python 3.13.18, OligoArk 0.6.0, Windows 11, 8 logical CPUs; total recorded
experiment wall time 355.2 s across the final suite run).

- **Encoding scales linearly and predictably.** A 64 KiB payload encoded in
  13.62 s with no redundancy (1.28x overhead, 1.56 bits/nt) and 18.42 s with
  hybrid redundancy (1.76x overhead, 1.13 bits/nt). All 20 size-scheme cells
  satisfied GC 0.35-0.65 and homopolymer <= 4, and all clean fetch round-trips
  passed SHA-256 verification.
- **Fetch latency tracks payload size.** For the default XOR archive,
  clean-channel fetch (lookup + read simulation + decode + SHA-256 check) took
  a median 2.56 ms at 256 B, 7.37 ms at 1 KiB, 112.30 ms at 16 KiB and
  503.84 ms at 64 KiB; decoding was about 61% of fetch time. Targeting one
  object in a 12 x 4 KiB pool took 30.5 ms on average versus 341.8 ms for a
  sequential full-pool decode (11.2x faster).
- **Noise mechanism dictates the redundancy mechanism.** In a 2 KiB panel
  (12 seeds per cell, direct decoding), clean recovery was 12/12 for every
  scheme. Whole-strand dropout is handled only by erasure coding: at 15%
  dropout, hybrid and XOR each saved 4/12 trials while none and fountain
  recovered 0/12. Substitution noise is handled inside each strand by RS
  parity: at 1.0% substitutions every scheme recovered 0/12, whereas at 0.5%
  hybrid retained 9/12. Under 20% dropout + 0.5% substitution, increasing
  copies-per-strand from 1 to 8 never rescued no-ECC or fountain archives
  (still 0/12), because dropout removes all copies of a strand.
- **Consensus reconstruction rescues reads that direct decoding rejects.**
  Across controlled substitution, controlled indel and channel-simulated indel
  read sets, direct decoding recovered 0/5 sets; `auto`, `alignment` and
  `trace` graph consensus recovered 5/5; `medoid` recovered the two
  substitution sets but no indel set. Trace was roughly 2-3x slower than
  alignment.
- **Redundancy parameters have threshold-like effects.** Under 0.8%
  substitution noise with no outer redundancy, `rs_nsym` = 0, 4 and 8 each
  recovered 0/12, `rs_nsym` = 16 recovered 9/12, and 24 or 32 recovered 12/12
  at 1.46-1.55x overhead. Under 12% dropout, XOR parity groups of 2 gave
  10/12 (2.01x overhead) while groups of 8-12 gave 4-6/12; fountain redundancy
  of 2.0-3.0 reached 12/12 at 3.93-5.25x overhead; a hybrid (parity group 4 +
  0.5x fountain) reached 12/12 at 2.37x.
- **Calibrated optimization is regime-dependent.** On held-out seeds
  (768 B payload, 6 evaluation seeds), OligoArk's calibrated optimizer recovered
  6/6 in all three channel profiles. In the mild profile the fixed default XOR
  codec also recovered 6/6 at lower overhead (1.44x versus 2.23x), so the
  optimizer added cost without benefit there. In the moderate and
  dropout-heavy profiles the default recovered 5/6 while the optimizer
  recovered 6/6, at 2.23x and 1.60x overhead respectively (the robust fixed
  hybrid baseline used 3.55x overhead).
- **Adaptive masks are mandatory under hard sequence constraints.** With five
  random 1 KiB payloads, disabling masks or limiting the mask search to 8
  candidates produced 0/5 encodable archives; limits of 16 and above produced
  5/5 valid archives, with encode time growing roughly linearly with the search
  limit (about 0.065 s at limit 16 up to 0.915 s at limit 256 in this run).

See the [report](docs/report.md) for the full tables, figures, confidence
intervals, interpretation and limitations.

## Repository layout

```text
research-on-DNA/
|-- README.md                  Project overview (this file)
|-- LICENSE                    MIT licence for the lab code
|-- CITATION.cff               Citation metadata for the software
|-- requirements.txt           oligoark==0.6.0 (figures need no plotting package)
|-- run_lab.py                 Launcher: demo | experiments | report | verify | all
|-- .github/workflows/         CI: unit tests + demo + verify saved results
|-- .pydeps/                   Local vendored OligoArk (not committed; see requirements.txt)
|-- src/dnalab/
|   |-- __init__.py
|   |-- virtual_lab.py         VirtualLab, PoolRecord, StoreResult, FetchResult
|   |-- metrics.py             Summary statistics, Wilson CI, CSV/JSON helpers
|   |-- svgcharts.py           Dependency-free SVG line/bar/heatmap renderers
|   |-- charts.py              Builds all 14 figures from results/*.json
|   |-- report.py              Builds report.md, report.html, report.pdf, result-notes.md
|   `-- cli.py                 CLI subcommands used by run_lab.py
|-- experiments/
|   |-- common.py              Shared paths, environment info, result persistence
|   |-- run_experiments.py     Suite orchestrator (--only exp1 ...)
|   |-- build_report.py        Rebuild figures + report from saved results
|   |-- verify_results.py      Independent integrity and consistency checker
|   |-- exp1_encoding_profile.py
|   |-- exp2_noise_tolerance.py
|   |-- exp3_reconstruction.py
|   |-- exp4_fetch_latency.py
|   |-- exp5_redundancy_sweep.py
|   |-- exp6_codec_optimization.py
|   `-- exp7_sequence_quality.py
|-- tests/test_dnalab.py       Fast unit tests (metrics, payloads, round-trips, persistence)
|-- results/                   JSON + CSV results, run manifest, console logs
|-- figures/                   14 SVG figures
|-- docs/                      Report, result notes, user guide, supervision packet
`-- data/                      Reserved for user payloads / exports
```

## Experiments at a glance

| ID | Module | Question | Key variables |
| --- | --- | --- | --- |
| E1 | `exp1_encoding_profile` | Encode/store cost, overhead, sequence quality | 5 sizes (256 B-64 KiB) x 4 schemes |
| E2 | `exp2_noise_tolerance` | Noise tolerance and read coverage | 4 schemes x 9 channel conditions; copies 1/2/4/8 |
| E3 | `exp3_reconstruction` | Consensus rescue of substitution/indel reads | 5 decode modes x 3 case types |
| E4 | `exp4_fetch_latency` | Fetch latency scaling and random access | 5 sizes; 12-object pool vs sequential scan |
| E5 | `exp5_redundancy_sweep` | RS parity, XOR group size, fountain, hybrid | Parameter sweeps under 0.8% sub / 12% dropout |
| E6 | `exp6_codec_optimization` | Calibrated optimizer vs fixed codecs on held-out seeds | 3 profiles x 4 strategies, 6 eval seeds |
| E7 | `exp7_sequence_quality` | GC/homopolymer constraint ablation | Masks off; mask search limits 8-256 |

## Reproducibility notes

- Payloads are generated deterministically with SHAKE-256 and seeds recorded in
  each experiment module; channel seeds are fixed.
- Each experiment writes a full JSON payload plus per-trial and summary CSVs.
  `results/run_manifest.json` records the environment and per-experiment wall
  times; `experiments/run_experiments.py` merges the manifest when experiments
  are run individually.
- Recovery is always gated by exact byte equality and SHA-256 verification.
- `python run_lab.py verify` independently re-derives summaries from the raw
  per-trial CSV rows, checks Wilson intervals, overheads, counts, the manifest,
  SVG validity, report/HTML/PDF consistency and exits non-zero on any mismatch.
- Figures are rendered as dependency-free SVG by `dnalab.svgcharts`; the PDF is
  produced by headless Chrome/Edge from the self-contained HTML report.
- Wall-clock timings vary between runs; recovery counts for fixed seeds should
  reproduce exactly for the same code and OligoArk version.

## Documentation

- [`docs/USER_GUIDE.md`](docs/USER_GUIDE.md) - installation, usage, library API,
  experiment protocols, output file reference and extension guide.
- [`docs/READING_GUIDE.md`](docs/READING_GUIDE.md) - plain-language walkthrough
  of the problem, algorithms, every experiment, all 14 figures, references and
  the claim-evidence-caveat chain; start here before reading the full report.
- [`docs/report.md`](docs/report.md) - journal-style research report.
- [`docs/result-notes.md`](docs/result-notes.md) - compact result notes with
  per-experiment reading of the numbers and caveats.
- [`docs/MASTERS_SUPERVISION_PACKET.md`](docs/MASTERS_SUPERVISION_PACKET.md) -
  how to publish this pilot, approach an MSc supervisor and decide whether to
  develop it into a master's project.
- [`docs/presentation/`](docs/presentation/) - 22-slide presentation
  (`DNA_Storage_Virtual_Lab_slides.pptx` / `.pdf`), a full spoken script in
  [`speaker_notes.md`](docs/presentation/speaker_notes.md), an honest topic
  assessment and professor-outreach playbook in
  [`OUTREACH_AND_TOPIC_ASSESSMENT.md`](docs/presentation/OUTREACH_AND_TOPIC_ASSESSMENT.md),
  and a one-page brief in
  [`one_page_brief.pdf`](docs/presentation/one_page_brief.pdf) (also
  [`one_page_brief.html`](docs/presentation/one_page_brief.html) and
  [`one_page_brief.md`](docs/presentation/one_page_brief.md)).

## Licence and attribution

The virtual lab code in this repository is released under the MIT licence (see
[`LICENSE`](LICENSE)). It depends on OligoArk 0.6.0 (MIT licence), which supplies
the archive format, error-correcting codes, channel simulator, graph
reconstruction and codec optimizer. This repository is an independent
in-silico evaluation; no physical DNA synthesis, storage or sequencing was
performed.
