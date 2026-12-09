# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.hrefs."""

import sys

import pytest

from stepup.report.hrefs import href_to_local_path


@pytest.mark.parametrize(
    ("href", "expected"),
    [
        ("fig.png", "fig.png"),
        ("sub/../fig.png", "sub/../fig.png"),
        ("my%20file.pdf", "my file.pdf"),
        ("caf%C3%A9.png", "café.png"),
        ("s.css?v=1", "s.css"),
        ("img.png#frag", "img.png"),
        ("img.png?v=1#frag", "img.png"),
        ("  fig.png  ", "fig.png"),
        ("file:///tmp/my%20fig.png", "/tmp/my fig.png"),
        ("file://localhost/tmp/fig.png", "/tmp/fig.png"),
        ("file://server/tmp/fig.png", None),
        # On POSIX, a drive letter is an ordinary directory name in the absolute path.
        (
            "file:///C:/dir/fig%20a.png",
            "C:/dir/fig a.png" if sys.platform == "win32" else "/C:/dir/fig a.png",
        ),
        ("C:/dir/fig%20a.png#x", "C:/dir/fig a.png"),
        ("mailto:spam@example.com", None),
        ("tel:+123", None),
        ("javascript:void(0)", None),
        ("data:,", None),
        ("data:image/png;base64,AAAA", None),
        ("doi:10.1000/182", None),
        ("https://example.com/x", None),
        ("//fonts.example.com/x", None),
        ("/assets/x", None),
        ("#top", None),
        ("?q=1", None),
        ("", None),
    ],
)
def test_href_to_local_path(href: str, expected: str | None):
    assert href_to_local_path(href) == expected


@pytest.mark.parametrize(
    ("href", "expected"),
    [
        ("/tmp/my%20fig.png?v=1#frag", "/tmp/my fig.png"),
        ("/tmp/my fig.png", "/tmp/my fig.png"),
        ("//fonts.example.com/x", None),
        ("fig.png", "fig.png"),
        ("https://example.com/x", None),
    ],
)
def test_href_to_local_path_site_root_is_file(href: str, expected: str | None):
    assert href_to_local_path(href, site_root_is_file=True) == expected
