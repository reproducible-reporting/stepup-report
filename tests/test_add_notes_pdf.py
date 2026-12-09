# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.add_notes_pdf."""

import pymupdf
from report_common import HIDDEN_TEXT, URI, make_linked_pdf, summarize_links

from stepup.core.path import Path
from stepup.report.add_notes_pdf import main


def make_notes_pdf(path_pdf: Path):
    with pymupdf.open() as doc:
        page = doc.new_page(width=200, height=200)
        page.insert_text((20, 40), "Notes")
        doc.save(path_pdf)


def test_main_keeps_uri_links_and_hidden_text(path_tmp: Path):
    make_linked_pdf(path_tmp / "doc.pdf")
    make_notes_pdf(path_tmp / "notes.pdf")
    main([path_tmp / "doc.pdf", path_tmp / "notes.pdf", path_tmp / "out.pdf"])
    with pymupdf.open(path_tmp / "out.pdf") as dst:
        assert len(dst) == 6
        assert (pymupdf.LINK_URI, URI) in summarize_links(dst)[2]
        assert HIDDEN_TEXT in dst[4].get_text()


def test_main_reproducible(path_tmp: Path):
    make_linked_pdf(path_tmp / "doc.pdf")
    make_notes_pdf(path_tmp / "notes.pdf")
    main([path_tmp / "doc.pdf", path_tmp / "notes.pdf", path_tmp / "out1.pdf"])
    main([path_tmp / "doc.pdf", path_tmp / "notes.pdf", path_tmp / "out2.pdf"])
    assert (path_tmp / "out1.pdf").read_bytes() == (path_tmp / "out2.pdf").read_bytes()
