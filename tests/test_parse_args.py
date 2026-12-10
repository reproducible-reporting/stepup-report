# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""The command-line arguments of the StepUp Report commands resemble their API functions."""

import importlib

import pytest

from stepup.core.path import Path


def parse_args(module: str, argv: list[str]):
    return importlib.import_module(f"stepup.report.{module}").parse_args(argv)


@pytest.mark.parametrize(
    ("module", "inputs", "dest", "path_out"),
    [
        pytest.param("add_notes_pdf", ["doc.pdf", "notes.pdf"], "out/", "out/doc.pdf"),
        pytest.param("add_notes_pdf", ["doc.pdf", "notes.pdf"], "x.pdf", "x.pdf"),
        ("sanitize_bibtex", ["refs.bib"], None, None),
        ("sanitize_bibtex", ["refs.bib"], "clean/", "clean/refs.bib"),
        ("sanitize_bibtex", ["refs.bib"], "clean.bib", "clean.bib"),
        ("compile_tectonic", ["doc.tex"], None, "doc.pdf"),
        ("compile_tectonic", ["doc.tex"], "out/", "out/doc.pdf"),
        ("compile_typst", ["doc.typ"], None, "doc.pdf"),
        ("compile_typst", ["doc.typ"], "out/", "out/doc.pdf"),
        ("compile_typst", ["doc.typ"], "doc-{p}.png", "doc-{p}.png"),
        ("convert_inkscape", ["fig.svg"], None, "fig.pdf"),
        ("convert_inkscape", ["fig.svg"], "out/", "out/fig.pdf"),
        ("convert_inkscape", ["fig.svg"], "fig.png", "fig.png"),
        ("convert_markdown", ["doc.md"], None, "doc.html"),
        ("convert_markdown", ["doc.md"], "out/", "out/doc.html"),
        ("convert_weasyprint", ["doc.html"], None, "doc.pdf"),
        ("convert_weasyprint", ["doc.html"], "out/", "out/doc.pdf"),
        ("diff_latex", ["old.tex", "new.tex"], "out/", "out/new.tex"),
        ("diff_latex", ["old.bbl", "new.bbl"], "diff.BBL", "diff.BBL"),
        ("flatten_latex", ["doc.tex"], None, "doc-flat.tex"),
        ("flatten_latex", ["doc.tex"], "out/", "out/doc.tex"),
        ("flatten_latex", ["doc.tex"], "flat.tex", "flat.tex"),
        pytest.param("nup_pdf", ["doc.pdf"], "out/", "out/doc.pdf"),
        pytest.param("rasterize_pdf", ["doc.pdf"], "out/", "out/doc.pdf"),
        pytest.param("rasterize_pdf", ["doc.pdf"], "p{p}.png", "p{p}.png"),
        ("unplot", ["plot.svg"], None, "plot.json"),
        ("unplot", ["plot.svg"], "out/", "out/plot.json"),
    ],
)
def test_dest(module: str, inputs: list[str], dest: str | None, path_out: str | None):
    argv = inputs if dest is None else [*inputs, dest]
    assert parse_args(module, argv).path_out == path_out


@pytest.mark.parametrize(
    ("module", "inputs", "suggestion"),
    [
        pytest.param("add_notes_pdf", ["doc.pdf", "notes.pdf"], "out/doc.pdf"),
        ("sanitize_bibtex", ["refs.bib"], "out/refs.bib"),
        ("compile_typst", ["doc.typ"], "out/doc.pdf"),
        ("convert_inkscape", ["fig.svg"], "out/fig.pdf"),
        ("convert_markdown", ["doc.md"], "out/doc.html"),
        ("convert_weasyprint", ["doc.html"], "out/doc.pdf"),
        ("diff_latex", ["old.tex", "new.tex"], "out/new.tex"),
        ("flatten_latex", ["doc.tex"], "out/doc.tex"),
        pytest.param("nup_pdf", ["doc.pdf"], "out/doc.pdf"),
        pytest.param("rasterize_pdf", ["doc.pdf"], "out/doc.pdf"),
        ("unplot", ["plot.svg"], "out/plot.json"),
    ],
)
def test_dest_existing_dir_without_slash(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture,
    path_tmp: Path,
    module: str,
    inputs: list[str],
    suggestion: str,
):
    monkeypatch.chdir(path_tmp)
    Path("out").mkdir()
    with pytest.raises(SystemExit) as excinfo:
        parse_args(module, [*inputs, "out"])
    assert excinfo.value.code == 2
    message = f"`dest` must end with / for a directory, got out. Use out/ to write {suggestion}."
    assert message in capsys.readouterr().err


@pytest.mark.parametrize("dest", ["a.pdf", "./A.PDF", "sub/../b.pdf"])
def test_cat_pdf_dest_is_input(dest: str, capsys: pytest.CaptureFixture):
    with pytest.raises(SystemExit) as excinfo:
        parse_args("cat_pdf", ["a.pdf", "b.pdf", dest])
    assert excinfo.value.code == 2
    assert "`dest` must give an output path other than the input" in capsys.readouterr().err


@pytest.mark.parametrize("dest", [None, "out/"])
def test_compile_tectonic_dest(dest: str | None):
    argv = ["doc.tex"] if dest is None else ["doc.tex", dest]
    assert parse_args("compile_tectonic", argv).dest == dest


@pytest.mark.parametrize("dest", ["doc.pdf", "out", "existing"])
def test_compile_tectonic_dest_without_slash(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture, path_tmp: Path, dest: str
):
    """The missing slash is reported, whatever the extension of `dest` and whether it exists."""
    monkeypatch.chdir(path_tmp)
    Path("existing").mkdir()
    with pytest.raises(SystemExit) as excinfo:
        parse_args("compile_tectonic", ["doc.tex", dest])
    assert excinfo.value.code == 2
    message = f"`dest` must be a directory with a trailing slash, got {dest}."
    assert message in capsys.readouterr().err


def test_compile_tectonic_args():
    args = parse_args("compile_tectonic", ["doc.tex", "out/", "--tectonic-args=-Z shell-escape"])
    assert args.dest == "out/"
    assert args.tectonic_args == ["-Z", "shell-escape"]


def test_compile_latex_args():
    args = parse_args("compile_latex", ["doc.tex", "--latex-args=-shell-escape -halt-on-error"])
    assert args.latex_args == ["-shell-escape", "-halt-on-error"]
    assert parse_args("compile_latex", ["doc.tex"]).latex_args == []


def test_compile_latex_args_jobname(capsys: pytest.CaptureFixture):
    with pytest.raises(SystemExit):
        parse_args("compile_latex", ["doc.tex", "--latex-args=-jobname=x"])
    assert "`--latex-args` must not contain '-jobname=x', because" in capsys.readouterr().err


def test_convert_weasyprint_args():
    args = parse_args("convert_weasyprint", ["doc.html", "--weasyprint-args=--pdf-variant 'a b'"])
    assert args.path_out == "doc.pdf"
    assert args.weasyprint_args == ["--pdf-variant", "a b"]
    assert parse_args("convert_weasyprint", ["doc.html"]).weasyprint_args == []


@pytest.mark.parametrize(
    ("module", "argv", "option"),
    [
        ("compile_latex", ["doc.tex"], "--latex-args"),
        ("convert_weasyprint", ["doc.html"], "--weasyprint-args"),
    ],
)
def test_extra_args_unbalanced_quote(
    module: str, argv: list[str], option: str, capsys: pytest.CaptureFixture
):
    with pytest.raises(SystemExit):
        parse_args(module, [*argv, f"{option}=Toon's"])
    assert f"Cannot split `{option}` like a shell command" in capsys.readouterr().err


def test_compile_typst_args():
    argv = [
        "doc.typ",
        "doc.png",
        "--root=..",
        "--sys-input",
        "a=1",
        "b=2",
        "--sys-input-path",
        "c=data/x.json",
        "two words=../y z.csv",
        "--sys-input-path=d=/abs/w.txt",
        "--typst-args=--pages 2",
    ]
    args = parse_args("compile_typst", argv)
    assert args.path_out == "doc.png"
    assert args.root == ".."
    assert args.sys_inputs == ["a=1", "b=2"]
    assert args.sys_input_paths == {
        "c": "data/x.json",
        "two words": "../y z.csv",
        "d": "/abs/w.txt",
    }
    assert args.typst_args == ["--pages", "2"]
    args = parse_args("compile_typst", ["doc.typ"])
    assert args.root is None
    assert args.sys_input_paths == {}


@pytest.mark.parametrize(
    ("typst_args", "reason"),
    [
        ("--root ..", "the project root is set with `--root`"),
        ("--ppi 300", "the resolution is set with `--resolution`"),
        ("-fsvg", "the output format follows from the extension of `dest`"),
        ("--deps-format make", "sr-compile-typst writes the dependency file"),
    ],
)
def test_compile_typst_rejected_typst_args(
    typst_args: str, reason: str, capsys: pytest.CaptureFixture
):
    with pytest.raises(SystemExit) as excinfo:
        parse_args("compile_typst", ["doc.typ", f"--typst-args={typst_args}"])
    assert excinfo.value.code == 2
    word = typst_args.split(maxsplit=1)[0]
    message = f"`--typst-args` must not contain {word!r}, because {reason}"
    assert message in capsys.readouterr().err


@pytest.mark.parametrize(
    ("keyval", "message"),
    [
        ("a", "`--sys-input` must be KEY=VALUE, got 'a'."),
        ("=1", "A key of `--sys-input` must be a non-empty string, got ''."),
        (" a=1", "A key of `--sys-input` cannot start or end with whitespace, got ' a'."),
        ("-x=1", "A key of `--sys-input` cannot start with '-', got '-x'."),
        ("a=1 ", "A value of `--sys-input` cannot start or end with whitespace, got '1 ' for 'a'."),
    ],
)
def test_compile_typst_sys_input_invalid(keyval: str, message: str, capsys: pytest.CaptureFixture):
    with pytest.raises(SystemExit):
        parse_args("compile_typst", ["doc.typ", f"--sys-input={keyval}"])
    assert message in capsys.readouterr().err


@pytest.mark.parametrize(
    ("argv", "message"),
    [
        (["--sys-input-path=a"], "`--sys-input-path` must be KEY=PATH, got 'a'."),
        (["--sys-input-path=-x=a"], "A key of `--sys-input-path` cannot start with '-', got '-x'."),
        (
            ["--sys-input-path=a=x "],
            "A value of `--sys-input-path` cannot start or end with whitespace, got 'x ' for 'a'.",
        ),
        (
            ["--sys-input=a=1", "--sys-input-path=a=x"],
            "The key 'a' appears in both `--sys-input` and `--sys-input-path`.",
        ),
    ],
)
def test_compile_typst_sys_input_path_invalid(
    argv: list[str], message: str, capsys: pytest.CaptureFixture
):
    with pytest.raises(SystemExit):
        parse_args("compile_typst", ["doc.typ", *argv])
    assert message in capsys.readouterr().err


@pytest.mark.parametrize(
    ("module", "inp", "dest", "expected"),
    [
        ("compile_typst", "doc.typ", "doc-{p}.pdf", "`.svg` or `.png`"),
        ("compile_typst", "doc.typ", "doc-{0p}.html", "`.svg` or `.png`"),
        ("compile_typst", "doc.typ", "doc-{t}.PDF", "`.svg` or `.png`"),
        pytest.param("rasterize_pdf", "doc.pdf", "doc-{p}.pdf", "`.png`"),
        pytest.param("rasterize_pdf", "doc.pdf", "doc-{0p}.PDF", "`.png`"),
        pytest.param("rasterize_pdf", "doc.pdf", "doc-{t}.pdf", "`.png`"),
    ],
)
def test_page_placeholder_wrong_extension(
    module: str, inp: str, dest: str, expected: str, capsys: pytest.CaptureFixture
):
    with pytest.raises(SystemExit) as excinfo:
        parse_args(module, [inp, dest])
    assert excinfo.value.code == 2
    message = (
        "`dest` may only contain page placeholders "
        f"when it has the extension {expected}, got {dest}."
    )
    assert message in capsys.readouterr().err


@pytest.mark.parametrize(
    ("module", "inp", "dest"),
    [
        ("compile_typst", "doc.typ", "out{p}/x.svg"),
        ("compile_typst", "doc.typ", "a/{t}/b/x-{p}.png"),
        ("rasterize_pdf", "doc.pdf", "out{p}/x.png"),
        ("rasterize_pdf", "doc.pdf", "out-{0p}/x-{0p}.png"),
    ],
)
def test_page_placeholder_in_directory(
    module: str, inp: str, dest: str, capsys: pytest.CaptureFixture
):
    with pytest.raises(SystemExit) as excinfo:
        parse_args(module, [inp, dest])
    assert excinfo.value.code == 2
    message = (
        "`dest` may only contain page placeholders in the name of the file, "
        f"not in its directory, got {dest}."
    )
    assert message in capsys.readouterr().err


@pytest.mark.parametrize(
    ("module", "argv", "message"),
    [
        ("check_hrefs", ["doc.md", "--config=c.json"], "`--config` must have the extension"),
        ("sanitize_bibtex", ["refs.bib", "--config=c.toml"], "`--config` must have the extension"),
        ("convert_markdown", ["doc.md", "--css", "a.css", "b.txt"], "`--css` must have"),
        (
            "convert_markdown",
            ["doc.md", "--css", "https://example.com/a.css"],
            "`--css` must contain local files, not URLs",
        ),
        ("compile_latex", ["doc.tex", "--info=i.txt"], "`--info` must have"),
        ("compile_tectonic", ["doc.tex", "--info=i.txt"], "`--info` must have"),
        ("compile_typst", ["doc.typ", "--info=i.txt"], "`--info` must have"),
        ("convert_inkscape", ["fig.svg", "--info=i.txt"], "`--info` must have"),
        ("convert_markdown", ["doc.md", "--info=i.txt"], "`--info` must have"),
        ("convert_weasyprint", ["doc.html", "--info=i.txt"], "`--info` must have"),
        ("flatten_latex", ["doc.tex", "--info=i.txt"], "`--info` must have"),
        pytest.param(
            "rasterize_pdf",
            ["doc.pdf", "out/", "--info=i.txt"],
            "`--info` must have",
        ),
    ],
)
def test_auxiliary_extension(
    module: str, argv: list[str], message: str, capsys: pytest.CaptureFixture
):
    """The extension of a configuration, style or step info file is checked."""
    with pytest.raises(SystemExit) as excinfo:
        parse_args(module, argv)
    assert excinfo.value.code == 2
    assert message in capsys.readouterr().err


def test_sanitize_bibtex_dest_checked_first(capsys: pytest.CaptureFixture):
    """`dest` is checked right after the BibTeX file, as in the other parsers."""
    with pytest.raises(SystemExit):
        parse_args("sanitize_bibtex", ["refs.bib", "out.txt", "--cites=p.log", "--config=c.toml"])
    assert "`dest` must have" in capsys.readouterr().err


def test_compile_typst_sys_input_key():
    args = parse_args("compile_typst", ["doc.typ", "--sys-input", "a-b=x=y", "two words="])
    assert args.sys_inputs == ["a-b=x=y", "two words="]


@pytest.mark.parametrize(
    ("module", "path_src", "option", "values", "attr", "default"),
    [
        ("compile_typst", "doc.typ", "--sys-input", ["a=1", "b=2", "c=3"], "sys_inputs", []),
        ("convert_markdown", "doc.md", "--css", ["a.css", "b.css", "c.css"], "css", []),
        ("sanitize_bibtex", "refs.bib", "--cites", ["a.aux", "b.aux", "c.aux"], "cites", []),
    ],
)
def test_args_repeated_option(
    module: str,
    path_src: str,
    option: str,
    values: list[str],
    attr: str,
    default: list[str],
):
    argv = [path_src, option, values[0], values[1], option, values[2]]
    assert getattr(parse_args(module, argv), attr) == values
    assert getattr(parse_args(module, [path_src]), attr) == default


@pytest.mark.parametrize("dest", ["v1/", "v1/Paper.TEX"])
def test_diff_latex_dest_is_old(dest: str, capsys: pytest.CaptureFixture):
    with pytest.raises(SystemExit) as excinfo:
        parse_args("diff_latex", ["v1/paper.tex", "v2/paper.tex", dest])
    assert excinfo.value.code == 2
    assert "`dest` must give an output path other than the input" in capsys.readouterr().err


@pytest.mark.parametrize("dest", ["notes.pdf", "./NOTES.pdf"])
def test_add_notes_pdf_dest_is_notes(dest: str, capsys: pytest.CaptureFixture):
    with pytest.raises(SystemExit) as excinfo:
        parse_args("add_notes_pdf", ["slides.pdf", "notes.pdf", dest])
    assert excinfo.value.code == 2
    assert "`dest` must give an output path other than the input" in capsys.readouterr().err


def test_diff_latex_args():
    argv = ["old.tex", "new.tex", "diff.tex", "--latexdiff=ld", "--latexdiff-args=--type=CFONT"]
    args = parse_args("diff_latex", argv)
    assert args.latexdiff == "ld"
    assert args.latexdiff_args == ["--type=CFONT"]
    args = parse_args("diff_latex", ["old.tex", "new.tex", "diff.tex"])
    assert args.latexdiff is None
    assert args.latexdiff_args == []


def test_diff_latex_args_unbalanced_quote(capsys: pytest.CaptureFixture):
    with pytest.raises(SystemExit):
        parse_args("diff_latex", ["old.tex", "new.tex", "diff.tex", "--latexdiff-args=Toon's"])
    assert "Cannot split `--latexdiff-args` like a shell command" in capsys.readouterr().err


def test_convert_inkscape_args():
    args = parse_args("convert_inkscape", ["fig.svg", "--inkscape=ink", "--inkscape-args=-T"])
    assert args.path_out == "fig.pdf"
    assert args.inkscape == "ink"
    assert args.inkscape_args == ["-T"]
    assert args.resolution is None


@pytest.mark.parametrize("dest", ["fig.png", "fig.pdf"])
def test_convert_inkscape_resolution(dest: str):
    assert parse_args("convert_inkscape", ["fig.svg", dest, "--resolution=300"]).resolution == 300


@pytest.mark.parametrize(
    "inkscape_args", ["--export-dpi=300", "--export-dpi 300", "-d 300", "-Td 300"]
)
def test_convert_inkscape_args_dpi(capsys: pytest.CaptureFixture, inkscape_args: str):
    with pytest.raises(SystemExit):
        parse_args("convert_inkscape", ["fig.svg", f"--inkscape-args={inkscape_args}"])
    word = inkscape_args.split(maxsplit=1)[0]
    assert (
        f"`--inkscape-args` must not contain {word!r}, "
        "because the resolution is set with `--resolution`." in capsys.readouterr().err
    )


@pytest.mark.parametrize("module", ["compile_tectonic", "compile_typst", "convert_inkscape"])
def test_args_omitted(module: str):
    path_src = {"compile_tectonic": "doc.tex", "compile_typst": "doc.typ"}.get(module, "fig.svg")
    name = module.split("_")[1]
    assert getattr(parse_args(module, [path_src]), f"{name}_args") == []


@pytest.mark.parametrize("module", ["compile_tectonic", "compile_typst", "convert_inkscape"])
def test_args_unbalanced_quote(capsys: pytest.CaptureFixture, module: str):
    path_src = {"compile_tectonic": "doc.tex", "compile_typst": "doc.typ"}.get(module, "fig.svg")
    option = f"--{module.split('_')[1]}-args"
    with pytest.raises(SystemExit):
        parse_args(module, [path_src, f"{option}=--title=Toon's"])
    assert f"Cannot split `{option}` like a shell command" in capsys.readouterr().err


@pytest.mark.parametrize("value", ["0", "-5"])
@pytest.mark.parametrize(
    ("module", "inputs", "name"),
    [
        ("compile_typst", ["doc.typ", "doc.png"], "resolution"),
        ("convert_inkscape", ["fig.svg", "fig.png"], "resolution"),
        pytest.param("nup_pdf", ["doc.pdf", "out.pdf"], "nrow"),
        pytest.param("nup_pdf", ["doc.pdf", "out.pdf"], "ncol"),
        pytest.param("rasterize_pdf", ["doc.pdf", "out.pdf"], "resolution"),
        pytest.param("rasterize_pdf", ["doc.pdf", "out.pdf"], "quality"),
    ],
)
def test_not_positive(
    capsys: pytest.CaptureFixture, module: str, inputs: list[str], name: str, value: str
):
    with pytest.raises(SystemExit):
        parse_args(module, [*inputs, f"--{name}={value}"])
    assert (
        f"`--{name}` must be a strictly positive integer, got {value}." in capsys.readouterr().err
    )


@pytest.mark.parametrize("value", ["-1", "nan", "inf"])
def test_nup_pdf_margin_invalid(capsys: pytest.CaptureFixture, value: str):
    with pytest.raises(SystemExit):
        parse_args("nup_pdf", ["doc.pdf", "out.pdf", f"--margin={value}"])
    assert "`--margin` must be a finite non-negative number" in capsys.readouterr().err


def test_nup_pdf_margin_zero():
    assert parse_args("nup_pdf", ["doc.pdf", "out.pdf", "--margin=0"]).margin == 0.0


@pytest.mark.parametrize("value", ["A3", "letter", "a4-l", "Legal-P"])
def test_nup_pdf_page_format(value: str):
    assert parse_args("nup_pdf", ["doc.pdf", "out.pdf", f"--page-format={value}"]).page_format == (
        value
    )


def test_nup_pdf_page_format_invalid(capsys: pytest.CaptureFixture):
    with pytest.raises(SystemExit):
        parse_args("nup_pdf", ["doc.pdf", "out.pdf", "--page-format=bogus"])
    err = capsys.readouterr().err
    assert "`--page-format` must be a page format known to PyMuPDF, " in err
    assert "got 'bogus'." in err


@pytest.mark.parametrize("value", ["1", "0", "-5"])
def test_compile_latex_max_runs_invalid(capsys: pytest.CaptureFixture, value: str):
    with pytest.raises(SystemExit):
        parse_args("compile_latex", ["doc.tex", f"--max-runs={value}"])
    assert f"`--max-runs` must be an integer of at least 2, got {value}." in capsys.readouterr().err


def test_rasterize_pdf_pdf_quality():
    assert parse_args("rasterize_pdf", ["doc.pdf", "out.PDF", "--quality=80"]).quality == 80


def test_compile_typst_png_resolution():
    assert parse_args("compile_typst", ["doc.typ", "doc.PNG", "--resolution=300"]).resolution == 300


def test_compile_latex_bibtex():
    assert parse_args("compile_latex", ["doc.tex", "--bibtex=bibtexu"]).bibtex == "bibtexu"


@pytest.mark.parametrize(
    ("module", "argv", "message"),
    [
        (
            "compile_typst",
            ["doc.typ", "--resolution=300"],
            "`--resolution` only applies to PNG output, got doc.pdf.",
        ),
        (
            "compile_typst",
            ["doc.typ", "doc.svg", "--resolution=300"],
            "`--resolution` only applies to PNG output, got doc.svg.",
        ),
        (
            "rasterize_pdf",
            ["doc.pdf", "out.png", "--quality=80"],
            "`--quality` only applies to PDF output, got out.png.",
        ),
        (
            "compile_latex",
            ["doc.tex", "--no-make-bbl", "--bibtex=bibtexu"],
            "`--bibtex` does not apply with `--no-make-bbl`.",
        ),
        (
            "sanitize_bibtex",
            ["refs.bib", "clean.bib", "--fix"],
            "`dest` and `--fix` are mutually exclusive.",
        ),
    ],
)
def test_option_without_effect(
    capsys: pytest.CaptureFixture, module: str, argv: list[str], message: str
):
    with pytest.raises(SystemExit):
        parse_args(module, argv)
    assert message in capsys.readouterr().err


@pytest.mark.parametrize(
    ("argv", "message"),
    [
        (
            ["doc.pdf", "out.png", "--quality=0"],
            "`--quality` must be a strictly positive integer, got 0.",
        ),
        (
            ["doc.pdf", "out.pdf", "--quality=101"],
            "`--quality` must be at most 100, got 101.",
        ),
    ],
)
def test_rasterize_pdf_usage_error(capsys: pytest.CaptureFixture, argv: list[str], message: str):
    with pytest.raises(SystemExit):
        parse_args("rasterize_pdf", argv)
    assert message in capsys.readouterr().err
