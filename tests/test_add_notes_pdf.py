# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.add_notes_pdf."""

import pymupdf
from report_common import HIDDEN_TEXT, URI, make_linked_pdf, summarize_links

from stepup.core.path import Path
from stepup.report.add_notes_pdf import main


def make_notes_pdf(path_pdf: Path, npage: int = 1):
    with pymupdf.open() as doc:
        for ipage in range(npage):
            page = doc.new_page(width=200, height=200)
            page.insert_text((20, 40), f"Notes {ipage + 1}")
        doc.save(path_pdf)


def test_main_keeps_links_and_hidden_text(path_tmp: Path):
    make_linked_pdf(path_tmp / "doc.pdf")
    make_notes_pdf(path_tmp / "notes.pdf", 2)
    main([path_tmp / "doc.pdf", path_tmp / "notes.pdf", path_tmp / "out.pdf"])
    with pymupdf.open(path_tmp / "out.pdf") as dst:
        assert summarize_links(dst) == [
            [(pymupdf.LINK_GOTO, 4)],
            [],
            [(pymupdf.LINK_URI, URI)],
            [],
            [],
            [],
        ]
        assert [page.get_text().split("\n")[0] for page in dst] == [
            "Page 1",
            "Notes 1",
            "Page 2",
            "Notes 2",
            "Page 3",
            "Notes 1",
        ]
        assert HIDDEN_TEXT in dst[4].get_text()


def test_main_outline_and_page_labels(path_tmp: Path):
    make_linked_pdf(path_tmp / "doc.pdf")
    with pymupdf.open(path_tmp / "doc.pdf") as doc:
        doc.set_toc([[1, "First", 1], [2, "Third", 3]])
        doc.set_page_labels([{"startpage": 0, "prefix": "P", "style": "D", "firstpagenum": 1}])
        doc.saveIncr()
    make_notes_pdf(path_tmp / "notes.pdf")
    main([path_tmp / "doc.pdf", path_tmp / "notes.pdf", path_tmp / "out.pdf"])
    with pymupdf.open(path_tmp / "out.pdf") as dst:
        assert dst.get_toc() == [[1, "First", 1], [2, "Third", 5]]
        assert [page.get_label() for page in dst] == [""] * 6


def test_main_reproducible(path_tmp: Path):
    make_linked_pdf(path_tmp / "doc.pdf")
    make_notes_pdf(path_tmp / "notes.pdf")
    main([path_tmp / "doc.pdf", path_tmp / "notes.pdf", path_tmp / "out1.pdf"])
    main([path_tmp / "doc.pdf", path_tmp / "notes.pdf", path_tmp / "out2.pdf"])
    assert (path_tmp / "out1.pdf").read_bytes() == (path_tmp / "out2.pdf").read_bytes()
