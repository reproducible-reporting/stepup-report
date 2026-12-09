# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.convert_markdown."""

import pytest
from conftest import raises_reported_error

from stepup.core.path import Path
from stepup.report.convert_markdown import convert_markdown, main


def test_convert_empty():
    assert "<body>" in convert_markdown("", (), ".")


def test_main_css(path_tmp: Path):
    (path_tmp / "doc.md").write_text("# Title\n", encoding="utf-8")
    (path_tmp / "a.css").write_text("", encoding="utf-8")
    (path_tmp / "b.CSS").write_text("", encoding="utf-8")
    main([path_tmp / "doc.md", "--css", path_tmp / "a.css", path_tmp / "b.CSS"])
    html = (path_tmp / "doc.html").read_text(encoding="utf-8")
    assert '<link rel="stylesheet" href="a.css" />' in html
    assert '<link rel="stylesheet" href="b.CSS" />' in html


def test_convert_empty_front_matter():
    html = convert_markdown("---\n---\n# Hello\n", (), ".")
    assert "<title>Hello</title>" in html
    assert "Hello</h1>" in html


@pytest.mark.parametrize(
    ("text_md", "title"),
    [
        ("Some text.\n", "Untitled"),
        ("## Section\n", "Untitled"),
        ("> # Quoted\n\n# Real\n", "Real"),
        ("- # Listed\n\n# Real\n", "Real"),
        ("## Section\n\n# First\n\n# Second\n", "First"),
        ("# The *`x`* &amp; <b>y</b>\n", "The x &amp; y"),
        ("Title\n=====\n", "Title"),
        ("---\ntitle: Meta\n---\n# Heading\n", "Meta"),
        ("---\ntitle:\n---\n# Heading\n", "Heading"),
    ],
)
def test_convert_title(text_md: str, title: str):
    html = convert_markdown(text_md, (), ".")
    assert f"<title>{title}</title>" in html


@pytest.mark.parametrize(
    ("text_md", "snippet"),
    [
        ("| a | b |\n|---|---|\n| 1 | 2 |\n", "<td>2</td>"),
        ("~~gone~~ and ~gone~\n", "<s>gone</s> and <s>gone</s>"),
        ("See https://example.com/x.\n", '<a href="https://example.com/x">'),
        ("See www.example.com.\n", '<a href="http://www.example.com">'),
        ("Mail spam@example.com.\n", '<a href="mailto:spam@example.com">'),
        ("- [ ] todo\n- [x] done\n", 'type="checkbox" checked'),
        ("> [!WARNING]\n> Careful.\n", 'class="markdown-alert markdown-alert-warning"'),
        ("Text[^n].\n\n[^n]: Note.\n", '<li id="fn1" class="footnote-item"><p>Note.'),
        ("<div><script>x()</script></div>\n", "<div><script>x()</script></div>"),
        ("Costs $5 or $10.\n", "Costs $5 or $10."),
        ("# A\n\n###### B\n", '<h6 id="b">B</h6>'),
    ],
)
def test_convert_dialect(text_md: str, snippet: str):
    assert snippet in convert_markdown(text_md, (), ".")


def test_convert_front_matter_not_rendered():
    html = convert_markdown("---\ncss: https://example.com/a.css\n---\nText\n", (), ".")
    assert "example.com" not in html.partition("<body>")[2]


@pytest.mark.parametrize(
    ("front_matter", "match"),
    [
        ("- a\n- b", "The front matter is not a mapping"),
        ("just a string", "The front matter is not a mapping"),
        ("title: [unclosed", "The front matter is not valid YAML"),
        ("css: 5", "css in the front matter must be a string or a list of strings"),
        ("css: [a.css, 5]", "css in the front matter must be a string or a list of strings"),
    ],
)
def test_main_invalid_front_matter(capsys, path_tmp: Path, front_matter: str, match: str):
    (path_tmp / "doc.md").write_text(f"---\n{front_matter}\n---\n# Title\n", encoding="utf-8")
    with raises_reported_error(capsys, "sr-convert-markdown", f"doc.md: .*{match}"):
        main([path_tmp / "doc.md"])
    assert not (path_tmp / "doc.html").exists()


def test_convert_escape_title():
    html = convert_markdown("---\ntitle: R&D <notes>\n---\n# Hello\n", (), ".")
    assert "<title>R&amp;D &lt;notes&gt;</title>" in html


def test_convert_escape_title_number():
    html = convert_markdown("---\ntitle: 2026\n---\n# Hello\n", (), ".")
    assert "<title>2026</title>" in html


def test_convert_escape_css():
    html = convert_markdown(
        '---\ncss: https://example.com/a.css?x=1&y="2"\n---\n# Hello\n', "b&c.css", "."
    )
    assert '<link rel="stylesheet" href="b&amp;c.css" />' in html
    assert (
        '<link rel="stylesheet" href="https://example.com/a.css?x=1&amp;y=&quot;2&quot;" />' in html
    )


def test_convert_front_matter_url(monkeypatch):
    """A URL in the front matter is linked as it is, but only local files are inputs."""
    amended = []

    def amend(inp):
        amended.extend(inp)

    monkeypatch.setattr("stepup.report.convert_markdown.amend", amend)
    html = convert_markdown(
        "---\ncss: [https://example.com/a.css, b.css]\n---\n# Hello\n", "c.css", "out"
    )
    assert '<link rel="stylesheet" href="https://example.com/a.css" />' in html
    assert '<link rel="stylesheet" href="b.css" />' in html
    assert '<link rel="stylesheet" href="../c.css" />' in html
    assert amended == ["out/b.css"]


def test_main_not_utf8(capsys, path_tmp: Path):
    (path_tmp / "doc.md").write_bytes(b"# Caf\xe9\n")
    message = r"'.*/doc\.md' is not valid UTF-8: the byte 0xe9 on line 1, column 6"
    with raises_reported_error(capsys, "sr-convert-markdown", message):
        main([path_tmp / "doc.md"])
    assert not (path_tmp / "doc.html").exists()


def test_main_bom(path_tmp: Path):
    """A byte order mark is not copied, so that the front matter is still recognized."""
    (path_tmp / "doc.md").write_bytes(b"\xef\xbb\xbf---\ntitle: Spam\n---\n# Eggs\n")
    main([path_tmp / "doc.md"])
    html = (path_tmp / "doc.html").read_text(encoding="utf-8")
    assert "\ufeff" not in html
    assert "<title>Spam</title>" in html
