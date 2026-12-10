# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Compile a Typst source to PDF, SVG, PNG or HTML.

This wrapper extracts relevant information from a Typst build
to inform StepUp of input files used or needed.

This code has been tested with Typst 0.15.
"""

import argparse
import contextlib
import json
import shlex
import sys
import tempfile
from collections.abc import Sequence

from stepup.core.api import amend, getenv
from stepup.core.exceptions import ReportedError, StepUpError
from stepup.core.extapi import (
    check_in_step,
    check_input_file,
    check_positive_int,
    console_script,
    filter_dependencies,
    prepare_output_file,
    run_subprocess,
    write_step_info,
)
from stepup.core.path import (
    Path,
    check_extension,
    lower_extension,
    make_path_out,
    parent_dir,
    to_slash,
)

from .arguments import (
    amend_program,
    check_format_option,
    check_page_placeholders,
    check_sys_input,
    check_typst_args,
    has_page_placeholder,
    split_args,
)
from .text_files import read_text_generated
from .tool_env import TYPST_ENV_VARS

__all__ = ("main",)


@console_script("sr-compile-typst")
def main(argv: Sequence[str] | None = None) -> None:
    """Run the `sr-compile-typst` console script."""
    args = parse_args(argv)
    check_input_file(args.typ, "typ")
    if args.info is not None:
        check_in_step("--info")

    extension = lower_extension(args.path_out)

    if args.typst is None:
        args.typst = getenv("STEPUP_REPORT_TYPST", "typst")
    # With both file names given, Typst rejects a file name in the extra arguments,
    # instead of writing the output to it.
    typst_args = [amend_program(args.typst), "compile", args.typ, args.path_out]
    root = args.root
    keyvals = list(args.sys_inputs)
    if len(args.sys_input_paths) > 0:
        root, origin = get_typst_root(args.root, args.typ)
        for key, path in args.sys_input_paths.items():
            root_path = make_root_path(path, root)
            if root_path is None:
                raise StepUpError(
                    f"The path {path} of `--sys-input-path` {key!r} is outside "
                    f"the project root of Typst: {root} ({origin})."
                )
            keyvals.append(f"{key}={root_path}")
    if root is not None:
        # An inferred root is passed explicitly,
        # so that Typst resolves the paths against the root used to make them relative.
        typst_args.append(f"--root={root}")
    if extension == ".png":
        if args.resolution is None:
            args.resolution = 144
        typst_args.append(f"--ppi={args.resolution}")
    elif extension == ".html":
        typst_args.append("--features=html")
    for keyval in keyvals:
        typst_args.append("--input")
        typst_args.append(keyval)

    prepare_output_file(args.path_out)

    with contextlib.ExitStack() as stack:
        if args.keep_deps:
            # Remove any existing make-deps output from a previous run.
            path_deps = args.typ.with_suffix(".deps.json")
            path_deps.remove_p()
            amend(out=path_deps)
        else:
            # Use a temporary file for the make-deps output.
            path_deps = Path(stack.enter_context(tempfile.TemporaryDirectory())) / "typst.deps.json"
        typst_args.extend(["--deps", path_deps, "--deps-format", "json"])
        # The extra arguments come last, so that a `--` in them only affects their own words.
        typst_args.extend(args.typst_args)

        amend(env=TYPST_ENV_VARS)
        cp = run_subprocess(shlex.join(typst_args), check=False)
        sys.stdout.write(cp.stdout)
        if path_deps.is_file():
            depinfo = json.loads(read_text_generated(path_deps))
            inp_paths = depinfo["inputs"]
            out_paths = depinfo.get("outputs") or []
        else:
            print(f"Dependency file not created: {path_deps}.", file=sys.stderr)
            out_paths = []
            inp_paths = []

    sys.stderr.write(cp.stderr)
    inp_paths = filter_dependencies(inp_paths)
    amend(inp=inp_paths)

    # Placeholders in the output path expand to several files,
    # whose names are only known after the compilation.
    if has_page_placeholder(args.path_out):
        amend(out=out_paths)

    if cp.returncode != 0:
        raise ReportedError(f"{args.typst} failed with exit status {cp.returncode}.")

    if args.info is not None:
        write_step_info(args.info, exclude=[path_deps] if args.keep_deps else [])


def get_typst_root(root: Path | None, path_typ: Path) -> tuple[Path, str]:
    """Determine the project root of Typst in the same way as Typst 0.15.

    Parameters
    ----------
    root
        The value of `--root`, or `None` when it is not given.
    path_typ
        The main Typst source file.

    Returns
    -------
    root
        The project root, relative to the current directory unless absolute.
    origin
        A description of where the root comes from, for error messages.

    Raises
    ------
    StepUpError
        When `${TYPST_ROOT}` is used and empty, which Typst 0.15 rejects.
    """
    if root is not None:
        return root, "from `--root`"
    # Typst does not substitute variables in `TYPST_ROOT`, so it is read as a plain string.
    env_root = getenv("TYPST_ROOT")
    if env_root == "":
        raise StepUpError("The environment variable `TYPST_ROOT` must not be empty.")
    if env_root is not None:
        return Path(env_root), "from `${TYPST_ROOT}`"
    return Path(parent_dir(path_typ)), "the directory of the Typst source"


def make_root_path(path: Path, root: Path) -> str | None:
    """Write a path in the form that Typst resolves relative to the project root.

    The paths are compared without resolving symbolic links,
    because Typst 0.15 checks lexically whether a path is inside the project root.

    Parameters
    ----------
    path
        The path to convert, relative to the current directory unless absolute.
    root
        The project root of Typst, relative to the current directory unless absolute.

    Returns
    -------
    root_path
        The path relative to `root`, starting with `/`,
        or `None` when `path` is not inside `root`.
    """
    relpath = path.relpath(root)
    # On Windows, the relative path to another drive is absolute.
    if relpath.isabs() or relpath == ".." or relpath.startswith("../"):
        return None
    return f"/{relpath}"


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse and check the command-line arguments of `sr-compile-typst`.

    Returns
    -------
    args
        The arguments, with the output file derived from `dest` in `path_out`,
        the pairs of `--sys-input-path` in `sys_input_paths`, a dictionary from keys to paths,
        and the words of `--typst-args` in `typst_args`, split like a shell command.
    """
    parser = argparse.ArgumentParser(
        prog="sr-compile-typst",
        description="Compile a Typst source to PDF, SVG, PNG or HTML.",
    )
    parser.add_argument("typ", type=Path, help="The main Typst source file.")
    parser.add_argument(
        "dest",
        nargs="?",
        type=to_slash,
        help="Output destination: omitted, a directory with a trailing slash, or a file. "
        "When omitted, the output is written next to the Typst source, with the extension .pdf. "
        "When it is a directory, the output has the name of the Typst source, "
        "with the extension .pdf. "
        "A file must have the extension .pdf, .svg, .png or .html, "
        "which selects the output format. "
        "The name of an SVG or PNG file may contain the page placeholders {p}, {0p} and {t}, "
        "and it must contain {p} or {0p} when the document has more than one page.",
    )
    parser.add_argument(
        "--root",
        metavar="PATH",
        type=Path,
        help="The project root of Typst, "
        "against which Typst resolves paths that start with a slash. "
        "It must contain the Typst source. "
        "The default is ${TYPST_ROOT}, "
        "or the directory of the Typst source when the variable is not set.",
    )
    parser.add_argument(
        "--sys-input",
        nargs="+",
        action="extend",
        dest="sys_inputs",
        metavar="KEY=VALUE",
        default=[],
        help="Inputs that are passed to Typst with --input KEY=VALUE, "
        "which the document reads from sys.inputs. "
        "This option takes one or more pairs and can be repeated. "
        "KEY must not be empty or start with a dash, "
        "and neither KEY nor VALUE may start or end with whitespace.",
    )
    parser.add_argument(
        "--sys-input-path",
        nargs="+",
        action="extend",
        dest="sys_input_paths",
        metavar="KEY=PATH",
        default=[],
        help="Inputs that are paths of files, passed to Typst with --input KEY=/PATH, "
        "where /PATH is PATH relative to the project root of Typst, see --root. "
        "When this option is given, the project root is also passed to Typst explicitly. "
        "PATH is relative to the current directory and must be inside the project root. "
        "This option takes one or more pairs and can be repeated. "
        "The rules of --sys-input apply, and KEY may not also appear in --sys-input.",
    )
    parser.add_argument(
        "--resolution",
        type=int,
        help="The resolution of the bitmap in dots per inch. "
        "The default is 144. "
        "Only allowed for PNG output, because it has no effect on the other formats.",
    )
    parser.add_argument(
        "--typst",
        help="The Typst executable, looked up in PATH unless it contains a slash. "
        "A relative path with a slash is an input of the step. "
        "The default is ${STEPUP_REPORT_TYPST}, or typst when the variable is not set.",
    )
    parser.add_argument(
        "--keep-deps",
        help="Keep the dependency file after the compilation, "
        "next to the source with the extension .deps.json, "
        "instead of a temporary file that is removed after it is processed. "
        "This option is meant for debugging.",
        action="store_true",
        default=False,
    )
    parser.add_argument(
        "--typst-args",
        metavar="ARGS",
        default="",
        help="Additional arguments for Typst, split like a shell command. "
        "The options that sr-compile-typst sets itself are not allowed: "
        "--root, --ppi (use --resolution), --format and -f (the format follows from dest), "
        "--deps and --deps-format. "
        "A value that starts with a dash must be given as --typst-args=ARGS.",
    )
    parser.add_argument(
        "--info",
        metavar="PATH",
        type=Path,
        help="Write a step info file with the dependencies of the step, "
        "except for a kept dependency file, useful for archiving. "
        "Only possible in a step of StepUp.",
    )
    args = parser.parse_args(argv)
    try:
        check_extension(args.typ, ".typ", "typ")
        args.path_out = make_path_out(
            args.typ, args.dest, ".pdf", [".svg", ".png", ".html"], reject_existing_dir=True
        )
        check_page_placeholders(args.path_out, [".svg", ".png"], "dest")
        check_positive_int(args.resolution, "--resolution")
        check_format_option(args.resolution, args.path_out, ".png", "--resolution")
        keys = set()
        for keyval in args.sys_inputs:
            key, sep, value = keyval.partition("=")
            if sep == "":
                raise StepUpError(f"`--sys-input` must be KEY=VALUE, got {keyval!r}.")
            check_sys_input(key, value, "--sys-input")
            keys.add(key)
        sys_input_paths = {}
        for keyval in args.sys_input_paths:
            key, sep, value = keyval.partition("=")
            if sep == "":
                raise StepUpError(f"`--sys-input-path` must be KEY=PATH, got {keyval!r}.")
            check_sys_input(key, value, "--sys-input-path")
            if key in keys:
                raise StepUpError(
                    f"The key {key!r} appears in both `--sys-input` and `--sys-input-path`."
                )
            sys_input_paths[key] = Path(value)
        args.sys_input_paths = sys_input_paths
        args.typst_args = split_args(args.typst_args, "--typst-args")
        check_typst_args(args.typst_args, "--typst-args")
        if args.info is not None:
            check_extension(args.info, ".json", "--info")
    except StepUpError as exc:
        parser.error(str(exc))
    return args


if __name__ == "__main__":
    sys.exit(main())
