# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Open PDF files and save them reproducibly."""

import contextlib
from collections.abc import Iterator

import pymupdf

from stepup.core.exceptions import ReportedError
from stepup.core.path import StrPath

from .output_files import prepare_output, report_write_error

__all__ = ("open_pdf", "save_scrubbed", "scrub")


@contextlib.contextmanager
def open_pdf(path: StrPath) -> Iterator[pymupdf.Document]:
    """Open a PDF file with at least one page, and close it when the context exits.

    Parameters
    ----------
    path
        The PDF file to open.

    Yields
    ------
    doc
        The opened document.

    Raises
    ------
    ReportedError
        When the file is not a PDF that PyMuPDF can read,
        when it is damaged, when it is protected with a password, or when it has no pages.
        A file that MuPDF repairs while opening it counts as damaged,
        including one with only a wrong cross-reference table.
    """
    try:
        doc = pymupdf.open(path, filetype="pdf")
    except pymupdf.EmptyFileError as exc:
        raise ReportedError(f"The file {str(path)!r} is empty, expected a PDF file.") from exc
    except pymupdf.FileDataError as exc:
        raise ReportedError(f"The file {str(path)!r} is not a PDF file that can be read.") from exc
    with doc:
        # MuPDF repairs a damaged file while opening it,
        # but the repaired document may still refer to missing objects,
        # which only fail later and not always with an exception.
        # A file with only a wrong xref table is also marked as repaired.
        # It is rejected too, because the flag does not tell the two cases apart.
        if doc.is_repaired:
            raise ReportedError(
                f"The PDF file {str(path)!r} is damaged. "
                "Repair it, e.g. with 'mutool clean in.pdf out.pdf' or 'qpdf in.pdf out.pdf',"
                " and check the result."
            )
        if doc.needs_pass:
            raise ReportedError(f"The PDF file {str(path)!r} is protected with a password.")
        if doc.page_count == 0:
            raise ReportedError(f"The PDF file {str(path)!r} has no pages.")
        yield doc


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
        The output PDF file, whose directory is created if needed.

    Raises
    ------
    ReportedError
        When the file cannot be written.
    """
    doc.xref_set_key(-1, "ID", "null")
    scrub(doc)
    prepare_output(path_pdf)
    with report_write_error(path_pdf, pymupdf.mupdf.FzErrorSystem):
        doc.save(path_pdf, garbage=4, deflate=True, no_new_id=True)
