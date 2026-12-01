---
description: >-
  Release notes for every version of StepUp Report,
  following Keep a Changelog and effort-based versioning.
---

<!--
SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
SPDX-License-Identifier: CC-BY-SA-4.0
-->

# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Effort-based Versioning](https://jacobtomlinson.dev/effver/).
(Changes to features documented as "experimental" will not increment macro and meso version numbers.)

## [Unreleased][]

(no changes yet)

## [4.3.0a1][] - 2026-12-01 {: #v4.3.0a1 }

Update for StepUp Core 4.3.0a2.
The commands of many steps change in this release,
so these steps run again once after the upgrade.

### Added

- `compile_latex()` has an argument `latex_args`
  and `convert_weasyprint()` has an argument `weasyprint_args`,
  for extra arguments of LaTeX and WeasyPrint.
  Their commands have the matching options `--latex-args` and `--weasyprint-args`,
  which fall back to the new variables `STEPUP_REPORT_LATEX_ARGS`
  and `STEPUP_REPORT_WEASYPRINT_ARGS`.
  The arguments of `compile_latex()` are passed to every run of LaTeX.
- The arguments for extra arguments of a program, e.g. `typst_args`, also accept a string,
  which is split like a shell command, e.g. `typst_args="--pages 2 --no-pdf-tags"`.
  Before, a string was split into single characters.
- Every API function that detects inputs when its step runs has an optional argument `inp`,
  as `compile_typst()` already had:
  `check_hrefs()`, `compile_latex()`, `compile_tectonic()`, `convert_inkscape()`,
  `convert_markdown()`, `convert_weasyprint()`, `diff_latex()` and `flatten_latex()`.
  It declares inputs built by other steps in advance, which improves scheduling,
  and files that the program reads because of its extra arguments, which are not detected,
  e.g. a style sheet given to WeasyPrint with `--stylesheet`.
- `convert_markdown()`, `flatten_latex()` and `raster_pdf()` have an argument `path_info`,
  and their commands the matching option `--info`,
  as the other functions whose steps amend their dependencies.
  The step info file lists the local CSS files of the HTML output,
  the files included in the LaTeX source,
  or the PNG files with page placeholders in their names, respectively.
- The new variable `STEPUP_REPORT_LATEX_MAXREP` sets the maximum number of LaTeX runs
  of `compile_latex()` and `sr-compile-latex`, which remains `5` when it is not set.
  The argument `maxrep` of `compile_latex()` defaults to `None`,
  and an explicit value overrides the variable.

### Changed

- **Breaking:** The command `sr-bibsane` and its module `stepup.report.bibsane`
  are renamed to `sr-sanitize-bibtex` and `stepup.report.sanitize_bibtex`,
  after the API function `sanitize_bibtex()`, as for the other commands.
  The class `BibsaneConfig` and the field `bibsane` in a BibTeX entry keep their names.

- **Breaking:** The command line of every command of StepUp Report resembles its API function.
  The positional arguments are named after what they are, e.g. `sr-nup-pdf pdf dest`.
  The output `dest` has the same meaning as in the API function:
  it is optional where the API function has a default,
  and it is a directory when it ends with a slash.
  Apart from the names in `--help`, this changes the following command lines:

    - `sr-sanitize-bibtex bib [dest]` replaces the option `--out`,
      and cleans up the BibTeX file in place when `dest` is omitted.
    - `sr-compile-tectonic tex [dest]` replaces `--outdir`,
      and `sr-compile-typst typ [dest]` replaces `--out`.
    - `sr-convert-inkscape`, `sr-convert-markdown`, `sr-convert-weasyprint`,
      `sr-flatten-latex` and `sr-unplot` derive the output from their input when `dest` is omitted.
    - The option `--step-info` is renamed to `--info`.
    - The extra arguments for Inkscape, Tectonic and Typst are given
      with the options `--inkscape-args`, `--tectonic-args` and `--typst-args`,
      instead of after `--`.
      A value that starts with a dash must be written as `--typst-args=-X`.
      An empty value adds no extra arguments,
      while an omitted option falls back to the variable.
    - `sr-compile-latex` runs BibTeX by default, as `compile_latex()` does,
      and the option `--no-run-bibtex` replaces `--run-bibtex`.

- **Breaking:** The argument `step_info` of `compile_latex()`, `compile_tectonic()`,
  `compile_typst()`, `convert_inkscape()` and `convert_weasyprint()` is renamed to `path_info`,
  following the conventions for the API functions of StepUp extensions,
  which keep `step_info` for the returned `StepInfo` object.

- **Breaking:** The arguments `tectonic_args`, `typst_args` and `inkscape_args`
  of `compile_tectonic()`, `compile_typst()` and `convert_inkscape()`,
  and `paths_css` of `convert_markdown()`, default to `None`,
  which lets the command fall back to the variable.
  An empty collection now ignores the variable.
  Before, it fell back to the variable,
  so a plan could not turn off the variable for one step.
  `sr-convert-markdown` has a new option `--no-css` for this purpose.
  The CSS files given in the header of the Markdown file are still linked.

- **Breaking:** `check_hrefs()` and `sr-check-hrefs` use the defaults
  of the new class [`CheckHrefsConfig`][stepup.report.check_hrefs.CheckHrefsConfig]
  when no configuration file is given, which make no substitutions and accept no remote URLs.
  Before, they read `${STEPUP_REPORT_CHECK_HREFS_CONFIG}` or `check_hrefs.yaml`,
  and failed when that file was missing.
  A plan that relies on this must pass `path_config` to `check_hrefs()`,
  e.g. `check_hrefs("doc.md", path_config="check_hrefs.yaml")`.

- **Breaking:** The API functions check what their commands check when the plan is made,
  instead of defining a step that fails,
  and the commands report an invalid argument as a usage error, without a traceback.
  The API functions raise a `PathError` for an invalid path
  and a `StepUpError` for other invalid arguments, both subclasses of `ValueError`.
  New checks in both:

    - The extension of the inputs:
      `.pdf` for `add_notes_pdf()`, `cat_pdf()`, `nup_pdf()` and `raster_pdf()`,
      `.md`, `.html` or `.pdf` for `check_hrefs()`, `.svg` for `unplot()`,
      and `.tex` or `.bbl` for `path_new` of `diff_latex()`,
      with the same extension for `path_old`.
    - The extension of the auxiliary files: `.json` for `path_info` (`--info`),
      `.css` for `paths_css` (`--css`) and the files in `STEPUP_REPORT_MARKDOWN_CSS`,
      and `.yaml` or `.yml` for `path_config` (`--config`).
    - An output that is also an input of `add_notes_pdf()`, `cat_pdf()` or `diff_latex()`.
      Before, `sr-cat-pdf a.pdf b.pdf a.pdf` silently overwrote `a.pdf`.
    - A `maxrep`, `resolution`, `nrow`, `ncol` or `quality` that is not a strictly positive integer,
      a `quality` above 100, and a `margin` that is not a finite non-negative number,
      also in the matching variables, which `stepup config` checks as well.
      Before, a `maxrep` of zero ran LaTeX zero times,
      and an invalid resolution or quality could silently give a useless output.
    - A page format that PyMuPDF does not know, in `sr-nup-pdf` only.
    - The keys and values of `sysinp` of `compile_typst()` (`--sysinp`)
      that Typst would split or strip, e.g. an empty key or a key with `=`.
      The keys need not be Python identifiers.
      `sysinp` accepts any `Mapping`,
      but no longer other objects, which were converted with `vars()`.

- The API functions and commands of StepUp Report recognize the extension of a file in any case,
  e.g. `Paper.TEX` or `Fig.PNG`.

- An option that has no effect for a step is left out of its command,
  following the guideline of StepUp Core for extensions,
  e.g. `resolution` of `compile_typst()` for an output other than PNG.
  `quality` of `raster_pdf()` is accepted for PNG output, instead of raising an error.
  The value of an ignored option is still checked, e.g. `resolution=0` is always an error.

- The commands of StepUp Report report a failure that the user can fix
  as a message of the form `sr-unplot: error: ...` with exit status 1, without a traceback,
  both in a step and when they are run by hand.
  With `STEPUP_DEBUG=1`, the traceback is shown instead.
  This covers invalid values of variables, missing input files,
  invalid configuration files, invalid hyper references,
  input files that `sr-unplot`, `sr-flatten-latex` or `sr-sanitize-bibtex` cannot process,
  an external program that fails or is not installed,
  and an aux file of LaTeX that still changes after the last run.
  For a failure of LaTeX or BibTeX, the message contains the error from the log file,
  or the output of the program when it wrote no log file.

- The steps of the API functions have commands with the positional arguments first,
  followed by long options in the form `--option=value`, in the order of the API arguments.
  `diff_latex()` defines a step with the new command `sr-diff-latex`,
  instead of a shell command that redirects the output of latexdiff.
  The variables `STEPUP_REPORT_LATEXDIFF` and `STEPUP_REPORT_LATEXDIFF_ARGS`
  are therefore read when the step runs, as for the other commands,
  and the step no longer needs a POSIX shell on Windows.

- `sr-check-hrefs`, `sr-convert-markdown`, `sr-convert-weasyprint` and `sr-flatten-latex`
  pass the inputs they detect through `${STEPUP_PATH_FILTER}`, as the other commands already did.
  By default, a detected file outside `${STEPUP_ROOT}` is therefore no longer an input of the step.
  `sr-check-hrefs` still reports a link to a missing file that the filter excludes.

- The `--help` of the commands describes the options as fully as
  the docstrings of the API functions, including defaults taken from variables.

### Removed

- **Breaking:** The variable `STEPUP_REPORT_CHECK_HREFS_CONFIG`,
  which `CheckHrefsConfig` replaces, as explained above.
- **Breaking:** The short options of the commands, e.g. `-r` for `--resolution`.
- The option `--maxrep` of `sr-compile-tectonic`, which had no effect,
  because Tectonic repeats the compilation itself.
- **Breaking:** The worker functions of `sr-add-notes-pdf`, `sr-cat-pdf`, `sr-nup-pdf`,
  `sr-raster-pdf` and `sr-convert-markdown` are no longer listed in `__all__` of their modules.
  They have the names of the API functions but other signatures,
  so importing one of them in `plan.py` did the work while the plan was made.
  Use the API functions in `stepup.report.api` instead.

### Fixed

- `compile_typst()` and `raster_pdf()` reject page placeholders in the name of a PDF file,
  e.g. `doc-{p}.pdf`, and `compile_typst()` also in the name of an HTML file.
  Before, the step wrote a single file with the braces in its name,
  which StepUp did not track, e.g. `stepup clean` did not remove it.
- `compile_typst()` always passes the output to `sr-compile-typst`.
  Before, it omitted the output when it had the same stem as the source,
  e.g. `compile_typst("paper.typ", "paper.svg")`,
  so that the step wrote `paper.pdf` instead of the output it declared.
- All API functions substitute the environment variables in their path arguments
  before they check them or derive the output from them.
  Before, several functions rejected a path such as `${SRC}` for its extension,
  or a destination such as `${OUT}` with `OUT=out/` for being a directory.
- An unbalanced quote in extra arguments for a program is reported with the name
  of the argument, option or variable it comes from,
  instead of ending in a traceback with `ValueError: No closing quotation`.
- `sr-check-hrefs` accepts a local link to an existing directory.
  Before, it tried to make the directory an input of its step, which StepUp Core rejects.
- A repeated option `--css` of `sr-convert-markdown` or `--sysinp` of `sr-compile-typst`
  adds its values to those of the earlier ones, instead of replacing them.
- The CSS files that `sr-convert-markdown` takes from `STEPUP_REPORT_MARKDOWN_CSS`
  are inputs of its step, as the files given with `--css` already were.
  Before, a missing file of the variable went unnoticed,
  and a file of the variable built by another step could be linked before it existed.
- `sr-convert-markdown` converts an empty Markdown file, instead of failing with an `IndexError`.
- The option `--info` is refused before the work starts when a command is run by hand.
  Before, the command did the work and then failed with a `TypeError`.
- `sr-convert-inkscape`, `sr-convert-weasyprint` and `sr-unplot` close the files they parse,
  so that Python 3.15 no longer reports a `ResourceWarning`.
- The `--help` of `sr-sanitize-bibtex` and the tutorial on sanitizing BibTeX files
  no longer claim that `--aux` drops the unused entries, which are only reported.

## [4.3.0a0][] - 2026-11-25 {: #v4.3.0a0 }

### Added

The following features of StepUp RepRep 4.2 moved to StepUp Report.
Apart from the changes listed below, their behavior is unchanged,
only their names and some arguments differ:

- The PDF tools [`add_notes_pdf()`][stepup.report.api.add_notes_pdf],
  [`cat_pdf()`][stepup.report.api.cat_pdf],
  [`nup_pdf()`][stepup.report.api.nup_pdf]
  and [`raster_pdf()`][stepup.report.api.raster_pdf].
- The compile steps [`compile_latex()`][stepup.report.api.compile_latex],
  [`compile_tectonic()`][stepup.report.api.compile_tectonic]
  and [`compile_typst()`][stepup.report.api.compile_typst],
  and the LaTeX tools [`flatten_latex()`][stepup.report.api.flatten_latex]
  and [`diff_latex()`][stepup.report.api.diff_latex].
- The BibTeX cleanup [`sanitize_bibtex()`][stepup.report.api.sanitize_bibtex].
- The conversions [`convert_inkscape()`][stepup.report.api.convert_inkscape],
  [`convert_markdown()`][stepup.report.api.convert_markdown]
  and [`convert_weasyprint()`][stepup.report.api.convert_weasyprint].
- The hyperlink check [`check_hrefs()`][stepup.report.api.check_hrefs]
  and [`unplot()`][stepup.report.api.unplot].

They are renamed as follows:

- The functions are imported from `stepup.report.api` instead of `stepup.reprep.api`.
- The commands start with `sr-` instead of `srr-`, e.g. `sr-compile-latex`.
- The environment variables start with `STEPUP_REPORT_` instead of `REPREP_`,
  e.g. `STEPUP_REPORT_LATEX` and `STEPUP_REPORT_NUP_NROW`.
- The `%REPREP inp`, `out`, `vol` and `ignore` markers in LaTeX sources keep their names.

The `STEPUP_REPORT_*` variables are registered with StepUp Core,
so `stepup config` lists them and reports values that cannot be parsed.

New features compared to StepUp RepRep 4.2:

- `raster_pdf()` renders the pages of a PDF into PNG files when `dest` ends with `.png`.
  The page placeholders `{p}`, `{0p}` and `{t}` in the name of the output
  have the same meaning as in `compile_typst()`.
  This replaces `convert_mutool_png()` of 4.2.
- `convert_inkscape()` and `convert_weasyprint()` take a keyword argument `step_info`,
  like the compile steps.
  The step info file lists the images and style sheets used by the SVG or HTML file.

### Changed

Compared to StepUp RepRep 4.2:

- The argument `step_info=` of `compile_latex()`, `compile_tectonic()` and `compile_typst()`
  replaces `inventory=`, and the option `--step-info` of their commands replaces `--inventory`.
  The step writes its dependencies to a step info file in the format of StepUp Core,
  instead of an inventory file of its own,
  and only when the step succeeds.
  The step info file lists the files of the inventory of 4.2, divided over inputs and outputs.
  The step info of `compile_latex()` also lists the files that LaTeX reports in the `.fls` file,
  such as local class and style files, but not the `.fls` file itself.
  [Archiving the Files of a Compiled Document](tutorials/archive_sources.md)
  explains how to make an inventory or a ZIP file from it with StepUp Data.
- All functions take the input paths and the output destination `dest` as positional arguments,
  and all other arguments as keyword-only arguments.
  The following arguments changed:
    - `add_notes_pdf(path_pdf, path_notes, dest)`,
      `nup_pdf(path_pdf, dest)` and `raster_pdf(path_pdf, dest)`:
      the input is `path_pdf`, and `dest` may also be a directory.
    - `cat_pdf(paths_pdf, dest)`: the inputs are `paths_pdf`.
    - `check_hrefs(path_src, *, path_config)`:
      `path_config`, `resources` and `duration` are keyword-only.
    - `diff_latex(path_old, path_new, dest)`: `dest` may also be a directory.
    - `flatten_latex(path_tex, dest=None)`: the default output is `{stem}-flat.tex`.
    - `sanitize_bibtex(path_bib, dest=None, *, path_aux, path_config)`:
      `dest` replaces `path_out`, `path_config` replaces `path_cfg`,
      and `overwrite` is removed, because `dest=None` already overwrites the BibTeX file.
- `convert_inkscape(path_svg, dest=None)` replaces `convert_inkscape(path_svg, path_out)`,
  `convert_inkscape_pdf()` and `convert_inkscape_png()`.
  The output is a PDF by default, and a PNG when `dest` ends with `.png`.
- WeasyPrint is no longer installed with StepUp Report.
  Install it yourself to use `convert_weasyprint()`,
  as explained in the [installation instructions](installation.md#weasyprint).

### Removed

Compared to StepUp RepRep 4.2:

- The variables `REPREP_LATEX_INVENTORY`, `REPREP_TECTONIC_INVENTORY`
  and `REPREP_TYPST_INVENTORY` have no successor.
  Pass `step_info=` to each compile step that needs one.
- `convert_inkscape_pdf()` and `convert_inkscape_png()`,
  which `convert_inkscape()` replaces.

### Fixed

Compared to StepUp RepRep 4.2:

- `diff_latex()` reads `STEPUP_REPORT_LATEXDIFF_ARGS` when `latexdiff_args` is not given.
  In 4.2, `REPREP_LATEXDIFF_ARGS` only had an effect with `latexdiff_args=None`.
- The help of `sr-convert-inkscape` names `STEPUP_REPORT_INKSCAPE_PNG_ARGS`
  for PNG output, instead of the variable for PDF output.
- `convert_markdown()` accepts a `pathlib.Path` as `paths_css`, which raised a `TypeError` in 4.2,
  and more than one CSS file, which made `sr-convert-markdown` fail in 4.2.

[Unreleased]: https://github.com/reproducible-reporting/stepup-report
[4.3.0a1]: https://github.com/reproducible-reporting/stepup-report/releases/tag/v4.3.0a1
[4.3.0a0]: https://github.com/reproducible-reporting/stepup-report/releases/tag/v4.3.0a0
