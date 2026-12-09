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


def make_named_link_pdf(path_pdf):
    """Write a two-page PDF whose first page has links to named destinations on page 2.

    The destination `xyz` is at the PDF coordinates (50, 250) of page 2,
    which is the point (50, 50) in PyMuPDF coordinates.
    The destination `fit` shows the whole page 2, and `missing` is not defined.
    """
    with pymupdf.open() as doc:
        for _ in range(2):
            doc.new_page(width=200, height=300)
        xref_page = doc.page_xref(1)
        xref_dests = doc.get_new_xref()
        doc.update_object(
            xref_dests,
            f"<</Names [(fit) [{xref_page} 0 R /Fit] (xyz) [{xref_page} 0 R /XYZ 50 250 0]]>>",
        )
        doc.xref_set_key(doc.pdf_catalog(), "Names", f"<</Dests {xref_dests} 0 R>>")
        for iname, name in enumerate(["xyz", "fit", "missing"]):
            rect = pymupdf.Rect(10, 10 + 30 * iname, 90, 30 + 30 * iname)
            doc[0].insert_link({"kind": pymupdf.LINK_NAMED, "from": rect, "name": name})
        doc.save(path_pdf)


def test_main_keeps_named_links(path_tmp: Path):
    make_named_link_pdf(path_tmp / "doc.pdf")
    main([path_tmp / "doc.pdf", path_tmp / "doc.pdf", path_tmp / "out.pdf"])
    with pymupdf.open(path_tmp / "out.pdf") as dst:
        links = [
            [(link["kind"], link["page"], tuple(link["to"])) for link in page.get_links()]
            for page in dst
        ]
    goto = pymupdf.LINK_GOTO
    assert links == [
        [(goto, 1, (50.0, 50.0)), (goto, 1, (0.0, 0.0))],
        [],
        [(goto, 3, (50.0, 50.0)), (goto, 3, (0.0, 0.0))],
        [],
    ]


def test_main_reproducible(path_tmp: Path):
    make_linked_pdf(path_tmp / "doc.pdf")
    main([path_tmp / "doc.pdf", path_tmp / "out1.pdf", "--insert-blank"])
    main([path_tmp / "doc.pdf", path_tmp / "out2.pdf", "--insert-blank"])
    assert (path_tmp / "out1.pdf").read_bytes() == (path_tmp / "out2.pdf").read_bytes()
