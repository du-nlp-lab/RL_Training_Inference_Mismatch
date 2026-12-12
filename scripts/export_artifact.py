"""Build the site (no live reload) into a scratch folder and turn it into a Claude-artifact page.

Artifact rules: the page is content only (no doctype/html/head/body), the site's own CSS/JS must be inline,
images may be separate files published next to the page, download links are inert.
Usage (from the repo folder): python scripts/export_artifact.py . artifact-export
"""
import base64
import json
import re
import shutil
import sys
from pathlib import Path

repo, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
sys.path.insert(0, str(repo / "website"))
import build as site  # noqa: E402

build_dir = out.parent / (out.name + "-build")
cfg = site.load_config()
cfg["output_dir"] = str(build_dir)
cfg["links"]["notebook_download"] = False          # <a download> does nothing inside an artifact
site.build(cfg, quiet=True, dev=False)

html = (build_dir / "index.html").read_text(encoding="utf-8")
static = build_dir / "static"

# KaTeX CSS with its fonts inlined (woff2 only)
kcss = (static / "vendor/katex/katex.min.css").read_text(encoding="utf-8")
def font_src(m):
    name = m.group(1)
    data = base64.b64encode((static / "vendor/katex/fonts" / f"{name}.woff2").read_bytes()).decode()
    return f'src:url(data:font/woff2;base64,{data}) format("woff2")'
kcss = re.sub(r'src:url\(fonts/([\w-]+)\.woff2\) format\("woff2"\)(?:,url\(fonts/[\w.-]+\) format\("[\w]+"\))*', font_src, kcss)
assert "url(fonts/" not in kcss, "a KaTeX font was not inlined"

def inline_css(path):
    return "<style>\n" + path.read_text(encoding="utf-8") + "\n</style>"

def inline_js(path):
    return "<script>\n" + path.read_text(encoding="utf-8").replace("</script", "<\\/script") + "\n</script>"

html = html.replace('<link rel="stylesheet" href="static/vendor/katex/katex.min.css">', "<style>\n" + kcss + "\n</style>")

# site fonts (IBM Plex Sans, IBM Plex Mono) with their files inlined
fcss = (static / "vendor/fonts/fonts.css").read_text(encoding="utf-8")
def site_font(m):
    data = base64.b64encode((static / "vendor/fonts" / m.group(1)).read_bytes()).decode()
    return f"url(data:font/woff2;base64,{data})"
fcss = re.sub(r"url\(([\w/.-]+\.woff2)\)", site_font, fcss)
html = html.replace('<link rel="stylesheet" href="static/vendor/fonts/fonts.css">', "<style>\n" + fcss + "\n</style>")
html = re.sub(r'<link rel="preload" href="static/vendor/fonts/[^"]+"[^>]*>\n?', "", html)
# interactive charts: Plotly first (so charts.js finds it), then the renderer
html = re.sub(r'<script data-plotly-src="[^"]*" src="static/js/charts\.js[^"]*" defer></script>',
              lambda m: inline_js(static / "vendor/plotly/plotly-basic.min.js") + "\n" + inline_js(static / "js/charts.js"), html)
html = re.sub(r'<link rel="stylesheet" href="static/css/pygments\.css[^"]*">', lambda m: inline_css(static / "css/pygments.css"), html)
html = re.sub(r'<link rel="stylesheet" href="static/css/site\.css[^"]*">', lambda m: inline_css(static / "css/site.css"), html)
html = re.sub(r'<script src="static/js/equations\.js[^"]*" defer></script>', lambda m: inline_js(static / "js/equations.js"), html)
html = html.replace('<script defer src="static/vendor/katex/katex.min.js"></script>', inline_js(static / "vendor/katex/katex.min.js"))
html = html.replace('<script defer src="static/vendor/katex/auto-render.min.js"></script>', inline_js(static / "vendor/katex/auto-render.min.js"))
html = re.sub(r'<script src="static/js/site\.js[^"]*" defer></script>', lambda m: inline_js(static / "js/site.js"), html)
assert "static/" not in html, [m.start() for m in re.finditer("static/", html)][:3]

# page content only: drop doctype / html / head / body wrappers (keep what was inside, head first)
html = re.sub(r"<!doctype html>\s*", "", html, flags=re.I)
html = re.sub(r"</?html[^>]*>|</?head>|</?body>", "", html)

if out.exists():
    shutil.rmtree(out)
(out / "assets").mkdir(parents=True)
(out / "index.html").write_text(html, encoding="utf-8")
shutil.copytree(build_dir / "assets", out / "assets", dirs_exist_ok=True)
files = sorted(p.relative_to(out).as_posix() for p in (out / "assets").rglob("*") if p.is_file())
(out / "files.json").write_text(json.dumps(files, indent=1))
print(f"page {len(html) / 1e6:.2f} MB, {len(files)} asset files, largest asset "
      f"{max((out / f).stat().st_size for f in files) / 1e6:.2f} MB")
