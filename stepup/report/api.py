# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
r"""Application programming interface for StepUp Report.

## Detected Inputs

Several functions define steps that detect some of their inputs when they run,
e.g. the images of an SVG file or the files included in a LaTeX source,
and amend them as inputs of the step.
Declaring such an input with `inp` is optional.
When another step builds the input, declaring it lets the step wait for that input,
instead of starting too early and being started again once the input is built.

## Local Executables

The functions that run an external program,
such as [`compile_latex()`][stepup.report.api.compile_latex],
take the program from an argument, e.g. `latex`,
or from an environment variable, e.g. `STEPUP_REPORT_LATEX`.
Environment variables in the program, e.g. `${TOOLS}/mylatex`, are substituted when the step runs,
also in the value of the environment variable that provides the program,
and the step depends on the variables used.
`${HERE}` and `${ROOT}` are computed for the working directory of the step,
which is `workdir` when the function has this argument, and the directory of `plan.py` otherwise.
After the substitution,
a program that contains a `/` and is not an absolute path is a local executable,
e.g. `./bin/mylatex` or `bin/mylatex`,
following the rule that StepUp Core applies to the first word of a command passed to `run()`.
A `/` written in the program also counts when normalizing the path removes it,
e.g. `bin/../mylatex` is the local executable `./mylatex`.
It is relative to the working directory of the step.
This also holds when the program comes from an environment variable.
A local executable is an input of the step.
Like any other input, it must be declared with `static()` or built by another step.
Any other program is a name looked up in `PATH` or an absolute path.

## Environment Variables

The `STEPUP_REPORT_*` variables configure the machine, not the document.
They choose a program, e.g. `STEPUP_REPORT_LATEX`.
Other choices, such as additional arguments of a program, are made in `plan.py`.
A project whose arguments differ between machines can read them from a custom variable,
with `getenv()`, import from `stepup.core.api`, which makes `plan.py` depend on that variable:

```python
from stepup.core.api import getenv
from stepup.report.api import compile_latex

compile_latex("paper.tex", latex_args=getenv("MY_LATEX_ARGS", ""))
```

Settings of a program that depend on the machine, e.g. search paths of fonts or packages,
can also be given with the program's own environment variables,
e.g. `TEXINPUTS` or `TYPST_FONT_PATHS`.
A step depends on those that can change its output,
as listed in [`stepup.report.tool_env`][stepup.report.tool_env].
An option that a machine always needs, but that no variable provides,
can be added by a wrapper script whose absolute path is the value of the program's variable.

## Files Included in LaTeX Sources

[`compile_latex()`][stepup.report.api.compile_latex]
and [`flatten_latex()`][stepup.report.api.flatten_latex]
follow the LaTeX sources included with the commands below,
including those of the `import` and `subfiles` packages.
Paths in a LaTeX source are relative to its root directory,
which is the directory of the main file, unless the table says otherwise.

| Command | File read | Root directory of that file |
| --- | --- | --- |
| `\input{file.tex}` | `file.tex` | unchanged |
| `\include{file.tex}` | `file.tex` | unchanged |
| `\import{dir}{file.tex}`, `\subimport{dir}{file.tex}` | `dir/file.tex` | `dir` |
| `\inputfrom{dir}{file.tex}`, `\subinputfrom{dir}{file.tex}` | `dir/file.tex` | `dir` |
| `\includefrom{dir}{file.tex}`, `\subincludefrom{dir}{file.tex}` | `dir/file.tex` | `dir` |
| `\subfile{dir/file.tex}` | `dir/file.tex` | `dir` |
| `\subfileinclude{dir/file.tex}` | `dir/file.tex` | `dir` |

StepUp Report takes every file name in a LaTeX source exactly as written,
in these commands and in the other commands from which
[`compile_latex()`][stepup.report.api.compile_latex] detects files.
It never adds an extension, so file names without an extension are not supported.
Write the extension, e.g. `\input{intro.tex}`, `\bibliography{refs.bib}`
or `\includegraphics{photo.png}`, which LaTeX accepts as well.
Without an extension, LaTeX chooses between several files, depending on which of them exist,
and StepUp Report cannot know this when one of them still has to be built by another step.
A name without an extension is still taken as written,
e.g. `photo` for `\includegraphics{photo}`,
so the step waits for a file that no step makes.
When StepUp reports such a file as an unavailable input,
the extension is usually missing in the LaTeX source.

With the extension, LaTeX reads the name as written,
with a few exceptions for names that do not end with `.tex`.
For such a name, the commands in the table first try the name followed by `.tex`,
e.g. `sub.v2.tex` for `\input{sub.v2}` and `data.txt.tex` for `\input{data.txt}`.
`\include`, `\includefrom`, `\subincludefrom` and `\subfileinclude` don't add the extension,
so their file name must end with `.tex`.
In the same way, `\verbatiminput{file}` of the `verbatim` package,
`\lstinputlisting{file}` of the `listings` package
and `\VerbatimInput{file}` of the `fancyvrb` package first try `file.tex`,
e.g. `code.txt.tex` for `\verbatiminput{code.txt}`,
and `\includepdf{doc.pdf}` of the `pdfpages` package first tries `doc.pdf.pdf`.
StepUp Report always expects the name as written,
so LaTeX and StepUp Report agree unless the longer name exists too.
This was observed with pdfTeX in TeX Live 2026.

`\include`, `\includefrom`, `\subincludefrom` and `\subfileinclude` follow the rules of `\include`:
the file starts and ends on a new page, and it may not contain another `\include`.
The commands of the `import` package also accept a star, e.g. `\import*`,
which has no effect.

The `import` package documents that the directory of `\import`, `\inputfrom` and `\includefrom`
is relative to the main file, not to the root directory of the file that contains the command.
Inside a file read with one of the commands of the `import` package,
StepUp Report still resolves the directory of these three commands like that of `\subimport`.
LaTeX finds the file in the same place when it exists there,
because the `import` package looks for a file in the directories of the enclosing imports
before it looks in the directory of the main file
(observed with version 6.2 of the `import` package in TeX Live 2026).
When the file only exists relative to the main file,
StepUp Report does not find it, and a path relative to the root directory is needed instead,
e.g. `\subimport{../other/}{file.tex}`.
More generally, StepUp Report only looks for a file relative to the root directory,
while LaTeX also searches the directories of the enclosing imports and of the main file.

Version 6.2 of the `import` package has a quirk that StepUp Report does not reproduce.
After an `\import`, `\inputfrom` or `\includefrom` in a file read with the `import` package,
the package forgets the directory of the enclosing import.
A later `\subimport` (or `\subfile`) in the same file is then resolved
relative to the main file instead of the root directory.
LaTeX may still find the file by searching,
but the paths inside it are then resolved relative to another directory than expected.
Use `\subimport` instead of `\import` in files read with the `import` package to avoid this.

BibTeX appends `.bib` to every file of `\bibliography` that does not end with `.bib`,
also when the name contains a dot, e.g. `\bibliography{refs.v2}` reads `refs.v2.bib`,
so the file names of `\bibliography` must end with `.bib`.
The files of `\bibliography` do not follow the root directory by default,
because BibTeX looks for them relative to the main file,
i.e. the directory in which `compile_latex()` runs LaTeX and BibTeX.
The `subfiles` package changes this for the whole document:
when it is loaded, the files of `\bibliography` are relative to the root directory
of the source that contains the command, e.g. the directory of `\subimport` or `\subfile`.
StepUp Report considers the package loaded when a scanned source has
`\usepackage{subfiles}` or `\RequirePackage{subfiles}`, also in a preamble read with `\input`,
when it uses `\subfile` or `\subfileinclude`, or when the main file has the class `subfiles`.
It does not detect the package when another package or class loads it,
and it does not take into account that the package only affects
a `\bibliography` that comes after `\usepackage{subfiles}`.

As in LaTeX, quotes in a file name are removed, e.g. `\input{"my chapters/intro"}`.
A file name that contains a macro, e.g. `\input{\chapdir/intro}`,
or a macro parameter, e.g. `\input{chapters/#1}` in a macro definition,
cannot be resolved without running TeX.
`compile_latex()` does not scan such a file, and `flatten_latex()` fails on it.

## Code Skipped in LaTeX Sources

[`compile_latex()`][stepup.report.api.compile_latex]
and [`flatten_latex()`][stepup.report.api.flatten_latex]
only look for files in the code that LaTeX executes.
They skip the following code:

- Comments, which start at a `%` that is not escaped as `\%`.
- The argument of `\verb` and `\verb*`, up to the next copy of its delimiter on the same line.
- The contents of the environments `verbatim`, `verbatim*`, `filecontents` and `filecontents*`,
  of `lstlisting` of the `listings` package,
  of `Verbatim`, `BVerbatim` and `LVerbatim`, also with a star,
  `SaveVerbatim` and `VerbatimOut` of the `fancyvrb` package, and of `minted`.
- The contents of the `comment` environment,
  when a scanned preamble loads the package `comment` or `verbatim`,
  and neither `\includecomment{comment}` nor `\specialcomment{comment}` appears.
  A `comment` environment defined otherwise, e.g. with `\newenvironment`, is not skipped,
  because it may print its contents.
- The contents of the environments declared with `\excludecomment{name}`,
  when the package `comment` is loaded.
- Everything after `\end{document}`, where LaTeX stops reading,
  also in the files that include the file with `\end{document}`.
  See below for subfiles.
- The lines after the line with `\endinput`, where LaTeX stops reading the file,
  also in the main file.
  LaTeX still reads the rest of the line with `\endinput`.

Inside a skipped environment, `%` does not start a comment.
The environment ends at the first `\end{name}`, written exactly like that,
also in the middle of a line, and the code after it on that line is not skipped.
In TeX Live 2026, LaTeX ends most of these environments at the same place.
The package `comment` ends its environments only at a line that is exactly `\end{name}`,
so StepUp Report may end them earlier and scan code that LaTeX skips.
Apart from the cases of `\end{document}` and `\endinput` below,
StepUp Report never skips code that LaTeX executes.
The markers `%STEPUP inp`, `%STEPUP out` and `%STEPUP vol` of `compile_latex()`
are neither interpreted nor checked inside skipped code.
A line with `%STEPUP ignore` outside a skipped environment is hidden from the scanner,
so a `\begin{name}` on that line does not start a skipped environment.
`flatten_latex()` copies skipped code unchanged:
it does not substitute an inclusion command in it, and it does not rewrite a path in it.
Only the lines after `\endinput` in an included file are left out, with `\endinput` itself.

In the main document, the `subfiles` package turns the first `\end{document}`
in the body of a subfile that starts with `\documentclass`,
or in a file that the subfile includes, into `\endinput`.
LaTeX then reads the rest of that line, and stops reading only the file that contains it.
The next `\end{document}` ends the document, unless the first one was read in a group,
e.g. inside an environment, which undoes the change.
This was observed with the `subfiles` package in TeX Live 2026.
Because the grouping cannot be known without running TeX,
`compile_latex()` treats every `\end{document}` in a subfile in this way,
so it may scan code that LaTeX skips.
`flatten_latex()` refuses an `\end{document}` in a file that a subfile includes,
and code after the `\end{document}` of the subfile on the same line.

The following code is not recognized,
so `compile_latex()` scans it, and `flatten_latex()` substitutes the files it includes:

- Code in `\iffalse ... \fi`, in the `\else` branch of `\iftrue`, and in other conditionals.
  Which commands TeX counts as conditionals while it skips such code
  depends on their current meaning, e.g. after `\let\ifdraft\iffalse`,
  which cannot be known without running TeX.
- Custom verbatim environments, e.g. those defined with `\lstnewenvironment`,
  `\DefineVerbatimEnvironment` or `\newminted`, or listings of `tcolorbox`,
  and `comment` environments not defined by the packages `comment` or `verbatim`.
- Short verbatim, defined with `\MakeShortVerb` or `\DefineShortVerb`,
  and inline verbatim commands other than `\verb`, e.g. `\lstinline`, `\mintinline` and `\Verb`.
- Macros that discard their argument, e.g. `\newcommand{\hide}[1]{}`.

Because such code is scanned, an `\end{document}` in it is taken as the end of the document,
and an `\endinput` as the end of its file,
also when LaTeX does not execute it there,
e.g. in a macro definition such as `\newcommand{\finish}{\end{document}}`,
in a conditional such as `\ifdefined\x\endinput\fi`,
or in a custom verbatim environment that shows a complete LaTeX document.
The code after it is then skipped, so the files it refers to are not detected,
and `flatten_latex()` copies it unchanged, or leaves it out after `\endinput` in an included file.

To hide such code, put a `%` at the start of each line,
or, for `compile_latex()` only, add `%STEPUP ignore` at the end of each line.
"""

import shlex
from collections.abc import Iterable, Mapping, Sequence

from stepup.core.api import run, shq, subs_env_vars
from stepup.core.exceptions import StepUpError
from stepup.core.extapi import check_non_negative_float, check_positive_int
from stepup.core.path import (
    StrPath,
    check_dest_not_input,
    check_extension,
    coerce_paths,
    make_path_out,
)
from stepup.core.stepinfo import StepInfo

from .arguments import (
    CITATION_EXTENSIONS,
    check_css_path,
    check_dest_dir,
    check_format_option,
    check_inkscape_args,
    check_jpeg_quality,
    check_latex_args,
    check_latex_max_runs,
    check_ordered_paths,
    check_page_placeholders,
    check_typst_args,
    format_sys_input_paths,
    format_sys_inputs,
    has_page_placeholder,
    make_path_out_flat,
    quote_program,
    split_args,
)

__all__ = (
    "add_notes_pdf",
    "cat_pdf",
    "check_hrefs",
    "compile_latex",
    "compile_tectonic",
    "compile_typst",
    "convert_inkscape",
    "convert_markdown",
    "convert_weasyprint",
    "diff_latex",
    "flatten_latex",
    "nup_pdf",
    "rasterize_pdf",
    "sanitize_bibtex",
    "unplot",
)


def add_notes_pdf(
    path_pdf: StrPath,
    path_notes: StrPath,
    /,
    dest: StrPath,
    *,
    optional: bool = False,
    resources: dict[str, int] | str | None = None,
    duration: float | None = None,
) -> StepInfo:
    """Insert a notes page after every page of a PDF file.

    The output keeps the links and the outline of `path_pdf`, but not its page labels,
    because these would no longer match the pages.

    Parameters
    ----------
    path_pdf
        The original PDF document without notes pages.
    path_notes
        A PDF document with one or more notes pages.
        Its pages are inserted in turn, one after every page of `path_pdf`,
        and they are repeated when there are fewer notes pages than original pages.
        Links from a notes page to other pages and the outline of `path_notes` are not copied.
    dest
        Output destination: a directory with a trailing slash, or a file.
        When `dest` is a directory, the output has the name of `path_pdf`.
        A file must have the extension `.pdf`.
    optional
        When `True`, the step is only executed when needed by other steps.
    resources
        Named resources required to run this step, e.g. `{"gpu": 1}`.
        See `stepup.core.api.step()` for details.
    duration
        An initial estimate of the step's wall time in seconds.
        See `stepup.core.api.step()` for details.

    Returns
    -------
    step_info
        Holds relevant information of the step, useful for defining follow-up steps.

    Raises
    ------
    PathError
        When `path_pdf` or `path_notes` does not have the extension `.pdf`,
        when `dest` is a file without the extension `.pdf`,
        or when the output is `path_pdf` or `path_notes`.

    Notes
    -----
    Environment variables in all path arguments are substituted immediately,
    and the variables referenced are added to the calling step's `env_deps` list with `amend()`.
    These substitutions are based on the state of `os.environ` in the calling script,
    at the time this function is called, not when the step is executed.
    """
    with subs_env_vars() as subs_env:
        su_path_pdf = subs_env(path_pdf)
        su_path_notes = subs_env(path_notes)
        su_dest = subs_env(dest)
    check_extension(su_path_pdf, ".pdf", "path_pdf")
    check_extension(su_path_notes, ".pdf", "path_notes")
    path_out = make_path_out(su_path_pdf, su_dest, ".pdf")
    check_dest_not_input([su_path_notes], path_out)
    parts = ["sr-add-notes-pdf", shq(su_path_pdf), shq(su_path_notes), shq(path_out)]
    return run(
        " ".join(parts),
        inp=[su_path_pdf, su_path_notes],
        out=path_out,
        optional=optional,
        resources=resources,
        duration=duration,
    )


def cat_pdf(
    paths_pdf: StrPath | Iterable[StrPath],
    /,
    dest: StrPath,
    *,
    insert_blank: bool = False,
    optional: bool = False,
    resources: dict[str, int] | str | None = None,
    duration: float | None = None,
) -> StepInfo:
    """Concatenate the pages of multiple PDFs into one document.

    Parameters
    ----------
    paths_pdf
        The input PDF files, in the order of their pages in the output.
    dest
        Output destination: a file with the extension `.pdf`.
    insert_blank
        When `True`, a blank page is inserted after a PDF with an odd number of pages.
        The last page of each PDF determines the size of the blank page after it.
    optional
        When `True`, the step is only executed when needed by other steps.
    resources
        Named resources required to run this step, e.g. `{"gpu": 1}`.
        See `stepup.core.api.step()` for details.
    duration
        An initial estimate of the step's wall time in seconds.
        See `stepup.core.api.step()` for details.

    Returns
    -------
    step_info
        Holds relevant information of the step, useful for defining follow-up steps.

    Raises
    ------
    PathError
        When a file in `paths_pdf` or `dest` does not have the extension `.pdf`,
        or when `dest` is one of `paths_pdf`.
    StepUpError
        When `paths_pdf` is empty or a set.

    Notes
    -----
    Environment variables in all path arguments are substituted immediately,
    and the variables referenced are added to the calling step's `env_deps` list with `amend()`.
    These substitutions are based on the state of `os.environ` in the calling script,
    at the time this function is called, not when the step is executed.
    """
    check_ordered_paths(paths_pdf, "paths_pdf")
    with subs_env_vars() as subs_env:
        su_paths_pdf = [subs_env(path) for path in coerce_paths(paths_pdf)]
        su_dest = subs_env(dest)
    if len(su_paths_pdf) == 0:
        raise StepUpError("`paths_pdf` must contain at least one PDF file.")
    for path in su_paths_pdf:
        check_extension(path, ".pdf", "paths_pdf")
    check_extension(su_dest, ".pdf", "dest")
    check_dest_not_input(su_paths_pdf, su_dest)
    parts = ["sr-cat-pdf", shq(su_paths_pdf), shq(su_dest)]
    if insert_blank:
        parts.append("--insert-blank")
    return run(
        " ".join(parts),
        inp=su_paths_pdf,
        out=su_dest,
        optional=optional,
        resources=resources,
        duration=duration,
    )


def check_hrefs(
    path_src: StrPath,
    /,
    *,
    inp: StrPath | Iterable[StrPath] = (),
    path_config: StrPath | None = None,
    resources: dict[str, int] | str | None = None,
    duration: float | None = None,
) -> StepInfo:
    """Check hyper references in a Markdown, HTML or PDF file.

    A Markdown file is parsed in the same dialect as in
    [`convert_markdown()`][stepup.report.api.convert_markdown],
    so a bare URL is checked as a link, and its front matter is not checked.

    Parameters
    ----------
    path_src
        The source Markdown, HTML or PDF to check.
    inp
        Additional inputs of the check, e.g. a figure that a hyper reference points to
        and that another step builds.
        The local files that the hyper references point to are detected automatically
        when the step runs, see [Detected Inputs][stepup.report.api--detected-inputs].
    path_config
        The YAML configuration file for the `sr-check-hrefs` script.
        When `None`, no substitutions are made and no remote URLs are accepted,
        with the defaults of [`CheckHrefsConfig`][stepup.report.check_hrefs.CheckHrefsConfig].
    resources
        Named resources required to run this step, e.g. `{"gpu": 1}`.
        See `stepup.core.api.step()` for details.
    duration
        An initial estimate of the step's wall time in seconds.
        See `stepup.core.api.step()` for details.

    Returns
    -------
    step_info
        Holds relevant information of the step, useful for defining follow-up steps.

    Raises
    ------
    PathError
        When `path_src` does not have the extension `.md`, `.html` or `.pdf`,
        or when `path_config` does not have the extension `.yaml` or `.yml`.

    Notes
    -----
    Environment variables in all path arguments are substituted immediately,
    and the variables referenced are added to the calling step's `env_deps` list with `amend()`.
    These substitutions are based on the state of `os.environ` in the calling script,
    at the time this function is called, not when the step is executed.
    """
    with subs_env_vars() as subs_env:
        su_path_src = subs_env(path_src)
        su_inp = [subs_env(path) for path in coerce_paths(inp)]
        su_path_config = subs_env(path_config)
    check_extension(su_path_src, (".md", ".html", ".pdf"), "path_src")
    if su_path_config is not None:
        check_extension(su_path_config, (".yaml", ".yml"), "path_config")
    parts = ["sr-check-hrefs", shq(su_path_src)]
    paths_inp = [su_path_src]
    if su_path_config is not None:
        parts.append(f"--config={shq(su_path_config)}")
        paths_inp.append(su_path_config)
    paths_inp.extend(su_inp)
    return run(" ".join(parts), inp=paths_inp, resources=resources, duration=duration)


def compile_latex(
    path_tex: StrPath,
    /,
    *,
    inp: StrPath | Iterable[StrPath] = (),
    workdir: StrPath = ".",
    make_bbl: bool = True,
    max_runs: int | None = None,
    latex: StrPath | None = None,
    bibtex: StrPath | None = None,
    latex_args: str | Sequence[str] | None = None,
    path_info: StrPath | None = None,
    optional: bool = False,
    resources: dict[str, int] | str | None = None,
    duration: float | None = None,
) -> StepInfo:
    r"""Compile a LaTeX source to PDF.

    The step depends on the environment variables in
    [`LATEX_ENV_VARS`][stepup.report.tool_env.LATEX_ENV_VARS],
    and also on those in [`BIBTEX_ENV_VARS`][stepup.report.tool_env.BIBTEX_ENV_VARS]
    when it runs BibTeX.

    Parameters
    ----------
    path_tex
        The main LaTeX source file.
    inp
        Additional inputs of the compilation, e.g. a figure that another step builds.
        Such inputs are detected automatically by scanning the LaTeX sources
        and from the `.fls` file after the compilation,
        see [Detected Inputs][stepup.report.api--detected-inputs].
        A file that the scanner cannot detect can also be declared
        with a `%STEPUP inp` comment in the LaTeX source.
    workdir
        The working directory of the step.
        Relative paths in the other path arguments are relative to `workdir`.
        LaTeX and BibTeX always run in the directory of `path_tex`, whatever `workdir` is.
    make_bbl
        When `True`, the step makes the bbl file with BibTeX if the document uses bib files,
        and fails when the document has a bibliography for which BibTeX does not run,
        see the notes below.
        When `False`, no bbl file is made and an existing one is used instead,
        which is useful when recompiling sources with fixed bbl files,
        e.g. one made with biber.
    max_runs
        The maximum number of LaTeX runs until the aux files stop changing,
        including those of the files included with `\include`,
        not counting the draft-mode run that precedes the auxiliary programs,
        such as BibTeX, when any of them run.
        The step fails when the aux files still change after these runs.
        It must be at least `2`, because convergence is detected
        by comparing the aux files of two consecutive runs.
        The default is `5`.
    latex
        The LaTeX executable, looked up in `PATH` unless it contains a `/`.
        See [Local Executables][stepup.report.api--local-executables].
        Only PDF-producing LaTeX compilers are supported:
        `pdflatex`, `xelatex` or `lualatex`.
        The default is `${STEPUP_REPORT_LATEX}`, or `pdflatex` when the variable is not set.
    bibtex
        The BibTeX executable, looked up in `PATH` unless it contains a `/`,
        e.g. `bibtex`, `bibtex8`, `bibtexu`, `pbibtex` or `upbibtex`.
        See [Local Executables][stepup.report.api--local-executables].
        The default is `${STEPUP_REPORT_BIBTEX}`, or `bibtex` when the variable is not set.
        It is not allowed when `make_bbl` is `False`, because BibTeX does not run then.
    latex_args
        Additional arguments for every run of LaTeX, e.g. `-shell-escape`,
        which are placed before the name of the main LaTeX source.
        A string is split like a shell command,
        so a word with spaces or backslashes needs quotes inside the string.
        In a sequence of strings, e.g. a list, each item is one argument.
        LaTeX always runs with `-interaction=errorstopmode` and `-file-line-error`,
        and with the variable `max_print_line` set to its largest value,
        so that a failure can be reported with the source file and the line of the error.
        The options `-interaction`, `-no-file-line-error`
        and `-no-c-style-errors` of MiKTeX are therefore not allowed.
        Options that change the name, the location or the format of the outputs are not allowed
        either: `-jobname`, `-output-directory`, `-output-format`, `-draftmode`,
        `-no-pdf` of XeTeX, and `-aux-directory` and `-job-name` of MiKTeX.
        Abbreviations of these options, e.g. `-int` or `-j`, are rejected as well.
        Files that LaTeX writes with `-shell-escape` and reads afterwards
        must be declared in the LaTeX source, see the notes below.
        LaTeX runs in the directory of `path_tex`,
        so relative paths in these arguments are relative to that directory, not to `workdir`.
    path_info
        A JSON file to which the dependencies of the step are written
        when the step succeeds, in the format of `dump_step_info()` of StepUp Core.
        It lists the main LaTeX source, the files in `inp`, the `.aux` and `.pdf` outputs,
        the aux files of the files included with `\include`,
        the files found by scanning the LaTeX sources,
        including those declared with `%STEPUP inp` and `%STEPUP out`,
        the bibliography files, a local BibTeX style file and the `.bbl` file.
        The `.bbl` file is an output when the step makes it and an input otherwise.
        It also lists the files that LaTeX reports in the `.fls` file,
        such as local class and style files,
        as far as `${STEPUP_PATH_FILTER}` retains them.
        By default, this excludes the files outside `${STEPUP_ROOT}`,
        such as those of the LaTeX distribution.
        Volatile files and the `.fls` file itself are not listed.
        The file is an output of the step, but it does not list itself.
    optional
        When `True`, the step is only executed when needed by other steps.
    resources
        Named resources required to run this step, e.g. `{"gpu": 1}`.
        See `stepup.core.api.step()` for details.
    duration
        An initial estimate of the step's wall time in seconds.
        See `stepup.core.api.step()` for details.

    Returns
    -------
    step_info
        Holds relevant information of the step, useful for defining follow-up steps.

    Raises
    ------
    PathError
        When `path_tex` does not have the extension `.tex`,
        or when `path_info` does not have the extension `.json`.
    StepUpError
        When `max_runs` is not an integer of at least 2,
        when `bibtex` is given and `make_bbl` is `False`,
        when `latex_args` is neither a string nor a sequence of strings,
        when it is a string that cannot be split like a shell command,
        or when it contains one of the options that are not allowed.

    Notes
    -----
    The LaTeX source is compiled with the `sr-compile-latex` command,
    which can detect dependencies on other files
    by scanning for `\input`, `\include`, `\includegraphics`, etc.
    The files included with the commands of the `import` and `subfiles` packages
    are also detected, see
    [Files Included in LaTeX Sources][stepup.report.api--files-included-in-latex-sources],
    and a subfile compiled on its own depends on the preamble of its main file.
    The other files detected are those of `\includegraphics`,
    also with a star, an overlay of beamer or two optional arguments,
    `\includepdf`, `\bibliography`, `\verbatiminput`, `\lstinputlisting`, `\inputminted`,
    `\VerbatimInput`, `\BVerbatimInput` and `\LVerbatimInput`, also with a star.
    The primitive syntax of TeX, `\input file` without braces, is not detected.
    Due to the complexity of LaTeX, the dependency scanning is not perfect.
    File names are taken as written, without adding an extension, see
    [Files Included in LaTeX Sources][stepup.report.api--files-included-in-latex-sources].
    Neither `\graphicspath` nor `\DeclareGraphicsExtensions` is taken into account,
    so `\includegraphics{photo}` makes the step wait for `photo`, which no step makes.
    Write the extension and the path relative to the root directory,
    e.g. `\includegraphics{figures/photo.png}`, to avoid this.
    File names that contain a macro, e.g. `\includegraphics{\figdir/photo.png}`,
    or a macro parameter, e.g. `\includegraphics{figures/#1}` in a macro definition,
    are not scanned, except for `\subfix` of the `subfiles` package.
    The files that LaTeX opens still become inputs of the step through the `.fls` file.
    This does not work for a file that another step builds,
    because LaTeX cannot open it before that step has made it.
    LaTeX then stops with an error or silently leaves the file out, e.g. with `\IfFileExists`,
    and the `.fls` file does not list it, so nothing makes the step wait for that other step.
    Declare such a file with `inp`, or with `%STEPUP inp` in the LaTeX source.
    Dependencies can be specified by hand in the LaTeX source with the following comments:

    -  `%STEPUP inp inp_path`
    -  `%STEPUP out out_path`
    -  `%STEPUP vol vol_path`

    Each marker is on a separate line, which may be indented,
    and the words may be separated by several spaces or tabs.
    The path is the rest of the line, without surrounding whitespace.
    It may contain spaces, but no `%`.
    A relative path is relative to the root directory of the source that contains the marker, see
    [Files Included in LaTeX Sources][stepup.report.api--files-included-in-latex-sources].
    A line is hidden from the dependency scanner by adding `%STEPUP ignore` anywhere in the line,
    usually at its end.
    A line whose first non-blank characters are `%STEPUP` or `%REPREP`
    and that is neither a valid marker nor contains `%STEPUP ignore` makes the step fail,
    e.g. `%STEPUP input fig.pdf`, a marker without a path, or a marker of StepUp RepRep.
    Write a space after the `%`, e.g. `% STEPUP builds this figure`,
    for a comment that is not a marker.
    The scanner skips comments, verbatim environments, `\verb`, the `comment` environment
    and everything after `\end{document}`, but not the code in `\iffalse`, see
    [Code Skipped in LaTeX Sources][stepup.report.api--code-skipped-in-latex-sources].

    Files that LaTeX writes with `-shell-escape` and reads afterwards,
    e.g. those of TikZ externalization, `minted` or `\immediate\write18`,
    must be declared with `%STEPUP vol`, or with `%STEPUP out` when another step uses them.
    `sr-compile-latex` does not recognize such files by itself:
    the `.fls` file lists them as files that LaTeX read,
    so an undeclared one becomes an input that no step builds, and the step stays pending.
    A file declared with `%STEPUP out` or `%STEPUP vol` is never an input of the step,
    also when the scanner finds it, e.g. in `\input`.

    The files that LaTeX reads are inputs of the step also when the step fails,
    as far as LaTeX got before the error,
    so that fixing an error in such a file reruns the step, e.g. in a local style file.
    After a failure, the files next to `path_tex` whose name starts with its stem and a dot
    are left out, e.g. `slides.nav` of beamer for `slides.tex`,
    because LaTeX may read them from an earlier build without writing them again before the error.

    BibTeX runs when the scanner finds the files of `\bibliography` and `make_bbl` is `True`.
    With `make_bbl=True` and no such files,
    the step fails after the first LaTeX run when the document has a bibliography,
    i.e. when LaTeX writes a `.bcf` file for biber,
    or a `\bibdata` line in the `.aux` file of `path_tex` or of a file included with `\include`.
    This happens when the names in `\bibliography` contain a macro,
    or when the document uses biblatex, which is not supported yet:
    the files of `\addbibresource` are not detected, and `sr-compile-latex` never runs biber.
    Write the names in `\bibliography` without a macro,
    or make the `.bbl` file otherwise, e.g. with biber, and use it with `make_bbl=False`.

    BibTeX does not report its files in the `.fls` file.
    Instead, the style and database files named in its `.blg` file
    are inputs of the step when they exist in the directory of `path_tex`,
    e.g. `mystyle.bst` of `\bibliographystyle{mystyle}`.
    A style file that BibTeX finds elsewhere, e.g. in a directory of `BSTINPUTS`,
    is not detected and must be declared with `inp` when it is a local file.

    With `\includeonly`, LaTeX reads the aux files of the excluded sources
    to restore their labels and counters, but it does not write them.
    These aux files are kept from an earlier build of the step, and they remain its outputs.
    Build the document once without `\includeonly` to make them.
    Otherwise, the labels of the excluded sources are undefined,
    and BibTeX fails on their missing aux files
    (observed with BibTeX 0.99e in TeX Live 2026).

    Environment variables in all path arguments are substituted immediately,
    and the variables referenced are added to the calling step's `env_deps` list with `amend()`.
    These substitutions are based on the state of `os.environ` in the calling script,
    at the time this function is called, not when the step is executed.
    """
    with subs_env_vars() as subs_env:
        su_workdir = subs_env(workdir)
        su_path_tex = subs_env(path_tex, su_workdir)
        su_inp = [subs_env(path, su_workdir) for path in coerce_paths(inp)]
        su_path_info = subs_env(path_info, su_workdir)
    check_extension(su_path_tex, ".tex", "path_tex")
    check_latex_max_runs(max_runs, "max_runs")
    if not make_bbl and bibtex is not None:
        raise StepUpError("`bibtex` only applies when `make_bbl` is `True`.")
    if su_path_info is not None:
        check_extension(su_path_info, ".json", "path_info")

    stem = su_path_tex[:-4]
    path_pdf = f"{stem}.pdf"

    parts = ["sr-compile-latex", shq(su_path_tex)]
    paths_inp = [su_path_tex, *su_inp]
    paths_out = [path_pdf, f"{stem}.aux", f"{stem}.fls"]
    if not make_bbl:
        parts.append("--no-make-bbl")
    if max_runs is not None:
        parts.append(f"--max-runs={max_runs}")
    if latex is not None:
        parts.append(f"--latex={quote_program(latex, 'latex')}")
    if bibtex is not None:
        parts.append(f"--bibtex={quote_program(bibtex, 'bibtex')}")
    if latex_args is not None:
        words = split_args(latex_args, "latex_args")
        check_latex_args(words, "latex_args")
        if len(words) > 0:
            parts.append(f"--latex-args={shlex.quote(shlex.join(words))}")
    if su_path_info is not None:
        parts.append(f"--info={shq(su_path_info)}")
        paths_out.append(su_path_info)
    return run(
        " ".join(parts),
        inp=paths_inp,
        out=paths_out,
        workdir=su_workdir,
        optional=optional,
        resources=resources,
        duration=duration,
    )


def compile_tectonic(
    path_tex: StrPath,
    /,
    dest: StrPath | None = None,
    *,
    inp: StrPath | Iterable[StrPath] = (),
    workdir: StrPath = ".",
    tectonic: StrPath | None = None,
    tectonic_args: str | Sequence[str] | None = None,
    path_info: StrPath | None = None,
    optional: bool = False,
    resources: dict[str, int] | str | None = None,
    duration: float | None = None,
) -> StepInfo:
    r"""Compile a LaTeX source to PDF with Tectonic.

    !!! warning

        This feature is only tested with Tectonic 0.17.

        Support for Tectonic in StepUp Report is experimental.
        Expect breaking changes in future releases.

        Tectonic has known issues with the dependency file written with `--makefile-rules`,
        from which the inputs of the step are detected.
        As of Tectonic 0.17, this makes the step wait for files that no step builds:

        - With `dest`, the included files are listed as if they were in the output directory,
          see [tectonic#842](https://github.com/tectonic-typesetting/tectonic/issues/842).
        - Files found through `-Z search-path` are listed
          as if they were in the output directory,
          which is the directory of the main file when `dest` is not given,
          see [tectonic#1419](https://github.com/tectonic-typesetting/tectonic/issues/1419).

        Avoid `-Z search-path` also for another reason:
        StepUp Report 4.3 does not rerun the step when a file with the same name is added
        to a directory that comes earlier in the search path,
        although Tectonic would then read that file instead.

        An included file that another step builds is currently not supported,
        unless it is declared with `inp`.
        For a missing file, `\include`, `\includefrom`, `\subincludefrom`, `\subfileinclude`
        and `\verbatiminput` only write a warning to the log.
        As of Tectonic 0.17, the compilation then succeeds,
        and the dependency file does not list the missing file.
        The step does not wait for that file, the PDF silently lacks its contents,
        and the step does not rerun after the file is built.

        A LaTeX source that checks whether a file exists,
        e.g. with `\IfFileExists` or `\InputIfFileExists`,
        is impossible to support, because Tectonic does not report such checks.
        When the outcome of a check changes, the step does not rerun.

    The step depends on the environment variables in
    [`TECTONIC_ENV_VARS`][stepup.report.tool_env.TECTONIC_ENV_VARS].
    When StepUp runs offline, e.g. with `sb --offline`,
    Tectonic is given `--only-cached`, so it only uses resource files that are already cached,
    and the step fails when a file is missing from the cache.
    The output does not depend on this mode, so the step does not run again when it changes.

    Parameters
    ----------
    path_tex
        The main LaTeX source file.
    dest
        Output destination: `None` or a directory with a trailing slash.
        When `None`, the output is written next to `path_tex`, with the extension `.pdf`.
        When `dest` is a directory, the output has the name of `path_tex`,
        with the extension `.pdf`.
    inp
        Additional inputs of the compilation, e.g. a figure that another step builds.
        Such inputs are detected automatically after the compilation,
        see [Detected Inputs][stepup.report.api--detected-inputs].
    workdir
        The working directory where Tectonic must be executed.
        Relative paths in the other path arguments are relative to `workdir`.
    tectonic
        The Tectonic executable, looked up in `PATH` unless it contains a `/`.
        See [Local Executables][stepup.report.api--local-executables].
        The default is `${STEPUP_REPORT_TECTONIC}`, or `tectonic` when the variable is not set.
    tectonic_args
        Additional arguments for Tectonic.
        A string is split like a shell command,
        so a word with spaces or backslashes needs quotes inside the string.
        In a sequence of strings, e.g. a list, each item is one argument.
        Tectonic runs in `workdir`, so relative paths in these arguments are relative to `workdir`.
    path_info
        A JSON file to which the dependencies of the step are written
        when the step succeeds, in the format of `dump_step_info()` of StepUp Core.
        It lists the main LaTeX source, the files in `inp`, the PDF,
        and the local files read by Tectonic, as reported in its dependency file.
        The file is an output of the step, but it does not list itself.
    optional
        When `True`, the step is only executed when needed by other steps.
    resources
        Named resources required to run this step, e.g. `{"gpu": 1}`.
        See `stepup.core.api.step()` for details.
    duration
        An initial estimate of the step's wall time in seconds.
        See `stepup.core.api.step()` for details.

    Returns
    -------
    step_info
        Holds relevant information of the step, useful for defining follow-up steps.

    Raises
    ------
    PathError
        When `path_tex` does not have the extension `.tex`,
        when `dest` is not `None` and does not end with a slash,
        or when `path_info` does not have the extension `.json`.
    StepUpError
        When `tectonic_args` is neither a string nor a sequence of strings,
        or when it is a string that cannot be split like a shell command.

    Notes
    -----
    When Tectonic fails because an input file is missing, e.g. one that another step builds,
    the step waits for that file and runs again once it is built.
    A relative path of the missing file is interpreted with the root directory of the source
    in which it is missing, see
    [Files Included in LaTeX Sources][stepup.report.api--files-included-in-latex-sources].
    LaTeX also looks for the file in other directories,
    so declare it with `inp` when another step builds it in one of those.

    Environment variables in all path arguments are substituted immediately,
    and the variables referenced are added to the calling step's `env_deps` list with `amend()`.
    These substitutions are based on the state of `os.environ` in the calling script,
    at the time this function is called, not when the step is executed.
    """
    with subs_env_vars() as subs_env:
        su_workdir = subs_env(workdir)
        su_path_tex = subs_env(path_tex, su_workdir)
        su_dest = subs_env(dest, su_workdir)
        su_inp = [subs_env(path, su_workdir) for path in coerce_paths(inp)]
        su_path_info = subs_env(path_info, su_workdir)
    check_extension(su_path_tex, ".tex", "path_tex")
    check_dest_dir(su_dest)
    path_out = make_path_out(su_path_tex, su_dest, ".pdf")
    if su_path_info is not None:
        check_extension(su_path_info, ".json", "path_info")

    parts = ["sr-compile-tectonic", shq(su_path_tex)]
    if su_dest is not None:
        parts.append(shq(su_dest))
    if tectonic is not None:
        parts.append(f"--tectonic={quote_program(tectonic, 'tectonic')}")
    paths_out = [path_out]
    if tectonic_args is not None:
        words = split_args(tectonic_args, "tectonic_args")
        if len(words) > 0:
            parts.append(f"--tectonic-args={shlex.quote(shlex.join(words))}")
    if su_path_info is not None:
        parts.append(f"--info={shq(su_path_info)}")
        paths_out.append(su_path_info)

    return run(
        " ".join(parts),
        inp=[su_path_tex, *su_inp],
        out=paths_out,
        workdir=su_workdir,
        optional=optional,
        resources=resources,
        duration=duration,
    )


def compile_typst(
    path_typ: StrPath,
    /,
    dest: StrPath | None = None,
    *,
    inp: StrPath | Iterable[StrPath] = (),
    workdir: StrPath = ".",
    path_root: StrPath | None = None,
    sys_inputs: Mapping[str, str | int | float] | None = None,
    sys_input_paths: Mapping[str, StrPath] | None = None,
    resolution: int | None = None,
    typst: StrPath | None = None,
    typst_args: str | Sequence[str] | None = None,
    path_info: StrPath | None = None,
    optional: bool = False,
    resources: dict[str, int] | str | None = None,
    duration: float | None = None,
) -> StepInfo:
    """Compile a Typst source to PDF, SVG, PNG or HTML.

    The inputs of the step are the files that Typst lists in its dependency file,
    so Typst determines which inputs are detected,
    see [Stability](../stability.md#changes-that-are-not-breaking).
    As of Typst 0.15, an SVG figure that refers to external SVG images
    is rendered without these images, and they are missing from the dependency file,
    see <https://github.com/typst/typst/issues/6858>.
    (This will be fixed in typst 0.16.)

    The step depends on the environment variables in
    [`TYPST_ENV_VARS`][stepup.report.tool_env.TYPST_ENV_VARS].

    Parameters
    ----------
    path_typ
        The main Typst source file.
    dest
        Output destination: `None`, a directory with a trailing slash, or a file.
        When `None`, the output is written next to `path_typ`, with the extension `.pdf`.
        When `dest` is a directory, the output has the name of `path_typ`,
        with the extension `.pdf`.
        A file must have the extension `.pdf`, `.svg`, `.png` or `.html`,
        which selects the output format.
        The HTML output is experimental, because it is experimental in Typst,
        see [Stability](../stability.md#not-covered).
        The name of an SVG or PNG file may contain the placeholders `{p}` (the page number),
        `{0p}` (the page number padded with zeros) and `{t}` (the number of pages).
        One of `{p}` and `{0p}` is required when the document has more than one page.
        With placeholders, the names of the output files are only known when the step runs,
        so they are amended as outputs of the step.
    inp
        Additional inputs of the compilation, e.g. an image that another step builds.
        Such inputs are detected automatically after the compilation,
        see [Detected Inputs][stepup.report.api--detected-inputs].
    workdir
        The working directory where Typst must be executed.
        Relative paths in the other path arguments are relative to `workdir`.
    path_root
        The project root of Typst, passed to `typst` with `--root`.
        Typst resolves a path that starts with `/` relative to this directory,
        and it refuses to read files outside of it.
        The root must contain `path_typ`.
        When `None`, Typst uses `${TYPST_ROOT}`,
        or the parent directory of `path_typ` when the variable is not set.
    sys_inputs
        A mapping with the input arguments passed to `typst` with `--input key=val`.
        The keys must be non-empty strings without `=` that do not start with `-`,
        and the values must be of type `str`, `int` or `float`, not a subclass.
        Neither may start or end with whitespace, which Typst would strip.
        These parameters are available in the document as `#sys.inputs.at("key")`,
        or as `#sys.inputs.key` when the key is a Typst identifier.
        A path object is not accepted, because Typst gives a path a different meaning than StepUp:
        relative to the file that reads it, or to the project root when it starts with `/`,
        see `path_root`.
        Pass a path in `sys_input_paths` instead.
    sys_input_paths
        A mapping like `sys_inputs` whose values are paths of files,
        which are inputs of the step.
        The keys obey the same rules as in `sys_inputs` and may not appear in it,
        and the paths may not start or end with whitespace.
        Typst receives each path relative to its project root, starting with `/`,
        so that it refers to the same file in every file of the project that reads it.
        The path must be inside the project root, see `path_root`.
        As of Typst 0.15, a function of a package resolves such a path relative to the package,
        so pass `path(sys.inputs.key)` to it instead of the string.
    resolution
        The resolution of the bitmap in dots per inch (dpi).
        The default is `144`.
        It is only allowed for PNG output, because it has no effect on the other formats.
    typst
        The Typst executable, looked up in `PATH` unless it contains a `/`.
        See [Local Executables][stepup.report.api--local-executables].
        The default is `${STEPUP_REPORT_TYPST}`, or `typst` when the variable is not set.
    typst_args
        Additional arguments for Typst.
        A string is split like a shell command,
        so a word with spaces or backslashes needs quotes inside the string.
        In a sequence of strings, e.g. a list, each item is one argument.
        Typst runs in `workdir`, so relative paths in these arguments are relative to `workdir`.
        The options that StepUp Report sets itself are not allowed:
        `--root` (use `path_root`), `--ppi` (use `resolution`),
        `--format` and `-f` (the format follows from `dest`), `--deps` and `--deps-format`.
    path_info
        A JSON file to which the dependencies of the step are written
        when the step succeeds, in the format of `dump_step_info()` of StepUp Core.
        It lists the main Typst source, the files in `inp` and `sys_input_paths`, the outputs,
        and the local files read by Typst, as reported in its dependency file.
        The file is an output of the step, but it does not list itself.
    optional
        When `True`, the step is only executed when needed by other steps.
    resources
        Named resources required to run this step, e.g. `{"gpu": 1}`.
        See `stepup.core.api.step()` for details.
    duration
        An initial estimate of the step's wall time in seconds.
        See `stepup.core.api.step()` for details.

    Returns
    -------
    step_info
        Holds relevant information of the step, useful for defining follow-up steps.

    Raises
    ------
    PathError
        When `path_typ` does not have the extension `.typ`,
        when `dest` is a file without the extension `.pdf`, `.svg`, `.png` or `.html`,
        when the name of a PDF or HTML file contains a page placeholder,
        when `path_info` does not have the extension `.json`,
        or when `sys_input_paths` contains a directory.
    StepUpError
        When `resolution` is not a strictly positive integer,
        when `resolution` is given for an output other than PNG,
        when `sys_inputs` or `sys_input_paths` is not a mapping,
        when a key or a value of `sys_inputs` or `sys_input_paths` would not reach Typst unchanged,
        when a value of `sys_inputs` has an unsupported type,
        when a value of `sys_input_paths` is not a path,
        when a key appears in both `sys_inputs` and `sys_input_paths`,
        when `typst_args` is neither a string nor a sequence of strings,
        when it is a string that cannot be split like a shell command,
        or when it contains an option that StepUp Report sets itself.

    Notes
    -----
    Environment variables in all path arguments are substituted immediately,
    and the variables referenced are added to the calling step's `env_deps` list with `amend()`.
    These substitutions are based on the state of `os.environ` in the calling script,
    at the time this function is called, not when the step is executed.
    """
    sys_inputs_quoted = format_sys_inputs(sys_inputs)
    with subs_env_vars() as subs_env:
        su_workdir = subs_env(workdir)
        su_path_typ = subs_env(path_typ, su_workdir)
        su_dest = subs_env(dest, su_workdir)
        su_inp = [subs_env(path, su_workdir) for path in coerce_paths(inp)]
        su_path_root = subs_env(path_root, su_workdir)
        su_path_info = subs_env(path_info, su_workdir)
        su_sys_input_paths, sys_input_paths_quoted = format_sys_input_paths(
            sys_input_paths, sys_inputs, subs_env, su_workdir
        )
    check_extension(su_path_typ, ".typ", "path_typ")
    path_out = make_path_out(su_path_typ, su_dest, ".pdf", [".svg", ".png", ".html"])
    check_page_placeholders(path_out, [".svg", ".png"], "dest")
    check_positive_int(resolution, "resolution")
    check_format_option(resolution, path_out, ".png", "resolution")
    if su_path_info is not None:
        check_extension(su_path_info, ".json", "path_info")

    parts = ["sr-compile-typst", shq(su_path_typ), shq(path_out)]
    paths_out = []
    if not has_page_placeholder(path_out):
        paths_out.append(path_out)
    if su_path_root is not None:
        parts.append(f"--root={shq(su_path_root)}")
    if sys_inputs_quoted != "":
        parts.append(f"--sys-input {sys_inputs_quoted}")
    if sys_input_paths_quoted != "":
        parts.append(f"--sys-input-path {sys_input_paths_quoted}")
    if resolution is not None:
        parts.append(f"--resolution={resolution}")
    if typst is not None:
        parts.append(f"--typst={quote_program(typst, 'typst')}")
    if typst_args is not None:
        words = split_args(typst_args, "typst_args")
        check_typst_args(words, "typst_args")
        if len(words) > 0:
            parts.append(f"--typst-args={shlex.quote(shlex.join(words))}")
    if su_path_info is not None:
        parts.append(f"--info={shq(su_path_info)}")
        paths_out.append(su_path_info)

    return run(
        " ".join(parts),
        inp=[su_path_typ, *su_inp, *su_sys_input_paths],
        out=paths_out,
        workdir=su_workdir,
        optional=optional,
        resources=resources,
        duration=duration,
    )


def convert_inkscape(
    path_svg: StrPath,
    /,
    dest: StrPath | None = None,
    *,
    inp: StrPath | Iterable[StrPath] = (),
    resolution: int | None = None,
    inkscape: StrPath | None = None,
    inkscape_args: str | Sequence[str] | None = None,
    path_info: StrPath | None = None,
    optional: bool = False,
    resources: dict[str, int] | str | None = None,
    duration: float | None = None,
) -> StepInfo:
    """Convert an SVG figure to PDF or PNG with Inkscape.

    The step depends on the environment variables in
    [`INKSCAPE_ENV_VARS`][stepup.report.tool_env.INKSCAPE_ENV_VARS].

    Parameters
    ----------
    path_svg
        The input SVG figure.
        It may contain `<image>` tags referring to other files included in the figure.
    dest
        Output destination: `None`, a directory with a trailing slash, or a file.
        When `None`, the output is written next to `path_svg`, with the extension `.pdf`.
        When `dest` is a directory, the output has the name of `path_svg`,
        with the extension `.pdf`.
        A file must have the extension `.pdf` or `.png`, which selects the output format.
    inp
        Additional inputs of the conversion, e.g. a file that Inkscape reads
        because of `inkscape_args`.
        The images that the SVG file refers to, recursively,
        are detected automatically when the step runs,
        see [Detected Inputs][stepup.report.api--detected-inputs].
    resolution
        The resolution in dots per inch (dpi) of the PNG output,
        and of filtered objects that are rasterized in the PDF output.
        When `None`, Inkscape uses its own default, 96 dpi as of Inkscape 1.4.
    inkscape
        The Inkscape executable, looked up in `PATH` unless it contains a `/`.
        See [Local Executables][stepup.report.api--local-executables].
        The default is `${STEPUP_REPORT_INKSCAPE}`, or `inkscape` when the variable is not set.
    inkscape_args
        Additional arguments for Inkscape,
        e.g. `"-T"` or `["-T"]` to convert text to paths.
        A string is split like a shell command,
        so a word with spaces or backslashes needs quotes inside the string.
        In a sequence of strings, e.g. a list, each item is one argument.
        The resolution is set with `resolution` instead,
        so `--export-dpi` and `-d` are not allowed.
        Files that Inkscape reads because of these arguments, e.g. with `--actions-file`,
        are not detected, so they must be declared with `inp`.
    path_info
        A JSON file to which the dependencies of the step are written
        when the step succeeds, in the format of `dump_step_info()` of StepUp Core.
        It lists the SVG file, the files in `inp`, the output and the files included in the figure.
        The file is an output of the step, but it does not list itself.
    optional
        When `True`, the step is only executed when needed by other steps.
    resources
        Named resources required to run this step, e.g. `{"gpu": 1}`.
        See `stepup.core.api.step()` for details.
    duration
        An initial estimate of the step's wall time in seconds.
        See `stepup.core.api.step()` for details.

    Returns
    -------
    step_info
        Holds relevant information of the step, useful for defining follow-up steps.

    Raises
    ------
    PathError
        When `path_svg` does not have the extension `.svg`,
        when `dest` is a file without the extension `.pdf` or `.png`,
        or when `path_info` does not have the extension `.json`.
    StepUpError
        When `resolution` is not a strictly positive integer,
        when `inkscape_args` is neither a string nor a sequence of strings,
        when it is a string that cannot be split like a shell command,
        or when it contains `--export-dpi` or `-d`.

    Notes
    -----
    The scan of the SVG file for images may be slow for large files.

    Environment variables in all path arguments are substituted immediately,
    and the variables referenced are added to the calling step's `env_deps` list with `amend()`.
    These substitutions are based on the state of `os.environ` in the calling script,
    at the time this function is called, not when the step is executed.
    """
    with subs_env_vars() as subs_env:
        su_path_svg = subs_env(path_svg)
        su_dest = subs_env(dest)
        su_inp = [subs_env(path) for path in coerce_paths(inp)]
        su_path_info = subs_env(path_info)
    check_extension(su_path_svg, ".svg", "path_svg")
    path_out = make_path_out(su_path_svg, su_dest, ".pdf", [".png"])
    check_positive_int(resolution, "resolution")
    if su_path_info is not None:
        check_extension(su_path_info, ".json", "path_info")
    parts = ["sr-convert-inkscape", shq(su_path_svg), shq(path_out)]
    paths_out = [path_out]
    if resolution is not None:
        parts.append(f"--resolution={resolution}")
    if inkscape is not None:
        parts.append(f"--inkscape={quote_program(inkscape, 'inkscape')}")
    if inkscape_args is not None:
        words = split_args(inkscape_args, "inkscape_args")
        check_inkscape_args(words, "inkscape_args")
        if len(words) > 0:
            parts.append(f"--inkscape-args={shlex.quote(shlex.join(words))}")
    if su_path_info is not None:
        parts.append(f"--info={shq(su_path_info)}")
        paths_out.append(su_path_info)
    return run(
        " ".join(parts),
        inp=[su_path_svg, *su_inp],
        out=paths_out,
        optional=optional,
        resources=resources,
        duration=duration,
    )


def convert_markdown(
    path_md: StrPath,
    /,
    dest: StrPath | None = None,
    *,
    inp: StrPath | Iterable[StrPath] = (),
    paths_css: StrPath | Iterable[StrPath] = (),
    path_info: StrPath | None = None,
    optional: bool = False,
    resources: dict[str, int] | str | None = None,
    duration: float | None = None,
) -> StepInfo:
    """Convert a Markdown file to HTML.

    The Markdown dialect approximates that of GitHub.
    It is CommonMark, extended with the following syntax:

    - tables,
    - strikethrough with one or two tildes, e.g. `~~text~~`,
    - bare URLs, `www.` addresses and email addresses that become links,
    - task list items, e.g. `- [ ] todo` and `- [x] done`,
    - alerts, e.g. a block quote that starts with `> [!NOTE]`,
    - footnotes, e.g. `[^1]` with a definition `[^1]: text`.

    Unlike on GitHub, all raw HTML is passed through, including e.g. `<script>` and `<style>`.
    Math is not supported.
    New syntax, e.g. math, will only be added as an option,
    so that the rendering of an existing document does not change.
    Every heading gets an `id` attribute, derived from its text, for links to sections.

    The Markdown file may start with front matter,
    i.e. a YAML mapping between two lines with `---`.
    Empty front matter is allowed.
    The keys are a subset of those that Pandoc uses for HTML output, with similar meanings.
    The following keys are used, and other keys are ignored:

    - `title`: the title of the HTML page.
      The default is the plain text of the first level 1 heading
      outside block quotes and lists, or `Untitled` when there is no such heading.
    - `css`: one CSS file, or a list of CSS files, to link to in the HTML header,
      after the files of `paths_css`, in the order of the list.
      A value that contains `://` is a URL, which is linked as it is and is not an input.
      Any other value is a local path, relative to the directory of the HTML file,
      and is detected as an input when the step runs.

    Parameters
    ----------
    path_md
        The input Markdown file.
    dest
        Output destination: `None`, a directory with a trailing slash, or a file.
        When `None`, the output is written next to `path_md`, with the extension `.html`.
        When `dest` is a directory, the output has the name of `path_md`,
        with the extension `.html`.
        A file must have the extension `.html`.
    inp
        Additional inputs of the conversion, e.g. a CSS file of the front matter
        that another step builds.
        The local CSS files of the front matter are detected automatically
        when the step runs, see [Detected Inputs][stepup.report.api--detected-inputs].
    paths_css
        One local CSS file, or a list of such files, to link to in the HTML header,
        in the order of the list.
        A URL is rejected, because these files are inputs of the step
        and are listed in `path_info` for archiving.
        CSS files may also be specified in the front matter,
        where a URL is accepted, linked as it is, and not an input of the step.
    path_info
        A JSON file to which the dependencies of the step are written
        when the step succeeds, in the format of `dump_step_info()` of StepUp Core.
        It lists the Markdown file, the files in `inp`, the HTML file
        and the local CSS files that the HTML file links to.
        The file is an output of the step, but it does not list itself.
    optional
        When `True`, the step is only executed when needed by other steps.
    resources
        Named resources required to run this step, e.g. `{"gpu": 1}`.
        See `stepup.core.api.step()` for details.
    duration
        An initial estimate of the step's wall time in seconds.
        See `stepup.core.api.step()` for details.

    Returns
    -------
    step_info
        Holds relevant information of the step, useful for defining follow-up steps.

    Raises
    ------
    PathError
        When `path_md` does not have the extension `.md`,
        when `dest` is a file without the extension `.html`,
        when a file in `paths_css` is a URL or does not have the extension `.css`,
        or when `path_info` does not have the extension `.json`.
    StepUpError
        When `paths_css` is a set.

    Notes
    -----
    Environment variables in all path arguments are substituted immediately,
    and the variables referenced are added to the calling step's `env_deps` list with `amend()`.
    These substitutions are based on the state of `os.environ` in the calling script,
    at the time this function is called, not when the step is executed.
    """
    check_ordered_paths(paths_css, "paths_css")
    with subs_env_vars() as subs_env:
        su_path_md = subs_env(path_md)
        su_dest = subs_env(dest)
        su_inp = [subs_env(path) for path in coerce_paths(inp)]
        su_paths_css = [subs_env(path) for path in coerce_paths(paths_css)]
        su_path_info = subs_env(path_info)
    check_extension(su_path_md, ".md", "path_md")
    path_out = make_path_out(su_path_md, su_dest, ".html")
    for path_css in su_paths_css:
        check_css_path(path_css, "paths_css")
    if su_path_info is not None:
        check_extension(su_path_info, ".json", "path_info")
    paths_inp = [su_path_md, *su_inp]
    parts = ["sr-convert-markdown", shq(su_path_md), shq(path_out)]
    paths_out = [path_out]
    if len(su_paths_css) > 0:
        parts.append(f"--css {shq(su_paths_css)}")
        paths_inp.extend(su_paths_css)
    if su_path_info is not None:
        parts.append(f"--info={shq(su_path_info)}")
        paths_out.append(su_path_info)
    return run(
        " ".join(parts),
        inp=paths_inp,
        out=paths_out,
        optional=optional,
        resources=resources,
        duration=duration,
    )


def convert_weasyprint(
    path_html: StrPath,
    /,
    dest: StrPath | None = None,
    *,
    inp: StrPath | Iterable[StrPath] = (),
    weasyprint_args: str | Sequence[str] | None = None,
    path_info: StrPath | None = None,
    optional: bool = False,
    resources: dict[str, int] | str | None = None,
    duration: float | None = None,
) -> StepInfo:
    """Convert an HTML document to PDF with WeasyPrint.

    WeasyPrint is an optional dependency of StepUp Report,
    which must be installed in the same Python environment,
    see the [installation instructions](../installation.md#weasyprint).

    The step depends on the environment variables in
    [`WEASYPRINT_ENV_VARS`][stepup.report.tool_env.WEASYPRINT_ENV_VARS].

    Parameters
    ----------
    path_html
        The input HTML file.
    dest
        Output destination: `None`, a directory with a trailing slash, or a file.
        When `None`, the output is written next to `path_html`, with the extension `.pdf`.
        When `dest` is a directory, the output has the name of `path_html`,
        with the extension `.pdf`.
        A file must have the extension `.pdf`.
    inp
        Additional inputs of the conversion, e.g. a style sheet given in `weasyprint_args`.
        Every local file that WeasyPrint loads is detected when the step runs,
        including style sheets imported in CSS, fonts, and images referenced in CSS or SVG files,
        see [Detected Inputs][stepup.report.api--detected-inputs].
    weasyprint_args
        Additional arguments for WeasyPrint.
        A string is split like a shell command,
        so a word with spaces or backslashes needs quotes inside the string.
        In a sequence of strings, e.g. a list, each item is one argument.
        Files that WeasyPrint reads because of these arguments, e.g. with `--stylesheet`,
        are not detected, so they must be declared with `inp`.
    path_info
        A JSON file to which the dependencies of the step are written
        when the step succeeds, in the format of `dump_step_info()` of StepUp Core.
        It lists the HTML file, the files in `inp`, the PDF,
        and the files that WeasyPrint loaded, which are detected as described for `inp`.
        The file is an output of the step, but it does not list itself.
    optional
        When `True`, the step is only executed when needed by other steps.
    resources
        Named resources required to run this step, e.g. `{"gpu": 1}`.
        See `stepup.core.api.step()` for details.
    duration
        An initial estimate of the step's wall time in seconds.
        See `stepup.core.api.step()` for details.

    Returns
    -------
    step_info
        Holds relevant information of the step, useful for defining follow-up steps.

    Raises
    ------
    PathError
        When `path_html` does not have the extension `.html`,
        when `dest` is a file without the extension `.pdf`,
        or when `path_info` does not have the extension `.json`.
    StepUpError
        When `weasyprint_args` is neither a string nor a sequence of strings,
        or when it is a string that cannot be split like a shell command.

    Notes
    -----
    Environment variables in all path arguments are substituted immediately,
    and the variables referenced are added to the calling step's `env_deps` list with `amend()`.
    These substitutions are based on the state of `os.environ` in the calling script,
    at the time this function is called, not when the step is executed.
    """
    with subs_env_vars() as subs_env:
        su_path_html = subs_env(path_html)
        su_dest = subs_env(dest)
        su_inp = [subs_env(path) for path in coerce_paths(inp)]
        su_path_info = subs_env(path_info)
    check_extension(su_path_html, ".html", "path_html")
    path_out = make_path_out(su_path_html, su_dest, ".pdf")
    if su_path_info is not None:
        check_extension(su_path_info, ".json", "path_info")
    parts = ["sr-convert-weasyprint", shq(su_path_html), shq(path_out)]
    paths_out = [path_out]
    if weasyprint_args is not None:
        words = split_args(weasyprint_args, "weasyprint_args")
        if len(words) > 0:
            parts.append(f"--weasyprint-args={shlex.quote(shlex.join(words))}")
    if su_path_info is not None:
        parts.append(f"--info={shq(su_path_info)}")
        paths_out.append(su_path_info)
    return run(
        " ".join(parts),
        inp=[su_path_html, *su_inp],
        out=paths_out,
        optional=optional,
        resources=resources,
        duration=duration,
    )


def diff_latex(
    path_old: StrPath,
    path_new: StrPath,
    /,
    dest: StrPath,
    *,
    inp: StrPath | Iterable[StrPath] = (),
    latexdiff: StrPath | None = None,
    latexdiff_args: str | Sequence[str] | None = None,
    optional: bool = False,
    resources: dict[str, int] | str | None = None,
    duration: float | None = None,
) -> StepInfo:
    r"""Mark up the differences between two LaTeX sources with latexdiff.

    Parameters
    ----------
    path_old
        The old tex or bbl source, with the same extension as `path_new`.
    path_new
        The new tex or bbl source.
    dest
        Output destination: a directory with a trailing slash, or a file.
        When `dest` is a directory, the output has the name of `path_new`.
        A file must have the extension of `path_new`.
    inp
        Additional inputs of latexdiff,
        e.g. the files included by `path_old` and `path_new`
        when `latexdiff_args` contains `--flatten`.
    latexdiff
        The latexdiff executable, looked up in `PATH` unless it contains a `/`.
        See [Local Executables][stepup.report.api--local-executables].
        The default is `${STEPUP_REPORT_LATEXDIFF}`, or `latexdiff` when the variable is not set.
    latexdiff_args
        Additional arguments for latexdiff, e.g. `--type=CFONT`.
        A string is split like a shell command,
        so a word with spaces or backslashes needs quotes inside the string.
        In a sequence of strings, e.g. a list, each item is one argument.
        For example, `--append-context2cmd=abstract,funding` makes latexdiff mark up the changes
        in the arguments of `\abstract` and `\funding`,
        which some journal templates expect in the preamble.
        The options `--no-label` and `--encoding=utf8` are always added,
        to make the output reproducible and encoded in UTF-8.
        Files that latexdiff reads because of these arguments,
        e.g. the included files with `--flatten`,
        are not detected, so they must be declared with `inp`.
    optional
        When `True`, the step is only executed when needed by other steps.
    resources
        Named resources required to run this step, e.g. `{"gpu": 1}`.
        See `stepup.core.api.step()` for details.
    duration
        An initial estimate of the step's wall time in seconds.
        See `stepup.core.api.step()` for details.

    Returns
    -------
    step_info
        Holds relevant information of the step, useful for defining follow-up steps.

    Raises
    ------
    PathError
        When `path_new` does not have the extension `.tex` or `.bbl`,
        when `path_old` or the output does not have the extension of `path_new`,
        or when the output is `path_new` or `path_old`.
    StepUpError
        When `latexdiff_args` is neither a string nor a sequence of strings,
        or when it is a string that cannot be split like a shell command.

    Notes
    -----
    Environment variables in all path arguments are substituted immediately,
    and the variables referenced are added to the calling step's `env_deps` list with `amend()`.
    These substitutions are based on the state of `os.environ` in the calling script,
    at the time this function is called, not when the step is executed.
    """
    with subs_env_vars() as subs_env:
        su_path_old = subs_env(path_old)
        su_path_new = subs_env(path_new)
        su_dest = subs_env(dest)
        su_inp = [subs_env(path) for path in coerce_paths(inp)]
    extension = check_extension(su_path_new, (".tex", ".bbl"), "path_new")
    check_extension(su_path_old, extension, "path_old")
    path_out = make_path_out(su_path_new, su_dest, None)
    check_dest_not_input([su_path_old], path_out)
    check_extension(path_out, extension, "dest")
    parts = ["sr-diff-latex", shq(su_path_old), shq(su_path_new), shq(path_out)]
    if latexdiff is not None:
        parts.append(f"--latexdiff={quote_program(latexdiff, 'latexdiff')}")
    if latexdiff_args is not None:
        words = split_args(latexdiff_args, "latexdiff_args")
        if len(words) > 0:
            parts.append(f"--latexdiff-args={shlex.quote(shlex.join(words))}")
    return run(
        " ".join(parts),
        inp=[su_path_old, su_path_new, *su_inp],
        out=path_out,
        optional=optional,
        resources=resources,
        duration=duration,
    )


def flatten_latex(
    path_tex: StrPath,
    /,
    dest: StrPath | None = None,
    *,
    inp: StrPath | Iterable[StrPath] = (),
    path_info: StrPath | None = None,
    optional: bool = False,
    resources: dict[str, int] | str | None = None,
    duration: float | None = None,
) -> StepInfo:
    r"""Flatten a LaTeX source by substituting the files it includes, e.g. with `\input`.

    The commands that include files, and how paths in the included files are resolved,
    are described in
    [Files Included in LaTeX Sources][stepup.report.api--files-included-in-latex-sources].

    An `\include{file.tex}` is replaced by the flattened file between two `\clearpage` commands,
    and so are `\includefrom`, `\subincludefrom` and `\subfileinclude`,
    which gives the same document as LaTeX when all files are included.
    The step fails on `\includeonly`, which a flattened file cannot reproduce,
    and on one of these commands in a file included with one of them, which LaTeX rejects too.
    The hooks `include/before`, `include/end` and `include/after` of LaTeX are not executed.

    The commands `\subfile` and `\subfileinclude` of the `subfiles` package are substituted too,
    with the body of the subfile between `\begingroup` and `\endgroup`, as in LaTeX.
    Paths in the body are relative to the directory of the subfile, and `\subfix` is resolved.
    The step fails on a subfile in which `\documentclass`, `\begin{document}` or `\end{document}`
    is missing or not on a separatge line,
    on the option `v1` of the `subfiles` package, and on a main file with the class `subfiles`.

    As in LaTeX, an included file ends at the line with `\endinput`,
    of which the rest is still copied, without `\endinput`.
    In the main file, `\endinput` is copied, because it has the same effect in the flattened file.

    Comments, verbatim environments, `\verb`, the `comment` environment
    and everything after `\end{document}` or after the line with `\endinput` in the main file
    are copied unchanged, but the code in `\iffalse` is not, see
    [Code Skipped in LaTeX Sources][stepup.report.api--code-skipped-in-latex-sources].

    Parameters
    ----------
    path_tex
        The main LaTeX source file.
    dest
        Output destination: `None`, a directory with a trailing slash, or a file.
        When `None`, the output is `{stem}-flat.tex` next to `path_tex`.
        When `dest` is a directory, the output has the name of `path_tex`.
        A file must have the extension `.tex`.
    inp
        Additional inputs of the LaTeX source, e.g. a table that another step generates.
        The files included with `\input`, `\include` and the commands of the `import`
        and `subfiles` packages are detected automatically when the step runs,
        see [Detected Inputs][stepup.report.api--detected-inputs].
    path_info
        A JSON file to which the dependencies of the step are written
        when the step succeeds, in the format of `dump_step_info()` of StepUp Core.
        It lists the main LaTeX source, the files in `inp`, the included files
        and the flattened output.
        The file is an output of the step, but it does not list itself.
    optional
        When `True`, the step is only executed when needed by other steps.
    resources
        Named resources required to run this step, e.g. `{"gpu": 1}`.
        See `stepup.core.api.step()` for details.
    duration
        An initial estimate of the step's wall time in seconds.
        See `stepup.core.api.step()` for details.

    Returns
    -------
    step_info
        Holds relevant information of the step, useful for defining follow-up steps.

    Raises
    ------
    PathError
        When `path_tex` does not have the extension `.tex`,
        when `dest` is a file without the extension `.tex`,
        when the output is `path_tex` itself,
        or when `path_info` does not have the extension `.json`.

    Notes
    -----
    Environment variables in all path arguments are substituted immediately,
    and the variables referenced are added to the calling step's `env_deps` list with `amend()`.
    These substitutions are based on the state of `os.environ` in the calling script,
    at the time this function is called, not when the step is executed.
    """
    with subs_env_vars() as subs_env:
        su_path_tex = subs_env(path_tex)
        su_dest = subs_env(dest)
        su_inp = [subs_env(path) for path in coerce_paths(inp)]
        su_path_info = subs_env(path_info)
    check_extension(su_path_tex, ".tex", "path_tex")
    path_out = make_path_out_flat(su_path_tex, su_dest)
    if su_path_info is not None:
        check_extension(su_path_info, ".json", "path_info")
    parts = ["sr-flatten-latex", shq(su_path_tex), shq(path_out)]
    paths_out = [path_out]
    if su_path_info is not None:
        parts.append(f"--info={shq(su_path_info)}")
        paths_out.append(su_path_info)
    return run(
        " ".join(parts),
        inp=[su_path_tex, *su_inp],
        out=paths_out,
        optional=optional,
        resources=resources,
        duration=duration,
    )


def nup_pdf(
    path_pdf: StrPath,
    /,
    dest: StrPath,
    *,
    nrow: int | None = None,
    ncol: int | None = None,
    margin: float | None = None,
    page_format: str | None = None,
    optional: bool = False,
    resources: dict[str, int] | str | None = None,
    duration: float | None = None,
) -> StepInfo:
    """Put multiple pages per sheet using a fixed layout.

    Parameters
    ----------
    path_pdf
        The original PDF document (with normal pages).
    dest
        Output destination: a directory with a trailing slash, or a file.
        When `dest` is a directory, the output has the name of `path_pdf`.
        A file must have the extension `.pdf`.
    nrow
        The number of rows on each output sheet.
        The default is `2`.
    ncol
        The number of columns on each output sheet.
        The default is `2`.
    margin
        The margin in mm between the pages on each output sheet and at the edges of the sheet.
        The pages keep their aspect ratio, so the margin can be larger in one direction.
        The default is `10.0`.
    page_format
        The output page format, e.g. `A4` or `letter`,
        optionally followed by `-L` for landscape or `-P` for portrait.
        The names are those of
        [`paper_size()`](https://pymupdf.readthedocs.io/en/latest/functions.html#paper_size)
        in PyMuPDF (checked with PyMuPDF 2.1),
        so the set of valid names may change with a PyMuPDF release.
        An unknown name is only reported when the step runs.
        The default is `A4-L`.
    optional
        When `True`, the step is only executed when needed by other steps.
    resources
        Named resources required to run this step, e.g. `{"gpu": 1}`.
        See `stepup.core.api.step()` for details.
    duration
        An initial estimate of the step's wall time in seconds.
        See `stepup.core.api.step()` for details.

    Returns
    -------
    step_info
        Holds relevant information of the step, useful for defining follow-up steps.

    Raises
    ------
    PathError
        When `path_pdf` does not have the extension `.pdf`,
        when `dest` is a file without the extension `.pdf`,
        or when the output is `path_pdf` itself.
    StepUpError
        When `nrow` or `ncol` is not a strictly positive integer,
        when `margin` is not a finite non-negative number,
        or when `page_format` is not `None` and not a string.

    Notes
    -----
    Environment variables in all path arguments are substituted immediately,
    and the variables referenced are added to the calling step's `env_deps` list with `amend()`.
    These substitutions are based on the state of `os.environ` in the calling script,
    at the time this function is called, not when the step is executed.
    """
    with subs_env_vars() as subs_env:
        su_path_pdf = subs_env(path_pdf)
        su_dest = subs_env(dest)
    check_extension(su_path_pdf, ".pdf", "path_pdf")
    path_out = make_path_out(su_path_pdf, su_dest, ".pdf")
    check_positive_int(nrow, "nrow")
    check_positive_int(ncol, "ncol")
    check_non_negative_float(margin, "margin")
    if not (page_format is None or isinstance(page_format, str)):
        raise StepUpError(f"`page_format` must be a string, got {type(page_format).__name__}.")
    parts = ["sr-nup-pdf", shq(su_path_pdf), shq(path_out)]
    if nrow is not None:
        parts.append(f"--nrow={nrow}")
    if ncol is not None:
        parts.append(f"--ncol={ncol}")
    if margin is not None:
        parts.append(f"--margin={margin}")
    if page_format is not None:
        parts.append(f"--page-format={shlex.quote(page_format)}")
    return run(
        " ".join(parts),
        inp=su_path_pdf,
        out=path_out,
        optional=optional,
        resources=resources,
        duration=duration,
    )


def rasterize_pdf(
    path_pdf: StrPath,
    /,
    dest: StrPath,
    *,
    resolution: int | None = None,
    quality: int | None = None,
    path_info: StrPath | None = None,
    optional: bool = False,
    resources: dict[str, int] | str | None = None,
    duration: float | None = None,
) -> StepInfo:
    """Render the pages of a PDF into a new PDF with JPEG bitmaps, or into PNG files.

    Parameters
    ----------
    path_pdf
        The input PDF file.
    dest
        Output destination: a directory with a trailing slash, or a file.
        When `dest` is a directory, the output is a PDF with the name of `path_pdf`.
        A file must have the extension `.pdf` or `.png`, which selects the output format.
        A PNG file is written for every page,
        and its name may contain the placeholders `{p}` (the page number),
        `{0p}` (the page number padded with zeros) and `{t}` (the number of pages),
        as in the output of `compile_typst()`.
        One of `{p}` and `{0p}` is required when the PDF has more than one page.
        With placeholders, the names of the PNG files are only known when the step runs,
        so they are amended as outputs of the step.
    resolution
        The resolution of the bitmap in dots per inch (dpi).
        The default is `144`, as in `compile_typst()`.
    quality
        The JPEG quality of the bitmap, from 1 to 100.
        The default is `50`.
        It is only allowed for PDF output, because PNG files are not compressed with JPEG.
    path_info
        A JSON file to which the dependencies of the step are written
        when the step succeeds, in the format of `dump_step_info()` of StepUp Core.
        It lists the input PDF and the outputs,
        including the PNG files whose names are only known when the step runs.
        The file is an output of the step, but it does not list itself.
    optional
        When `True`, the step is only executed when needed by other steps.
    resources
        Named resources required to run this step, e.g. `{"gpu": 1}`.
        See `stepup.core.api.step()` for details.
    duration
        An initial estimate of the step's wall time in seconds.
        See `stepup.core.api.step()` for details.

    Returns
    -------
    step_info
        Holds relevant information of the step, useful for defining follow-up steps.

    Raises
    ------
    PathError
        When `path_pdf` does not have the extension `.pdf`,
        when `dest` is a file without the extension `.pdf` or `.png`,
        when the name of a PDF file contains a page placeholder,
        when the output is `path_pdf` itself,
        or when `path_info` does not have the extension `.json`.
    StepUpError
        When `resolution` is not a strictly positive integer,
        when `quality` is not an integer from 1 to 100,
        or when `quality` is given for a PNG output.

    Notes
    -----
    Environment variables in all path arguments are substituted immediately,
    and the variables referenced are added to the calling step's `env_deps` list with `amend()`.
    These substitutions are based on the state of `os.environ` in the calling script,
    at the time this function is called, not when the step is executed.
    """
    with subs_env_vars() as subs_env:
        su_path_pdf = subs_env(path_pdf)
        su_dest = subs_env(dest)
        su_path_info = subs_env(path_info)
    check_extension(su_path_pdf, ".pdf", "path_pdf")
    path_out = make_path_out(su_path_pdf, su_dest, ".pdf", [".png"])
    check_page_placeholders(path_out, [".png"], "dest")
    check_positive_int(resolution, "resolution")
    check_jpeg_quality(quality, "quality")
    check_format_option(quality, path_out, ".pdf", "quality")
    if su_path_info is not None:
        check_extension(su_path_info, ".json", "path_info")
    parts = ["sr-rasterize-pdf", shq(su_path_pdf), shq(path_out)]
    if resolution is not None:
        parts.append(f"--resolution={resolution}")
    if quality is not None:
        parts.append(f"--quality={quality}")
    paths_out = [] if has_page_placeholder(path_out) else [path_out]
    if su_path_info is not None:
        parts.append(f"--info={shq(su_path_info)}")
        paths_out.append(su_path_info)
    return run(
        " ".join(parts),
        inp=su_path_pdf,
        out=paths_out,
        optional=optional,
        resources=resources,
        duration=duration,
    )


def sanitize_bibtex(
    path_bib: StrPath,
    /,
    dest: StrPath | None = None,
    *,
    fix: bool = False,
    paths_cites: StrPath | Iterable[StrPath] = (),
    path_config: StrPath | None = None,
    optional: bool = False,
    resources: dict[str, int] | str | None = None,
    duration: float | None = None,
) -> StepInfo:
    r"""Check and clean up a BibTeX file.

    By default, the step only checks `path_bib` and writes nothing.
    It fails when `path_bib` needs a cleanup or has problems that must be fixed by hand.
    The cleanup is applied in place with `fix=True`, or written to a copy with `dest`.

    The check passes only when `path_bib` is identical, byte for byte,
    to the file that the cleanup would write.
    That file has the following layout:

    ```bibtex
    @article{Smith2020,
     author = {Smith, John},
     month = jan,
     title = {A Title}
    }

    @book{doe2021,
     publisher = {Pub},
     year = {2021}
    }
    ```

    The entry type and the field names are written in lowercase, and the key as in `path_bib`.
    The fields are sorted by name, one per line, and indented by one space.
    Every value is written in braces, except for the month macros `jan` to `dec`.
    The closing brace of an entry is on a separate line,
    and the entries are separated by one empty line.
    The file ends with a single newline after the last closing brace,
    or is empty when it has no entries.

    Parameters
    ----------
    path_bib
        The BibTeX file to sanitize.
    dest
        Destination of a cleaned copy: `None`, a directory with a trailing slash, or a file.
        `path_bib` itself is left unchanged.
        This suits a BibTeX file that another tool regenerates,
        e.g. the automatic export of a reference manager, which would undo a fix in place.
        Unlike in the other functions, `None` does not derive an output name from `path_bib`,
        because LaTeX would never read such a copy.
        Instead, no copy is written.
        When `dest` is a directory, the copy has the name of `path_bib`.
        A file must have the extension `.bib`.
    fix
        When `True`, `path_bib` is rewritten in place when it needs a cleanup,
        and the step then fails, so that the changes can be reviewed before the next build.
        It cannot be combined with `dest`.
    paths_cites
        One file with the citations of a document, or several such files,
        used to report unused entries and missing citations, of which the latter are an error.
        Several files suit documents that share one BibTeX file,
        e.g. a paper and its supplementary information.
        An entry is then unused when no file cites it,
        and a citation is missing when any file cites a key without an entry.
        The order of the files does not matter, and a set is accepted.
        The extension of each file selects its format, and only `.aux` is supported:
        the aux file of a LaTeX document.
        The aux files that each one loads, e.g. those of the files included with `\include`,
        are read too and become inputs of the step when it runs.
        The citations written for biblatex are not recognized, so they are not checked.
        The keys of the setting `ignored_citations` in
        [`SanitizeBibtexConfig`][stepup.report.sanitize_bibtex.SanitizeBibtexConfig]
        are not checked either.
        The citations are checked against the entries of `path_bib` only,
        so the `\bibliography{...}` of each document must list one database of your own.
        Merge several databases into one file,
        or leave out `paths_cites`, which still cleans each file but does not check the citations.
        The databases generated by templates do not count,
        e.g. `<jobname>Notes.bib` of REVTeX 4.2 and `acs-<jobname>.bib` of achemso,
        because the citations of their entries are ignored, see `ignored_citations`.
        When empty, the citations are not checked.
    path_config
        The YAML configuration file for the `sr-sanitize-bibtex` script.
        When `None`, a minimal cleanup is performed, with the defaults of
        [`SanitizeBibtexConfig`][stepup.report.sanitize_bibtex.SanitizeBibtexConfig].
    optional
        When `True`, the step is only executed when needed by other steps.
        This requires `dest`, because without it the step has no outputs and would never run.
    resources
        Named resources required to run this step, e.g. `{"gpu": 1}`.
        See `stepup.core.api.step()` for details.
    duration
        An initial estimate of the step's wall time in seconds.
        See `stepup.core.api.step()` for details.

    Returns
    -------
    step_info
        Holds relevant information of the step, useful for defining follow-up steps.

    Raises
    ------
    PathError
        When `path_bib` does not have the extension `.bib`,
        when `dest` is a file without the extension `.bib`,
        when the output is `path_bib` itself,
        when a file in `paths_cites` does not have the extension `.aux`,
        or when `path_config` does not have the extension `.yaml` or `.yml`.
    StepUpError
        When `dest` and `fix` are both given,
        or when `optional` is `True` without `dest`.

    Notes
    -----
    Environment variables in all path arguments are substituted immediately,
    and the variables referenced are added to the calling step's `env_deps` list with `amend()`.
    These substitutions are based on the state of `os.environ` in the calling script,
    at the time this function is called, not when the step is executed.
    """
    with subs_env_vars() as subs_env:
        su_path_bib = subs_env(path_bib)
        su_dest = subs_env(dest)
        # The order of the citation files has no effect,
        # but the command must be the same in every run of plan.py, also for a set.
        su_paths_cites = sorted({subs_env(path) for path in coerce_paths(paths_cites)})
        su_path_config = subs_env(path_config)
    check_extension(su_path_bib, ".bib", "path_bib")
    path_out = None if su_dest is None else make_path_out(su_path_bib, su_dest, ".bib")
    if fix and path_out is not None:
        raise StepUpError("`dest` and `fix` are mutually exclusive.")
    if optional and path_out is None:
        raise StepUpError("`optional=True` requires `dest`: without it, the step would never run.")
    for path_cites in su_paths_cites:
        check_extension(path_cites, CITATION_EXTENSIONS, "paths_cites")
    if su_path_config is not None:
        check_extension(su_path_config, (".yaml", ".yml"), "path_config")

    parts = ["sr-sanitize-bibtex", shq(su_path_bib)]
    paths_out = []
    if path_out is not None:
        parts.append(shq(path_out))
        paths_out.append(path_out)
    if fix:
        parts.append("--fix")
    paths_inp = [su_path_bib]
    if len(su_paths_cites) > 0:
        parts.append(f"--cites {shq(su_paths_cites)}")
        paths_inp.extend(su_paths_cites)
    if su_path_config is not None:
        parts.append(f"--config={shq(su_path_config)}")
        paths_inp.append(su_path_config)
    return run(
        " ".join(parts),
        inp=paths_inp,
        out=paths_out,
        optional=optional,
        resources=resources,
        duration=duration,
    )


def unplot(
    path_svg: StrPath,
    /,
    dest: StrPath | None = None,
    *,
    optional: bool = False,
    resources: dict[str, int] | str | None = None,
    duration: float | None = None,
) -> StepInfo:
    """Extract data points from axes and curves traced over a plot in an SVG file.

    Parameters
    ----------
    path_svg
        The SVG file with paths drawn on top of the bitmap plot.
    dest
        Output destination: `None`, a directory with a trailing slash, or a file.
        When `None`, the output is written next to `path_svg`, with the extension `.json`.
        When `dest` is a directory, the output has the name of `path_svg`,
        with the extension `.json`.
        A file must have the extension `.json`.
    optional
        When `True`, the step is only executed when needed by other steps.
    resources
        Named resources required to run this step, e.g. `{"gpu": 1}`.
        See `stepup.core.api.step()` for details.
    duration
        An initial estimate of the step's wall time in seconds.
        See `stepup.core.api.step()` for details.

    Returns
    -------
    step_info
        Holds relevant information of the step, useful for defining follow-up steps.

    Raises
    ------
    PathError
        When `path_svg` does not have the extension `.svg`,
        or when `dest` is a file without the extension `.json`.

    Notes
    -----
    Environment variables in all path arguments are substituted immediately,
    and the variables referenced are added to the calling step's `env_deps` list with `amend()`.
    These substitutions are based on the state of `os.environ` in the calling script,
    at the time this function is called, not when the step is executed.
    """
    with subs_env_vars() as subs_env:
        su_path_svg = subs_env(path_svg)
        su_dest = subs_env(dest)
    check_extension(su_path_svg, ".svg", "path_svg")
    path_out = make_path_out(su_path_svg, su_dest, ".json")
    parts = ["sr-unplot", shq(su_path_svg), shq(path_out)]
    return run(
        " ".join(parts),
        inp=su_path_svg,
        out=path_out,
        optional=optional,
        resources=resources,
        duration=duration,
    )
