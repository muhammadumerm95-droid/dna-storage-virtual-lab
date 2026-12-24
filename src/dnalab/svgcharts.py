"""Dependency-free SVG chart primitives used by the virtual lab reports.

Only the Python standard library is required.  The generated SVG files are
self-contained, render in any browser, and embed directly in the HTML/PDF
journal report.
"""

from __future__ import annotations

import html
import math
from pathlib import Path
from typing import Iterable, Sequence

PALETTE = ["#0f766e", "#d97706", "#2563eb", "#dc2626", "#7c3aed", "#059669", "#475569"]
FONT = "Segoe UI, Arial, Helvetica, sans-serif"


def _esc(text: object) -> str:
    return html.escape(str(text), quote=True)


def _fmt_tick(value: float) -> str:
    if value == 0:
        return "0"
    av = abs(value)
    if av >= 1000:
        return f"{value:,.0f}"
    if av >= 100:
        return f"{value:.0f}"
    if av >= 10:
        return f"{value:.1f}".rstrip("0").rstrip(".")
    if av >= 1:
        return f"{value:.2f}".rstrip("0").rstrip(".")
    return f"{value:.3g}"


def _nice_step(span: float, target_ticks: int = 5) -> float:
    if span <= 0:
        return 1.0
    raw = span / target_ticks
    mag = 10 ** math.floor(math.log10(raw))
    for mult in (1, 2, 2.5, 5, 10):
        if raw <= mult * mag:
            return mult * mag
    return 10 * mag


def _wrap_note(note: str | None, max_chars: int) -> list[str]:
    """Wrap a chart note into lines that fit inside the plot width."""
    if not note:
        return []
    words = note.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = word if not current else f"{current} {word}"
        if len(candidate) <= max_chars:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def _draw_note(lines: Sequence[str], left: float, height: int) -> list[str]:
    out: list[str] = []
    n = len(lines)
    for idx, line in enumerate(lines):
        y = height - 8 - 14 * (n - 1 - idx)
        out.append(
            f'<text x="{left}" y="{y}" font-family="{FONT}" font-size="11" fill="#64748b">{_esc(line)}</text>'
        )
    return out


def _wrap_svg(width: int, height: int, body: list[str], title: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{_esc(title)}">\n'
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="#ffffff"/>\n'
        + "\n".join(body)
        + "\n</svg>\n"
    )


def _legend(x: float, y: float, items: Sequence[tuple[str, str]], max_width: float = 860) -> str:
    """Horizontal legend starting at (x, y). Returns SVG group string."""
    parts = [f'<g font-family="{FONT}" font-size="12" fill="#334155">']
    cx = x
    cy = y
    for name, color in items:
        w = 28 + 7.2 * len(name) + 26
        if cx + w > x + max_width:
            cx = x
            cy += 20
        parts.append(
            f'<rect x="{cx:.1f}" y="{cy - 9:.1f}" width="12" height="12" rx="2" fill="{color}"/>'
            f'<text x="{cx + 18:.1f}" y="{cy + 1:.1f}">{_esc(name)}</text>'
        )
        cx += w
    parts.append("</g>")
    return "".join(parts)


def line_chart(
    path: str | Path,
    title: str,
    x_label: str,
    y_label: str,
    x_values: Sequence[float],
    series: Sequence[tuple[str, Sequence[float]]],
    *,
    logx: bool = False,
    logy: bool = False,
    x_suffix: str = "",
    y_suffix: str = "",
    note: str | None = None,
    width: int = 920,
    height: int = 540,
    value_labels: bool = False,
) -> Path:
    """Line chart with optional log10 axes for x and/or y."""
    left, right, top = 86, 36, 92
    note_lines = _wrap_note(note, int((width - left - right) / 5.6))
    extra_bottom = 14 * max(0, len(note_lines) - 1)
    bottom = 84 + extra_bottom
    plot_w = width - left - right
    plot_h = height - top - bottom
    xs = [float(v) for v in x_values]

    def tx(v: float) -> float:
        if logx:
            lo, hi = math.log10(min(xs)), math.log10(max(xs))
            frac = 0.5 if hi == lo else (math.log10(v) - lo) / (hi - lo)
        else:
            lo, hi = min(xs), max(xs)
            frac = 0.5 if hi == lo else (v - lo) / (hi - lo)
        return left + frac * plot_w

    all_y = [float(v) for _, ys in series for v in ys if v is not None and (v > 0 or not logy)]
    y_max = max(all_y) if all_y else 1.0
    y_min = min(all_y) if all_y else 0.0
    if logy:
        y_lo = min(v for v in all_y if v > 0) / 1.6
        y_hi = y_max * 1.5
    else:
        y_lo = 0.0
        y_hi = y_max * 1.15 if y_max > 0 else 1.0

    def ty(v: float) -> float:
        if logy:
            v = max(v, 1e-12)
            frac = (math.log10(v) - math.log10(y_lo)) / (math.log10(y_hi) - math.log10(y_lo))
        else:
            frac = (v - y_lo) / (y_hi - y_lo) if y_hi > y_lo else 0.0
        return top + plot_h - max(0.0, min(1.0, frac)) * plot_h

    body: list[str] = []
    body.append(
        f'<text x="{width / 2:.1f}" y="32" text-anchor="middle" font-family="{FONT}" '
        f'font-size="18" font-weight="600" fill="#0f172a">{_esc(title)}</text>'
    )
    body.append(_legend(left, 58, [(name, PALETTE[i % len(PALETTE)]) for i, (name, _) in enumerate(series)]))

    # y grid + ticks
    y_ticks: list[tuple[float, str]] = []
    if logy:
        e0 = math.floor(math.log10(y_lo)) - 1
        e1 = math.ceil(math.log10(y_hi)) + 1
        for e in range(e0, e1 + 1):
            val = 10.0 ** e
            if y_lo <= val <= y_hi:
                y_ticks.append((val, f"{val:.0e}".replace("e+0", "e").replace("e-0", "e-").replace("e+", "e")))
    else:
        step = _nice_step(y_hi - y_lo)
        t = 0.0
        while t <= y_hi + step * 0.5:
            y_ticks.append((t, _fmt_tick(t)))
            t += step
    for val, label in y_ticks:
        y = ty(val)
        body.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left + plot_w}" y2="{y:.1f}" stroke="#e2e8f0" stroke-width="1"/>')
        body.append(
            f'<text x="{left - 10}" y="{y + 4:.1f}" text-anchor="end" font-family="{FONT}" '
            f'font-size="12" fill="#475569">{_esc(label)}{_esc(y_suffix)}</text>'
        )

    # x ticks + grid
    x_ticks: list[tuple[float, str]] = []
    if logx:
        # Put ticks directly on the measured x values so ticks line up with data points.
        seen: set[float] = set()
        for v in sorted(xs):
            if v in seen:
                continue
            seen.add(v)
            if v >= 1024 and v % 1024 == 0:
                label = f"{v / 1024:g}K"
            else:
                label = _fmt_tick(v)
            x_ticks.append((v, label))
    else:
        x_ticks = [(v, _fmt_tick(v)) for v in xs]
    for val, label in x_ticks:
        x = tx(val)
        body.append(f'<line x1="{x:.1f}" y1="{top}" x2="{x:.1f}" y2="{top + plot_h}" stroke="#eef2f7" stroke-width="1"/>')
        body.append(
            f'<text x="{x:.1f}" y="{top + plot_h + 22}" text-anchor="middle" font-family="{FONT}" '
            f'font-size="12" fill="#475569">{_esc(label)}{_esc(x_suffix)}</text>'
        )

    # axes
    body.append(f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top + plot_h}" stroke="#94a3b8" stroke-width="1.2"/>')
    body.append(f'<line x1="{left}" y1="{top + plot_h}" x2="{left + plot_w}" y2="{top + plot_h}" stroke="#94a3b8" stroke-width="1.2"/>')
    body.append(
        f'<text x="{left + plot_w / 2:.1f}" y="{height - 26 - extra_bottom}" text-anchor="middle" font-family="{FONT}" '
        f'font-size="13" fill="#334155">{_esc(x_label)}</text>'
    )
    body.append(
        f'<text x="22" y="{top + plot_h / 2:.1f}" text-anchor="middle" font-family="{FONT}" font-size="13" '
        f'fill="#334155" transform="rotate(-90 22 {top + plot_h / 2:.1f})">{_esc(y_label)}</text>'
    )

    # series
    for i, (name, ys) in enumerate(series):
        color = PALETTE[i % len(PALETTE)]
        pts = [(tx(xv), ty(float(yv))) for xv, yv in zip(xs, ys) if yv is not None]
        if not pts:
            continue
        d = " ".join(f"{'M' if j == 0 else 'L'}{px:.1f},{py:.1f}" for j, (px, py) in enumerate(pts))
        body.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="2.6" stroke-linejoin="round" stroke-linecap="round"/>')
        for j, (px, py) in enumerate(pts):
            body.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="4.6" fill="#ffffff" stroke="{color}" stroke-width="2.4"/>')
            if value_labels:
                raw = float(ys[j])
                label = f"{raw:.3g}"
                body.append(
                    f'<text x="{px:.1f}" y="{py - 11:.1f}" text-anchor="middle" font-family="{FONT}" '
                    f'font-size="11" fill="{color}">{_esc(label)}</text>'
                )
    if note_lines:
        body.extend(_draw_note(note_lines, left, height))
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(_wrap_svg(width, height, body, title), encoding="utf-8")
    return out


def grouped_bar_chart(
    path: str | Path,
    title: str,
    categories: Sequence[str],
    series: Sequence[tuple[str, Sequence[float]]],
    *,
    y_label: str = "",
    y_max: float | None = None,
    percent: bool = False,
    logy: bool = False,
    value_fmt: str = "{:.3g}",
    note: str | None = None,
    width: int = 960,
    height: int = 560,
    show_values: bool = True,
) -> Path:
    """Grouped vertical bar chart with optional log10 y-axis and value labels."""
    left, right, top = 80, 28, 96
    note_lines = _wrap_note(note, int((width - left - right) / 5.6))
    extra_bottom = 14 * max(0, len(note_lines) - 1)
    bottom = 120 + extra_bottom
    plot_w = width - left - right
    plot_h = height - top - bottom
    n_cat = max(1, len(categories))
    n_ser = max(1, len(series))
    group_w = plot_w / n_cat
    bar_gap = 0.12
    inner = group_w * 0.82
    bar_w = inner / n_ser

    all_vals = [float(v) for _, vals in series for v in vals]
    if logy:
        pos = [v for v in all_vals if v > 0]
        hi = y_max if y_max is not None else (max(pos) if pos else 1.0) * 1.6
        lo = min(pos) / 1.8 if pos else 0.001
        log_lo, log_hi = math.log10(lo), math.log10(hi)
        vmax = hi
    else:
        vmax = y_max if y_max is not None else (max(all_vals) if all_vals else 1.0) * 1.15

    def ty(v: float) -> float:
        if logy:
            v = max(v, 10 ** -12)
            frac = (math.log10(v) - log_lo) / (log_hi - log_lo)
        else:
            frac = (v / vmax) if vmax > 0 else 0.0
        return top + plot_h - max(0.0, min(1.0, frac)) * plot_h

    display_fmt = "{:.0%}" if percent else value_fmt
    body: list[str] = []
    body.append(
        f'<text x="{width / 2:.1f}" y="32" text-anchor="middle" font-family="{FONT}" '
        f'font-size="18" font-weight="600" fill="#0f172a">{_esc(title)}</text>'
    )
    body.append(_legend(left, 58, [(name, PALETTE[i % len(PALETTE)]) for i, (name, _) in enumerate(series)]))

    if logy:
        e0, e1 = math.floor(log_lo), math.ceil(log_hi)
        y_ticks = []
        for e in range(e0, e1 + 1):
            val = 10.0 ** e
            if lo <= val <= hi:
                label = f"{val:.0e}".replace("e+0", "e").replace("e-0", "e-").replace("e+", "e")
                y_ticks.append((val, label))
    else:
        step = _nice_step(vmax)
        y_ticks = []
        t = 0.0
        while t <= vmax * 1.0001:
            y_ticks.append((t, f"{t:.0%}" if percent else _fmt_tick(t)))
            t += step
    for val, label in y_ticks:
        y = ty(val)
        body.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left + plot_w}" y2="{y:.1f}" stroke="#e2e8f0" stroke-width="1"/>')
        body.append(
            f'<text x="{left - 10}" y="{y + 4:.1f}" text-anchor="end" font-family="{FONT}" '
            f'font-size="12" fill="#475569">{_esc(label)}</text>'
        )
    body.append(f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top + plot_h}" stroke="#94a3b8" stroke-width="1.2"/>')
    body.append(f'<line x1="{left}" y1="{top + plot_h}" x2="{left + plot_w}" y2="{top + plot_h}" stroke="#94a3b8" stroke-width="1.2"/>')
    if y_label:
        body.append(
            f'<text x="22" y="{top + plot_h / 2:.1f}" text-anchor="middle" font-family="{FONT}" font-size="13" '
            f'fill="#334155" transform="rotate(-90 22 {top + plot_h / 2:.1f})">{_esc(y_label)}</text>'
        )

    for ci, cat in enumerate(categories):
        gx = left + ci * group_w
        start = gx + (group_w - bar_w * n_ser) / 2
        for si, (name, vals) in enumerate(series):
            v = float(vals[ci]) if ci < len(vals) else 0.0
            color = PALETTE[si % len(PALETTE)]
            x = start + si * bar_w + bar_w * bar_gap / 2
            bw = bar_w * (1 - bar_gap)
            if v <= 0:
                y_top = top + plot_h
                h = 0.0
            else:
                y_top = ty(v)
                h = top + plot_h - y_top
            body.append(f'<rect x="{x:.1f}" y="{y_top:.1f}" width="{bw:.1f}" height="{max(0.0, h):.1f}" rx="2" fill="{color}"/>')
            if show_values and len(categories) * len(series) <= 40:
                label = display_fmt.format(v)
                body.append(
                    f'<text x="{x + bw / 2:.1f}" y="{y_top - 5:.1f}" text-anchor="middle" font-family="{FONT}" '
                    f'font-size="10.5" fill="#334155">{_esc(label)}</text>'
                )
        body.append(
            f'<text x="{gx + group_w / 2:.1f}" y="{top + plot_h + 22}" text-anchor="middle" font-family="{FONT}" '
            f'font-size="12" fill="#334155">{_esc(cat)}</text>'
        )
    if note_lines:
        body.extend(_draw_note(note_lines, left, height))
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(_wrap_svg(width, height, body, title), encoding="utf-8")
    return out


def _hex_to_rgb(color: str) -> tuple[int, int, int]:
    color = color.lstrip("#")
    return int(color[0:2], 16), int(color[2:4], 16), int(color[4:6], 16)


def _mix(c1: str, c2: str, t: float) -> str:
    t = max(0.0, min(1.0, t))
    r1, g1, b1 = _hex_to_rgb(c1)
    r2, g2, b2 = _hex_to_rgb(c2)
    return "#%02x%02x%02x" % (
        round(r1 + (r2 - r1) * t),
        round(g1 + (g2 - g1) * t),
        round(b1 + (b2 - b1) * t),
    )


def heatmap(
    path: str | Path,
    title: str,
    row_labels: Sequence[str],
    col_labels: Sequence[str],
    values: Sequence[Sequence[float]],
    *,
    fmt: str = "{:.0%}",
    note: str | None = None,
    width: int = 980,
    height: int | None = None,
) -> Path:
    """Annotated heatmap (rows x columns), light-to-dark teal."""
    left, right, top, bottom = 150, 30, 84, 84
    cell_w = (width - left - right) / max(1, len(col_labels))
    cell_h = 46
    if height is None:
        height = top + bottom + cell_h * len(row_labels) + 22
    body: list[str] = []
    body.append(
        f'<text x="{width / 2:.1f}" y="32" text-anchor="middle" font-family="{FONT}" '
        f'font-size="18" font-weight="600" fill="#0f172a">{_esc(title)}</text>'
    )
    flat = [float(v) for row in values for v in row]
    vmin, vmax = (min(flat), max(flat)) if flat else (0.0, 1.0)
    for ci, col in enumerate(col_labels):
        cx = left + ci * cell_w + cell_w / 2
        body.append(
            f'<text x="{cx:.1f}" y="{top - 16}" text-anchor="middle" font-family="{FONT}" font-size="11.5" '
            f'fill="#334155">{_esc(col)}</text>'
        )
    for ri, rlabel in enumerate(row_labels):
        y = top + ri * cell_h
        body.append(
            f'<text x="{left - 12}" y="{y + cell_h / 2 + 4:.1f}" text-anchor="end" font-family="{FONT}" '
            f'font-size="12.5" fill="#0f172a">{_esc(rlabel)}</text>'
        )
        for ci in range(len(col_labels)):
            v = float(values[ri][ci]) if ci < len(values[ri]) else 0.0
            frac = 0.0 if vmax == vmin else (v - vmin) / (vmax - vmin)
            fill = _mix("#f0fdfa", "#0f766e", frac)
            text_color = "#ffffff" if frac > 0.55 else "#0f172a"
            x = left + ci * cell_w
            body.append(
                f'<rect x="{x + 1.5:.1f}" y="{y + 1.5:.1f}" width="{cell_w - 3:.1f}" height="{cell_h - 3:.1f}" '
                f'rx="4" fill="{fill}"/>'
            )
            body.append(
                f'<text x="{x + cell_w / 2:.1f}" y="{y + cell_h / 2 + 4:.1f}" text-anchor="middle" '
                f'font-family="{FONT}" font-size="12" font-weight="600" fill="{text_color}">{_esc(fmt.format(v))}</text>'
            )
    if note:
        body.append(f'<text x="{left}" y="{height - 10}" font-family="{FONT}" font-size="11" fill="#64748b">{_esc(note)}</text>')
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(_wrap_svg(width, height, body, title), encoding="utf-8")
    return out
