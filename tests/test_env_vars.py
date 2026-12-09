# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Tests for stepup.report.env_vars."""

from stepup.core.path import Path
from stepup.core.pytest import EnvVarTests, run_stepup_config


class TestEnvVars(EnvVarTests):
    package = "stepup.report"
    title = "StepUp Report"
    # `convert_inkscape` builds these names from the extension of the output file.
    dynamic_names = frozenset(
        {"STEPUP_REPORT_INKSCAPE_PDF_ARGS", "STEPUP_REPORT_INKSCAPE_PNG_ARGS"}
    )


def test_stepup_config(path_tmp: Path):
    env = {
        "STEPUP_REPORT_NUP_MARGIN": "0",
        "STEPUP_REPORT_TYPST_KEEP_DEPS": "yes",
        "STEPUP_REPORTER_SOCKET": "socket",
    }
    cp = run_stepup_config(path_tmp, env)
    assert cp.returncode == 0, cp.stdout + cp.stderr
    assert (
        "# StepUp Report environment variables:\n"
        '#   STEPUP_REPORT_NUP_MARGIN = "0"\n'
        '#   STEPUP_REPORT_TYPST_KEEP_DEPS = "yes"\n'
    ) in cp.stdout
    assert "ERROR" not in cp.stdout
    assert "not prefixed" not in cp.stdout


def test_stepup_config_invalid(path_tmp: Path):
    env = {
        "STEPUP_REPORT_LATEX_ARGS": "-interaction=nonstopmode",
        "STEPUP_REPORT_LATEX_MAXREP": "1",
        "STEPUP_REPORT_MARKDOWN_CSS": "style.txt",
        "STEPUP_REPORT_NUP_NROW": "0",
        "STEPUP_REPORT_RASTER_QUALITY": "101",
        "STEPUP_REPORT_TECTONIC_ARGS": "'unbalanced",
        "STEPUP_REPORT_TYPST_KEEP_DEPS": "maybe",
    }
    cp = run_stepup_config(path_tmp, env)
    assert cp.returncode != 0
    assert '#   STEPUP_REPORT_LATEX_ARGS = "-interaction=nonstopmode"  <-- ERROR: ' in cp.stdout
    assert '#   STEPUP_REPORT_LATEX_MAXREP = "1"  <-- ERROR: ' in cp.stdout
    assert '#   STEPUP_REPORT_MARKDOWN_CSS = "style.txt"  <-- ERROR: ' in cp.stdout
    assert '#   STEPUP_REPORT_NUP_NROW = "0"  <-- ERROR: ' in cp.stdout
    assert '#   STEPUP_REPORT_RASTER_QUALITY = "101"  <-- ERROR: ' in cp.stdout
    assert "#   STEPUP_REPORT_TECTONIC_ARGS = " in cp.stdout
    assert '#   STEPUP_REPORT_TYPST_KEEP_DEPS = "maybe"  <-- ERROR: ' in cp.stdout
    assert cp.stdout.count("<-- ERROR") == 7
