# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Checks and defaults shared by the API functions and the console scripts.

This module does not import slow packages such as PyMuPDF,
so that it does not slow down a plan that uses StepUp Report.
"""

import math
import os
import shlex
from collections.abc import Collection, Mapping
from typing import Any

from stepup.core.api import getenv
from stepup.core.exceptions import ConfigError, StepUpError
from stepup.core.path import (
    Path,
    StrPath,
    coerce_path,
    coerce_str,
    lower_extension,
    make_path_out,
)

__all__ = (
    "DEFAULT_MAXREP",
    "check_non_negative",
    "check_positive",
    "check_raster_args",
    "check_sysinp",
    "format_sysinp",
    "getenv_split_args",
    "has_page_placeholder",
    "make_path_out_flat",
    "split_args",
)


DEFAULT_MAXREP = 5
"""The default maximum number of repetitions of the LaTeX command."""

PAGE_PLACEHOLDERS = ("{p}", "{0p}", "{t}")
"""Placeholders in the output path of a document, to write one file for each page.

Typst defines them for SVG and PNG output, and `sr-raster-pdf` follows it for PNG output:
`{p}` is the page number, starting from 1,
`{0p}` is the page number padded with zeros to the width of the number of pages,
and `{t}` is the number of pages.
"""


def check_positive(value: int | None, name: str):
    """Check that an optional integer argument is strictly positive.

    Parameters
    ----------
    value
        The value of the argument, or `None` for the default.
    name
        The name of the argument, used in the error message.

    Raises
    ------
    StepUpError
        When `value` is not strictly positive.
    """
    if value is not None and value <= 0:
        raise StepUpError(f"`{name}` must be strictly positive, got {value!r}.")


def check_non_negative(value: float | None, name: str):
    """Check that an optional number is finite and zero or positive.

    These are the values accepted by
    [`non_negative_float()`][stepup.core.converters.non_negative_float],
    so that an argument and its environment variable have the same range.

    Parameters
    ----------
    value
        The value of the argument, or `None` for the default.
    name
        The name of the argument, used in the error message.

    Raises
    ------
    StepUpError
        When `value` is negative or not finite.
    """
    if value is not None and not (math.isfinite(value) and value >= 0):
        raise StepUpError(f"`{name}` must be finite and non-negative, got {value!r}.")


def split_args(args: str | Collection[str], name: str) -> Collection[str]:
    """Get the extra arguments for an executable as separate words.

    Parameters
    ----------
    args
        A string, which is split like a shell command,
        or a collection in which each item is one argument.
    name
        The name of the argument or the option, used in the error message.

    Returns
    -------
    words
        One item for each argument of the executable.

    Raises
    ------
    StepUpError
        When `args` is a string that cannot be split like a shell command.
    """
    if not isinstance(args, str):
        return args
    try:
        return shlex.split(args)
    except ValueError as exc:
        raise StepUpError(f"Cannot split `{name}` like a shell command ({exc}): {args!r}") from exc


def getenv_split_args(name: str, default: Collection[str] = ()) -> Collection[str]:
    """Get the extra arguments for an executable from an environment variable of a step.

    The variable is added to the `env_deps` of the calling step.

    Parameters
    ----------
    name
        The name of the environment variable, whose value is split like a shell command.
    default
        The arguments used when the variable is not set, one item for each argument.

    Returns
    -------
    words
        One item for each argument of the executable.

    Raises
    ------
    ConfigError
        When the value cannot be split like a shell command.
    """
    value = getenv(name)
    if value is None:
        return default
    try:
        return shlex.split(value)
    except ValueError as exc:
        raise ConfigError(f"Cannot split {name} like a shell command ({exc}): {value!r}") from exc


def check_raster_args(path_out: StrPath, resolution: int | None, quality: int | None):
    """Check the arguments of the rasterization of a PDF.

    Parameters
    ----------
    path_out
        The output file, whose extension selects the output format.
    resolution
        The resolution in dots per inch, or `None` for the default.
    quality
        The JPEG quality, or `None` for the default.

    Raises
    ------
    StepUpError
        When `resolution` or `quality` is not strictly positive,
        or when `quality` is given for PNG output.
    """
    check_positive(resolution, "resolution")
    if quality is not None and lower_extension(path_out) == ".png":
        raise StepUpError("`quality` cannot be used with PNG output.")
    check_positive(quality, "quality")


def check_sysinp(key: Any, value: str, name: str):
    """Check that Typst receives a key and a value of `--input key=value` unchanged.

    Typst 0.15 splits the pair at the first `=`
    and strips leading and trailing whitespace from the key and the value.
    It requires a non-empty key, but not an identifier,
    because a document can read any key with `sys.inputs.at("key")`.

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
        or when `key` or `value` starts or ends with whitespace.
    """
    if not isinstance(key, str) or key == "":
        raise StepUpError(f"A key of `{name}` must be a non-empty string, got {key!r}.")
    if "=" in key:
        raise StepUpError(f"A key of `{name}` cannot contain '=', got {key!r}.")
    if key.strip() != key:
        raise StepUpError(f"A key of `{name}` cannot start or end with whitespace, got {key!r}.")
    if value.strip() != value:
        raise StepUpError(
            f"A value of `{name}` cannot start or end with whitespace, got {value!r} for {key!r}."
        )


def format_sysinp(sysinp: Mapping[str, str | int | float | StrPath] | None) -> list[str]:
    """Check the inputs of a Typst document and format them as words of a command.

    Parameters
    ----------
    sysinp
        A mapping from keys to values of type `str`, `int`, `float`,
        `path.Path` or `os.PathLike`, or `None` for no inputs.
        Each pair must pass `check_sysinp()`.

    Returns
    -------
    words
        One shell-quoted `key=value` word for each pair, in the order of the mapping,
        which `sr-compile-typst --sysinp` accepts.
        The list is empty when `sysinp` is `None` or empty.

    Raises
    ------
    StepUpError
        When `sysinp` is not a mapping,
        when a value has an unsupported type,
        or when a pair would not reach Typst unchanged.
    """
    if sysinp is None:
        return []
    if not isinstance(sysinp, Mapping):
        raise StepUpError(f"`sysinp` must be a mapping, got {type(sysinp).__name__}.")
    words = []
    for key, val in sysinp.items():
        if not isinstance(val, str | int | float | os.PathLike):
            raise StepUpError(
                "A value of `sysinp` must be a str, int, float or path, "
                f"got {type(val).__name__} for {key!r}."
            )
        val_str = coerce_str(val) if isinstance(val, Path | os.PathLike) else str(val)
        check_sysinp(key, val_str, "sysinp")
        words.append(f"{shlex.quote(key)}={shlex.quote(val_str)}")
    return words


def has_page_placeholder(path_out: str) -> bool:
    """Tell whether an output path contains one of the `PAGE_PLACEHOLDERS`.

    The names of the files written to such a path are only known when the step runs.
    """
    return any(placeholder in path_out for placeholder in PAGE_PLACEHOLDERS)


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
        In a directory, the output has the name of `path_tex`.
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
