# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.cat_pdf."""

import pymupdf
from report_common import HIDDEN_TEXT, URI, make_linked_pdf, summarize_links

from stepup.core.path import Path
from stepup.report.cat_pdf import main


def test_main_keeps_links_and_hidden_text(path_tmp: Path):
    make_linked_pdf(path_tmp / "doc.pdf")
    main([path_tmp / "doc.pdf", path_tmp / "doc.pdf", path_tmp / "out.pdf"])
    with pymupdf.open(path_tmp / "out.pdf") as dst:
        assert summarize_links(dst) == [
            [(pymupdf.LINK_GOTO, 2)],
            [(pymupdf.LINK_URI, URI)],
            [],
            [(pymupdf.LINK_GOTO, 5)],
            [(pymupdf.LINK_URI, URI)],
            [],
        ]
        assert HIDDEN_TEXT in dst[2].get_text()
        assert HIDDEN_TEXT in dst[5].get_text()


def test_main_reproducible(path_tmp: Path):
    make_linked_pdf(path_tmp / "doc.pdf")
    main([path_tmp / "doc.pdf", path_tmp / "out1.pdf", "--insert-blank"])
    main([path_tmp / "doc.pdf", path_tmp / "out2.pdf", "--insert-blank"])
    assert (path_tmp / "out1.pdf").read_bytes() == (path_tmp / "out2.pdf").read_bytes()
