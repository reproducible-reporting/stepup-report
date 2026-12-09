# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.unplot."""

import json
import re

import numpy as np
import pytest
from conftest import raises_reported_error, run_tool
from numpy.testing import assert_allclose

from stepup.core.path import Path
from stepup.report.unplot import main


def test_bearing_speed_effect(path_tmp):
    # Plot taken from:
    # https://en.m.wikipedia.org/wiki/File:Measured_Bearing_Speed_Effect_data_and_curve.jpg
    path_out = path_tmp / "out.json"
    run_tool("sr-unplot", "docs/tutorials/unplot/plot.svg", path_out)
    with open(path_out, encoding="utf-8") as fh:
        data = json.load(fh)
    assert data["units"]["mill speed"] == "mpm"
    assert data["units"]["screw movement"] == "micron"
    x = data["curves"]["measured"]["mill speed"]
    y = data["curves"]["measured"]["screw movement"]
    assert abs(x[0] - 199) < 1
    assert abs(y[0] - 165) < 1
    assert abs(x[-1] - 1099) < 1
    assert abs(y[-1] - 382) < 1
    assert len(x) == 10
    assert len(y) == 10


def test_allosteric_modulator(path_tmp):
    # Plot taken from:
    # https://en.m.wikipedia.org/wiki/File:Negative_allosteric_modulator_plot.svg
    path_out = path_tmp / "out.json"
    run_tool("sr-unplot", "tests/examples/unplot/plot1.svg", path_out)
    with open(path_out, encoding="utf-8") as fh:
        data = json.load(fh)
    xl = "agonist concentration"
    yl = "response"
    assert data["units"][xl] == "unknown"
    assert data["units"][yl] == "percent"
    curves = data["curves"]
    xi = curves["initial"][xl]
    yi = curves["initial"][yl]
    assert abs(xi[0] - 1e-2) < 1e-5
    assert abs(yi[0] - 1) < 0.1
    assert abs(xi[-1] - 2500) < 20
    assert abs(yi[-1] - 85) < 1
    assert len(xi) == 49
    assert len(yi) == 49
    xs = curves["second"][xl]
    ys = curves["second"][yl]
    assert abs(xs[0] - 1e-2) < 1e-5
    assert abs(ys[0] - 1) < 0.1
    assert abs(xs[-1] - 2500) < 20
    assert abs(ys[-1] - 85) < 1
    assert len(xs) == 33
    assert len(ys) == 33
    xt = curves["third"][xl]
    yt = curves["third"][yl]
    print(xt)
    print(yt)
    assert abs(xt[0] - 1e-2) < 1e-5
    assert abs(yt[0] - 1) < 0.1
    assert abs(xt[-1] - 2500) < 20
    assert abs(yt[-1] - 64) < 1
    assert len(xt) == 13
    assert len(yt) == 13


def test_simple(path_tmp):
    path_out = path_tmp / "out.json"
    run_tool("sr-unplot", "tests/examples/unplot/plot2.svg", path_out)
    with open(path_out, encoding="utf-8") as fh:
        data = json.load(fh)
    assert data["units"]["h"] == "1"
    assert data["units"]["v"] == "1"
    x = np.array(data["curves"]["rect"]["h"])
    y = np.array(data["curves"]["rect"]["v"])
    assert x.shape == (4,)
    assert y.shape == (4,)
    assert_allclose(x, [1, 1, 10, 10], atol=1e-3)
    assert_allclose(y, [-1, 1, 1, -1], atol=1e-3)


SVG_TEMPLATE = """<svg xmlns="http://www.w3.org/2000/svg">
<path id="x" d="M 0,0 L 10,0" axis="x" low="0" high="1" scale="linear" units="m" />
{paths}
</svg>
"""

PATH_Y = '<path id="y" d="{d}" axis="y" {attrs} units="s" />'
PATH_CURVE = '<path id="c" d="M 1,1 L 2,2" data="curve" />'


@pytest.mark.parametrize(
    ("paths", "message"),
    [
        ("", "Expecting two axes in .*, got 1."),
        (PATH_Y.format(d="M 0,0 L 0,10", attrs='low="0" high="1" scale="linear"'), "No curve"),
        (
            PATH_Y.format(d="M 0,0 L 0,10", attrs='high="1"') + PATH_CURVE,
            "The axis 'y' has no attribute low, scale.",
        ),
        (
            PATH_Y.format(d="M 0,0 L 0,10 L 5,5", attrs='low="0" high="1" scale="log"')
            + PATH_CURVE,
            "The axis 'y' must have two nodes, got 3.",
        ),
        (
            PATH_Y.format(d="M 0,0 L 0,10", attrs='low="0" high="1" scale="cubic"') + PATH_CURVE,
            "The axis 'y' has an invalid attribute: 'scale' must be in",
        ),
        (
            PATH_Y.format(d="M 0,0 L 0,10", attrs='low="zero" high="1" scale="log"') + PATH_CURVE,
            "The axis 'y' has an invalid attribute: could not convert",
        ),
    ],
)
def test_main_error(path_tmp: Path, capsys: pytest.CaptureFixture, paths: str, message: str):
    path_svg = path_tmp / "plot.svg"
    path_svg.write_text(SVG_TEMPLATE.format(paths=paths), encoding="utf-8")
    with raises_reported_error(capsys, "sr-unplot", message):
        main([path_svg])
    assert not (path_tmp / "plot.json").exists()


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (
            '<svg xmlns="http://www.w3.org/2000/svg"><path\n',
            r"Cannot parse the SVG file '.*plot\.svg': unclosed token: line 1, column 40",
        ),
        (
            '<!DOCTYPE svg [<!ENTITY a "x">]><svg xmlns="http://www.w3.org/2000/svg">&a;</svg>\n',
            r"Cannot parse the SVG file '.*plot\.svg', which contains a forbidden construct: "
            r"EntitiesForbidden",
        ),
    ],
)
def test_main_malformed_svg(
    path_tmp: Path, capsys: pytest.CaptureFixture, content: str, message: str
):
    path_svg = path_tmp / "plot.svg"
    path_svg.write_text(content, encoding="utf-8")
    with raises_reported_error(capsys, "sr-unplot", message):
        main([path_svg])
    assert not (path_tmp / "plot.json").exists()


AXIS_X = '<path id="x" d="M 0,0 L 10,0" axis="x" low="0" high="1" scale="linear" units="m" />'
AXIS_Y = '<path id="y" d="M 0,0 L 0,10" axis="y" low="0" high="1" scale="linear" units="s" />'
CURVE = '<path id="c" d="M 1,1 L 2,2" data="curve" />'


@pytest.mark.parametrize(
    ("paths", "message"),
    [
        (
            AXIS_X + '<path id="y" axis="y" low="0" high="1" scale="linear" units="s" />' + CURVE,
            "The axis 'y' has no attribute d.",
        ),
        (
            AXIS_X + AXIS_Y + '<path id="c" data="curve" />',
            "The curve 'c' has no attribute d.",
        ),
        (
            AXIS_X + AXIS_Y + '<path id="c" d="" data="curve" />',
            "The curve 'c' has no nodes.",
        ),
        (
            AXIS_X + AXIS_Y + '<path id="c" d="M 1,1 Q 2" data="curve" />',
            "The curve 'c' has an invalid attribute d: Invalid path element Q 2",
        ),
        (
            AXIS_X + AXIS_Y + '<path d="M 1,1 Q 2" data="curve" />',
            "The curve with label 'curve' has an invalid attribute d",
        ),
        (
            AXIS_X + AXIS_Y + '<path id="c" d="M 1,1 L 2,2 L" data="curve" />',
            "The curve 'c' has an invalid attribute d, which is not valid SVG path data.",
        ),
        (
            AXIS_X + AXIS_Y + '<path id="c" d="Z" data="curve" />',
            "The curve 'c' has an invalid attribute d, which is not valid SVG path data.",
        ),
        (
            AXIS_X + AXIS_Y + '<path id="c" d="M 1,1 A 1 1 0" data="curve" />',
            "The curve 'c' has an invalid attribute d, which is not valid SVG path data.",
        ),
        (
            AXIS_X + AXIS_Y + '<path id="c" d="M 1,1 L 2,2 é" data="curve" />',
            "The curve 'c' has an invalid attribute d, which is not valid SVG path data.",
        ),
        (
            AXIS_X + AXIS_Y.replace("L 0,10", "L 20,0") + CURVE,
            "The axis 'x' and the axis 'y' are parallel.",
        ),
        (
            AXIS_X + AXIS_Y.replace('scale="linear"', 'scale="log"') + CURVE,
            "The axis 'y' has a logarithmic scale, which requires positive values of low and high.",
        ),
        (
            AXIS_X + AXIS_Y.replace('high="1"', 'high="nan"') + CURVE,
            "The axis 'y' must have finite values of low and high.",
        ),
        (
            AXIS_X + AXIS_Y.replace('high="1"', 'high="0"') + CURVE,
            "The axis 'y' must have different values of low and high.",
        ),
        (
            AXIS_X + AXIS_Y.replace('axis="y"', 'axis="x"') + CURVE,
            "The axis 'x' and the axis 'y' have the same label 'x'.",
        ),
        (
            AXIS_X + AXIS_Y + CURVE + CURVE.replace('id="c"', 'id="c2"'),
            "The curve 'c' and the curve 'c2' have the same label 'curve'.",
        ),
        (
            AXIS_X + AXIS_Y + CURVE.replace('id="c" ', "") * 2,
            "Two curves have the same label 'curve'.",
        ),
        (
            AXIS_X + AXIS_Y + CURVE + CURVE.replace('id="c" ', ""),
            "The curve 'c' and another curve without an id have the same label 'curve'.",
        ),
        (
            AXIS_X + AXIS_Y + CURVE.replace('id="c" ', "") + CURVE,
            "The curve 'c' and another curve without an id have the same label 'curve'.",
        ),
        (
            AXIS_X.replace('id="x" ', "")
            + AXIS_Y.replace('id="y" ', "").replace('"y"', '"x"')
            + CURVE,
            "Two axes have the same label 'x'.",
        ),
        (
            AXIS_X + AXIS_Y + f'<g id="layer2" transform="translate(10,0)">{CURVE}</g>',
            "The curve 'c' is drawn with the transforms 'translate(10,0)', "
            "but the axis 'x' without transforms.",
        ),
        (
            AXIS_X + AXIS_Y.replace("<path ", '<path transform="scale(2)" ') + CURVE,
            "The axis 'y' is drawn with the transforms 'scale(2)', "
            "but the axis 'x' without transforms.",
        ),
        (
            f'<g transform="scale(2)">{AXIS_X}{AXIS_Y}</g>'
            f'<g transform="scale(2)"><g transform="rotate(5)">{CURVE}</g></g>',
            "The curve 'c' is drawn with the transforms 'scale(2) rotate(5)', "
            "but the axis 'x' with the transforms 'scale(2)'.",
        ),
    ],
)
def test_main_invalid_paths(
    path_tmp: Path, capsys: pytest.CaptureFixture, paths: str, message: str
):
    path_svg = path_tmp / "plot.svg"
    path_svg.write_text(f'<svg xmlns="http://www.w3.org/2000/svg">{paths}</svg>\n', "utf-8")
    with raises_reported_error(capsys, "sr-unplot", re.escape(message)):
        main([path_svg])
    assert not (path_tmp / "plot.json").exists()


@pytest.mark.parametrize(
    "paths",
    [
        AXIS_X + AXIS_Y + CURVE,
        f'<g transform="scale(2)">{AXIS_X}{AXIS_Y}</g><g transform=" scale(2) ">{CURVE}</g>',
        f'<g transform="scale(2) rotate(5)">{AXIS_X}{AXIS_Y}</g>'
        f'<g transform="scale(2)"><g transform="rotate(5)">{CURVE}</g></g>',
        f'<g transform="translate(1,2)">{AXIS_X}{AXIS_Y}</g>'
        f'<g transform="translate( 1 , 2 )">{CURVE}</g>',
        f'<g transform="translate(1,2)">{AXIS_X}{AXIS_Y}</g>'
        f'<g transform="translate(1 2)">{CURVE}</g>',
        "".join(
            path.replace("<path ", '<path transform="rotate(30)" ')
            for path in [AXIS_X, AXIS_Y, CURVE]
        ),
    ],
)
def test_main_shared_transforms(path_tmp: Path, paths: str):
    path_svg = path_tmp / "plot.svg"
    path_svg.write_text(f'<svg xmlns="http://www.w3.org/2000/svg">{paths}</svg>\n', "utf-8")
    main([path_svg])
    with open(path_tmp / "plot.json", encoding="utf-8") as fh:
        data = json.load(fh)
    assert data["units"] == {"x": "m", "y": "s"}
    assert_allclose(data["curves"]["curve"]["x"], [0.1, 0.2], atol=1e-12)
    assert_allclose(data["curves"]["curve"]["y"], [0.1, 0.2], atol=1e-12)
