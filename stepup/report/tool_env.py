# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Environment variables of external programs that can change their output.

A step that runs one of these programs depends on its variables,
so the step is executed again when one of them changes, also when it is set or unset.
Variables that only affect caches, network access, terminal colors, debugging or the locale
are left out, because they do not change the output, or because they change too often.

Installed fonts are not detected as inputs of a step,
so a modified font file does not cause the step to be executed again.
"""

__all__ = (
    "BIBTEX_ENV_VARS",
    "FONTCONFIG_ENV_VARS",
    "INKSCAPE_ENV_VARS",
    "LATEX_ENV_VARS",
    "TECTONIC_ENV_VARS",
    "TYPST_ENV_VARS",
    "WEASYPRINT_ENV_VARS",
)


BIBTEX_ENV_VARS = (
    "BIBINPUTS",
    "BSTINPUTS",
    "TEXMF",
    "TEXMFCNF",
    "TEXMFHOME",
)
"""The variables of BibTeX.

They cover `bibtex`, `bibtex8` and `bibtexu`, as of TeX Live 2026.
This list only contains the search paths of databases and styles and the locations of the TeX trees.
"""

FONTCONFIG_ENV_VARS = (
    "FONTCONFIG_FILE",
    "FONTCONFIG_PATH",
    "FONTCONFIG_SYSROOT",
    "XDG_CONFIG_HOME",
    "XDG_DATA_HOME",
)
"""The variables of fontconfig, which locates the installed fonts for most programs in this module.

They select the configuration files of fontconfig and the directories of the user's fonts,
as of fontconfig 2.18.
"""

INKSCAPE_ENV_VARS = (
    *FONTCONFIG_ENV_VARS,
    "INKSCAPE_DATADIR",
    "INKSCAPE_PROFILE_DIR",
    "SOURCE_DATE_EPOCH",
)
"""The variables of Inkscape.

As of Inkscape 1.4.4, the profile directory holds the preferences and the user's fonts.
Its default location is in `XDG_CONFIG_HOME`.
"""

LATEX_ENV_VARS = (
    *FONTCONFIG_ENV_VARS,
    "ENCFONTS",
    "FORCE_SOURCE_DATE",
    "LUAINPUTS",
    "OPENTYPEFONTS",
    "OSFONTDIR",
    "SOURCE_DATE_EPOCH",
    "T1FONTS",
    "TEXFONTMAPS",
    "TEXINPUTS",
    "TEXMF",
    "TEXMFCNF",
    "TEXMFHOME",
    "TFMFONTS",
    "TTFONTS",
    "VFFONTS",
    "shell_escape",
)
"""The variables of the TeX engines.

They cover pdfLaTeX, XeLaTeX and LuaLaTeX, as of TeX Live 2026.
Any variable of `texmf.cnf` can be overridden with an environment variable of the same name.
This list only contains the dates, the search paths of sources and fonts,
the locations of the TeX trees and `shell_escape`.
"""

TECTONIC_ENV_VARS = (
    *FONTCONFIG_ENV_VARS,
    "SOURCE_DATE_EPOCH",
    "TECTONIC_UNTRUSTED_MODE",
)
"""The variables of Tectonic.

As of Tectonic 0.17, the search paths of TeX Live, e.g. `TEXINPUTS`, are ignored.
"""

TYPST_ENV_VARS = (
    "FONTCONFIG_FILE",
    "SOURCE_DATE_EPOCH",
    "TYPST_FEATURES",
    "TYPST_FONT_PATHS",
    "TYPST_IGNORE_EMBEDDED_FONTS",
    "TYPST_IGNORE_SYSTEM_FONTS",
    "TYPST_PACKAGE_PATH",
    "TYPST_ROOT",
    "XDG_DATA_HOME",
)
"""The variables of Typst.

They are selected from the variables that `typst info` lists, as of Typst 0.15.1.
Typst finds the installed fonts without fontconfig, but it reads its main configuration file.
`XDG_DATA_HOME` contains the default location of the local packages.
"""

WEASYPRINT_ENV_VARS = FONTCONFIG_ENV_VARS
"""The variables of WeasyPrint.

As of WeasyPrint 70.0, `SOURCE_DATE_EPOCH` has no effect, because the output contains no dates
unless the HTML file sets them.
"""
