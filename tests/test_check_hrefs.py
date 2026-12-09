# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.check_hrefs."""

import pymupdf
import pytest
from conftest import raises_reported_error

from stepup.core.path import Path
from stepup.report.check_hrefs import main


def file_url(path: str) -> str:
    """Prefix an absolute path with `/` separators to form a `file:` URL, without percent-encoding.

    A Windows drive path (`C:/...`) gets an extra `/`,
    so the drive does not become the host of the URL.
    """
    if not path.startswith("/"):
        path = "/" + path
    return f"file://{path}"


@pytest.fixture
def paths(path_tmp: Path) -> tuple[Path, Path]:
    path_md = path_tmp / "doc.md"
    path_md.write_text("See [spam](https://example.com/spam).\n", encoding="utf-8")
    path_config = path_tmp / "check_hrefs.yaml"
    path_config.write_text("accept: [https://example.com/spam]\n", encoding="utf-8")
    return path_md, path_config


def test_main(paths: tuple[Path, Path], capsys: pytest.CaptureFixture):
    path_md, path_config = paths
    main([path_md, "--config", path_config])
    assert capsys.readouterr().err == ""


def test_main_invalid_href(paths: tuple[Path, Path], capsys: pytest.CaptureFixture):
    path_md, path_config = paths
    path_config.write_text("accept: []\n", encoding="utf-8")
    with raises_reported_error(capsys, "sr-check-hrefs", "Some hyper references were invalid."):
        main([path_md, "--config", path_config])


@pytest.mark.parametrize(
    ("config", "message"),
    [
        ("accept: [https://example.com/spam]\nreject: []\n", r"extra fields found \(reject\)"),
        ("accept: []\naccept: [https://example.com/spam]\n", "found duplicate key 'accept'"),
        ("accept: https://example.com/spam\n", r"expected a list, got .*\) @ .*\.accept"),
        ("subs: [spam]\n", r"expected a list, got 'spam'\) @ .*\.subs\[0\]"),
        ("subs: [[spam, true]]\n", r"expected a string, got true\) @ .*\.subs\[0\]\[1\]"),
    ],
)
def test_main_invalid_config(
    paths: tuple[Path, Path], capsys: pytest.CaptureFixture, config: str, message: str
):
    path_md, path_config = paths
    path_config.write_text(config, encoding="utf-8")
    with raises_reported_error(capsys, "sr-check-hrefs", message):
        main([path_md, "--config", path_config])


def test_main_default_config(
    paths: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
):
    path_md, _ = paths
    # Without --config, the check_hrefs.yaml in the current directory is ignored.
    monkeypatch.chdir(path_md.parent)
    with raises_reported_error(capsys, "sr-check-hrefs", "Some hyper references were invalid."):
        main([path_md])


def test_main_default_config_local(path_tmp: Path, capsys: pytest.CaptureFixture):
    path_md = path_tmp / "doc.md"
    path_md.write_text(
        "See [spam](spam.txt) and [mail](mailto:spam@example.com).\n", encoding="utf-8"
    )
    (path_tmp / "spam.txt").write_text("spam\n", encoding="utf-8")
    main([path_md])
    assert capsys.readouterr().err == ""


def test_main_html_anchor_without_href(path_tmp: Path, capsys: pytest.CaptureFixture):
    path_html = path_tmp / "doc.html"
    path_html.write_text(
        '<html><body><a id="top"></a><a name="sec"></a><a href="spam.txt">spam</a></body></html>',
        encoding="utf-8",
    )
    (path_tmp / "spam.txt").write_text("spam\n", encoding="utf-8")
    main([path_html])
    assert capsys.readouterr().err == ""


def test_main_md_anchor_without_href(path_tmp: Path, capsys: pytest.CaptureFixture):
    path_md = path_tmp / "doc.md"
    path_md.write_text('<a id="top"></a>\n\nSee [spam](spam.txt).\n', encoding="utf-8")
    (path_tmp / "spam.txt").write_text("spam\n", encoding="utf-8")
    main([path_md])
    assert capsys.readouterr().err == ""


def test_main_encoded_and_suffixed_links(path_tmp: Path, capsys: pytest.CaptureFixture):
    path_md = path_tmp / "doc.md"
    path_md.write_text(
        "See [a](<my file.pdf>), [b](café.png#frag), [c](s.css?v=1),"
        " [d](tel:+123), [e](/assets/x) and [f](#top).\n",
        encoding="utf-8",
    )
    for name in "my file.pdf", "café.png", "s.css":
        (path_tmp / name).write_text("x\n", encoding="utf-8")
    main([path_md])
    assert capsys.readouterr().err == ""


def test_main_md_dialect(path_tmp: Path, capsys: pytest.CaptureFixture):
    path_md = path_tmp / "doc.md"
    path_md.write_text(
        "---\ncss: https://example.com/front.css\n---\n"
        "| file |\n|---|\n| [a](missing.txt) |\n\n"
        "See https://example.com/bare and www.example.org.\n",
        encoding="utf-8",
    )
    with pytest.raises(SystemExit):
        main([path_md])
    err = capsys.readouterr().err
    assert "Some hyper references were invalid." in err
    assert "FAILED LINK: missing.txt" in err
    assert "FAILED LINK: https://example.com/bare" in err
    assert "FAILED LINK: http://www.example.org" in err
    assert "front.css" not in err


def test_main_md_footnotes(path_tmp: Path, capsys: pytest.CaptureFixture):
    path_md = path_tmp / "doc.md"
    path_md.write_text("Text[^n].\n\n[^n]: Note.\n", encoding="utf-8")
    main([path_md])
    assert capsys.readouterr().err == ""


def test_main_missing_encoded_link(path_tmp: Path, capsys: pytest.CaptureFixture):
    path_md = path_tmp / "doc.md"
    path_md.write_text("See [a](<my file.pdf>).\n", encoding="utf-8")
    with raises_reported_error(capsys, "sr-check-hrefs", "Some hyper references were invalid."):
        main([path_md])


@pytest.mark.parametrize(
    ("sub", "message"),
    [
        (
            '["(", "x"]',
            r"invalid regular expression '\(' in subs: missing \), unterminated subpattern",
        ),
        (
            r'["(a)", "\\9"]',
            r"invalid replacement '\\\\9' of '\(a\)' in subs: invalid group reference 9",
        ),
        (
            r'["a", "\\g<x>"]',
            r"invalid replacement '\\\\g<x>' of 'a' in subs: unknown group name 'x'",
        ),
    ],
)
def test_main_invalid_sub(
    paths: tuple[Path, Path], capsys: pytest.CaptureFixture, sub: str, message: str
):
    path_md, path_config = paths
    path_config.write_text(f"subs: [{sub}]\n", encoding="utf-8")
    with raises_reported_error(capsys, "sr-check-hrefs", message):
        main([path_md, "--config", path_config])


def test_main_sub(paths: tuple[Path, Path], capsys: pytest.CaptureFixture):
    path_md, path_config = paths
    path_config.write_text(
        'accept: ["https://example.org/eggs"]\n'
        'subs: [["example\\\\.com/(s)pam", "example.org/\\\\1eggs"], ["/seggs", "/eggs"]]\n',
        encoding="utf-8",
    )
    main([path_md, "--config", path_config])
    assert capsys.readouterr().err == ""


def make_pdf_with_links(path_pdf: Path, links: list[dict]):
    """Write a PDF file with one page that has the given links, see `Page.insert_link()`."""
    doc = pymupdf.open()
    page = doc.new_page()
    for i, link in enumerate(links):
        page.insert_link({"from": pymupdf.Rect(10, 10 + 20 * i, 50, 25 + 20 * i), **link})
    doc.save(path_pdf)


def test_main_pdf_missing_absolute_links(path_tmp: Path, capsys: pytest.CaptureFixture):
    path_pdf = path_tmp / "doc.pdf"
    make_pdf_with_links(
        path_pdf,
        [
            {"kind": pymupdf.LINK_LAUNCH, "file": f"{path_tmp}/abs.pdf"},
            {"kind": pymupdf.LINK_URI, "uri": file_url(f"{path_tmp}/uri.pdf")},
            {"kind": pymupdf.LINK_LAUNCH, "file": "/nonexistent/abs.txt"},
        ],
    )
    with pytest.raises(SystemExit) as exc_info:
        main([path_pdf])
    assert exc_info.value.code == 1
    err = capsys.readouterr().err
    assert f"FAILED LINK: {path_tmp}/abs.pdf\n" in err
    assert f"FAILED LINK: {file_url(f'{path_tmp}/uri.pdf')}\n" in err
    assert "FAILED LINK: /nonexistent/abs.txt\n" in err
    assert "Some hyper references were invalid." in err


def test_main_pdf_local_links(path_tmp: Path, capsys: pytest.CaptureFixture):
    path_pdf = path_tmp / "doc.pdf"
    names = ["abs.pdf", "uri file.pdf", "a%20b.pdf", "c#d.txt", "rel/x y.html"]
    (path_tmp / "rel").mkdir()
    for name in names:
        (path_tmp / name).write_text("x\n", encoding="utf-8")
    make_pdf_with_links(
        path_pdf,
        [
            {"kind": pymupdf.LINK_LAUNCH, "file": f"{path_tmp}/abs.pdf"},
            {"kind": pymupdf.LINK_URI, "uri": file_url(f"{path_tmp}/uri%20file.pdf") + "#page=2"},
            {"kind": pymupdf.LINK_GOTOR, "file": "a%20b.pdf", "page": 0},
            {"kind": pymupdf.LINK_LAUNCH, "file": "c#d.txt"},
            {"kind": pymupdf.LINK_URI, "uri": "rel/x%20y.html#frag"},
            {"kind": pymupdf.LINK_URI, "uri": "mailto:spam@example.com"},
        ],
    )
    main([path_pdf])
    assert capsys.readouterr().err == ""


def test_main_pdf_file_spec_dict(path_tmp: Path, capsys: pytest.CaptureFixture):
    # A file specification may be an indirect dictionary,
    # in which the Unicode path (UF) takes precedence over the byte string (F).
    path_pdf = path_tmp / "doc.pdf"
    (path_tmp / "café.txt").write_text("x\n", encoding="utf-8")
    doc = pymupdf.open()
    page = doc.new_page()
    xref_spec = doc.get_new_xref()
    doc.update_object(
        xref_spec, "<</Type/Filespec/F(cafe.txt)/UF<FEFF00630061006600E9002E007400780074>>>"
    )
    xref_link = doc.get_new_xref()
    doc.update_object(
        xref_link,
        f"<</Type/Annot/Subtype/Link/Rect[10 10 50 50]/A<</S/Launch/F {xref_spec} 0 R>>>>",
    )
    doc.xref_set_key(page.xref, "Annots", f"[{xref_link} 0 R]")
    doc.save(path_pdf)
    main([path_pdf])
    assert capsys.readouterr().err == ""


def test_main_missing_local_links(
    path_tmp: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
):
    # Within `${STEPUP_ROOT}`, the links pass `filter_dependencies()`.
    monkeypatch.chdir(path_tmp)
    monkeypatch.setenv("STEPUP_ROOT", str(path_tmp))
    path_md = path_tmp / "doc.md"
    path_md.write_text("See [a](missing1.md), [b](missing2.md) and [c](sub/).\n", encoding="utf-8")
    with pytest.raises(SystemExit) as exc_info:
        main([path_md])
    assert exc_info.value.code == 1
    err = capsys.readouterr().err
    assert "FAILED LINK: missing1.md\n" in err
    assert "FAILED LINK: missing2.md\n" in err
    assert "FAILED LINK: sub/\n" in err
    assert "Some hyper references were invalid." in err


@pytest.mark.parametrize("in_step", [False, True])
def test_main_directory_links(
    path_tmp: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture, in_step: bool
):
    # A link with a trailing slash must be an existing directory, also when a file has that name.
    monkeypatch.chdir(path_tmp)
    monkeypatch.setenv("STEPUP_ROOT", str(path_tmp))
    amended = []
    if in_step:
        monkeypatch.setattr("stepup.report.check_hrefs.get_job_i", lambda: 0)
        monkeypatch.setattr(
            "stepup.report.check_hrefs.amend", lambda *, inp: amended.extend(sorted(inp))
        )
    Path("sub").mkdir()
    Path("missing").write_text("Not a directory.\n", encoding="utf-8")
    Path("doc.md").write_text(
        "See [a](sub/), [b](sub), [c](missing/) and [d](missing).\n", encoding="utf-8"
    )
    with pytest.raises(SystemExit) as exc_info:
        main(["doc.md"])
    assert exc_info.value.code == 1
    err = capsys.readouterr().err
    assert "FAILED LINK: missing/\n" in err
    assert err.count("FAILED LINK") == 1
    assert amended == (["missing"] if in_step else [])


@pytest.mark.parametrize("ext", [".md", ".html"])
def test_main_not_utf8(path_tmp: Path, capsys: pytest.CaptureFixture, ext: str):
    path_src = path_tmp / f"doc{ext}"
    path_src.write_bytes(b"First line.\nCaf\xe9\n")
    message = rf"'.*/doc\{ext}' is not valid UTF-8: the byte 0xe9 on line 2, column 4"
    with raises_reported_error(capsys, "sr-check-hrefs", message):
        main([path_src])


def test_main_config_not_utf8(paths: tuple[Path, Path], capsys: pytest.CaptureFixture):
    path_md, path_config = paths
    path_config.write_bytes(b"accept: [https://example.com/caf\xe9]\n")
    message = r"'.*/check_hrefs\.yaml' is not valid UTF-8: the byte 0xe9 on line 1, column 33"
    with raises_reported_error(capsys, "sr-check-hrefs", message):
        main([path_md, "--config", path_config])


def test_main_bom(paths: tuple[Path, Path]):
    """A byte order mark is accepted in the source and in the configuration file."""
    path_md, path_config = paths
    path_md.write_bytes(b"\xef\xbb\xbf" + path_md.read_bytes())
    path_config.write_bytes(b"\xef\xbb\xbf" + path_config.read_bytes())
    main([path_md, "--config", path_config])
