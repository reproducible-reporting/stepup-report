# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.convert_markdown."""

from stepup.report.convert_markdown import convert_markdown


def test_convert_empty():
    assert "<body>" in convert_markdown("", (), ".")
