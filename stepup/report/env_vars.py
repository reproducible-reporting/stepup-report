# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""The `STEPUP_REPORT_*` environment variables of StepUp Report.

They are registered with StepUp Core through the `stepup.env_vars` entry point,
so that `stepup config` lists them and checks the values of those that are parsed.
"""

from stepup.core.env_vars import EnvVarInfo, EnvVarRegistry

__all__ = ("env_vars",)


# All variables choose a program, which is used as it is.
_PROGRAMS = (
    "STEPUP_REPORT_BIBTEX",
    "STEPUP_REPORT_INKSCAPE",
    "STEPUP_REPORT_LATEX",
    "STEPUP_REPORT_LATEXDIFF",
    "STEPUP_REPORT_TECTONIC",
    "STEPUP_REPORT_TYPST",
)


def env_vars() -> EnvVarRegistry:
    """Return the environment variables of StepUp Report."""
    infos = {name: EnvVarInfo(secret=False) for name in _PROGRAMS}
    return EnvVarRegistry("StepUp Report", infos)
