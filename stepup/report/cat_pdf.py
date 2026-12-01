# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Concatenate multiple PDFs into a single document, optionally inserting blank pages."""

import argparse
import sys
from collections.abc import Sequence

import pymupdf

from stepup.core.exceptions import PathError
from stepup.core.extapi import check_input_file, console_script
from stepup.core.path import Path, check_extension, to_slash

from .arguments import check_dest_not_input

__all__ = ("main",)


@console_script("sr-cat-pdf")
def main(argv: Sequence[str] | None = None) -> None:
    """Run the `sr-cat-pdf` console script."""
    args = parse_args(argv)
    for path_pdf in args.pdfs:
        check_input_file(path_pdf, "pdfs")
    cat_pdf(args.pdfs, args.dest, args.insert_blank)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse and check the command-line arguments of `sr-cat-pdf`."""
    parser = argparse.ArgumentParser(
        prog="sr-cat-pdf", description="Concatenate the pages of multiple PDFs into one document."
    )
    parser.add_argument("pdfs", nargs="+", type=Path, help="The PDF files to concatenate.")
    parser.add_argument(
        "dest", type=to_slash, help="The output file, which must have the extension .pdf."
    )
    parser.add_argument(
        "--insert-blank",
        help="Insert a blank page after a PDF with an odd number of pages. "
        "The last page of each PDF is used to determine the size of the added blank page.",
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
        The last page of each PDF is used to determine the size of the added blank page.
    """
    for path_src in paths_src:
        check_extension(path_src, ".pdf", "paths_src")
    check_extension(path_dst, ".pdf", "path_dst")
    dst = pymupdf.open()

    for path_src in paths_src:
        src = pymupdf.open(path_src)
        # See https://github.com/pymupdf/PyMuPDF/issues/3635
        src.scrub()
        dst.insert_pdf(src)
        if insert_blank and src.page_count % 2 == 1:
            last_page = src[-1]
            dst.insert_page(-1, width=last_page.rect.width, height=last_page.rect.height)
        src.close()

    # Strip metadata for reproducibility and save
    dst.set_metadata({})
    dst.del_xml_metadata()
    dst.xref_set_key(-1, "ID", "null")
    dst.scrub()
    dst.save(path_dst, garbage=4, deflate=True, no_new_id=True)

    dst.close()


if __name__ == "__main__":
    sys.exit(main())
