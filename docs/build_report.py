"""
build_report.py
===============
Converts docs/PROJECT_REPORT.md into a styled, print-ready HTML document.

Usage (from the project root):
    .\\venv\\Scripts\\python.exe docs\\build_report.py

Requires the small ``markdown`` package:
    .\\venv\\Scripts\\python.exe -m pip install markdown

Then open docs/PROJECT_REPORT.html in a browser and use
File > Print > Save as PDF to produce a PDF copy.
"""

from pathlib import Path

import markdown

DOCS = Path(__file__).resolve().parent
SOURCE = DOCS / "PROJECT_REPORT.md"
TARGET = DOCS / "PROJECT_REPORT.html"

CSS = """
:root {
  --ink: #1f2937;
  --muted: #4b5563;
  --accent: #0f4c81;
  --accent-soft: #e8f0f8;
  --line: #d1d5db;
  --code-bg: #f3f4f6;
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0 auto;
  max-width: 900px;
  padding: 40px 32px 80px;
  font-family: Georgia, "Times New Roman", serif;
  font-size: 12pt;
  line-height: 1.65;
  color: var(--ink);
  background: #ffffff;
}
h1, h2, h3, h4 {
  font-family: "Segoe UI", Arial, sans-serif;
  color: var(--accent);
  line-height: 1.25;
}
h1 { font-size: 26pt; margin: 0 0 6px; text-align: center; }
h2 {
  font-size: 16pt;
  margin-top: 34px;
  padding-bottom: 6px;
  border-bottom: 2px solid var(--accent);
}
h3 { font-size: 13pt; margin-top: 24px; }
p { margin: 10px 0; text-align: justify; }
a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; }
hr { border: 0; border-top: 1px solid var(--line); margin: 28px 0; }
blockquote {
  margin: 16px 0;
  padding: 12px 18px;
  background: var(--accent-soft);
  border-left: 4px solid var(--accent);
  color: var(--muted);
}
blockquote p { margin: 4px 0; }
code {
  font-family: Consolas, "Courier New", monospace;
  font-size: 10pt;
  background: var(--code-bg);
  padding: 1px 5px;
  border-radius: 3px;
}
pre {
  background: var(--code-bg);
  border: 1px solid var(--line);
  border-radius: 6px;
  padding: 14px 16px;
  overflow-x: auto;
  line-height: 1.4;
}
pre code { background: none; padding: 0; font-size: 9.5pt; }
table {
  width: 100%;
  border-collapse: collapse;
  margin: 16px 0;
  font-family: "Segoe UI", Arial, sans-serif;
  font-size: 10.5pt;
}
th, td { border: 1px solid var(--line); padding: 8px 10px; text-align: left; vertical-align: top; }
th { background: var(--accent); color: #ffffff; font-weight: 600; }
tbody tr:nth-child(even) { background: #f9fafb; }
ul, ol { margin: 10px 0 10px 24px; padding: 0; }
li { margin: 5px 0; }
.toolbar {
  position: sticky;
  top: 0;
  z-index: 10;
  margin: -40px -32px 24px;
  padding: 10px 20px;
  background: var(--accent);
  color: #ffffff;
  font-family: "Segoe UI", Arial, sans-serif;
  font-size: 10.5pt;
  text-align: center;
}
.toolbar button {
  margin-left: 10px;
  padding: 6px 14px;
  border: 0;
  border-radius: 4px;
  background: #ffffff;
  color: var(--accent);
  font-weight: 600;
  cursor: pointer;
}
@media print {
  .toolbar { display: none; }
  body { max-width: none; padding: 0; font-size: 11pt; }
  h2 { page-break-after: avoid; }
  table, pre, blockquote { page-break-inside: avoid; }
  a { color: var(--ink); }
}
"""

HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>India Air Quality Analytics - Project Report</title>
<style>{css}</style>
</head>
<body>
<div class="toolbar">
  Print-ready report &mdash; press Ctrl+P and choose "Save as PDF"
  <button onclick="window.print()">Print / Save as PDF</button>
</div>
{content}
</body>
</html>
"""


def main() -> None:
    text = SOURCE.read_text(encoding="utf-8")
    body = markdown.markdown(
        text,
        extensions=["tables", "fenced_code", "sane_lists", "toc", "attr_list"],
    )
    TARGET.write_text(
        HTML.format(css=CSS, content=body),
        encoding="utf-8",
    )
    print(f"[ok] Wrote {TARGET}")


if __name__ == "__main__":
    main()
