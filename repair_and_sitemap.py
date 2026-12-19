from pathlib import Path
from html import escape, unescape
from urllib.parse import quote
from datetime import date
import re
from pypdf import PdfReader

LT, GT = chr(60), chr(62)
BASE_URL = "https://whouxe82.github.io/Essays/"
AUTHOR_META = "Houze, William C."
AUTHOR_DISPLAY = "William C. Houze"
MAX_BYTES = 5 * 1024 * 1024
STOPS = {
    "a", "an", "the", "of", "in", "on", "to", "for", "and", "or",
    "by", "with", "from", "at", "as", "into", "toward", "across", "via",
}
BOUNDARY = re.compile(
    r"^(?:by\s+|author\s*:|william\b|abstract\b|keywords?\s*:|introduction\b|"
    r"date\s*:|version\b|draft\b|copyright\b|\d{4}[-/]\d{2})",
    re.I,
)

def tag(name, body="", attrs=""):
    sp = f" {attrs}" if attrs else ""
    return f"{LT}{name}{sp}{GT}{body}{LT}/{name}{GT}"

def void_tag(name, attrs):
    return f"{LT}{name} {attrs}{GT}"

def norm(s):
    return re.sub(r"\s+", " ", (s or "").replace("\u00a0", " ")).strip()

def is_open(t):
    if not t:
        return True
    if t.endswith((":", ";", ",", "-", "\u2013", "\u2014", "(", "[")):
        return True
    if t.count("(") > t.count(")"):
        return True
    return t.split()[-1].lower().strip("\"'") in STOPS

def full_title(pdf_path, cur):
    try:
        r = PdfReader(str(pdf_path))
        mt = norm(str((r.metadata or {}).get("/Title", "") or ""))
        if mt and len(mt) > len(cur) and not is_open(mt):
            if not cur or mt.lower().startswith(cur.lower()[:12]):
                return mt
        if not r.pages:
            return cur
        lines = []
        buf, sizes = [], []
        def flush():
            txt = norm("".join(buf))
            if txt:
                lines.append((txt, max(sizes) if sizes else 0.0))
            buf.clear()
            sizes.clear()
        def visit(text, _cm, _tm, _fd, fsize):
            if not text:
                return
            for part in text.splitlines(keepends=True):
                nl = part.endswith(("\n", "\r"))
                clean = part.rstrip("\r\n")
                if clean:
                    buf.append(clean)
                    sizes.append(float(fsize or 0.0))
                if nl:
                    flush()
        r.pages[0].extract_text(visitor_text=visit)
        flush()
        top = [(t, s) for t, s in lines[:10] if not re.fullmatch(r"page\s+\d+", t, re.I)]
        if not top:
            return cur
        if BOUNDARY.match(top[0][0]) and len(top) > 1:
            top = top[1:]
        chosen, sz0 = [top[0][0]], top[0][1]
        for t, s in top[1:5]:
            if BOUNDARY.match(t):
                break
            same_sz = sz0 > 0 and s > 0 and abs(s - sz0) <= 1.2
            if same_sz or is_open(chosen[-1]):
                cand = norm(" ".join(chosen + [t]))
                if len(cand) <= 240:
                    chosen.append(t)
                    continue
            break
        rebuilt = norm(" ".join(chosen)).rstrip(" ,;")
        if len(rebuilt) > len(cur) and (
            not cur or rebuilt.lower().startswith(cur.lower()[:min(18, len(cur))]) or is_open(cur)
        ):
            return rebuilt
    except Exception:
        pass
    return cur

def main():
    root = Path(".").resolve()
    pdfs = sorted(
        p for p in root.rglob("*.pdf")
        if not any(part.startswith(".") for part in p.relative_to(root).parts)
    )
    fixed, big, suspect = [], [], []
    sections = {}
    urls = [BASE_URL]

    for pdf in pdfs:
        rel_pdf = pdf.relative_to(root)
        sz = pdf.stat().st_size
        if sz > MAX_BYTES:
            big.append((rel_pdf.as_posix(), sz / (1024 * 1024)))
        rel_html = rel_pdf.with_suffix(".html")
        hp = root / rel_html
        raw = hp.read_text(encoding="utf-8", errors="replace") if hp.exists() else ""
        cm = re.search(r'name="citation_title"\s+content="([^"]*)"', raw)
        old_t = norm(unescape(cm.group(1))) if cm else ""
        new_t = full_title(pdf, old_t)
        if old_t and new_t != old_t:
            fixed.append((rel_html.as_posix(), old_t, new_t))
        if is_open(new_t):
            suspect.append((rel_html.as_posix(), new_t))
        dm = re.search(r'name="citation_publication_date"\s+content="([^"]*)"', raw)
        pub_d = unescape(dm.group(1).strip()) if dm and dm.group(1).strip() else "2026"
        em = re.search(rf"{LT}h2{GT}Excerpt{LT}/h2{GT}\s*{LT}p{GT}(.*?){LT}/p{GT}", raw, re.S)
        excerpt = norm(unescape(re.sub(rf"{LT}[^{GT}]+{GT}", "", em.group(1)))) if em else f"Essay by {AUTHOR_DISPLAY}."

        pdf_url = BASE_URL + quote(rel_pdf.as_posix(), safe="/")
        html_url = BASE_URL + quote(rel_html.as_posix(), safe="/")
        urls.append(html_url)

        head = "\n  ".join([
            void_tag("meta", 'charset="utf-8"'),
            void_tag("meta", 'name="viewport" content="width=device-width, initial-scale=1"'),
            tag("title", escape(new_t)),
            void_tag("meta", f'name="citation_title" content="{escape(new_t)}"'),
            void_tag("meta", f'name="citation_author" content="{escape(AUTHOR_META)}"'),
            void_tag("meta", f'name="citation_publication_date" content="{escape(pub_d)}"'),
            void_tag("meta", f'name="citation_pdf_url" content="{escape(pdf_url)}"'),
            void_tag("meta", 'name="citation_language" content="en"'),
            void_tag("link", f'rel="canonical" href="{escape(html_url)}"'),
            tag("style", "body{font-family:Georgia,serif;max-width:760px;margin:2.5rem auto;padding:0 1.25rem;line-height:1.6;color:#1a1a1a}a{color:#0b57d0}.meta{color:#444;font-size:.95rem;margin-bottom:1.5rem}.btn{display:inline-block;padding:.55rem 1rem;border:1px solid #0b57d0;border-radius:4px;text-decoration:none;font-family:system-ui,sans-serif}"),
        ])
        body = "\n  ".join([
            tag("p", tag("a", "&larr; All Essays", 'href="../index.html"')),
            tag("h1", escape(new_t)),
            tag("p", f"{tag('strong', 'Author:')} {escape(AUTHOR_DISPLAY)} &middot; {tag('strong', 'Date:')} {escape(pub_d)}", 'class="meta"'),
            tag("h2", "Excerpt"),
            tag("p", escape(excerpt)),
            tag("p", tag("a", "Download PDF", f'class="btn" href="{escape(quote(pdf.name))}"')),
        ])
        doc = f"{LT}!DOCTYPE html{GT}\n{tag('html', chr(10) + tag('head', chr(10) + '  ' + head + chr(10)) + chr(10) + tag('body', chr(10) + '  ' + body + chr(10)) + chr(10), 'lang=\"en\"')}\n"
        hp.write_text(doc, encoding="utf-8", newline="\n")

        fk = rel_pdf.parts[0] if len(rel_pdf.parts) > 1 else "Essays"
        sections.setdefault(fk, []).append((new_t, pub_d, quote(rel_html.as_posix(), safe="/"), quote(rel_pdf.as_posix(), safe="/")))

    sec_html = []
    for fk in sorted(sections):
        rows = sorted(sections[fk], key=lambda x: x[0].lower())
        lis = "\n".join(
            "    " + tag("li", f"{tag('a', escape(t), f'href=\"{escape(hh)}\"')} ({escape(d)}) &mdash; {tag('a', 'PDF', f'href=\"{escape(ph)}\"')}")
            for t, d, hh, ph in rows
        )
        sec_html.append(tag("section", f"\n  {tag('h2', f'{escape(fk.replace(chr(45), chr(32)))} ({len(rows)})')}\n  {tag('ul', chr(10) + lis + chr(10) + '  ')}\n"))

    ihead = "\n  ".join([
        void_tag("meta", 'charset="utf-8"'),
        void_tag("meta", 'name="viewport" content="width=device-width, initial-scale=1"'),
        tag("title", f"Essays &mdash; {escape(AUTHOR_DISPLAY)}"),
        tag("style", "body{font-family:Georgia,serif;max-width:900px;margin:2.5rem auto;padding:0 1.25rem;line-height:1.55;color:#1a1a1a}a{color:#0b57d0;text-decoration:none}a:hover{text-decoration:underline}h2{margin-top:2rem;border-bottom:1px solid #ddd;padding-bottom:.25rem}li{margin:.35rem 0}"),
    ])
    ibody = "\n".join([
        tag("h1", "Essays"),
        tag("p", f"{tag('strong', 'Author:')} {escape(AUTHOR_DISPLAY)} &middot; {tag('strong', 'Cataloged PDFs:')} {len(pdfs)}"),
        tag("p", "Essays created under the author's Maestro Model, where the human author directs research, LLM systems, and Google Search. Licensed under CC BY-NC-ND 4.0."),
        "\n".join(sec_html),
    ])
    idoc = f"{LT}!DOCTYPE html{GT}\n{tag('html', chr(10) + tag('head', chr(10) + '  ' + ihead + chr(10)) + chr(10) + tag('body', chr(10) + ibody + chr(10)) + chr(10), 'lang=\"en\"')}\n"
    (root / "index.html").write_text(idoc, encoding="utf-8", newline="\n")

    today = date.today().isoformat()
    sm_rows = "\n".join(
        "  " + tag("url", tag("loc", escape(u)) + tag("lastmod", today))
        for u in urls
    )
    sm = f'{LT}?xml version="1.0" encoding="UTF-8"?{GT}\n{tag("urlset", chr(10) + sm_rows + chr(10), "xmlns=\"http://www.sitemaps.org/schemas/sitemap/0.9\"")}\n'
    (root / "sitemap.xml").write_text(sm, encoding="utf-8", newline="\n")
    (root / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {BASE_URL}sitemap.xml\n", encoding="utf-8", newline="\n")

    print(f"Checked {len(pdfs)} PDFs | Titles repaired: {len(fixed)} | PDFs > 5 MB: {len(big)}")
    for p, ot, nt in fixed:
        print(f"  FIXED {p}\n    OLD: {ot}\n    NEW: {nt}")
    for p, mb in big:
        print(f"  OVER 5 MB ({mb:.2f} MB): {p}")
    for p, t in suspect:
        print(f"  CHECK TITLE {p}: {t}")

if __name__ == "__main__":
    main()