from pathlib import Path
from html import escape
from urllib.parse import quote
import re
from pypdf import PdfReader

BASE_URL = "https://whouxe82.github.io/Essays/"
AUTHOR_META = "Houze, William C."
AUTHOR_DISPLAY = "William C. Houze"
DEFAULT_YEAR = "2026"

MOJIBAKE_MAP = {
    "\u00e2\u20ac\u0153": "\u201c",
    "\u00e2\u20ac\u009d": "\u201d",
    "\u00e2\u20ac\u02dc": "\u2018",
    "\u00e2\u20ac\u2122": "\u2019",
    "\u00e2\u20ac\u201d": "\u2014",
    "\u00e2\u20ac\u201c": "\u2013",
    "\u00e2\u20ac\u00a6": "\u2026",
    "\u00c3\u00b6": "\u00f6",
    "\u00c3\u00a9": "\u00e9",
}


def clean_text(value: str) -> str:
    text = (value or "").strip()
    for bad, good in MOJIBAKE_MAP.items():
        text = text.replace(bad, good)
    return re.sub(r"\s+", " ", text).strip()


def is_bad_title(title: str) -> bool:
    low = title.lower().strip()
    return (
        not low
        or re.fullmatch(r"page\s+\d+", low) is not None
        or low in {"untitled", "document", "microsoft word"}
    )


def parse_pdf_date(raw_date: str) -> str:
    m = re.search(r"(?:D:)?(\d{4})(\d{2})?(\d{2})?", raw_date or "")
    if not m:
        return DEFAULT_YEAR
    year, month, day = m.group(1), m.group(2), m.group(3)
    if year and month and day and "01" <= month <= "12" and "01" <= day <= "31":
        return f"{year}/{month}/{day}"
    if year and month and "01" <= month <= "12":
        return f"{year}/{month}"
    return year


def extract_details(pdf_path: Path) -> tuple[str, str, str]:
    title = ""
    pub_date = DEFAULT_YEAR
    summary = ""
    try:
        reader = PdfReader(str(pdf_path))
        meta = reader.metadata or {}
        meta_title = clean_text(str(meta.get("/Title", "") or ""))
        if not is_bad_title(meta_title):
            title = meta_title

        raw_date = str(meta.get("/CreationDate", "") or meta.get("/ModDate", "") or "")
        pub_date = parse_pdf_date(raw_date)

        if reader.pages:
            page_text = reader.pages[0].extract_text() or ""
            lines = [clean_text(ln) for ln in page_text.splitlines() if clean_text(ln)]
            if not title:
                for ln in lines[:8]:
                    if not is_bad_title(ln) and len(ln) >= 6:
                        title = ln
                        break
            body = clean_text(" ".join(lines))
            if title and body.startswith(title):
                body = body[len(title):].strip(" :-.,;")
            summary = body[:700].rsplit(" ", 1)[0] + "..." if len(body) > 700 else body
    except Exception:
        pass

    if is_bad_title(title):
        title = clean_text(pdf_path.stem.replace("-", " ").replace("_", " "))
    if not summary:
        summary = f"Essay by {AUTHOR_DISPLAY} created under the Maestro Model."
    return title, pub_date, summary


def main() -> None:
    root = Path(".").resolve()
    (root / ".nojekyll").write_text("", encoding="utf-8")

    sections: dict[str, list[dict[str, str]]] = {}
    pdf_files = sorted(
        p for p in root.rglob("*.pdf")
        if not any(part.startswith(".") for part in p.relative_to(root).parts)
    )

    for pdf_path in pdf_files:
        rel_pdf = pdf_path.relative_to(root)
        folder_key = rel_pdf.parts[0] if len(rel_pdf.parts) > 1 else "Essays"
        rel_html = rel_pdf.with_suffix(".html")

        title, pub_date, summary = extract_details(pdf_path)
        pdf_url = BASE_URL + quote(rel_pdf.as_posix(), safe="/")
        html_url = BASE_URL + quote(rel_html.as_posix(), safe="/")
        pdf_href = quote(pdf_path.name)

        page_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{escape(title)}</title>
  <meta name="citation_title" content="{escape(title)}">
  <meta name="citation_author" content="{escape(AUTHOR_META)}">
  <meta name="citation_publication_date" content="{escape(pub_date)}">
  <meta name="citation_pdf_url" content="{escape(pdf_url)}">
  <meta name="citation_language" content="en">
  <link rel="canonical" href="{escape(html_url)}">
  <style>
    body {{ font-family: Georgia, serif; max-width: 760px; margin: 2.5rem auto; padding: 0 1.25rem; line-height: 1.6; color: #1a1a1a; }}
    a {{ color: #0b57d0; }}
    .meta {{ color: #444; font-size: 0.95rem; margin-bottom: 1.5rem; }}
    .btn {{ display: inline-block; padding: 0.55rem 1rem; border: 1px solid #0b57d0; border-radius: 4px; text-decoration: none; font-family: system-ui, sans-serif; font-size: 0.95rem; }}
  </style>
</head>
<body>
  <p><a href="../index.html">&larr; All Essays</a></p>
  <h1>{escape(title)}</h1>
  <p class="meta"><strong>Author:</strong> {escape(AUTHOR_DISPLAY)} &middot; <strong>Date:</strong> {escape(pub_date)}</p>
  <h2>Excerpt</h2>
  <p>{escape(summary)}</p>
  <p><a class="btn" href="{escape(pdf_href)}">Download PDF</a></p>
</body>
</html>
"""
        (root / rel_html).write_text(page_html, encoding="utf-8", newline="\n")

        sections.setdefault(folder_key, []).append({
            "title": title,
            "date": pub_date,
            "html_href": quote(rel_html.as_posix(), safe="/"),
            "pdf_href": quote(rel_pdf.as_posix(), safe="/"),
        })

    section_blocks = []
    total_count = 0
    for folder_key in sorted(sections.keys()):
        heading = folder_key.replace("-", " ")
        items = sorted(sections[folder_key], key=lambda item: item["title"].lower())
        total_count += len(items)
        li_rows = "\n".join(
            f'      <li><a href="{escape(it["html_href"])}">{escape(it["title"])}</a> '
            f'({escape(it["date"])}) &mdash; <a href="{escape(it["pdf_href"])}">PDF</a></li>'
            for it in items
        )
        section_blocks.append(
            f"  <section>\n    <h2>{escape(heading)} ({len(items)})</h2>\n    <ul>\n{li_rows}\n    </ul>\n  </section>"
        )

    index_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Essays &mdash; {escape(AUTHOR_DISPLAY)}</title>
  <style>
    body {{ font-family: Georgia, serif; max-width: 900px; margin: 2.5rem auto; padding: 0 1.25rem; line-height: 1.55; color: #1a1a1a; }}
    a {{ color: #0b57d0; text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
    h2 {{ margin-top: 2rem; border-bottom: 1px solid #ddd; padding-bottom: 0.25rem; }}
    li {{ margin: 0.35rem 0; }}
  </style>
</head>
<body>
  <h1>Essays</h1>
  <p><strong>Author:</strong> {escape(AUTHOR_DISPLAY)} &middot; <strong>Cataloged PDFs:</strong> {total_count}</p>
  <p>Essays created under the author's Maestro Model, where the human author directs research, LLM systems, and Google Search. Licensed under CC BY-NC-ND 4.0.</p>
{chr(10).join(section_blocks)}
</body>
</html>
"""
    (root / "index.html").write_text(index_html, encoding="utf-8", newline="\n")
    print(f"Generated .nojekyll, index.html, and {total_count} essay HTML pages.")


if __name__ == "__main__":
    main()