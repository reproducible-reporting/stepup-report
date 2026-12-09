# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.nup_pdf."""

import numpy as np
import pymupdf
import pytest
from conftest import raises_reported_error
from report_common import HIDDEN_TEXT, make_linked_pdf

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


def measure_page(pix: pymupdf.Pixmap) -> tuple[float, float, float]:
    """Measure where a page with a blue background and a red mark is drawn on a white pixmap.

    Returns
    -------
    aspect
        The ratio of width to height of the drawn page.
    red_x, red_y
        The center of the red mark, relative to the drawn page, from 0 to 1.
    """
    rgb = np.frombuffer(pix.samples, np.uint8).reshape(pix.h, pix.w, pix.n)[..., :3].astype(int)
    ys, xs = np.nonzero((rgb < 240).any(axis=2))
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    red_ys, red_xs = np.nonzero((rgb[..., 0] > 200) & (rgb[..., 1] < 60) & (rgb[..., 2] < 60))
    return (
        (x1 - x0) / (y1 - y0),
        (red_xs.mean() - x0) / (x1 - x0),
        (red_ys.mean() - y0) / (y1 - y0),
    )


@pytest.mark.parametrize("crop", [False, True])
@pytest.mark.parametrize("landscape", [False, True])
def test_main_rotated_pages(path_tmp: Path, crop: bool, landscape: bool):
    width, height = (842, 595) if landscape else (595, 842)
    with pymupdf.open() as doc:
        for rotation in 0, 90, 180, 270:
            page = doc.new_page(width=width, height=height)
            page.draw_rect(page.rect, color=None, fill=(0, 0, 1))
            page.draw_rect(pymupdf.Rect(20, 20, 220, 120), color=None, fill=(1, 0, 0))
            if crop:
                page.set_cropbox(pymupdf.Rect(10, 10, width - 100, height - 50))
            page.set_rotation(rotation)
        doc.save(path_tmp / "doc.pdf")
    main([path_tmp / "doc.pdf", path_tmp / "out.pdf", "--nrow=2", "--ncol=2"])
    with pymupdf.open(path_tmp / "doc.pdf") as src, pymupdf.open(path_tmp / "out.pdf") as dst:
        assert len(dst) == 1
        sheet = dst[0].rect
        for ipage, src_page in enumerate(src):
            # Each panel of a 2x2 layout lies within one quadrant of the sheet.
            irow, icol = divmod(ipage, 2)
            quadrant = pymupdf.Rect(
                sheet.width * icol / 2,
                sheet.height * irow / 2,
                sheet.width * (icol + 1) / 2,
                sheet.height * (irow + 1) / 2,
            )
            expected = measure_page(src_page.get_pixmap(dpi=40))
            actual = measure_page(dst[0].get_pixmap(dpi=80, clip=quadrant))
            assert actual == pytest.approx(expected, abs=0.03), src_page.rotation


def test_main_keeps_hidden_text(path_tmp: Path):
    make_linked_pdf(path_tmp / "doc.pdf")
    main([path_tmp / "doc.pdf", path_tmp / "out.pdf", "--nrow=2", "--ncol=2"])
    with pymupdf.open(path_tmp / "out.pdf") as dst:
        assert HIDDEN_TEXT in dst[0].get_text()


def test_main_reproducible(path_tmp: Path):
    make_linked_pdf(path_tmp / "doc.pdf")
    main([path_tmp / "doc.pdf", path_tmp / "out1.pdf", "--nrow=2", "--ncol=2"])
    main([path_tmp / "doc.pdf", path_tmp / "out2.pdf", "--nrow=2", "--ncol=2"])
    assert (path_tmp / "out1.pdf").read_bytes() == (path_tmp / "out2.pdf").read_bytes()
