---
title: A Build Tool for Scientific Writing
description: >-
  StepUp Report is a StepUp extension that builds scientific documents
  from LaTeX, Typst and Markdown sources, figures, PDF files and BibTeX databases.
---

<!--
SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
SPDX-License-Identifier: CC-BY-SA-4.0
-->

# StepUp Report: A Build Tool for Scientific Writing

<!-- snipwise.md BEGIN abstract -->
StepUp Report is an extension of the
[StepUp Core](https://reproducible-reporting.github.io/stepup-core/) build tool
for writing reproducible reports.
It compiles LaTeX, Typst and Markdown sources,
converts figures with Inkscape,
post-processes PDF files,
and cleans up BibTeX databases.
StepUp Core tracks the inputs and outputs of each step,
so only the steps affected by a change are rerun.
StepUp Report is part of
[Reproducible Reporting](https://github.com/reproducible-reporting).
<!-- snipwise.md END abstract -->

!!! tip "Moving from StepUp RepRep 4.2"

    StepUp Report officially replaces the scientific writing features of
    [StepUp RepRep 4.2](https://reproducible-reporting.github.io/stepup-reprep/):
    the PDF tools, the LaTeX, Tectonic and Typst steps,
    the BibTeX cleanup, the conversions with Inkscape, Markdown and WeasyPrint,
    the hyperlink check and Unplot,
    see the [API reference](reference/stepup.report.api.md).
    The other features of StepUp RepRep are replaced by
    [StepUp Data](https://reproducible-reporting.github.io/stepup-data/)
    and [StepUp Notebook](https://reproducible-reporting.github.io/stepup-notebook/).
    The [changelog](changelog.md) lists all changes relative to StepUp RepRep 4.2.
