"""Compatibility entry point for the scholarly catalog builder.

The approved README titles and audited metadata replace the old title
heuristics. Both entry points now produce identical pages and sitemap.
"""
from build_scholar_site import main

if __name__ == "__main__":
    main()
