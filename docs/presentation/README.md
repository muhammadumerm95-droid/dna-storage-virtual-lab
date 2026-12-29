# Presentation and outreach pack

This folder turns the DNA Storage Virtual Lab into a presentation you can give
and a package you can send to a potential MSc supervisor. Every number is the
recorded in-silico result from `results/`; no wet-lab claim is made anywhere.

## Files

| File | What it is |
| :--- | :--- |
| `DNA_Storage_Virtual_Lab_slides.pptx` | Editable 22-slide, 16:9 deck (built with native PowerPoint shapes, tables and embedded PNG charts) |
| `DNA_Storage_Virtual_Lab_slides.pdf` | Fixed-layout PDF export of the same deck for email or sharing |
| `speaker_notes.md` | Full spoken script per slide, timings, Q&A question bank, 15-minute and 5-minute talk routes, and a 2-minute elevator pitch |
| `OUTREACH_AND_TOPIC_ASSESSMENT.md` | Honest verdict on whether this is a good MSc topic, three next-step research directions with a 30/60/90-day plan, and a detailed professor-outreach playbook with five email templates |
| `one_page_brief.pdf` | Designed one-page A4 brief to attach to a professor email |
| `one_page_brief.html` / `one_page_brief.md` | Editable sources of the one-pager |
| `build_slides.py` | Rebuilds the deck from `figures/*.svg` and exports the PDF through LibreOffice |

## How to use it

1. Read `speaker_notes.md` once end to end and say the golden rule out loud:
   **in-silico software pilot on OligoArk 0.6.0; no DNA was synthesised, stored
   or sequenced**.
2. Rehearse the 20-minute route (all 22 slides). If you have less time, use the
   routes at the end of `speaker_notes.md`: the 15-minute route skips E2
   coverage, E6, E7 and the email template; the 5-minute route is slides
   1 -> 4 -> 10 -> 13 -> 18 -> 22.
3. For a professor email, attach `one_page_brief.pdf` plus a two-page CV and
   link the repository, report and deck. Use Template A/B/C in
   `OUTREACH_AND_TOPIC_ASSESSMENT.md` and replace every `[bracket]`.

## Rebuilding the deck

Dependencies are `python-pptx`, `Pillow`, `lxml`, `XlsxWriter` and
`typing_extensions`, plus Google Chrome or Microsoft Edge for SVG-to-PNG
rendering and LibreOffice for PPTX-to-PDF. In the original workspace these
were installed into the untracked `.pydeps/` folder:

```powershell
$root = "C:\path\to\research-on-DNA"
$py = "C:\Program Files\LibreOffice\program\python.exe"
$env:PYTHONPATH = "$root\.pydeps;$root\src"
& $py "$root\docs\presentation\build_slides.py"
```

The script reads the 14 SVG charts from `figures/`, renders them at 1600 px
wide through headless Chrome, builds the deck, and converts it to PDF with
LibreOffice. If you edit slide text, edit `build_slides.py` (not the PPTX) and
re-run it.

The one-page brief is a standalone HTML/CSS page printed to A4 PDF with
headless Chrome:

```powershell
& "C:\Program Files\Google\Chrome\Application\chrome.exe" --headless=new `
  --disable-gpu --no-first-run --no-pdf-header-footer `
  --print-to-pdf="$root\docs\presentation\one_page_brief.pdf" `
  "file:///$($root -replace '\\','/')/docs/presentation/one_page_brief.html"
```

## Scope reminder

All results shown are simulated software measurements. No DNA synthesis,
storage, PCR or sequencing was performed. The pilot has small samples, a simple
channel model and a software dictionary lookup for retrieval; present it as a
reproducible MSc seed, not as a finished thesis or peer-reviewed paper.
