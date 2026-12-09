# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.rasterize_pdf."""

import pymupdf
import pytest

from stepup.core.exceptions import ReportedError
from stepup.core.path import Path
from stepup.report.rasterize_pdf import rasterize_pdf, rasterize_png


def make_pdf(path_pdf: Path, npage: int):
    with pymupdf.open() as doc:
        for ipage in range(npage):
            page = doc.new_page(width=100, height=100)
            page.insert_text((10, 50), f"Page {ipage + 1}")
        doc.save(path_pdf)


def test_rasterize_png_single(path_tmp: Path):
    path_pdf = path_tmp / "doc.pdf"
    make_pdf(path_pdf, 1)
    path_png = path_tmp / "doc.png"
    assert rasterize_png(path_pdf, path_png, 72) == [path_png]
    with pymupdf.open(path_png) as png:
        assert png[0].rect.width == 100


def test_rasterize_png_suffix_any_case(path_tmp: Path):
    path_pdf = path_tmp / "Doc.PDF"
    make_pdf(path_pdf, 1)
    path_png = path_tmp / "Doc.PNG"
    assert rasterize_png(path_pdf, path_png, 72) == [path_png]
    assert path_png.read_bytes().startswith(b"\x89PNG")


def test_rasterize_png_placeholders(path_tmp: Path):
    path_pdf = path_tmp / "doc.pdf"
    make_pdf(path_pdf, 10)
    paths_png = rasterize_png(path_pdf, path_tmp / "doc-{0p}-{p}-{t}.png", 36)
    assert paths_png[0] == path_tmp / "doc-01-1-10.png"
    assert paths_png[-1] == path_tmp / "doc-10-10-10.png"
    assert all(Path(path_png).is_file() for path_png in paths_png)


def test_rasterize_png_placeholders_new_dir(path_tmp: Path):
    path_pdf = path_tmp / "doc.pdf"
    make_pdf(path_pdf, 2)
    paths_png = rasterize_png(path_pdf, path_tmp / "sub/p-{p}.png", 36)
    assert paths_png == [path_tmp / "sub/p-1.png", path_tmp / "sub/p-2.png"]
    assert all(Path(path_png).is_file() for path_png in paths_png)


def test_rasterize_png_write_error(path_tmp: Path):
    path_pdf = path_tmp / "doc.pdf"
    make_pdf(path_pdf, 1)
    (path_tmp / "file").write_text("", encoding="utf-8")
    with pytest.raises(ReportedError, match=r"Could not write .*file/doc\.png"):
        rasterize_png(path_pdf, path_tmp / "file/doc.png", 36)


def test_rasterize_pdf_write_error(path_tmp: Path):
    path_pdf = path_tmp / "doc.pdf"
    make_pdf(path_pdf, 1)
    (path_tmp / "file").write_text("", encoding="utf-8")
    with pytest.raises(ReportedError, match=r"Could not write .*file/out\.pdf"):
        rasterize_pdf(path_pdf, path_tmp / "file/out.pdf", 36, 50)


def test_rasterize_png_multi_without_placeholder(path_tmp: Path):
    path_pdf = path_tmp / "doc.pdf"
    make_pdf(path_pdf, 2)
    with pytest.raises(ReportedError, match="2 pages"):
        rasterize_png(path_pdf, path_tmp / "doc-{t}.png", 36)


@pytest.mark.parametrize(("rotation", "width", "height"), [(0, 300, 100), (90, 100, 300)])
def test_rasterize_pdf_cropped(path_tmp: Path, rotation: int, width: int, height: int):
    path_pdf = path_tmp / "doc.pdf"
    with pymupdf.open() as doc:
        page = doc.new_page(width=400, height=500)
        page.insert_text((60, 120), "Cropped")
        page.set_cropbox(pymupdf.Rect(50, 50, 350, 150))
        page.set_rotation(rotation)
        doc.save(path_pdf)
    path_out = path_tmp / "out.pdf"
    rasterize_pdf(path_pdf, path_out, 72, 50)
    with pymupdf.open(path_out) as out:
        page = out[0]
        assert page.rect == pymupdf.Rect(0, 0, width, height)
        (info,) = page.get_image_info()
        assert (info["width"], info["height"]) == (width, height)
        assert pymupdf.Rect(info["bbox"]) == page.rect


def test_rasterize_pdf_reproducible(path_tmp: Path):
    path_pdf = path_tmp / "doc.pdf"
    make_pdf(path_pdf, 2)
    rasterize_pdf(path_pdf, path_tmp / "out1.pdf", 72, 50)
    rasterize_pdf(path_pdf, path_tmp / "out2.pdf", 72, 50)
    assert (path_tmp / "out1.pdf").read_bytes() == (path_tmp / "out2.pdf").read_bytes()
