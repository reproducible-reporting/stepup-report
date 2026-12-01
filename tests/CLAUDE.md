<!--
SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
SPDX-License-Identifier: LGPL-3.0-or-later
-->

# Test Structure

The test suite uses the test infrastructure of StepUp Core.
[Testing an Extension](https://reproducible-reporting.github.io/stepup-core/extending/testing/)
describes it completely,
including how to write an integration example and how to regenerate its expected outputs.
With a checkout of StepUp Core next to this repository,
the same page is `../stepup-core/docs/extending/testing.md`,
relative to the root of this repository.
This file only adds what is specific to StepUp Report.

## External Programs

The examples that need TeX Live, Tectonic or Typst only run
when `has_texlive_2026()`, `has_tectonic_0_17_x()` or `has_typst_0_15()`
in `tests/test_examples.py` finds the version for which the expected outputs were made,
because the outputs of these programs change between versions.
Moving to another version of such a program
means updating its check and regenerating the expected outputs of its examples together.
