"""Build the existing GitHub Pages scholarly catalog without modifying any PDF.

Usage: python3 build_scholar_site.py [--check]
Titles and category order come from the approved category READMEs. Source
abstracts and inherited date metadata come from scholarly_metadata.json.
The PDF hashes prevent accidental reuse of metadata for a changed PDF.
"""
import argparse
import hashlib
import html
import json
import re
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent
BASE = "https://whouxe82.github.io/Essays/"
AUTHOR = "William C. Houze"
ESC = html.escape
PAPER_STYLE = """body{font-family:Georgia,serif;max-width:760px;margin:2.5rem auto;padding:0 1.25rem;line-height:1.6;color:#1a1a1a}a{color:#0b57d0}.meta{color:#444;font-size:.95rem;margin-bottom:1.5rem}.btn{display:inline-block;padding:.55rem 1rem;border:1px solid #0b57d0;border-radius:4px;text-decoration:none;font-family:system-ui,sans-serif}h1{line-height:1.25;overflow-wrap:anywhere}sub,sup{line-height:0}"""
INDEX_STYLE = """body{font-family:Georgia,serif;max-width:900px;margin:2.5rem auto;padding:0 1.25rem;line-height:1.55;color:#1a1a1a}a{color:#0b57d0;text-decoration:none}a:hover{text-decoration:underline}h2{margin-top:2rem;border-bottom:1px solid #ddd;padding-bottom:.25rem}li{margin:.35rem 0}"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify generated files without writing")
    args = parser.parse_args()
    metadata = json.loads((ROOT / "scholarly_metadata.json").read_text(encoding="utf-8"))
    if metadata["schema_version"] != 1:
        raise ValueError("Unsupported metadata schema")
    papers = metadata["papers"]
    expected = {p.relative_to(ROOT).as_posix() for p in ROOT.glob("*/*.pdf")}
    if set(papers) != expected:
        raise ValueError("Metadata must cover every archived PDF exactly once")

    generated = {}
    sections = []
    seen = set()
    for readme in sorted(ROOT.glob("*/README.md")):
        folder = readme.parent
        if not list(folder.glob("*.pdf")):
            continue
        source = readme.read_text(encoding="utf-8")
        heading = re.search(r"^# (.+)$", source, re.M).group(1)
        entries = re.findall(r"^- \[(.+)\]\((essay-\d+\.pdf)\)$", source, re.M)
        rows = []
        for title, pdf in entries:
            rel = (folder / pdf).relative_to(ROOT).as_posix()
            if rel in seen or rel not in papers:
                raise ValueError(f"Duplicate or unknown README entry: {rel}")
            seen.add(rel)
            m = papers[rel]
            if hashlib.sha256((ROOT / rel).read_bytes()).hexdigest() != m["pdf_sha256"]:
                raise ValueError(f"PDF changed; re-audit the metadata: {rel}")
            landing = rel[:-4] + ".html"
            canonical = BASE + quote(landing)
            pdf_url = BASE + quote(rel)
            date = ESC(m["date"])
            if not re.fullmatch(r"\d{4}/\d{2}/\d{2}", m["date"]):
                raise ValueError(f"Unexpected date format for {rel}")
            t = ESC(title)
            abstract = "\n".join(f"    <p>{p}</p>" for p in m["abstract_html"])
            if abstract:
                body = f'  <section aria-labelledby="abstract-heading">\n    <h2 id="abstract-heading">Abstract</h2>\n{abstract}\n  </section>'
            else:
                body = "  <p>No separately labeled abstract was identified in the archived PDF. The full text is available above.</p>"
            generated[landing] = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{t}</title>
  <meta name="citation_title" content="{t}">
  <meta name="citation_author" content="Houze, William C.">
  <meta name="citation_publication_date" content="{date}">
  <meta name="citation_pdf_url" content="{pdf_url}">
  <meta name="citation_language" content="en">
  <link rel="canonical" href="{canonical}">
  <style>{PAPER_STYLE}</style>
</head>
<body>
  <nav><a href="../index.html">&larr; All Essays</a></nav>
  <main>
  <h1>{t}</h1>
  <p class="meta"><strong>Author:</strong> {AUTHOR}, Ph.D. &middot; <strong>Date:</strong> {date}</p>
  <p><a class="btn" href="{ESC(pdf)}">Download original PDF</a></p>
{body}
  </main>
</body>
</html>
"""
            rows.append(f'    <li><a href="{ESC(landing)}">{t}</a> ({date}) &mdash; <a href="{ESC(rel)}">PDF</a></li>')
        sections.append(f" <section>\n  <h2>{ESC(heading)} ({len(rows)})</h2>\n  <ul>\n" + "\n".join(rows) + "\n  </ul>\n </section>")
    if seen != expected:
        raise ValueError("Category READMEs must list every PDF exactly once")

    generated["index.html"] = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Essays &mdash; William C. Houze</title>
  <meta name="description" content="Open access scholarly catalog of essays by William C. Houze, Ph.D., organized by subject, with abstracts and original PDFs.">
  <link rel="canonical" href="{BASE}">
  <style>{INDEX_STYLE}</style>
</head>
<body>
<main>
<h1>Essays</h1>
<p><strong>Author:</strong> {AUTHOR}, Ph.D. &middot; <strong>Cataloged PDFs:</strong> {len(seen)}</p>
<p>Essays created under the author's Maestro Model, where the human author directs research, LLM systems, and Google Search. Licensed under CC BY-NC-ND 4.0.</p>
<p>Select a title for the individual essay page or PDF for the original document. <a href="https://github.com/whouxe82/Essays">View repository</a>.</p>
""" + "\n".join(sections) + "\n</main>\n</body>\n</html>\n"
    day = ESC(metadata["last_modified"])
    sitemap_urls = [BASE] + [BASE + quote(p[:-4]+".html") for p in sorted(seen)]
    generated["sitemap.xml"] = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(
        f"  <url><loc>{ESC(url)}</loc><lastmod>{day}</lastmod></url>\n" for url in sitemap_urls
    ) + "</urlset>\n"
    mismatches = []
    for rel, content in generated.items():
        path = ROOT / rel
        if args.check:
            if not path.exists() or path.read_text(encoding="utf-8") != content:
                mismatches.append(rel)
        else:
            path.write_text(content, encoding="utf-8")
    if mismatches:
        raise SystemExit("Out-of-date generated files:\n" + "\n".join(mismatches))
    print(f"{'Verified' if args.check else 'Built'} {len(seen)} essay pages, catalog and sitemap.")


if __name__ == "__main__":
    main()
