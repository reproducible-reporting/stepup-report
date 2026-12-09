# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Utilities shared by several unit test modules."""

import contextlib

import pymupdf


@contextlib.contextmanager
def local_file(contents, filename, tmpdir):
    """Change to a temporary directory and create a file with given contents."""
    with contextlib.chdir(tmpdir):
        with open(filename, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(contents)
        yield


HIDDEN_TEXT = "Invisible OCR layer"
URI = "https://example.com/"


def make_linked_pdf(path_pdf):
    """Write a three-page PDF with links and invisible text.

    Page 1 has a link to page 3, page 2 has a link to `URI`,
    and page 3 has the invisible text `HIDDEN_TEXT` (render mode 3).
    Each page also shows its number as visible text.
    """
    with pymupdf.open() as doc:
        for ipage in range(3):
            page = doc.new_page(width=200, height=200)
            page.insert_text((20, 40), f"Page {ipage + 1}")
        doc[0].insert_link(
            {"kind": pymupdf.LINK_GOTO, "from": pymupdf.Rect(10, 10, 90, 50), "page": 2}
        )
        doc[1].insert_link(
            {"kind": pymupdf.LINK_URI, "from": pymupdf.Rect(10, 10, 90, 50), "uri": URI}
        )
        doc[2].insert_text((20, 100), HIDDEN_TEXT, render_mode=3)
        doc.save(path_pdf)


def summarize_links(doc) -> list[list[tuple]]:
    """List the kind and target of the links on each page of a document.

    Returns
    -------
    links
        For each page, a list of `(kind, target)` tuples,
        where `target` is the page index of a GoTo link and the URI of a URI link.
    """
    result = []
    for page in doc:
        page_links = []
        for link in page.get_links():
            if link["kind"] == pymupdf.LINK_GOTO:
                page_links.append((link["kind"], link["page"]))
            else:
                page_links.append((link["kind"], link.get("uri")))
        result.append(page_links)
    return result
