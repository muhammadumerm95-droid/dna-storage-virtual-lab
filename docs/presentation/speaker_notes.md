# DNA Storage Virtual Lab - Speaker Notes and Presentation Guide

**Deck:** `DNA_Storage_Virtual_Lab_slides.pptx` (22 slides, 16:9)  
**PDF:** `DNA_Storage_Virtual_Lab_slides.pdf`  
**Prepared:** 29 December 2026  
**Author metadata:** `muhammadumerm95-droid`  
**Repository:** https://github.com/muhammadumerm95-droid/dna-storage-virtual-lab  
**Release:** https://github.com/muhammadumerm95-droid/dna-storage-virtual-lab/releases/tag/v1.0.0

This file gives one message, a spoken script, the key numbers and a transition for
every slide. It is written for a **20-minute talk with 5-10 minutes of questions**.
A 15-minute route and a 5-minute route are given at the end. The honest assessment
of the topic and the professor-outreach playbook are in
`OUTREACH_AND_TOPIC_ASSESSMENT.md` in this folder.

> Golden rule for every sentence you say:
> **"This is an in-silico (software) pilot on OligoArk 0.6.0. No DNA was synthesised,
> stored or sequenced."**

---

## Slide-by-slide script

### Slide 1 - Title (0:00-0:45)

**Message:** This is a reproducible software testbed for DNA data storage, not a wet-lab study.

**Say:**
> "Good morning. I built an in-silico DNA data-storage virtual lab on top of the open-source
> OligoArk 0.6.0 package. It encodes bytes into constrained DNA strands, stores them in an
> indexed pool, simulates a noisy sequencing channel, fetches objects and decodes them -
> and it only counts a recovery when the recovered bytes and SHA-256 hash match the original.
> Everything I will show is pure software; no DNA was synthesised or sequenced. The code,
> results, report and this deck are public on GitHub under MIT licence."

**Point to:** the repository URL, v1.0.0, and the "100% in-silico" pill.

**Transition:** "Why DNA storage in the first place?"

---

### Slide 2 - Why DNA storage, and why simulate first (0:45-1:45)

**Message:** Real DNA storage is attractive but slow and costly; algorithm trade-offs should be studied in software first.

**Say:**
> "DNA is attractive for long-term archival storage because it is extremely dense and stable.
> But the real pipeline is: encode bytes into DNA; synthesise the strands; store them; sequence
> them - which produces noisy reads; then decode. Synthesis and sequencing are slow, expensive
> and error-prone. Before spending lab time, we can ask algorithmic questions in simulation:
> how much redundancy is needed? Which error-correcting method handles substitutions, which
> handles whole-strand dropout? How expensive is consensus decoding? How fast can we fetch one
> object? That is the job of this virtual lab."

**Point to:** the five pipeline boxes and the question card.

**Transition:** "Here is precisely what I built - and what I did not."

---

### Slide 3 - What we built, and what we did not (1:45-2:45)

**Message:** A complete reproducible testbed and evaluation, not a new codec and not a wet-lab result.

**Say:**
> "On the left is what exists: an indexed virtual oligo pool, a noisy-channel interface,
> five decoding strategies, a strict SHA-256 acceptance gate, seven experiments, fourteen
> figures, an automated verifier with 1,948 checks, eight unit tests and a green GitHub
> Actions run. Most of the coding machinery - framing, Reed-Solomon, adaptive masks, XOR,
> fountain and hybrid redundancy, the channel simulator and the graph reconstructors - comes
> from OligoArk 0.6.0. My contribution is the instrumented lab, experimental design, analysis
> and verification around it. On the right is what this is not: it is not wet-lab evidence,
> not a new coding theorem, and not yet a complete master's thesis. It is a pilot and testbed."

**Point to:** the two columns and the five metric pills at the bottom.

**Transition:** "Let me walk through one complete round trip."

---

### Slide 4 - System walkthrough (2:45-4:00)

**Message:** The full loop is encode -> store -> simulate noise -> fetch one object -> decode -> SHA-256 verify.

**Say:**
> "Here is the loop. Payload bytes go into the encoder. Each archive is registered in an
> indexed pool under an object id, together with its SHA-256 digest and timing metadata.
> On fetch, we look up only that object's strands, simulate a noisy channel, and decode
> either directly or with consensus. The final gate is deliberately strict: the decoded
> bytes must equal the original and their SHA-256 must match, otherwise the result is
> marked failed and no payload is returned. That makes every recovery count in the study
> an exact-match count."

**Point to:** the flow; mention lookup is a Python dict, which matters later in E4.

**Transition:** "What is actually inside the encoder?"

---

### Slide 5 - Encoder: two layers of protection (4:00-5:30)

**Message:** Inner RS repairs damage inside a present strand; outer erasure coding rebuilds missing chunks.

**Say:**
> "Encoding has two distinct layers. First, the payload is split into chunks - 96 bytes by
> default - and each chunk is framed with index, flags, a prefix and a CRC. Then inner
> Reed-Solomon adds parity bytes inside each frame; with rs_nsym=8 it can repair a small
> number of corrupted bytes. An adaptive reversible mask is searched until the DNA meets
> the GC range 0.35 to 0.65 and a homopolymer limit of four. Bytes then become bases at
> two bits per base, so the ideal is four bases per byte; overhead is measured against
> that ideal. After that, the outer code adds redundancy at archive level: none, XOR
> parity groups, fountain symbols, or both. A simple memory hook: inner RS repairs a strand
> that is present but damaged; outer XOR/fountain rebuilds a chunk or strand that is absent."

**Point to:** defaults on the left; outer-scheme table on the right; callout at the bottom.

**Likely question:** *Why is overhead above 1x even for the 'none' scheme?* Because framing,
CRC, RS parity and chunk rounding all cost bases; it approaches 1.28x for large payloads.

**Transition:** "Now the channel and the decoders."

---

### Slide 6 - Channel, decoders, and the strict gate (5:30-6:45)

**Message:** Dropout deletes the whole strand; substitutions/indels damage individual reads; consensus is optional and costly.

**Say:**
> "The simulator is deliberately transparent. For each strand, dropout removes the whole
> strand and all of its copies. Surviving strands produce copies of noisy reads, each read
> with independent per-base deletion, insertion and substitution events; reads are shuffled.
> We compare five decoding modes. Direct decoding just hands the reads to OligoArk. Auto
> uses the default graph reconstructor at threshold 0.90. Medoid picks an existing read as
> the cluster representative. Alignment builds a column-wise consensus. Trace does iterative
> multi-threshold consensus. All of them must pass the same SHA-256 gate."

**Point to:** channel bullets, decoder table, gate banner.

**Transition:** "Before the results, two rules for reading them."

---

### Slide 7 - Measurement and statistics (6:45-7:45)

**Message:** Counts are exact-match totals with wide Wilson intervals at small n; timings are single-machine and only comparable within this study.

**Say:**
> "Four definitions matter. Overhead is encoded nucleotides divided by four times payload
> bytes. Logical density is payload bits divided by encoded nucleotides. Decode share is
> decode time over total fetch time. Random-access speed-up is the full-pool scan time
> divided by mean single-object fetch time. Most cells use twelve channel seeds, E6 uses
> six held-out seeds and E7 uses five payloads, so the confidence intervals are wide.
> For example, twelve out of twelve corresponds to a Wilson 95% interval of roughly 76 to
> 100 percent, and zero out of twelve could still hide a rate of up to about 24 percent.
> Counts are deterministic for fixed seeds; wall-clock timings vary with machine load."

**Point to:** formula cards and the Wilson table.

**Transition:** "With that rule in mind, here are the seven experiments."

---

### Slide 8 - Experiment map (7:45-8:30)

**Message:** Seven questions, one pipeline, shared defaults.

**Say:**
> "E1 characterises encoding cost, overhead and sequence quality across sizes and schemes.
> E2 tests nine noise conditions and a read-coverage sub-study. E3 compares direct decoding
> with four consensus strategies. E4 measures fetch latency and indexed random access.
> E5 sweeps RS parity, XOR group size, fountain redundancy and hybrids. E6 asks whether a
> calibrated codec optimizer beats fixed baselines on held-out seeds. E7 measures the
> sequence-constraint cost of adaptive masks."

**Do not read the table aloud line by line** - point to the seven rows and move on.

**Transition:** "Start with encoding."

---

### Slide 9 - E1: encoding cost and overhead (8:30-9:30)

**Message:** Time is linear in payload size; hybrid costs most; overhead converges; all constraints passed.

**Say:**
> "At 64 KiB, encoding takes 13.6 seconds with no redundancy, 14.9 with XOR, 16.2 with
> fountain and 18.4 seconds with hybrid. On log-log axes the lines are straight, so cost is
> linear in payload size. Overhead falls with size as framing is amortised: at 64 KiB it
> ranges from 1.281x for none to 1.764x for hybrid, which is 1.56 down to 1.13 logical bits
> per nucleotide. At 256 bytes overhead is higher, up to 2.277x, because headers and parity
> sit on only three to five strands. All 20 size-scheme cells met the GC and homopolymer
> limits and returned the exact payload on a clean fetch."

**Point to:** the two curves and the three stat cards.

**Likely question:** *Why only one 64 KiB run?* Runtime cost; this is acknowledged as a
limitation - E1 is for scaling characterisation, not precision timing.

**Transition:** "Next: what noise does each scheme tolerate?"

---

### Slide 10 - E2: noise tolerance (9:30-10:30)

**Message:** Inner RS handles substitutions; outer erasure coding handles whole-strand dropout; at 1% substitution every scheme fails with rs=8.

**Say:**
> "Read the heatmap across conditions. Clean is 12 out of 12 everywhere. As substitution rises
> to 0.5 percent, none falls to 2 out of 12 while XOR and hybrid retain 8 and 9; at 1.0
> percent, every scheme including fountain and hybrid is 0 out of 12, because the inner
> RS budget is overwhelmed across strands. Dropout is different: at 15 percent only XOR and
> hybrid recover 4 out of 12; none and fountain collapse to zero. Under mixed 10 percent
> dropout plus 0.5 percent substitution, hybrid is best at 7 of 12, then XOR 3, fountain 1,
> none 0. And failed decodes can be slower: for XOR, median decode rises from 9 milliseconds
> clean to 375 milliseconds at 1 percent substitution."

**Point to:** columns vs rows: substitutions, dropout, mixed.

**Transition:** "Does giving each strand more reads fix dropout? No."

---

### Slide 11 - E2 coverage: copies versus erasure coding (10:30-11:15)

**Message:** More read copies cannot resurrect a dropped strand, because dropout removes the strand and all its copies.

**Say:**
> "This is the hardest mixed condition - 20 percent dropout plus 0.5 percent substitution -
> with one, two, four and eight copies. None and fountain stay at zero at every copy level.
> XOR recovers 4 of 12 at four copies and 2 at eight; hybrid recovers between 2 and 5. The
> mechanism is simple: copies only help when the strand survives; dropout removes the
> template itself. The non-monotonic numbers are explained by RNG coupling - changing the
> copy count changes how many random draws are consumed, so the copy levels are not paired
> on the same dropout realisations. So treat this as a structural lesson, not a precise
> ranking of copy numbers."

**Point to:** flat zero lines for none/fountain; mention the caveat box.

**Transition:** "When every single read is damaged, can consensus rescue the data?"

---

### Slide 12 - E3: consensus reconstruction (11:15-12:15)

**Message:** Consensus recovers read sets that direct decoding rejects, at 30-100x higher runtime; medoid fails indels; alignment/trace/auto recover all five sets.

**Say:**
> "Here is a single short archive where every read was deliberately damaged. Direct decoding
> recovers zero of five sets. Medoid recovers two of five: it handles substitutions because
> an existing read has the right length, but fails indels because it inherits length changes.
> Auto, alignment and trace recover all five. The price is on the right: direct decoding is
> tens of milliseconds, while consensus takes hundreds to thousands of milliseconds; trace is
> roughly two to three times slower than alignment. Graph edges show all pairs passed the
> threshold. The caveat is small n: two replicates for controlled substitutions, two for
> controlled indels, and one channel-simulated indel set."

**Point to:** both charts.

**Transition:** "Can we fetch one object without decoding the whole pool?"

---

### Slide 13 - E4: fetch latency and random access (12:15-13:15)

**Message:** Fetch scales linearly; decode dominates; software-indexed fetch is 11.2x cheaper than a full-pool scan.

**Say:**
> "For clean default-XOR archives, total fetch rises from 2.56 milliseconds at 256 bytes to
> 503.84 milliseconds at 64 KiB. Lookup is negligible; read simulation is about a third and
> decoding is 58-61 percent of the total. In a pool of twelve distinct 4 KiB objects, fetching
> one target takes 30.5 milliseconds on average, versus 341.8 milliseconds to scan and decode
> all twelve - an 11.2x saving. The caveat is important: the index is a Python dictionary,
> not PCR primers or hybridisation, so this is an upper bound on the software indexing
> benefit, not a prediction of lab retrieval latency."

**Point to:** the two charts and the 11.2x callout.

**Transition:** "E5 zooms into the redundancy knobs."

---

### Slide 14 - E5: redundancy sweeps (13:15-14:15)

**Message:** Each mechanism has a threshold; overhead is the price of crossing it; hybrid g4+f0.5 is the cheapest 12/12 option under 12% dropout in this sweep.

**Say:**
> "Under 0.8 percent substitution with no outer parity, RS budgets of zero, four and eight
> all fail 0 of 12; rs=16 jumps to 9 of 12 at 1.376x overhead; rs=24 and 32 recover 12 of 12
> at 1.462x and 1.548x. Under 12 percent dropout, smaller XOR groups do better but cost more:
> group 2 gets 10 of 12 at 2.011x, while group 8 gets 6 of 12 at 1.530x. Fountain redundancy
> goes from 4 of 12 at 0.25 up to 12 of 12 at 2.0 but at 3.933x overhead. In this sweep,
> hybrid group 4 plus fountain 0.5 gives 12 of 12 at 2.371x - the most efficient full-recovery
> point under that channel. Caveat: one payload and twelve seeds per point, so this is a map
> of mechanisms and thresholds, not universal optimal settings."

**Point to:** RS chart and the right-hand summary table.

**Transition:** "Could an automated optimizer pick these settings for us?"

---

### Slide 15 - E6: optimizer versus fixed baselines (14:15-15:00)

**Message:** The optimizer helps in moderate and dropout-heavy regimes but not in cost terms in the mild regime; evaluation is small.

**Say:**
> "The optimizer calibrates on three seeds and is evaluated on six unseen seeds, choosing six
> plans out of 360 candidates. In the mild profile, default XOR already gets 6 of 6 at 1.44x
> overhead, while the optimizer also gets 6 of 6 but spends 2.23x - no reliability gain for
> more cost. In the moderate profile, the optimizer gains one seed: 6 of 6 versus 5 of 6 for
> both default and robust hybrid. In the dropout-heavy profile, it finds a lean XOR plan with
> group 5, getting 6 of 6 at 1.60x - close to default overhead and much cheaper than the
> 3.55x robust hybrid. With six evaluation seeds, don't over-read one-seed differences: the
> honest conclusion is that optimizer value depends on the regime and must be compared
> against strong defaults."

**Point to:** the three profile rows and the plan details.

**Transition:** "Last experiment: can random data even be encoded under strict sequence constraints?"

---

### Slide 16 - E7: sequence constraints and mask budget (15:00-15:45)

**Message:** Adaptive masks are mandatory for high-entropy random payloads; limit 16+ succeeds; extra search buys GC margin, not yield, at linear time cost.

**Say:**
> "With adaptive masks off, none of five random 1 KiB payloads can meet GC 0.35-0.65 and a
> homopolymer limit of four. A tiny budget of 8 also fails all five. From 16 candidates upward,
> all five succeed. The median encode time grows roughly linearly with the search limit:
> 0.065 seconds at limit 16, up to 0.915 seconds at 256. The observed GC range also narrows
> toward 0.5 as the budget grows. The default limit of 64 sits on the flat part of the yield
> curve and buys extra headroom at about a quarter of a second. This is specific to random
> high-entropy payloads; structured data may behave differently."

**Point to:** yield chart on the left, time chart on the right.

**Transition:** "So what does all of this actually let us claim?"

---

### Slide 17 - What the evidence supports - and what it does not (15:45-16:45)

**Message:** Mechanism-level claims are supported inside this simulator; physical, universal and universal-optimal claims are not.

**Say:**
> "Supported: linear scaling of encode and fetch time; a clean split between inner RS for
> substitutions and outer erasure coding for dropout; copies alone do not replace erasure
> coding; consensus rescues damaged read sets at a runtime cost; indexed software access is
> 11.2x cheaper in a 12-object pool; optimizer value is regime-dependent; masks are required.
> Not supported: any claim of physical synthesis, storage, retention or sequencing; any
> prediction of PCR-based lab retrieval; any universal best scheme; any claim that 6/12 versus
> 7/12 is statistically settled; or any claim of a new coding algorithm. Limits: twelve seeds
> per cell, six held-out seeds, one implementation, one machine, a simple channel model."

**Point to:** two columns and the bottom strip.

**Transition:** "So is this a good topic for a master's?"

---

### Slide 18 - Is this a good MSc topic? (16:45-18:00)

**Message:** Strong, honest MSc pilot: good seed for a supervised thesis; not yet a thesis by itself; best fit in coding theory, bioinformatics or systems.

**Say:**
> "My honest assessment: as a standalone MSc thesis, not yet. As a seed for one, yes -
> provided a supervisor helps expand it. Strengths: the workflow is complete and reproducible;
> the SHA-256 gate and 1,948 checks make results trustworthy; there are clear mechanism-level
> findings and a clean software-only path with low cost and risk. Gaps: small samples give
> wide intervals; the channel is simple; retrieval is a dictionary lookup; it relies on one
> implementation and one machine; and it offers no new coding theory or wet-lab evidence.
> With six to twelve months of supervised work, it can become a strong MSc project. The fit
> is strongest with professors working in coding theory and communications, bioinformatics
> or synthetic biology, or computer systems and data storage. I would not pitch it as a
> finished contribution; I would pitch it as a reproducible pilot with clear next questions."

**Point to:** the three columns (strengths / gaps / verdict).

**Transition:** "Concrete next steps I can own."

---

### Slide 19 - What I can do next for DNA (18:00-19:00)

**Message:** Three realistic directions: A algorithmic benchmark (software-only, most feasible); B simulation-to-wet-lab calibration (needs a lab); C retrieval and systems (primer-aware software).

**Say:**
> "Direction A, the most feasible without a lab, is a properly powered benchmark: fifty to
> two hundred seeds per cell, multiple payload classes, more realistic channels such as
> burst indels and asymmetric substitutions, strong baselines, pre-registered endpoints,
> and an open benchmark paper. Direction B is simulation-to-wet-lab validation: calibrate
> the simulator to public sequencing data, then compare predicted and measured recovery
> for a designed pool - that needs a wet lab and biosafety approval. Direction C is retrieval
> and systems: add primer/address matching with mismatch and dropout, scale pools into the
> hundreds or thousands, model index loss, and report an end-to-end cost model. Next thirty
> days: write the v2 protocol and run a seed pilot. Three to six months: the full benchmark.
> Six to twelve months: manuscript and thesis, with an optional wet-lab collaboration."

**Point to:** the three direction cards and timeline.

**Transition:** "How do I get a professor to supervise this?"

---

### Slide 20 - How to approach a professor (19:00-19:45)

**Message:** Be specific, prepared and brief; make it easy for the professor to see a fit and a feasible project.

**Say:**
> "Six steps. First, shortlist six to ten professors whose recent work is actually in coding
> theory, bioinformatics, DNA storage or storage systems - read two or three papers each,
> and check whether they are taking MSc students next term. Second, prepare a small package:
> a one-page brief, a two-page CV, the repository link, the report PDF and a short deck.
> Third, send a tailored email of under 200 words, naming one specific paper of theirs and
> one concrete idea. Fourth, if no reply, send one polite follow-up after seven to ten days.
> Fifth, in the meeting, lead with a three-minute demo and be explicit about limitations;
> ask about current projects, funding, supervision style, and whether a software-only MSc
> is possible in their group. Sixth, after the meeting send a thank-you note and a one-page
> summary, then apply formally. Do not mass-email, do not overclaim wet-lab results, and do
> not send huge attachments."

**Point to:** the checklist; mention the next slide is a copyable email template.

**Transition:** "I have put a concrete template on the next slide."

---

### Slide 21 - Outreach email template (19:45-20:15; optional in short talks)

**Message:** A short, specific, respectful email beats a long generic one.

**Say:**
> "This is the template I can adapt for each professor. It is about 150 words: who I am,
> one sentence on what I built with concrete numbers, one sentence connecting to their work,
> the links, and a small ask - a 15-minute online meeting to discuss MSc supervision.
> The one-page brief and CV go as attachments; the code and report are links."

**Do not read the whole template aloud** - let the audience scan it.

**Transition:** "Everything is public and reproducible."

---

### Slide 22 - Reproducibility, links, questions

**Message:** The public repo, release and verifier let anyone reproduce or challenge the pilot.

**Say:**
> "Everything is on GitHub under MIT licence, with release v1.0.0 and the report PDF attached.
> `python run_lab.py verify` re-checks all 1,948 assertions; the eight unit tests and the
> GitHub Actions workflow pass. If you want to read one document first, read the reading
> guide in `docs/READING_GUIDE.md`, then the report. Thank you - I am happy to take questions."

**Q&A:** see the question bank below.

---

## Q&A preparation

1. **Were any experiments done in a lab?**  
   No. No synthesis, storage, PCR or sequencing. Every number is from the OligoArk 0.6.0
   channel simulator and pure-Python code.

2. **What is new here?**  
   Not a new codec. An open, instrumented evaluation: indexed pool, strict SHA-256 gate,
   seven controlled experiments, statistics, verifier and reproducible report around
   OligoArk's existing mechanisms. The honest framing is "measurement and benchmark study".

3. **Why is 12/12 not proof of 100%?**  
   With 12 trials the Wilson 95% interval is roughly 76-100%. The data are compatible with
   a true rate as low as ~76%. Larger seed counts are the main work for a full study.

4. **Why did every scheme fail at 1.0% substitution?**  
   The default inner RS has 8 parity symbols. At that load, frames across many strands are
   overwhelmed; the outer erasure codes then lack enough decodable chunks. Increasing RS
   parity is the relevant lever (E5: rs=24 recovers 12/12 at 0.8% substitution).

5. **Why did more read copies not fix dropout?**  
   The simulator drops the entire strand and all its copies together. Copies help only
   when the strand survives but reads are noisy. That is also how erasure coding is useful:
   it rebuilds missing chunks from surviving ones.

6. **Why did medoid fail indels?**  
   Medoid returns an existing read from the cluster. An insertion or deletion means that
   read has the wrong length; alignment builds a column-wise consensus that can correct the
   length difference. Trace does more work for the same recovery in E3.

7. **Is 11.2x realistic for real DNA random access?**  
   No. It is a Python dictionary lookup versus decoding the whole pool. Real random access
   uses primers and hybridisation, with bias, crosstalk and dropout. Treat 11.2x as an
   upper bound on the indexing benefit in software.

8. **What is the biggest threat to validity?**  
   The channel model is simple and uncalibrated: independent per-base edits plus whole-strand
   dropout, no PCR bias, no burst errors, no length-dependent loss. Results are conditional
   on that model. The second threat is small sample sizes.

9. **Why does E1's 64 KiB clean fetch (451 ms for XOR) differ from E4's (504 ms)?**  
   They are different measurement setups and repeat counts; timings also vary with machine
   load. Compare timings within an experiment, not across experiments. Counts are stable.

10. **Could this be published?**  
    As a standalone paper, probably not yet. It could become a benchmark/tool paper after
    larger seeds, more channel regimes, multiple payload classes and a real retrieval model -
    ideally with a supervisor and independent replication.

11. **What would you do first with a supervisor?**  
    Pre-register the primary endpoints, expand seed counts (e.g. 50 screening, 200
    confirmation), add payload classes, and add channel models beyond independent per-base
    errors. Direction A is software-only and lowest risk.

12. **What about the optimizer result - does it "work"?**  
    Only conditionally. It matches robust hybrid in the dropout-heavy profile at much lower
    overhead, and gains one recovery in the moderate profile, but is dominated by default
    XOR in the mild profile. With six evaluation seeds and six of 360 candidate plans, this
    is a hypothesis to test at scale, not a settled conclusion.

---

## Short talk routes

**15-minute talk (about 12-13 slides):** 1, 2, 3, 4, 5, 6, 9, 10, 12, 13, 14, 17, 18, 19, 22.
Skip E2 coverage, E6, E7, and the email template unless asked; say "backup slides are in the deck".

**5-minute lightning talk (5-6 slides):** 1 -> 4 -> 10 -> 13 -> 18 -> 22.  
One sentence each: what it is; how it works; the noise result; random access; honest verdict;
where to find it.

**2-minute elevator pitch (memorise):**
> "I built an in-silico DNA data-storage testbed on OligoArk 0.6.0. It encodes bytes to
> constrained DNA, stores them in an indexed pool, simulates noisy sequencing, fetches and
> decodes objects, and accepts only exact SHA-256 matches. In seven experiments I found
> linear scaling, a clear split between inner Reed-Solomon for substitutions and outer
> erasure codes for whole-strand dropout, that read copies cannot replace erasure coding,
> that graph consensus rescues indels at a runtime cost, and that indexed software random
> access is 11.2x cheaper than a full pool scan. All results are simulated software
> measurements; the code, report and 1,948-check verifier are public on GitHub. It is a
> reproducible MSc pilot, not wet-lab evidence."

---

## Delivery notes

- **Time check:** after slide 8 you should be about 8 minutes in; after slide 17 about
  17 minutes in.
- **Show the charts, do not read every axis label.** Point to columns/rows in the heatmap.
- **Repeat the scope line** after E2/E3 and again at the end; it prevents the most common
  misunderstanding.
- **Numbers to know cold:** 7 experiments, 14 figures, 1,948 checks, 8 unit tests,
  20 size-scheme cells; 64 KiB encode 13.62 s to 18.42 s; overhead 1.28x to 1.76x;
  fetch 2.56 ms to 503.84 ms; 11.2x random access; E2 15% dropout XOR/hybrid 4/12;
  E3 direct 0/5 vs auto/alignment/trace 5/5; E5 rs=24 12/12 at 1.462x; E6 mild default
  6/6 at 1.44x; E7 masks off 0/5 vs limit >=16 5/5.
- **Do not say:** "we stored data in DNA", "our codec", "11x faster than PCR retrieval",
  "proves the best scheme", or "ready for publication". Do say: "in-silico", "on these
  seeds", "within this simulator", "a reproducible pilot".
- **If a professor asks for the shortest path into the work:** send the repo URL, the
  reading guide, `docs/report.pdf`, and this deck. Only attach the one-page brief and CV.
