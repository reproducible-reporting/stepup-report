# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Convert an SVG figure to PDF or PNG with Inkscape."""

import argparse
import shlex
import sys
from collections.abc import Iterator, Sequence

from stepup.core.api import amend, getenv
from stepup.core.exceptions import ReportedError, StepUpError
from stepup.core.extapi import (
    check_in_step,
    check_input_file,
    check_positive_int,
    console_script,
    filter_dependencies,
    prepare_output_file,
    report_write_error,
    run_subprocess,
    write_step_info,
)
from stepup.core.path import Path, check_extension, lower_extension, make_path_out, to_slash

from .arguments import amend_program, check_inkscape_args, split_args
from .hrefs import href_to_local_path
from .svg_elements import iter_svg_elements
from .tool_env import INKSCAPE_ENV_VARS

__all__ = ("main",)


@console_script("sr-convert-inkscape")
def main(argv: Sequence[str] | None = None) -> None:
    """Run the `sr-convert-inkscape` console script."""
    args = parse_args(argv)
    check_input_file(args.svg, "svg")
    if args.info is not None:
        check_in_step("--info")
    prepare_output_file(args.path_out)

    path_out = args.path_out
    extension = lower_extension(path_out)
    if args.inkscape is None:
        args.inkscape = getenv("STEPUP_REPORT_INKSCAPE", "inkscape")
    inp_paths = filter_dependencies(search_svg_deps(args.svg))
    amend(inp=inp_paths, env=INKSCAPE_ENV_VARS)
    # SELF_CALL=x works around an Inkscape bug that was observed up to Inkscape 1.4.4,
    # when multiple Inkscape processes are running in parallel.
    # See https://gitlab.com/inkscape/inkscape/-/work_items/4716
    # Inkscape 1.4.4 writes the extension of the export type in lower case,
    # e.g. `fig.png` for `--export-filename=fig.PNG`,
    # so the output is renamed to the spelling that the step declares.
    path_export = Path(path_out.stripext() + extension)
    words = [
        "SELF_CALL=x",
        amend_program(args.inkscape),
        args.svg,
        *args.inkscape_args,
    ]
    if args.resolution is not None:
        words.append(f"--export-dpi={args.resolution}")
    words += [
        f"--export-filename={path_export}",
        f"--export-type={extension[1:]}",
    ]
    # Inkscape 1.4.4 exits with 0 without writing when it cannot write the exported file.
    # Without the removal, an output of an earlier run would pass for a new one.
    for path in (path_out, path_export):
        with report_write_error(path):
            path.remove_p()
    run_subprocess(shlex.join(words))
    if not path_export.is_file():
        raise ReportedError(f"{args.inkscape} succeeded without writing {path_out}.")
    if path_export != path_out:
        path_export.replace(path_out)
    if args.info is not None:
        write_step_info(args.info)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse and check the command-line arguments of `sr-convert-inkscape`.

    Returns
    -------
    args
        The arguments, with the output file derived from `dest` in `path_out`
        and the words of `--inkscape-args` in `inkscape_args`, split like a shell command.
    """
    parser = argparse.ArgumentParser(
        prog="sr-convert-inkscape",
        description="Convert an SVG figure to PDF or PNG with Inkscape.",
    )
    parser.add_argument("svg", type=Path, help="The input SVG file.")
    parser.add_argument(
        "dest",
        nargs="?",
        type=to_slash,
        help="Output destination: omitted, a directory with a trailing slash, or a file. "
        "When omitted, the output is written next to the SVG file, with the extension .pdf. "
        "When it is a directory, the output has the name of the SVG file, with the extension .pdf. "
        "A file must have the extension .pdf or .png, which selects the output format.",
    )
    parser.add_argument(
        "--resolution",
        type=int,
        help="The resolution in dots per inch of the PNG output, "
        "and of filtered objects that are rasterized in the PDF output. "
        "When omitted, Inkscape uses its own default, 96 dpi as of Inkscape 1.4.",
    )
    parser.add_argument(
        "--inkscape",
        help="The Inkscape executable, looked up in PATH unless it contains a slash. "
        "A relative path with a slash is an input of the step. "
        "The default is ${STEPUP_REPORT_INKSCAPE}, or inkscape when the variable is not set.",
    )
    parser.add_argument(
        "--inkscape-args",
        metavar="ARGS",
        default="",
        help="Additional arguments for Inkscape, split like a shell command, "
        "e.g. --inkscape-args=-T to convert text to paths. "
        "The resolution is set with --resolution instead, "
        "so --export-dpi and -d are not allowed. "
        "A value that starts with a dash must be given as --inkscape-args=ARGS.",
    )
    parser.add_argument(
        "--info",
        metavar="PATH",
        type=Path,
        help="Write a step info file with the dependencies of the step, "
        "including the images in the SVG file, useful for archiving. "
        "Only possible in a step of StepUp.",
    )
    args = parser.parse_args(argv)
    try:
        check_extension(args.svg, ".svg", "svg")
        args.path_out = make_path_out(
            args.svg, args.dest, ".pdf", [".png"], reject_existing_dir=True
        )
        check_positive_int(args.resolution, "--resolution")
        args.inkscape_args = split_args(args.inkscape_args, "--inkscape-args")
        check_inkscape_args(args.inkscape_args, "--inkscape-args")
        if args.info is not None:
            check_extension(args.info, ".json", "--info")
    except StepUpError as exc:
        parser.error(str(exc))
    return args


def search_svg_deps(src: str) -> list[Path]:
    """Search implicit dependencies in SVG files, specifically (recursively) included images.

    Parameters
    ----------
    src
        The SVG file to scan.

    Returns
    -------
    paths
        The local files, without duplicates, in the order of their first occurrence.
        A relative reference is resolved against the directory of the SVG file that contains it.
        A reference that starts with `/` is an absolute path.
        An SVG file that does not exist is included, but not scanned.

    Raises
    ------
    ReportedError
        When an SVG file cannot be read or parsed.
    """
    implicit = []
    path_src = Path(src).normpath()
    seen = {path_src}
    todo = [path_src]
    idep = 0
    while idep < len(todo):
        path_svg = todo[idep]
        for href in iter_svg_image_hrefs(path_svg):
            # Inkscape 1.4 resolves a reference against the `file:` URL of the SVG file.
            local = href_to_local_path(href, site_root_is_file=True)
            if local is not None:
                # Without normalization, a cycle would produce ever longer spellings of a path.
                path = (path_svg.parent / local).normpath()
                if path in seen:
                    continue
                seen.add(path)
                implicit.append(path)
                # A missing SVG file is not scanned, but it is still listed,
                # so that StepUp defers the step until another step has built it.
                if lower_extension(path) == ".svg" and path.exists():
                    todo.append(path)
        idep += 1
    return implicit


def iter_svg_image_hrefs(path_svg: str) -> Iterator[str]:
    """Iterate over the references of the `<image>` elements in an SVG file.

    Parameters
    ----------
    path_svg
        The SVG file to scan.

    Yields
    ------
    href
        The value of the `href` attribute, or of `xlink:href` when `href` is absent.

    Raises
    ------
    ReportedError
        When the file cannot be read or parsed.
    """
    for tag, elem, _ in iter_svg_elements(path_svg):
        if tag == "image":
            for key in "href", "{http://www.w3.org/1999/xlink}href":
                href = elem.attrib.get(key)
                if href is not None:
                    yield href
                    break


if __name__ == "__main__":
    sys.exit(main())
