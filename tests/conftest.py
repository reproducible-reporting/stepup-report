# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Pytest configuration."""

import subprocess

# As a plugin, `stepup.core.pytest` also gets its assertions rewritten.
pytest_plugins = ("stepup.core.pytest",)


def run_tool(*args: str):
    """Run one of the StepUp Report command-line tools in a subprocess, as StepUp does."""
    subprocess.run(args, stdin=subprocess.DEVNULL, check=True)
