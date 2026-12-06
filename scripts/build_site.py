#!/usr/bin/env python3
"""Build a public-only static directory for hosting. No dependencies."""
from html import escape
import os
from pathlib import Path
import shutil
from urllib.parse import urlsplit

root = Path(__file__).resolve().parents[1]
out = root / "dist"
if out.exists():
    shutil.rmtree(out)
out.mkdir()
for name in ("index.html", "about.html", "disclosure.html", "irrigation-consulting.html", "robots.txt"):
    src = root / name
    if src.is_file():
        shutil.copy2(src, out / name)
for verification in root.glob("google*.html"):
    shutil.copy2(verification, out / verification.name)
for folder in ("guides",):
    src = root / folder
    if src.is_dir():
        shutil.copytree(src, out / folder)
assert (out / "index.html").exists(), "Missing home page"
for verification in root.glob("google*.html"):
    assert (out / verification.name).exists(), "Missing Google verification file"
assert (out / "disclosure.html").exists(), "Missing disclosure"
assert (out / "about.html").exists(), "Missing about page"
endpoint = os.environ.get("IRRIGATION_FORM_ENDPOINT", "").strip()
if endpoint:
    url = urlsplit(endpoint)
    if (
        url.scheme != "https"
        or not url.hostname
        or url.username
        or url.password
        or url.fragment
        or any(char.isspace() for char in endpoint)
    ):
        raise SystemExit("IRRIGATION_FORM_ENDPOINT must be a public HTTPS form URL")
    review = (root / "irrigation-review.html").read_text(encoding="utf-8")
    review = review.replace("__IRRIGATION_FORM_ENDPOINT__", escape(endpoint, quote=True))
    review = review.replace(" disabled data-intake-fields", "")
    review = review.replace("<p data-intake-preview>", "<p hidden>")
    (out / "irrigation-review.html").write_text(review, encoding="utf-8")
    homepage = out / "index.html"
    html = homepage.read_text(encoding="utf-8")
    link = '<a href="irrigation-review.html">Irrigation Review</a>'
    homepage.write_text(html.replace("</nav>", link + "</nav>", 1), encoding="utf-8")

import subprocess
import sys
# Confirmed Cloudflare Pages production origin; CI may override SITE_URL.
os.environ.setdefault("SITE_URL", "https://smartgear-scout.pages.dev")
subprocess.run([sys.executable, str(root / "scripts" / "generate_sitemap.py")], check=True)
assert (out / "sitemap.xml").is_file(), "Missing generated sitemap"
print("Public-only site assembled in dist/; internal research and source scripts excluded.")
