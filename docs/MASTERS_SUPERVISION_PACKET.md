# From Pilot Project to MSc Supervision: Publication and Outreach Packet

This document explains how to use the DNA Storage Virtual Lab as the basis for
approaching a potential MSc supervisor, how to publish the repository safely,
and how to decide whether this topic is a good fit for a master's project. It
is written for the project author; the email templates are ready to adapt.

> **Positioning in one sentence.** The current repository is a reproducible
> **in-silico pilot study and software testbed**, not a completed MSc thesis and
> not a peer-reviewed publication. Its value to a supervisor is that it
> demonstrates a working method, a bounded research question, preliminary data
> and a clear plan for a larger study.

---

## 1. What is already strong (and what is not)

### Strong enough to show a supervisor

- **A complete, runnable workflow:** encode -> store -> simulated noisy channel
  -> targeted fetch -> decode/reconstruct -> SHA-256 verification, built on a
  released research package (OligoArk 0.6.0).
- **Seven controlled experiments:** payload scaling, noise tolerance, read
  coverage, consensus reconstruction, fetch latency/random access, redundancy
  sweeps, held-out codec optimization and sequence-constraint/mask budget.
- **Strict success criterion:** every "recovered" result passes an exact byte
  and SHA-256 gate; trial counts and Wilson 95% intervals are reported.
- **Reproducibility:** deterministic seeds, raw per-trial CSV rows, JSON
  summaries, a run manifest, 14 generated figures and an automated verifier
  (`python run_lab.py verify`).
- **Explicit scope control:** all claims are labelled in-silico; the report
  states what the simulator does not model (synthesis, PCR, storage chemistry,
  primer-based retrieval, real sequencing error profiles).

### What it is not

- It is **not wet-lab evidence** and cannot support claims about physical DNA
  density, synthesis cost, sequencing latency or archive lifetime.
- It is **not a novel codec or a new theorem**: the coding and reconstruction
  methods come from OligoArk and the wider literature. The contribution so far
  is an independent, instrumented evaluation.
- It is **not statistically large**: 12 seeds per noise cell, 6 held-out
  optimizer seeds, 2 controlled-replicate sets. Confidence intervals are wide
  and single-trial differences should not be over-interpreted.
- It is **not yet peer reviewed**: a GitHub repository and an arXiv/Zenodo
  posting are dissemination, not peer-reviewed publication.
- It is **not a full MSc thesis**: it is a promising first chapter/pilot that
  needs a supervisor to sharpen the research gap, scale the evaluation and add
  an original contribution.

### How to describe it honestly in one paragraph

> I built an in-silico DNA data-storage virtual lab on OligoArk 0.6.0 and ran a
> seven-experiment pilot comparing redundancy schemes (none, XOR parity,
> fountain, hybrid, Reed-Solomon parity) and decoding strategies (direct vs
> graph/consensus) across substitution, dropout and indel channels. The lab
> enforces a strict SHA-256 recovery gate, repeats each condition across fixed
> seeds, reports Wilson intervals, regenerates 14 figures and includes an
> automated results verifier. The pilot suggests clear trade-offs - RS parity
> for base substitutions, outer XOR/fountain/hybrid redundancy for whole-strand
> dropout, consensus for indel-damaged reads - but all results are simulated on
> one pure-Python implementation. I would like to develop this into an MSc
> project on [research direction], with your supervision.

---

## 2. Publish the repository first

A clean public repository gives a supervisor something concrete to inspect.
Do these steps in order.

### 2.1 Before the first push

1. **Decide on authorship metadata.** Replace "DNA Storage Virtual Lab
   contributors" with your name in `LICENSE` and `CITATION.cff` if you want
   your name attached; add your real name/email only if you are comfortable
   making them public.
2. **Check for personal paths or secrets.** Do not commit `.pydeps/`,
   `__pycache__/`, virtual environments, personal PDFs, browser profiles or
   credentials. Use the provided `.gitignore`. Search for your Windows username
   in generated logs before pushing:
   `git grep -n -i "users\\\\"` (fix or exclude logs that contain it).
3. **Keep the generated results.** Commit `results/`, `figures/` and `docs/` so
   that a visitor can inspect the evidence without rerunning the suite.
4. **Run the complete check from a clean state** (see Section 2.4).
5. **Choose visibility.** Make the repository public if you are ready for
   anyone to see it. A private repository is fine for a first email, but open
   access lets a supervisor verify reproducibility immediately.

### 2.2 Create the GitHub repository

Authenticate the GitHub CLI once (the repository has already been prepared
locally):

```powershell
gh auth login --hostname github.com --git-protocol https --web
gh auth status
```

Then create the remote and push. Example repository name:
`dna-storage-virtual-lab`.

```powershell
cd research-on-DNA

# Create a public repo, push the current branch, and set the remote
gh repo create dna-storage-virtual-lab --public --source=. --remote=origin --push
```

Set the description and topics:

```powershell
gh repo edit --description "In-silico DNA data-storage virtual lab (OligoArk 0.6.0): encode, store, fetch and decode with SHA-256 verification"
gh repo edit --add-topic dna-data-storage,in-silico,simulation,reproducibility,reed-solomon,fountain-codes,bioinformatics
```

Update the placeholder repository URL in `CITATION.cff` afterwards and commit
the change.

### 2.3 Make it citable and discoverable

- **Zenodo DOI (optional but useful):** log in at <https://zenodo.org> with
  GitHub, enable the repository in Zenodo's GitHub integration, then create a
  GitHub Release (for example `v1.0.0`). Zenodo archives the release and issues
  a DOI. Put the DOI and `https://github.com/<you>/dna-storage-virtual-lab` in
  the report header, CV and supervisor email.
- **Repository files to check before release:** `README.md` (what/why/how),
  `LICENSE`, `CITATION.cff`, `requirements.txt`, `docs/report.pdf` (or
  `report.html`), `docs/result-notes.md`, `docs/USER_GUIDE.md` and this packet.
- **Never commit `.pydeps/`.** A fresh user installs the one real dependency
  with `python -m pip install -r requirements.txt`.

### 2.4 Prove reproducibility from a clean clone

Do this on a clean clone (replace the URL after pushing):

```powershell
git clone https://github.com/<you>/dna-storage-virtual-lab.git clean-check
cd clean-check
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python run_lab.py demo --size 1024 --scheme hybrid
python run_lab.py verify
python run_lab.py all
```

`python run_lab.py all` runs all seven experiments, rebuilds the figures and
report, and finishes with the verifier. It takes roughly 3-5 minutes in pure
Python depending on the machine. Recovery counts should reproduce exactly for
the same code version and seeds; wall-clock times will vary.

### 2.5 What "publishing" does and does not mean

| Route | What it gives you | When to use it |
| --- | --- | --- |
| Public GitHub repo (+ Zenodo DOI) | Citable software/data, visible evidence, feedback | Now, before contacting supervisors |
| Preprint (arXiv/OSF) | Time-stamped public draft, not peer reviewed | Only after supervisor input and a substantially expanded study |
| Workshop/conference paper | Peer-reviewed feedback; good MSc milestone | With a supervisor, after a focused contribution and larger experiments |
| Journal paper | Broadest peer-reviewed reach; much longer review cycle | Usually after a strong thesis chapter, not from this pilot alone |
| MSc thesis | Degree deliverable; requires original contribution and examination | The goal we are planning toward |

Do not submit this pilot to a journal as a standalone paper without a
supervisor. It is better used as a conversation starter, a methods chapter or
the seed of a stronger study.

---

## 3. What an MSc project could become

Supervisors look for a question that is **focused, answerable with available
resources, and not already solved**. Below are three possible directions. Pick
one primary direction and one backup; do not propose all three at once.

### Option A - Algorithmic benchmark and extensions (most feasible without a wet lab)

**Working title:** *How do redundancy, channel models and reconstruction
strategies interact in DNA data storage? A reproducible simulation benchmark.*

- **Gap:** results are fragmented across incompatible simulators; many papers
  report recovery at different payload sizes, error rates and overheads, and
  few compare simple baselines against optimizers under the same strict
  SHA-256 gate.
- **Research questions:** (1) How do RS parity, XOR group size, fountain
  redundancy and combined schemes trade overhead against substitution, indel
  and dropout tolerance? (2) When does multi-read consensus beat stronger
  inner/outer coding? (3) Under what channel regimes does a calibrated codec
  optimizer outperform simple fixed baselines on held-out seeds, and at what
  computational cost?
- **Method:** harden the present lab, add more channel regimes (burst
  insertions/deletions, asymmetric substitutions, length-dependent dropout),
  more payload types (structured, compressed, random), repeated independent
  seed blocks, larger optimizer search and multiple codec baselines. Pre-register
  the primary outcomes; report effect sizes with confidence intervals.
- **New contribution:** a systematic benchmark and decision guide, plus
  perhaps an improved calibration/selection procedure with an explicit
  overhead budget.
- **Needs:** one workstation; no lab. Good fit for a computational supervisor
  in coding theory, information theory, algorithms or data systems.

### Option B - Hybrid simulation-to-wet-lab validation (strongest impact, needs a lab partner)

**Working title:** *From simulated oligo pools to physical DNA storage: how
well do software channel models predict retrieval and decoding?*

- **Gap:** software channels are convenient but may mis-rank coding schemes if
  real synthesis/sequencing errors are context-dependent or bursty.
- **Research questions:** (1) Which simulated error parameters best match a
  small real oligo pool? (2) Do the pilot's codec rankings hold on real reads?
  (3) How do PCR bias, strand loss and primer-based retrieval alter the
  Pareto frontier of overhead versus recovery?
- **Method:** design a small, safety-reviewed oligo library (for example a few
  hundred strands encoding a bounded payload), synthesize it through an
  academic or commercial provider, sequence it, and fit/compare channel models
  against real read data. Include negative controls and replicate libraries.
- **New contribution:** an empirically calibrated channel model and evidence
  on which in-silico conclusions transfer.
- **Needs:** a lab supervisor, biosafety review, consumables budget, ordering
  and sequencing time. Start this only if a supervisor has the lab and budget;
  DNA synthesis of arbitrary data-bearing sequences requires institutional
  approval.

### Option C - Systems and retrieval focus (good for computer-systems supervision)

**Working title:** *Indexed retrieval, metadata and end-to-end cost models for
DNA-based object storage.*

- **Gap:** most studies measure coding recovery, while practical object storage
  needs addressing, random access, metadata overhead, failure recovery and
  predictable tail latency.
- **Research questions:** (1) How do pool size, object count and addressing
  scheme affect random-access cost and reliability? (2) What metadata and
  index layout keeps recovery possible under strand loss? (3) How should an
  optimizer choose codecs when retrieval cost and storage overhead both count?
- **Method:** extend the virtual lab with realistic primer/address models,
  multi-object pools, index-loss experiments, queueing/cost models and tail
  latency; compare against sequential and partitioned retrieval strategies.
- **New contribution:** a retrieval-aware architecture and evaluation
  framework for DNA object stores.
- **Needs:** a systems/data-storage supervisor; no wet lab required, though
  realism should be validated against published experimental data.

### Possible thesis arc (12 months, full-time; stretch to 18-24 months part-time)

| Months | Focus | Milestone |
| --- | --- | --- |
| 1-2 | Literature review; define gap and research questions; refine protocol | Supervisor-approved proposal and ethics/data-management check if applicable |
| 3-4 | Strengthen testbed; add baseline codecs/channels; pilot experiments | Reproducible v2 lab with tests and benchmark configuration |
| 5-7 | Main experimental campaign; larger seed blocks; sensitivity analysis | Complete results tables, figures and statistical analysis |
| 8-9 | Extension or validation (new selection method, retrieval model or wet-lab comparison) | Original contribution and robustness checks |
| 10-11 | Write thesis/paper; independent replication on a clean clone | Draft submitted to supervisor; reproducibility package |
| 12 | Revise, deposit data/code, submit thesis/paper | Final thesis and public repository release |

### Candidate paper titles (only after the work is done)

- *Overhead versus resilience in DNA data storage: a controlled in-silico
  comparison of Reed-Solomon, XOR, fountain and hybrid coding*
- *When does consensus reconstruction pay off for noisy DNA reads? A
  multi-channel simulation study*
- *Retrieval-aware codec selection for DNA object storage*

### Publication venues to discuss with a supervisor

- Workshops/short papers first: DNA computing and molecular programming
  venues, bioinformatics workshops, ACM/IEEE storage or coding workshops.
- Journals: bioinformatics/computational biology venues, IEEE/ACM storage or
  communications venues, or DNA-computing specialist journals. Ask the
  supervisor which venue fits the department's expectations; do not choose
  based on this list alone.

---

## 4. Finding and approaching a supervisor

### 4.1 Who to target

Look for faculty whose **recent** work touches at least one of these:
bioinformatics/algorithms, coding theory/information theory, synthetic
biology/molecular computing, data storage systems, or computational biology of
DNA. Use university profile pages, Google Scholar, recent papers, and the
reference list of this report. A supervisor does not need to be a DNA-storage
specialist: a coding-theory supervisor can supervise the coding/evaluation
parts, and a wet-lab co-supervisor can cover the biology.

### 4.2 What to verify before emailing

- Are they currently accepting MSc students (check profile/group page or ask
  the department)?
- Do they have recent publications or projects in a relevant area (last ~3
  years)?
- What are the faculty/department requirements for an MSc by research or
  MSc project (coursework, proposal, ethics, length, funding)?
- Do you need a preliminary expression of interest before a formal
  application? Many programmes require a supervisor to agree informally first.

### 4.3 Outreach sequence

1. **Day 0:** Send one concise email (Section 4.4) with repository link and a
   1-2 page CV or link to your profile. Attach nothing large; link to the PDF.
2. **Day 5-7:** If no reply, send a short follow-up with one new piece of
   information (for example a new figure or a concrete question). Do not send
   repeated reminders.
3. **If interested:** propose a 20-minute online meeting. Send a 1-page agenda:
   your background, what the pilot shows, three possible directions, and the
   decision you need from them.
4. **After the meeting:** send a thank-you note with a short summary of what
   you agreed and next steps. Ask explicitly whether they can supervise you or
   can recommend a colleague.
5. **Parallel outreach:** contact 5-10 carefully chosen faculty, not a generic
   mass email. A rejection or no reply is normal; it is not a judgement of the
   project.

### 4.4 Email template (short version)

**Subject:** MSc supervision enquiry - in-silico DNA data-storage benchmark (reproducible pilot)

Dear Dr [Surname],

I am [Name], [current degree/role] at [institution], and I am preparing an MSc
application in [programme]. I am looking for a supervisor in [area].

I have built a small, reproducible DNA data-storage virtual lab on OligoArk
0.6.0. It encodes/decodes payloads through a simulated oligo pool and noisy
channel, compares Reed-Solomon, XOR, fountain and hybrid redundancy and direct
versus graph-consensus decoding, and gates every recovery by SHA-256. All
results are explicitly in-silico. A seven-experiment pilot report, source code
and an automated results verifier are available here:

- Repository: [GitHub URL]
- Report: [repository URL to docs/report.pdf or HTML]

The pilot found the expected separation between substitution errors (helped by
inner RS parity) and whole-strand dropout (needing outer XOR/fountain/hybrid
coding), and showed that consensus reconstruction rescues some reads that
direct decoding rejects, at a runtime cost. I would like to develop this into
an MSc project on [one direction], for example by [one concrete next step].

Would you be open to supervising or advising such a project, or could you point
me to a colleague or programme contact who might be a better fit?

Best regards,
[Name]
[Email] | [GitHub/website] | [CV link]

### 4.5 Email template (if the supervisor is a coding theorist)

Use the same opening, then replace the direction paragraph with:

> I am interested in how inner Reed-Solomon and outer erasure/fountain coding
> interact under substitution, indel and dropout channels, and in whether a
> calibrated codec selector can beat fixed baselines on held-out channel
> conditions. The pilot's confidence intervals are wide because the seed count
> is small, so a core MSc contribution would be a properly powered benchmark
> and possibly a simple, well-motivated selection rule.

### 4.6 Email template (if the supervisor is a wet-lab or synthetic-biology PI)

Use the same opening, then replace the direction paragraph with:

> I would like to test which of these simulation findings survive contact with
> real oligo synthesis and sequencing. The first stage could be purely
> computational - fitting the simulator's error parameters to an existing
> public DNA-storage dataset - before proposing a small, safety-reviewed pool.
> I would need guidance on feasibility, biosafety and whether a co-supervisor
> in coding or bioinformatics would be appropriate.

### 4.7 Meeting questions

- Which part of this pilot is genuinely novel enough for an MSc, and which is
  already standard practice?
- What would you expect the main contribution to be: a benchmark, a method, a
  system, or an empirical validation?
- How many seeds/trials and which baselines would make the evaluation credible?
- What resources (compute, sequencing budget, student funding) are available?
- Which programme requirements (ethics, data management, thesis length) apply?
- How often do you meet students, and how do you prefer to give feedback?
- At the end: "Based on this conversation, do you think you could supervise
  me, or should I look elsewhere?"

---

## 5. How this pilot helps you decide about a master's

Use the project as a structured test of your interest, not just a credential.

1. **What did you enjoy most?** Coding and experiment design -> Option A/C.
   Literature and theory -> Option A with a coding theorist. Biology and lab
   work -> Option B, but check that you have the right undergraduate chemistry/
   biology background.
2. **What did you find frustrating?** Long simulation runs and messy data are
   normal in research. If you can tolerate debugging and re-running experiments
   without losing motivation, that is a good sign for a research MSc.
3. **Try a 4-6 week mini-extension before committing.** Add one channel (for
   example burst deletions), double the seed count, and write a 2-page result.
   If you enjoy the process and want to answer the new questions, you are
   probably ready for a research MSc. If you only liked finishing the pilot,
   a taught MSc or a systems project may fit better.
4. **Check the degree type.** An MSc by research / MRes requires a substantial
   research contribution and a supervisor; a taught MSc may only need a
   smaller dissertation. Ask the potential supervisor and programme director
   which one your intended career path needs.
5. **Ask about funding and timeline before you fall in love with a topic.**
   A good project with no supervisor or funding is not a real option; a good
   enough project with a supportive supervisor often is.
6. **Red lines.** Do not commit to wet-lab work without a lab supervisor,
   safety approval and budget. Do not claim your simulation is a real DNA
   storage system. Do not pay for publication fees without checking the venue
   and supervisor advice.

### Honest decision checklist

| Question | If "yes" | If "no" |
| --- | --- | --- |
| I can explain the project in 3 minutes without overclaiming | Good thesis candidate | Rewrite the scope first |
| I want to run and debug experiments for months | Research MSc fits | Consider taught MSc or systems role |
| A relevant faculty member replies with concrete feedback | Real supervision potential | Expand your list; revise the email |
| I have a feasible next step needing no unavailable resources | Start the mini-extension | Pick Option A/C first |
| I am comfortable publishing code and negative or weak results | Good open-science fit | Discuss expectations with supervisor |

---

## 6. Suggested repository release checklist

- [ ] `README.md` describes the real repository, quickstart, results and limits.
- [ ] `LICENSE` and `CITATION.cff` have the correct author name and repository URL.
- [ ] `.pydeps/`, `__pycache__/` and local exports are not tracked.
- [ ] `docs/report.pdf` and `docs/report.html` are current and open cleanly.
- [ ] `python run_lab.py verify` passes from a clean clone after
      `pip install -r requirements.txt`.
- [ ] `python run_lab.py all` finishes with verification success.
- [ ] GitHub description and topics are set; repository is public.
- [ ] A tagged release (`v1.0.0`) exists; optional Zenodo DOI is recorded.
- [ ] A link to the repository appears in your CV, personal site and outreach
      email.
- [ ] Any use of the work in a thesis, abstract or preprint follows your
      institution's integrity and supervision rules.
