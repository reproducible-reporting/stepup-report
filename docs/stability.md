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
A release that requires you to change a working project
increments the macro or the meso version number.

## What Is Covered

The guarantee covers the following interfaces, as far as their documentation describes them:

- The Python API in [`stepup.report.api`](reference/stepup.report.api.md),
  including the `STEPUP_REPORT_*` environment variables that it mentions.
- The files you write for StepUp Report:
  the `%STEPUP` markers in the LaTeX sources of
  [`compile_latex()`][stepup.report.api.compile_latex],
  the YAML configuration files of [`check_hrefs()`][stepup.report.api.check_hrefs]
  and [`sanitize_bibtex()`][stepup.report.api.sanitize_bibtex],
  the `sanitize` field in BibTeX entries,
  the attributes in the SVG files of [`unplot()`][stepup.report.api.unplot],
  and the Markdown dialect and front matter of
  [`convert_markdown()`][stepup.report.api.convert_markdown].
- The inputs that steps detect by scanning your files, see [Detected Inputs][detected-inputs].
- The paths and the documented formats of the output files,
  e.g. the JSON file of `unplot()` and the BibTeX file of `sanitize_bibtex()`.
- The [text encoding](text_encoding.md) of the files that StepUp Report reads and writes.

## Changes That Are Not Breaking

A micro release may:

- Add features, e.g. a function, an argument whose default keeps the current behavior,
  or a configuration key.
- Detect more inputs.
  Detecting fewer of the files that a step reads is a breaking change.
- Reveal problems that were already in your project,
  e.g. when `check_hrefs()` checks more of your references,
  or `sanitize_bibtex()` finds more missing citations or malformed entries.
- Fix bugs, i.e. behavior that contradicts the documentation or gives a wrong result.
- Follow changes in the external programs and libraries that StepUp Report uses,
  or raise their minimum versions.

Hence, a check that passed before may fail after a micro release.
When you cannot afford that, e.g. in a CI job, pin the exact version of StepUp Report.

## Not Covered

The following may change in any release:

- Everything that is not listed above, including all other modules of `stepup.report`
  and the `sr-*` commands that the steps run.
  In Python code, import only from `stepup.report.api`.
- The wording of messages on the terminal.
- The layout of generated LaTeX and HTML, as opposed to its meaning.
- Features documented as experimental,
  e.g. [`compile_tectonic()`][stepup.report.api.compile_tectonic]
  and the HTML output of [`compile_typst()`][stepup.report.api.compile_typst].

## Tested Versions of External Programs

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

<!--
The anchor of this section is generated from the docstring of stepup.report.api,
so rumdl cannot find it in the Markdown source of the API reference.
The strict build of the documentation still checks it.
-->
<!-- rumdl-disable MD051 -->
[detected-inputs]: reference/stepup.report.api.md#stepup.report.api--detected-inputs
<!-- rumdl-enable MD051 -->
