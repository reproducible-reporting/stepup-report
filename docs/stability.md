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
This guarantee only covers the interfaces listed on this page,
except those under [Not Covered](#not-covered).
Everything else is internal and may change in any release.
In Python code, this means that you should import only from `stepup.report.api`.

## Python API

- The functions in [`stepup.report.api`](reference/stepup.report.api.md):
  their names, parameters and defaults,
  and the behavior described in their docstrings
  and in the module overview of the API reference.
  Functions documented as experimental are excluded, see [Not Covered](#not-covered).
- The `STEPUP_REPORT_*` environment variables
  that the API reference mentions as defaults of arguments,
  e.g. `STEPUP_REPORT_LATEX` and `STEPUP_REPORT_INKSCAPE`.

## Files in Your Workflow

The stability guarantee applies to the following parts of your workflow files:

- The comments `%STEPUP inp`, `%STEPUP out`, `%STEPUP vol` and `%STEPUP ignore`
  in the LaTeX sources of [`compile_latex()`][stepup.report.api.compile_latex],
  with the syntax documented there.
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
This concerns:

- The LaTeX commands recognized by [`compile_latex()`][stepup.report.api.compile_latex]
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

For these detected inputs:

- A release may detect more files at any time, because this only adds dependencies.
- A release that stops detecting a file that a step reads is a breaking change,
  because your project could then build in the wrong order or miss a rebuild.
- Detecting a file that a step does not read is a bug,
  which a micro release may fix by detecting the file that the step reads instead.
  The known cases are described in
  [Files Included in LaTeX Sources][files-included-in-latex-sources].

Unlike the other steps, [`check_hrefs()`][stepup.report.api.check_hrefs]
also requires every local file that it detects to exist,
and every remote URL to be accepted by its configuration.
A future release may make it check more kinds of references,
e.g. images or style sheets in addition to links,
which may reveal broken references that went unnoticed before.
Such a release is not treated as a breaking change.

## Output Files of StepUp Report

- The structure of the JSON file written by [`unplot()`][stepup.report.api.unplot],
  as explained in the [Unplot](tutorials/unplot.md) tutorial.
- The paths of the outputs, as the docstrings describe them,
  e.g. how `dest` determines the output paths,
  or the `.bbl` file written by [`compile_latex()`][stepup.report.api.compile_latex].
- The files listed in the step info file written with `path_info`,
  as far as the docstrings describe them.
  The format of this file itself is defined by StepUp Core.
- The layout of the BibTeX file written by
  [`sanitize_bibtex()`][stepup.report.api.sanitize_bibtex], as described in its docstring.
  A check without `fix` or `dest` expects this layout,
  so it keeps passing after a micro release.
  One exception: with `abbreviate_journals`,
  a new version of pyiso4 may abbreviate a journal differently,
  as explained in [`BibsaneConfig`][stepup.report.sanitize_bibtex.BibsaneConfig].

## External Programs

A release may raise the minimum version of an external program that StepUp Report supports.
Such a release is not treated as a breaking change.
The current release is tested with the following versions:

| Program                        | Version                | Used by                                                    |
| ------------------------------ | ---------------------- | ---------------------------------------------------------- |
| pdfLaTeX, XeLaTeX and LuaLaTeX | TeX Live 2026          | [`compile_latex()`][stepup.report.api.compile_latex]       |
| BibTeX                         | 0.99e of TeX Live 2026 | [`compile_latex()`][stepup.report.api.compile_latex]       |
| latexdiff                      | 1.4.0                  | [`diff_latex()`][stepup.report.api.diff_latex]             |
| Inkscape                       | 1.4.4                  | [`convert_inkscape()`][stepup.report.api.convert_inkscape] |
| Tectonic                       | 0.17.0                 | [`compile_tectonic()`][stepup.report.api.compile_tectonic] |
| Typst                          | 0.15.0                 | [`compile_typst()`][stepup.report.api.compile_typst]       |

The Python libraries that StepUp Report uses, including WeasyPrint,
are dependencies of the package, with their minimum versions set in its metadata.

## Not Covered

The following may change in any release:

- The `sr-*` commands, including their names, positional arguments and options.
  They connect the steps defined by the API functions to their implementation.
- All other modules of the `stepup.report` package,
  including the names listed in their `__all__`.
  These serve the implementation.
- The exact formatting of the LaTeX source written by
  [`flatten_latex()`][stepup.report.api.flatten_latex]
  and the HTML written by [`convert_markdown()`][stepup.report.api.convert_markdown].
  Only their meaning for LaTeX or a browser is covered, not their layout.
- Results that depend on the version of a library or program that StepUp Report uses,
  e.g. the page format names of PyMuPDF,
  the HTML rendered by markdown-it-py (including the `id` attributes of headings),
  and the files written by LaTeX, Inkscape or WeasyPrint.
- The wording of messages and other output on the terminal.
- Which environment variables of external programs, e.g. `TEXMF`,
  are tracked as inputs of a step,
  as listed in [`stepup.report.tool_env`](reference/stepup.report.tool_env.md).
  A release may track another variable that changes the output of a program,
  which makes the affected steps run again.
- Additions to built-in lists that mirror the conventions of external tools,
  e.g. the LaTeX environments skipped in your sources when another package defines them,
  or the default value of `ignored_citations` in
  [`BibsaneConfig`][stepup.report.sanitize_bibtex.BibsaneConfig]
  when a new LaTeX template writes another control citation.
- Features documented as experimental:
  [`compile_tectonic()`][stepup.report.api.compile_tectonic],
  including its `STEPUP_REPORT_TECTONIC_*` variables
  and the dependency file it keeps with `keep_deps`.
- The HTML output of [`compile_typst()`][stepup.report.api.compile_typst],
  because Typst itself only supports it as an experimental feature, as of Typst 0.15.
  When Typst changes its HTML export, `compile_typst()` follows.
- The inputs detected by [`compile_typst()`][stepup.report.api.compile_typst].
  These are the files that Typst lists in its dependency file,
  which may differ between versions of Typst.
  Unlike any other input file in [Detected Inputs](#detected-inputs),
  StepUp Report does not scan typst files itself to detect dependencies.
- The entry point `stepup.env_vars`,
  which is an interface between the packages of StepUp, not one for users.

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
