# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.report.latex_log."""

import pytest
from report_common import local_file

from stepup.report.latex_log import (
    DEFAULT_MESSAGE,
    MESSAGE_SUFFIX,
    ErrorInfo,
    parse_latex_log,
)

# The logs below are excerpts of logs written by pdfLaTeX of TeX Live 2026, unless noted otherwise,
# with the options `-recorder -interaction=errorstopmode -file-line-error`,
# the variable `max_print_line=2147483647` and no standard input.
# Trailing whitespace is removed, which `parse_latex_log()` ignores.

LOG_MAIN = r"""
LaTeX Font Info:    Checking defaults for U/cmr/m/n on input line 2.
LaTeX Font Info:    ... okay on input line 2.
./main.tex:4: Undefined control sequence.
l.4 \foo

?
./main.tex:4: Emergency stop.
l.4

End of file on the terminal!


Here is how much of TeX's memory you used:
"""

# The path of the input file contains a space and a non-ASCII character,
# and the error line is longer than the default `max_print_line`.
SRC_INPUT = (
    "./my chapters/verzeichnis_mit_ümlauten_und_einem_ziemlich_langen_namen"
    "_damit_die_zeile_umbricht/ch.tex"
)

LOG_INPUT = rf"""
LaTeX Font Info:    Checking defaults for U/cmr/m/n on input line 2.
LaTeX Font Info:    ... okay on input line 2.
({SRC_INPUT}
{SRC_INPUT}:2: Undefined control sequence.
l.2 \foo

?
{SRC_INPUT}:2: Emergency stop.
l.2

End of file on the terminal!
"""

# `\PackageError` in a local package.
LOG_PACKAGE = r"""
\bibindent=\dimen150
) (./mypkg.sty
Package: mypkg


./mypkg.sty:2: Package mypkg Error: Something is wrong.

See the mypkg package documentation for explanation.
Type  H <return>  for immediate help.
 ...

l.2 ...geError{mypkg}{Something is wrong}{Fix it.}

?
./mypkg.sty:2: Emergency stop.
 ...

l.2 ...geError{mypkg}{Something is wrong}{Fix it.}

Fix it.
"""

# LaTeX writes a missing file as plain text, starting with `!`.
LOG_MISSING = r"""
\bibindent=\dimen150
)

! LaTeX Error: File `doesnotexist.sty' not found.

Type X to quit or <RETURN> to proceed,
or enter new name. (Default extension: sty)

Enter file name:
./main.tex:3: Emergency stop.
<read *>

l.3 \begin
          {document}^^M
End of file on the terminal!
"""

# A source without `\end{document}`, after which no file is open.
LOG_NO_FILE = r"""
LaTeX Font Info:    ... okay on input line 2.
)
*
! Emergency stop.
<*>

End of file on the terminal!
"""

# The context of the error is followed by the prompt of TeX, without an empty line.
LOG_PROMPT = r"""
LaTeX Font Info:    ... okay on input line 2.
./main.tex:3: Missing $ inserted.
<inserted text>
                $
l.3 x^
      2
?
./main.tex:3: Emergency stop.
<inserted text>
                $
l.3 x^
      2
End of file on the terminal!
"""

# Constructed: a path with a drive letter.
LOG_WINDOWS = r"""
(C:/Users/me/my doc/main.tex
C:/Users/me/my doc/main.tex:7: Undefined control sequence.
l.7 \foo

"""

# Constructed: a message that contains a colon after digits.
LOG_COLON = r"""
./main.tex:3: Package clock Error: Invalid time 10:30: use 24-hour format.

l.3 \settime{10:30}

"""

# An overfull box whose typeset text contains a colon after digits,
# which looks like an error with a font selector as the source file.
LOG_BOX = r"""
LaTeX Font Info:    ... okay on input line 2.

Overfull \hbox (213.5394pt too wide) detected at line 3
\OT1/cmr/m/n/10 The meeting starts at 10:30: please be on time, everyone of you.
 []

./main.tex:5: Undefined control sequence.
l.5 \undefinedmacro

?
./main.tex:5: Emergency stop.
l.5

End of file on the terminal!
"""

# Constructed: text that looks like an error outside a box warning,
# with a source that is neither a path written by TeX nor an existing file.
LOG_NOT_SOURCE = r"""
Some text at 10:30: written by a package.
./main.tex:6: Undefined control sequence.
l.6 \foo

"""

LOG_NO_ERROR = r"""
not so much
"""


@pytest.mark.parametrize(
    ("log", "src", "line", "message"),
    [
        (LOG_MAIN, "./main.tex", 4, "./main.tex:4: Undefined control sequence.\nl.4 \\foo"),
        (
            LOG_INPUT,
            SRC_INPUT,
            2,
            f"{SRC_INPUT}:2: Undefined control sequence.\nl.2 \\foo",
        ),
        (
            LOG_PACKAGE,
            "./mypkg.sty",
            2,
            "./mypkg.sty:2: Package mypkg Error: Something is wrong.\n\n"
            "l.2 ...geError{mypkg}{Something is wrong}{Fix it.}",
        ),
        (
            LOG_MISSING,
            "./main.tex",
            3,
            "! LaTeX Error: File `doesnotexist.sty' not found.\n\n"
            "l.3 \\begin\n          {document}^^M",
        ),
        (LOG_NO_FILE, None, None, "! Emergency stop.\n<*>"),
        (
            LOG_PROMPT,
            "./main.tex",
            3,
            "./main.tex:3: Missing $ inserted.\n<inserted text>\n                $\n"
            "l.3 x^\n      2",
        ),
        (
            LOG_WINDOWS,
            "C:/Users/me/my doc/main.tex",
            7,
            "C:/Users/me/my doc/main.tex:7: Undefined control sequence.\nl.7 \\foo",
        ),
        (
            LOG_COLON,
            "./main.tex",
            3,
            "./main.tex:3: Package clock Error: Invalid time 10:30: use 24-hour format.\n\n"
            "l.3 \\settime{10:30}",
        ),
        (
            LOG_BOX,
            "./main.tex",
            5,
            "./main.tex:5: Undefined control sequence.\nl.5 \\undefinedmacro",
        ),
        (LOG_NOT_SOURCE, "./main.tex", 6, "./main.tex:6: Undefined control sequence.\nl.6 \\foo"),
    ],
)
def test_parse_latex_log(tmpdir, log: str, src: str | None, line: int | None, message: str):
    with local_file(log, "main.log", tmpdir):
        error_info = parse_latex_log("main.log")
    assert error_info.program == "LaTeX"
    assert error_info.src == src
    assert error_info.line == line
    assert error_info.message == message + "\n" + MESSAGE_SUFFIX.format(path="main.log")


# Constructed: a source path without `./`, as found through `TEXINPUTS`.
LOG_SEARCH_PATH = r"""
(chapters/ch.tex
chapters/ch.tex:2: Undefined control sequence.
l.2 \foo

"""


def test_parse_latex_log_existing_source(tmpdir):
    # The log file is not in the current directory, to test that the source is found relative to it.
    workdir = tmpdir.mkdir("build")
    workdir.join("main.log").write_text(LOG_SEARCH_PATH, encoding="utf-8")
    workdir.mkdir("chapters").join("ch.tex").write_text("", encoding="utf-8")
    error_info = parse_latex_log(str(workdir.join("main.log")))
    assert error_info.src == "chapters/ch.tex"
    assert error_info.line == 2


def test_parse_latex_log_missing_source(tmpdir):
    with local_file(LOG_SEARCH_PATH, "main.log", tmpdir):
        error_info = parse_latex_log("main.log")
    assert error_info.src is None
    assert error_info.line is None
    assert error_info.message == DEFAULT_MESSAGE.format(path="main.log")


def test_parse_latex_log_no_error(tmpdir):
    with local_file(LOG_NO_ERROR, "main.log", tmpdir):
        error_info = parse_latex_log("main.log")
    assert error_info.program == "LaTeX"
    assert error_info.src is None
    assert error_info.line is None
    assert error_info.message == DEFAULT_MESSAGE.format(path="main.log")


# The legacy logs below were written without `-file-line-error`, by TeX Live 2022 and 2023.
# Only the message can be isolated from them.

LEGACY_LOG_ITEM = r"""
LaTeX Font Info:    Font shape `T1/mdput/m/sl' will be
(Font)              scaled to size 11.28003pt on input line 24.
[1

] (./kwart_cirkelboog_e/divergent.inc.tex

! LaTeX Error: Something's wrong--perhaps a missing \item.

See the LaTeX manual or LaTeX Companion for explanation.
Type  H <return>  for immediate help.
 ...

l.2 \item E
           lektrisch veld opgewekt door continue ladingsverdeling: $\vec{E} ...

Try typing  <return>  to proceed.
If that doesn't work, type  X <return>  to quit.

LaTeX Font Info:    Font shape `OML/mdput/b/n' will be
(Font)              scaled to size 11.28003pt on input line 2.
LaTeX Font Info:    Font shape `OML/mdput/b/n' will be
(Font)              scaled to size 7.52002pt on input line 2.
"""

LEGACY_LOG_ITEM_MESSAGE = r"""
! LaTeX Error: Something's wrong--perhaps a missing \item.

l.2 \item E
           lektrisch veld opgewekt door continue ladingsverdeling: $\vec{E} ...
"""

LEGACY_LOG_MATH = r"""
**foo
] (./review.tex

(/usr/share/texlive/texmf-dist/tex/latex/mathdesign/mdttfont.def
)

Package hyperref Info: Link coloring ON on input line 29.
(./review.out) (./review.out)
\@outlinefile=\write4
\openout4 = `review.out'.

! Missing $ inserted.
<inserted text>
                $
l.116 \end{gather*}

I've inserted a begin-math/end-math symbol since I think
you left one out. Proceed, with fingers crossed.

LaTeX Font Info:    Font shape `T1/mdput/m/n' will be
(Font)              scaled to size 4.70001pt on input line 116.
! Extra }, or forgotten $.
<template> }
            }\savetaglength@ \endtemplate
l.116 \end{gather*}

I've deleted a group-closing symbol because it seems to be
spurious, as in `$x}$'. But perhaps the } is legitimate and
you forgot something else, as in `\hbox{$x}'. In such cases
the way to recover is to insert both the forgotten and the
deleted material, e.g., by typing `I$}'.

! Extra }, or forgotten $.
<template> }}
             \savetaglength@ \endtemplate
l.116 \end{gather*}

I've deleted a group-closing symbol because it seems to be
spurious, as in `$x}$'. But perhaps the } is legitimate and
you forgot something else, as in `\hbox{$x}'. In such cases
the way to recover is to insert both the forgotten and the
deleted material, e.g., by typing `I$}'.

! Missing $ inserted.
<inserted text>
                $
l.116 \end{gather*}

I've inserted a begin-math/end-math symbol since I think
you left one out. Proceed, with fingers crossed.
"""

LEGACY_LOG_MATH_MESSAGE = r"""
! Missing $ inserted.
<inserted text>
                $
l.116 \end{gather*}
"""

LEGACY_LOG_PICTURE = r"""
This is XeTeX, Version 3.141592653-2.6-0.999995 (TeX Live 2023)
(preloaded format=xelatex 2023.12.26)  14 JAN 2024 10:12
entering extended mode
 restricted \write18 enabled.
 %&-line parsing enabled.
**questions
(./questions.tex
LaTeX2e <2022-11-01> patch level 1
L3 programming layer <2023-02-22>
(/usr/share/texlive/texmf-dist/tex/latex/base/article.cls
Document Class: article 2022/07/02 v1.4n Standard LaTeX document class
(/usr/share/texlive/texmf-dist/tex/latex/base/size12.clo
File: size12.clo 2022/07/02 v1.4n Standard LaTeX file (size option)
))

LaTeX Warning: File `20.png' not found on input line 549.

! Unable to load picture or PDF file '20.png'.
<to be read again>
                   }
l.549     \answergrid

?
! Emergency stop.
<to be read again>
"""

LEGACY_LOG_PICTURE_MESSAGE = r"""
! Unable to load picture or PDF file '20.png'.
<to be read again>
                   }
l.549     \answergrid
"""


@pytest.mark.parametrize(
    ("log", "message"),
    [
        (LEGACY_LOG_ITEM, LEGACY_LOG_ITEM_MESSAGE),
        (LEGACY_LOG_MATH, LEGACY_LOG_MATH_MESSAGE),
        (LEGACY_LOG_PICTURE, LEGACY_LOG_PICTURE_MESSAGE),
    ],
)
def test_parse_latex_log_legacy(tmpdir, log: str, message: str):
    with local_file(log, "main.log", tmpdir):
        error_info = parse_latex_log("main.log")
    assert error_info.src is None
    assert error_info.line is None
    assert error_info.message == message.strip() + "\n" + MESSAGE_SUFFIX.format(path="main.log")


@pytest.mark.parametrize(
    ("src", "line", "header"),
    [
        ("./main.tex", 4, "LaTeX error in ./main.tex:4, see main.log:"),
        ("./main.tex", None, "LaTeX error in ./main.tex, see main.log:"),
        (None, None, "LaTeX error, see main.log:"),
    ],
)
def test_describe(src: str | None, line: int | None, header: str):
    error_info = ErrorInfo("LaTeX", src, line, message="! Some error.\n")
    assert error_info.describe("main.log") == f"{header}\n! Some error."
