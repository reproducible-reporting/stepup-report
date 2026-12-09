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
The page "Stability" of the documentation lists the interfaces that the version numbers cover.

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
- The command line of every command resembles its API function.
- Invalid arguments are rejected when the plan is made,
  and the commands report failures without a traceback.
- Most tools received many small bug fixes and improvements.

The following features moved from StepUp RepRep 4.2 to StepUp Report:

- The PDF tools `add_notes_pdf()`, `cat_pdf()`, `nup_pdf()` and `rasterize_pdf()`.
- The compile steps `compile_latex()`, `compile_tectonic()` and `compile_typst()`,
  and the LaTeX tools `flatten_latex()` and `diff_latex()`.
- The BibTeX cleanup `sanitize_bibtex()`.
- The conversions `convert_inkscape()`, `convert_markdown()` and `convert_weasyprint()`.
- The hyperlink check `check_hrefs()` and `unplot()`.

### Added

- `rasterize_pdf()` renders the pages of a PDF into PNG files when `dest` ends with `.png`.
  The page placeholders `{p}`, `{0p}` and `{t}` in the name of the PNG files
  have the same meaning as in `compile_typst()`.
- `convert_inkscape()`, `convert_markdown()`, `convert_weasyprint()`, `flatten_latex()`
  and `rasterize_pdf()` have an argument `path_info`, and their commands the option `--info`,
  as the compile steps.
  The step info file lists the images, style sheets and other files used by the SVG or HTML file,
  the files included in the LaTeX source, or the PNG files with page placeholders in their names.
- `convert_markdown()` approximates the Markdown dialect of GitHub.
  Besides CommonMark, it supports tables, strikethrough, task lists, alerts, footnotes,
  and bare URLs, `www.` addresses and email addresses that become links.
  Every heading, not only those of levels 1 and 2, gets an `id` attribute.
  Raw HTML is still passed through, including the tags that GitHub filters.
  The docstring of `convert_markdown()` documents the dialect.
- `convert_markdown()` takes the title of the HTML page from the first level 1 heading
  when the front matter has no `title`.
  The title is `Untitled` only when there is no such heading.
- `compile_latex()` has an argument `latex_args`
  and `convert_weasyprint()` has an argument `weasyprint_args`,
  for extra arguments of LaTeX and WeasyPrint.
  The arguments of `compile_latex()` are passed to every run of LaTeX.
  Options that conflict with those set by `sr-compile-latex` are rejected,
  e.g. `-interaction`, `-jobname` or `-output-directory`.
- `convert_inkscape()` has an argument `resolution` (`--resolution`),
  for the PNG output and for filtered objects that are rasterized in the PDF output.
  When it is not given, Inkscape uses its own default, 96 dpi as of Inkscape 1.4.
- The arguments for extra arguments of a program, e.g. `typst_args`, also accept a string,
  which is split like a shell command, e.g. `typst_args="--pages 2 --no-pdf-tags"`.
  An unbalanced quote is reported with the name of the argument or option it comes from.
- `compile_tectonic()` passes `--only-cached` to Tectonic when StepUp runs offline,
  e.g. with `sb --offline`, so Tectonic does not try to download resource files.
  The option is not added twice when `tectonic_args` already contains it.
- Every API function that detects inputs when its step runs has an optional argument `inp`,
  as `compile_typst()` already had.
  It declares inputs built by other steps in advance, which improves scheduling,
  and files that the program reads because of its extra arguments, which are not detected,
  e.g. a style sheet given to WeasyPrint with `--stylesheet`.
- `compile_latex()`, `compile_tectonic()`, `compile_typst()`, `convert_inkscape()`
  and `convert_weasyprint()` depend on the environment variables of their program
  that can change its output, e.g. those that select fonts or set dates,
  so the step is executed again when one of them changes.
  They are listed per program in the module `stepup.report.tool_env`.
  `compile_latex()` only depends on the variables of BibTeX when it runs BibTeX.
- The `STEPUP_REPORT_*` variables are registered with StepUp Core,
  so `stepup config` lists them.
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
  e.g. a subfile without `\begin{document}` on a line,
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
  These keys are not checked with `paths_cites`.
  The default contains the keys of REVTeX 4.1 and 4.2 and of achemso,
  and a value in the configuration file replaces it.
- `compile_latex()` detects the files of `\lstinputlisting`, `\inputminted`,
  `\VerbatimInput`, `\BVerbatimInput` and `\LVerbatimInput`, also with a star,
  and of `\includegraphics` with a star, an overlay of beamer or two optional arguments.
  `flatten_latex()` rewrites the paths in these commands.

### Changed

- **Breaking:** The features are renamed as follows:

    - The functions are imported from `stepup.report.api` instead of `stepup.reprep.api`.
    - The commands start with `sr-` instead of `srr-`, e.g. `sr-compile-latex`.
      `srr-bibsane` is renamed to `sr-sanitize-bibtex`, after the API function,
      and its module to `stepup.report.sanitize_bibtex`.
      Its configuration class `BibsaneConfig` is renamed to `SanitizeBibtexConfig`,
      and the field `bibsane` in a BibTeX entry to `sanitize`.
    - `raster_pdf()` is renamed to `rasterize_pdf()`, so that its name starts with a verb,
      and its command `srr-raster-pdf` to `sr-rasterize-pdf`.
    - The environment variables start with `STEPUP_REPORT_` instead of `REPREP_`,
      e.g. `STEPUP_REPORT_LATEX` and `STEPUP_REPORT_TYPST`.
    - The markers `%STEPUP inp`, `out`, `vol` and `ignore` in LaTeX sources
      replace `%REPREP inp`, `out`, `vol` and `ignore`.
      A line that starts with `%REPREP` is reported as an error.
      A line that starts with `%STEPUP` but is not a valid marker is also reported as an error,
      e.g. `%STEPUP input fig.pdf`, a marker without a path, or a path with a `%`.
      Markers may be indented, and their words may be separated by several spaces or tabs.
      Markers in skipped code, e.g. in a `verbatim` environment or after `\end{document}`,
      are neither interpreted nor checked.
      In 4.2, a marker was recognized only when the line started with, e.g., `%REPREP inp `,
      other lines were silently ignored, and the rest of the line was taken as the path,
      including a `%` and the text after it.
      Markers in skipped code were also interpreted.
    - The key `entry_policies` in the configuration file of `sanitize_bibtex()`
      replaces `citation_policies`,
      because it holds the required and optional fields of each entry type.
    - The key `normalize_pages` in the configuration file of `sanitize_bibtex()`
      replaces `fix_page_double_hyphen`,
      because it normalizes more than the separator of page ranges.

- **Breaking:** The argument `path_info` of `compile_latex()`, `compile_tectonic()`
  and `compile_typst()` replaces `inventory`,
  and the option `--info` of their commands replaces `--inventory`.
  If the step succeeds, it writes its dependencies to a step info file in the format of StepUp Core.
  The step info file lists the files of the former inventory, divided over inputs and outputs.
  The step info of `compile_latex()` also lists the files that LaTeX reports in the `.fls` file,
  such as local class and style files, but not the `.fls` file itself.
  The tutorial "Archiving the Files of a Compiled Document"
  explains how to make an inventory or a ZIP file from it with StepUp Data.

- **Breaking:** All functions take the input paths as positional-only arguments,
  so that their names are not part of the interface.
  The output destination `dest` may be given by position or by keyword,
  and all other arguments are keyword-only.
  The following arguments changed:

    - `add_notes_pdf(path_pdf, path_notes, dest)`,
      `nup_pdf(path_pdf, dest)` and `rasterize_pdf(path_pdf, dest)`:
      the input is `path_pdf`, and `dest` may also be a directory.
    - `cat_pdf(paths_pdf, dest)`: the inputs are `paths_pdf`.
    - `check_hrefs(path_src, *, path_config)`:
      `path_config`, `resources` and `duration` are keyword-only.
    - `convert_inkscape(path_svg, dest=None)`:
      the output is a PDF by default, and a PNG when `dest` ends with `.png`.
    - `diff_latex(path_old, path_new, dest)`: `dest` may also be a directory.
    - `flatten_latex(path_tex, dest=None)`: the default output is `{stem}-flat.tex`.
    - `sanitize_bibtex(path_bib, dest=None, *, fix, paths_cites, path_config)`:
      `dest` replaces `path_out`, `path_config` replaces `path_cfg`,
      and `overwrite` is removed.
      Like a linter, it only checks the BibTeX file by default and writes nothing,
      so that it suits a check in CI.
      `fix=True` rewrites the BibTeX file in place, which was the default in 4.2,
      and `dest` writes a cleaned copy.
      `dest` and `fix` are mutually exclusive.
      `paths_cites` replaces `path_aux`,
      a name that does not depend on the format of the files with the citations.
      It takes one or more files, e.g. the aux files of a paper and its supplementary information
      that share one BibTeX file.
      An entry is then unused when no file cites it.
      The extension of each file selects its format, and only `.aux` is supported.
    - `compile_latex(path_tex)`: `make_bbl` replaces `run_bibtex`,
      a name that does not depend on the program that writes the `.bbl` file,
      and `max_runs` replaces `maxrep`.
    - `compile_typst(path_typ)`: `sys_inputs` replaces `sysinp`,
      after `sys.inputs`, through which the document reads these values.

- **Breaking:** The command line of every command resembles its API function:
  the positional arguments come first, named after what they are, e.g. `sr-nup-pdf pdf dest`,
  followed by long options in the order of the API arguments.
  The output `dest` has the same meaning as in the API function:
  it is optional where the API function has a default,
  and it is a directory when it ends with a slash.
  This changes the following command lines:

    - `sr-sanitize-bibtex bib [dest | --fix]` replaces the option `--out`.
      It only checks the BibTeX file unless `dest` or `--fix` is given.
    - `sr-compile-tectonic tex [dest]` replaces `--outdir`,
      and `sr-compile-typst typ [dest]` replaces `--out`.
    - `sr-convert-inkscape`, `sr-convert-markdown`, `sr-convert-weasyprint`,
      `sr-flatten-latex` and `sr-unplot` derive the output from their input when `dest` is omitted.
    - The extra arguments for Inkscape, Tectonic and Typst are given
      with the options `--inkscape-args`, `--tectonic-args` and `--typst-args`,
      instead of after `--`.
      A value that starts with a dash must be written as `--typst-args=-X`.
    - The option `--sys-input` of `sr-compile-typst` replaces `--sysinp`.
    - The option `--max-runs` of `sr-compile-latex` replaces `--maxrep`.
    - The options `--sys-input` of `sr-compile-typst`, `--css` of `sr-convert-markdown`
      and `--cites` of `sr-sanitize-bibtex` take several values separated by spaces,
      and a repeated option adds its values to those of the earlier ones.
    - `sr-compile-latex` runs BibTeX by default, as `compile_latex()` does,
      and the option `--no-make-bbl` replaces `--run-bibtex`.
    - The option `--cites` of `sr-sanitize-bibtex` replaces `--aux`.

- **Breaking:** `check_hrefs()` and `sr-check-hrefs` use the defaults
  of the new class [`CheckHrefsConfig`][stepup.report.check_hrefs.CheckHrefsConfig]
  when no configuration file is given, which make no substitutions and accept no remote URLs.
  They no longer read `check_hrefs.yaml` by default.
  A plan that relies on this must pass `path_config` to `check_hrefs()`,
  e.g. `check_hrefs("doc.md", path_config="check_hrefs.yaml")`.

- **Breaking:** `check_hrefs()` parses a Markdown file in the dialect of `convert_markdown()`,
  so it also checks the bare URLs and `www.` addresses that become links.
  A remote URL among them must be accepted in the configuration file.
  The front matter is no longer scanned for links.

- **Breaking:** The default `resolution` of `rasterize_pdf()` (`--resolution`) is 144 dpi
  instead of 100 dpi.
  The PDF library has no default resolution for output,
  so `rasterize_pdf()` uses that of `compile_typst()`, which is the default of Typst itself.
  Pass `resolution=100` to keep the former output.

- **Breaking:** The API functions check what their commands check when the plan is made,
  instead of defining a step that fails,
  and the commands report an invalid argument as a usage error, without a traceback.
  The API functions raise a `PathError` for an invalid path
  and a `StepUpError` for other invalid arguments, both subclasses of `ValueError`.
  New checks in both:

    - The extension of the inputs:
      `.pdf` for `add_notes_pdf()`, `cat_pdf()`, `nup_pdf()` and `rasterize_pdf()`,
      `.md`, `.html` or `.pdf` for `check_hrefs()`, `.svg` for `unplot()`,
      and `.tex` or `.bbl` for `path_new` of `diff_latex()`,
      with the same extension for `path_old`.
    - The extension of the auxiliary files: `.json` for `path_info` (`--info`),
      `.css` for `paths_css` (`--css`),
      and `.yaml` or `.yml` for `path_config` (`--config`).
    - An output that is also an input of `add_notes_pdf()`, `cat_pdf()` or `diff_latex()`.
      For example, `sr-cat-pdf a.pdf b.pdf a.pdf` no longer silently overwrites `a.pdf`.
    - A `max_runs`, `resolution`, `nrow`, `ncol` or `quality`
      that is not a strictly positive integer,
      a `quality` above 100,
      and a `margin` that is not a finite non-negative number.
    - A `max_runs` below 2,
      because `compile_latex()` detects that the aux files stopped changing
      by comparing two consecutive LaTeX runs.
      In 4.2, a step with `maxrep=1` failed, claiming that the aux file still changed.
    - An argument that has no effect on the step:
      `resolution` of `compile_typst()` (`--resolution`) for an output other than PNG,
      `quality` of `rasterize_pdf()` (`--quality`) for a PNG output,
      `bibtex` of `compile_latex()` with `make_bbl=False` (`--bibtex` with `--no-make-bbl`),
      and, in the API only, `optional=True` of `sanitize_bibtex()` without `dest`.
      In 4.2, `compile_typst()` ignored `resolution` for an output other than PNG,
      `compile_latex()` ignored `bibtex` with `run_bibtex=False`,
      and an optional `sanitize_bibtex()` step never ran
      without `path_out` or with `overwrite=True`, because no other step could need it.
    - `--export-dpi` and `-d` in `inkscape_args` of `convert_inkscape()` (`--inkscape-args`),
      also grouped with other short options, e.g. `-Td`,
      because the resolution is set with `resolution` (`--resolution`).
    - A page format that PyMuPDF does not know, in `sr-nup-pdf` only.
    - A `margin` that leaves no room for the pages, given the page format, `nrow` and `ncol`,
      in `sr-nup-pdf` only.
    - The keys and values of `sys_inputs` of `compile_typst()` (`--sys-input`)
      that Typst would split or strip, e.g. an empty key or a key with `=`,
      and keys starting with `-`, which `sr-compile-typst` would read as an option.
      `sys_inputs` must be a `Mapping`.
    - A value of `sys_inputs` of `compile_typst()` that is not a `str`, `int` or `float`,
      including a path.
      Typst resolves a path relative to the file that reads it,
      or relative to its root when the path starts with `/`,
      which differs from the paths in the other arguments.
      Convert a path to a string with these semantics in mind, e.g. with `path.as_posix()`.
    - In the API functions only:
      a set for the extra arguments of a program, `paths_pdf` of `cat_pdf()`
      or `paths_css` of `convert_markdown()`, because the order of a set is not reproducible,
      an extra argument that is not a string, e.g. a `pathlib.Path`,
      and a `page_format` of `nup_pdf()` that is not a string.
    - A page placeholder in the directory of the output of `compile_typst()` and `rasterize_pdf()`,
      e.g. `out{p}/page.png`,
      or in the name of a PDF or HTML output of `compile_typst()`, e.g. `doc-{p}.pdf`.
      In 4.2, the latter wrote a single file with the braces in its name,
      which StepUp did not track.

- **Breaking:** `sanitize_bibtex()` rejects input that it cannot clean up reliably:

    - BibTeX macros in field values, e.g. `journal = jcp`, because it cannot expand them.
      Write the value in braces instead, e.g. `journal = {J. Chem. Phys.}`.
      The month abbreviations `jan` to `dec` are accepted and always written as macros,
      e.g. `month = jan`, also when they are given as `{jan}` or `"jan"`.
      In 4.2, every macro was silently written in braces, e.g. `journal = {jcp}`
      or `month = {jan}`, which BibTeX prints literally.
    - A field that appears twice in one entry,
      also when both values are the same or the names differ only in case, e.g. `doi` and `DOI`,
      because only the user can tell which value is right.
      In 4.2, the last value silently replaced the first, while BibTeX uses the first.
    - A `crossref` field, also an empty one,
      because the other steps assume that every entry is complete on its own.
      Copy the fields an entry inherits into it, and remove its `crossref` field.
      In 4.2, sorting could move the referenced entry before the entry that refers to it,
      so BibTeX printed the entry without the inherited fields.
    - A value that BibTeX reads differently than 4.2 did.
      BibTeX counts every brace, also the escaped `\{` and `\}`,
      and a double quote outside braces ends a quoted value, also the escaped `\"`.
      Hence, `title = {a \{ b}` has unbalanced braces,
      and `title = "a \" b"` must be written as `title = "a {\"} b"`.
      A syntax error is reported with its line, column and context.
    - A `%` followed by an `@` on the same line, e.g. a commented-out entry,
      and an `@comment` block that contains an `@`,
      because BibTeX reads an entry from that `@`, while biber ignores it.

- **Breaking:** The configuration files of `sanitize_bibtex()` and `check_hrefs()`
  reject unknown keys, keys that appear twice and values of the wrong type,
  e.g. `misc` instead of `[misc]`, or `"false"` instead of `false`.
  In 4.2, `sanitize_bibtex()` silently ignored unknown keys, e.g. `root`, which had no effect.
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

- **Breaking:** `sanitize_bibtex()` applies `abbreviate_journals`, `normalize_braces` and `sort`
  also to the corresponding fields of biblatex, which Typst reads as well.
  `abbreviate_journals` also abbreviates `journaltitle`.
  `normalize_braces` also normalizes the title fields of biblatex, e.g. `subtitle` and `maintitle`.
  `sort` takes the year from the start of `date` when an entry has one,
  e.g. `2020` from `2020-05-12`, and then ignores `year`, as biber does.
  In 4.2, these settings ignored the fields of biblatex,
  so an entry with only a `date` was sorted first.

- **Breaking:** `sanitize_bibtex()` with `abbreviate_journals` rejects a journal name
  that looks like an abbreviation without periods, e.g. `J Chem Phys`,
  because pyiso4 would abbreviate it again and drop words.
  Write it with periods, e.g. `J. Chem. Phys.`,
  or add it to `custom_abbreviations` mapped to itself.
  Keys and values in `custom_abbreviations` with LaTeX commands other than `\&`,
  e.g. `Zeitschrift f{\"u}r Physik`, are rejected, because such names are not abbreviated.
  In 4.2, pyiso4 dropped words from such names, e.g. `Angew Chem Int Ed` became `Angew Chem Int`,
  or failed with a traceback, e.g. on `J Chem Theory Comput`.

- **Breaking:** A program that contains a `/` and is not an absolute path, e.g. `bin/mylatex`,
  is a local executable, like the first word of a command passed to `run()`.
  This holds for the programs of `compile_latex()` (LaTeX and BibTeX), `compile_tectonic()`,
  `compile_typst()`, `convert_inkscape()` and `diff_latex()`,
  also when they come from a variable, e.g. `STEPUP_REPORT_LATEX`.
  Such a program is relative to the working directory of the step and is an input of the step,
  so it must be declared with `static()` or built by another step.
  Environment variables in the program are substituted when the step runs,
  also in the value of a variable such as `STEPUP_REPORT_LATEX`, and the step depends on them.
  The program is used as written, e.g. `bin/../mylatex` remains a local executable,
  and an empty program is rejected.
  In 4.2, the program was not an input of the step,
  it was relative to the directory of the LaTeX source for `compile_latex()`
  and `compile_tectonic()`,
  and it was normalized in `plan.py`, e.g. `bin/../mylatex` became `mylatex`, looked up in `PATH`.

- **Breaking:** `sr-compile-tectonic` runs Tectonic in the working directory of the step,
  instead of in the directory of the LaTeX source.
  Tectonic still looks for included files in the directory of the main file.
  Relative paths in `tectonic_args` of `compile_tectonic()`, e.g. `--bundle bundle.tar`,
  are therefore relative to the working directory of the step, like the other path arguments.

- **Breaking:** WeasyPrint is no longer installed with StepUp Report by default,
  but with the extra `stepup-report[weasyprint]`.
  `sr-convert-weasyprint` runs WeasyPrint through its Python interface,
  so WeasyPrint must be installed in the same Python environment as StepUp Report,
  as explained in the installation instructions.
  A `weasyprint` command in another environment is not used.

- **Breaking:** `add_notes_pdf()`, `cat_pdf()`, `check_hrefs()`, `nup_pdf()` and `rasterize_pdf()`
  reject a PDF file that MuPDF has to repair, e.g. one with a wrong cross-reference table.
  The message suggests to repair it with `mutool clean` or `qpdf`.
  In 4.2, such a file was processed as MuPDF repaired it,
  which silently dropped content from a truncated file.

- **Breaking:** `compile_latex()` and `flatten_latex()` take every file name in a LaTeX source
  exactly as written, and never add an extension.
  In 4.2, an extension was added to a name without one,
  e.g. `.tex` for `\input{intro}`, `.bib` for `\bibliography{refs}`
  and `.pdf` for `\includegraphics{photo}`.
  For figures, this was a guess:
  LaTeX reads the first of several extensions for which a file exists,
  which depends on the engine, on `\DeclareGraphicsExtensions` and on the files present,
  so the step could wait for `photo.pdf` while LaTeX read `photo.png`.
  A name without an extension now makes the step wait for that name, e.g. `photo`,
  which the build reports as an unavailable input,
  as explained in the section "Files Included in LaTeX Sources"
  of the documentation of `stepup.report.api`.
  Write the extension in the LaTeX source, which LaTeX accepts as well, e.g.:

    - `\input{intro.tex}`, `\include{ch1.tex}`, `\subimport{dir/}{part.tex}`,
      `\subfile{dir/part.tex}` and the other commands that include a LaTeX source,
    - `\documentclass[../main.tex]{subfiles}`,
    - `\bibliography{refs.bib}`,
    - `\includegraphics{photo.pdf}` and `\includepdf{doc.pdf}`.

- **Breaking:** `compile_latex()` with `make_bbl=True` (the default) fails
  when the document has a bibliography for which BibTeX does not run,
  i.e. when LaTeX writes a `.bcf` file for biber, or `\bibdata` to an aux file,
  while no files of `\bibliography` were found in the LaTeX sources.
  This happens with biblatex, which is not supported yet,
  and when the names in `\bibliography` contain a macro.
  In 4.2, the bibliography silently stayed empty, or LaTeX read an existing `.bbl` file.
  Pass `make_bbl=False` to use a `.bbl` file made otherwise, e.g. with biber.
  This change allows a later release to make the `.bbl` file in more cases
  without breaking a project that provides its own.

- **Breaking:** `scan_latex_deps()` in `stepup.report.latex_deps` returns a frozen `LatexDeps`
  with the fields `inp`, `bib`, `out` and `vol`, each a sorted tuple of paths,
  instead of a tuple of four sorted lists.
  Replace `inp, bib, out, vol = scan_latex_deps(...)` by `deps = scan_latex_deps(...)`
  and use `deps.inp`, `deps.bib`, `deps.out` and `deps.vol`.
  Unlike a tuple, the result can gain fields without breaking code that uses it.

- The commands report a failure that the user can fix
  as a message of the form `sr-unplot: error: ...` with exit status 1, without a traceback,
  both in a step and when they are run by hand.
  With `STEPUP_DEBUG=1`, the traceback is shown instead.
  This covers invalid values of variables, missing input files,
  invalid configuration files, invalid hyper references,
  a PDF file that cannot be read, is protected with a password or has no pages,
  input files that `sr-convert-inkscape`, `sr-unplot`, `sr-flatten-latex` or `sr-sanitize-bibtex`
  cannot process, e.g. a malformed SVG file,
  an external program that fails or is not installed,
  and an aux file of LaTeX that still changes after the last run.

- A failure of LaTeX or BibTeX is reported with the error from the log file,
  headed by its source file and line,
  or with the output of the program when it wrote no log file.
  For this, `sr-compile-latex` runs LaTeX with the option `-file-line-error`
  and with the variable `max_print_line` set to its largest value,
  so that LaTeX no longer wraps the lines of the log file.
  The options `-interaction=errorstopmode` and `-file-line-error`
  come after the extra arguments of LaTeX.
  The full path of the source file is shown,
  also when it contains spaces or non-ASCII characters,
  or when the file:line:error style is enabled in the configuration of TeX Live.
  A failure of BibTeX is reported with its cause, e.g. a missing style or database file,
  and a document without citations is reported as such.
  In 4.2, the source file was guessed from the parentheses in the log file,
  which cut off such paths and could name the wrong file.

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

- `diff_latex()` defines a step with the new command `sr-diff-latex`,
  instead of a shell command that redirects the output of latexdiff.
  The variable `STEPUP_REPORT_LATEXDIFF` is therefore read when the step runs,
  as for the other commands, and the step no longer needs a POSIX shell on Windows.
  `sr-diff-latex` always passes `--encoding=utf8` to latexdiff,
  which otherwise follows `\usepackage[..]{inputenc}` in the preamble.

- All commands pass the inputs they detect through `${STEPUP_PATH_FILTER}`.
  By default, a file outside `${STEPUP_ROOT}` detected by `sr-check-hrefs`,
  `sr-convert-markdown`, `sr-convert-weasyprint` or `sr-flatten-latex`
  is therefore no longer an input of the step.
  `sr-check-hrefs` still reports a link to a missing file that the filter excludes.

- The `--help` of the commands describes the options as fully as
  the docstrings of the API functions, including defaults taken from variables.

- **Breaking:** The module `stepup.report.bibtex_parser` replaces `bibparser`,
  and its functions `parse_bibtex()` and `format_bibtex()` replace `parse_bib()` and `format_bib()`,
  after the class names such as `BibtexEntry` and `BibtexName`.
  `parse_bibtex()` returns a list of `BibtexEntry` objects, and `format_bibtex()` takes such a list.
  A `BibtexEntry` has the attributes `etype`, `key`, `fields`,
  `line` with the line number of the entry, and `lines` with those of the fields.
  In 4.2, an entry was a dictionary with the entry type and key under `__ETYPE__` and `__KEY__`,
  which could collide with a field of the same name.
  `sr-sanitize-bibtex` prints `key` instead of `__KEY__` when it merges entries by key.

- `sr-sanitize-bibtex` reports the line of the entry or field with each problem,
  e.g. `Field author of smith (line 8): ...`,
  and names both entries of a duplicate key, DOI or conflicting field.

- `compile_typst()` is no longer experimental as a whole
  but some aspects are not guaranteed to be stable as explained on the page "Stability":
  its HTML output, which is experimental in Typst,
  and the inputs detected from the dependency file.

- The page "Stability" lists the versions of the external programs used in the tests.
  A release may raise the minimum version of an external program without a breaking change.

### Removed

- **Breaking:** The variables `REPREP_LATEX_INVENTORY`, `REPREP_TECTONIC_INVENTORY`
  and `REPREP_TYPST_INVENTORY` have no successor.
  Pass `path_info` to each compile step that needs one.
- **Breaking:** The variable `REPREP_CHECK_HREFS_CONFIG` has no successor,
  because `CheckHrefsConfig` provides the defaults, as explained above.
- **Breaking:** The variables `REPREP_NUP_NROW`, `REPREP_NUP_NCOL`, `REPREP_NUP_MARGIN`,
  `REPREP_NUP_PAGE_FORMAT`, `REPREP_RASTER_RESOLUTION`, `REPREP_RASTER_QUALITY`,
  `REPREP_TYPST_RESOLUTION` and `REPREP_MARKDOWN_CSS` have no successor,
  because they set choices of the document, which belong in `plan.py`.
  Pass the corresponding arguments to `nup_pdf()`, `rasterize_pdf()`, `compile_typst()`
  and `convert_markdown()` instead.
  Their built-in defaults are unchanged,
  except for the resolution of `rasterize_pdf()`, as explained above.
- **Breaking:** The variables with extra arguments of a program,
  `REPREP_INKSCAPE_PDF_ARGS`, `REPREP_INKSCAPE_PNG_ARGS`, `REPREP_LATEXDIFF_ARGS`,
  `REPREP_TECTONIC_ARGS` and `REPREP_TYPST_ARGS`, have no successor, for the same reason.
  Pass `inkscape_args`, `latexdiff_args`, `tectonic_args` or `typst_args` instead,
  and `resolution` of `convert_inkscape()` for the resolution of Inkscape.
  A project whose arguments differ between machines can read them in `plan.py`
  from a custom variable with `getenv()` (imported from `stepup.core.api`).
  Settings of the machine, e.g. the search paths of fonts or packages,
  can be given with the program's own variables, e.g. `TYPST_FONT_PATHS`.
  The remaining `STEPUP_REPORT_*` variables only choose a program.
- **Breaking:** The argument `keep_deps` of `compile_tectonic()` and `compile_typst()`,
  and the variables `REPREP_TECTONIC_KEEP_DEPS` and `REPREP_TYPST_KEEP_DEPS`,
  have no successor.
  They were the only variables that changed which files a step writes,
  and the file they kept has a format that StepUp Report cannot keep stable.
  Pass `path_info` to obtain the detected dependencies in the format of StepUp Core.
  For debugging, `sr-compile-tectonic` and `sr-compile-typst` still accept `--keep-deps`.
- **Breaking:** `diff_latex()` has no default for `latexdiff_args`.
  In 4.2, latexdiff received `--append-context2cmd` with `abstract`, `supplementary`,
  `dataavailability`, `funding`, `authorcontributions`, `conflictsofinterest` and `abbreviations`
  when no other arguments were given.
  These commands come from the front matter of some journal templates,
  so pass them in `latexdiff_args` when your template needs them.
  As in the other functions, `None`, `""` and `[]` all mean that there are no extra arguments.
- **Breaking:** `convert_inkscape_pdf()`, `convert_inkscape_png()` and `convert_mutool_png()`,
  which `convert_inkscape()` and `rasterize_pdf()` replace.
- **Breaking:** The short options of the commands, e.g. `-r` for `--resolution`.
- **Breaking:** The argument `weasyprint` of `convert_weasyprint()`,
  the option `--weasyprint` of `sr-convert-weasyprint`,
  and the variable `REPREP_WEASYPRINT`, which has no successor.
- **Breaking:** The worker functions of `sr-add-notes-pdf`, `sr-cat-pdf`, `sr-nup-pdf`,
  `sr-rasterize-pdf` and `sr-convert-markdown` are no longer listed in `__all__` of their modules.
  They have the names of the API functions but other signatures,
  so importing one of them in `plan.py` did the work while the plan was made.
  Use the API functions in `stepup.report.api` instead.
- The option `--maxrep` of `sr-compile-tectonic`, which had no effect,
  because Tectonic repeats the compilation itself.

### Fixed

- `sanitize_bibtex()` has the following fixes:

    - It accepts text between entries, which BibTeX ignores,
      a final comment line without a newline, entries without fields, e.g. `@misc{key}`,
      and a double quote inside braces in a quoted value, e.g. `title = "A {"}word{"}"`.
      In 4.2, these gave a parse error.
    - It treats an empty `doi` as missing.
      With `normalize_doi`, it normalizes the DOIs before it looks for duplicates,
      so DOIs that differ only in case or prefix are detected as duplicates.
      The normalization also removes whitespace and the prefix `https://www.doi.org/`,
      such as in `doi: 10.1/x`,
      and it decodes percent escapes in a DOI with a prefix,
      such as `https://doi.org/10.1002%2Fabc`.
      In 4.2, such DOIs were rejected as invalid,
      and entries with an empty `doi` were reported or merged as duplicates.
    - With `normalize_pages`, it only writes a range with `--`
      when the `pages` field holds two page numbers with the same letter prefix,
      separated by hyphens, dashes or minus signs,
      and the first is not larger than the second, e.g. `S1-S12`, `12-12` or `123—456`.
      Other values, such as `S1=S3`, `pp.~12--15`, `034101-1`, `S-12` and `123-`, are kept,
      except that every en dash becomes `--`.
      A value with more than two page numbers, such as `034101-1--034101-8`,
      is no longer reported as an error.
      In 4.2, every hyphen, `=` and `~` in the field became `--`, a trailing hyphen was dropped,
      and the em dash and the minus sign were left unchanged.
    - It compares the entry types and field names in its configuration
      and the value of the `sanitize` field in an entry without regard to case,
      e.g. `drop_entry_types: [Misc]` drops `@misc` entries.
      Two entry types, or two fields of one entry type, in `entry_policies`
      that only differ in case, e.g. `Article` and `article`, are rejected.
      In 4.2, entry types and field names in the configuration that were not in lowercase
      were silently ignored.
    - With `duplicate_key: merge` or `ignore`, it accepts entries with the same key.
      In 4.2, they were reported as keys that only differ by case, and the cleanup failed.
    - With `abbreviate_journals`, it removes the braces from a journal name
      before abbreviating it, and writes a `&` in the abbreviation as `\&`.
      In `custom_abbreviations`, braces are removed, and `&` and `\&` are equivalent.
      A custom abbreviation is not abbreviated again.
      A journal name with other LaTeX commands, e.g. `Zeitschrift f{\"u}r Physikalische Chemie`,
      or one that pyiso4 cannot abbreviate for another reason, is kept unchanged with a warning.
      A warning is printed when pyiso4 drops a single capital letter or `Ed`,
      e.g. the section letter in `Physica A`.
      In 4.2, e.g. `{Journal of Chemical Physics}` became `{Journal Chem. Physics}`,
      `Zeitschrift f{\"u}r Physikalische Chemie` became `Z. f{\"u}r Phys. Chem.`
      and `AT\&T Technical Journal` became `AT&T Tech. J.`, which breaks LaTeX.
    - With `normalize_braces`, it copies LaTeX commands, their arguments,
      escaped braces and math verbatim, and keeps braces that protect uppercase letters,
      e.g. `{Gaussian}` or `{B}`.
      It removes only the braces that protect nothing and one pair of doubled braces,
      and it preserves the whitespace in the value.
      Escaped characters at the start of a word stay outside the braces it adds,
      e.g. `\#MeToo` becomes `\#{MeToo}`,
      because BibTeX changes the case inside a group that starts with a backslash.
      The `journal` field is no longer changed,
      because bibliography styles do not change the case of journal names.
      In 4.2, it removed all braces before adding new ones,
      e.g. `\emph{in vitro}` became `\emphin vitro` and `{B}` lost its protection,
      `\#MeToo` became `{\#MeToo}`, which BibTeX styles still print as `{\#metoo}`,
      and `AIChE J.` became `{AIChE} J.`.
    - With `paths_cites`, it accepts `\nocite{*}`, which cites all entries,
      so that no entry is reported as unused.
    - With `paths_cites`, it checks the citations after the steps
      that may remove entries or their keys, i.e. `drop_entry_types` and merging duplicates,
      so that a cited key that is lost by these steps is reported as a missing reference.
      Like other remaining problems, a missing reference no longer stops the cleanup early,
      but the cleaned file is still not written.
      In 4.2, e.g. merging two entries with the same DOI silently removed a cited key.

- The tutorial on sanitizing BibTeX files uses the key `duplicate_key` instead of `duplicate_id`,
  and no longer shows the nonexistent key `preambles_allowed`.
  It and the `--help` of `sr-sanitize-bibtex` no longer claim
  that checking the citations drops unused entries, which are only reported.

- Files included with `\include` are supported throughout:

    - `compile_latex()` makes them and the files they refer to inputs of the step.
      In 4.2, LaTeX silently left out a chapter that was not built yet.
    - `compile_latex()` runs LaTeX again until their aux files no longer change,
      and the error after `max_runs` runs names the aux files that still change.
      In 4.2, only the main aux file was compared,
      so a cross-reference to a label in an included file could remain wrong without an error.
    - `compile_latex()` accepts `\includeonly`, also after a build without it.
      The aux files of the excluded sources, which LaTeX reads but does not write,
      are kept from the earlier build as outputs of the step.
      In 4.2, the step waited for these aux files as inputs that no step builds.
    - `flatten_latex()` substitutes them between two `\clearpage` commands, as LaTeX does,
      and makes them inputs of the step.
      It fails on `\includeonly` and on a nested `\include`,
      which a flattened file cannot reproduce.
      In 4.2, `\include` was copied unchanged, so the flattened file was silently incomplete.
    - `sanitize_bibtex()` with `paths_cites` also reads the aux files that the main aux file loads,
      and makes them inputs of the step.
      For this, `compile_latex()` declares all aux files written by LaTeX as regular outputs.
      In 4.2, the citations in these files were ignored,
      so cited entries were reported as unused and missing citations went unnoticed.

- `compile_latex()` makes a local BibTeX style file an input of the step,
  e.g. `mystyle.bst` of `\bibliographystyle{mystyle}`,
  and declares the `.blg` file of BibTeX and the `.synctex.gz` file of `-synctex=1`
  as volatile outputs.
  A file that BibTeX reads after LaTeX wrote it is a volatile output instead,
  e.g. the bib file with the settings of the `achemso` class.

- `compile_latex()` makes the files that LaTeX read inputs of the step also when the step fails,
  as far as LaTeX got before the error, so that fixing an error in such a file reruns the step,
  e.g. in a local style file.
  The files that an earlier LaTeX run of the step wrote remain outputs,
  also when the failed run only read them, e.g. the aux files of `\include`.
  After a failure, the files next to the LaTeX source whose name starts with its stem and a dot
  are not inputs, e.g. `slides.nav` of beamer for `slides.tex`,
  because LaTeX may read them from an earlier build without writing them again before the error.
  In 4.2, the inputs of a failed step were only the files found by scanning the LaTeX sources.

- `compile_latex()` and `flatten_latex()` support all commands of the `import` package:
  `\subimport`, `\inputfrom`, `\subinputfrom`, `\includefrom` and `\subincludefrom`,
  also with a star, e.g. `\import*`.
  `flatten_latex()` places the file of `\includefrom` and `\subincludefrom`
  between two `\clearpage` commands, as with `\include`.
  The files of `\bibliography` in an imported file remain relative to the main file,
  as BibTeX reads them,
  unless the `subfiles` package is loaded, which makes them relative to the imported file.
  In 4.2, only `\import` without a star was supported,
  and the files of `\bibliography` in a file read with `\import` were looked up
  in the import directory, so the step could wait for a file that does not exist.

- `compile_tectonic()` interprets the path of a missing input file
  with the root directory of the source in which it is missing,
  e.g. the import directory in a file read with `\import` or `\subimport`.
  In 4.2, the step waited for the file in the directory of the main file,
  which no step built.

- `flatten_latex()` and `convert_markdown()` ignore a UTF-8 byte order mark
  at the start of a file they read.
  In 4.2, `flatten_latex()` copied it from an included file into the middle of the flattened file,
  on which XeLaTeX fails with "Missing \begin{document}",
  and `convert_markdown()` did not recognize the front matter after it.

- `compile_latex()` and `flatten_latex()` treat `\%` as a percent sign instead of a comment,
  and read the last line of a LaTeX source that does not end with a newline.
  `flatten_latex()` ends an included file with a newline when it has none.
  In 4.2, such lines could lose their `\input` or `\includegraphics`,
  and the next line of the parent was appended to the last line of an included file.

- `compile_latex()` and `flatten_latex()` stop reading an included file
  at the line with `\endinput`, as LaTeX does.
  `flatten_latex()` copies the rest of that line without `\endinput`.
  In the main file, they also stop at `\endinput`,
  after which `flatten_latex()` copies the lines unchanged.
  An `\endinput` inside a conditional is not supported.
  In 4.2, `flatten_latex()` copied `\endinput` and the lines after it,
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
  `flatten_latex()` rewrites the paths in `\verbatiminput*` and `\includepdf`.
  In 4.2, `.txt` was appended to a name without an extension, a file that LaTeX never reads,
  so the step waited for an input that no step made, or depended on the wrong file.

- `compile_latex()` accepts LaTeX sources that include each other, e.g. guarded by `\ifdefined`,
  and scans each of them once.
  `flatten_latex()` reports such a cycle as an error.
  In 4.2, both failed with a `RecursionError`.

- `compile_latex()` runs BibTeX for a LaTeX source whose name contains a space.

- `compile_latex()` accepts the exit status 1 of BibTeX, which only reports warnings,
  so that `bibtex8` and `bibtexu` no longer fail the step on a missing citation.

- `compile_latex()` removes an old `.bbl` file only when it runs BibTeX.
  In 4.2, it also removed the `.bbl` file of a document without `\bibliography`,
  e.g. a hand-written one, after which the step failed on the missing input.

- `compile_latex()` accepts files declared with `%STEPUP vol` or `%STEPUP out` that LaTeX reads,
  e.g. files written with `-shell-escape`, also when the scanner finds them in `\input`.
  In 4.2, a volatile file read by LaTeX failed the step with a traceback,
  and a declared file in `\input` was also amended as an input.

- `compile_latex()` accepts several files in `\bibliography`,
  e.g. `\bibliography{a.bib,b.bib}`.
  In 4.2, the step waited for a nonexistent input such as `a.bib,b.bib`.

- `compile_latex()` and `flatten_latex()` remove quotes from file names, as LaTeX does,
  e.g. `\input{"my chapters/ch.tex"}` reads `my chapters/ch.tex`.
  `compile_latex()` skips file names that contain a macro or a macro parameter,
  e.g. `\input{\chapdir/intro}` or `\includegraphics{#1}` in a macro definition,
  which cannot be resolved without running TeX,
  and `flatten_latex()` reports them as an error.
  `flatten_latex()` keeps the spaces in the name of an included file.
  In 4.2, the step waited for a nonexistent input
  with the quotes, the macro or the macro parameter in its name,
  and `flatten_latex()` looked for e.g. `mychapters/ch.tex`.

- `flatten_latex()` rewrites the files of `\bibliography` when the output is in another directory,
  also when it lists several files.
  In 4.2, it rewrote `\thebibliography` instead.

- `compile_typst()` and `rasterize_pdf()` create the directory of outputs with page placeholders.

- `compile_typst()` always passes the output to `sr-compile-typst`.
  In 4.2, it omitted the output when it had the same stem as the source,
  e.g. `compile_typst("paper.typ", "paper.svg")`,
  so that the step wrote `paper.pdf` instead of the output it declared.

- All API functions substitute the environment variables in their path arguments
  before they check them or derive the output from them.

- `sr-check-hrefs` has the following fixes:

    - It ignores anchors without `href`, e.g. `<a id="top"></a>`,
      on which it failed with a `KeyError` in 4.2.
    - It accepts a local link to an existing directory.
      A link with a trailing slash, e.g. `docs/`, must be an existing directory.
      In 4.2, it tried to make the directory an input of its step, which StepUp Core rejects,
      and a missing directory made the step wait for a file without the slash.
    - It reports an invalid regular expression or replacement in `subs`
      of its configuration file without a traceback, e.g. `(` or `\9` without a ninth group.
    - Run outside a step, it reports every link to a missing local file.
      In 4.2, it stopped at the first one, with an error about the `inp` argument of `amend()`.

- `check_hrefs()` and `convert_inkscape()` interpret links as URLs:
  they decode percent-encoding, ignore the query and fragment of local links,
  and ignore links with a scheme such as `tel:` or `data:`, protocol-relative links and
  site-root links such as `/assets/x`.
  An image in an SVG file with an absolute path, such as `/home/me/img.png`, is read as a path.
  The file that a link in a PDF file launches or opens is read as a path, not as a URL,
  so an absolute path is checked and `%` or `#` in a file name is kept.
  In 4.2, a link to `my file.pdf` was looked up as `my%20file.pdf`.

- `convert_inkscape()` waits for an SVG file included by its input that another step builds,
  and scans it once it exists.
  It no longer hangs on SVG files that refer to each other,
  and lists an image that is referenced more than once only once.
  In 4.2, `sr-convert-inkscape` failed with a `FileNotFoundError` when an included file was missing.

- `convert_markdown()` handles its CSS files consistently.
  `paths_css` accepts a `pathlib.Path` and more than one file.
  A URL in `paths_css` (`--css`) is rejected,
  because these are local files, while a URL is still accepted in the `css` of the front matter.
  In 4.2, a `pathlib.Path` raised a `TypeError`, several files made `sr-convert-markdown` fail,
  and a URL made the step wait for a file that never exists.

- `sr-convert-markdown` converts an empty Markdown file and accepts empty front matter.
  It reports front matter that is not valid YAML or not a mapping,
  or a `css` that is not a string or a list of strings, without a traceback.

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
  and it made every file in a `<link>` an input, e.g. `<link rel="canonical">`.

- `rasterize_pdf()` gives each page of a PDF output the size of its crop box.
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
