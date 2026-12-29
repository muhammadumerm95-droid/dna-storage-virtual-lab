# Topic Assessment and Professor Outreach Playbook

**Project:** DNA Storage Virtual Lab (in-silico testbed on OligoArk 0.6.0)  
**Repository:** https://github.com/muhammadumerm95-droid/dna-storage-virtual-lab  
**Release:** https://github.com/muhammadumerm95-droid/dna-storage-virtual-lab/releases/tag/v1.0.0  
**Date:** 29 December 2026

This document answers three questions honestly:

1. Is this a good topic for a master's?
2. What can you do next for DNA research?
3. How do you find, contact and win a professor as a supervisor?

---

## 1. Is this a good topic? The honest verdict

### Short answer

- **As a finished MSc thesis or publishable paper:** **not yet.** It is a reproducible pilot and
  testbed, not a complete study.
- **As the seed of an MSc topic:** **yes - quite good**, if a supervisor helps you expand it.
  It is more than a toy: it has a complete workflow, strict verification, seven controlled
  experiments and a public reproducible release. It is less than a thesis: samples are small,
  the channel model is simple, retrieval is a software index, and there is no new codec or
  wet-lab evidence.
- **Best fit disciplines:** coding theory / information theory / communications; bioinformatics
  and computational biology; computer systems / data storage; interdisciplinary DNA-storage
  groups. Less direct fit: pure wet-lab synthetic biology unless you add a lab component, or
  purely theoretical CS unless you add a formal contribution.

### What makes it strong

| Strength | Why a professor cares |
| :--- | :--- |
| Complete end-to-end workflow | Encode -> store -> noisy channel -> fetch -> direct/consensus decode -> SHA-256 verification is the real abstraction of a DNA storage system, with the wet lab simulated. |
| Strict evaluation gate | Recovery requires exact byte equality and SHA-256 match; nothing partially corrupted is counted. This is a clean, auditable endpoint. |
| Reproducibility | Fixed seeds, deterministic payloads, raw JSON/CSV, manifest, 1,948-check verifier, 8 unit tests, green CI, public repo and release. Supervisors value students who can make work reproducible. |
| Clear mechanism-level findings | Inner RS vs outer erasure coding; copies cannot fix dropout; consensus rescues indels at runtime cost; optimizer is regime-dependent; masks are mandatory. Each is a useful, testable hypothesis. |
| Low-risk, low-cost start | No wet-lab budget is needed for the core work; it runs on a laptop and can be extended immediately. |
| Extension hooks visible | The code exposes chunk size, RS parity, XOR group size, fountain redundancy, masks, decode modes and channel rates, so a larger controlled study is straightforward. |
| Honest scope | The report says what cannot be claimed. Supervisors tend to trust students who draw boundaries clearly. |

### Gaps that stop it being a thesis or paper today

| Gap | Consequence | Fix |
| :--- | :--- | :--- |
| Small samples: 12 seeds/cell in E2/E5, 6 held-out in E6, 5 payloads in E7, 2 replicates in E3 | Wilson intervals are wide; some differences (6/12 vs 7/12; 2/12 vs 4/12) are not established | Pre-register primary endpoints; 50 screening seeds, 200 confirmation seeds; report effect sizes and intervals |
| Simple channel model: independent per-base edits + whole-strand dropout | No PCR bias, burst indels, asymmetric substitutions, length-dependent loss or read-count variation | Add or wrap realistic channel variants; run sensitivity maps; calibrate to public sequencing data |
| Retrieval is a Python dictionary | 11.2x is a software-index upper bound, not biochemical random access | Add primer/address matching with mismatch/dropout; scale pools; model index loss; separate software lookup from biochemical retrieval |
| Single implementation, single machine | Conclusions are conditional on OligoArk 0.6.0 and pure-Python timing | Compare with an independent implementation or at least profile hotspots; report hardware and use relative timing |
| One codec family per mechanism | Rankings might change with stronger codes (LDPC, polar, tailored RS) or better fountain designs | Add stronger baselines under equal overhead/runtime budgets |
| No theoretical novelty | Not a new theorem, code or bound | Either add a well-posed design rule/analysis or position it as a benchmark/measurement paper |
| No wet-lab validation | Cannot make physical density, retention or sequencing claims | Collaborate with a lab for a small designed validation; otherwise keep it software-only |

### A simple scorecard

| Criterion | Rating | Comment |
| :--- | :--- | :--- |
| Clarity of problem | High | Well-defined, timely and easy to motivate |
| Rigour of current pilot | Medium | Complete pipeline and strict gate, but small n and simple channel |
| Novelty of current artifact | Medium-low | Uses existing OligoArk codecs; contribution is evaluation/testbed |
| Feasibility for MSc | High | Software-only route is realistic with a laptop and time |
| Growth potential | High | Clear path to a well-powered benchmark, new channel models, retrieval model, or wet-lab validation |
| Independence | Good | The pilot is self-contained and reproducible; a supervisor can plug in easily |
| Current publication readiness | Low-medium | Needs larger study, related-work depth and a sharper contribution |

### What would make it a strong MSc project

One clear primary contribution, not five weak ones. Pick **one** of:

1. **A pre-registered, well-powered benchmark and codec-selection rule** for DNA storage under
   multiple realistic channel regimes and payload classes. (Most feasible; software-only.)
2. **A realistic retrieval/address model** with primer mismatch, dropout and pool scaling,
   producing an end-to-end cost/reliability model. (Software-only; systems flavour.)
3. **Simulation-to-wet-lab calibration and validation** using public sequencing data and a small
   designed oligo experiment. (Needs a lab supervisor, biosafety review and budget.)

A good MSc thesis title after expansion could be:

- "A reproducible benchmark of redundancy and reconstruction strategies for DNA data storage"
- "From software index to primer retrieval: modelling random access in DNA storage pools"
- "Calibrating DNA-storage channel simulators against public sequencing data"
- "Sequence-constrained encoding under realistic synthesis and sequencing noise"

Different supervisors will prefer different framings. Lead with the one that matches their lab.

---

## 2. What you can do next for DNA

### Direction A - Algorithmic benchmark and selection rule (software-only; recommended first)

**Goal:** Turn the pilot into a properly powered, pre-registered benchmark.

- **Seeds and power:** pre-register primary endpoints (e.g. verified recovery at fixed
  overhead, and encode time). Screen with 50 seeds per cell, confirm key cells with 200.
  Use paired seeds/common random numbers across configurations.
- **Payload classes:** random high-entropy, compressed, structured text, low-complexity
  (e.g. repeated bytes) at several sizes.
- **Channel regimes:** current independent edits + dropout; asymmetric substitution;
  burst insertions/deletions; heterogeneous dropout; read-count variation; optional
  calibration to public datasets.
- **Baselines:** none, default XOR, tuned RS, stronger fountain, hybrid, plus strong
  coding baselines under equal overhead.
- **Analysis:** effect sizes with confidence intervals; robustness tables; a simple
  codec-selection rule that a practitioner could follow.
- **Outputs:** open benchmark dataset, reproducible scripts, MSc thesis, maybe a
  benchmark/tool paper.

**Why it fits you:** almost all of this runs on the existing code; it is low-cost and low-risk.
**What to do in the first 30 days:** write a 2-3 page pre-registration; add a `--seeds` and
payload-class option to E2/E5; run a small seed pilot to estimate runtime before scaling.

### Direction B - Simulation-to-wet-lab validation (needs a lab)

**Goal:** Test whether simulator predictions survive real synthesis and sequencing.

- Find public DNA-storage sequencing datasets (with substitution/indel/dropout statistics)
  and fit simulator parameters to them.
- Re-run the core comparison under fitted parameters and compare rankings with defaults.
- Design a small pool experiment with a wet-lab collaborator: encode payloads, synthesise,
  sequence, decode, compare predicted vs measured recovery.
- **Needs:** a lab supervisor, biosafety approval, consumables budget and a realistic timeline.
  Do not promise wet-lab results before a lab agrees.

**Why it is valuable:** direct physical validation is the strongest impact, but it is also the
highest-risk MSc path. Use Direction A as a backup or first chapter.

### Direction C - Retrieval and systems (software-only; strong CS flavour)

**Goal:** Replace "dictionary lookup" with a model of real DNA random access.

- Add a primer/address layer: address sequences, mismatch probability, cross-talk, dropout
  and read-count effects.
- Scale pools from tens to hundreds/thousands of objects; measure targeted lookup cost,
  false-positive risk and decode cost.
- Model metadata/index loss and recovery.
- Produce an end-to-end cost model and clear separation between software lookup and
  biochemical retrieval.

**Outputs:** a realistic retrieval simulator, scaling study, maybe a systems-style paper.

### What not to do

- Do not try to claim wet-lab results from the simulator.
- Do not bolt on many unrelated features at once; pick one primary contribution.
- Do not spend months perfecting the UI before testing the research question.
- Do not assume the current rankings will survive realistic channels - design the study to
  find out.

### 30/60/90-day plan

| Window | Deliverable |
| :--- | :--- |
| Days 1-30 | Choose direction; write a 2-3 page research brief and pre-registration; add seed/payload-class/channel options; run a small pilot; identify 6-10 professors and send first contacts |
| Days 31-60 | Refine protocol with supervisor feedback; implement new channel variants or retrieval model; run main sweep on a small seed block; draft methods |
| Days 61-90 | Scale to final seeds; analyse with CIs/effect sizes; draft results and a short paper/thesis proposal; decide on optional wet-lab collaboration |

---

## 3. How to find and choose a professor

You do not need to know the professor personally. You need a **specific reason** why your work
fits theirs and a **small, concrete ask**.

### Who to target

Look for professors whose recent work (last 2-3 years) is in at least one of:

- coding theory, error-correcting codes, information theory, communications;
- bioinformatics, computational biology, synthetic biology, DNA computing/storage;
- computer systems, data storage, archival systems, databases;
- interdisciplinary groups working on DNA data storage, molecular data systems or
  storage-channel modeling.

Search sources: university department pages, lab websites, Google Scholar, recent conference
and journal papers (e.g. DNA computing/storage venues, information theory venues,
bioinformatics journals), and authors cited in the literature (for example the DNA Fountain
and random-access papers). Look at **where the last few years' students went** and whether
the group lists MSc projects.

### Shortlist tracker

Create a table with columns:

| Professor | University | Why them (specific paper/project) | Taking MSc students? | Funding/scholarship | Contact date | Follow-up date | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |

Aim for **6-10 names**. Three to five tailored emails are far better than fifty generic ones.
Prefer professors whose work overlaps the direction you actually want to do (A, B or C).

### Qualify each professor before writing

- Are they currently active in DNA storage, coding theory or a related area? Check 2024-2026
  publications, not only old papers.
- Does their group page mention MSc supervision, projects or openings?
- Which of your three directions fits their lab? A coding theorist may care about code design
  and bounds more than wet-lab constraints. A bioinformatics/wet-lab group may care about
  calibration and sequence constraints. A systems group may care about retrieval and scaling.
- What is their preferred contact method and what application route does the department use?

If you tell me your country, university and target MSc program, this list can be tailored to
actual local programs and funding deadlines.

---

## 4. How to contact a professor

### The package to prepare

1. **One-page brief** (see Section 8; export to PDF).
2. **Two-page CV** (education, skills, projects, links).
3. **Repository link** and release link (do not attach the whole repo).
4. **Report PDF** link (or attach a small PDF if the email system allows).
5. **Short deck** (optional; link or attach only if relevant).

### The email principles

- **Subject:** specific and honest, e.g. "MSc supervision enquiry - in-silico DNA storage testbed".
- **Length:** under 200 words; readable on a phone.
- **Specificity:** name one recent paper or project of theirs and state the connection.
- **Evidence:** one sentence on what you built, with one or two concrete numbers.
- **Ask:** a 15-minute online meeting to discuss MSc supervision - not "please supervise me"
  without context.
- **Attachments:** brief + CV only; links for code/report.
- **Honesty:** say "in-silico pilot", not "DNA storage system". Say "I would like to expand
  this into a master's project under your supervision", not "I have a publishable thesis".

### Follow-up and meeting

- If no reply after **7-10 working days**, send one polite follow-up with the same thread.
- If still no reply, leave it and contact the next professor. No repeated chasing.
- If they reply with a short answer or a suggestion, thank them and respond briefly.
- In the meeting: lead with a 3-minute demo/pitch (slides 1, 4, 10, 13, 18); state limitations
  before they ask; ask about current projects, funding, supervision style, expected MSc
  outcomes, and whether a software-only thesis is acceptable in their group.
- After the meeting: send a thank-you email within 24-48 hours, summarise the agreed next step,
  and attach a revised one-page brief if needed. Then follow the department's formal
  application process and mention the contact in your statement of purpose.

### Questions to ask the professor

- Which of your current projects could an MSc student join, and what would be a useful first
  contribution?
- Would you supervise a software-only MSc on benchmarking/retrieval, or do you expect a lab
  component?
- What funding, scholarship or teaching-assistantship options exist, and what are the deadlines?
- What do your recent MSc students publish or produce, and how long do they typically take?
- Which two papers of yours should I read before we speak?
- What would make you consider this a successful MSc project at the end?

### Red flags / things to avoid

- Do not claim to have "cracked DNA storage", "built a DNA storage system", or produced
  wet-lab results.
- Do not mass-email the same generic letter to dozens of professors.
- Do not send huge attachments or a zip of the repo.
- Do not ask a professor to do work (e.g. run experiments or write code) before admission.
- Do not ignore the department's application deadlines and funding route.
- Do not hide that the project is in-silico and small-n; present it as a reproducible pilot
  with clear next steps.

---

## 5. Email templates

Replace everything in `[brackets]`. Keep it under 200 words. Attach the one-page brief and
two-page CV; link the repo and report.

### Template A - General / systems / data storage

**Subject:** MSc supervision enquiry - reproducible in-silico DNA storage testbed

Dear Professor [Surname],

I am [Name], a [current degree/background] student interested in DNA data storage and
storage systems. I read your recent work on [specific paper/project, one sentence on why it
interested me]. It connects closely to a project I have just released.

I built an in-silico DNA storage virtual lab on OligoArk 0.6.0. It encodes bytes into
sequence-constrained DNA strands, simulates noisy sequencing channels, fetches and decodes
objects, and accepts a recovery only when the bytes and SHA-256 match. In seven experiments
it compares redundancy schemes, consensus reconstruction and indexed access; the release is
reproducible, passes 1,948 verification checks, and is documented in a report. All results
are software-only; no wet lab was involved.

I would like to expand this into a proper MSc project, for example a pre-registered benchmark
or a primer-aware retrieval model. Could I ask for a 15-minute online meeting to discuss
whether this could fit your group for [term/year]?

Repository: https://github.com/muhammadumerm95-droid/dna-storage-virtual-lab  
Report: attached / [link]  
Brief and CV attached. Thank you for your time.

Best regards,  
[Name]  
[Email | Website/LinkedIn]

### Template B - Coding theory / information theory

**Subject:** MSc enquiry - RS and erasure-coding trade-offs in a DNA storage testbed

Dear Professor [Surname],

I am [Name], a [background] student with an interest in coding for storage channels. Your
paper [specific paper] on [topic] motivated me to study a question I could test in software:
how inner Reed-Solomon protection and outer erasure coding trade overhead against recovery
under base substitutions versus whole-strand dropout.

I built an in-silico testbed on OligoArk 0.6.0 with a strict SHA-256 recovery gate and seven
controlled experiments. On 12 seeds per cell, RS parity shows a threshold between 0 and 24
parity symbols under 0.8% substitution, while XOR group size and fountain redundancy show
clear dropout trade-offs. The pilot is deliberately small and uses existing codecs, so I am
not claiming new theory.

I would like to develop it into an MSc under your supervision - for example a properly powered
benchmark with stronger baselines and realistic channel assumptions, or a sharper design-rule
question. Would you be open to a short online meeting in the next few weeks?

Repository: https://github.com/muhammadumerm95-droid/dna-storage-virtual-lab  
Brief and CV attached. Thank you.

Best regards,  
[Name]

### Template C - Bioinformatics / synthetic biology / wet-lab

**Subject:** MSc enquiry - in-silico DNA storage testbed; possible calibration/validation

Dear Professor [Surname],

I am [Name], a [background] student interested in DNA data storage. Your work on [specific
paper/project] prompted me to build a software testbed for the encoding and decoding side
before any wet-lab work.

The project is an in-silico DNA storage virtual lab on OligoArk 0.6.0. It encodes random
payloads into DNA under GC/homopolymer constraints, simulates substitutions, indels and
whole-strand dropout, and verifies recovery by exact SHA-256 match. The pilot shows, among
other things, that small mask-search budgets can block encoding entirely on random data and
that read copies cannot replace erasure coding under dropout. It is public and reproducible.

I would like to explore an MSc that connects this to real data or a small validation study -
for example calibrating the simulator to public sequencing error statistics, or designing a
small pool test with a lab. Could I ask for a 15-minute meeting to discuss whether your group
could host such a project for [term/year]?

Repository: https://github.com/muhammadumerm95-droid/dna-storage-virtual-lab  
Brief and CV attached. Thank you for your time.

Best regards,  
[Name]

### Template D - One polite follow-up (after 7-10 working days)

**Subject:** Re: MSc supervision enquiry - reproducible in-silico DNA storage testbed

Dear Professor [Surname],

I am following up briefly on my email below about an MSc project on DNA storage. I realise
this is a busy time of year. If the topic is not a fit for your group, I would be grateful
for a one-line reply so I can look elsewhere; if it is, I would welcome a short online
meeting at your convenience.

Thank you for your time.

Best regards,  
[Name]

### Template E - Thank-you after a meeting

**Subject:** Thank you - MSc DNA storage discussion

Dear Professor [Surname],

Thank you for your time today. I found your point about [specific point] especially useful.
Based on our discussion, I will [concrete next step: read paper X / draft a 2-page proposal /
add a primer-aware retrieval model] and send it to you by [date].

I understand the possible MSc direction would be [one-line summary]. I will also follow the
department's formal application process for [program/year] and keep you informed.

Please let me know if there is anything else I should read or prepare in the meantime.

Best regards,  
[Name]

---

## 6. One-page brief (content; also available as `one_page_brief.md`)

**Title:** DNA Storage Virtual Lab - a reproducible in-silico testbed on OligoArk 0.6.0  
**Author:** muhammadumerm95-droid  
**Links:** repo and release URLs above.

**What it is:** A pure-software DNA data-storage testbed. It encodes bytes into constrained
DNA strands, stores them in an indexed oligo pool, simulates a noisy sequencing channel,
fetches one object, and decodes it with direct or graph-consensus methods. A recovery counts
only when the bytes and their SHA-256 digest match the original.

**What is new / useful:** An instrumented, reproducible evaluation around OligoArk 0.6.0 with
seven controlled experiments (E1-E7), 14 figures, raw JSON/CSV results, an automated
1,948-check verifier and green CI. It provides a clean testbed and baseline for larger studies.

**Selected findings (all in-silico):**
- Encode cost scales linearly: 64 KiB takes 13.62 s (no redundancy) to 18.42 s (hybrid), with
  overhead 1.281x-1.764x; all 20 size-scheme cells met constraints and recovered cleanly.
- Substitutions and dropout need different protection: at 1.0% substitution all schemes failed
  with rs=8; at 15% dropout only XOR and hybrid recovered (4/12).
- Giving each strand up to 8 copies did not fix dropout, because dropout removes the strand
  and all copies together.
- Graph consensus recovered 5/5 read sets where direct decoding recovered 0/5, at a large
  runtime cost (hundreds to thousands of ms).
- Software-indexed random access was 11.2x cheaper than a full 12-object pool decode
  (30.5 ms vs 341.8 ms) - an upper bound on indexing benefit, not a PCR model.
- Adaptive masks were mandatory for strict GC/homopolymer constraints on random payloads
  (0/5 with masks off or limit 8; 5/5 for limits 16+).

**Limitations:** Simulated channel and software index only; no wet-lab synthesis, storage or
sequencing; 12 seeds/cell in E2/E5, 6 held-out in E6, 5 payloads in E7; single machine and
single implementation; not a finished thesis or peer-reviewed publication.

**Possible MSc directions:** (A) pre-registered well-powered benchmark and codec-selection
rule; (B) simulation-to-wet-lab calibration/validation with public or new data; (C) primer-aware
retrieval and pool-scaling systems model.

**Ask:** Advice on whether one of these directions fits the professor's group, and whether
they are able to supervise an MSc starting [term/year].

---

## 7. Decision checklist before committing

- [ ] Have I chosen **one primary direction** (A, B or C) and one backup?
- [ ] Do I have at least 4-6 professors whose recent work is actually related?
- [ ] Is a software-only MSc acceptable in my target program and country?
- [ ] Do I know the application deadlines, funding and scholarship options?
- [ ] Can I commit 6-12 months to the project, including writing and revision?
- [ ] Have I checked that I can explain the pilot honestly in 2 minutes and in 20 minutes?
- [ ] Do I have the report, reading guide, slides and one-page brief ready to send?
- [ ] Have I removed the pseudo-wet-lab language and overclaims from my communications?

If most answers are yes, this is a reasonable and promising MSc topic to discuss with
professors. If a professor tells you the scope is too small or not a fit for their lab, thank
them, ask for one suggestion of another group, and move on.
