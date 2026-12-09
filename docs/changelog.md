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

## [4.3.0][] - 2026-12-XX {: #v4.3.0 }

StepUp Report officially replaces the scientific writing features of
[StepUp RepRep 4.2](https://reproducible-reporting.github.io/stepup-reprep/).
This release requires StepUp Core 4.3.
All changes below are relative to the corresponding features of StepUp RepRep 4.2.
The most important ones are:

- The package, commands and environment variables have new names.
- The compile steps write a step info file in the format of StepUp Core
  instead of an inventory file.
- The commands take the same arguments as their API functions.
- Invalid arguments are rejected when the plan is made,
  and the commands report failures without a traceback.
- Most tools received many small bug fixes and improvements.

The following features moved from StepUp RepRep 4.2 to StepUp Report:

- The PDF tools `add_notes_pdf()`, `cat_pdf()`, `nup_pdf()` and `raster_pdf()`.
- The compile steps `compile_latex()`, `compile_tectonic()` and `compile_typst()`,
  and the LaTeX tools `flatten_latex()` and `diff_latex()`.
- The BibTeX cleanup `sanitize_bibtex()`.
- The conversions `convert_inkscape()`, `convert_markdown()` and `convert_weasyprint()`.
- The hyperlink check `check_hrefs()` and `unplot()`.

### Added

- `raster_pdf()` renders the pages of a PDF into PNG files when `dest` ends with `.png`.
  The page placeholders `{p}`, `{0p}` and `{t}` in the name of the PNG files
  have the same meaning as in `compile_typst()`.
  This replaces `convert_mutool_png()`.
- `convert_inkscape()`, `convert_markdown()`, `convert_weasyprint()`, `flatten_latex()`
  and `raster_pdf()` have an argument `path_info`, and their commands the option `--info`,
  as the compile steps.
  The step info file lists the images, style sheets and other files used by the SVG or HTML file,
  the files included in the LaTeX source, or the PNG files with page placeholders in their names.
- `compile_latex()` has an argument `latex_args`
  and `convert_weasyprint()` has an argument `weasyprint_args`,
  for extra arguments of LaTeX and WeasyPrint.
  They fall back to the new variables `STEPUP_REPORT_LATEX_ARGS`
  and `STEPUP_REPORT_WEASYPRINT_ARGS`.
  The arguments of `compile_latex()` are passed to every run of LaTeX.
  They cannot contain the options `-interaction`, `-no-file-line-error`
  and `-no-c-style-errors` of MiKTeX,
  because `sr-compile-latex` sets the interaction mode and the file:line:error style itself,
  nor the options that change the name, the location or the format of the outputs:
  `-jobname`, `-output-directory`, `-output-format`, `-draftmode`,
  `-no-pdf` of XeTeX, and `-aux-directory` and `-job-name` of MiKTeX.
- The arguments for extra arguments of a program, e.g. `typst_args`, also accept a string,
  which is split like a shell command, e.g. `typst_args="--pages 2 --no-pdf-tags"`.
- Every API function that detects inputs when its step runs has an optional argument `inp`,
  as `compile_typst()` already had.
  It declares inputs built by other steps in advance, which improves scheduling,
  and files that the program reads because of its extra arguments, which are not detected,
  e.g. a style sheet given to WeasyPrint with `--stylesheet`.
- `compile_latex()`, `compile_tectonic()`, `compile_typst()`, `convert_inkscape()`
  and `convert_weasyprint()` depend on the environment variables of their program
  that can change its output, e.g. those that select fonts or set dates,
  so the step is executed again when one of them changes.
  They are listed in the module `stepup.report.tool_env`.
- The new variable `STEPUP_REPORT_LATEX_MAXREP` sets the maximum number of LaTeX runs
  of `compile_latex()`, which remains `5` when it is not set.
  An explicit `maxrep` overrides the variable.
- The `STEPUP_REPORT_*` variables are registered with StepUp Core,
  so `stepup config` lists them and reports invalid values.
- The extension of a file is recognized in any case, e.g. `Paper.TEX` or `Fig.PNG`.
- `compile_latex()` detects the files included with `\subfile` and `\subfileinclude`
  of the `subfiles` package, and the files they refer to,
  relative to the directory of the subfile and without its preamble,
  also through `\subfix`.
  A subfile compiled on its own depends on its main file
  and on the files referenced in the preamble of the main file.
- `flatten_latex()` substitutes the files included with `\subfile` and `\subfileinclude`:
  the body of the subfile is placed between `\begingroup` and `\endgroup`, as in LaTeX,
  with paths relative to the directory of the subfile, and `\subfix` is resolved.
  It fails on what a flattened file cannot reproduce,
  e.g. a subfile without `\begin{document}` on a line of its own,
  the option `v1` of the `subfiles` package, or a subfile flattened on its own.
- `sanitize_bibtex()` has a setting `check_names`,
  which reports names in `author`, `editor` and the name list fields of biblatex,
  e.g. `translator`, that have more than two commas outside braces,
  or that end with a comma outside braces, e.g. `Smith, John,`, on which BibTeX fails.
  A comma that is part of a name must be written in braces, e.g. `{Barnes, Noble and Co.}`.
  The check is also performed when `sort` is enabled.
- `sanitize_bibtex()` has a setting `normalize_names`,
  which writes every name in the fields of `check_names` as `von Last, Jr, First`,
  e.g. `Johannes Diderik van der Waals` becomes `van der Waals, Johannes Diderik`.
  The normalized names are split into the same parts as the original ones by biber and Typst,
  and by BibTeX when every word starts with an ASCII letter.
  The setting implies `check_names`,
  and also reports names without a last name, e.g. `, John`.
  The names are checked and normalized before duplicate entries are merged.
- `sanitize_bibtex()` reads files written by JabRef and similar tools:
  it accepts `@comment` blocks in any case, e.g. `@Comment{jabref-meta: databaseType:bibtex;}`,
  and comment lines starting with `%` between the fields of an entry, which biber also accepts.
  Both are dropped from the cleaned file, like the comments outside entries.
  A concatenation of literal values with `#`, e.g. `title = "First" # { and second}`,
  is written as one braced value.
  A concatenation with a macro, e.g. `month = jan # "~1"`, is rejected,
  because the macro cannot be expanded.
- `sanitize_bibtex()` has a setting `ignored_citations`, which lists the citation keys
  that templates write to the aux file for the control entries of their generated database.
  These keys are not checked with `path_aux`.
  The default contains the keys of REVTeX 4.1 and 4.2 and of achemso,
  and a value in the configuration file replaces it.
- `compile_latex()` detects the files of `\lstinputlisting`, `\inputminted`,
  `\VerbatimInput`, `\BVerbatimInput` and `\LVerbatimInput`, also with a star,
  and of `\includegraphics` with a star, an overlay of beamer or two optional arguments.
  `flatten_latex()` rewrites the paths in these commands.
  The documentation of `compile_latex()` explains that `\input file` without braces
  and biblatex are not supported.

### Changed

- **Breaking:** The features are renamed as follows:

    - The functions are imported from `stepup.report.api` instead of `stepup.reprep.api`.
    - The commands start with `sr-` instead of `srr-`, e.g. `sr-compile-latex`.
      `srr-bibsane` is renamed to `sr-sanitize-bibtex`, after the API function,
      and its module to `stepup.report.sanitize_bibtex`.
      The class `BibsaneConfig` and the field `bibsane` in a BibTeX entry keep their names.
    - The environment variables start with `STEPUP_REPORT_` instead of `REPREP_`,
      e.g. `STEPUP_REPORT_LATEX` and `STEPUP_REPORT_NUP_NROW`.
    - The `%REPREP inp`, `out`, `vol` and `ignore` markers in LaTeX sources keep their names.

- **Breaking:** The argument `path_info` of `compile_latex()`, `compile_tectonic()`
  and `compile_typst()` replaces `inventory`,
  and the option `--info` of their commands replaces `--inventory`.
  The step writes its dependencies to a step info file in the format of StepUp Core,
  instead of an inventory file of its own, and only when the step succeeds.
  The step info file lists the files of the former inventory, divided over inputs and outputs.
  The step info of `compile_latex()` also lists the files that LaTeX reports in the `.fls` file,
  such as local class and style files, but not the `.fls` file itself.
  The tutorial "Archiving the Files of a Compiled Document"
  explains how to make an inventory or a ZIP file from it with StepUp Data.

- **Breaking:** All functions take the input paths and the output destination `dest`
  as positional arguments, and all other arguments as keyword-only arguments.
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

- **Breaking:** `convert_inkscape(path_svg, dest=None)` replaces
  `convert_inkscape(path_svg, path_out)`, `convert_inkscape_pdf()` and `convert_inkscape_png()`.
  The output is a PDF by default, and a PNG when `dest` ends with `.png`.

- **Breaking:** The command line of every command resembles its API function.
  The positional arguments are named after what they are, e.g. `sr-nup-pdf pdf dest`.
  The output `dest` has the same meaning as in the API function:
  it is optional where the API function has a default,
  and it is a directory when it ends with a slash.
  This changes the following command lines:

    - `sr-sanitize-bibtex bib [dest]` replaces the option `--out`,
      and cleans up the BibTeX file in place when `dest` is omitted.
    - `sr-compile-tectonic tex [dest]` replaces `--outdir`,
      and `sr-compile-typst typ [dest]` replaces `--out`.
    - `sr-convert-inkscape`, `sr-convert-markdown`, `sr-convert-weasyprint`,
      `sr-flatten-latex` and `sr-unplot` derive the output from their input when `dest` is omitted.
    - The extra arguments for Inkscape, Tectonic and Typst are given
      with the options `--inkscape-args`, `--tectonic-args` and `--typst-args`,
      instead of after `--`.
      A value that starts with a dash must be written as `--typst-args=-X`.
      An empty value adds no extra arguments,
      while an omitted option falls back to the variable.
    - `sr-compile-latex` runs BibTeX by default, as `compile_latex()` does,
      and the option `--no-run-bibtex` replaces `--run-bibtex`.

- **Breaking:** The arguments `tectonic_args`, `typst_args` and `inkscape_args`
  of `compile_tectonic()`, `compile_typst()` and `convert_inkscape()`,
  and `paths_css` of `convert_markdown()`, default to `None`,
  which lets the command fall back to the variable.
  An empty list or tuple ignores the variable,
  so a plan can turn off the variable for one step.
  `sr-convert-markdown` has a new option `--no-css` for this purpose.
  The CSS files given in the header of the Markdown file are still linked.

- **Breaking:** `check_hrefs()` and `sr-check-hrefs` use the defaults
  of the new class [`CheckHrefsConfig`][stepup.report.check_hrefs.CheckHrefsConfig]
  when no configuration file is given, which make no substitutions and accept no remote URLs.
  They no longer read `check_hrefs.yaml` by default.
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
      For example, `sr-cat-pdf a.pdf b.pdf a.pdf` no longer silently overwrites `a.pdf`.
    - A `maxrep`, `resolution`, `nrow`, `ncol` or `quality` that is not a strictly positive integer,
      a `maxrep` below 2, a `quality` above 100,
      and a `margin` that is not a finite non-negative number,
      also in the matching variables.
    - A page format that PyMuPDF does not know, in `sr-nup-pdf` only.
    - A `margin` that leaves no room for the pages, given the page format, `nrow` and `ncol`,
      in `sr-nup-pdf` only.
    - The keys and values of `sysinp` of `compile_typst()` (`--sysinp`)
      that Typst would split or strip, e.g. an empty key or a key with `=`,
      and keys starting with `-`, which `sr-compile-typst` would read as an option.
      The keys need not be Python identifiers.
      `sysinp` accepts any `Mapping`,
      but no longer other objects, which were converted with `vars()`.
      A value of type `bool` is rejected as well.
    - The extra arguments of a program, e.g. `typst_args`,
      are a string or a sequence of strings, in the API functions only.
      A set is rejected, because its order is not reproducible,
      and so is an item that is not a string, e.g. a `pathlib.Path`.
    - A set for `paths_pdf` of `cat_pdf()` and `paths_css` of `convert_markdown()`,
      whose order matters, and a `page_format` of `nup_pdf()` that is not a string,
      in the API functions only.
    - A page placeholder in the directory of the output of `compile_typst()` and `raster_pdf()`,
      e.g. `out{p}/page.png`.

- **Breaking:** `sanitize_bibtex()` rejects BibTeX macros in field values,
  e.g. `journal = jcp`, except for the month abbreviations `jan` to `dec`,
  because it cannot expand them.
  Their values must be written in braces instead, e.g. `journal = {J. Chem. Phys.}`.
  In 4.2, a macro was silently written in braces, e.g. `journal = {jcp}`,
  which BibTeX prints literally.

- **Breaking:** `sanitize_bibtex()` rejects a field that appears twice in one entry,
  also when both values are the same or the names differ only in case, e.g. `doi` and `DOI`,
  because a repeated field is usually a mistake, and only the user can tell which value is right.
  In 4.2, the last value silently replaced the first,
  while BibTeX uses the first and ignores the others.

- **Breaking:** `sanitize_bibtex()` rejects a field named `__key__` or `__etype__`, in any case,
  because these names look like the internal keys of the entry type and key,
  so such a field is most likely a mistake.
  Other names starting with two underscores, e.g. `__markedentry` of JabRef, are still accepted.
  In 4.2, such a field was kept and written to the output,
  unless `citation_policies` discarded it.

- **Breaking:** `sanitize_bibtex()` rejects a `crossref` field, also an empty one,
  because the other steps assume that every entry is complete on its own.
  Copy the fields an entry inherits into it, and remove its `crossref` field.
  In 4.2, sorting could move the referenced entry before the entry that refers to it,
  so BibTeX ignored the cross reference and printed the entry without the inherited fields.
  `citation_policies` could also discard the `crossref` field with the same effect.

- **Breaking:** `sanitize_bibtex()` reads field values with the rules of BibTeX:
  it counts every brace, also the escaped `\{` and `\}`,
  and a double quote outside braces ends a quoted value, also the escaped `\"`.
  A value with unbalanced braces, e.g. `title = {a \{ b}`, is rejected,
  and so is `title = "a \" b"`, which can be written as `title = "a {\"} b"`.
  It also rejects a `%` followed by an `@` on the same line, e.g. a commented-out entry,
  and an `@comment` block that contains an `@`,
  because BibTeX reads an entry from that `@`, while biber ignores it.
  The `@string` and `@preamble` entries remain unsupported,
  but are now reported with a message that says so.
  A syntax error is reported with its line, column and context.
  In 4.2, escaped braces and double quotes were read as text,
  so the cleaned file was misread by BibTeX,
  and a line starting with `%` was ignored, also when it contained an `@`.

- **Breaking:** `sanitize_bibtex()` rejects unknown keys in its configuration file,
  as `check_hrefs()` does.
  This includes the key `root`, which had no effect.
  It also rejects two entry types, or two fields of one entry type, in `citation_policies`
  that only differ in case, e.g. `Article` and `article`.
  The configuration files of `sanitize_bibtex()` and `check_hrefs()`
  also reject keys that appear twice and values of the wrong type,
  e.g. `misc` instead of `[misc]`, or `"false"` instead of `false`.
  In 4.2, unknown keys were silently ignored, and so were entry types and fields not in lowercase.
  A repeated key replaced the earlier one,
  and values were converted, e.g. `misc` into `[m, i, s, c]` and `"false"` into `true`.

- **Breaking:** `sanitize_bibtex()` with `sort` orders the entries by year,
  then by the last name of the first author (or editor), then by title,
  as the documentation of StepUp RepRep 4.2 described.
  Names and titles are compared without braces, LaTeX commands, accents and case.
  A sorted BibTeX file is therefore rewritten once,
  and the step fails once to report the change.
  In 4.2, the entries were sorted by the year, the key and the title glued into one string,
  so the title was compared with the end of the key,
  and e.g. `smith2020a` could end up before `smith2020`.
  Sorting implies the new setting `check_names`.

- **Breaking:** `sanitize_bibtex()` rejects keys and values in `custom_abbreviations`
  that contain LaTeX commands other than `\&`, e.g. `Zeitschrift f{\"u}r Physik`,
  because journal names with such commands are no longer abbreviated.
  Braces are removed from the keys and values, and `&` and `\&` are equivalent in both.
  In 4.2, a key only matched when written with `&`, not with the `\&` of the BibTeX file,
  and a `&` in a value was written to the BibTeX file without escaping it.

- **Breaking:** `sanitize_bibtex()` with `abbreviate_journals` rejects a journal name
  that looks like an abbreviation without periods, e.g. `J Chem Phys`,
  because pyiso4 would abbreviate it again and drop words.
  Write it with periods, e.g. `J. Chem. Phys.`,
  or add it to `custom_abbreviations` mapped to itself.
  In 4.2, such names were passed to pyiso4,
  which kept some unchanged, dropped words from others, e.g. `Angew Chem Int Ed`
  became `Angew Chem Int`, and failed with a traceback on names such as `J Chem Theory Comput`.

- **Breaking:** A program that contains a `/` and is not an absolute path, e.g. `bin/mylatex`,
  is an input of the step, like the local executable at the start of a command passed to `run()`.
  This holds for the programs of `compile_latex()`, `compile_tectonic()`, `compile_typst()`,
  `convert_inkscape()` and `diff_latex()`,
  also when they come from an environment variable, e.g. `STEPUP_REPORT_LATEX`.
  Such a program must be declared with `static()` or built by another step,
  and the step runs again when the program changes.
  In 4.2, the program was not an input of the step.
  Environment variables in the program are substituted when the step runs,
  relative to `workdir`, also in the value of a variable such as `STEPUP_REPORT_LATEX`,
  and the step depends on them.
  The program is embedded in the command as written, without normalizing it,
  so e.g. `bin/../mylatex` remains a local executable, and an empty program is rejected.
  In 4.2, environment variables in the program were substituted in `plan.py`,
  relative to its directory, and not at all in the value of such a variable.
  The program was also normalized, e.g. `bin/../mylatex` became `mylatex`, looked up in `PATH`,
  and an empty program became `.`.

- **Breaking:** `sr-compile-tectonic` runs Tectonic in the working directory of the step,
  instead of in the directory of the LaTeX source.
  Tectonic still looks for included files in the directory of the main file.
  Relative paths in `tectonic_args` of `compile_tectonic()`
  and in `STEPUP_REPORT_TECTONIC_ARGS`, e.g. `--bundle bundle.tar`,
  are therefore relative to the working directory of the step, like the other path arguments.
  The same holds for a relative path to the program in `tectonic`
  or in `STEPUP_REPORT_TECTONIC`.
  In 4.2, these paths were relative to the directory of the LaTeX source,
  and a relative path to the program gave an error when that directory differed.

- The commands report a failure that the user can fix
  as a message of the form `sr-unplot: error: ...` with exit status 1, without a traceback,
  both in a step and when they are run by hand.
  With `STEPUP_DEBUG=1`, the traceback is shown instead.
  This covers invalid values of variables, missing input files,
  invalid configuration files, invalid hyper references, a text file that is not UTF-8,
  a PDF file that cannot be read, is protected with a password or has no pages,
  input files that `sr-convert-inkscape`, `sr-unplot`, `sr-flatten-latex` or `sr-sanitize-bibtex`
  cannot process, e.g. a malformed SVG file,
  an external program that fails or is not installed,
  and an aux file of LaTeX that still changes after the last run.
  For a failure of LaTeX or BibTeX, the message contains the error from the log file,
  headed by its source file and line when the log file gives them,
  or the output of the program when it wrote no log file.

- StepUp Report reads and writes text files only as UTF-8,
  as explained in the documentation page "Text Encoding".
  A text file written by the user that is not valid UTF-8,
  i.e. a LaTeX source, including the sources of `diff_latex()`,
  a BibTeX database, a configuration file, a Markdown or an HTML file,
  is reported with the line, the column and the bytes of the first character
  that cannot be decoded.
  Files generated by other programs are read leniently:
  `sanitize_bibtex()` ignores invalid bytes in the aux file outside the citations,
  and the compile steps keep file names that are not valid UTF-8
  in the fls file of LaTeX and the dependency files of Tectonic and Typst.
  In 4.2, all of these failed with a `UnicodeDecodeError`,
  e.g. a LaTeX source with `\usepackage[latin1]{inputenc}`, which pdfLaTeX compiles.

- `sr-compile-latex` runs LaTeX with the option `-file-line-error`
  and with the variable `max_print_line` set to its largest value,
  so that LaTeX writes the source file and the line of an error in the log file
  and no longer wraps the lines of the log file.
  The options `-interaction=errorstopmode` and `-file-line-error`
  come after the extra arguments of LaTeX.

- The steps have commands with the positional arguments first,
  followed by long options in the form `--option=value`, in the order of the API arguments.
  The exceptions are options that take several values, which are separated by spaces,
  e.g. `--sysinp key=value ...` of `sr-compile-typst`
  and `--css a.css b.css` of `sr-convert-markdown`.
  An option that has no effect for a step is left out of its command,
  following the guideline of StepUp Core for extensions,
  e.g. `resolution` of `compile_typst()` for an output other than PNG.
  The value of an ignored option is still checked, e.g. `resolution=0` is always an error.

- `diff_latex()` defines a step with the new command `sr-diff-latex`,
  instead of a shell command that redirects the output of latexdiff.
  The variables `STEPUP_REPORT_LATEXDIFF` and `STEPUP_REPORT_LATEXDIFF_ARGS`
  are therefore read when the step runs, as for the other commands,
  and the step no longer needs a POSIX shell on Windows.
  `sr-diff-latex` always passes `--encoding=utf8` to latexdiff,
  which otherwise follows `\usepackage[..]{inputenc}` in the preamble.

- All commands pass the inputs they detect through `${STEPUP_PATH_FILTER}`.
  By default, a file outside `${STEPUP_ROOT}` detected by `sr-check-hrefs`,
  `sr-convert-markdown`, `sr-convert-weasyprint` or `sr-flatten-latex`
  is therefore no longer an input of the step.
  `sr-check-hrefs` still reports a link to a missing file that the filter excludes.

- The `--help` of the commands describes the options as fully as
  the docstrings of the API functions, including defaults taken from variables.

- `sanitize_bibtex()` with `normalize_braces` no longer changes the `journal` field,
  because bibliography styles do not change the case of journal names.
  In 4.2, e.g. `AIChE J.` became `{AIChE} J.`

- **Breaking:** WeasyPrint is no longer installed with StepUp Report by default,
  but with the extra `stepup-report[weasyprint]`.
  `sr-convert-weasyprint` runs WeasyPrint through its Python interface,
  so WeasyPrint must be installed in the same Python environment as StepUp Report,
  as explained in the installation instructions.
  A `weasyprint` command in another environment is not used.

- **Breaking:** `add_notes_pdf()`, `cat_pdf()`, `check_hrefs()`, `nup_pdf()` and `raster_pdf()`
  reject a PDF file that MuPDF has to repair, e.g. one with a wrong cross-reference table.
  The message suggests to repair it with `mutool clean` or `qpdf`.
  In 4.2, such a file was processed as MuPDF repaired it,
  which silently dropped content from a truncated file.

### Removed

- **Breaking:** The variables `REPREP_LATEX_INVENTORY`, `REPREP_TECTONIC_INVENTORY`
  and `REPREP_TYPST_INVENTORY` have no successor.
  Pass `path_info` to each compile step that needs one.
- **Breaking:** The variable `REPREP_CHECK_HREFS_CONFIG` has no successor,
  because `CheckHrefsConfig` provides the defaults, as explained above.
- **Breaking:** `convert_inkscape_pdf()`, `convert_inkscape_png()` and `convert_mutool_png()`,
  which `convert_inkscape()` and `raster_pdf()` replace.
- **Breaking:** The short options of the commands, e.g. `-r` for `--resolution`.
- **Breaking:** The argument `weasyprint` of `convert_weasyprint()`,
  the option `--weasyprint` of `sr-convert-weasyprint`,
  and the variable `REPREP_WEASYPRINT`, which has no successor.
  The WeasyPrint executable can no longer be chosen,
  because `sr-convert-weasyprint` runs WeasyPrint through its Python interface.
- **Breaking:** The worker functions of `sr-add-notes-pdf`, `sr-cat-pdf`, `sr-nup-pdf`,
  `sr-raster-pdf` and `sr-convert-markdown` are no longer listed in `__all__` of their modules.
  They have the names of the API functions but other signatures,
  so importing one of them in `plan.py` did the work while the plan was made.
  Use the API functions in `stepup.report.api` instead.
- **Breaking:** The argument `workdir` of `compile_latex()`,
  because LaTeX and BibTeX always run in the directory of the main LaTeX source.
  It only set the directory to which the other path arguments are relative.
  Include that directory in the path arguments instead.
- The option `--maxrep` of `sr-compile-tectonic`, which had no effect,
  because Tectonic repeats the compilation itself.

### Fixed

- `sanitize_bibtex()` accepts text between entries, which BibTeX ignores,
  a final comment line without a newline, entries without fields, e.g. `@misc{key}`,
  and a double quote inside braces in a quoted value, e.g. `title = "A {"}word{"}"`.
  In 4.2, these gave a parse error.
- `sanitize_bibtex()` normalizes the DOIs before it looks for duplicates,
  so DOIs that differ only in case or prefix are detected as duplicates when `normalize_doi` is set.
  The normalization also removes whitespace and the prefix `https://www.doi.org/`,
  such as in `doi: 10.1/x`,
  and it decodes percent escapes in a DOI with a prefix, such as `https://doi.org/10.1002%2Fabc`.
  In 4.2, duplicates were compared before the normalization, and such DOIs were rejected as invalid.
- `sanitize_bibtex()` treats an empty `doi` as missing.
  In 4.2, entries with an empty `doi` were reported or merged as duplicates.
- `sanitize_bibtex()` with `fix_page_double_hyphen` only treats hyphens, dashes and minus signs
  as page range separators, so `pages = {S1=S3}` and `pages = {pp.~12--15}` are kept as they are.
  The em dash and the minus sign, e.g. in `123—456`, now become `--`.
  In 4.2, `=` and `~` were also treated as hyphens,
  while the em dash and the minus sign were left unchanged.
- `sanitize_bibtex()` with `fix_page_double_hyphen` only writes a range with `--`
  when the `pages` field holds two page numbers with the same letter prefix,
  and the first is not larger than the second, e.g. `S1-S12` or `12-12`.
  Hyphens inside other values, such as `034101-1`, `S-12` and `123-`, are kept,
  every en dash becomes `--`,
  and a value with more than two page numbers, such as `034101-1--034101-8`,
  is no longer reported as an error.
  In 4.2, every hyphen in the field became `--` and a trailing hyphen was dropped.
- `sanitize_bibtex()` compares the entry types and field names in its configuration
  and the value of the `bibsane` field in an entry without regard to case,
  e.g. `drop_entry_types: [Misc]` drops `@misc` entries.
  In 4.2, only lowercase entry types and field names in the configuration matched.
- `sanitize_bibtex()` with `duplicate_key: merge` or `ignore` accepts entries with the same key.
  In 4.2, they were reported as keys that only differ by case, and the cleanup failed.
- `sanitize_bibtex()` with `abbreviate_journals` removes the braces from a journal name
  before abbreviating it, and writes a `&` in the abbreviation as `\&`.
  A journal name with other LaTeX commands, e.g. `Zeitschrift f{\"u}r Physikalische Chemie`,
  is kept unchanged with a warning,
  because pyiso4 cannot abbreviate it, unlike the Unicode spelling.
  A journal name that pyiso4 cannot abbreviate is kept with a warning,
  and a custom abbreviation is not abbreviated again.
  A warning is printed when pyiso4 drops a single capital letter or `Ed`,
  e.g. the section letter in `Physica A`.
  In 4.2, e.g. `{Journal of Chemical Physics}` became `{Journal Chem. Physics}`,
  `Zeitschrift f{\"u}r Physikalische Chemie` became `Z. f{\"u}r Phys. Chem.`
  and `AT\&T Technical Journal` became `AT&T Tech. J.`, which breaks LaTeX.
  Names such as `J Chem Theory Comput` ended in a traceback,
  and `Angew Chem Int Ed` became `Angew Chem Int`.
- The tutorial on sanitizing BibTeX files uses the key `duplicate_key` instead of `duplicate_id`,
  and no longer shows the nonexistent key `preambles_allowed`.
  In 4.2, the example configuration had no effect for these keys.
- `compile_latex()` detects the files included with `\include` and the files they refer to.
  In 4.2, they were not inputs of the step, although the documentation said so,
  and LaTeX silently left out a chapter that was not built yet.
- `compile_latex()` runs LaTeX again until the aux files of the files included with `\include`
  no longer change, and the error after `maxrep` runs names the aux files that still change.
  In 4.2, only the main aux file was compared,
  so a cross-reference to a label in an included file could remain wrong without an error.
- `sanitize_bibtex()` with `path_aux` also reads the aux files that the main aux file loads,
  e.g. those of the files included with `\include`, and makes them inputs of the step.
  For this, `compile_latex()` declares all aux files written by LaTeX as regular outputs,
  because StepUp does not accept a volatile output as an input.
  In 4.2, the citations in these files were ignored,
  so cited entries were reported as unused and missing citations went unnoticed.
- `compile_latex()` accepts `\includeonly`, also after a build without it.
  The aux files of the excluded sources, which LaTeX reads but does not write,
  are kept from the earlier build as outputs of the step.
  In 4.2, the step waited for these aux files as inputs that no step builds.
- `compile_latex()` makes a local BibTeX style file an input of the step,
  e.g. `mystyle.bst` of `\bibliographystyle{mystyle}`,
  and declares the `.blg` file of BibTeX and the `.synctex.gz` file of `-synctex=1`
  as volatile outputs.
  In 4.2, a change of the style did not rerun the step,
  and these two outputs were not declared.
- `flatten_latex()` substitutes the files included with `\include`,
  between two `\clearpage` commands as LaTeX does, and makes them inputs of the step.
  It fails on `\includeonly` and on a nested `\include`, which a flattened file cannot reproduce.
  In 4.2, `\include` was copied unchanged, so the flattened file was silently incomplete.
- `compile_latex()` and `flatten_latex()` support all commands of the `import` package:
  `\subimport`, `\inputfrom`, `\subinputfrom`, `\includefrom` and `\subincludefrom`,
  also with a star, e.g. `\import*`.
  `flatten_latex()` places the file of `\includefrom` and `\subincludefrom`
  between two `\clearpage` commands, as with `\include`.
  The files of `\bibliography` in an imported file remain relative to the main file,
  as BibTeX reads them,
  unless the `subfiles` package is loaded, which makes them relative to the imported file.
  In 4.2, only `\import` without a star was supported:
  the other commands were not scanned for dependencies,
  and they were copied unchanged into a flattened file, where their paths could be invalid.
  The files of `\bibliography` in a file read with `\import` were looked up
  in the import directory, so the step could wait for a file that does not exist.
- `flatten_latex()` and `convert_markdown()` ignore a UTF-8 byte order mark
  at the start of a file they read.
  In 4.2, `flatten_latex()` copied it from an included file into the middle of the flattened file,
  on which XeLaTeX fails with "Missing \begin{document}",
  and `convert_markdown()` did not recognize the front matter after it.
- `flatten_latex()` ends an included file with a newline when it has none.
  In 4.2, the next line of the parent was appended to its last line.
- `compile_latex()` and `flatten_latex()` stop reading an included file
  at the line with `\endinput`, as LaTeX does.
  `flatten_latex()` copies the rest of that line without `\endinput`.
  In the main file, they also stop at `\endinput`,
  after which `flatten_latex()` copies the lines unchanged.
  An `\endinput` inside a conditional is not supported.
  In 4.2, `compile_latex()` scanned the lines after `\endinput` for dependencies,
  so a reference to a file that no longer exists made the step wait for it,
  and `flatten_latex()` copied `\endinput` and the lines after it,
  which ended the flattened document.
- `compile_latex()` and `flatten_latex()` ignore references in verbatim environments,
  in `\verb`, in the `comment` environment of the packages `comment` and `verbatim`,
  and after `\end{document}`.
  `%` in these blocks no longer starts a comment.
  `flatten_latex()` copies these blocks unchanged, and it no longer rewrites paths in comments.
  It refuses an `\end{document}` in a file included by a subfile,
  because the `subfiles` package may let it end only that file.
  `\iffalse` blocks are still read.
  In 4.2, references in these blocks were scanned, which could hang the step,
  and `flatten_latex()` substituted an `\input` inside `verbatim`.
- `compile_latex()` declares the file of `\verbatiminput` with the name as written,
  e.g. `data` for `\verbatiminput{data}`, and it also scans `\verbatiminput*`.
  `flatten_latex()` rewrites the path in `\verbatiminput*`.
  In 4.2, `.txt` was appended to a name without an extension, a file that LaTeX never reads,
  so the step waited for an input that no step made, or depended on the wrong file.
- `flatten_latex()` rewrites the path in `\includepdf`.
  In 4.2, it was copied unchanged,
  so a flattened file in another directory referred to the wrong file.
- `compile_latex()` accepts LaTeX sources that include each other, e.g. guarded by `\ifdefined`,
  and scans each of them once.
  `flatten_latex()` reports such a cycle as an error.
  In 4.2, both failed with a `RecursionError`.
- `compile_latex()` rejects a `maxrep` below 2 when the plan is made,
  because it detects that the aux files stopped changing by comparing two consecutive LaTeX runs.
  In 4.2, a step with `maxrep=1` failed, claiming that the aux file still changed,
  unless BibTeX ran for a document without citations.
- `compile_latex()` runs BibTeX for a LaTeX source whose name contains a space.
  In 4.2, BibTeX received the name as two arguments.
- `compile_latex()` removes an old `.bbl` file only when it runs BibTeX.
  In 4.2, it also removed the `.bbl` file of a document without `\bibliography`,
  e.g. a hand-written one, after which the step failed on the missing input.
- `compile_latex()` accepts files declared with `%REPREP vol` or `%REPREP out` that LaTeX reads,
  e.g. files written with `-shell-escape`, also when the scanner finds them in `\input`.
  The documentation explains that such files must be declared,
  because the step otherwise waits for them as inputs that no step builds.
  In 4.2, a volatile file read by LaTeX failed the step with a traceback,
  and a declared file in `\input` was also amended as an input.
- A relative path to the program in `latex` or `bibtex` of `compile_latex()`,
  or in `STEPUP_REPORT_LATEX` or `STEPUP_REPORT_BIBTEX`, that contains a `/`,
  e.g. `bin/mylatex`, is relative to the working directory of the step.
  In 4.2, it was relative to the directory of the LaTeX source,
  and it gave an error when that directory differed.
- A failure of LaTeX is reported with the full path of the source file in which the error occurred,
  also when the path contains spaces or non-ASCII characters,
  or when the file:line:error style is enabled in the configuration of TeX Live.
  In 4.2, the source file was guessed from the parentheses in the log file,
  which cut off such paths and could name the wrong file,
  and with the file:line:error style only the context of the error was shown.
- A failure of BibTeX is reported with its cause, e.g. a missing style or database file,
  and a document without citations is reported as such.
  In 4.2, the cause was left out of the message,
  and a document without citations gave a message that the error could not be isolated.
- `compile_latex()` accepts several BibTeX files in `\bibliography`, e.g. `\bibliography{a,b}`.
  In 4.2, the step waited for a nonexistent input `a,b.bib`.
- `compile_latex()` appends `.bib` to every file of `\bibliography` that does not end with `.bib`,
  as BibTeX does, e.g. `\bibliography{refs.v2}` reads `refs.v2.bib`.
  In 4.2, the step waited for a nonexistent input `refs.v2`.
- `compile_latex()` and `flatten_latex()` remove quotes from file names, as LaTeX does,
  e.g. `\input{"my chapters/ch"}` reads `my chapters/ch.tex`.
  `compile_latex()` skips file names that contain a macro or a macro parameter,
  e.g. `\input{\chapdir/intro}` or `\includegraphics{#1}` in a macro definition,
  which cannot be resolved without running TeX,
  and `flatten_latex()` reports them as an error.
  `flatten_latex()` keeps the spaces in the name of an included file.
  In 4.2, the step waited for a nonexistent input
  with the quotes, the macro or the macro parameter in its name,
  e.g. `"my chapters/ch".tex`,
  and `flatten_latex()` removed the spaces, e.g. it looked for `mychapters/ch.tex`.
- `compile_tectonic()` interprets the path of a missing input file
  with the root directory of the source in which it is missing,
  e.g. the import directory in a file read with `\import` or `\subimport`.
  In 4.2, the step waited for the file in the directory of the main file,
  which no step built.
- `diff_latex()` reads `STEPUP_REPORT_LATEXDIFF_ARGS` when `latexdiff_args` is not given.
  In 4.2, `REPREP_LATEXDIFF_ARGS` only had an effect with `latexdiff_args=None`.
- `compile_typst()` rejects page placeholders in the name of a PDF or HTML file,
  e.g. `doc-{p}.pdf`.
  In 4.2, the step wrote a single file with the braces in its name,
  which StepUp did not track, e.g. `stepup clean` did not remove it.
- `compile_typst()` and `raster_pdf()` create the directory of outputs with page placeholders.
  In 4.2, `compile_typst()` failed when that directory did not exist.
- `compile_typst()` always passes the output to `sr-compile-typst`.
  In 4.2, it omitted the output when it had the same stem as the source,
  e.g. `compile_typst("paper.typ", "paper.svg")`,
  so that the step wrote `paper.pdf` instead of the output it declared.
- All API functions substitute the environment variables in their path arguments
  before they check them or derive the output from them.
- An unbalanced quote in extra arguments for a program is reported with the name
  of the argument, option or variable it comes from,
  instead of ending in a traceback with `ValueError: No closing quotation`.
- `sr-check-hrefs` ignores anchors without `href`, e.g. `<a id="top"></a>`.
  In 4.2, it failed with a `KeyError`.
- `sr-check-hrefs` accepts a local link to an existing directory.
  A link with a trailing slash, e.g. `docs/`, must be an existing directory.
  In 4.2, it tried to make the directory an input of its step, which StepUp Core rejects,
  and it treated a link with a trailing slash as a link to a file without the slash,
  so a missing directory made the step wait for that file.
- `sr-check-hrefs` reports an invalid regular expression or replacement in `subs`
  of its configuration file without a traceback, e.g. `(` or `\9` without a ninth group.
  In 4.2, it failed with a `re.error` or an `IndexError`.
- `convert_markdown()` accepts a `pathlib.Path` as `paths_css`, which raised a `TypeError` in 4.2,
  and more than one CSS file, which made `sr-convert-markdown` fail in 4.2.
- A repeated option `--css` of `sr-convert-markdown` or `--sysinp` of `sr-compile-typst`
  adds its values to those of the earlier ones, instead of replacing them.
- The CSS files that `sr-convert-markdown` takes from `STEPUP_REPORT_MARKDOWN_CSS`
  are inputs of its step, as the files given with `--css` already were.
  In 4.2, a missing file of the variable went unnoticed,
  and a file of the variable built by another step could be linked before it existed.
- `convert_markdown()` and `sr-convert-markdown` reject a URL in `paths_css` (`--css`)
  and in `STEPUP_REPORT_MARKDOWN_CSS`, because these are local files and inputs of the step.
  A URL is still accepted in the `css` of the front matter.
  In 4.2, a URL in `paths_css` made the step wait for a file that never exists.
- `convert_inkscape()` no longer hangs on SVG files that refer to each other,
  and lists an image that is referenced more than once only once.
  In 4.2, the scan for the dependencies never finished on a reference cycle.
- `convert_inkscape()` waits for an SVG file included by its input that another step builds,
  and scans it once it exists.
  In 4.2, `sr-convert-inkscape` failed with a `FileNotFoundError` when that file was missing.
- `sr-convert-markdown` converts an empty Markdown file, instead of failing with an `IndexError`.
  It accepts empty front matter, and reports front matter that is not valid YAML or not a mapping,
  or a `css` that is not a string or a list of strings, without a traceback.
  In 4.2, empty front matter or front matter that is not a mapping
  failed with an `AttributeError`, and invalid YAML with a `ParserError`.
- `convert_markdown()` escapes the title and the paths of the CSS files in the HTML output.
  In 4.2, a title with `&` or `<`, e.g. `R&D <notes>`, produced invalid HTML.
- `convert_weasyprint()` detects every local file that WeasyPrint loads,
  by recording them while WeasyPrint runs, instead of scanning the HTML file as XML.
  This includes style sheets imported in CSS, fonts,
  background images in CSS and in `style` attributes, and images in SVG files.
  A file that another step has yet to build makes the step run again once that file is built,
  and a missing file that no step builds leaves the step pending.
  It accepts HTML5, e.g. the output of Typst or a `<br>` in Markdown.
  In 4.2, `sr-convert-weasyprint` failed with a `ParseError` on such input,
  and it missed the files referenced in CSS and SVG files,
  while it made every file in a `<link>` an input, e.g. `<link rel="canonical">`,
  and also scanned linked HTML files.
- `check_hrefs()` and `convert_inkscape()` interpret links as URLs:
  they decode percent-encoding, ignore the query and fragment of local links,
  and ignore links with a scheme such as `tel:` or `data:`, protocol-relative links and
  site-root links such as `/assets/x`.
  An image in an SVG file with an absolute path, such as `/home/me/img.png`, is read as a path.
  The file that a link in a PDF file launches or opens is read as a path, not as a URL,
  so an absolute path is checked and `%` or `#` in a file name is kept.
  In 4.2, a link to `my file.pdf` was looked up as `my%20file.pdf`.
- `sr-check-hrefs` run outside a step reports every link to a missing local file.
  In 4.2, it stopped at the first one, with an error about the `inp` argument of `amend()`.
- `compile_latex()` and `flatten_latex()` treat `\%` as a percent sign instead of a comment,
  and read the last line of a LaTeX source that does not end with a newline.
  In 4.2, such lines could lose their `\input` or `\includegraphics`,
  e.g. `flatten_latex()` failed on a final `\input{sub}` without a newline.
- `flatten_latex()` rewrites the files of `\bibliography` when the output is in another directory,
  also when it lists several files.
  In 4.2, it rewrote `\thebibliography` instead, so `\bibliography` kept pointing
  relative to the old location.
- The help of `sr-convert-inkscape` names `STEPUP_REPORT_INKSCAPE_PNG_ARGS`
  for PNG output, instead of the variable for PDF output.
- `sr-convert-inkscape` and `sr-unplot` close the files they parse,
  so that Python 3.15 no longer reports a `ResourceWarning`.
- The `--help` of `sr-sanitize-bibtex` and the tutorial on sanitizing BibTeX files
  no longer claim that `--aux` drops the unused entries, which are only reported.
- `sanitize_bibtex()` writes the month abbreviations `jan` to `dec` as macros,
  e.g. `month = jan`, also when they were written as `{jan}` or `"jan"`.
  In 4.2, they were written as `month = {jan}`, which BibTeX prints literally.
- `sanitize_bibtex()` with `normalize_braces` copies LaTeX commands, their arguments,
  escaped braces and math verbatim, and keeps braces that protect uppercase letters,
  e.g. `{Gaussian}` or `{B}`.
  It removes only the braces that protect nothing and one pair of doubled braces,
  and it preserves the whitespace in the value.
  In 4.2, it removed all braces before adding new ones,
  e.g. `\emph{in vitro}` became `\emphin vitro` and `{B}` lost its protection.
- `sanitize_bibtex()` with `normalize_braces` keeps escaped characters at the start of a word
  outside the braces it adds, e.g. `\#MeToo` becomes `\#{MeToo}`,
  because BibTeX changes the case inside a group that starts with a backslash.
  In 4.2, it became `{\#MeToo}`, which BibTeX styles still print as `{\#metoo}`.
- `sanitize_bibtex()` with `path_aux` accepts `\nocite{*}`, which cites all entries,
  so that no entry is reported as unused.
  In 4.2, it reported `*` as a missing reference and failed.
- `sanitize_bibtex()` with `path_aux` checks the citations after the steps
  that may remove entries or their keys, i.e. `drop_entry_types` and merging duplicates,
  so that a cited key that is lost by these steps is reported as a missing reference.
  Like other remaining problems, a missing reference no longer stops the cleanup early,
  but the cleaned file is still not written.
  In 4.2, the citations were checked first,
  e.g. merging two entries with the same DOI silently removed a cited key.
- `sanitize_bibtex()` with `path_aux` ignores the control citations of REVTeX 4.2,
  e.g. `REVTEX42Control` and `apsrev42Control`.
  In 4.2, they were reported as missing references.
- `raster_pdf()` gives each page of a PDF output the size of its crop box.
  In 4.2, a cropped page was stretched to the size of its media box.
- `nup_pdf()` draws a rotated page as it is displayed, e.g. a page with `/Rotate 90` sideways.
  In 4.2, such a page was drawn upright, scaled to the wrong size and partly cut off.
- `cat_pdf()`, `add_notes_pdf()` and `nup_pdf()` keep the invisible text of their inputs,
  such as an OCR layer.
  `cat_pdf()` and `add_notes_pdf()` also keep the hyperlinks
  and the contents of file attachment annotations,
  and `add_notes_pdf()` keeps the outline.
  In 4.2, these were silently removed or emptied.
- `unplot()` reports an axis or a curve that it cannot interpret, naming its path,
  e.g. a path without `d` or with invalid path data, parallel axes,
  two axes or curves with the same label, a logarithmic axis with a limit that is not positive,
  or axes and curves under different `transform` attributes, as in different Inkscape layers.
  In 4.2, these failed with a traceback, e.g. a `KeyError` or a `LinAlgError`, gave NaN values,
  silently kept only the last curve or axis with the same label, or silently gave wrong data.

[Unreleased]: https://github.com/reproducible-reporting/stepup-report
[4.3.0]: https://github.com/reproducible-reporting/stepup-report/releases/tag/v4.3.0
