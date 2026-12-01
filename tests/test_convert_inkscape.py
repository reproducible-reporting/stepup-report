# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.convert_inkscape."""

import os
import shlex

import pytest

from stepup.core.path import Path
from stepup.report.convert_inkscape import main

SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"/>\n'


@pytest.mark.parametrize("name_out", ["fig.png", "fig.PNG"])
def test_main_output_name(monkeypatch, path_tmp: Path, name_out: str):
    """The output gets the declared name, also when its extension is not in lower case."""
    commands = []

    def fake_run_subprocess(command: str):
        """Write the output in the way of Inkscape 1.4.4."""
        argv = shlex.split(command)
        commands.append(argv)
        path_export = Path(argv[-2].removeprefix("--export-filename="))
        path_export = path_export.stripext() + "." + argv[-1].removeprefix("--export-type=")
        Path(path_export).write_text("fake", encoding="utf-8")

    monkeypatch.setattr("stepup.report.convert_inkscape.run_subprocess", fake_run_subprocess)
    monkeypatch.delenv("STEPUP_REPORT_INKSCAPE", raising=False)
    monkeypatch.delenv("STEPUP_REPORT_INKSCAPE_PNG_ARGS", raising=False)
    (path_tmp / "fig.svg").write_text(SVG, encoding="utf-8")
    main([path_tmp / "fig.svg", path_tmp / name_out])
    (argv,) = commands
    assert argv[-1] == "--export-type=png"
    assert sorted(os.listdir(path_tmp)) == sorted(["fig.svg", name_out])
    assert (path_tmp / name_out).read_text(encoding="utf-8") == "fake"
