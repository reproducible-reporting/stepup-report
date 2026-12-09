# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
r"""Parsing of the aux files written by LaTeX."""

__all__ = ("parse_aux_argument",)


def parse_aux_argument(command: str, line: str) -> str | None:
    r"""Return the argument of a line `\command{argument}` in an aux file.

    Lines with nested braces are not supported, and they are reported and skipped.

    Returns
    -------
    argument
        The text between the braces,
        or `None` when the line does not start with `\command{` or cannot be parsed.
    """
    if not line.startswith(rf"\{command}{{"):
        return None
    if not (line.endswith("}\n") and line.count("{") == 1 and line.count("}") == 1):
        print("    🤕 Cannot parse aux line:", line.strip())
        return None
    return line[line.find("{") + 1 : -2]
