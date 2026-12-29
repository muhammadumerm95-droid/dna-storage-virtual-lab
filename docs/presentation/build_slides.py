#!/usr/bin/env python3
"""Build the DNA Storage Virtual Lab presentation deck.

Requires: python-pptx, Pillow, and Google Chrome or Microsoft Edge for SVG -> PNG.
The generated deck is written to docs/presentation/ as .pptx and (via LibreOffice)
as .pdf. All figures come from the recorded results in figures/*.svg.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    from pptx import Presentation
    from pptx.util import Inches, Pt
    from pptx.dml.color import RGBColor
    from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.oxml.ns import qn
    from pptx.oxml import parse_xml
    from PIL import Image
except Exception as exc:  # pragma: no cover
    raise SystemExit(
        "Missing build dependency (python-pptx / Pillow). Install with:\n"
        "  python -m pip install --target .pydeps python-pptx Pillow\n"
        f"Original error: {exc}"
    )

ROOT = Path(__file__).resolve().parents[2]
FIG_DIR = ROOT / "figures"
OUT_DIR = Path(__file__).resolve().parent
PPTX_OUT = OUT_DIR / "DNA_Storage_Virtual_Lab_slides.pptx"
PDF_OUT = OUT_DIR / "DNA_Storage_Virtual_Lab_slides.pdf"

FONT = "Segoe UI"
MONO = "Consolas"

# Palette
NAVY = "0B1F3A"
NAVY2 = "12314F"
NAVY3 = "1E3A5F"
INK = "0F172A"
SLATE = "475569"
MUTED = "64748B"
LINE = "CBD5E1"
SOFT = "F1F5F9"
SOFT2 = "F8FAFC"
WHITE = "FFFFFF"
TEAL = "0F766E"
TEAL_D = "115E59"
TEAL_L = "CCFBF1"
BLUE = "1D4ED8"
BLUE_L = "DBEAFE"
GREEN = "15803D"
GREEN_L = "DCFCE7"
AMBER = "B45309"
AMBER_L = "FEF3C7"
RED = "B91C1C"
RED_L = "FEE2E2"
PURPLE = "6D28D9"
PURPLE_L = "EDE9FE"

SLIDE_W = 13.333
SLIDE_H = 7.5
ML = 0.55
CONTENT_W = 12.233
CONTENT_Y = 1.42
CONTENT_BOTTOM = 6.95


def rgb(h: str) -> RGBColor:
    return RGBColor.from_string(h.replace("#", "").upper())


# ---------------------------------------------------------------------------
# SVG -> PNG conversion
# ---------------------------------------------------------------------------

def find_chrome() -> str:
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
        shutil.which("chrome"),
        shutil.which("msedge"),
    ]
    for c in candidates:
        if c and Path(c).exists():
            return str(c)
    raise RuntimeError("Chrome/Edge not found for SVG rendering")


def svg_to_png(svg_path: Path, png_path: Path, chrome: str, tmpdir: Path, width: int = 1600) -> None:
    head = svg_path.read_text(encoding="utf-8")[:600]
    m = re.search(r'width="([\d.]+)"\s+height="([\d.]+)"', head)
    if not m:
        m = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', head)
    if not m:
        raise RuntimeError(f"Cannot read SVG dimensions: {svg_path.name}")
    w0, h0 = float(m.group(1)), float(m.group(2))
    h = max(1, round(width * h0 / w0))
    html_path = tmpdir / (svg_path.stem + ".html")
    html = (
        "<!doctype html><html><head><meta charset='utf-8'></head>"
        "<body style='margin:0;background:#ffffff;overflow:hidden'>"
        f"<img src='{svg_path.as_uri()}' style='display:block;width:{width}px;height:{h}px'>"
        "</body></html>"
    )
    html_path.write_text(html, encoding="utf-8")
    profile = tmpdir / "chrome-profile"
    cmd = [
        chrome,
        "--headless=new",
        "--disable-gpu",
        "--hide-scrollbars",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-extensions",
        "--force-device-scale-factor=1",
        f"--user-data-dir={profile}",
        "--allow-file-access-from-files",
        f"--window-size={width},{h}",
        f"--screenshot={png_path}",
        html_path.as_uri(),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
    if not png_path.exists():
        raise RuntimeError(f"Chrome failed to render {svg_path.name}: {res.stderr[-500:]}")


def prepare_pngs(tmpdir: Path) -> dict[str, Path]:
    chrome = find_chrome()
    png_dir = tmpdir / "png"
    png_dir.mkdir(parents=True, exist_ok=True)
    out = {}
    for svg in sorted(FIG_DIR.glob("*.svg")):
        png = png_dir / (svg.stem + ".png")
        svg_to_png(svg, png, chrome, tmpdir, width=1600)
        out[svg.stem] = png
    return out


# ---------------------------------------------------------------------------
# Drawing helpers
# ---------------------------------------------------------------------------

def add_rect(slide, x, y, w, h, fill=None, line=None, line_w=0.75, radius=0.06, shape=MSO_SHAPE.ROUNDED_RECTANGLE):
    shp = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        try:
            shp.adjustments[0] = radius
        except Exception:
            pass
    if fill:
        shp.fill.solid()
        shp.fill.fore_color.rgb = rgb(fill)
    else:
        shp.fill.background()
    if line:
        shp.line.color.rgb = rgb(line)
        shp.line.width = Pt(line_w)
    else:
        shp.line.fill.background()
    try:
        shp.shadow.inherit = False
    except Exception:
        pass
    if shp.has_text_frame:
        shp.text_frame.text = ""
    return shp


def add_line(slide, x, y, w, h, color=LINE):
    return add_rect(slide, x, y, w, h, fill=color, line=None, shape=MSO_SHAPE.RECTANGLE)


def set_bullet(p, char="•", level=0):
    pPr = p._p.get_or_add_pPr()
    marL = int(Inches(0.20 + 0.19 * level))
    indent = int(-Inches(0.15))
    pPr.set("marL", str(marL))
    pPr.set("indent", str(indent))
    for tag in ("a:buNone", "a:buChar", "a:buAutoNum", "a:buFont", "a:buClr", "a:buSzPct"):
        for el in pPr.findall(qn(tag)):
            pPr.remove(el)
    ns = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
    pPr.append(parse_xml(f'<a:buFont {ns} typeface="Arial"/>'))
    pPr.append(parse_xml(f'<a:buChar {ns} char="{char}"/>'))


def add_paras(slide, x, y, w, h, paras, anchor=MSO_ANCHOR.TOP, margins=(0.0, 0.0, 0.0, 0.0), wrap=True):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = wrap
    tf.vertical_anchor = anchor
    ml, mt, mr, mb = margins
    tf.margin_left = Inches(ml)
    tf.margin_right = Inches(mr)
    tf.margin_top = Inches(mt)
    tf.margin_bottom = Inches(mb)
    first = True
    for spec in paras:
        if isinstance(spec, str):
            spec = {"text": spec}
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.alignment = spec.get("align", PP_ALIGN.LEFT)
        if "line_spacing" in spec:
            p.line_spacing = spec["line_spacing"]
        if "space_before" in spec:
            p.space_before = Pt(spec["space_before"])
        if "space_after" in spec:
            p.space_after = Pt(spec["space_after"])
        bullet = spec.get("bullet")
        if bullet:
            set_bullet(p, "•" if bullet is True else bullet, int(spec.get("level", 0)))
        runs = spec.get("runs")
        if runs is None:
            runs = [(spec.get("text", ""), {})]
        for rr in runs:
            if isinstance(rr, str):
                txt, fmt = rr, {}
            else:
                txt, fmt = rr
            run = p.add_run()
            run.text = txt
            f = run.font
            f.name = fmt.get("font", spec.get("font", FONT))
            f.size = Pt(fmt.get("size", spec.get("size", 14)))
            f.bold = fmt.get("bold", spec.get("bold", False))
            f.italic = fmt.get("italic", spec.get("italic", False))
            f.color.rgb = rgb(fmt.get("color", spec.get("color", INK)))
    return tb


def header(slide, idx: int, total: int, kicker: str, title: str, subtitle: str | None = None):
    add_rect(slide, ML, 0.25, 0.075, 0.70, fill=TEAL, line=None, shape=MSO_SHAPE.RECTANGLE)
    add_paras(slide, ML + 0.18, 0.20, CONTENT_W - 0.18, 0.26,
              [{"text": kicker.upper(), "size": 9.5, "bold": True, "color": TEAL}])
    add_paras(slide, ML + 0.16, 0.42, CONTENT_W - 0.16, 0.55,
              [{"text": title, "size": 24, "bold": True, "color": NAVY}])
    if subtitle:
        add_paras(slide, ML + 0.16, 0.97, CONTENT_W - 0.16, 0.30,
                  [{"text": subtitle, "size": 11.5, "color": SLATE}])
    # footer
    add_line(slide, ML, 7.08, CONTENT_W, 0.012, color="E2E8F0")
    add_paras(slide, ML, 7.14, 9.0, 0.22,
              [{"text": "DNA Storage Virtual Lab  ·  in-silico pilot on OligoArk 0.6.0  ·  v1.0.0",
                "size": 8, "color": MUTED}])
    add_paras(slide, 11.2, 7.14, 1.58, 0.22,
              [{"text": f"{idx} / {total}", "size": 8, "color": MUTED, "align": PP_ALIGN.RIGHT}])


def add_card(slide, x, y, w, h, fill=SOFT2, line=LINE, radius=0.06):
    return add_rect(slide, x, y, w, h, fill=fill, line=line, line_w=0.8, radius=radius)


def add_picture_card(slide, png: Path, x, y, w, h, label: str | None = None, fill=WHITE, pad=0.10):
    add_card(slide, x, y, w, h, fill=fill, line=LINE)
    top = y + 0.08
    ih = h - 0.16
    if label:
        add_paras(slide, x + 0.14, y + 0.06, w - 0.28, 0.24,
                  [{"text": label, "size": 9, "bold": True, "color": SLATE}])
        top = y + 0.33
        ih = h - 0.40
    box_w = w - 2 * pad
    with Image.open(png) as im:
        iw_px, ih_px = im.size
    ratio = iw_px / ih_px
    if box_w / ih > ratio:
        nh = ih
        nw = ih * ratio
    else:
        nw = box_w
        nh = box_w / ratio
    left = x + (w - nw) / 2
    top2 = top + (ih - nh) / 2
    slide.shapes.add_picture(str(png), Inches(left), Inches(top2), Inches(nw), Inches(nh))


def add_bullets_card(slide, x, y, w, h, title=None, items=None, title_color=INK, accent=TEAL,
                     fill=SOFT2, body_size=12.5, title_size=14, bullet_color=None, line_spacing=0.98,
                     space_after=4, title_size_override=None):
    add_card(slide, x, y, w, h, fill=fill, line=LINE)
    if accent:
        add_rect(slide, x, y + 0.12, 0.06, max(0.2, min(0.45, h - 0.24)), fill=accent, line=None,
                 shape=MSO_SHAPE.RECTANGLE)
    paras = []
    ty = y + 0.11
    if title:
        ts = title_size_override or title_size
        add_paras(slide, x + 0.18, ty, w - 0.32, 0.32,
                  [{"text": title, "size": ts, "bold": True, "color": title_color}])
    if items:
        by = y + (0.50 if title else 0.12)
        bh = h - (by - y) - 0.08
        for it in items:
            if isinstance(it, str):
                spec = {"text": it, "size": body_size, "bullet": True,
                        "color": bullet_color or INK, "space_after": space_after,
                        "line_spacing": line_spacing}
            else:
                spec = dict(it)
                spec.setdefault("size", body_size)
                spec.setdefault("bullet", True)
                spec.setdefault("color", bullet_color or INK)
                spec.setdefault("space_after", space_after)
                spec.setdefault("line_spacing", line_spacing)
            paras.append(spec)
        add_paras(slide, x + 0.20, by, w - 0.34, bh, paras)


def add_stat(slide, x, y, w, h, big, small, accent=TEAL, fill=WHITE, big_size=19, small_size=9.5):
    add_card(slide, x, y, w, h, fill=fill, line=LINE)
    add_rect(slide, x, y + 0.10, 0.065, h - 0.20, fill=accent, line=None, shape=MSO_SHAPE.RECTANGLE)
    add_paras(slide, x + 0.16, y + 0.08, w - 0.26, 0.50,
              [{"text": big, "size": big_size, "bold": True, "color": accent, "line_spacing": 0.95}],
              anchor=MSO_ANCHOR.MIDDLE)
    add_paras(slide, x + 0.16, y + 0.58, w - 0.26, max(0.2, h - 0.64),
              [{"text": small, "size": small_size, "color": SLATE, "line_spacing": 0.95}])


def add_table(slide, x, y, w, h, data, col_widths, header=True, font_size=11, header_size=11,
              header_fill=NAVY, first_col_bold=False, zebra=True, align=None,
              row_heights=None, valign=MSO_ANCHOR.MIDDLE, cell_colors=None):
    rows, cols = len(data), len(data[0])
    shape = slide.shapes.add_table(rows, cols, Inches(x), Inches(y), Inches(w), Inches(h))
    table = shape.table
    for i, cw in enumerate(col_widths):
        table.columns[i].width = Inches(cw)
    if row_heights:
        for i, rh in enumerate(row_heights):
            table.rows[i].height = Inches(rh)
    try:
        table.first_row = header
        table.horz_banding = False
    except Exception:
        pass
    for r in range(rows):
        for c in range(cols):
            cell = table.cell(r, c)
            cell.margin_left = Inches(0.09)
            cell.margin_right = Inches(0.07)
            cell.margin_top = Inches(0.03)
            cell.margin_bottom = Inches(0.03)
            cell.vertical_anchor = valign
            val = data[r][c]
            tf = cell.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            if align:
                p.alignment = align[c] if isinstance(align, (list, tuple)) else align
            if header and r == 0:
                cell.fill.solid()
                cell.fill.fore_color.rgb = rgb(header_fill)
                color, bold, size = WHITE, True, header_size
            else:
                fill = WHITE if (not zebra or r % 2 == 1) else SOFT
                if cell_colors and (r, c) in cell_colors:
                    fill = cell_colors[(r, c)]
                cell.fill.solid()
                cell.fill.fore_color.rgb = rgb(fill)
                color, bold, size = INK, (first_col_bold and c == 0), font_size
            if isinstance(val, dict):
                runs = val.get("runs", [(val.get("text", ""), {})])
            elif isinstance(val, list):
                runs = val
            else:
                runs = [(str(val), {})]
            for rr in runs:
                if isinstance(rr, str):
                    txt, fmt = rr, {}
                else:
                    txt, fmt = rr
                run = p.add_run()
                run.text = txt
                run.font.name = fmt.get("font", FONT)
                run.font.size = Pt(fmt.get("size", size))
                run.font.bold = fmt.get("bold", bold)
                run.font.color.rgb = rgb(fmt.get("color", color))
    return table


def add_arrow(slide, x, y, w, h, char="→", size=22, color=MUTED):
    add_paras(slide, x, y, w, h, [{"text": char, "size": size, "color": color, "align": PP_ALIGN.CENTER}],
              anchor=MSO_ANCHOR.MIDDLE)


def slide_title(prs, title, subtitle, author_line, link_line):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    bg = s.background.fill
    bg.solid()
    bg.fore_color.rgb = rgb(NAVY)
    # decorative A C G T column
    for i, ch in enumerate("ACGT"):
        add_paras(s, 10.85, 1.28 + i * 1.22, 1.7, 1.2,
                  [{"text": ch, "size": 68, "bold": True, "color": NAVY3, "align": PP_ALIGN.CENTER}])
    add_line(s, 10.55, 1.25, 0.03, 4.95, color="1B4A73")
    # pill
    add_rect(s, 0.80, 0.95, 3.55, 0.36, fill=TEAL_D, line=None, radius=0.5)
    add_paras(s, 0.80, 0.97, 3.55, 0.32,
              [{"text": "IN-SILICO PILOT  ·  v1.0.0", "size": 10, "bold": True, "color": WHITE,
                "align": PP_ALIGN.CENTER}], anchor=MSO_ANCHOR.MIDDLE)
    add_paras(s, 0.82, 1.50, 9.3, 1.85,
              [{"text": title, "size": 48, "bold": True, "color": WHITE, "line_spacing": 0.95}])
    add_paras(s, 0.84, 3.45, 9.0, 1.15,
              [{"text": subtitle, "size": 19, "color": "CBD5E1", "line_spacing": 1.05}])
    add_line(s, 0.84, 4.86, 2.4, 0.045, color=TEAL)
    add_paras(s, 0.84, 5.12, 9.0, 0.38,
              [{"text": author_line, "size": 15, "bold": True, "color": WHITE}])
    add_paras(s, 0.84, 5.55, 9.4, 0.35,
              [{"text": link_line, "size": 11, "color": "94A3B8"}])
    add_rect(s, 0.80, 6.28, 9.35, 0.48, fill=NAVY2, line=None, radius=0.16)
    add_paras(s, 0.98, 6.30, 9.05, 0.44,
              [{"text": "No DNA synthesis, storage or sequencing — all results are simulated software measurements.",
                "size": 10.5, "color": "CBD5E1"}], anchor=MSO_ANCHOR.MIDDLE)
    return s


# ---------------------------------------------------------------------------
# Slides
# ---------------------------------------------------------------------------

def build_deck(pngs: dict[str, Path], total: int) -> Presentation:
    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W)
    prs.slide_height = Inches(SLIDE_H)
    blank = prs.slide_layouts[6]

    def new_slide(kicker, title, subtitle):
        s = prs.slides.add_slide(blank)
        idx = len(prs.slides)
        header(s, idx, total, kicker, title, subtitle)
        return s

    # ---------------- 1. Title ----------------
    slide_title(
        prs,
        "DNA Storage\nVirtual Lab",
        "An in-silico testbed for encoding, random access and decoding of DNA-stored data — built on OligoArk 0.6.0",
        "muhammadumerm95-droid  ·  December 2026",
        "github.com/muhammadumerm95-droid/dna-storage-virtual-lab  ·  release v1.0.0",
    )

    # ---------------- 2. Motivation ----------------
    s = new_slide(
        "MOTIVATION",
        "DNA storage is promising — but wet-lab iteration is slow",
        "Simulate the algorithmic trade-offs first; spend lab time on the questions that survive.",
    )
    steps = [
        ("1", "Encode", "bytes → DNA strands"),
        ("2", "Synthesise", "build oligos"),
        ("3", "Store", "physical pool"),
        ("4", "Sequence", "noisy reads"),
        ("5", "Decode", "recover bytes"),
    ]
    bw, gap = 2.22, 0.28
    x = ML
    for i, (num, name, desc) in enumerate(steps):
        add_card(s, x, 1.52, bw, 1.12, fill=WHITE, line=LINE)
        add_rect(s, x, 1.52, bw, 0.075, fill=TEAL if i in (0, 4) else "94A3B8", line=None, shape=MSO_SHAPE.RECTANGLE)
        add_paras(s, x + 0.14, 1.66, bw - 0.26, 0.32,
                  [{"runs": [(num + "  ", {"bold": True, "color": TEAL, "size": 12}),
                             (name, {"bold": True, "color": NAVY, "size": 14})]}])
        add_paras(s, x + 0.14, 2.02, bw - 0.26, 0.32,
                  [{"text": desc, "size": 10.5, "color": SLATE}])
        if i < 4:
            add_arrow(s, x + bw, 1.86, gap, 0.4, "→", size=20, color=MUTED)
        x += bw + gap
    add_bullets_card(s, ML, 3.0, 5.98, 2.55, "Why simulate first?",
                     ["Real synthesis and sequencing are slow, expensive and error-prone.",
                      "Algorithm choices — redundancy, decoding, mask search — can be compared cheaply and repeatably.",
                      "Fixed seeds make results auditable; lab time goes to the best hypotheses."],
                     accent=TEAL, body_size=13)
    add_bullets_card(s, 6.8, 3.0, 5.98, 2.55, "Our guiding questions",
                     ["How do redundancy schemes trade recovery against storage overhead?",
                      "Which noise type needs which protection?",
                      "How fast are fetch and decode — and can consensus rescue damaged reads?",
                      "When do sequence constraints block encoding?"],
                     accent=PURPLE, body_size=13)
    add_rect(s, ML, 5.78, CONTENT_W, 0.70, fill=NAVY, line=None, radius=0.10)
    add_paras(s, ML + 0.25, 5.8, CONTENT_W - 0.5, 0.66,
              [{"runs": [("This study is 100% in-silico. ", {"bold": True, "color": "7DD3FC", "size": 13}),
                         ("It is a testbed for hypotheses — not wet-lab evidence.", {"color": WHITE, "size": 13})]}],
              anchor=MSO_ANCHOR.MIDDLE)

    # ---------------- 3. What we built ----------------
    s = new_slide(
        "SCOPE",
        "What we built — and what we did not",
        "A complete, reproducible evaluation around existing codecs — not a new codec and not a wet-lab result.",
    )
    add_bullets_card(s, ML, 1.45, 5.98, 3.55, "Built (and public)", [
        "Indexed virtual oligo pool + random-access fetch path",
        "Noisy channel: dropout, substitutions, insertions, deletions, copies",
        "5 decode modes: direct, auto, medoid, alignment, trace",
        "Strict SHA-256 acceptance gate on every recovery",
        "7 controlled experiments  ·  14 figures  ·  JSON / CSV results",
        "1,948-check verifier  ·  8 unit tests  ·  green GitHub Actions",
        "MIT licence  ·  v1.0.0 release  ·  report PDF  ·  documentation",
    ], accent=GREEN, fill=WHITE, title_color=GREEN, body_size=12.4, space_after=5)
    add_bullets_card(s, 6.8, 1.45, 5.98, 3.55, "Not claimed", [
        "Wet-lab synthesis, storage, PCR or sequencing",
        "Physical density, retention time or sequencing latency",
        "A new coding algorithm, codec or theorem",
        "A universal “best scheme” for every channel",
        "A finished MSc thesis or peer-reviewed paper",
    ], accent=AMBER, fill=WHITE, title_color=AMBER, body_size=12.8, space_after=8)
    add_card(s, ML, 5.18, 5.98, 0.86, fill=SOFT, line=LINE)
    add_paras(s, ML + 0.16, 5.24, 5.66, 0.75,
              [{"runs": [("Engine — OligoArk 0.6.0:  ", {"bold": True, "color": NAVY, "size": 11}),
                         ("framing, Reed–Solomon, adaptive masks, XOR / fountain / hybrid, channel simulator, reconstructors, optimizer.",
                          {"color": SLATE, "size": 10.5})]}])
    add_card(s, 6.8, 5.18, 5.98, 0.86, fill=SOFT, line=LINE)
    add_paras(s, 6.96, 5.24, 5.66, 0.75,
              [{"runs": [("This project:  ", {"bold": True, "color": NAVY, "size": 11}),
                         ("indexed pool, SHA-256 gate, timing and statistics, 7 experiments, SVG charts, report, CLI, verifier, tests, CI.",
                          {"color": SLATE, "size": 10.5})]}])
    pills = [("7", "experiments"), ("14", "figures"), ("1,948", "verification checks"),
             ("8", "unit tests"), ("CI", "green")]
    px = ML
    pw = (CONTENT_W - 4 * 0.14) / 5
    for big, small in pills:
        add_card(s, px, 6.22, pw, 0.58, fill=TEAL_L if big == "1,948" else WHITE, line="99F6E4" if big == "1,948" else LINE)
        add_paras(s, px + 0.12, 6.26, pw - 0.2, 0.5,
                  [{"runs": [(big + "  ", {"bold": True, "color": TEAL_D, "size": 15}),
                             (small, {"color": SLATE, "size": 10})]}], anchor=MSO_ANCHOR.MIDDLE)
        px += pw + 0.14

    # ---------------- 4. System walkthrough ----------------
    s = new_slide(
        "SYSTEM",
        "One round trip: bytes → verified bytes",
        "Every successful recovery must pass exact byte equality and SHA-256 verification.",
    )
    top_boxes = [
        ("Payload bytes", "deterministic SHAKE-256 payload", "E2E8F0"),
        ("Encode", "OligoArk archive + lab config", TEAL_L),
        ("Store in indexed pool", "object_id → archive, hash, timing", BLUE_L),
    ]
    bw2, gap2 = 3.55, 0.79
    x = ML
    for name, desc, fill in top_boxes:
        add_card(s, x, 1.55, bw2, 1.08, fill=fill, line=LINE)
        add_paras(s, x + 0.16, 1.66, bw2 - 0.3, 0.36,
                  [{"text": name, "size": 15, "bold": True, "color": NAVY}])
        add_paras(s, x + 0.16, 2.05, bw2 - 0.3, 0.36,
                  [{"text": desc, "size": 10.5, "color": SLATE}])
        if x + bw2 < 11.9:
            add_arrow(s, x + bw2, 1.86, gap2, 0.42, "→", size=24)
        x += bw2 + gap2
    # wrap-around connector: Store in indexed pool -> (down, left) -> Fetch target only
    add_line(s, 10.99, 2.63, 0.03, 0.34, color=MUTED)
    add_line(s, 1.65, 2.96, 9.37, 0.03, color=MUTED)
    add_rect(s, 1.55, 3.17, 0.20, 0.23, fill=MUTED, line=None, shape=MSO_SHAPE.DOWN_ARROW)
    add_paras(s, 4.75, 2.66, 3.2, 0.24,
              [{"text": "on fetch: read only this object's strands", "size": 8.8, "color": MUTED, "align": PP_ALIGN.CENTER}])
    bottom_boxes = [
        ("Fetch target only", "lookup that object's strands", BLUE_L),
        ("Simulated channel", "dropout + per-base edits", AMBER_L),
        ("Decode", "direct or consensus mode", TEAL_L),
        ("SHA-256 gate", "bytes equal + hash match", GREEN_L),
        ("Recovered bytes", "exact original payload", GREEN_L),
    ]
    bw3, gap3 = 2.16, 0.34
    x = ML
    for i, (name, desc, fill) in enumerate(bottom_boxes):
        add_card(s, x, 3.42, bw3, 1.10, fill=fill, line=LINE)
        add_paras(s, x + 0.12, 3.52, bw3 - 0.22, 0.34,
                  [{"text": name, "size": 13, "bold": True, "color": NAVY}])
        add_paras(s, x + 0.12, 3.90, bw3 - 0.22, 0.5,
                  [{"text": desc, "size": 9.8, "color": SLATE, "line_spacing": 0.95}])
        if i < 4:
            add_arrow(s, x + bw3, 3.80, gap3, 0.36, "→", size=19)
        x += bw3 + gap3
    add_bullets_card(s, ML, 4.85, 3.95, 1.95, "Store", [
        "Dictionary keyed by object_id",
        "Keeps archive, payload, SHA-256, timings",
        "Optional JSON / FASTA export",
    ], accent=BLUE, body_size=11.2, title_size=13.5, space_after=3)
    add_bullets_card(s, 4.69, 4.85, 3.95, 1.95, "Fetch", [
        "Only the target object's strands are read",
        "Phases timed: lookup · read sim · decode · total",
        "Lookup is microseconds; decode dominates",
    ], accent=AMBER, body_size=11.2, title_size=13.5, space_after=3)
    add_bullets_card(s, 8.83, 4.85, 3.95, 1.95, "Gate", [
        "Recovered only if bytes == original and SHA-256 matches",
        "Otherwise payload is None — no partial credit",
        "All experiment counts use this strict event",
    ], accent=GREEN, body_size=11.2, title_size=13.5, space_after=3)

    # ---------------- 5. Encoder ----------------
    s = new_slide(
        "ENCODING",
        "Encoder: two protection layers with different jobs",
        "Inner Reed–Solomon repairs a present strand; outer erasure coding rebuilds a missing chunk.",
    )
    add_card(s, ML, 1.45, 6.28, 5.38, fill=SOFT2, line=LINE)
    add_paras(s, ML + 0.22, 1.57, 5.9, 0.32,
              [{"text": "Encoding pipeline  (default settings)", "size": 14.5, "bold": True, "color": NAVY}])
    enc_steps = [
        ("1", "Chunk", "split payload into 96-byte chunks"),
        ("2", "Frame", "index, total count, flags, prefix, CRC"),
        ("3", "Inner Reed–Solomon", "rs_nsym = 8 parity symbols per frame"),
        ("4", "Adaptive mask", "search up to 64 candidates: GC 0.35–0.65, max run 4"),
        ("5", "DNA conversion", "2 bits per base  →  ideal 4 bases per byte"),
        ("6", "Register archive", "inner + outer strands, object_id, SHA-256, timings"),
    ]
    yy = 2.02
    for num, name, desc in enc_steps:
        add_card(s, ML + 0.20, yy, 5.88, 0.68, fill=WHITE, line=LINE, radius=0.10)
        add_rect(s, ML + 0.20, yy, 0.07, 0.68, fill=TEAL, line=None, shape=MSO_SHAPE.RECTANGLE)
        # number
        circ = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(ML + 0.36), Inches(yy + 0.14), Inches(0.40), Inches(0.40))
        circ.fill.solid(); circ.fill.fore_color.rgb = rgb(TEAL)
        circ.line.fill.background()
        tf = circ.text_frame; tf.text = num
        tf.paragraphs[0].alignment = PP_ALIGN.CENTER
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        tf.paragraphs[0].runs[0].font.size = Pt(13)
        tf.paragraphs[0].runs[0].font.bold = True
        tf.paragraphs[0].runs[0].font.color.rgb = rgb(WHITE)
        tf.paragraphs[0].runs[0].font.name = FONT
        add_paras(s, ML + 0.88, yy + 0.07, 5.05, 0.28,
                  [{"text": name, "size": 12.3, "bold": True, "color": NAVY}])
        add_paras(s, ML + 0.88, yy + 0.34, 5.05, 0.30,
                  [{"text": desc, "size": 10.2, "color": SLATE}])
        yy += 0.755
    # right side: outer schemes
    add_card(s, 7.05, 1.45, 5.73, 3.30, fill=WHITE, line=LINE)
    add_paras(s, 7.22, 1.55, 5.4, 0.30,
              [{"text": "Outer redundancy (archive level)", "size": 14.5, "bold": True, "color": NAVY}])
    outer = [
        ("None", "framing + inner RS only; smallest archive"),
        ("XOR parity", "one parity strand per group of 8 chunks"),
        ("Fountain", "extra seeded XOR combinations; fraction 0.25"),
        ("Hybrid", "XOR parity + fountain; highest overhead"),
    ]
    yy = 1.98
    for name, desc in outer:
        add_paras(s, 7.24, yy, 1.55, 0.28,
                  [{"text": name, "size": 11.3, "bold": True, "color": TEAL_D if name == "XOR parity" else NAVY}])
        add_paras(s, 8.78, yy, 3.82, 0.42,
                  [{"text": desc, "size": 10.6, "color": SLATE, "line_spacing": 0.95}])
        add_line(s, 7.22, yy + 0.52, 5.35, 0.012, color="E2E8F0")
        yy += 0.64
    add_card(s, 7.05, 4.92, 5.73, 1.90, fill=NAVY, line=None)
    add_paras(s, 7.28, 5.05, 5.28, 0.3,
              [{"text": "MEMORY HOOK", "size": 9.5, "bold": True, "color": "7DD3FC"}])
    add_paras(s, 7.28, 5.36, 5.28, 0.85,
              [{"runs": [("Inner code ", {"bold": True, "color": WHITE, "size": 16}),
                         ("repairs damage inside a present strand.", {"color": "CBD5E1", "size": 14})]},
               {"runs": [("Outer code ", {"bold": True, "color": "6EE7B7", "size": 16}),
                         ("rebuilds a chunk or strand that is missing.", {"color": "CBD5E1", "size": 14})],
                "space_before": 4}])
    add_paras(s, 7.28, 6.36, 5.28, 0.35,
              [{"text": "Framing, CRC and RS parity all count toward overhead.", "size": 9.8, "color": "94A3B8"}])

    # ---------------- 6. Channel & decoders ----------------
    s = new_slide(
        "NOISE & DECODING",
        "Channel, five decoders, one strict gate",
        "Dropout deletes a strand and all its copies; per-base edits damage individual reads.",
    )
    add_bullets_card(s, ML, 1.45, 5.08, 5.38, "Simulated channel", [
        "Whole-strand dropout with probability dropout_rate — all copies disappear",
        "Surviving strand → copies_per_strand noisy reads",
        "Each read: independent per-base deletions, insertions, substitutions",
        "Reads shuffled; rates and seeds fixed for reproducibility",
        {"text": "Limitation: no PCR bias, storage decay or instrument model", "color": AMBER, "bold": True},
    ], accent=AMBER, body_size=12.2, title_size=14.5, space_after=9)
    # flow inside the left card bottom
    cf_y = 6.05
    cf = ["strand", "dropout?", "copies", "edits", "shuffle"]
    cx = ML + 0.20
    for i, t in enumerate(cf):
        add_card(s, cx, cf_y, 0.86, 0.36, fill=WHITE, line=LINE, radius=0.2)
        add_paras(s, cx, cf_y + 0.01, 0.86, 0.34,
                  [{"text": t, "size": 8.6, "bold": True, "color": NAVY, "align": PP_ALIGN.CENTER}],
                  anchor=MSO_ANCHOR.MIDDLE)
        if i < len(cf) - 1:
            add_paras(s, cx + 0.86, cf_y + 0.02, 0.13, 0.32,
                      [{"text": "→", "size": 9, "color": MUTED, "align": PP_ALIGN.CENTER}], anchor=MSO_ANCHOR.MIDDLE)
        cx += 0.99
    rows = [
        ["Mode", "What it does", "When it helps"],
        [[("Direct", {"bold": True, "color": TEAL_D})], "recover_bytes(archive, reads) on reads as-is", "clean / light noise; fastest"],
        [[("Auto", {"bold": True, "color": NAVY})], "default graph reconstructor, threshold 0.90", "default consensus mode"],
        [[("Medoid", {"bold": True, "color": NAVY})], "picks an existing read as cluster representative", "substitutions; fails indels"],
        [[("Alignment", {"bold": True, "color": NAVY})], "column-wise alignment consensus per cluster", "indels"],
        [[("Trace", {"bold": True, "color": NAVY})], "iterative multi-threshold consensus", "indels; slowest"],
    ]
    add_table(s, 5.86, 1.45, 6.92, 3.35, rows, col_widths=[1.25, 3.25, 2.42], font_size=10.5,
              header_size=10.8, zebra=True, row_heights=[0.38, 0.56, 0.56, 0.56, 0.56, 0.56])
    add_card(s, 5.86, 4.98, 6.92, 1.86, fill=NAVY, line=None)
    add_paras(s, 6.10, 5.10, 6.45, 0.28,
              [{"text": "THE GATE", "size": 9.5, "bold": True, "color": "7DD3FC"}])
    add_paras(s, 6.10, 5.42, 6.45, 0.62,
              [{"runs": [("Recovered  =  bytes == original  AND  SHA-256 matches", {"bold": True, "color": WHITE, "size": 16, "font": FONT})]}])
    add_paras(s, 6.10, 6.12, 6.45, 0.55,
              [{"text": "Otherwise payload = None. No partial credit; every experiment counts only verified recoveries.",
                "size": 11, "color": "CBD5E1"}])

    # ---------------- 7. Measurement & stats ----------------
    s = new_slide(
        "READING THE RESULTS",
        "What the numbers mean — and how to read small samples",
        "Counts are exact-match totals; timings are single-machine and only compare within this study.",
    )
    add_card(s, ML, 1.45, 5.92, 3.52, fill=WHITE, line=LINE)
    add_rect(s, ML, 1.45, 0.06, 3.52, fill=TEAL, line=None, shape=MSO_SHAPE.RECTANGLE)
    add_paras(s, ML + 0.22, 1.56, 5.5, 0.3, [{"text": "Four definitions", "size": 14.5, "bold": True, "color": NAVY}])
    defs = [
        ("Overhead = encoded nt ÷ (4 × payload bytes)", "1,024 B → 7,744 nt  ⇒  7,744 / 4,096 = 1.891x (hybrid)"),
        ("Logical density = payload bits ÷ encoded nt", "8,192 bits / 7,744 nt = 1.058 bits/nt"),
        ("Decode share = decode time ÷ total fetch time", "E4: about 58–61% across sizes"),
        ("Speed-up = full-pool scan ÷ mean targeted fetch", "E4: 341.8 ms / 30.5 ms = 11.2x (software index)"),
    ]
    yy = 1.98
    for k, v in defs:
        add_paras(s, ML + 0.24, yy, 5.45, 0.28, [{"text": k, "size": 11.8, "bold": True, "color": NAVY}])
        add_paras(s, ML + 0.24, yy + 0.28, 5.45, 0.28, [{"text": v, "size": 10.4, "color": SLATE}])
        yy += 0.72
    add_card(s, 6.73, 1.45, 6.05, 3.52, fill=WHITE, line=LINE)
    add_rect(s, 6.73, 1.45, 0.06, 3.52, fill=PURPLE, line=None, shape=MSO_SHAPE.RECTANGLE)
    add_paras(s, 6.95, 1.56, 5.6, 0.3, [{"text": "Wilson 95% interval for a count of successes", "size": 14.5, "bold": True, "color": NAVY}])
    wilson = [["Observed", "Wilson 95% interval"],
              ["12 / 12", "about 76 – 100%"],
              ["9 / 12", "47 – 91%"],
              ["6 / 12", "25 – 75%"],
              ["0 / 12", "0 – 24%"]]
    add_table(s, 6.98, 1.98, 5.55, 2.28, wilson, col_widths=[1.75, 3.8], font_size=11.5, header_size=11.5,
              first_col_bold=True, row_heights=[0.38, 0.45, 0.45, 0.45, 0.45])
    add_paras(s, 6.98, 4.36, 5.55, 0.5,
              [{"text": "Wide intervals are the main reason not to over-read small differences (e.g. 6/12 vs 7/12).",
                "size": 10.3, "color": AMBER, "bold": True, "line_spacing": 0.95}])
    # bottom 3 cards
    cards = [
        ("Sample sizes", "E2 / E5: 12 seeds per cell  ·  E6: 6 held-out seeds  ·  E7: 5 payloads  ·  E3: 2 replicates + 1 simulated set", "94A3B8"),
        ("Deterministic", "Payloads from SHAKE-256 seeds; noise seeds fixed. Recovery counts and SHA-256 flags should reproduce.", GREEN),
        ("Machine-dependent", "Single-threaded pure-Python wall-clock timings vary across runs, machines and load. Compare within an experiment.", AMBER),
    ]
    cw = (CONTENT_W - 2 * 0.16) / 3
    cx = ML
    for t, b, acc in cards:
        add_card(s, cx, 5.17, cw, 1.47, fill=SOFT2, line=LINE)
        add_rect(s, cx, 5.17, cw, 0.06, fill=acc, line=None, shape=MSO_SHAPE.RECTANGLE)
        add_paras(s, cx + 0.16, 5.29, cw - 0.3, 0.28, [{"text": t, "size": 12.3, "bold": True, "color": NAVY}])
        add_paras(s, cx + 0.16, 5.61, cw - 0.3, 0.92, [{"text": b, "size": 10.4, "color": SLATE, "line_spacing": 0.98}])
        cx += cw + 0.16

    # ---------------- 8. Experiment map ----------------
    s = new_slide(
        "EXPERIMENT MAP",
        "Seven experiments, one reproducible pipeline",
        "All experiments use deterministic payloads, OligoArk 0.6.0 and the same strict verification gate.",
    )
    rows = [
        ["ID", "Question", "Design in one line"],
        [[("E1", {"bold": True, "color": TEAL_D})], "Encoding cost, overhead and sequence quality", "5 sizes (256 B–64 KiB) × 4 schemes; clean fetch; default settings"],
        [[("E2", {"bold": True, "color": TEAL_D})], "Noise tolerance and read coverage", "2 KiB; 4 schemes × 9 channels × 12 seeds; copies 1 / 2 / 4 / 8"],
        [[("E3", {"bold": True, "color": TEAL_D})], "Direct decoding vs consensus reconstruction", "48 B single-strand archive; 5 decode modes; substitution, indel, channel cases"],
        [[("E4", {"bold": True, "color": TEAL_D})], "Fetch latency and random access", "256 B–64 KiB latency; 12-object 4 KiB pool; targeted fetch vs full scan"],
        [[("E5", {"bold": True, "color": TEAL_D})], "Redundancy parameter sweeps", "1 KiB; 22 configs × 12 seeds; RS parity, XOR group, fountain, hybrid"],
        [[("E6", {"bold": True, "color": TEAL_D})], "Held-out codec optimization", "768 B; 3 channel profiles; 3 calibration seeds → 6 unseen seeds; 6 of 360 plans"],
        [[("E7", {"bold": True, "color": TEAL_D})], "Sequence constraints and mask budget", "5 random 1 KiB payloads; masks off and limits 8 / 16 / 32 / 64 / 128 / 256"],
    ]
    add_table(s, ML, 1.5, CONTENT_W, 4.6, rows, col_widths=[0.85, 4.05, 7.333], font_size=11.2,
              header_size=11.5, row_heights=[0.40] + [0.60] * 7)
    add_rect(s, ML, 6.24, CONTENT_W, 0.56, fill=SOFT, line=LINE, radius=0.1)
    add_paras(s, ML + 0.2, 6.26, CONTENT_W - 0.4, 0.52,
              [{"text": "Remaining slides summarise E1–E7. Full tables, figures and caveats are in docs/report.pdf and docs/READING_GUIDE.md.",
                "size": 10.5, "color": SLATE}], anchor=MSO_ANCHOR.MIDDLE)

    # ---------------- 9. E1 ----------------
    s = new_slide(
        "E1  ·  ENCODE SCALING",
        "Encoding scales linearly; redundancy raises overhead",
        "64 KiB takes 13.6–18.4 s and 1.28–1.76x overhead; all 20 size–scheme cells pass constraints and clean recovery.",
    )
    add_picture_card(s, pngs["fig1_encode_time"], ML, 1.42, 6.0, 3.58, label="Encode time vs payload size (log–log)")
    add_picture_card(s, pngs["fig1_overhead"], 6.78, 1.42, 6.0, 3.58, label="Storage overhead vs payload size")
    stats = [
        ("13.62 → 18.42 s", "64 KiB encode: none → hybrid", TEAL),
        ("1.281x → 1.764x", "64 KiB overhead: none → hybrid", BLUE),
        ("1.56 → 1.13", "logical bits per nucleotide, 64 KiB", PURPLE),
        ("20 / 20 cells", "GC + homopolymer limits + clean recovery", GREEN),
    ]
    cw = (CONTENT_W - 3 * 0.14) / 4
    cx = ML
    for big, small, acc in stats:
        add_stat(s, cx, 5.20, cw, 1.52, big, small, accent=acc, big_size=18)
        cx += cw + 0.14
    add_paras(s, ML, 6.78, CONTENT_W, 0.24,
              [{"text": "Caveat: one 64 KiB encode per scheme; pure-Python single machine; high-entropy random payloads only.",
                "size": 9.2, "color": MUTED}])

    # ---------------- 10. E2 heatmap ----------------
    s = new_slide(
        "E2  ·  NOISE TOLERANCE",
        "Substitutions and dropout need different defences",
        "With rs=8, 1.0% substitution defeats every scheme; whole-strand dropout is survived only by outer erasure coding.",
    )
    add_picture_card(s, pngs["fig2_noise_heatmap"], ML, 1.40, CONTENT_W, 4.18)
    callouts = [
        ("Substitution 1.0%", "All schemes 0/12 — inner rs=8 overwhelmed across strands.", RED),
        ("Dropout 15%", "XOR 4/12, hybrid 4/12; none and fountain 0/12.", AMBER),
        ("10% drop + 0.5% sub", "Hybrid 7/12 · XOR 3/12 · fountain 1/12 · none 0/12.", TEAL),
    ]
    cw = (CONTENT_W - 2 * 0.15) / 3
    cx = ML
    for t, b, acc in callouts:
        add_card(s, cx, 5.70, cw, 1.12, fill=WHITE, line=LINE)
        add_rect(s, cx, 5.70, 0.065, 1.12, fill=acc, line=None, shape=MSO_SHAPE.RECTANGLE)
        add_paras(s, cx + 0.16, 5.78, cw - 0.28, 0.28, [{"text": t, "size": 12.2, "bold": True, "color": acc}])
        add_paras(s, cx + 0.16, 6.10, cw - 0.28, 0.62, [{"text": b, "size": 10.2, "color": SLATE, "line_spacing": 0.95}])
        cx += cw + 0.15
    add_paras(s, ML, 6.86, CONTENT_W, 0.2,
              [{"text": "Decode time also rises with noise: XOR median 9.2 ms clean → 71.1 ms at 0.5% → 375.4 ms at 1.0%.",
                "size": 8.8, "color": MUTED}])

    # ---------------- 11. E2 coverage ----------------
    s = new_slide(
        "E2  ·  READ COVERAGE",
        "More copies cannot replace erasure coding",
        "At 20% dropout + 0.5% substitution, none and fountain stay at 0/12 even with 8 reads per strand.",
    )
    add_picture_card(s, pngs["fig2_coverage"], ML, 1.42, 6.5, 4.45, label="Recovery vs copies per strand (mixed channel)")
    add_bullets_card(s, 7.28, 1.42, 5.5, 1.74, "Dropout removes the template", [
        "The strand and all of its copies disappear together.",
        "Copies help only when the strand survives but its reads are damaged.",
    ], accent=AMBER, body_size=10.8, title_size=12.5, space_after=3)
    add_card(s, 7.28, 3.30, 5.5, 1.40, fill=SOFT2, line=LINE)
    add_paras(s, 7.46, 3.38, 5.15, 1.28,
              [{"text": "What the bars show", "size": 12.5, "bold": True, "color": NAVY, "space_after": 3},
               {"text": "None: 0/12 at every copy level  ·  Fountain: 0/12", "size": 10.5, "color": SLATE, "bullet": True, "space_after": 2},
               {"text": "XOR: 4/12 at 4 copies, 2/12 at 8  ·  Hybrid: 2–5/12", "size": 10.5, "color": SLATE, "bullet": True}])
    add_bullets_card(s, 7.28, 4.82, 5.5, 1.30, "Read the caveat", [
        "Changing copy count changes RNG draw order; levels are not paired on the same dropout realisations.",
        "Treat this as a structural lesson, not a fine ranking of copy numbers.",
    ], accent=RED, fill=AMBER_L, title_color=AMBER, body_size=9.8, title_size=11.8, space_after=2, line_spacing=0.94)
    add_rect(s, ML, 6.24, CONTENT_W, 0.62, fill=NAVY, line=None, radius=0.10)
    add_paras(s, ML + 0.25, 6.26, CONTENT_W - 0.5, 0.58,
              [{"runs": [("Takeaway:  ", {"bold": True, "color": "7DD3FC", "size": 13}),
                         ("erasure coding rebuilds missing strands — read multiplicity does not.", {"color": WHITE, "size": 13})]}],
              anchor=MSO_ANCHOR.MIDDLE)

    # ---------------- 12. E3 consensus ----------------
    s = new_slide(
        "E3  ·  CONSENSUS RECONSTRUCTION",
        "Consensus rescues damaged reads — at a runtime cost",
        "Direct decoding recovers 0/5 sets; auto, alignment and trace recover 5/5; medoid fails indels.",
    )
    add_picture_card(s, pngs["fig3_reconstruction_recovery"], ML, 1.42, 6.0, 3.58, label="Verified recovery by case type and decode mode")
    add_picture_card(s, pngs["fig3_reconstruction_runtime"], 6.78, 1.42, 6.0, 3.58, label="Mean runtime by decode mode (log scale, ms)")
    stats = [
        ("0/5 → 5/5", "direct vs auto / alignment / trace", GREEN),
        ("2/5", "medoid: substitutions only, fails indels", AMBER),
        ("0.006–0.05 → 0.85–4.4 s", "mean direct vs consensus runtime", RED),
        ("15 · 28 edges", "all read pairs linked (6-read / 8-read sets)", BLUE),
    ]
    cw = (CONTENT_W - 3 * 0.14) / 4
    cx = ML
    for big, small, acc in stats:
        add_stat(s, cx, 5.18, cw, 1.40, big, small, accent=acc, big_size=15 if "→" in big and "0.006" in big else 18)
        cx += cw + 0.14
    add_paras(s, ML, 6.68, CONTENT_W, 0.34,
              [{"text": "Caveat: single-strand 48 B archive; 2 replicates per controlled case + 1 channel-simulated set; similarity threshold 0.90; small n.",
                "size": 9.2, "color": MUTED}])

    # ---------------- 13. E4 fetch/random access ----------------
    s = new_slide(
        "E4  ·  FETCH & RANDOM ACCESS",
        "Indexed access is 11.2x cheaper than decoding the pool",
        "Fetch scales linearly with payload size; decode is 58–61% of total time.",
    )
    add_picture_card(s, pngs["fig4_fetch_latency"], ML, 1.42, 6.0, 3.58, label="Clean-channel fetch latency components (log–log)")
    add_picture_card(s, pngs["fig4_random_access"], 6.78, 1.42, 6.0, 3.58, label="Targeted fetch vs full-pool sequential scan")
    stats = [
        ("2.56 → 503.84 ms", "clean default-XOR fetch, 256 B → 64 KiB", TEAL),
        ("58–61%", "decode share of total fetch time", BLUE),
        ("30.5 vs 341.8 ms", "one 4 KiB object vs 12-object scan", PURPLE),
        ("11.2x", "software-index speed-up (not PCR)", GREEN),
    ]
    cw = (CONTENT_W - 3 * 0.14) / 4
    cx = ML
    for big, small, acc in stats:
        add_stat(s, cx, 5.18, cw, 1.40, big, small, accent=acc, big_size=17.5)
        cx += cw + 0.14
    add_paras(s, ML, 6.68, CONTENT_W, 0.34,
              [{"text": "Caveat: the index is a Python dict; no primer hybridisation, PCR bias or physical retrieval. 11.2x is an upper bound on the software indexing benefit.",
                "size": 9.2, "color": AMBER}])

    # ---------------- 14. E5 sweeps ----------------
    s = new_slide(
        "E5  ·  REDUNDANCY SWEEPS",
        "Each redundancy mechanism has a threshold",
        "More protection buys recovery at rising overhead; the efficient point depends on the noise type.",
    )
    add_picture_card(s, pngs["fig5_rs_sweep"], ML, 1.42, 5.9, 4.35, label="Reed–Solomon parity under 0.8% substitution")
    add_card(s, 6.65, 1.42, 6.13, 1.28, fill=WHITE, line=LINE)
    add_rect(s, 6.65, 1.42, 0.06, 1.28, fill=TEAL, line=None, shape=MSO_SHAPE.RECTANGLE)
    add_paras(s, 6.85, 1.49, 5.8, 0.28, [{"text": "RS parity  (0.8% substitution, no outer code)", "size": 12.2, "bold": True, "color": NAVY}])
    add_paras(s, 6.85, 1.80, 5.8, 0.82,
              [{"text": "rs 0 / 4 / 8 → 0/12   ·   rs 16 → 9/12 (1.376x)", "size": 10.8, "color": SLATE, "bullet": True, "space_after": 1},
               {"text": "rs 24 → 12/12 (1.462x)   ·   rs 32 → 12/12 (1.548x)", "size": 10.8, "color": SLATE, "bullet": True}])
    add_card(s, 6.65, 2.84, 6.13, 1.28, fill=WHITE, line=LINE)
    add_rect(s, 6.65, 2.84, 0.06, 1.28, fill=BLUE, line=None, shape=MSO_SHAPE.RECTANGLE)
    add_paras(s, 6.85, 2.91, 5.8, 0.28, [{"text": "XOR group size  (12% dropout)", "size": 12.2, "bold": True, "color": NAVY}])
    add_paras(s, 6.85, 3.22, 5.8, 0.82,
              [{"text": "group 2 → 10/12 (2.011x)   ·   group 8 → 6/12 (1.530x)", "size": 10.8, "color": SLATE, "bullet": True, "space_after": 1},
               {"text": "group 12 → 4/12 (1.410x)   ·   smaller groups cost more parity", "size": 10.8, "color": SLATE, "bullet": True}])
    add_card(s, 6.65, 4.26, 6.13, 1.51, fill=NAVY, line=None)
    add_paras(s, 6.85, 4.35, 5.75, 0.28, [{"text": "FOUNTAIN & HYBRID  (12% dropout)", "size": 9.8, "bold": True, "color": "7DD3FC"}])
    add_paras(s, 6.85, 4.67, 5.75, 1.0,
              [{"text": "Fountain 2.0 → 12/12 at 3.933x overhead", "size": 11.2, "color": WHITE, "bullet": True, "space_after": 2},
               {"runs": [("Hybrid g4 + f0.5 → 12/12 at 2.371x ", {"bold": True, "color": "6EE7B7", "size": 11.2}),
                         ("— cheapest 12/12 in this sweep", {"color": "CBD5E1", "size": 10.2})], "bullet": True, "space_after": 2},
               {"text": "Hybrid g6 + f1.0 → 12/12 at 2.852x", "size": 11.2, "color": WHITE, "bullet": True}])
    add_paras(s, 6.85, 5.56, 5.8, 0.2, [{"text": "Default XOR: 0/12 at 0.8% sub; 6/12 at 12% dropout (1.530x).", "size": 9.2, "color": "94A3B8"}])
    add_rect(s, ML, 5.95, CONTENT_W, 0.80, fill=SOFT, line=LINE, radius=0.1)
    add_paras(s, ML + 0.2, 5.98, CONTENT_W - 0.4, 0.74,
              [{"runs": [("Caveat:  ", {"bold": True, "color": AMBER, "size": 11}),
                         ("1 KiB payload, 12 seeds per point, direct decoding. Intervals are wide; this is a map of mechanisms and thresholds, not universal optimal settings.",
                          {"color": SLATE, "size": 10.5})]}], anchor=MSO_ANCHOR.MIDDLE)

    # ---------------- 15. E6 optimizer ----------------
    s = new_slide(
        "E6  ·  HELD-OUT OPTIMIZER",
        "The optimizer helps in some regimes — not all",
        "Mild: default XOR matches it at lower overhead. Moderate / dropout-heavy: optimizer recovers 6/6.",
    )
    add_picture_card(s, pngs["fig6_optimizer_recovery"], ML, 1.42, 6.5, 4.35, label="Held-out verified recovery (6 seeds per profile)")
    add_table(s, 7.25, 1.42, 5.53, 2.35,
              [["Profile", "Default XOR", "Robust hybrid", "Optimizer"],
               ["Mild", "6/6 · 1.44x", "6/6 · 3.55x", "6/6 · 2.23x"],
               ["Moderate", "5/6 · 1.44x", "5/6 · 3.55x", {"runs": [("6/6", {"bold": True, "color": GREEN}), (" · 2.23x", {})]}],
               ["Dropout-heavy", "5/6 · 1.44x", "6/6 · 3.55x", {"runs": [("6/6", {"bold": True, "color": GREEN}), (" · 1.60x", {})]}]],
              col_widths=[1.25, 1.38, 1.40, 1.50], font_size=9.6, header_size=9.6,
              first_col_bold=True, row_heights=[0.52, 0.55, 0.55, 0.55])
    add_paras(s, 7.25, 3.82, 5.53, 0.25, [{"text": "No ECC: 0/6 in all profiles, overhead 1.198x.", "size": 9.2, "color": MUTED}])
    add_card(s, 7.25, 4.12, 5.53, 1.65, fill=SOFT2, line=LINE)
    add_paras(s, 7.42, 4.19, 5.2, 1.5,
              [{"text": "Selected optimizer plans", "size": 11.8, "bold": True, "color": NAVY, "space_after": 3},
               {"text": "Mild / moderate: chunk 64 B, rs 24, XOR group 3, graph decoding — 16 strands", "size": 9.8, "color": SLATE, "bullet": True, "space_after": 2},
               {"text": "Dropout-heavy: chunk 96 B, rs 8, XOR group 5, direct decoding — 10 strands", "size": 9.8, "color": SLATE, "bullet": True}])
    add_rect(s, ML, 5.95, CONTENT_W, 0.80, fill=SOFT, line=LINE, radius=0.1)
    add_paras(s, ML + 0.2, 5.98, CONTENT_W - 0.4, 0.74,
              [{"runs": [("Caveat:  ", {"bold": True, "color": AMBER, "size": 11}),
                         ("3 calibration seeds · 6 held-out seeds · 6 of 360 candidate plans. One-seed gaps are not decisive; optimizer value depends on the regime and objective.",
                          {"color": SLATE, "size": 10.5})]}], anchor=MSO_ANCHOR.MIDDLE)

    # ---------------- 16. E7 masks ----------------
    s = new_slide(
        "E7  ·  SEQUENCE CONSTRAINTS",
        "Sequence constraints make mask search mandatory",
        "On random 1 KiB payloads, masks off or limit 8 yields 0/5; limit 16+ yields 5/5.",
    )
    add_picture_card(s, pngs["fig7_mask_yield"], ML, 1.42, 6.0, 3.55, label="Encoding yield vs mask-search limit")
    add_picture_card(s, pngs["fig7_mask_time"], 6.78, 1.42, 6.0, 3.55, label="Median encode time on success (seconds)")
    stats = [
        ("0/5 → 5/5", "masks off or limit 8 → limit ≥16", GREEN),
        ("0.065 → 0.915 s", "median encode, limit 16 → 256", AMBER),
        ("0.470–0.543 → 0.498–0.500", "GC range narrows; max homopolymer = 4", BLUE),
    ]
    cw = (CONTENT_W - 2 * 0.16) / 3
    cx = ML
    for big, small, acc in stats:
        add_stat(s, cx, 5.15, cw, 1.42, big, small, accent=acc, big_size=17.5)
        cx += cw + 0.16
    add_paras(s, ML, 6.68, CONTENT_W, 0.34,
              [{"text": "Caveat: 5 random high-entropy 1 KiB payloads; structured or compressed data may behave differently; timings vary with machine load.",
                "size": 9.2, "color": MUTED}])

    # ---------------- 17. Evidence & limits ----------------
    s = new_slide(
        "WHAT THE EVIDENCE SAYS",
        "Supported in-silico — and not claimed",
        "Mechanism-level findings are solid within this simulator; physical and universal claims are not.",
    )
    add_bullets_card(s, ML, 1.44, 5.98, 4.55, "Supported (within this simulator)", [
        "Encode and fetch time scale linearly with payload size; overhead converges with size",
        "Inner RS handles substitutions; outer XOR / fountain / hybrid handle whole-strand dropout",
        "More read copies do not replace erasure coding",
        "Consensus rescues substitution- and indel-damaged sets at a runtime cost",
        "Indexed software fetch avoids decoding the whole pool",
        "Optimizer value is regime-dependent; adaptive masks are mandatory under strict constraints",
    ], accent=GREEN, fill=WHITE, title_color=GREEN, body_size=12.2, space_after=8)
    add_bullets_card(s, 6.8, 1.44, 5.98, 4.55, "Not claimed / main limits", [
        "No wet-lab synthesis, storage, PCR or sequencing evidence",
        "No physical density, retention time or lab-retrieval latency claims",
        "12 seeds/cell, 6 held-out seeds, 5 payloads → wide intervals; small gaps shaky",
        "Simple channel: independent per-base edits + dropout; no PCR bias or bursts",
        "Retrieval is a Python dict; 11.2x is a software upper bound",
        "Single machine and implementation; no new codec or theorem",
    ], accent=AMBER, fill=WHITE, title_color=AMBER, body_size=12.2, space_after=8)
    add_rect(s, ML, 6.12, CONTENT_W, 0.72, fill=NAVY, line=None, radius=0.10)
    add_paras(s, ML + 0.24, 6.14, CONTENT_W - 0.48, 0.68,
              [{"runs": [("One-line claim:  ", {"bold": True, "color": "7DD3FC", "size": 11.5}),
                         ("“A reproducible in-silico pilot showing clear mechanism-level trade-offs — a basis for a larger study, not wet-lab proof.”",
                          {"color": WHITE, "size": 11.5, "italic": True})]}], anchor=MSO_ANCHOR.MIDDLE)

    # ---------------- 18. Topic verdict ----------------
    s = new_slide(
        "TOPIC ASSESSMENT",
        "Is this a good MSc topic? — an honest verdict",
        "Strong seed for a supervised MSc; not yet a thesis or paper by itself.",
    )
    add_bullets_card(s, ML, 1.44, 3.95, 4.0, "Strengths", [
        "Complete end-to-end workflow, strict SHA-256 gate",
        "Reproducible: 1,948 checks, tests, CI, public release",
        "Clear mechanism-level trade-offs to build on",
        "Low-cost, low-risk software path; visible extension hooks",
    ], accent=GREEN, fill=WHITE, title_color=GREEN, body_size=11.5, space_after=7)
    add_bullets_card(s, 4.69, 1.44, 3.95, 4.0, "Gaps to close", [
        "Small samples → wide confidence intervals",
        "Simple channel; dictionary lookup is not PCR retrieval",
        "Single implementation and machine; no new codec or theory",
        "No wet-lab validation (optional, high effort)",
    ], accent=AMBER, fill=WHITE, title_color=AMBER, body_size=11.5, space_after=7)
    add_card(s, 8.83, 1.44, 3.95, 4.0, fill=NAVY, line=None)
    add_paras(s, 9.02, 1.56, 3.6, 0.3, [{"text": "VERDICT", "size": 9.5, "bold": True, "color": "7DD3FC"}])
    add_paras(s, 9.02, 1.90, 3.58, 3.4,
              [{"text": "As it stands: a reproducible MSc pilot.", "size": 12.5, "bold": True, "color": WHITE, "space_after": 7},
               {"text": "As an MSc topic: yes — with a supervisor and one sharpened contribution.", "size": 12, "color": "E2E8F0", "space_after": 7},
               {"text": "Best fit: coding theory · bioinformatics · computer systems.", "size": 12, "color": "E2E8F0", "space_after": 7},
               {"text": "With 6–12 months: strong thesis; possible benchmark or tool paper.", "size": 12, "color": "6EE7B7", "bold": True}])
    ratings = [("Clarity", "High", GREEN), ("Rigour", "Medium", AMBER), ("Novelty", "Medium-low", AMBER),
               ("Feasibility", "High", GREEN), ("Growth", "High", GREEN)]
    cw = (CONTENT_W - 4 * 0.13) / 5
    cx = ML
    for k, v, acc in ratings:
        add_card(s, cx, 5.60, cw, 0.60, fill=WHITE, line=LINE)
        add_paras(s, cx + 0.12, 5.64, cw - 0.2, 0.52,
                  [{"runs": [(k + "  ", {"size": 10, "color": SLATE}), (v, {"size": 10.5, "bold": True, "color": acc})]}],
                  anchor=MSO_ANCHOR.MIDDLE)
        cx += cw + 0.13
    add_rect(s, ML, 6.32, CONTENT_W, 0.56, fill=SOFT, line=LINE, radius=0.1)
    add_paras(s, ML + 0.2, 6.34, CONTENT_W - 0.4, 0.52,
              [{"runs": [("To make it strong: ", {"bold": True, "color": NAVY, "size": 10.5}),
                         ("choose ONE contribution — A: pre-registered benchmark  ·  B: simulation-to-wet-lab validation  ·  C: retrieval / systems model.",
                          {"color": SLATE, "size": 10.5})]}], anchor=MSO_ANCHOR.MIDDLE)

    # ---------------- 19. Roadmap ----------------
    s = new_slide(
        "NEXT STEPS FOR DNA",
        "Three realistic directions — and a 30/60/90-day start",
        "Pick one primary contribution; keep the others as backup or collaboration.",
    )
    dirs = [
        ("A", "SOFTWARE-ONLY  ·  LOWEST RISK", "Benchmark & selection rule", GREEN, GREEN_L, [
            "50–200 seeds/cell; pre-register primary endpoints",
            "Payload classes + realistic channels: burst indels, asymmetric substitutions",
            "Strong baselines; effect sizes and confidence intervals",
            "Output: open benchmark, selection rule, thesis/paper",
        ]),
        ("B", "NEEDS A WET LAB", "Simulation → wet-lab validation", AMBER, AMBER_L, [
            "Fit simulator to public sequencing error data",
            "Design and run a small oligo-pool experiment",
            "Compare predicted vs measured recovery",
            "Needs: lab supervisor, biosafety, budget",
        ]),
        ("C", "SOFTWARE-ONLY  ·  SYSTEMS", "Retrieval & systems model", BLUE, BLUE_L, [
            "Primer / address matching with mismatch + dropout",
            "Scale pools to hundreds or thousands of objects",
            "Model index loss and end-to-end cost",
            "Output: retrieval simulator + scaling study",
        ]),
    ]
    cw = (CONTENT_W - 2 * 0.17) / 3
    cx = ML
    for tag, env, name, acc, light, items in dirs:
        add_card(s, cx, 1.42, cw, 3.22, fill=WHITE, line=LINE)
        add_rect(s, cx, 1.42, cw, 0.70, fill=acc, line=None, shape=MSO_SHAPE.RECTANGLE)
        add_paras(s, cx + 0.16, 1.48, cw - 0.3, 0.26, [{"text": f"{tag}  ·  {env}", "size": 9, "bold": True, "color": "ECFDF5" if acc == GREEN else ("FEF3C7" if acc == AMBER else "DBEAFE")}])
        add_paras(s, cx + 0.16, 1.72, cw - 0.3, 0.34, [{"text": name, "size": 14.5, "bold": True, "color": WHITE}])
        add_paras(s, cx + 0.18, 2.26, cw - 0.34, 2.25,
                  [{"text": it, "size": 10.8, "color": INK, "bullet": True, "space_after": 5, "line_spacing": 0.95} for it in items])
        cx += cw + 0.17
    phases = [
        ("Days 1–30", "Choose direction · write 2–3 page research brief + pre-registration · small seed pilot · shortlist 6–10 professors and send first emails", "94A3B8"),
        ("Days 31–60", "Refine protocol with supervisor feedback · add channels or retrieval model · run main sweep on a small seed block · draft methods", TEAL),
        ("Days 61–90", "Scale to final seeds · analyse with CIs and effect sizes · draft results / thesis proposal · decide on optional wet-lab collaboration", PURPLE),
    ]
    cw = (CONTENT_W - 2 * 0.15) / 3
    cx = ML
    for t, b, acc in phases:
        add_card(s, cx, 4.82, cw, 1.38, fill=SOFT2, line=LINE)
        add_rect(s, cx, 4.82, 0.07, 1.38, fill=acc, line=None, shape=MSO_SHAPE.RECTANGLE)
        add_paras(s, cx + 0.18, 4.90, cw - 0.3, 0.28, [{"text": t, "size": 12.5, "bold": True, "color": NAVY}])
        add_paras(s, cx + 0.18, 5.21, cw - 0.32, 0.95, [{"text": b, "size": 9.8, "color": SLATE, "line_spacing": 0.95}])
        cx += cw + 0.15
    add_paras(s, ML, 6.42, CONTENT_W, 0.34,
              [{"runs": [("6–12 months:  ", {"bold": True, "color": NAVY, "size": 11}),
                         ("full study, thesis and manuscript (+ optional wet-lab validation). Keep the v1.0.0 release frozen as the reproducible baseline.",
                          {"color": SLATE, "size": 10.5})]}])

    # ---------------- 20. Professor playbook ----------------
    s = new_slide(
        "FINDING A SUPERVISOR",
        "How to approach a professor — and make it easy to say yes",
        "Specific fit, small ask, honest evidence. Six to ten tailored contacts beat fifty generic emails.",
    )
    steps = [
        ("1", "Target", "6–10 professors active in coding theory, bioinformatics, DNA storage or storage systems. Read 2–3 recent papers each; check MSc openings."),
        ("2", "Package", "One-page brief + 2-page CV + repo/report links + short deck. No huge attachments; make the email readable on a phone."),
        ("3", "Email", "Under 200 words: name one specific paper of theirs, one sentence on what you built, and a 15-minute meeting request."),
        ("4", "Follow up", "One polite nudge after 7–10 working days. No reply after that? Move to the next professor."),
        ("5", "Meeting", "Lead with a 3-minute pitch; state limitations before they ask; ask about projects, funding, supervision style and software-only options."),
        ("6", "After", "Send a thank-you note + 1-page summary. Then follow the formal application and mention the contact in your statement of purpose."),
    ]
    yy = 1.42
    for num, name, desc in steps:
        add_card(s, ML, yy, 6.15, 0.82, fill=WHITE, line=LINE)
        circ = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(ML + 0.16), Inches(yy + 0.19), Inches(0.44), Inches(0.44))
        circ.fill.solid(); circ.fill.fore_color.rgb = rgb(TEAL); circ.line.fill.background()
        tf = circ.text_frame; tf.text = num; tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        tf.paragraphs[0].alignment = PP_ALIGN.CENTER
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        r = tf.paragraphs[0].runs[0]; r.font.size = Pt(13); r.font.bold = True; r.font.name = FONT; r.font.color.rgb = rgb(WHITE)
        add_paras(s, ML + 0.74, yy + 0.08, 1.25, 0.3, [{"text": name, "size": 12, "bold": True, "color": NAVY}])
        add_paras(s, ML + 2.0, yy + 0.08, 4.02, 0.70, [{"text": desc, "size": 9.9, "color": SLATE, "line_spacing": 0.95}])
        yy += 0.89
    add_bullets_card(s, 6.93, 1.42, 5.85, 2.92, "Ask in the meeting", [
        "Which current projects could an MSc student join — and what would be a useful first contribution?",
        "Would you supervise a software-only MSc, or do you expect a lab component?",
        "What funding, scholarships or teaching assistantships exist, and what are the deadlines?",
        "Which two of your papers should I read before we speak?",
        "What would make this a successful MSc by the end?",
    ], accent=TEAL, body_size=10.7, title_size=13.5, space_after=4)
    add_bullets_card(s, 6.93, 4.50, 5.85, 2.36, "Avoid", [
        "Mass-emailing the same generic letter",
        "Overclaiming: “I built a DNA storage system” or implying wet-lab results",
        "Huge attachments or sending the whole repository by email",
        "Asking a professor to do work before admission",
        "Ignoring departmental deadlines and the formal application route",
    ], accent=RED, fill=RED_L, title_color=RED, body_size=10.7, title_size=13.5, space_after=4)

    # ---------------- 21. Email template ----------------
    s = new_slide(
        "OUTREACH TEMPLATE",
        "A short, specific email — adapt every line",
        "About 150 words. Attach the one-page brief and CV; link the repository, report and deck.",
    )
    add_card(s, ML, 1.42, 8.35, 5.45, fill=WHITE, line=LINE)
    paras = [
        {"runs": [("Subject:  ", {"bold": True, "color": NAVY, "size": 11.5}),
                  ("MSc supervision enquiry — reproducible in-silico DNA storage testbed", {"color": INK, "size": 11.5})], "space_after": 8},
        {"text": "Dear Professor [Surname],", "size": 11.5, "color": INK, "space_after": 7},
        {"text": "I am [Name], a [degree/background] student interested in DNA data storage. Your recent work on [specific paper/topic] connects closely to a project I have just released.",
         "size": 11.5, "color": INK, "space_after": 7, "line_spacing": 1.02},
        {"text": "I built an in-silico DNA storage virtual lab on OligoArk 0.6.0. It encodes bytes into sequence-constrained DNA, simulates noisy sequencing, fetches and decodes objects, and counts a recovery only on exact SHA-256 match. Seven experiments compare redundancy, consensus decoding and indexed access; the release is reproducible, passes 1,948 checks, and is documented in a report. All results are software-only — no wet lab was involved.",
         "size": 11.5, "color": INK, "space_after": 7, "line_spacing": 1.02},
        {"text": "I would like to expand this into an MSc project — for example a pre-registered benchmark or a primer-aware retrieval model. Could I ask for a 15-minute online meeting to discuss whether it could fit your group for [term/year]?",
         "size": 11.5, "color": INK, "space_after": 7, "line_spacing": 1.02},
        {"runs": [("Repository: ", {"bold": True, "color": NAVY, "size": 11}),
                  ("github.com/muhammadumerm95-droid/dna-storage-virtual-lab", {"color": TEAL_D, "size": 11})], "space_after": 3},
        {"text": "One-page brief and CV attached. Thank you for your time.", "size": 11, "color": SLATE, "space_after": 7},
        {"text": "Best regards,", "size": 11.5, "color": INK, "space_after": 0},
        {"text": "[Name]  ·  [email]  ·  [website / LinkedIn]", "size": 11.5, "color": INK},
    ]
    add_paras(s, ML + 0.24, 1.58, 7.88, 5.15, paras)
    add_bullets_card(s, 9.12, 1.42, 3.66, 2.75, "Before you send", [
        "Replace every [bracket] — especially the professor's paper / topic",
        "Check the department's MSc deadlines and funding route",
        "Attach the one-page brief + 2-page CV only",
        "Send from a professional email address",
    ], accent=GREEN, body_size=10, title_size=12.5, space_after=4)
    add_card(s, 9.12, 4.32, 3.66, 2.55, fill=NAVY, line=None)
    add_paras(s, 9.30, 4.42, 3.34, 0.28, [{"text": "ONE FOLLOW-UP (7–10 DAYS)", "size": 9, "bold": True, "color": "7DD3FC"}])
    add_paras(s, 9.30, 4.72, 3.32, 2.05,
              [{"text": "“Dear Professor [Surname], I am following up briefly on my note about an MSc project on DNA storage. If the topic is not a fit for your group, a one-line reply would help me look elsewhere; if it is, I would welcome a short meeting at your convenience. Thank you.”",
                "size": 9.8, "color": "E2E8F0", "italic": True, "line_spacing": 1.0, "space_after": 6},
               {"text": "No repeated chasing.", "size": 9.5, "bold": True, "color": "6EE7B7"}])

    # ---------------- 22. Closing ----------------
    s = prs.slides.add_slide(blank)
    bg = s.background.fill
    bg.solid(); bg.fore_color.rgb = rgb(NAVY)
    for i, ch in enumerate("ACGT"):
        add_paras(s, 11.05, 1.42 + i * 1.16, 1.5, 1.15,
                  [{"text": ch, "size": 62, "bold": True, "color": NAVY3, "align": PP_ALIGN.CENTER}])
    add_line(s, 10.78, 1.38, 0.03, 4.65, color="1B4A73")
    add_paras(s, 0.82, 0.85, 9.8, 0.3,
              [{"text": "THANK YOU", "size": 11, "bold": True, "color": "7DD3FC"}])
    add_paras(s, 0.82, 1.22, 9.8, 1.0,
              [{"text": "Questions?", "size": 46, "bold": True, "color": WHITE}])
    add_paras(s, 0.84, 2.32, 9.4, 0.5,
              [{"text": "Everything is public, reproducible and in-silico.", "size": 17, "color": "CBD5E1"}])
    links = [
        ("Repository", "github.com/muhammadumerm95-droid/dna-storage-virtual-lab"),
        ("Release v1.0.0", "github.com/muhammadumerm95-droid/dna-storage-virtual-lab/releases/tag/v1.0.0"),
        ("Report PDF", "docs/report.pdf"),
        ("Start reading", "docs/READING_GUIDE.md"),
        ("This deck", "docs/presentation/"),
    ]
    yy = 3.08
    for k, v in links:
        add_paras(s, 0.86, yy, 1.75, 0.3, [{"text": k, "size": 11.5, "bold": True, "color": "7DD3FC"}])
        add_paras(s, 2.62, yy, 8.2, 0.3, [{"text": v, "size": 11.5, "color": WHITE}])
        yy += 0.37
    add_rect(s, 0.82, 5.22, 9.55, 0.62, fill=NAVY2, line=None, radius=0.12)
    add_paras(s, 0.98, 5.24, 9.25, 0.58,
              [{"runs": [("Verified:  ", {"bold": True, "color": "6EE7B7", "size": 11}),
                         ("1,948 checks  ·  8 unit tests  ·  CI green  ·  MIT licence  ·  Python 3.13 / OligoArk 0.6.0", {"color": "E2E8F0", "size": 10.5})]}],
              anchor=MSO_ANCHOR.MIDDLE)
    add_paras(s, 0.82, 6.20, 9.7, 0.7,
              [{"text": "All results are simulated software measurements — no DNA synthesis, storage, PCR or sequencing was performed.",
                "size": 10.5, "color": "94A3B8", "line_spacing": 1.0}])

    return prs


def convert_to_pdf(pptx_path: Path, out_dir: Path) -> None:
    soffice = None
    for cand in [r"C:\Program Files\LibreOffice\program\soffice.exe", shutil.which("soffice"), shutil.which("libreoffice")]:
        if cand and Path(cand).exists():
            soffice = cand
            break
    if not soffice:
        print("LibreOffice not found; skipped PDF conversion.")
        return
    profile = Path(tempfile.mkdtemp(prefix="lo_profile_"))
    try:
        cmd = [soffice, f"-env:UserInstallation={profile.as_uri()}", "--headless", "--norestore",
               "--convert-to", "pdf", "--outdir", str(out_dir), str(pptx_path)]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        produced = out_dir / (pptx_path.stem + ".pdf")
        print("LibreOffice:", "OK" if produced.exists() else "FAILED", res.stdout.strip(), res.stderr.strip()[-300:])
    finally:
        shutil.rmtree(profile, ignore_errors=True)


def main() -> int:
    total = 22
    with tempfile.TemporaryDirectory(prefix="dnalab_slides_") as td:
        tmp = Path(td)
        print("Rendering SVG figures to PNG ...")
        pngs = prepare_pngs(tmp)
        print(f"  {len(pngs)} figures rendered")
        prs = build_deck(pngs, total)
        prs.save(PPTX_OUT)
        print("Wrote", PPTX_OUT)
    convert_to_pdf(PPTX_OUT, OUT_DIR)
    if PDF_OUT.exists():
        print("Wrote", PDF_OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
