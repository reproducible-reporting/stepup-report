# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.check_hrefs."""

import pytest
from conftest import raises_reported_error

from stepup.core.path import Path
from stepup.report.check_hrefs import main


@pytest.fixture
def paths(path_tmp: Path) -> tuple[Path, Path]:
    path_md = path_tmp / "doc.md"
    path_md.write_text("See [spam](https://example.com/spam).\n", encoding="utf-8")
    path_config = path_tmp / "check_hrefs.yaml"
    path_config.write_text("accept: [https://example.com/spam]\n", encoding="utf-8")
    return path_md, path_config


def test_main(paths: tuple[Path, Path], capsys: pytest.CaptureFixture):
    path_md, path_config = paths
    main([path_md, "--config", path_config])
    assert capsys.readouterr().err == ""


def test_main_invalid_href(paths: tuple[Path, Path], capsys: pytest.CaptureFixture):
    path_md, path_config = paths
    path_config.write_text("accept: []\n", encoding="utf-8")
    with raises_reported_error(capsys, "sr-check-hrefs", "Some hyper references were invalid."):
        main([path_md, "--config", path_config])


def test_main_invalid_config(paths: tuple[Path, Path], capsys: pytest.CaptureFixture):
    path_md, path_config = paths
    path_config.write_text("accept: [https://example.com/spam]\nreject: []\n", encoding="utf-8")
    with raises_reported_error(capsys, "sr-check-hrefs", r"extra fields found \(reject\)"):
        main([path_md, "--config", path_config])
