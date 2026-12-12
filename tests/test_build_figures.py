"""scripts/build_figures.py: the up-to-date check must agree on Windows (CRLF checkouts) and on CI (LF)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_figures  # noqa: E402


def test_digest_ignores_line_endings(tmp_path, monkeypatch):
    lf_pre, crlf_pre = tmp_path / "lf_pre.tex", tmp_path / "crlf_pre.tex"
    lf_pre.write_bytes(b"\\documentclass{standalone}\n\\begin{document}\n")
    crlf_pre.write_bytes(b"\\documentclass{standalone}\r\n\\begin{document}\r\n")
    lf_src, crlf_src = tmp_path / "a.tex", tmp_path / "b.tex"
    lf_src.write_bytes(b"\\input{preamble}\nx\n")
    crlf_src.write_bytes(b"\\input{preamble}\r\nx\r\n")
    monkeypatch.setattr(build_figures, "PREAMBLE", lf_pre)
    lf = build_figures.digest(lf_src)
    monkeypatch.setattr(build_figures, "PREAMBLE", crlf_pre)
    assert build_figures.digest(crlf_src) == lf


def test_digest_still_sees_real_changes(tmp_path, monkeypatch):
    pre = tmp_path / "pre.tex"
    pre.write_bytes(b"p\n")
    monkeypatch.setattr(build_figures, "PREAMBLE", pre)
    a, b = tmp_path / "a.tex", tmp_path / "b.tex"
    a.write_bytes(b"x\n")
    b.write_bytes(b"y\n")
    assert build_figures.digest(a) != build_figures.digest(b)
