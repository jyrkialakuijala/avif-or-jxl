#!/usr/bin/env python3
"""report/index.html -> report/report.pdf with headless Chrome/Chromium.

Collapsed <details> sections are opened for print, so the PDF has everything the page has.
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    browser = next((b for b in ("google-chrome", "chromium", "chromium-browser") if shutil.which(b)), None)
    if browser is None:
        sys.exit("needs google-chrome or chromium")
    html = (ROOT / "report/index.html").read_text().replace("<details>", "<details open>")
    out = ROOT / "report/report.pdf"
    with tempfile.TemporaryDirectory() as d:
        src = Path(d) / "index.html"
        src.write_text(html)
        subprocess.run([browser, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                        "--virtual-time-budget=5000", f"--print-to-pdf={out}", src.as_uri()],
                       check=True, capture_output=True)
    print(out)


if __name__ == "__main__":
    main()
