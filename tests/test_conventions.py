# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Tests for coding conventions that ruff cannot express.

See the `__all__` section in `CLAUDE.md` for the convention these tests enforce.
"""

from stepup.core.pytest import ConventionTests


class TestConventions(ConventionTests):
    package = "stepup.report"
    # Each of these names a program, which is looked up in PATH unless it is given as a path.
    # It is not a file in the workflow, so the long names of path arguments do not apply.
    api_exceptions = (
        "compile_latex.bibtex",
        "compile_latex.latex",
        "compile_tectonic.tectonic",
        "compile_typst.typst",
        "convert_inkscape.inkscape",
        "convert_weasyprint.weasyprint",
        "diff_latex.latexdiff",
    )
