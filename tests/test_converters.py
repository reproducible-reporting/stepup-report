# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.converters."""

import pytest

from stepup.core.exceptions import StepUpError
from stepup.report.converters import jpeg_quality


@pytest.mark.parametrize(("value", "quality"), [("1", 1), ("80", 80), (100, 100)])
def test_jpeg_quality(value: str | int, quality: int):
    assert jpeg_quality(value) == quality


@pytest.mark.parametrize(
    ("value", "message"),
    [
        ("0", "must be strictly positive: '0'"),
        ("101", "must be at most 100: '101'"),
        (1000, "must be at most 100: 1000"),
        ("high", "not an integer: 'high'"),
    ],
)
def test_jpeg_quality_invalid(value: str | int, message: str):
    with pytest.raises(StepUpError) as excinfo:
        jpeg_quality(value)
    assert str(excinfo.value) == message
