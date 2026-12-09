# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.check_hrefs."""

import pytest
from conftest import raises_reported_error

from stepup.core.path import Path
from stepup.report.check_hrefs import main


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


def test_main_invalid_config(paths: tuple[Path, Path], capsys: pytest.CaptureFixture):
    path_md, path_config = paths
    path_config.write_text("accept: [https://example.com/spam]\nreject: []\n", encoding="utf-8")
    with raises_reported_error(capsys, "sr-check-hrefs", r"extra fields found \(reject\)"):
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
