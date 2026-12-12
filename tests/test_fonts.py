"""The vendored fonts: every file fonts.css names exists, and the site uses IBM Plex."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FONTS = ROOT / "website" / "static" / "vendor" / "fonts"


def test_every_font_url_exists():
    css = (FONTS / "fonts.css").read_text(encoding="utf-8")
    urls = re.findall(r"url\(([^)]+)\)", css)
    assert urls, "fonts.css names no font files"
    missing = [u for u in urls if not (FONTS / u.strip("'\"")).exists()]
    assert not missing, missing


def test_fonts_are_ibm_plex():
    css = (FONTS / "fonts.css").read_text(encoding="utf-8")
    families = set(re.findall(r"font-family:\s*'([^']+)'", css))
    assert families == {"IBM Plex Sans Variable", "IBM Plex Mono"}, families
    for d in ("ibm-plex-sans", "ibm-plex-mono"):
        assert (FONTS / d / "LICENSE").exists(), d


def test_template_preloads_an_existing_font():
    tpl = (ROOT / "website" / "templates" / "page.html.j2").read_text(encoding="utf-8")
    hrefs = re.findall(r'rel="preload"[^>]*href="static/(vendor/fonts/[^"]+)"', tpl) + \
        re.findall(r'href="static/(vendor/fonts/[^"]+\.woff2)"[^>]*rel="preload"', tpl)
    assert hrefs, "no font preload in the template"
    for h in hrefs:
        assert (ROOT / "website" / "static" / h).exists(), h
