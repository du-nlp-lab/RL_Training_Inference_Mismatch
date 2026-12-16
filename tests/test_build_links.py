"""The hero's notebook button opens the notebook on GitHub (professor's feedback, 2026-12-16)."""
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
URL = "https://github.com/du-nlp-lab/RL_Training_Inference_Mismatch/blob/main/training_inference_mismatch.ipynb"


def test_notebook_button_opens_github(tmp_path):
    import sys
    sys.path.insert(0, str(ROOT / "website"))
    import build
    cfg = build.load_config()
    cfg["output_dir"] = str(tmp_path / "site")
    out, _ = build.build(cfg, quiet=True)
    soup = BeautifulSoup((out / "index.html").read_text(encoding="utf-8"), "html.parser")
    btn = next(a for a in soup.select(".hero-links a") if "notebook" in a.get_text().lower())
    assert btn["href"] == URL and not btn.has_attr("download")
    # each hero button carries its own logo and colour (user's request, 2026-12-16)
    kinds = {a.get_text(" ", strip=True): a for a in soup.select(".hero-links a")}
    for label, cls in (("Open in Colab", "btn-colab"), ("Download the notebook", "btn-download"),
                       ("GitHub repository", "btn-github")):
        a = kinds[label]
        assert cls in a["class"] and a.select_one("svg.btn-logo[aria-hidden='true']") is not None, label
    # the title logo: colourful, no dark background (user's request, 2026-12-16)
    logo = soup.select_one(".brand svg.logo")
    assert logo.select_one(".logo-bg") is None and len(logo.select("linearGradient")) == 2
    icon = soup.select_one("link[rel=icon]")["href"]
    assert "%3Crect" not in icon and "linearGradient" in icon
