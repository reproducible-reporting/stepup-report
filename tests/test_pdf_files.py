# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Tests for stepup.report.pdf_files and the PDF files that the console scripts cannot read."""

import importlib

import pymupdf
import pytest
from conftest import raises_reported_error

from stepup.core.exceptions import ReportedError
from stepup.core.path import Path
from stepup.report.pdf_files import open_pdf


def make_pdf(path_pdf: Path, npage: int = 1):
    """Write a valid PDF file with blank pages."""
    with pymupdf.open() as doc:
        for _ in range(npage):
            doc.new_page()
        doc.save(path_pdf)


def make_pdf_without_pages(path_pdf: Path):
    """Write a valid PDF file without pages, which PyMuPDF refuses to save."""
    objects = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[]/Count 0>>"]
    data = b"%PDF-1.7\n"
    offsets = []
    for inum, obj in enumerate(objects, 1):
        offsets.append(len(data))
        data += b"%d 0 obj\n%s\nendobj\n" % (inum, obj)
    startxref = len(data)
    data += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    data += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    data += b"trailer\n<</Size %d/Root 1 0 R>>\n" % (len(objects) + 1)
    data += b"startxref\n%d\n%%%%EOF\n" % startxref
    path_pdf.write_bytes(data)


def make_pdf_with_password(path_pdf: Path):
    """Write a PDF file that can only be opened with a user password."""
    with pymupdf.open() as doc:
        doc.new_page()
        doc.save(path_pdf, encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="user", owner_pw="owner")


def make_truncated_pdf(path_pdf: Path):
    """Write the first half of a valid PDF file."""
    make_pdf(path_pdf, 2)
    data = path_pdf.read_bytes()
    path_pdf.write_bytes(data[: len(data) // 2])


def make_text_pdf(path_pdf: Path, deflate: bool = True):
    """Write a valid PDF file with three pages of text."""
    with pymupdf.open() as doc:
        for ipage in range(3):
            doc.new_page().insert_text((50, 50), f"Page {ipage}")
        doc.save(path_pdf, deflate=deflate)


def make_repaired_pdf(path_pdf: Path):
    """Write the first half of a valid PDF file, which MuPDF opens after repairing it."""
    make_text_pdf(path_pdf, deflate=False)
    data = path_pdf.read_bytes()
    path_pdf.write_bytes(data[: len(data) // 2])


def make_offset_pdf(path_pdf: Path):
    """Write a valid PDF file with a wrong `startxref` offset, which MuPDF repairs completely."""
    make_text_pdf(path_pdf)
    head, tail = path_pdf.read_bytes().rsplit(b"startxref\n", 1)
    offset, rest = tail.split(b"\n", 1)
    path_pdf.write_bytes(head + b"startxref\n%d\n" % (int(offset) + 3) + rest)


def make_crlf_pdf(path_pdf: Path):
    """Write an uncompressed PDF file with CRLF line endings, which MuPDF repairs completely."""
    make_text_pdf(path_pdf, deflate=False)
    path_pdf.write_bytes(path_pdf.read_bytes().replace(b"\n", b"\r\n"))


REMEDY = (
    "Repair it, e.g. with 'mutool clean in.pdf out.pdf' or 'qpdf in.pdf out.pdf',"
    " and check the result."
)


BAD_PDFS = {
    "text": (lambda path: path.write_text("hello\n"), "is not a PDF file that can be read"),
    "empty": (lambda path: path.write_bytes(b""), "is empty, expected a PDF file"),
    "truncated": (make_truncated_pdf, "is not a PDF file that can be read"),
    "repaired": (make_repaired_pdf, "is damaged"),
    "offset": (make_offset_pdf, "is damaged"),
    "crlf": (make_crlf_pdf, "is damaged"),
    "no_pages": (make_pdf_without_pages, "has no pages"),
    "password": (make_pdf_with_password, "is protected with a password"),
}


def test_make_pdf_without_pages(path_tmp: Path):
    path_pdf = path_tmp / "nopages.pdf"
    make_pdf_without_pages(path_pdf)
    with pymupdf.open(path_pdf) as doc:
        assert doc.is_pdf
        assert not doc.is_repaired
        assert doc.page_count == 0


@pytest.mark.parametrize("make", [make_repaired_pdf, make_offset_pdf, make_crlf_pdf])
def test_make_repaired_pdf(path_tmp: Path, make):
    path_pdf = path_tmp / "repaired.pdf"
    make(path_pdf)
    with pymupdf.open(path_pdf) as doc:
        assert doc.is_repaired
        assert doc.page_count == 3


@pytest.mark.parametrize("make", [make_repaired_pdf, make_offset_pdf, make_crlf_pdf])
def test_open_pdf_repaired_remedy(path_tmp: Path, make):
    path_pdf = path_tmp / "repaired.pdf"
    make(path_pdf)
    with pytest.raises(ReportedError) as exc_info, open_pdf(path_pdf):
        pass
    assert str(exc_info.value).endswith(REMEDY)


def test_open_pdf(path_tmp: Path):
    path_pdf = path_tmp / "doc.pdf"
    make_pdf(path_pdf, 2)
    with open_pdf(path_pdf) as doc:
        assert doc.page_count == 2
    assert doc.is_closed


@pytest.mark.parametrize("kind", BAD_PDFS)
def test_open_pdf_bad(path_tmp: Path, kind: str):
    make, message = BAD_PDFS[kind]
    path_pdf = path_tmp / "bad.pdf"
    make(path_pdf)
    with pytest.raises(ReportedError, match=message) as exc_info, open_pdf(path_pdf):
        pass
    assert repr(str(path_pdf)) in str(exc_info.value)


@pytest.mark.parametrize("kind", BAD_PDFS)
@pytest.mark.parametrize(
    ("module", "argv", "bad"),
    [
        ("add_notes_pdf", ["doc.pdf", "notes.pdf", "out.pdf"], "doc.pdf"),
        ("add_notes_pdf", ["doc.pdf", "notes.pdf", "out.pdf"], "notes.pdf"),
        ("cat_pdf", ["a.pdf", "b.pdf", "out.pdf"], "a.pdf"),
        ("cat_pdf", ["a.pdf", "b.pdf", "out.pdf"], "b.pdf"),
        ("cat_pdf", ["a.pdf", "b.pdf", "out.pdf", "--insert-blank"], "b.pdf"),
        ("check_hrefs", ["doc.pdf"], "doc.pdf"),
        ("nup_pdf", ["doc.pdf", "out.pdf"], "doc.pdf"),
        ("rasterize_pdf", ["doc.pdf", "out.pdf"], "doc.pdf"),
        ("rasterize_pdf", ["doc.pdf", "out.png"], "doc.pdf"),
        ("rasterize_pdf", ["doc.pdf", "out-{p}.png"], "doc.pdf"),
    ],
)
def test_main_bad_pdf(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture,
    path_tmp: Path,
    module: str,
    argv: list[str],
    bad: str,
    kind: str,
):
    """The message names the file and the problem, and nothing is written."""
    monkeypatch.chdir(path_tmp)
    for path in argv:
        if path.endswith(".pdf") and path != "out.pdf":
            make_pdf(Path(path))
    make, message = BAD_PDFS[kind]
    make(Path(bad))
    existing = sorted(path_tmp.iterdir())
    main = importlib.import_module(f"stepup.report.{module}").main
    with raises_reported_error(capsys, main.prog, f"'{bad}' {message}"):
        main(argv)
    assert sorted(path_tmp.iterdir()) == existing
