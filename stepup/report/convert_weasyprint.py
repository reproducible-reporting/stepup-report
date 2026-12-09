# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Convert an HTML document to PDF with WeasyPrint."""

import argparse
import shlex
import sys
from collections.abc import Iterable, Sequence
from urllib.parse import urlsplit
from urllib.request import url2pathname

from stepup.core.api import amend
from stepup.core.exceptions import ReportedError, StepUpError
from stepup.core.extapi import (
    check_in_step,
    check_input_file,
    console_script,
    filter_dependencies,
    write_step_info,
)
from stepup.core.path import Path, check_extension, make_path_out, to_slash

from .arguments import getenv_split_args, split_args
from .output_files import prepare_output
from .tool_env import WEASYPRINT_ENV_VARS

__all__ = ("main",)


INSTALL_URL = "https://reproducible-reporting.github.io/stepup-report/installation/#weasyprint"


@console_script("sr-convert-weasyprint")
def main(argv: Sequence[str] | None = None) -> None:
    """Run the `sr-convert-weasyprint` console script."""
    args = parse_args(argv)
    check_input_file(args.html, "html")
    if args.info is not None:
        check_in_step("--info")
    if args.weasyprint_args is None:
        args.weasyprint_args = getenv_split_args("STEPUP_REPORT_WEASYPRINT_ARGS")
    amend(env=WEASYPRINT_ENV_VARS)
    prepare_output(args.path_out)
    urls = []
    error = None
    try:
        run_weasyprint([*args.weasyprint_args, args.html, args.path_out], urls)
    except ReportedError as exc:
        error = exc
    # The loaded files are only known after the conversion.
    # Amending them also after a failure lets a file that another step has yet to build
    # postpone the step, instead of failing it.
    amend(inp=filter_dependencies(file_urls_to_paths(urls)))
    if error is not None:
        raise error
    if args.info is not None:
        write_step_info(args.info)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse and check the command-line arguments of `sr-convert-weasyprint`.

    Returns
    -------
    args
        The arguments, with the output file derived from `dest` in `path_out`
        and the words of `--weasyprint-args` in `weasyprint_args`, split like a shell command.
    """
    parser = argparse.ArgumentParser(
        prog="sr-convert-weasyprint",
        description="Convert an HTML document to PDF with WeasyPrint. "
        "WeasyPrint must be installed in the same Python environment as StepUp Report. "
        "Every local file that WeasyPrint loads is an input of the step, "
        "except the files given with the --stylesheet or --attachment options of WeasyPrint.",
    )
    parser.add_argument("html", type=Path, help="The input HTML file.")
    parser.add_argument(
        "dest",
        nargs="?",
        type=to_slash,
        help="Output destination: omitted, a directory with a trailing slash, or a file. "
        "When omitted, the output is written next to the HTML file, with the extension .pdf. "
        "When it is a directory, the output has the name of the HTML file, "
        "with the extension .pdf. "
        "A file must have the extension .pdf.",
    )
    parser.add_argument(
        "--weasyprint-args",
        metavar="ARGS",
        help="Additional arguments for WeasyPrint, split like a shell command. "
        "A value that starts with a dash must be given as --weasyprint-args=ARGS. "
        "The default is ${STEPUP_REPORT_WEASYPRINT_ARGS}, "
        "or no additional arguments when the variable is not set.",
    )
    parser.add_argument(
        "--info",
        metavar="PATH",
        type=Path,
        help="Write a step info file with the dependencies of the step, "
        "including the files that WeasyPrint loads, useful for archiving. "
        "Only possible in a step of StepUp.",
    )
    args = parser.parse_args(argv)
    try:
        check_extension(args.html, ".html", "html")
        args.path_out = make_path_out(args.html, args.dest, ".pdf", reject_existing_dir=True)
        if args.weasyprint_args is not None:
            args.weasyprint_args = split_args(args.weasyprint_args, "--weasyprint-args")
        if args.info is not None:
            check_extension(args.info, ".json", "--info")
    except StepUpError as exc:
        parser.error(str(exc))
    return args


def run_weasyprint(argv: list[str], urls: list[str]) -> None:
    """Run the `weasyprint` command in the current process and record the URLs it loads.

    Parameters
    ----------
    argv
        The command-line arguments of `weasyprint`, without the program name.
    urls
        A list to which each URL is appended when WeasyPrint starts to load it,
        so it also receives the URLs that fail to load.
        WeasyPrint opens the files named in `argv` without loading them through a URL,
        e.g. the HTML input and the files of `--stylesheet` and `--attachment`,
        so they are not appended.

    Raises
    ------
    ReportedError
        When WeasyPrint cannot be imported, rejects its arguments or fails.
    """
    # WeasyPrint is an optional dependency, only imported when it is needed.
    try:
        import weasyprint.__main__  # noqa: PLC0415
        import weasyprint.urls  # noqa: PLC0415
    except (ImportError, OSError) as exc:
        # A missing system library, e.g. Pango, raises an `OSError` (observed with WeasyPrint 70.0).
        raise ReportedError(
            f"WeasyPrint cannot be imported: {exc}\n"
            "Install it in the same Python environment as StepUp Report, "
            f"as explained in {INSTALL_URL}"
        ) from exc

    class RecordingHTML(weasyprint.HTML):
        """An HTML document whose URL fetcher appends every URL to `urls`."""

        def __init__(self, *args, url_fetcher, **kwargs):
            fetch = url_fetcher.fetch

            def recording_fetch(url, *fetch_args, **fetch_kwargs):
                urls.append(url)
                return fetch(url, *fetch_args, **fetch_kwargs)

            url_fetcher.fetch = recording_fetch
            super().__init__(*args, url_fetcher=url_fetcher, **kwargs)

    try:
        # `HTML` is an undocumented parameter of `main()`, present in WeasyPrint 69.0 and 70.0.
        weasyprint.__main__.main(argv, HTML=RecordingHTML)
    except SystemExit as exc:
        # The argument parser of WeasyPrint exits after `--help`, `--version` or an error.
        raise ReportedError(
            f"WeasyPrint exited with status {exc.code} before converting, "
            f"so check its arguments: {shlex.join(argv)}"
        ) from None
    except (Exception, weasyprint.urls.FatalURLFetchingError) as exc:
        raise ReportedError(f"WeasyPrint failed: {type(exc).__name__}: {exc}") from exc


def file_urls_to_paths(urls: Iterable[str]) -> list[Path]:
    """Convert the URLs of local files to paths.

    Parameters
    ----------
    urls
        Absolute URLs, e.g. `file:///home/me/fig.png`.

    Returns
    -------
    paths
        The absolute paths of the `file:` URLs of the local host,
        without duplicates, in the order of their first occurrence.
        Other URLs, e.g. `data:` or `https:`, are ignored.
        So are URLs of directories, i.e. with a trailing slash or of an existing directory,
        because a directory cannot be an input of a step.
        WeasyPrint reports its own error when it fails to load them.
    """
    paths = {}
    for url in urls:
        parts = urlsplit(url)
        if (
            parts.scheme == "file"
            and parts.netloc in ("", "localhost")
            and not parts.path.endswith("/")
        ):
            path = Path(url2pathname(parts.path))
            if not path.is_dir():
                paths[path] = None
    return list(paths)


if __name__ == "__main__":
    sys.exit(main())
