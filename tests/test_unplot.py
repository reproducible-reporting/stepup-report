# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.unplot."""

import json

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
