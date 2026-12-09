# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.config_file."""

import attrs
import pytest

from stepup.core.exceptions import ReportedError
from stepup.core.path import Path
from stepup.report.config_file import ConfigFileError, load_config_file


@attrs.define
class Inner:
    level: int = attrs.field(default=0)


@attrs.define
class Config:
    name: str = attrs.field(default="spam")
    size: int = attrs.field(default=1)
    scale: float = attrs.field(default=1.0)
    verbose: bool = attrs.field(default=False)
    tags: list[str] = attrs.field(factory=list)
    accept: set[str] = attrs.field(factory=set)
    frozen: frozenset[str] = attrs.field(factory=frozenset)
    pair: tuple[str, int] = attrs.field(default=("a", 1))
    sizes: tuple[int, ...] = attrs.field(default=())
    options: dict[str, bool] = attrs.field(factory=dict)
    inner: Inner = attrs.field(factory=Inner)


def test_load_config_file(path_tmp: Path):
    path_config = path_tmp / "config.yaml"
    path_config.write_text(
        "name: eggs\nsize: 3\nscale: 2\nverbose: true\ntags: [a, b]\naccept: [x, x]\n"
        "frozen: [y]\npair: [b, 2]\nsizes: [4, 5]\noptions: {fast: false}\n",
        encoding="utf-8",
    )
    config = load_config_file(path_config, Config)
    assert config == Config(
        "eggs", 3, 2, True, ["a", "b"], {"x"}, frozenset({"y"}), ("b", 2), (4, 5), {"fast": False}
    )


def test_load_config_file_empty(path_tmp: Path):
    path_config = path_tmp / "config.yaml"
    path_config.write_text("", encoding="utf-8")
    config = load_config_file(path_config, Config)
    assert config == Config()


def test_load_config_file_merge_key(path_tmp: Path):
    # A key may override one merged with `<<`, which is not a duplicate key.
    path_config = path_tmp / "config.yaml"
    path_config.write_text(
        "options:\n  <<: {fast: true, safe: true}\n  fast: false\n", encoding="utf-8"
    )
    config = load_config_file(path_config, Config)
    assert config.options == {"fast": False, "safe": True}


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("name: [unclosed\n", "Cannot parse"),
        ("- name\n", "Expecting a mapping at the top level of .*, got list."),
        ("name: spam\ncolor: red\n", r"extra fields found \(color\)"),
        ("1: 2\n", r"extra fields found \(1 \(not a string\)\) @ '.*config\.yaml'$"),
        ("true: 1\n", r"extra fields found \(true \(not a string\)\)"),
        ("null: x\n", r"extra fields found \(null \(not a string\)\)"),
        ("1.5: x\n", r"extra fields found \(1\.5 \(not a string\)\)"),
        (
            "color: red\n1: 2\nnull: x\n",
            r"extra fields found \(1 \(not a string\), color, null \(not a string\)\)",
        ),
        ("inner: {1: 2}\n", r"extra fields found \(1 \(not a string\)\) @ .*\.inner$"),
        ("size: 1\nsize: 2\n", r"Cannot parse .*\n.*\nfound duplicate key 'size'"),
        ("options: {fast: true, fast: false}\n", "found duplicate key 'fast'"),
        ("size: big\n", r"invalid value \(expected an integer, got 'big'\) @ .*\.size$"),
        ("size: 1.5\n", r"expected an integer, got 1\.5\) @ .*\.size$"),
        ("size: true\n", r"expected an integer, got true\) @ .*\.size$"),
        ("scale: false\n", r"expected a number, got false\) @ .*\.scale$"),
        ("verbose: 'false'\n", r"expected true or false, got 'false'\) @ .*\.verbose$"),
        ("verbose: 1\n", r"expected true or false, got 1\) @ .*\.verbose$"),
        ("verbose:\n", r"expected true or false, got null\) @ .*\.verbose$"),
        ("name: 1\n", r"expected a string, got 1\) @ .*\.name$"),
        ("tags: misc\n", r"expected a list, got 'misc'\) @ .*\.tags$"),
        ("tags: {a: b}\n", r"expected a list, got a mapping\) @ .*\.tags$"),
        ("tags: [a, [b]]\n", r"expected a string, got a list\) @ .*\.tags\[1\]$"),
        ("accept: x\n", r"expected a list, got 'x'\) @ .*\.accept$"),
        ("accept: [x, 1]\n", r"expected a string, got 1\) @ .*\.accept\[1\]$"),
        ("frozen: y\n", r"expected a list, got 'y'\) @ .*\.frozen$"),
        ("pair: ab\n", r"expected a list, got 'ab'\) @ .*\.pair$"),
        ("pair: [a, b]\n", r"expected an integer, got 'b'\) @ .*\.pair\[1\]$"),
        ("pair: [a, 1, 2]\n", r"expected a list of 2 items, got 3 items\) @ .*\.pair$"),
        ("pair: [1, a]\n", r"got 1\) @ .*\.pair\[0\]\n.*got 'a'\) @ .*\.pair\[1\]$"),
        ("sizes: 12\n", r"expected a list, got 12\) @ .*\.sizes$"),
        ("options: [fast]\n", r"expected a mapping, got a list\) @ .*\.options$"),
        ("options: {1: true}\n", r"expected a string, got 1\) @ .*\.options\[1\]$"),
        ("options: {fast: yes please}\n", r"expected true or false, got 'yes please'\)"),
    ],
)
def test_load_config_file_error(path_tmp: Path, text: str, message: str):
    path_config = path_tmp / "config.yaml"
    path_config.write_text(text, encoding="utf-8")
    with pytest.raises(ConfigFileError, match=message) as exc_info:
        load_config_file(path_config, Config)
    assert isinstance(exc_info.value, ReportedError)


def test_load_config_file_not_utf8(path_tmp: Path):
    path_config = path_tmp / "config.yaml"
    path_config.write_bytes(b"name: spam\ntags: [caf\xe9]\n")
    message = r"'.*/config\.yaml' is not valid UTF-8: the byte 0xe9 on line 2, column 11"
    with pytest.raises(ConfigFileError, match=message):
        load_config_file(path_config, Config)


def test_load_config_file_bom(path_tmp: Path):
    path_config = path_tmp / "config.yaml"
    path_config.write_bytes(b"\xef\xbb\xbfname: caf\xc3\xa9\n")
    assert load_config_file(path_config, Config) == Config(name="caf\u00e9")


def test_load_config_file_error_names_file(path_tmp: Path):
    """The position of a YAML error refers to the file."""
    path_config = path_tmp / "config.yaml"
    path_config.write_text("name: [unclosed\n", encoding="utf-8")
    with pytest.raises(ConfigFileError, match=f'in "{path_config}", line 2'):
        load_config_file(path_config, Config)
