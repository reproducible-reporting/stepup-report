# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Concatenate the pages of multiple PDFs into one document."""

import argparse
import sys
from collections.abc import Sequence

import pymupdf

from stepup.core.exceptions import PathError
from stepup.core.extapi import check_input_file, console_script, prepare_output_file
from stepup.core.path import Path, check_dest_not_input, check_extension, to_slash

from .pdf_files import open_pdf, save_scrubbed, scrub

__all__ = ("main",)


@console_script("sr-cat-pdf")
def main(argv: Sequence[str] | None = None) -> None:
    """Run the `sr-cat-pdf` console script."""
    args = parse_args(argv)
    for path_pdf in args.pdfs:
        check_input_file(path_pdf, "pdfs")
    prepare_output_file(args.dest)
    cat_pdf(args.pdfs, args.dest, args.insert_blank)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse and check the command-line arguments of `sr-cat-pdf`."""
    parser = argparse.ArgumentParser(
        prog="sr-cat-pdf", description="Concatenate the pages of multiple PDFs into one document."
    )
    parser.add_argument("pdfs", nargs="+", type=Path, help="The PDF files to concatenate.")
    parser.add_argument(
        "dest", type=to_slash, help="Output destination: a file with the extension .pdf."
    )
    parser.add_argument(
        "--insert-blank",
        help="Insert a blank page after a PDF with an odd number of pages. "
        "The last page of each PDF determines the size of the blank page after it.",
        default=False,
        action="store_true",
    )
    args = parser.parse_args(argv)
    try:
        for path_pdf in args.pdfs:
            check_extension(path_pdf, ".pdf", "pdfs")
        check_extension(args.dest, ".pdf", "dest")
        check_dest_not_input(args.pdfs, args.dest)
    except PathError as exc:
        parser.error(str(exc))
    return args


def cat_pdf(
    paths_src: list[str],
    path_dst: str,
    insert_blank: bool,
):
    """Concatenate PDFs into a single document.

    Parameters
    ----------
    paths_src
        The source PDF filenames, in the order they are concatenated.
    path_dst
        The destination PDF filename.
    insert_blank
        Insert a blank page after a PDF with an odd number of pages.
        The last page of each PDF determines the size of the blank page after it.

    Notes
    -----
    The links are kept, including internal links to named destinations,
    which LaTeX (hyperref) and Typst write for cross-references and citations.
    Such a link becomes an explicit link to its target page in the concatenated PDF.
    """
    for path_src in paths_src:
        check_extension(path_src, ".pdf", "paths_src")
    check_extension(path_dst, ".pdf", "path_dst")
    with pymupdf.open() as dst:
        for path_src in paths_src:
            with open_pdf(path_src) as src:
                # See https://github.com/pymupdf/PyMuPDF/issues/3635
                scrub(src)
                _make_named_links_explicit(src)
                dst.insert_pdf(src)
                if insert_blank and src.page_count % 2 == 1:
                    last_page = src[-1]
                    dst.insert_page(-1, width=last_page.rect.width, height=last_page.rect.height)
        save_scrubbed(dst, path_dst)


def _make_named_links_explicit(doc: pymupdf.Document):
    """Turn links to resolved named destinations into GoTo links, in place.

    `pymupdf.Document.insert_pdf()` drops links to named destinations (observed with PyMuPDF 2.1),
    but it keeps GoTo links and remaps their target pages.
    Links to names that cannot be resolved to a page are left unchanged.

    Parameters
    ----------
    doc
        The document whose links are rewritten.
    """
    for page in doc:
        for link in page.get_links():
            if link["kind"] != pymupdf.LINK_NAMED or link.get("page", -1) < 0:
                continue
            target = doc[link["page"]]
            # The target point of a named link is in PDF coordinates,
            # while `update_link()` expects the target of a GoTo link in PyMuPDF coordinates.
            x, y = link.get("to", (0.0, 0.0))
            to = pymupdf.Point(x, y) * target.transformation_matrix
            if y == 0:
                # PyMuPDF reports a missing top coordinate, e.g. of a /Fit destination, as 0,
                # i.e. the bottom edge of the page, which is never a useful target.
                to.y = 0
            link["kind"] = pymupdf.LINK_GOTO
            link["to"] = to
            page.update_link(link)


if __name__ == "__main__":
    sys.exit(main())
