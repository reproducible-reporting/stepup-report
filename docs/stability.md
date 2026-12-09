---
description: >-
  The interfaces of StepUp Report that the version number protects,
  and those that may change in any release.
---

<!--
SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
SPDX-License-Identifier: CC-BY-SA-4.0
-->

# Stability

StepUp Report follows [Effort-based Versioning](https://jacobtomlinson.dev/effver/).
A release that requires you to change your project,
e.g. your `plan.py`, your LaTeX sources or a configuration file,
increments the macro or the meso version number.
This stability is only guaranteed for interfaces listed on this page.
All other aspects of StepUp Report are considered internal and may change between micro releases.

## Python API

- The functions in [`stepup.report.api`](reference/stepup.report.api.md):
  their names, parameters and defaults,
  and the behavior described in their docstrings
  and in the sections at the top of the API reference.
- The `STEPUP_REPORT_*` environment variables
  that the API reference mentions as defaults of arguments,
  e.g. `STEPUP_REPORT_LATEX` and `STEPUP_REPORT_INKSCAPE_ARGS`.

## Files In Your Workflow

The stability guarantee applies to the following parts of your workflow files:

- The comments `%REPREP inp`, `%REPREP out`, `%REPREP vol` and `%REPREP ignore`
  in the LaTeX sources of [`compile_latex()`][stepup.report.api.compile_latex].
- The YAML configuration files of [`check_hrefs()`][stepup.report.api.check_hrefs]
  and [`sanitize_bibtex()`][stepup.report.api.sanitize_bibtex]:
  their keys, the allowed values, the defaults and their meaning,
  as documented in [`CheckHrefsConfig`][stepup.report.check_hrefs.CheckHrefsConfig]
  and [`BibsaneConfig`][stepup.report.sanitize_bibtex.BibsaneConfig].
  Only the YAML files are covered, not the use of these classes in Python.
- The field `bibsane` in the BibTeX entries of
  [`sanitize_bibtex()`][stepup.report.api.sanitize_bibtex].
- The attributes `axis`, `low`, `high`, `scale` and `units` of the axes,
  and `data` of the curves, in the SVG files of [`unplot()`][stepup.report.api.unplot],
  as explained in the [Unplot](tutorials/unplot.md) tutorial.
- The Markdown dialect of [`convert_markdown()`][stepup.report.api.convert_markdown]
  and [`check_hrefs()`][stepup.report.api.check_hrefs],
  i.e. the syntax that the docstring of `convert_markdown()` lists,
  and the keys `title` and `css` in the front matter.
- The text encoding of the files that StepUp Report reads and writes,
  as described in [Text Encoding](text_encoding.md).

## Detected Inputs

Several steps detect inputs by scanning your files,
see [Detected Inputs][detected-inputs].
A release may detect more files at any time, because this only adds dependencies.
A release that stops detecting a file that the step uses is treated as a breaking change,
because a project that relied on it could then build in the wrong order or miss a rebuild.
A detected file that the step does not use is a bug,
and a micro release may replace it by the file that the step uses.
For example, LaTeX reads `sub.v2.tex` for `\input{sub.v2}` when that file exists,
while StepUp Report detects `sub.v2`,
as described with the other known limits in
[Files Included in LaTeX Sources][files-included-in-latex-sources].
This applies to:

- The LaTeX commands followed by [`compile_latex()`][stepup.report.api.compile_latex]
  and [`flatten_latex()`][stepup.report.api.flatten_latex],
  see [Files Included in LaTeX Sources][files-included-in-latex-sources],
  and the code they skip,
  see [Code Skipped in LaTeX Sources][code-skipped-in-latex-sources].
- The `<image>` elements that [`convert_inkscape()`][stepup.report.api.convert_inkscape]
  follows in SVG files.
- The local CSS files in the front matter of
  [`convert_markdown()`][stepup.report.api.convert_markdown].
- The local files that WeasyPrint loads in
  [`convert_weasyprint()`][stepup.report.api.convert_weasyprint].
- The distinction between local paths, remote URLs and ignored links in
  [`check_hrefs()`][stepup.report.api.check_hrefs],
  described in the reference of
  [`stepup.report.check_hrefs`](reference/stepup.report.check_hrefs.md).

Lists that follow external tools may be extended in any release,
e.g. the environments skipped in LaTeX sources when they are defined by another package,
or the default value of `ignored_citations` in
[`BibsaneConfig`][stepup.report.sanitize_bibtex.BibsaneConfig]
when a new LaTeX template writes another control citation.

## Output Files Of StepUp Report

- The structure of the JSON file written by [`unplot()`][stepup.report.api.unplot],
  as explained in the [Unplot](tutorials/unplot.md) tutorial.
- The paths of the outputs, as the docstrings describe them,
  e.g. the rules of `dest` and the `.bbl` file of
  [`compile_latex()`][stepup.report.api.compile_latex].
- The files listed in a step info file, written with `path_info` or `--info`,
  as far as the docstrings describe them.
  The format of the step info file itself is defined by StepUp Core.
- The layout of the BibTeX file written by
  [`sanitize_bibtex()`][stepup.report.api.sanitize_bibtex], as described in its docstring.
  A check without `fix` or `dest` compares `path_bib` byte for byte with this file,
  so it keeps passing after a micro release.
  One exception remains: with `abbreviate_journals`,
  a new version of pyiso4 may abbreviate a journal differently,
  as explained in [`BibsaneConfig`][stepup.report.sanitize_bibtex.BibsaneConfig].

## Not Covered

The following may change in any release:

- The `sr-*` commands, including their names, positional arguments and options.
  They connect the steps defined by the API functions to their implementation.
- All other modules of the `stepup.report` package,
  including the names listed in their `__all__`.
  These serve the implementation.
- The entry point `stepup.env_vars`,
  which is an interface between the packages of StepUp, not one for users.
- The exact formatting of the LaTeX source written by
  [`flatten_latex()`][stepup.report.api.flatten_latex]
  and the HTML written by [`convert_markdown()`][stepup.report.api.convert_markdown].
  Their meaning for LaTeX or a browser is covered, their layout is not.
- Results that depend on the version of a library or program that StepUp Report uses,
  e.g. the journal abbreviations of pyiso4, the page format names of PyMuPDF,
  the HTML rendered by markdown-it-py (including the `id` attributes of headings),
  and the files written by LaTeX, Inkscape or WeasyPrint.
- The wording of messages and other output on the terminal.
- The environment variables listed in
  [`stepup.report.tool_env`](reference/stepup.report.tool_env.md).
  A release may add a variable that changes the output of a program,
  which makes the affected steps run again.
- Features documented as experimental:
  [`compile_tectonic()`][stepup.report.api.compile_tectonic]
  and [`compile_typst()`][stepup.report.api.compile_typst],
  including their `STEPUP_REPORT_TECTONIC_*` and `STEPUP_REPORT_TYPST_*` variables
  and the dependency files they keep with `keep_deps`.

<!--
The anchors of these sections are generated from the docstring of stepup.report.api,
so rumdl cannot find them in the Markdown source of the API reference.
The strict build of the documentation still checks them.
-->
<!-- rumdl-disable MD051 -->
[detected-inputs]: reference/stepup.report.api.md#stepup.report.api--detected-inputs
[files-included-in-latex-sources]: reference/stepup.report.api.md#stepup.report.api--files-included-in-latex-sources
[code-skipped-in-latex-sources]: reference/stepup.report.api.md#stepup.report.api--code-skipped-in-latex-sources
<!-- rumdl-enable MD051 -->
