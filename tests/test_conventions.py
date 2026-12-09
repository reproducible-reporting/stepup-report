# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Tests for coding conventions that ruff cannot express.

See the `__all__` section in `CLAUDE.md` for one of the conventions that `ConventionTests` enforces.
"""

from inspect import Parameter, signature

import pytest

from stepup.core.pytest import ConventionTests
from stepup.report import api


class TestConventions(ConventionTests):
    package = "stepup.report"
    # Paths in LaTeX source keep a backslash that starts a macro, see `latex_paths.py`.
    native_path_modules = ("latex_paths.py",)
    # Each of these names a program, which is looked up in PATH unless it is given as a path.
    # It is not a file in the workflow, so the long names of path arguments do not apply.
    api_exceptions = (
        "compile_latex.bibtex",
        "compile_latex.latex",
        "compile_tectonic.tectonic",
        "compile_typst.typst",
        "convert_inkscape.inkscape",
        "diff_latex.latexdiff",
    )


@pytest.mark.parametrize("api_name", api.__all__)
def test_api_positional_only_inputs(api_name: str):
    """The input paths are positional-only, `dest` is not, and all other arguments are keyword-only.

    The names of the input paths are then not part of the interface,
    so they can be renamed when a function accepts another file type.
    """
    wrong = [
        parameter.name
        for parameter in signature(getattr(api, api_name)).parameters.values()
        if parameter.kind
        not in (
            (Parameter.POSITIONAL_OR_KEYWORD,)
            if parameter.name == "dest"
            else (Parameter.POSITIONAL_ONLY, Parameter.KEYWORD_ONLY)
        )
    ]
    assert not wrong, f"Arguments of {api_name}() of the wrong kind: {wrong}"
