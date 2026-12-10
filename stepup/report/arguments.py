# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Checks and defaults of arguments, shared by the API functions and the console scripts.

This module does not import slow packages such as PyMuPDF,
so that it does not slow down a plan that uses StepUp Report.
"""

import os
import shlex
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from collections.abc import Set as AbstractSet
from typing import Any

from stepup.core.api import amend, subs_env_vars
from stepup.core.exceptions import PathError, StepUpError
from stepup.core.extapi import check_positive_int
from stepup.core.path import (
    Path,
    StrPath,
    check_extension,
    coerce_path,
    coerce_str,
    lower_extension,
    make_path_out,
    parent_dir,
)

from .converters import is_url, latex_args

__all__ = (
    "CITATION_EXTENSIONS",
    "amend_program",
    "check_css_path",
    "check_dest_dir",
    "check_format_option",
    "check_inkscape_args",
    "check_jpeg_quality",
    "check_latex_args",
    "check_latex_max_runs",
    "check_ordered_paths",
    "check_page_placeholders",
    "check_sys_input",
    "check_typst_args",
    "format_sys_input_paths",
    "format_sys_inputs",
    "has_page_placeholder",
    "make_path_out_flat",
    "quote_program",
    "split_args",
)


CITATION_EXTENSIONS = (".aux",)
"""The extensions of the files from which `sr-sanitize-bibtex` reads the citations of a document.

The extension selects the format of the file:

- `.aux`: the aux file of LaTeX, see `parse_aux()` in `stepup.report.sanitize_bibtex`.
"""


JPEG_QUALITY_MAX = 100
"""The highest JPEG quality, above which PyMuPDF writes the same bytes."""

LATEX_MAX_RUNS_MIN = 2
"""The lowest maximum number of LaTeX runs.

`sr-compile-latex` removes the aux file before the first run,
and detects convergence by comparing the aux files of two consecutive runs.
"""


PAGE_PLACEHOLDERS = ("{p}", "{0p}", "{t}")
"""Placeholders in the output path of a document, to write one file for each page.

Typst defines them for SVG and PNG output, and `sr-rasterize-pdf` follows it for PNG output:
`{p}` is the page number, starting from 1,
`{0p}` is the page number padded with zeros to the width of the number of pages,
and `{t}` is the number of pages.
"""

TYPST_REASON_DEPS = "sr-compile-typst writes the dependency file to detect the inputs"

REJECTED_TYPST_OPTIONS = (
    ("--root", None, "the project root is set with `{root}`"),
    ("--ppi", None, "the resolution is set with `{resolution}`"),
    ("--format", "-f", "the output format follows from the extension of `dest`"),
    ("--deps", None, TYPST_REASON_DEPS),
    ("--deps-format", None, TYPST_REASON_DEPS),
)
"""The options of Typst that `check_typst_args()` rejects, with their short form and the reason.

The placeholders `{root}` and `{resolution}` in a reason
stand for the name of the argument or the option that replaces the rejected one.
"""


def split_args(args: str | Sequence[str], name: str) -> Sequence[str]:
    """Get the extra arguments for an executable as separate words.

    Parameters
    ----------
    args
        A string, which is split like a shell command,
        or a sequence of strings, e.g. a list, in which each item is one argument.
    name
        The name of the argument or the option, used in the error message.

    Returns
    -------
    words
        One item for each argument of the executable.

    Raises
    ------
    StepUpError
        When `args` is neither a string nor a sequence of strings,
        e.g. a set, whose order is not reproducible,
        or when `args` is a string that cannot be split like a shell command.
    """
    expected = f"`{name}` must be a string or a sequence of strings"
    if not isinstance(args, str):
        if not isinstance(args, Sequence) or isinstance(args, bytes | bytearray):
            raise StepUpError(f"{expected}, got {type(args).__name__}.")
        for arg in args:
            if not isinstance(arg, str):
                raise StepUpError(f"{expected}, got an item of type {type(arg).__name__}: {arg!r}.")
        return args
    try:
        return shlex.split(args)
    except ValueError as exc:
        raise StepUpError(f"Cannot split `{name}` like a shell command ({exc}): {args!r}") from exc


def check_sys_input(key: Any, value: str, name: str):
    """Check that Typst receives a key and a value of `--input key=value` unchanged.

    Typst 0.15 splits the pair at the first `=`
    and strips leading and trailing whitespace from the key and the value.
    It requires a non-empty key, but not an identifier,
    because a document can read any key with `sys.inputs.at("key")`.
    A key may not start with `-`,
    because `sr-compile-typst` would read the pair as an option
    instead of a value of `--sys-input` or `--sys-input-path`.

    Parameters
    ----------
    key
        The key of the input.
    value
        The value of the input, as it appears on the command line.
    name
        The name of the argument or the option, used in the error message.

    Raises
    ------
    StepUpError
        When `key` is not a non-empty string,
        when `key` contains `=`,
        when `key` starts with `-`,
        or when `key` or `value` starts or ends with whitespace.
    """
    if not isinstance(key, str) or key == "":
        raise StepUpError(f"A key of `{name}` must be a non-empty string, got {key!r}.")
    if "=" in key:
        raise StepUpError(f"A key of `{name}` cannot contain '=', got {key!r}.")
    if key.startswith("-"):
        raise StepUpError(f"A key of `{name}` cannot start with '-', got {key!r}.")
    if key.strip() != key:
        raise StepUpError(f"A key of `{name}` cannot start or end with whitespace, got {key!r}.")
    if value.strip() != value:
        raise StepUpError(
            f"A value of `{name}` cannot start or end with whitespace, got {value!r} for {key!r}."
        )


def format_sys_inputs(sys_inputs: Mapping[str, str | int | float] | None) -> str:
    """Check the inputs of a Typst document and format them as the values of `--sys-input`.

    Parameters
    ----------
    sys_inputs
        A mapping from keys to values of type `str`, `int` or `float`, or `None` for no inputs.
        Subclasses of these types, e.g. `bool` or `path.Path`, are not accepted.
        Each pair must pass `check_sys_input()`.

    Returns
    -------
    sys_inputs_quoted
        One `key=value` word for each pair, in the order of the mapping, joined with spaces,
        which `sr-compile-typst --sys-input` accepts.
        The key and the value of each word are already shell-quoted,
        so the string can be embedded in a command as it is.
        The string is empty when `sys_inputs` is `None` or empty.

    Raises
    ------
    StepUpError
        When `sys_inputs` is not a mapping,
        when a value has an unsupported type,
        or when a pair would not reach Typst unchanged.
    """
    if sys_inputs is None:
        return ""
    if not isinstance(sys_inputs, Mapping):
        raise StepUpError(f"`sys_inputs` must be a mapping, got {type(sys_inputs).__name__}.")
    words = []
    for key, val in sys_inputs.items():
        # The path classes of StepUp Core subclass `str`, so `isinstance()` cannot exclude them.
        if type(val) not in (str, int, float):
            message = (
                "A value of `sys_inputs` must be a str, int or float, "
                f"got {type(val).__name__} for {key!r}."
            )
            if isinstance(val, str | os.PathLike):
                message += " Pass a path in `sys_input_paths` instead."
            raise StepUpError(message)
        val_str = str(val)
        check_sys_input(key, val_str, "sys_inputs")
        words.append(f"{shlex.quote(key)}={shlex.quote(val_str)}")
    return " ".join(words)


def format_sys_input_paths(
    sys_input_paths: Mapping[str, StrPath] | None,
    sys_inputs: Mapping[str, Any] | None,
    subs_env: Callable[[StrPath, StrPath], Path],
    workdir: StrPath,
) -> tuple[list[Path], str]:
    """Check the paths of a Typst document and format them as the values of `--sys-input-path`.

    Parameters
    ----------
    sys_input_paths
        A mapping from keys to paths of files relative to `workdir`, or `None` for no paths.
        Each pair must pass `check_sys_input()` after the substitution of environment variables.
    sys_inputs
        The other inputs of the document, already checked with `format_sys_inputs()`,
        whose keys may not appear in `sys_input_paths`.
    subs_env
        The substitutor of environment variables in paths, yielded by `subs_env_vars()`,
        which records the variables that are used.
    workdir
        The working directory of the step, relative to the current working directory.

    Returns
    -------
    paths
        The paths after the substitution of environment variables, in the order of the mapping.
    sys_input_paths_quoted
        One `key=path` word for each pair, in the order of the mapping, joined with spaces,
        which `sr-compile-typst --sys-input-path` accepts.
        The key and the path of each word are already shell-quoted,
        so the string can be embedded in a command as it is.
        The string is empty when `sys_input_paths` is `None` or empty.

    Raises
    ------
    PathError
        When a path is a directory.
    StepUpError
        When `sys_input_paths` is not a mapping,
        when a value is not a path,
        when a pair would not reach Typst unchanged,
        or when a key also appears in `sys_inputs`.
    """
    if sys_input_paths is None:
        return [], ""
    if not isinstance(sys_input_paths, Mapping):
        raise StepUpError(
            f"`sys_input_paths` must be a mapping, got {type(sys_input_paths).__name__}."
        )
    workdir = coerce_path(workdir)
    paths = []
    words = []
    for key, path in sys_input_paths.items():
        if not isinstance(path, str | os.PathLike):
            raise StepUpError(
                "A value of `sys_input_paths` must be a path, "
                f"got {type(path).__name__} for {key!r}."
            )
        su_path = subs_env(path, workdir)
        check_sys_input(key, str(su_path), "sys_input_paths")
        if sys_inputs is not None and key in sys_inputs:
            raise StepUpError(
                f"The key {key!r} appears in both `sys_inputs` and `sys_input_paths`."
            )
        # A directory cannot be an input of a step in StepUp.
        if su_path.endswith("/") or (workdir / su_path).is_dir():
            raise PathError(
                f"`sys_input_paths` must not contain a directory, got {su_path} for {key!r}."
            )
        paths.append(su_path)
        words.append(f"{shlex.quote(key)}={shlex.quote(su_path)}")
    return paths, " ".join(words)


def check_ordered_paths(paths: StrPath | Iterable[StrPath] | None, name: str):
    """Raise a `StepUpError` when a list of paths whose order matters is a set.

    Parameters
    ----------
    paths
        One path, an iterable of paths, or `None`.
    name
        The name of the argument or the option, used in the error message.

    Raises
    ------
    StepUpError
        When `paths` is a set, whose order is not reproducible.
    """
    if isinstance(paths, AbstractSet):
        raise StepUpError(
            f"`{name}` must be ordered, got a {type(paths).__name__}: use a list or a tuple."
        )


def check_css_path(path: StrPath, name: str):
    """Check that a path is a local CSS file, i.e. not a URL and with the extension `.css`.

    Parameters
    ----------
    path
        The path to check.
    name
        The name of the argument or the option, used in the error message.

    Raises
    ------
    PathError
        When `path` is a URL, see [`is_url()`][stepup.report.converters.is_url],
        or when it does not have the extension `.css`.
    """
    if is_url(str(path)):
        raise PathError(f"`{name}` must contain local files, not URLs, got {path}.")
    check_extension(path, ".css", name)


def check_jpeg_quality(value: Any, name: str):
    """Check that an optional argument is a JPEG quality, an integer from 1 to 100.

    Parameters
    ----------
    value
        The value of the argument, or `None` for the default.
    name
        The name of the argument or the option, used in the error message.

    Raises
    ------
    StepUpError
        When `value` is not `None` and not an integer from 1 to 100,
        e.g. a float or a boolean.
    """
    check_positive_int(value, name)
    if value is not None and value > JPEG_QUALITY_MAX:
        raise StepUpError(f"`{name}` must be at most {JPEG_QUALITY_MAX}, got {value!r}.")


def check_latex_max_runs(value: Any, name: str):
    """Check that an optional argument is a maximum number of LaTeX runs, an integer of at least 2.

    A `bool` is rejected, for the reason given in `check_positive_int()` of StepUp Core.

    Parameters
    ----------
    value
        The value of the argument, or `None` for the default.
    name
        The name of the argument or the option, used in the error message.

    Raises
    ------
    StepUpError
        When `value` is not `None` and not an integer of at least 2,
        e.g. a float or a boolean.
    """
    if value is None:
        return
    if isinstance(value, bool) or not isinstance(value, int) or value < LATEX_MAX_RUNS_MIN:
        raise StepUpError(
            f"`{name}` must be an integer of at least {LATEX_MAX_RUNS_MIN}, got {value!r}."
        )


def check_latex_args(words: Sequence[str], name: str):
    """Check that extra arguments of LaTeX contain no options that conflict with `sr-compile-latex`.

    Parameters
    ----------
    words
        The extra arguments, one item for each argument.
    name
        The name of the argument, the option or the variable, used in the error message.

    Raises
    ------
    StepUpError
        When `words` contains an option that `sr-compile-latex` does not allow,
        see [`latex_args()`][stepup.report.converters.latex_args].
    """
    try:
        latex_args(words)
    except StepUpError as exc:
        raise StepUpError(f"`{name}` {exc}.") from exc


def check_inkscape_args(words: Sequence[str], name: str):
    """Check that extra arguments of Inkscape do not set the resolution.

    The resolution has its own argument, `resolution` or `--resolution`,
    so `--export-dpi` and its short form `-d` are rejected.
    The spellings that Inkscape 1.4 accepts are covered:
    `--export-dpi` with or without `=` and its value,
    and `-d` alone or grouped with other short options, e.g. `-Td`.
    Inkscape 1.4 does not accept abbreviations of long options,
    nor a value in the same word as `-d`.
    The words after `--` are file names and are not checked.

    Parameters
    ----------
    words
        The extra arguments, one item for each argument.
    name
        The name of the argument or the option, used in the error message.
        When it starts with `--`, the error message refers to the option `--resolution`,
        and otherwise to the argument `resolution`.

    Raises
    ------
    StepUpError
        When `words` contains `--export-dpi` or `-d`.
    """
    resolution = "--resolution" if name.startswith("--") else "resolution"
    for word in words:
        if word == "--":
            break
        is_long = word == "--export-dpi" or word.startswith("--export-dpi=")
        is_short = len(word) > 1 and word[0] == "-" and word[1:].isalpha() and "d" in word[1:]
        if is_long or is_short:
            raise StepUpError(
                f"`{name}` must not contain {word!r}, "
                f"because the resolution is set with `{resolution}`."
            )


def check_typst_args(words: Sequence[str], name: str):
    """Check that extra arguments of Typst contain no options that `sr-compile-typst` sets.

    The options are listed in `REJECTED_TYPST_OPTIONS`.
    The spellings that Typst 0.15.1 accepts are covered:
    a long option with or without `=` and its value,
    and `-f` alone or with its value in the same word, e.g. `-fsvg` or `-f=svg`.
    Typst 0.15.1 does not accept abbreviations of long options.
    Words after `--` are checked too, although Typst reads them as file names:
    `sr-compile-typst` gives both the input and the output file,
    so Typst rejects any further file name and an earlier error loses nothing.

    Parameters
    ----------
    words
        The extra arguments, one item for each argument.
    name
        The name of the argument or the option, used in the error message.
        When it starts with `--`, the error message refers to the options `--root` and
        `--resolution`, and otherwise to the arguments `path_root` and `resolution`.

    Raises
    ------
    StepUpError
        When `words` contains one of the `REJECTED_TYPST_OPTIONS`.
    """
    cli = name.startswith("--")
    replacements = {
        "root": "--root" if cli else "path_root",
        "resolution": "--resolution" if cli else "resolution",
    }
    for word in words:
        for long, short, reason in REJECTED_TYPST_OPTIONS:
            is_long = word == long or word.startswith(f"{long}=")
            is_short = short is not None and word.startswith(short)
            if is_long or is_short:
                raise StepUpError(
                    f"`{name}` must not contain {word!r}, because {reason.format(**replacements)}."
                )


def quote_program(program: StrPath, name: str) -> str:
    """Shell-quote a program for the command of a step, keeping its spelling.

    Environment variables in `program` are not substituted
    and its path is not normalized,
    so that [`amend_program()`][stepup.report.arguments.amend_program]
    receives the program as it was written when the step runs.

    Parameters
    ----------
    program
        A program name, looked up in `PATH`, an absolute path, or a local executable.
    name
        The name of the argument, used in the error message.

    Returns
    -------
    program_quoted
        The program, shell-quoted, ready to be embedded in a command.

    Raises
    ------
    StepUpError
        When `program` is empty.
    """
    program = coerce_str(program)
    if program == "":
        raise StepUpError(f"`{name}` cannot be empty.")
    return shlex.quote(program)


def amend_program(program: str, workdir: StrPath = ".") -> str:
    """Substitute and declare the dependencies of a program, and spell it for another directory.

    Environment variables in `program` are substituted first,
    with `${HERE}` and `${ROOT}` computed for the current working directory,
    and the variables are amended as environment dependencies of the step.
    A program is a local executable when it contains a `/` and is not an absolute path,
    which is the rule that `run()` in StepUp Core applies to the first word of its command.
    Such a program is relative to the current working directory,
    and it is amended as an input of the step.

    Parameters
    ----------
    program
        A program name, looked up in `PATH`, an absolute path, or a local executable.
    workdir
        The working directory of the subprocess that runs the program,
        relative to the current working directory.

    Returns
    -------
    program
        A local executable relative to `workdir`, with a `./` prefix when it has no `/`,
        so that it is not looked up in `PATH`.
        Other programs are returned after the substitution.

    Raises
    ------
    StepUpError
        When `program` is empty.
    EnvVarError
        When `program` contains invalid shell variable identifiers,
        or references an environment variable that is not defined.
    InputNotFoundError
        When the local executable is not available yet.
        Let this exception propagate, as explained in `amend()` of StepUp Core.
    """
    if program == "":
        raise StepUpError("The program cannot be empty.")
    with subs_env_vars() as subs_env:
        su_program = subs_env(program)
    if su_program.isabs():
        return su_program
    # The substitution also normalizes the program, which removes every `/` from e.g. `bin/../x`.
    # A `/` in the program as written still marks it as a local executable.
    if "/" not in program and "/" not in su_program:
        return su_program
    path_program = su_program.normpath()
    amend(inp=path_program)
    rel_program = path_program.relpath(workdir)
    return rel_program if "/" in rel_program else f"./{rel_program}"


def check_dest_dir(dest: StrPath | None, name: str = "dest"):
    """Raise a `PathError` when an output destination is neither `None` nor a directory.

    Parameters
    ----------
    dest
        The output destination, which must be `None` or a directory with a trailing slash.
    name
        The name of the argument or the option that holds `dest`, used in the error message.

    Raises
    ------
    PathError
        When `dest` is not `None` and has no trailing slash.
    """
    if dest is None:
        return
    dest = coerce_str(dest)
    if not dest.endswith("/"):
        raise PathError(f"`{name}` must be a directory with a trailing slash, got {dest}.")


def has_page_placeholder(path_out: str) -> bool:
    """Tell whether an output path contains one of the `PAGE_PLACEHOLDERS`.

    The names of the files written to such a path are only known when the step runs.
    """
    return any(placeholder in path_out for placeholder in PAGE_PLACEHOLDERS)


def check_page_placeholders(path_out: str, extensions: Collection[str], name: str):
    """Raise a `PathError` when page placeholders are misplaced in an output path.

    Parameters
    ----------
    path_out
        The output file to check.
    extensions
        The extensions in lower case, e.g. `.png`,
        of the output files whose name may contain page placeholders.
    name
        The name of the argument or the option, used in the error message.

    Raises
    ------
    PathError
        When `path_out` contains one of the `PAGE_PLACEHOLDERS`
        but has none of the `extensions`,
        or when the directory part of `path_out` contains one of them.
    """
    if has_page_placeholder(parent_dir(path_out)):
        raise PathError(
            f"`{name}` may only contain page placeholders in the name of the file, "
            f"not in its directory, got {path_out}."
        )
    if has_page_placeholder(path_out) and lower_extension(path_out) not in extensions:
        expected = " or ".join(f"`{extension}`" for extension in extensions)
        raise PathError(
            f"`{name}` may only contain page placeholders "
            f"when it has the extension {expected}, got {path_out}."
        )


def check_format_option(value: Any, path_out: str, extension: str, name: str):
    """Raise a `StepUpError` when an argument is given that has no effect on the output format.

    Parameters
    ----------
    value
        The value of the argument, or `None` for the default.
    path_out
        The output file, whose extension selects the output format.
    extension
        The extension in lower case, e.g. `.png`,
        of the output format to which the argument applies.
    name
        The name of the argument or the option, used in the error message.

    Raises
    ------
    StepUpError
        When `value` is not `None` and `path_out` does not have the `extension`,
        compared case-insensitively.
    """
    if value is not None and lower_extension(path_out) != extension:
        raise StepUpError(
            f"`{name}` only applies to {extension[1:].upper()} output, got {path_out}."
        )


def make_path_out_flat(
    path_tex: StrPath, dest: StrPath | None, *, reject_existing_dir: bool = False
) -> Path:
    """Derive the output file of a flattened LaTeX source from its destination.

    Parameters
    ----------
    path_tex
        The main LaTeX source, whose extension is `.tex`, in any case.
    dest
        Output destination: `None`, a directory with a trailing slash, or a file.
        When `None`, the output is `{stem}-flat.tex` next to `path_tex`.
        When `dest` is a directory, the output has the name of `path_tex`.
    reject_existing_dir
        When `True`, reject a `dest` without a trailing slash that is an existing directory,
        see [`make_path_out()`][stepup.core.path.make_path_out].

    Returns
    -------
    path_out
        The output file.

    Raises
    ------
    PathError
        When `dest` is a file without the extension `.tex`,
        when the output is `path_tex` itself,
        or when `reject_existing_dir` is `True` and `dest` is an existing directory
        without a trailing slash.
    """
    if dest is None:
        # `make_path_out()` cannot derive this name, because its default output is `path_tex`.
        path_tex = coerce_path(path_tex)
        return Path(f"{path_tex[:-4]}-flat.tex")
    return make_path_out(path_tex, dest, ".tex", reject_existing_dir=reject_existing_dir)
