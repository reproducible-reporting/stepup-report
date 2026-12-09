# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Read the elements of an SVG file, reporting unreadable or malformed files as errors."""

import errno
import os
from collections.abc import Iterator
from xml.etree.ElementTree import Element, ParseError

from defusedxml import DefusedXmlException
from defusedxml.ElementTree import iterparse

from stepup.core.exceptions import ReportedError
from stepup.core.path import Path

__all__ = ("iter_svg_elements",)


def iter_svg_elements(path_svg: str) -> Iterator[tuple[str, Element, tuple[Element, ...]]]:
    """Iterate over the elements of an SVG file in document order.

    While an element is processed, its attributes and those of its ancestors are available,
    but its children and text are not.
    Elements are cleared after their end tag, so they must not be used later.

    Parameters
    ----------
    path_svg
        The SVG file to read.

    Yields
    ------
    tag
        The tag of the element, without the namespace.
    elem
        The element, with its attributes.
    ancestors
        The elements that enclose `elem`, from the root element down to its parent.

    Raises
    ------
    ReportedError
        When the file cannot be read, is not well-formed XML,
        or contains constructs that `defusedxml` forbids, such as entity declarations.
    """
    try:
        with open(path_svg, "rb") as fh:
            stack: list[Element] = []
            for event, elem in iterparse(fh, events=("start", "end")):
                if event == "start":
                    yield elem.tag.rpartition("}")[2], elem, tuple(stack)
                    stack.append(elem)
                else:
                    stack.pop()
                    elem.clear()
    except OSError as exc:
        # As observed on Windows, opening a directory fails with "Permission denied",
        # which would mislead the user.
        reason = os.strerror(errno.EISDIR) if Path(path_svg).is_dir() else exc.strerror or exc
        raise ReportedError(f"Cannot read the SVG file {str(path_svg)!r}: {reason}") from exc
    except ParseError as exc:
        raise ReportedError(f"Cannot parse the SVG file {str(path_svg)!r}: {exc}") from exc
    except DefusedXmlException as exc:
        raise ReportedError(
            f"Cannot parse the SVG file {str(path_svg)!r}, which contains a forbidden construct: "
            f"{exc}"
        ) from exc
