"""Build all figures and the report/result-notes documents from saved experiment results.

Usage:
    python experiments/build_report.py
    python experiments/build_report.py --no-pdf
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from common import ROOT, ensure_dirs  # noqa: E402

from dnalab.charts import build_all  # noqa: E402
from dnalab.report import write_report_files  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--no-pdf", action="store_true", help="Skip headless PDF generation")
    args = parser.parse_args(argv)
    ensure_dirs()
    print("Building figures ...")
    figures = build_all(verbose=True)
    print(f"Built {len(figures)} figures.")
    print("Building report and result notes ...")
    status = write_report_files(make_pdf=not args.no_pdf, verbose=True)
    print(f"Report HTML: {status['report_html']}")
    if status.get("pdf"):
        print(f"Report PDF:  {status['pdf']}")
    elif not args.no_pdf:
        print(f"PDF not generated: {status.get('pdf_message')}")
    print(f"Result notes: {status['result_notes_md']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
