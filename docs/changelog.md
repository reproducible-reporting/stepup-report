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

### Added

- The arguments `tectonic_args`, `typst_args`, `inkscape_args` and `latexdiff_args`
  of `compile_tectonic()`, `compile_typst()`, `convert_inkscape()` and `diff_latex()`
  also accept a string, which is split like a shell command,
  e.g. `typst_args="--pages 2 --no-pdf-tags"`.
  Before, a string was split into single characters.
- `compile_latex()` has an argument `latex_args`
  and `convert_weasyprint()` has an argument `weasyprint_args`,
  for additional arguments of LaTeX and WeasyPrint, as `compile_tectonic()` has `tectonic_args`.
  Their commands have the matching options `--latex-args` and `--weasyprint-args`,
  which fall back to the new variables `STEPUP_REPORT_LATEX_ARGS`
  and `STEPUP_REPORT_WEASYPRINT_ARGS` when omitted.
  The arguments of `compile_latex()` are passed to every run of LaTeX.
- `compile_latex()`, `compile_tectonic()` and `convert_weasyprint()`
  have an optional argument `inp`, as `compile_typst()` already had,
  to declare inputs that are built by other steps before the compilation runs.
  For `convert_weasyprint()`, it also declares the files that WeasyPrint reads
  because of `weasyprint_args`, e.g. a style sheet given with `--stylesheet`.
- `check_hrefs()`, `convert_inkscape()`, `convert_markdown()`, `diff_latex()`
  and `flatten_latex()` also have an optional argument `inp`.
  Every function of StepUp Report that detects inputs when its step runs now has it,
  so that inputs built by other steps can be declared in advance,
  e.g. the images of an SVG file or the files included in a LaTeX source.
  This only improves scheduling,
  because the step waits for such an input when it detects it.
  The argument also declares files that the program reads because of `inkscape_args`
  or `latexdiff_args`, e.g. the included files with `latexdiff --flatten`,
  which are not detected.
- `convert_markdown()`, `flatten_latex()` and `raster_pdf()` have an argument `path_info`,
  as the other functions whose steps amend their dependencies,
  and their commands have the matching option `--info`.
  The step info file lists the local CSS files of the HTML output,
  the files included in the LaTeX source,
  or the PNG files with page placeholders in their names, respectively.
- The maximum number of LaTeX runs of `compile_latex()` and `sr-compile-latex`
  defaults to the new variable `STEPUP_REPORT_LATEX_MAXREP`, or `5` when it is not set,
  as the other numeric options of StepUp Report take their default from a variable.
  The argument `maxrep` of `compile_latex()` defaults to `None`,
  and an explicit value, including `5`, adds `--maxrep` to the command,
  so that it overrides the variable.
  Steps with an explicit `maxrep=5` therefore run again once.

### Changed

- The argument `step_info=` of `compile_latex()`, `compile_tectonic()`, `compile_typst()`,
  `convert_inkscape()` and `convert_weasyprint()` is renamed to `path_info=`,
  following the conventions for the API functions of StepUp extensions,
  which keep `step_info` for the returned `StepInfo` object.
  The option `--step-info` of their commands is renamed to `--info`,
  so the steps that write a step info file run again once.

- The API functions and commands of StepUp Report recognize the extension of a file in any case,
  e.g. `Paper.TEX` or `Fig.PNG`.
  `sr-convert-inkscape` renames the output of Inkscape to the name that the step declares,
  because Inkscape 1.4.4 writes the extension of the output in lower case.

- **Breaking:** The command `sr-bibsane` is renamed to `sr-sanitize-bibtex`,
  after its API function `sanitize_bibtex()`, as for the other commands.
  This changes the command of every `sanitize_bibtex()` step, so these steps run again once.

- **Breaking:** The module `stepup.report.bibsane` is renamed to `stepup.report.sanitize_bibtex`,
  after its command, as for the other commands.
  This affects code that imports the module or runs `python -m stepup.report.bibsane`.
  The class `BibsaneConfig` and the field `bibsane` in a BibTeX entry keep their names.

- **Breaking:** The command line of every command of StepUp Report resembles its API function.
  The positional arguments are named after what they are, e.g. `sr-nup-pdf pdf dest`,
  and the output is given by `dest`, which has the same meaning as in the API function.
  It is optional where the API function has a default,
  and it is a directory when it ends with a slash.
  An explicit output file works as before.
  Apart from the names in `--help`, this changes the following command lines:

    - `sr-sanitize-bibtex bib [dest]` replaces the option `--out`,
      and cleans up the BibTeX file in place when `dest` is omitted.
    - `sr-compile-tectonic tex [dest]` replaces the option `--outdir`.
    - `sr-compile-typst typ [dest]` replaces the option `--out`.
    - `sr-convert-inkscape`, `sr-convert-markdown`, `sr-convert-weasyprint`,
      `sr-flatten-latex` and `sr-unplot` derive the output from their input when `dest` is omitted.
    - The extra arguments for Inkscape, Tectonic and Typst are given
      with the options `--inkscape-args`, `--tectonic-args` and `--typst-args`,
      instead of after `--`.
      Their value is split like a shell command, as are the variables that give their defaults,
      and a value that starts with a dash must be written as `--typst-args=-X`.
      An empty value adds no extra arguments,
      while an omitted option falls back to the variable.
    - The short options are removed, so only the long options remain,
      e.g. `--resolution` instead of `-r` and `--config` instead of `-c`.
    - `sr-compile-tectonic` no longer has the option `--maxrep`, which had no effect,
      because Tectonic repeats the compilation itself.

    The commands of `sanitize_bibtex()` and `compile_tectonic()` with a `dest`,
    and of `compile_tectonic()`, `compile_typst()` and `convert_inkscape()` with extra arguments
    change accordingly, so these steps run again once.
    The command of `compile_typst()` always contains the output, also when it is `{stem}.pdf`,
    as for the other API functions with a `dest`,
    so every `compile_typst()` step runs again once.

- **Breaking:** `sr-compile-latex` runs BibTeX by default, as `compile_latex()` does,
  and the option `--no-run-bibtex` turns this off.
  Before, BibTeX only ran with the option `--run-bibtex`.
  The command of `compile_latex()` contains `--no-run-bibtex` for `run_bibtex=False`
  and no longer contains `--run-bibtex` otherwise,
  so nearly every `compile_latex()` step runs again once.

- **Breaking:** The arguments `tectonic_args`, `typst_args` and `inkscape_args`
  of `compile_tectonic()`, `compile_typst()` and `convert_inkscape()` default to `None`,
  which lets the command fall back to the variable, as `latexdiff_args` of `diff_latex()` does.
  An empty collection now means no extra arguments, also when the variable is set,
  and adds an empty option such as `--typst-args=''` to the command.
  Before, an empty collection fell back to the variable.

- **Breaking:** The argument `paths_css` of `convert_markdown()` defaults to `None`,
  which lets the command fall back to `STEPUP_REPORT_MARKDOWN_CSS`.
  An empty collection now ignores the variable,
  and adds the new option `--no-css` of `sr-convert-markdown` to the command.
  The CSS files given in the header of the Markdown file are still linked.
  Before, an empty collection fell back to the variable,
  so a plan could not turn off the CSS files of the variable for one document.

- **Breaking:** `check_hrefs()` and `sr-check-hrefs` use the defaults
  of the new class [`CheckHrefsConfig`][stepup.report.check_hrefs.CheckHrefsConfig]
  when no configuration file is given,
  as `sanitize_bibtex()` and `sr-sanitize-bibtex` use those of `BibsaneConfig`.
  The defaults make no substitutions and accept no remote URLs.
  Before, the configuration file defaulted to `${STEPUP_REPORT_CHECK_HREFS_CONFIG}`,
  or to `check_hrefs.yaml` when the variable was not set, and the step failed when it was missing.
  The variable is removed.
  A plan that relies on it must pass `path_config` to `check_hrefs()`,
  e.g. `check_hrefs("doc.md", path_config="check_hrefs.yaml")`.

- The steps defined by the API functions of StepUp Report have commands
  with the positional arguments first,
  followed by long options in the form `--option=value`,
  in the order of the arguments of the API function.
  This changes the commands of `check_hrefs()` with `path_config`,
  of `nup_pdf()` and `raster_pdf()` with options, which used short options,
  of `compile_tectonic()` and `compile_typst()` with options, which came before the source file,
  of `compile_latex()` with `maxrep` or `latex`,
  and of `convert_inkscape()` with both `inkscape_args` and `path_info`,
  so these steps run again once.

- The commands of StepUp Report report an invalid argument as a usage error, without a traceback,
  e.g. a path with the wrong extension,
  with the same message as the API functions, which names the argument and the allowed extensions.
  A destination without a trailing slash that is an existing directory is reported as well,
  with a suggestion to add the slash.
  Before, they raised a plain `ValueError` with a traceback,
  except that `sr-bibsane` printed a message and returned exit code 2
  for an `--aux` file without the extension `.aux`.
  `sr-sanitize-bibtex` now checks this before it reads the BibTeX file.
  The functions that these commands call in their modules raise a `PathError` instead,
  e.g. `raster_png()` in `stepup.report.raster_pdf`.

- The commands of StepUp Report report a failure that the user can fix
  as a message of the form `sr-unplot: error: ...` with exit status 1, without a traceback,
  both in a step and when they are run by hand.
  This covers an invalid value of a variable `STEPUP_REPORT_*`,
  invalid hyper references found by `sr-check-hrefs`,
  an SVG file without suitable axes or curves for `sr-unplot`,
  a LaTeX file that `sr-flatten-latex` cannot flatten,
  a BibTeX file that `sr-sanitize-bibtex` cannot parse,
  an invalid configuration file of `sr-check-hrefs` or `sr-sanitize-bibtex`,
  and a PDF with several pages for `sr-raster-pdf` when the output has no `{p}` or `{0p}`.
  The same holds for a failure of LaTeX, BibTeX, Tectonic, Typst, Inkscape, WeasyPrint
  or latexdiff, for one of these programs that is not installed,
  e.g. `sr-convert-weasyprint: error: Cannot start weasyprint: No such file or directory.`,
  and for an aux file that still changes after the last run of LaTeX.
  For a failure of LaTeX or BibTeX,
  `sr-compile-latex` puts the error extracted from the log file in the message,
  without the ANSI color codes it printed before.
  `sr-compile-tectonic` and `sr-compile-typst` report the failure after the output of the program
  and exit with status 1 instead of the exit status of the program.
  For an aux file that still changes,
  the message names the aux file and the ways to raise `maxrep`,
  instead of listing the digests of the aux file.
  With `STEPUP_DEBUG=1`, the traceback is shown instead.
  The message for an invalid value of a variable names the variable,
  and `STEPUP_REPORT_NUP_MARGIN` must be a finite number that is zero or positive.
  Before, these failures ended in a traceback.
  The message of `sr-flatten-latex` gives the reason and the line,
  which it printed before its traceback.
  The message for an invalid configuration file names each value that is wrong.
  An empty configuration file of `sr-check-hrefs` is accepted, as one of `sr-sanitize-bibtex` is.

- The `--help` of the commands uses `PATH` as the placeholder of an option with a path,
  and gives the defaults from the variables of `--resolution` and `--quality` of `sr-raster-pdf`
  and of `--keep-deps` of `sr-compile-tectonic`.

- The `--help` of `sr-compile-latex`, `sr-nup-pdf` and `sr-sanitize-bibtex` says as much as
  the docstrings of their API functions about `--maxrep`, `--nrow`, `--ncol`, `--margin`,
  `--aux` and `--config`, including the default of `--maxrep`.
  The docstring of `sanitize_bibtex()` and the `--help` of `sr-sanitize-bibtex`
  describe `dest` with the same sentences,
  and say that the step fails after the BibTeX file is overwritten,
  so that the changes can be reviewed before the next build.

- The API functions raise a `PathError` for an invalid path argument
  and a `StepUpError` for their other invalid arguments,
  instead of a `ValueError`.
  Both are subclasses of `ValueError`.
  The docstring of every API function has a `Raises` section.

- The API functions check the arguments that their commands check,
  instead of defining a step that fails:
  the extension `.pdf` of the inputs of `add_notes_pdf()`, `cat_pdf()`, `nup_pdf()`
  and `raster_pdf()`,
  the extension `.md`, `.html` or `.pdf` of the source of `check_hrefs()`,
  the extension `.aux` of `path_aux` in `sanitize_bibtex()`,
  and at least one input of `cat_pdf()`.
  `unplot()` checks the extension `.svg` of its input, as `convert_inkscape()` does.

- `compile_latex()`, `compile_typst()`, `nup_pdf()` and `raster_pdf()` and their commands reject
  a `maxrep`, `resolution`, `nrow`, `ncol` or `quality` that is not a strictly positive integer,
  and `nup_pdf()` and `sr-nup-pdf` reject a `margin` that is not a finite non-negative number.
  The API functions also reject a float or a boolean for these integers,
  and a boolean or a string for `margin`, because they would end up in a command that fails.
  This also holds for an option without effect,
  e.g. `compile_typst("doc.typ", resolution=150.0)` for a PDF output now raises an error.
  Before, a `maxrep` of zero or less ran LaTeX zero times.
  The commands also reject such a value, or one that is not an integer,
  in `STEPUP_REPORT_TYPST_RESOLUTION`, `STEPUP_REPORT_NUP_NROW`, `STEPUP_REPORT_NUP_NCOL`,
  `STEPUP_REPORT_RASTER_QUALITY` and `STEPUP_REPORT_RASTER_RESOLUTION`,
  and name the variable in the error message.
  Before, only `resolution` of `raster_pdf()` was checked.
  An invalid number of rows or columns ended in a traceback,
  while an invalid resolution or quality could silently give a useless output.

- `raster_pdf()`, `sr-raster-pdf` and `stepup config` reject a JPEG quality above 100
  in `quality`, `--quality` and `STEPUP_REPORT_RASTER_QUALITY`.
  Before, such a value gave the same output as 100.

- `sr-convert-markdown` and `stepup config` reject a file in `STEPUP_REPORT_MARKDOWN_CSS`
  that does not have the extension `.css`,
  as `convert_markdown()` and `--css` already did for their CSS files.
  `stepup config` skips files with a shell variable,
  whose extension `sr-convert-markdown` checks after the substitution.
  Before, the HTML file silently linked to such a file as a style sheet.

- `cat_pdf()` and `sr-cat-pdf` reject an output file that is also one of the inputs,
  after normalization and ignoring case, as the other commands with a single input already did.
  Before, `sr-cat-pdf a.pdf b.pdf a.pdf` silently overwrote `a.pdf`.

- `diff_latex()` and `add_notes_pdf()` raise a `PathError`
  when the output is `path_old` or `path_notes`, respectively,
  instead of defining a step that StepUp Core refused later with a `CyclicError`.
  `sr-diff-latex` and `sr-add-notes-pdf` refuse such an output as well.
  Before, `sr-diff-latex v1/paper.tex v2/paper.tex v1/` silently overwrote `v1/paper.tex`.
  The check is done by `check_dest_not_input()`, which moved to `stepup.core.path`.

- `sr-nup-pdf` rejects a page format that PyMuPDF does not know,
  given with `--page-format` or in `STEPUP_REPORT_NUP_PAGE_FORMAT`,
  and names the option or the variable in the error message.
  Before, an unknown page format went unnoticed and gave a page with a negative size.
  `nup_pdf()` cannot check `page_format` when the plan is made,
  so its step fails instead.

- An option that has no effect for a step is ignored and left out of its command,
  following the guideline of StepUp Core for extensions.
  `raster_pdf()` and `sr-raster-pdf` accept `quality` for PNG output,
  instead of raising an error.
  `compile_typst()` leaves `resolution` out of the command unless the output is a PNG,
  so the steps of `compile_typst()` with `resolution` and another output format run again once.
  The value of an ignored option is still checked, e.g. `resolution=0` is always an error.

- `compile_typst()` and `sr-compile-typst` reject page placeholders
  in the name of a PDF or HTML file, e.g. `doc-{p}.pdf`,
  for which Typst writes a single file with the braces in its name.
  Placeholders remain allowed in the name of an SVG or PNG file.

- **Breaking:** `compile_typst()` raises a `StepUpError` for a key of `sysinp` that is not a string
  and for a value of `sysinp` that is not a `str`, `int`, `float` or path,
  instead of silently ignoring that item.
  `sysinp` accepts any `Mapping`, not only a `dict`,
  but no longer other objects, which were converted with `vars()`.

- The keys of `sysinp` in `compile_typst()` need not be Python identifiers,
  because a document can read any key with `sys.inputs.at("key")`.
  **Breaking:** `compile_typst()` and `sr-compile-typst --sysinp` reject an empty key,
  a key with `=`, and a key or a value that starts or ends with whitespace,
  because Typst would split or strip them.
  `sr-compile-typst` also rejects an item of `--sysinp` without `=`.

- **Breaking:** `diff_latex()` raises a `PathError`
  when `path_new` does not have the extension `.tex` or `.bbl`,
  or when `path_old` does not have the extension of `path_new`.
  Before, only the extension of the output was checked.

- `diff_latex()` creates a step with the new command `sr-diff-latex old new dest`,
  instead of a shell command that redirects the output of latexdiff.
  `sr-diff-latex` has the options `--latexdiff` and `--latexdiff-args`,
  which default to `${STEPUP_REPORT_LATEXDIFF}` and `${STEPUP_REPORT_LATEXDIFF_ARGS}`.
  These variables are now read when the step runs, as for the other commands of StepUp Report,
  so they are environment dependencies of the diff step instead of the step that makes the plan.
  An unbalanced quote in `${STEPUP_REPORT_LATEXDIFF_ARGS}` makes the diff step fail
  instead of the plan.
  The step runs as a Python entry point, also in the forkserver when it is enabled,
  so it no longer needs a POSIX shell on Windows.
  The command of every `diff_latex()` step changes, so these steps run again once.

- **Breaking:** The modules of the commands `sr-add-notes-pdf`, `sr-cat-pdf`, `sr-nup-pdf`,
  `sr-raster-pdf` and `sr-convert-markdown` only export `main()` in `__all__`,
  as the modules of the other commands already did.
  Their worker functions, e.g. `cat_pdf()` in `stepup.report.cat_pdf`,
  have the names of the API functions but other signatures,
  so importing one of them in `plan.py` did the work while the plan was made,
  instead of defining a step.
  Use the API functions in `stepup.report.api` instead.

- The error messages of StepUp Report about an invalid `dest`
  of `compile_tectonic()` and `sr-compile-tectonic`,
  and about an output of `sr-raster-pdf` without a page placeholder,
  show the path in quotes.

- **Breaking:** The API functions and commands of StepUp Report check the extension
  of their auxiliary files, as they already did for `path_aux` of `sanitize_bibtex()`:
  a step info file in `path_info` (`--info`) must have the extension `.json`,
  a style sheet in `paths_css` of `convert_markdown()` (`--css`) the extension `.css`,
  and a configuration file in `path_config` of `check_hrefs()` and `sanitize_bibtex()`
  (`--config`) the extension `.yaml` or `.yml`.

- `sr-check-hrefs`, `sr-convert-markdown`, `sr-convert-weasyprint` and `sr-flatten-latex`
  pass the inputs they detect through `${STEPUP_PATH_FILTER}`,
  as the other commands of StepUp Report already did.
  By default, a detected file outside `${STEPUP_ROOT}` is therefore no longer an input of the step,
  and the steps depend on `STEPUP_PATH_FILTER`, so they run again once.
  `sr-check-hrefs` still reports a link to a missing file that the filter excludes.

### Fixed

- `raster_pdf()` and `sr-raster-pdf` reject page placeholders in the name of a PDF file,
  e.g. `doc-{p}.pdf`, as `compile_typst()` does.
  Before, the step wrote a single file with the braces in its name,
  which was neither declared nor amended as an output,
  so that StepUp did not track it, e.g. `stepup clean` did not remove it.
  The error message names the extensions that allow placeholders, also for `compile_typst()`.
- `sr-check-hrefs` accepts a local link to an existing directory.
  Before, it tried to make the directory an input of its step, which StepUp Core rejects.
- A repeated option `--css` of `sr-convert-markdown` or `--sysinp` of `sr-compile-typst`
  adds its values to those of the earlier ones.
  Before, it silently replaced them.
  The steps defined by the API functions were not affected,
  because their commands contain each of these options only once.
- The CSS files that `sr-convert-markdown` takes from `STEPUP_REPORT_MARKDOWN_CSS`
  are inputs of its step, as the files given with `--css` already were.
  Before, a missing file of the variable went unnoticed,
  and a file of the variable built by another step could be linked before it existed.
- `compile_typst()` passes the output to `sr-compile-typst` for every output
  other than the default `{stem}.pdf`.
  Before, it omitted the output when it had the same stem as the source,
  e.g. `compile_typst("paper.typ", "paper.svg")`,
  so that the step wrote `paper.pdf` instead of the output it declared.
- All API functions substitute the environment variables in their path arguments
  before they check them or derive the output from them.
  Before, `add_notes_pdf()`, `cat_pdf()`, `diff_latex()`, `flatten_latex()`, `nup_pdf()`,
  `raster_pdf()` and `unplot()` rejected a path such as `${SRC}` for its extension,
  or a destination such as `${OUT}` with `OUT=out/` for being a directory.
  The docstring of every API function now has a `Notes` section about the substitution.
- `sr-compile-tectonic` reports a `dest` without a trailing slash, e.g. `out`,
  with the same message as `compile_tectonic()`.
  Before, it first required the extension `.pdf`, which it then rejected for the missing slash.
- `sr-cat-pdf` reports an argument without the extension `.pdf` with a `PathError`,
  instead of failing with a `TypeError`.
- An unbalanced quote in extra arguments for an executable is reported with the name
  of the option or the variable it comes from,
  instead of ending in a traceback with `ValueError: No closing quotation`.
  This applies to `--tectonic-args`, `--typst-args` and `--inkscape-args`,
  which are rejected as a usage error of their commands,
  and to `STEPUP_REPORT_TECTONIC_ARGS`, `STEPUP_REPORT_TYPST_ARGS`,
  `STEPUP_REPORT_INKSCAPE_PDF_ARGS`, `STEPUP_REPORT_INKSCAPE_PNG_ARGS`
  and `STEPUP_REPORT_LATEXDIFF_ARGS`, which raise a `ConfigError`.
- `sr-convert-inkscape`, `sr-convert-weasyprint` and `sr-unplot` close the files they parse,
  so that Python 3.15 no longer reports a `ResourceWarning` about an unclosed iterator.
- The option `--info` of `sr-compile-latex`, `sr-compile-tectonic`, `sr-compile-typst`,
  `sr-convert-inkscape` and `sr-convert-weasyprint` is refused before the work starts
  when the script is run by hand,
  with the message `` `--info` can only be used in a step of StepUp. ``
  Before, the script did the work and then failed with a `TypeError`.
  The step info files are written by `write_step_info()` of StepUp Core,
  which StepUp Notebook uses as well.
- The `--help` of `sr-sanitize-bibtex` and the tutorial on sanitizing BibTeX files
  no longer claim that `--aux` drops the unused entries.
  They are only reported, as the docstring of `sanitize_bibtex()` says.
- The commands of StepUp Report check that their input files exist before the work starts,
  with `check_input_file()` of StepUp Core,
  and report a missing one as a message of the form
  ``sr-compile-latex: error: `tex` must be an existing file, got paper.tex.``
  This only matters when a command is run by hand,
  because StepUp only runs a step when its inputs exist.
  Before, most commands ended in a `FileNotFoundError` with a traceback,
  `sr-compile-latex` reported that the log file of LaTeX was missing,
  and `sr-diff-latex` ended in a `CalledProcessError` of latexdiff.
  The checked files are the positional inputs of each command,
  `--aux` and `--config` of `sr-sanitize-bibtex`, `--config` of `sr-check-hrefs`
  and `--css` of `sr-convert-markdown`.
  A URL given with `--css` is therefore reported as a missing file,
  instead of being left out of the HTML file without notice.
- `sr-convert-markdown` converts an empty Markdown file,
  instead of failing with an `IndexError`.
- When LaTeX or BibTeX fails without writing its log file,
  e.g. because of an option that it does not accept,
  `sr-compile-latex` shows the output of the program
  and reports which program failed with which exit status,
  instead of a `FileNotFoundError` about the missing log file.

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
[4.3.0a0]: https://github.com/reproducible-reporting/stepup-report/releases/tag/v4.3.0a0
