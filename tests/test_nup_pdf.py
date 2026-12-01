# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.nup_pdf."""

import sys

import pytest

# See `test_raster_pdf.py`.
if sys.platform == "darwin":
    pytest.skip("Importing pymupdf in a pytest worker segfaults on macOS", allow_module_level=True)

from stepup.core.exceptions import ConfigError
from stepup.core.path import Path
from stepup.report.nup_pdf import main


@pytest.mark.parametrize("value", ["0", "-5", "high"])
@pytest.mark.parametrize("name", ["STEPUP_REPORT_NUP_NROW", "STEPUP_REPORT_NUP_NCOL"])
def test_main_invalid_env(monkeypatch: pytest.MonkeyPatch, path_tmp: Path, name: str, value: str):
    for other in "STEPUP_REPORT_NUP_NROW", "STEPUP_REPORT_NUP_NCOL":
        monkeypatch.delenv(other, raising=False)
    monkeypatch.setenv(name, value)
    # The input does not exist, because the variables are checked before it is read.
    with pytest.raises(ConfigError, match=name):
        main([path_tmp / "doc.pdf", path_tmp / "out.pdf"])
