# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.convert_inkscape."""

import os
import shlex

import pytest
from conftest import raises_reported_error, record_amended_env

from stepup.core.path import Path
from stepup.report.convert_inkscape import main, search_svg_deps
from stepup.report.tool_env import INKSCAPE_ENV_VARS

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
    (path_tmp / "fig.svg").write_text(SVG, encoding="utf-8")
    main([path_tmp / "fig.svg", path_tmp / name_out])
    (argv,) = commands
    assert argv[-1] == "--export-type=png"
    assert sorted(os.listdir(path_tmp)) == sorted(["fig.svg", name_out])
    assert (path_tmp / name_out).read_text(encoding="utf-8") == "fake"


@pytest.mark.parametrize("name_out", ["fig.pdf", "fig.PDF"])
def test_main_unwritten_output(
    monkeypatch, path_tmp: Path, capsys: pytest.CaptureFixture, name_out: str
):
    """An Inkscape that exits with `0` without writing fails the step, and the old output is gone.

    Inkscape 1.4.4 behaves this way when it cannot write the exported file.
    """
    path_inkscape = path_tmp / "fake-inkscape"
    path_inkscape.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    path_inkscape.chmod(0o755)
    (path_tmp / "fig.svg").write_text(SVG, encoding="utf-8")
    (path_tmp / name_out).write_text("old", encoding="utf-8")
    with raises_reported_error(
        capsys,
        "sr-convert-inkscape",
        rf".*fake-inkscape succeeded without writing .*{name_out}\.",
    ):
        main([path_tmp / "fig.svg", path_tmp / name_out, f"--inkscape={path_inkscape}"])
    assert sorted(os.listdir(path_tmp)) == ["fake-inkscape", "fig.svg"]


@pytest.mark.parametrize("name_out", ["fig.png", "fig.pdf"])
@pytest.mark.parametrize("resolution", [None, 300])
def test_main_resolution(monkeypatch, path_tmp: Path, name_out: str, resolution: int | None):
    """Inkscape receives `--export-dpi` only with `--resolution`, for both output formats."""
    commands = []

    def fake_run_subprocess(command: str):
        commands.append(shlex.split(command))
        (path_tmp / name_out).write_text("fake", encoding="utf-8")

    monkeypatch.setattr("stepup.report.convert_inkscape.run_subprocess", fake_run_subprocess)
    monkeypatch.delenv("STEPUP_REPORT_INKSCAPE", raising=False)
    (path_tmp / "fig.svg").write_text(SVG, encoding="utf-8")
    argv = [path_tmp / "fig.svg", path_tmp / name_out, "--inkscape-args=-T"]
    if resolution is not None:
        argv.append(f"--resolution={resolution}")
    main(argv)
    (words,) = commands
    dpi_words = [word for word in words if word.startswith("--export-dpi")]
    if resolution is None:
        assert dpi_words == []
    else:
        assert dpi_words == [f"--export-dpi={resolution}"]
    assert "-T" in words


@pytest.mark.parametrize(
    "inkscape_args", ["--export-dpi=300", "--export-dpi 300", "-d 300", "-Td 300", "-dT 300"]
)
def test_main_rejected_inkscape_args(
    monkeypatch, path_tmp: Path, capsys: pytest.CaptureFixture, inkscape_args: str
):
    monkeypatch.setattr(
        "stepup.report.convert_inkscape.run_subprocess",
        lambda command: pytest.fail("Inkscape must not run."),
    )
    (path_tmp / "fig.svg").write_text(SVG, encoding="utf-8")
    with pytest.raises(SystemExit) as excinfo:
        main([path_tmp / "fig.svg", path_tmp / "fig.png", f"--inkscape-args={inkscape_args}"])
    assert excinfo.value.code == 2
    word = inkscape_args.split(maxsplit=1)[0]
    assert f"`--inkscape-args` must not contain {word!r}" in capsys.readouterr().err


def test_main_env_deps(monkeypatch, path_tmp: Path):
    """The step depends on the variables of Inkscape."""
    amended_env = record_amended_env(monkeypatch, "stepup.report.convert_inkscape")
    monkeypatch.setattr(
        "stepup.report.convert_inkscape.run_subprocess",
        lambda command: (path_tmp / "fig.pdf").write_text("fake", encoding="utf-8"),
    )
    monkeypatch.delenv("STEPUP_REPORT_INKSCAPE", raising=False)
    (path_tmp / "fig.svg").write_text(SVG, encoding="utf-8")
    main([path_tmp / "fig.svg"])
    assert sorted(amended_env) == sorted(INKSCAPE_ENV_VARS)


def write_svg_with_images(path: Path, *hrefs: str):
    """Write an SVG file that embeds the given images."""
    images = "".join(f'<image href="{href}"/>' for href in hrefs)
    path.write_text(f'<svg xmlns="http://www.w3.org/2000/svg">{images}</svg>\n', encoding="utf-8")


@pytest.mark.timeout(5)
def test_search_svg_deps_cycle(path_tmp: Path):
    """SVG files that refer to each other, or to themselves, are scanned once."""
    write_svg_with_images(path_tmp / "a.svg", "b.svg", "a.svg")
    write_svg_with_images(path_tmp / "b.svg", "a.svg", "c.png")
    assert search_svg_deps(path_tmp / "a.svg") == [path_tmp / "b.svg", path_tmp / "c.png"]


@pytest.mark.timeout(5)
def test_search_svg_deps_cycle_across_directories(path_tmp: Path):
    """A cycle through another directory is recognized, however the paths are spelled."""
    (path_tmp / "sub").mkdir()
    write_svg_with_images(path_tmp / "a.svg", "sub/b.svg")
    write_svg_with_images(path_tmp / "sub/b.svg", "../a.svg", "c.png")
    assert search_svg_deps(path_tmp / "a.svg") == [path_tmp / "sub/b.svg", path_tmp / "sub/c.png"]


@pytest.mark.timeout(5)
def test_search_svg_deps_dotted_self_reference(path_tmp: Path):
    """A reference to the file itself, with a leading `./`, is not scanned again."""
    write_svg_with_images(path_tmp / "self.svg", "./self.svg", "./c.png")
    assert search_svg_deps(path_tmp / "self.svg") == [path_tmp / "c.png"]


def test_search_svg_deps_duplicates(path_tmp: Path):
    """An image that is referenced more than once is listed once."""
    write_svg_with_images(path_tmp / "a.svg", "c.png", "b.svg", "c.png")
    write_svg_with_images(path_tmp / "b.svg", "c.png", "d.png")
    assert search_svg_deps(path_tmp / "a.svg") == [
        path_tmp / "c.png",
        path_tmp / "b.svg",
        path_tmp / "d.png",
    ]


def test_search_svg_deps_url_syntax(path_tmp: Path):
    """Percent-encoding, fragments and non-file schemes are interpreted as URLs."""
    write_svg_with_images(
        path_tmp / "a.svg", "my%20fig.png", "fig.png#frag", "tel:+123", "https://example.com/x.png"
    )
    assert search_svg_deps(path_tmp / "a.svg") == [path_tmp / "my fig.png", path_tmp / "fig.png"]


def test_search_svg_deps_absolute_path(path_tmp: Path):
    """A reference that starts with a slash is an absolute path, also when percent-encoded."""
    path_img = (path_tmp / "my fig.png").absolute()
    write_svg_with_images(
        path_tmp / "a.svg", path_img, path_img.replace(" ", "%20"), "//host/x.png", "c.png"
    )
    assert search_svg_deps(path_tmp / "a.svg") == [path_img, path_tmp / "c.png"]


def test_main_absolute_path_filter(monkeypatch, path_tmp: Path):
    """An image with an absolute path is an input when it is inside `${STEPUP_ROOT}`."""
    inputs = []
    monkeypatch.setattr(
        "stepup.report.convert_inkscape.amend", lambda *, inp, env: inputs.extend(inp)
    )
    monkeypatch.setattr(
        "stepup.report.convert_inkscape.run_subprocess",
        lambda command: Path("fig.pdf").write_text("fake", encoding="utf-8"),
    )
    path_root = (path_tmp / "root").absolute()
    path_root.mkdir()
    monkeypatch.chdir(path_root)
    monkeypatch.setenv("STEPUP_ROOT", str(path_root))
    monkeypatch.delenv("STEPUP_PATH_FILTER", raising=False)
    write_svg_with_images(
        Path("fig.svg"), path_root / "inside.png", (path_tmp / "outside.png").absolute()
    )
    main(["fig.svg"])
    assert inputs == [Path("inside.png")]


def test_search_svg_deps_missing_svg(path_tmp: Path):
    """A missing SVG file is listed but not scanned, so that StepUp can wait for it."""
    write_svg_with_images(path_tmp / "a.svg", "b.svg", "c.png")
    assert search_svg_deps(path_tmp / "a.svg") == [path_tmp / "b.svg", path_tmp / "c.png"]


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (
            '<svg xmlns="http://www.w3.org/2000/svg"><image href="c.png"\n',
            r"Cannot parse the SVG file '.*b\.svg': unclosed token: line 1, column 40",
        ),
        (
            '<!DOCTYPE svg [<!ENTITY a "x">]><svg xmlns="http://www.w3.org/2000/svg">&a;</svg>\n',
            r"Cannot parse the SVG file '.*b\.svg', which contains a forbidden construct: "
            r"EntitiesForbidden",
        ),
    ],
)
def test_main_malformed_svg(
    monkeypatch, path_tmp: Path, capsys: pytest.CaptureFixture, content: str, message: str
):
    """A malformed SVG file, also an included one, is reported before Inkscape runs."""
    commands = []
    monkeypatch.setattr("stepup.report.convert_inkscape.run_subprocess", commands.append)
    write_svg_with_images(path_tmp / "a.svg", "b.svg")
    (path_tmp / "b.svg").write_text(content, encoding="utf-8")
    with raises_reported_error(capsys, "sr-convert-inkscape", message):
        main([path_tmp / "a.svg"])
    assert commands == []


def test_main_unreadable_svg(monkeypatch, path_tmp: Path, capsys: pytest.CaptureFixture):
    """An included SVG file that cannot be read is reported before Inkscape runs."""
    commands = []
    monkeypatch.setattr("stepup.report.convert_inkscape.run_subprocess", commands.append)
    write_svg_with_images(path_tmp / "a.svg", "b.svg")
    (path_tmp / "b.svg").mkdir()
    with raises_reported_error(
        capsys, "sr-convert-inkscape", r"Cannot read the SVG file '.*b\.svg': Is a directory$"
    ):
        main([path_tmp / "a.svg"])
    assert commands == []
