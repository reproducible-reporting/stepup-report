# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Extract data points from plots."""

import argparse
import json
import sys
from collections.abc import Sequence
from xml.etree.ElementTree import Element

import attrs
import numpy as np
from defusedxml.ElementTree import iterparse
from numpy.typing import NDArray
from svg.path import parse_path

from stepup.core.exceptions import PathError, ReportedError
from stepup.core.extapi import check_input_file, console_script
from stepup.core.path import Path, check_extension, make_path_out, to_slash

__all__ = ("main",)


@console_script("sr-unplot")
def main(argv: Sequence[str] | None = None) -> None:
    """Run the `sr-unplot` console script."""
    args = parse_args(argv)
    check_input_file(args.svg, "svg")
    axes, px_curves = load_pixel_data_svg(args.svg)
    data = {
        "units": {axis.label: axis.units for axis in axes},
        "curves": {
            label: transform_pixel_data(axes, px_curve) for label, px_curve in px_curves.items()
        },
    }
    with open(args.path_out, "w", encoding="utf-8", newline="\n") as fh:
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
        help="Output destination for the JSON file with the extracted data points: "
        "omitted, a directory with a trailing slash, or a file. "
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


@attrs.define
class Axis:
    """Extracted data of an x- or y-axis."""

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
        The keys are labels extracted from the path id.
        The values are NumPy arrays of which the rows are (x, y) data points.
    """
    px_curves = {}
    axes = []
    with open(filename, "rb") as fh:
        for event, elem in iterparse(fh, events=("start",)):
            if event == "start":
                tag = elem.tag.rpartition("}")[2]
                if tag == "path":
                    if "axis" in elem.attrib:
                        axes.append(parse_axis(elem))
                    elif "data" in elem.attrib:
                        label = elem.attrib["data"]
                        px_curve = parse_curve(elem)
                        px_curves[label] = px_curve
            elem.clear()

    if len(axes) != 2:
        raise ReportedError(f"Expecting two axes in {str(filename)!r}, got {len(axes)}.")
    if len(px_curves) == 0:
        raise ReportedError(f"No curve with data points found in {str(filename)!r}.")
    return axes, px_curves


def parse_axis(path: Element) -> Axis:
    """Convert an SVG Path to an x- or y-axis."""
    id_ = path.attrib.get("id")
    names = ("axis", "low", "high", "scale", "units")
    missing = [name for name in names if name not in path.attrib]
    if len(missing) > 0:
        raise ReportedError(f"The axis {id_!r} has no attribute {', '.join(missing)}.")
    nodes = extract_svg_path(path.attrib["d"])
    if len(nodes) != 2:
        raise ReportedError(f"The axis {id_!r} must have two nodes, got {len(nodes)}.")
    try:
        return Axis(nodes[0], nodes[1], *(path.attrib[name] for name in names))
    except ValueError as exc:
        # Only the first argument holds the message.
        # The validators of attrs pass the attribute, the options and the value as well.
        raise ReportedError(f"The axis {id_!r} has an invalid attribute: {exc.args[0]}") from exc


def parse_curve(path: Element) -> NDArray:
    """Convert an SVG Path to an array of data points."""
    return extract_svg_path(path.attrib["d"])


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
