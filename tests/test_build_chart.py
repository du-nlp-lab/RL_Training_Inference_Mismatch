"""Tests for website/build.py: plot bundles become interactive charts with the PNG as fallback."""
import base64
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "website"))
import build  # noqa: E402

# a 1x1 PNG
PNG = base64.b64encode(bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082")).decode()


@pytest.fixture
def page(tmp_path):
    (tmp_path / "assets" / "outputs").mkdir(parents=True)
    cfg = build.load_config()
    return build.Page(cfg=cfg, out=tmp_path)


def test_bundle_becomes_chart(page):
    spec = {"size": [8, 4], "axes": [{"title": "a </script> b", "lines": []}]}
    html = page.output({"output_type": "display_data",
                        "data": {"image/png": PNG, "application/vnd.tim.plot+json": spec}}, 3, "Plot")
    assert 'class="output output-image output-chart"' in html
    assert '<img src="assets/outputs/' in html                     # the PNG stays as the fallback
    m = re.search(r'<script type="application/json" class="chart-spec">(.*?)</script>', html, re.S)
    assert m and "</script" not in m.group(1)                      # cannot end the script tag early
    assert json.loads(m.group(1)) == spec
    assert page.n_charts == 1


def test_png_only_unchanged(page):
    html = page.output({"output_type": "display_data", "data": {"image/png": PNG}}, 3, "Plot")
    assert "chart-spec" not in html and "output-chart" not in html
    assert page.n_charts == 0


def test_heading_numbers():
    from bs4 import BeautifulSoup
    soup = BeautifulSoup("<h1>Part III — The fixes</h1><h2>0.10 The tools</h2><h2>6. Importance Sampling (IS)</h2>"
                         "<h2>A. Staleness</h2><h3>5.1 Training</h3><h2>References</h2><h3>Code</h3>", "html.parser")
    for h in soup.find_all(["h1", "h2", "h3"]):
        build.number_heading(h, soup)
    nums = [(h.find("span", class_="h-num") or soup.new_tag("x")).get_text() for h in soup.find_all(["h1", "h2", "h3"])]
    assert nums == ["Part III", "0.10", "6", "A", "5.1", "", ""]
    h1 = soup.find("h1")
    assert h1.find("span", class_="h-text").get_text() == "The fixes"
    assert soup.find_all("h2")[1].get_text(" ", strip=True) == "6 Importance Sampling (IS)"


def test_reading_time_ignores_chart_data():
    from bs4 import BeautifulSoup
    soup = BeautifulSoup('<p>one two three</p><pre>code words here</pre>'
                         '<figure class="output-chart"><script type="application/json">{"a": "lots of words"}</script></figure>',
                         "html.parser")
    assert build.prose_word_count(soup) == 3
