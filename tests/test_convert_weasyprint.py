# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.convert_weasyprint."""

import shlex

import pytest

from stepup.core.path import Path
from stepup.report.convert_weasyprint import main, search_html_deps


@pytest.mark.parametrize(
    ("option", "extra"),
    [
        ([], ["--pdf-variant", "pdf/a-3b"]),
        (["--weasyprint-args="], []),
        (["--weasyprint-args=-u x"], ["-u", "x"]),
    ],
)
def test_main_weasyprint_args(monkeypatch, path_tmp: Path, option: list[str], extra: list[str]):
    """An omitted option falls back to the variable, while an empty one adds nothing."""
    commands = []
    monkeypatch.setattr(
        "stepup.report.convert_weasyprint.run_subprocess",
        lambda command: commands.append(shlex.split(command)),
    )
    monkeypatch.setenv("STEPUP_REPORT_WEASYPRINT", "weasyprint")
    monkeypatch.setenv("STEPUP_REPORT_WEASYPRINT_ARGS", "--pdf-variant pdf/a-3b")
    path_html = path_tmp / "doc.html"
    path_html.write_text("<html><body></body></html>", encoding="utf-8")
    main([path_html, *option])
    (argv,) = commands
    assert argv == ["weasyprint", *extra, path_html, path_tmp / "doc.pdf"]


def test_search_html_deps_html5(path_tmp: Path):
    """HTML5 that is not well-formed XML is scanned, e.g. void elements and entities."""
    path_html = path_tmp / "doc.html"
    path_html.write_text(
        "<!DOCTYPE html>\n"
        '<html><head><meta charset="utf-8"><title>A &amp; B&nbsp;&copy;</title>\n'
        '<LINK REL="Stylesheet" HREF="style.css">\n'
        "</head><body><p>a<br>b & c<img src=figure.png alt=x></p></body></html>\n",
        encoding="utf-8",
    )
    assert search_html_deps(path_html) == [path_tmp / "style.css", path_tmp / "figure.png"]


def test_search_html_deps_loaded_only(path_tmp: Path):
    """Only the files that WeasyPrint loads are collected."""
    path_html = path_tmp / "doc.html"
    path_html.write_text(
        "<!DOCTYPE html>\n<html><head>\n"
        '<link rel="canonical" href="canonical.html">\n'
        '<link rel="icon" href="icon.png">\n'
        '<link rel="alternate stylesheet" href="alternate.css">\n'
        '<link rel="preload stylesheet" href="sub/main.css">\n'
        '<link rel="attachment" href="data.csv">\n'
        "</head><body>\n"
        '<a href="other.html">other</a>\n'
        '<a rel="attachment" href="table.xlsx">table</a>\n'
        '<img src="data:image/png;base64,AAAA">\n'
        '<img src="https://example.com/remote.png">\n'
        '<img alt="no source">\n'
        '<embed src="embedded.svg">\n'
        '<object data="object.svg"></object>\n'
        "</body></html>\n",
        encoding="utf-8",
    )
    assert search_html_deps(path_html) == [
        path_tmp / "sub/main.css",
        path_tmp / "data.csv",
        path_tmp / "table.xlsx",
        path_tmp / "embedded.svg",
        path_tmp / "object.svg",
    ]


def test_search_html_deps_no_recursion(path_tmp: Path):
    """A linked HTML file is not scanned, because WeasyPrint does not load it."""
    path_html = path_tmp / "doc.html"
    path_html.write_text(
        '<html><head><link rel="next" href="next.html"></head><body></body></html>',
        encoding="utf-8",
    )
    (path_tmp / "next.html").write_text('<img src="hidden.png">', encoding="utf-8")
    assert search_html_deps(path_html) == []


def test_search_html_deps_url_syntax(path_tmp: Path):
    """Percent-encoding, query, fragment, schemes and root links are interpreted as URLs."""
    path_html = path_tmp / "doc.html"
    path_html.write_text(
        '<html><head><link rel="stylesheet" href="s.css?v=1"></head><body>'
        '<img src="my%20fig.png"><img src="img.png#frag"><img src="data:,">'
        '<img src="//fonts.example.com/x"><img src="/assets/x"><img src="tel:+123">'
        "</body></html>\n",
        encoding="utf-8",
    )
    assert search_html_deps(path_html) == [
        path_tmp / "s.css",
        path_tmp / "my fig.png",
        path_tmp / "img.png",
    ]
