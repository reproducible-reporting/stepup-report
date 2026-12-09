# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Prepare the output files of the console scripts and report errors while writing them.

StepUp creates the directories of the outputs of a step before it runs,
but not when a console script is run by hand,
nor for outputs whose names are only known when the step runs.
"""

import contextlib
from collections.abc import Iterator

from stepup.core.exceptions import ReportedError
from stepup.core.path import Path, StrPath, parent_dir

__all__ = ("prepare_output", "report_write_error")


@contextlib.contextmanager
def report_write_error(path_out: StrPath, *exc_types: type[Exception]) -> Iterator[None]:
    """Turn an error while writing an output file into a `ReportedError`.

    Parameters
    ----------
    path_out
        The output file, which is named in the error message.
    exc_types
        Exception types to report in addition to `OSError`,
        for libraries that raise their own exceptions for I/O errors.

    Raises
    ------
    ReportedError
        When the context raises an `OSError` or one of the `exc_types`.
    """
    try:
        yield
    except (OSError, *exc_types) as exc:
        reason = exc.strerror if isinstance(exc, OSError) and exc.strerror else str(exc)
        raise ReportedError(f"Could not write {path_out}: {reason}") from exc


def prepare_output(path_out: StrPath):
    """Create the directory of an output file, unless it exists.

    Parameters
    ----------
    path_out
        The output file.

    Raises
    ------
    ReportedError
        When the directory cannot be created.
    """
    with report_write_error(path_out):
        Path(parent_dir(path_out)).makedirs_p()
