# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Put multiple pages per sheet using a fixed layout."""

import argparse
import sys
from collections.abc import Sequence

import pymupdf

from stepup.core.converters import non_negative_float, positive_int
from stepup.core.exceptions import ReportedError, StepUpError
from stepup.core.extapi import (
    check_input_file,
    check_non_negative_float,
    check_positive_int,
    console_script,
    convert_env_var,
)
from stepup.core.path import Path, check_extension, make_path_out, to_slash

from .pdf_files import open_pdf, save_scrubbed, scrub

__all__ = ("main",)


@console_script("sr-nup-pdf")
def main(argv: Sequence[str] | None = None) -> None:
    """Run the `sr-nup-pdf` console script."""
    args = parse_args(argv)
    check_input_file(args.pdf, "pdf")
    if args.nrow is None:
        args.nrow = convert_env_var("STEPUP_REPORT_NUP_NROW", "2", positive_int)
    if args.ncol is None:
        args.ncol = convert_env_var("STEPUP_REPORT_NUP_NCOL", "2", positive_int)
    if args.margin is None:
        args.margin = convert_env_var("STEPUP_REPORT_NUP_MARGIN", "10.0", non_negative_float)
    if args.page_format is None:
        args.page_format = convert_env_var(
            "STEPUP_REPORT_NUP_PAGE_FORMAT", "A4-L", known_page_format
        )
    nup_pdf(args.pdf, args.path_out, args.nrow, args.ncol, args.margin, args.page_format)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse and check the command-line arguments of `sr-nup-pdf`.

    Returns
    -------
    args
        The arguments, with the output file derived from `dest` in `path_out`.
    """
    parser = argparse.ArgumentParser(
        prog="sr-nup-pdf", description="Put multiple pages per sheet using a fixed layout."
    )
    parser.add_argument("pdf", type=Path, help="The PDF file whose pages are combined.")
    parser.add_argument(
        "dest",
        type=to_slash,
        help="Output destination: a directory with a trailing slash, or a file. "
        "When it is a directory, the output has the name of the input PDF. "
        "A file must have the extension .pdf.",
    )
    parser.add_argument(
        "--nrow",
        help="The number of rows on each output sheet. "
        "The default is ${STEPUP_REPORT_NUP_NROW}, or 2 when the variable is not set.",
        type=int,
    )
    parser.add_argument(
        "--ncol",
        help="The number of columns on each output sheet. "
        "The default is ${STEPUP_REPORT_NUP_NCOL}, or 2 when the variable is not set.",
        type=int,
    )
    parser.add_argument(
        "--margin",
        help="The margin in mm between the pages on each output sheet "
        "and at the edges of the sheet. "
        "The pages keep their aspect ratio, so the margin can be larger in one direction. "
        "The default is ${STEPUP_REPORT_NUP_MARGIN}, or 10.0 when the variable is not set.",
        type=float,
    )
    parser.add_argument(
        "--page-format",
        help="The output page format, e.g. A4 or letter, "
        "optionally followed by -L for landscape or -P for portrait. "
        "The default is ${STEPUP_REPORT_NUP_PAGE_FORMAT}, or A4-L when the variable is not set.",
    )
    args = parser.parse_args(argv)
    try:
        check_extension(args.pdf, ".pdf", "pdf")
        args.path_out = make_path_out(args.pdf, args.dest, ".pdf", reject_existing_dir=True)
        check_positive_int(args.nrow, "--nrow")
        check_positive_int(args.ncol, "--ncol")
        check_non_negative_float(args.margin, "--margin")
        if args.page_format is not None:
            try:
                known_page_format(args.page_format)
            except StepUpError:
                raise StepUpError(
                    "`--page-format` must be a page format known to PyMuPDF, "
                    "such as A4 or letter, optionally followed by -L or -P, "
                    f"got {args.page_format!r}."
                ) from None
    except StepUpError as exc:
        parser.error(str(exc))
    return args


def known_page_format(value: str) -> str:
    """Check that a page format is known to PyMuPDF.

    Parameters
    ----------
    value
        The name of the page format, e.g. `A4` or `letter`,
        optionally followed by `-L` for landscape or `-P` for portrait, in any case.

    Returns
    -------
    page_format
        The unchanged `value`.

    Raises
    ------
    StepUpError
        When PyMuPDF does not know the page format.
    """
    if pymupdf.paper_size(value)[0] < 0:
        raise StepUpError(
            f"unknown page format: {value!r}, expected a name such as A4 or letter, "
            "optionally followed by -L or -P"
        )
    return value


def nup_pdf(
    path_src: str,
    path_dst: str,
    nrow: int,
    ncol: int,
    margin: float,
    page_format: str,
):
    """Put multiple pages in a single page, using a fixed layout.

    Parameters
    ----------
    path_src
        The source PDF filename.
    path_dst
        The destination PDF filename.
    nrow
        The number of rows in the layout.
    ncol
        The number of columns in the layout.
    margin
        The margin and (minimal) spacing between small pages in millimeter.
    page_format
        A string describing the output page size.

    Raises
    ------
    ReportedError
        When the margins leave no room for the pages,
        or when `path_src` is not a PDF file with pages that can be read.
    """
    check_extension(path_src, ".pdf", "path_src")
    check_extension(path_dst, ".pdf", "path_dst")

    nup = nrow * ncol
    unit = 72 / 25.4
    width, height = pymupdf.paper_size(page_format)
    # Spacing between two top-left corners of neighboring panels.
    xshift = (width - margin * unit) / ncol
    yshift = (height - margin * unit) / nrow
    panel_width = xshift / unit - margin
    panel_height = yshift / unit - margin
    if panel_width <= 0 or panel_height <= 0:
        raise ReportedError(
            f"A margin of {margin} mm leaves no room for the pages "
            f"with page format {page_format}, {nrow} rows and {ncol} columns: "
            f"each page would get {panel_width:.1f} mm by {panel_height:.1f} mm."
        )
    margin *= unit

    with open_pdf(path_src) as src, pymupdf.open() as dst:
        # See https://github.com/pymupdf/PyMuPDF/issues/3635
        scrub(src)
        for icoarse in range(0, len(src), nup):
            dst_page = dst.new_page(width=width, height=height)
            for ifine in range(icoarse, min(icoarse + nup, len(src))):
                ioffset = ifine - icoarse
                irow = ioffset // ncol
                icol = ioffset % ncol
                # As of pymupdf-lite 2.1, show_pdf_page() places a page with a /Rotate entry
                # at the wrong size and offset, even with a clip and a rotate argument.
                # An unrotated page is placed correctly, also with a crop box,
                # so the rotation is moved from the (unsaved) source page to the placement.
                src_page = src[ifine]
                rotation = src_page.rotation
                src_page.set_rotation(0)
                dst_page.show_pdf_page(
                    pymupdf.Rect(
                        margin + xshift * icol,
                        margin + yshift * irow,
                        xshift * (icol + 1),
                        yshift * (irow + 1),
                    ),
                    src,
                    ifine,
                    rotate=-rotation,
                )

        save_scrubbed(dst, path_dst)


if __name__ == "__main__":
    sys.exit(main())
