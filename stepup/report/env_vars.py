# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""The `STEPUP_REPORT_*` environment variables of StepUp Report.

They are registered with StepUp Core through the `stepup.env_vars` entry point,
so that `stepup config` lists them and checks the values of those that are parsed.
"""

import shlex

from stepup.core.converters import boolean, non_negative_float, positive_int
from stepup.core.env_vars import EnvVarInfo, EnvVarRegistry

from .converters import css_files, jpeg_quality, latex_args, latex_maxrep

__all__ = ("env_vars",)


# Programs, configuration files and other values that are used as they are.
_PLAIN = (
    "STEPUP_REPORT_BIBTEX",
    "STEPUP_REPORT_INKSCAPE",
    "STEPUP_REPORT_LATEX",
    "STEPUP_REPORT_LATEXDIFF",
    "STEPUP_REPORT_TECTONIC",
    "STEPUP_REPORT_TYPST",
    "STEPUP_REPORT_WEASYPRINT",
)

# Extra command-line arguments, split like a POSIX shell would.
_ARGS = (
    "STEPUP_REPORT_INKSCAPE_PDF_ARGS",
    "STEPUP_REPORT_INKSCAPE_PNG_ARGS",
    "STEPUP_REPORT_LATEXDIFF_ARGS",
    "STEPUP_REPORT_TECTONIC_ARGS",
    "STEPUP_REPORT_TYPST_ARGS",
    "STEPUP_REPORT_WEASYPRINT_ARGS",
)

_BOOLEAN = (
    "STEPUP_REPORT_TECTONIC_KEEP_DEPS",
    "STEPUP_REPORT_TYPST_KEEP_DEPS",
)

_POSITIVE_INT = (
    "STEPUP_REPORT_NUP_NCOL",
    "STEPUP_REPORT_NUP_NROW",
    "STEPUP_REPORT_RASTER_RESOLUTION",
    "STEPUP_REPORT_TYPST_RESOLUTION",
)


def env_vars() -> EnvVarRegistry:
    """Return the environment variables of StepUp Report."""
    infos = {name: EnvVarInfo(secret=False) for name in _PLAIN}
    infos.update({name: EnvVarInfo(secret=False, validator=shlex.split) for name in _ARGS})
    infos.update({name: EnvVarInfo(secret=False, validator=boolean) for name in _BOOLEAN})
    infos.update({name: EnvVarInfo(secret=False, validator=positive_int) for name in _POSITIVE_INT})
    infos["STEPUP_REPORT_RASTER_QUALITY"] = EnvVarInfo(secret=False, validator=jpeg_quality)
    infos["STEPUP_REPORT_LATEX_ARGS"] = EnvVarInfo(secret=False, validator=latex_args)
    infos["STEPUP_REPORT_LATEX_MAXREP"] = EnvVarInfo(secret=False, validator=latex_maxrep)
    infos["STEPUP_REPORT_MARKDOWN_CSS"] = EnvVarInfo(secret=False, validator=css_files)
    infos["STEPUP_REPORT_NUP_MARGIN"] = EnvVarInfo(secret=False, validator=non_negative_float)
    # `sr-nup-pdf` checks the page format with PyMuPDF,
    # which is too slow to import for `stepup config`.
    infos["STEPUP_REPORT_NUP_PAGE_FORMAT"] = EnvVarInfo(secret=False)
    return EnvVarRegistry("StepUp Report", infos)
