# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Remove the parts of a PDF that make the output of the PDF tools irreproducible."""

import pymupdf

__all__ = ("save_scrubbed", "scrub")


def scrub(doc: pymupdf.Document):
    """Remove metadata, thumbnails, JavaScript and annotation responses from a PDF document.

    Unlike `pymupdf.Document.scrub()` with its default arguments,
    this keeps the content of the document:
    links, hidden text (e.g. an OCR layer), embedded and attached files,
    the values of form fields, redaction annotations and the page content streams.

    Parameters
    ----------
    doc
        The document to scrub in place.
    """
    doc.scrub(
        attached_files=False,
        clean_pages=False,
        embedded_files=False,
        hidden_text=False,
        javascript=True,
        metadata=True,
        redactions=False,
        remove_links=False,
        reset_fields=False,
        reset_responses=True,
        thumbnails=True,
        xml_metadata=True,
    )


def save_scrubbed(doc: pymupdf.Document, path_pdf: str):
    """Scrub a PDF document and save it, such that the same input gives the same bytes.

    Parameters
    ----------
    doc
        The document to scrub in place and save.
    path_pdf
        The output PDF file.
    """
    doc.xref_set_key(-1, "ID", "null")
    scrub(doc)
    doc.save(path_pdf, garbage=4, deflate=True, no_new_id=True)
