# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Extract data points from axes and curves traced over a plot in an SVG file."""

import argparse
import json
import math
import re
import sys
from collections.abc import Sequence
from xml.etree.ElementTree import Element

import attrs
import numpy as np
from numpy.typing import NDArray
from svg.path import parse_path
from svg.path.parser import InvalidPathError

from stepup.core.exceptions import PathError, ReportedError
from stepup.core.extapi import (
    check_input_file,
    console_script,
    prepare_output_file,
    report_write_error,
)
from stepup.core.path import Path, check_extension, make_path_out, to_slash

from .svg_elements import iter_svg_elements

__all__ = ("main",)


@console_script("sr-unplot")
def main(argv: Sequence[str] | None = None) -> None:
    """Run the `sr-unplot` console script."""
    args = parse_args(argv)
    check_input_file(args.svg, "svg")
    prepare_output_file(args.path_out)
    axes, px_curves = load_pixel_data_svg(args.svg)
    data = {
        "units": {axis.label: axis.units for axis in axes},
        "curves": {
            label: transform_pixel_data(axes, px_curve) for label, px_curve in px_curves.items()
        },
    }
    with (
        report_write_error(args.path_out),
        open(args.path_out, "w", encoding="utf-8", newline="\n") as fh,
    ):
        json.dump(data, fh, indent=2)
        fh.write("\n")


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse and check the command-line arguments of `sr-unplot`.

    Returns
    -------
    args
        The arguments, with the output file derived from `dest` in `path_out`.
    """
    parser = argparse.ArgumentParser(
        prog="sr-unplot",
        description="Extract data points from axes and curves traced over a plot in an SVG file.",
    )
    parser.add_argument(
        "svg", type=Path, help="The SVG file with paths drawn on top of the bitmap plot."
    )
    parser.add_argument(
        "dest",
        nargs="?",
        type=to_slash,
        help="Output destination: omitted, a directory with a trailing slash, or a file. "
        "When omitted, the output is written next to the SVG file, with the extension .json. "
        "When it is a directory, the output has the name of the SVG file, "
        "with the extension .json. "
        "A file must have the extension .json.",
    )
    args = parser.parse_args(argv)
    try:
        check_extension(args.svg, ".svg", "svg")
        args.path_out = make_path_out(args.svg, args.dest, ".json", reject_existing_dir=True)
    except PathError as exc:
        parser.error(str(exc))
    return args


@attrs.frozen
class Axis:
    """Extracted data of an x- or y-axis."""

    name: str = attrs.field()
    """The description of the path in error messages, e.g. `axis 'path2'`."""

    start: NDArray = attrs.field()
    end: NDArray = attrs.field()
    label: str = attrs.field()
    low: float = attrs.field(converter=float)
    high: float = attrs.field(converter=float)
    scale: str = attrs.field(validator=attrs.validators.in_(["linear", "log"]))
    units: str = attrs.field()


def load_pixel_data_svg(filename: str) -> tuple[list[Axis], dict[str, NDArray]]:
    """Load elements from an SVG file, keeping all data in the units of the SVG drawing.

    Parameters
    ----------
    filename
        The SVG file to load.

    Returns
    -------
    axes
        The two axes of the plot.
    pixel_curves
        A dictionary with curve data loaded from the plot.
        The keys are the labels in the `data` attributes of the paths.
        The values are NumPy arrays of which the rows are (x, y) data points.

    Raises
    ------
    ReportedError
        When the file cannot be parsed, or when the axes or the curves are invalid.
    """
    px_curves = {}
    axes = []
    # The id of the first axis or curve with a given kind and label, or None if it has no id.
    first_ids: dict[tuple[str, str], str | None] = {}
    reference = None
    for tag, elem, ancestors in iter_svg_elements(filename):
        if tag != "path" or not ("axis" in elem.attrib or "data" in elem.attrib):
            continue
        name = describe_path(elem)
        transforms = get_transforms(elem, ancestors)
        if reference is None:
            reference = name, transforms
        elif transforms != reference[1]:
            raise ReportedError(
                f"The {name} is drawn {describe_transforms(transforms)}, "
                f"but the {reference[0]} {describe_transforms(reference[1])}. "
                "Axes and curves under different transforms are not supported. "
                "Move them into the same layer or group "
                "and remove the transform attributes of the paths themselves."
            )
        kind, label = get_kind_label(elem)
        id_ = elem.attrib.get("id")
        if (kind, label) in first_ids:
            raise ReportedError(describe_same_label(kind, label, first_ids[kind, label], id_))
        first_ids[kind, label] = id_
        if kind == "axis":
            axes.append(parse_axis(elem))
        else:
            px_curves[label] = parse_curve(elem)

    if len(axes) != 2:
        raise ReportedError(f"Expecting two axes in {str(filename)!r}, got {len(axes)}.")
    if len(px_curves) == 0:
        raise ReportedError(f"No curve with data points found in {str(filename)!r}.")
    x_axis, y_axis = axes
    px_xunit = x_axis.end - x_axis.start
    px_yunit = y_axis.end - y_axis.start
    cross = px_xunit[0] * px_yunit[1] - px_xunit[1] * px_yunit[0]
    if abs(cross) <= 1e-6 * np.linalg.norm(px_xunit) * np.linalg.norm(px_yunit):
        raise ReportedError(f"The {x_axis.name} and the {y_axis.name} are parallel.")
    return axes, px_curves


def get_kind_label(path: Element) -> tuple[str, str]:
    """Tell whether a path is an axis or a curve, and get its label.

    Returns
    -------
    kind
        Either `"axis"` or `"curve"`.
    label
        The value of the `axis` attribute of an axis, or of the `data` attribute of a curve.
    """
    if "axis" in path.attrib:
        return "axis", path.attrib["axis"]
    return "curve", path.attrib["data"]


def describe_path(path: Element) -> str:
    """Describe an axis or a curve in error messages, by its `id` or else by its label."""
    kind, label = get_kind_label(path)
    id_ = path.attrib.get("id")
    if id_ is None:
        return f"{kind} with label {label!r}"
    return f"{kind} {id_!r}"


def describe_same_label(kind: str, label: str, id1: str | None, id2: str | None) -> str:
    """Describe two axes or two curves with the same label in an error message.

    Parameters
    ----------
    kind
        Either `"axis"` or `"curve"`.
    label
        The label shared by both paths.
    id1, id2
        The `id` attributes of the first and the second path, or `None` when they have none.

    Returns
    -------
    message
        The error message.
    """
    if id1 is None and id2 is None:
        plural = "axes" if kind == "axis" else "curves"
        return f"Two {plural} have the same label {label!r}."
    if id1 is None or id2 is None:
        return (
            f"The {kind} {id1 or id2!r} and another {kind} without an id "
            f"have the same label {label!r}."
        )
    return f"The {kind} {id1!r} and the {kind} {id2!r} have the same label {label!r}."


def get_transforms(path: Element, ancestors: tuple[Element, ...]) -> str:
    """Collect the `transform` attributes of a path and its ancestors.

    Parameters
    ----------
    path
        The path element.
    ancestors
        The elements that enclose the path, from the root element down to its parent.

    Returns
    -------
    transforms
        The transforms joined with spaces, from the outermost to the innermost,
        each written as `name(arg,arg,...)`.
        The result does not depend on whether the transforms are in one `transform` attribute
        or spread over nested elements, nor on the whitespace and commas between them.
        An empty string means that no transform applies.
    """
    parts = []
    for elem in (*ancestors, path):
        for func, args in re.findall(
            r"([A-Za-z]+)\s*\(([^)]*)\)", elem.attrib.get("transform", "")
        ):
            parts.append(f"{func}({','.join(args.replace(',', ' ').split())})")
    return " ".join(parts)


def describe_transforms(transforms: str) -> str:
    """Describe the result of `get_transforms()` in an error message."""
    return f"with the transforms {transforms!r}" if transforms != "" else "without transforms"


def parse_axis(path: Element) -> Axis:
    """Convert an SVG Path to an x- or y-axis."""
    name = describe_path(path)
    keys = ("axis", "low", "high", "scale", "units")
    missing = [key for key in ("d", *keys) if key not in path.attrib]
    if len(missing) > 0:
        raise ReportedError(f"The {name} has no attribute {', '.join(missing)}.")
    nodes = parse_nodes(path, name)
    if len(nodes) != 2:
        raise ReportedError(f"The {name} must have two nodes, got {len(nodes)}.")
    try:
        axis = Axis(name, nodes[0], nodes[1], *(path.attrib[key] for key in keys))
    except ValueError as exc:
        # Only the first argument holds the message.
        # The validators of attrs pass the attribute, the options and the value as well.
        raise ReportedError(f"The {name} has an invalid attribute: {exc.args[0]}") from exc
    if not (math.isfinite(axis.low) and math.isfinite(axis.high)):
        raise ReportedError(f"The {name} must have finite values of low and high.")
    if axis.low == axis.high:
        raise ReportedError(f"The {name} must have different values of low and high.")
    if axis.scale == "log" and min(axis.low, axis.high) <= 0:
        raise ReportedError(
            f"The {name} has a logarithmic scale, which requires positive values of low and high."
        )
    return axis


def parse_curve(path: Element) -> NDArray:
    """Convert an SVG Path to an array of data points."""
    name = describe_path(path)
    if "d" not in path.attrib:
        raise ReportedError(f"The {name} has no attribute d.")
    nodes = parse_nodes(path, name)
    if len(nodes) == 0:
        raise ReportedError(f"The {name} has no nodes.")
    return nodes


def parse_nodes(path: Element, name: str) -> NDArray:
    """Extract the nodes from the `d` attribute of a path, reporting invalid path data."""
    try:
        return extract_svg_path(path.attrib["d"])
    except InvalidPathError as exc:
        raise ReportedError(f"The {name} has an invalid attribute d: {exc}") from exc
    except (ValueError, AssertionError, IndexError) as exc:
        # As of svg.path 7.1, other malformed path data raises exceptions
        # whose messages do not describe the problem in the path,
        # e.g. a ValueError for a command without arguments,
        # an AssertionError for a path that starts with Z,
        # and an IndexError for an arc without its flags.
        raise ReportedError(
            f"The {name} has an invalid attribute d, which is not valid SVG path data."
        ) from exc


def extract_svg_path(d: str) -> NDArray:
    """Convert SVG path commands into an array of data points."""
    path = parse_path(d)
    result = []
    for item in path:
        for point in item.start, item.end:
            if len(result) == 0 or result[-1] != point:
                result.append(point)
    return np.array([[point.real, point.imag] for point in result])


def transform_pixel_data(axes: list[Axis], px_curve: NDArray) -> NDArray:
    """Convert data in drawing coordinates to axes coordinates."""
    if len(axes) != 2:
        raise ValueError(f"Expecting two axes, got {len(axes)}")
    # The labels x and y are a bit arbitrary,
    # because any affine transformation of the axes is supported.
    x_axis, y_axis = axes

    # Construct x- and y-unit vectors in pixel coordinates.
    px_xunit = x_axis.end - x_axis.start
    px_yunit = y_axis.end - y_axis.start

    mat_to_pix = np.array([px_xunit, px_yunit]).T

    mat_from_pix = np.linalg.inv(mat_to_pix)

    # Reference point for the x and y values.
    x_low = np.dot(mat_from_pix, x_axis.start)
    y_low = np.dot(mat_from_pix, y_axis.start)

    # Transform the datapoints to data coordinates.
    data = np.dot(mat_from_pix, px_curve.T)
    data[0] -= x_low[0]
    data[1] -= y_low[1]

    convert_unit(data[0], x_axis)
    convert_unit(data[1], y_axis)

    # Associate the data with the axis labels, instead of x and y.
    return {x_axis.label: data[0].tolist(), y_axis.label: data[1].tolist()}


def convert_unit(values: NDArray, axis: Axis):
    """Transform data in place to axis coordinates.

    The values are assumed to be transformed to dimensionless coordintes first.
    """
    if axis.scale == "linear":
        values[:] = values * (axis.high - axis.low) + axis.low
    elif axis.scale == "log":
        llow = np.log(axis.low)
        lhigh = np.log(axis.high)
        values[:] = np.exp(values * (lhigh - llow) + llow)
    else:
        raise ValueError(f"Unsupported axis scale: {axis.scale}")


if __name__ == "__main__":
    sys.exit(main())
