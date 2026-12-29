#!/bin/sh
# Build to a folder outside the repository and list label problems, overfull lines and pending values.
# Usage: paper/journal/build_check.sh OUTDIR
set -eu
here=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$1"
tectonic --keep-logs -o "$1" "$here/main.tex" >/dev/null 2>"$1/stderr.txt" || { tail -20 "$1/stderr.txt"; exit 1; }
grep -nE 'undefined|multiply defined|Overfull' "$1/main.log" || echo "no undefined or duplicate labels, no overfull lines"
uv run --no-project --with pymupdf python - "$1/main.pdf" <<'P'
import re, sys, pymupdf
doc = pymupdf.open(sys.argv[1])
text = [p.get_text() for p in doc]
print("pages:", len(doc), "| pending:", sum(len(re.findall(r"\bpending\b", t.lower())) for t in text), "| '??':", sum(t.count("??") for t in text))
start = next(i for i, t in enumerate(text) if i and "Introduction" in t[:200])
end = next(i for i, t in enumerate(text) if "Statements and declarations" in t)
oa = next(i for i, t in enumerate(text) if t.strip().startswith("Online appendix"))
body = "\n".join(text[start:end + 1]).split("Statements and declarations")[0]
print(f"body: pages {start+1}-{end+1}, {len(re.findall(r'[A-Za-z][^ ]*', body))} words in the PDF, tables and headings included; online appendix from page {oa+1}")
P
