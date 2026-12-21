"""Build the existing GitHub Pages scholarly catalog without modifying any source manuscript.

Usage: python3 build_scholar_site.py [--check]
Titles and category order come from the approved category READMEs. Source
abstracts and inherited date metadata come from scholarly_metadata.json.
The source hashes prevent accidental reuse of metadata for a changed file.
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
    expected = {p.relative_to(ROOT).as_posix() for ext in ("pdf", "docx") for p in ROOT.glob(f"*/*.{ext}")}
    alternates = {m["alternate_path"] for m in papers.values() if "alternate_path" in m}
    if set(papers) & alternates or set(papers) | alternates != expected:
        raise ValueError("Metadata must cover every source file exactly once")

    generated = {}
    sections = []
    seen = set()
    for readme in sorted(ROOT.glob("*/README.md")):
        folder = readme.parent
        if not any(folder.glob("*.pdf")) and not any(folder.glob("*.docx")):
            continue
        source = readme.read_text(encoding="utf-8")
        heading = re.search(r"^# (.+)$", source, re.M).group(1)
        entries = re.findall(r"^- \[(.*?)\]\(([^()\n]+\.(?:pdf|docx))\)(?: · \[Word\]\(([^()\n]+\.docx)\))?$", source, re.M)
        rows = []
        for title, primary, alternative in entries:
            rel = (folder / primary).relative_to(ROOT).as_posix()
            if rel in seen or rel not in papers:
                raise ValueError(f"Duplicate or unknown README entry: {rel}")
            seen.add(rel)
            m = papers[rel]
            fmt = Path(rel).suffix[1:]
            if hashlib.sha256((ROOT / rel).read_bytes()).hexdigest() != m[f"{fmt}_sha256"]:
                raise ValueError(f"Source changed; re-audit the metadata: {rel}")
            alt_rel = (folder / alternative).relative_to(ROOT).as_posix() if alternative else None
            if alt_rel != m.get("alternate_path"):
                raise ValueError(f"Alternate file mismatch: {rel}")
            if alt_rel and hashlib.sha256((ROOT / alt_rel).read_bytes()).hexdigest() != m["alternate_sha256"]:
                raise ValueError(f"Alternate file changed: {alt_rel}")
            landing = Path(rel).with_suffix(".html").as_posix()
            canonical = BASE + quote(landing)
            citation_pdf = f'  <meta name="citation_pdf_url" content="{BASE + quote(rel)}">\n' if fmt == "pdf" else ""
            label = "PDF" if fmt == "pdf" else "Word (DOCX)"
            downloads = f'<a class="btn" href="{ESC(primary)}">Download original {label}</a>'
            row_links = f'<a href="{ESC(rel)}">{label}</a>'
            if alternative:
                downloads += f' <a class="btn" href="{ESC(alternative)}">Download original Word (DOCX)</a>'
                row_links += f' · <a href="{ESC(alt_rel)}">Word (DOCX)</a>'
            date_label = "Archive date" if m.get("date_kind") == "archive" else "Date"
            version_label = f' &middot; <strong>Version:</strong> {ESC(m["version"])}' if "version" in m else ""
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
{citation_pdf}  <meta name="citation_language" content="en">
  <link rel="canonical" href="{canonical}">
  <style>{PAPER_STYLE}</style>
</head>
<body>
  <nav><a href="../index.html">&larr; All Essays</a></nav>
  <main>
  <h1>{t}</h1>
  <p class="meta"><strong>Author:</strong> {AUTHOR}, Ph.D. &middot; <strong>{date_label}:</strong> {date}{version_label}</p>
  <p>{downloads}</p>
{body}
  </main>
</body>
</html>
"""
            rows.append(f'    <li><a href="{ESC(landing)}">{t}</a> ({date}) &mdash; {row_links}</li>')
        sections.append(f" <section>\n  <h2>{ESC(heading)} ({len(rows)})</h2>\n  <ul>\n" + "\n".join(rows) + "\n  </ul>\n </section>")
    if seen != set(papers):
        raise ValueError("Category READMEs must list every essay exactly once")

    generated["index.html"] = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Essays &mdash; William C. Houze</title>
  <meta name="description" content="Open access scholarly catalog of essays by William C. Houze, Ph.D., organized by subject, with abstracts and original manuscripts.">
  <link rel="canonical" href="{BASE}">
  <style>{INDEX_STYLE}</style>
</head>
<body>
<main>
<h1>Essays</h1>
<p><strong>Author:</strong> {AUTHOR}, Ph.D. &middot; <strong>Cataloged essays:</strong> {len(seen)}</p>
<p>Essays created under the author's Maestro Model, where the human author directs research, LLM systems, and Google Search. Licensed under CC BY-NC-ND 4.0.</p>
<p>Select a title for the individual essay page or PDF/Word for the original document. <a href="https://github.com/whouxe82/Essays">View repository</a>.</p>
""" + "\n".join(sections) + "\n</main>\n</body>\n</html>\n"
    day = ESC(metadata["last_modified"])
    sitemap_urls = [BASE] + [BASE + quote(Path(p).with_suffix(".html").as_posix()) for p in sorted(seen)]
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
