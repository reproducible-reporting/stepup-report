# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Script to insert a notes page after every page of a PDF file."""

import argparse
import sys
from collections.abc import Sequence

import pymupdf

from stepup.core.exceptions import PathError
from stepup.core.extapi import check_input_file, console_script
from stepup.core.path import Path, check_dest_not_input, check_extension, make_path_out, to_slash

__all__ = ("main",)


@console_script("sr-add-notes-pdf")
def main(argv: Sequence[str] | None = None) -> None:
    """Run the `sr-add-notes-pdf` console script."""
    args = parse_args(argv)
    check_input_file(args.pdf, "pdf")
    check_input_file(args.notes, "notes")
    add_notes_pdf(args.pdf, args.notes, args.path_out)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse and check the command-line arguments of `sr-add-notes-pdf`.

    Returns
    -------
    args
        The arguments, with the output file derived from `dest` in `path_out`.
    """
    parser = argparse.ArgumentParser(
        prog="sr-add-notes-pdf",
        description="Insert a notes page after every page of a PDF file.",
    )
    parser.add_argument("pdf", type=Path, help="The PDF file to which notes pages are added.")
    parser.add_argument(
        "notes",
        type=Path,
        help="A PDF file with one or more notes pages, "
        "which are inserted in turn, one after every page of the input PDF.",
    )
    parser.add_argument(
        "dest",
        type=to_slash,
        help="Output destination: a directory with a trailing slash, or a file. "
        "When it is a directory, the output has the name of the input PDF. "
        "A file must have the extension .pdf.",
    )
    args = parser.parse_args(argv)
    try:
        check_extension(args.pdf, ".pdf", "pdf")
        check_extension(args.notes, ".pdf", "notes")
        args.path_out = make_path_out(args.pdf, args.dest, ".pdf", reject_existing_dir=True)
        check_dest_not_input([args.notes], args.path_out)
    except PathError as exc:
        parser.error(str(exc))
    return args


def add_notes_pdf(path_src: str, path_notes: str, path_dst: str):
    """Insert a notes page after every page of a PDF file.

    Parameters
    ----------
    path_src
        The original PDF file without notes pages.
    path_notes
        A PDF file with one or more notes pages.
        Its pages are inserted in turn, one after every page of `path_src`,
        and they are repeated when there are fewer notes pages than original pages.
    path_dst
        The output PDF file.
    """
    check_extension(path_src, ".pdf", "path_src")
    check_extension(path_notes, ".pdf", "path_notes")
    check_extension(path_dst, ".pdf", "path_dst")
    src = pymupdf.open(path_src)
    # See https://github.com/pymupdf/PyMuPDF/issues/3635
    src.scrub()
    notes = pymupdf.open(path_notes)

    # Create the combined PDF
    dst = pymupdf.open()
    for isrc in range(len(src)):
        final = isrc == len(src) - 1
        dst.insert_pdf(src, from_page=isrc, to_page=isrc, final=final)
        inotes = isrc % len(notes)
        dst.insert_pdf(notes, from_page=inotes, to_page=inotes, final=final)

    # Strip metadata for reproducibility and save
    dst.set_metadata({})
    dst.del_xml_metadata()
    dst.xref_set_key(-1, "ID", "null")
    dst.scrub()
    dst.save(path_dst, garbage=4, deflate=True, no_new_id=True)

    dst.close()
    src.close()
    notes.close()


if __name__ == "__main__":
    sys.exit(main())
