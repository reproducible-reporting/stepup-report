# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.nup_pdf."""

import pymupdf
import pytest
from conftest import raises_reported_error

from stepup.core.path import Path
from stepup.report.nup_pdf import main


@pytest.mark.parametrize("value", ["0", "-5", "high"])
@pytest.mark.parametrize("name", ["STEPUP_REPORT_NUP_NROW", "STEPUP_REPORT_NUP_NCOL"])
def test_main_invalid_env(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture,
    path_tmp: Path,
    name: str,
    value: str,
):
    for other in "STEPUP_REPORT_NUP_NROW", "STEPUP_REPORT_NUP_NCOL":
        monkeypatch.delenv(other, raising=False)
    monkeypatch.setenv(name, value)
    # The input is empty, which fails when it is read, so the variables are checked before.
    (path_tmp / "doc.pdf").write_text("", encoding="utf-8")
    with raises_reported_error(capsys, "sr-nup-pdf", name):
        main([path_tmp / "doc.pdf", path_tmp / "out.pdf"])


@pytest.mark.parametrize("value", ["-1", "wide", "nan"])
def test_main_invalid_env_margin(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture, path_tmp: Path, value: str
):
    monkeypatch.setenv("STEPUP_REPORT_NUP_MARGIN", value)
    (path_tmp / "doc.pdf").write_text("", encoding="utf-8")
    with raises_reported_error(
        capsys, "sr-nup-pdf", "^Invalid value of STEPUP_REPORT_NUP_MARGIN: "
    ):
        main([path_tmp / "doc.pdf", path_tmp / "out.pdf", "--nrow=2", "--ncol=2"])


@pytest.mark.parametrize("value", ["bogus", "A4-X", ""])
def test_main_invalid_env_page_format(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture, path_tmp: Path, value: str
):
    monkeypatch.setenv("STEPUP_REPORT_NUP_PAGE_FORMAT", value)
    (path_tmp / "doc.pdf").write_text("", encoding="utf-8")
    with raises_reported_error(
        capsys,
        "sr-nup-pdf",
        "^Invalid value of STEPUP_REPORT_NUP_PAGE_FORMAT: unknown page format: ",
    ):
        main([path_tmp / "doc.pdf", path_tmp / "out.pdf", "--nrow=2", "--ncol=2", "--margin=5"])


@pytest.mark.parametrize(
    "options",
    [
        ["--margin=150"],
        ["--margin=80", "--ncol=3"],
        ["--margin=105", "--nrow=1", "--ncol=1"],
        ["--margin=16", "--page-format=A7", "--nrow=6"],
    ],
)
def test_main_margin_leaves_no_room(
    capsys: pytest.CaptureFixture, path_tmp: Path, options: list[str]
):
    with pymupdf.open() as doc:
        doc.new_page()
        doc.save(path_tmp / "doc.pdf")
    with raises_reported_error(capsys, "sr-nup-pdf", "leaves no room for the pages"):
        main([path_tmp / "doc.pdf", path_tmp / "out.pdf", *options])
    assert not (path_tmp / "out.pdf").exists()


def test_main_margin_tight(path_tmp: Path):
    with pymupdf.open() as doc:
        doc.new_page()
        doc.save(path_tmp / "doc.pdf")
    # Each panel is (297 - 80) / 2 - 80 = 28.5 mm wide.
    main([path_tmp / "doc.pdf", path_tmp / "out.pdf", "--margin=80", "--nrow=1"])
    assert (path_tmp / "out.pdf").is_file()
