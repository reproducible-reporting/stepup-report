# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.convert_weasyprint."""

import pathlib
import sys

import pytest
from conftest import has_weasyprint_libraries, raises_reported_error, record_amended_env

from stepup.core.exceptions import ReportedError
from stepup.core.path import Path
from stepup.report.convert_weasyprint import file_urls_to_paths, main, run_weasyprint
from stepup.report.tool_env import WEASYPRINT_ENV_VARS

requires_weasyprint = pytest.mark.skipif(
    not has_weasyprint_libraries(), reason="No libraries for WeasyPrint"
)


@pytest.mark.parametrize(
    ("option", "extra"),
    [
        ([], ["--pdf-variant", "pdf/a-3b"]),
        (["--weasyprint-args="], []),
        (["--weasyprint-args=-u x"], ["-u", "x"]),
    ],
)
def test_main_weasyprint_args(monkeypatch, path_tmp: Path, option: list[str], extra: list[str]):
    """An omitted option falls back to the variable, while an empty one adds nothing."""
    calls = []
    monkeypatch.setattr(
        "stepup.report.convert_weasyprint.run_weasyprint", lambda argv, urls: calls.append(argv)
    )
    monkeypatch.setenv("STEPUP_REPORT_WEASYPRINT_ARGS", "--pdf-variant pdf/a-3b")
    path_html = path_tmp / "doc.html"
    path_html.write_text("<html><body></body></html>", encoding="utf-8")
    main([path_html, *option])
    (argv,) = calls
    assert argv == [*extra, path_html, path_tmp / "doc.pdf"]


def test_main_env_args_unbalanced_quote(monkeypatch, capsys, path_tmp: Path):
    """An unbalanced quote in the variable is reported before WeasyPrint runs."""
    calls = []
    monkeypatch.setattr(
        "stepup.report.convert_weasyprint.run_weasyprint", lambda argv, urls: calls.append(argv)
    )
    monkeypatch.setenv("STEPUP_REPORT_WEASYPRINT_ARGS", "--title=Toon's")
    path_html = path_tmp / "doc.html"
    path_html.write_text("", encoding="utf-8")
    with raises_reported_error(
        capsys, "sr-convert-weasyprint", "Cannot split STEPUP_REPORT_WEASYPRINT_ARGS"
    ):
        main([path_html])
    assert calls == []


def test_main_amend_after_failure(monkeypatch, capsys, path_tmp: Path):
    """The loaded files are inputs, also when WeasyPrint fails."""
    monkeypatch.chdir(path_tmp)
    monkeypatch.setenv("STEPUP_ROOT", str(path_tmp))
    amended = []

    def fake_amend(*, inp=None, env=()):
        if inp is not None:
            amended.append(sorted(inp))

    monkeypatch.setattr("stepup.report.convert_weasyprint.amend", fake_amend)

    def fail(argv: list[str], urls: list[str]):
        urls.append(pathlib.Path(path_tmp, "missing.png").absolute().as_uri())
        raise ReportedError("WeasyPrint failed: something")

    monkeypatch.setattr("stepup.report.convert_weasyprint.run_weasyprint", fail)
    Path("doc.html").write_text("<html><body></body></html>", encoding="utf-8")
    with raises_reported_error(capsys, "sr-convert-weasyprint", "WeasyPrint failed: something"):
        main(["doc.html"])
    assert amended == [["missing.png"]]


@requires_weasyprint
def test_main_directory_references(monkeypatch, path_tmp: Path):
    """References to directories are not inputs, whether or not the directory exists."""
    monkeypatch.chdir(path_tmp)
    monkeypatch.setenv("STEPUP_ROOT", str(path_tmp))
    monkeypatch.delenv("STEPUP_REPORT_WEASYPRINT_ARGS", raising=False)
    amended = []

    def fake_amend(*, inp=None, env=()):
        if inp is not None:
            amended.append(sorted(inp))

    monkeypatch.setattr("stepup.report.convert_weasyprint.amend", fake_amend)
    Path("sub").mkdir()
    Path("doc.html").write_text(
        '<html><head><link rel="stylesheet" href="sub/"></head>'
        '<body><img src="sub"><img src="missing/"><img src="fig.png"></body></html>',
        encoding="utf-8",
    )
    main(["doc.html"])
    assert amended == [["fig.png"]]


def test_main_env_deps(monkeypatch, path_tmp: Path):
    """The step depends on the variables of WeasyPrint."""
    amended_env = record_amended_env(monkeypatch, "stepup.report.convert_weasyprint")
    monkeypatch.setattr("stepup.report.convert_weasyprint.run_weasyprint", lambda argv, urls: None)
    monkeypatch.delenv("STEPUP_REPORT_WEASYPRINT_ARGS", raising=False)
    path_html = path_tmp / "doc.html"
    path_html.write_text("<html><body></body></html>", encoding="utf-8")
    main([path_html])
    assert sorted(amended_env) == sorted(WEASYPRINT_ENV_VARS)


def test_file_urls_to_paths(path_tmp: Path):
    """Only local `file:` URLs are converted, once each, with percent-encoding decoded."""
    # A URL made by pathlib holds the drive letter on Windows.
    url_dir = pathlib.Path(path_tmp).absolute().as_uri()
    path_dir = path_tmp.absolute()
    urls = [
        f"{url_dir}/style.css",
        f"{url_dir}/my%20fig.png",
        "data:image/png;base64,AAAA",
        "https://example.com/remote.png",
        f"{url_dir}/style.css",
        url_dir.replace("file://", "file://localhost", 1) + "/font.woff2",
        url_dir.replace("file://", "file://otherhost", 1) + "/remote.css",
        url_dir.replace("file:", "FILE:", 1) + "/upper.png",
        f"{url_dir}/sprite.svg#icon",
        f"{url_dir}/style.css?v=1",
        f"{url_dir}/missing/",
        url_dir,
    ]
    assert file_urls_to_paths(urls) == [
        path_dir / "style.css",
        path_dir / "my fig.png",
        path_dir / "font.woff2",
        path_dir / "upper.png",
        path_dir / "sprite.svg",
    ]


class _FailingFinder:
    """A meta path finder that fails to import WeasyPrint with a given exception."""

    def __init__(self, exc: Exception):
        self.exc = exc

    def find_spec(self, fullname, path, target=None):
        if fullname.split(".")[0] == "weasyprint":
            raise self.exc


@pytest.mark.parametrize(
    "exc",
    [
        ModuleNotFoundError("No module named 'weasyprint'"),
        OSError("cannot load library 'libpango-1.0-0'"),
    ],
)
def test_run_weasyprint_not_installed(monkeypatch, exc: Exception):
    """A missing package or a missing system library is reported with installation hints."""
    for name in list(sys.modules):
        if name.split(".")[0] == "weasyprint":
            monkeypatch.delitem(sys.modules, name)
    monkeypatch.setattr(sys, "meta_path", [_FailingFinder(exc), *sys.meta_path])
    with pytest.raises(ReportedError, match="installation/#weasyprint") as exc_info:
        run_weasyprint(["doc.html", "doc.pdf"], [])
    assert str(exc) in str(exc_info.value)


@requires_weasyprint
def test_run_weasyprint_records(path_tmp: Path):
    """Style sheets imported in CSS and missing images are recorded, but not the HTML file."""
    path_html = path_tmp / "doc.html"
    path_html.write_text(
        '<html><head><link rel="stylesheet" href="a.css"></head>'
        '<body><img src="missing.png"></body></html>',
        encoding="utf-8",
    )
    (path_tmp / "a.css").write_text("@import url(b.css);", encoding="utf-8")
    (path_tmp / "b.css").write_text("body { color: red; }", encoding="utf-8")
    urls = []
    run_weasyprint([path_html, path_tmp / "doc.pdf"], urls)
    assert file_urls_to_paths(urls) == [
        (path_tmp / "a.css").absolute(),
        (path_tmp / "b.css").absolute(),
        (path_tmp / "missing.png").absolute(),
    ]
    assert (path_tmp / "doc.pdf").is_file()


@requires_weasyprint
@pytest.mark.parametrize("weasyprint_args", [["--no-such-option"], ["--version"]])
def test_run_weasyprint_exit(path_tmp: Path, weasyprint_args: list[str]):
    """WeasyPrint exiting from its argument parser is reported as an error."""
    path_html = path_tmp / "doc.html"
    path_html.write_text("<html><body></body></html>", encoding="utf-8")
    with pytest.raises(ReportedError, match="before converting, so check its arguments"):
        run_weasyprint([*weasyprint_args, path_html, path_tmp / "doc.pdf"], [])
    assert not (path_tmp / "doc.pdf").exists()


@requires_weasyprint
def test_run_weasyprint_fatal_fetch(path_tmp: Path):
    """A fatal fetching error is reported, and the URL that caused it is recorded."""
    path_html = path_tmp / "doc.html"
    path_html.write_text('<html><body><img src="missing.png"></body></html>', encoding="utf-8")
    urls = []
    with pytest.raises(ReportedError, match="WeasyPrint failed: FatalURLFetchingError"):
        run_weasyprint(["--fail-on-http-errors", path_html, path_tmp / "doc.pdf"], urls)
    assert file_urls_to_paths(urls) == [(path_tmp / "missing.png").absolute()]
