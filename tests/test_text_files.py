# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.text_files."""

import pytest

from stepup.core.exceptions import ReportedError
from stepup.core.path import Path
from stepup.report.text_files import read_text_utf8


@pytest.mark.parametrize(
    ("data", "text"),
    [
        (b"", ""),
        ("Café\n".encode(), "Café\n"),
        (b"\xef\xbb\xbfBOM\n", "BOM\n"),
        (b"\xef\xbb\xbf", ""),
        (b"a\r\nb\rc\n", "a\nb\nc\n"),
    ],
)
def test_read_text_utf8(path_tmp: Path, data: bytes, text: str):
    path = path_tmp / "file.txt"
    path.write_bytes(data)
    assert read_text_utf8(path) == text


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"caf\xe9\n", r"the byte 0xe9 on line 1, column 4 cannot be decoded"),
        (b"first\r\n\xc3\xa9t\xe9\n", r"the byte 0xe9 on line 2, column 3 cannot be decoded"),
        (b"\xef\xbb\xbfa\nb\n\xff", r"the byte 0xff on line 3, column 1 cannot be decoded"),
        (b"x\xf0\x9f\x98", r"the bytes 0xf0 0x9f 0x98 on line 1, column 2 cannot be decoded"),
    ],
)
def test_read_text_utf8_invalid(path_tmp: Path, data: bytes, message: str):
    path = path_tmp / "file.txt"
    path.write_bytes(data)
    with pytest.raises(ReportedError, match=message) as exc_info:
        read_text_utf8(path)
    assert f"The file '{path}' is not valid UTF-8: " in str(exc_info.value)
    assert "iconv" in str(exc_info.value)
    assert "text_encoding" in str(exc_info.value)


def test_read_text_utf8_error_class(path_tmp: Path):
    class CustomError(ReportedError):
        pass

    path = path_tmp / "file.txt"
    path.write_bytes(b"\xe9")
    with pytest.raises(CustomError, match="not valid UTF-8"):
        read_text_utf8(path, CustomError)
