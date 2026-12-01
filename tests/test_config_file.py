# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.config_file."""

import attrs
import cattrs
import pytest

from stepup.core.exceptions import ReportedError
from stepup.core.path import Path
from stepup.report.config_file import ConfigFileError, load_config_file


@attrs.define
class Config:
    name: str = attrs.field()
    size: int = attrs.field(default=1)


def test_load_config_file(path_tmp: Path):
    path_config = path_tmp / "config.yaml"
    path_config.write_text("size: 3\n", encoding="utf-8")
    config = load_config_file(path_config, Config, cattrs.Converter(), {"name": "spam"})
    assert config == Config("spam", 3)


def test_load_config_file_empty(path_tmp: Path):
    path_config = path_tmp / "config.yaml"
    path_config.write_text("", encoding="utf-8")
    config = load_config_file(path_config, Config, cattrs.Converter(), {"name": "spam"})
    assert config == Config("spam", 1)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("name: [unclosed\n", "Cannot parse"),
        ("- name\n", "Expecting a mapping at the top level of .*, got list."),
        ("name: spam\nsize: big\n", r"invalid value for type, expected int @ .*\.size"),
        ("name: spam\ncolor: red\n", r"extra fields found \(color\)"),
    ],
)
def test_load_config_file_error(path_tmp: Path, text: str, message: str):
    path_config = path_tmp / "config.yaml"
    path_config.write_text(text, encoding="utf-8")
    converter = cattrs.Converter(forbid_extra_keys=True)
    with pytest.raises(ConfigFileError, match=message) as exc_info:
        load_config_file(path_config, Config, converter)
    assert isinstance(exc_info.value, ReportedError)
