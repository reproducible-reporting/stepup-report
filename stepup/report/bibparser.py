# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Minimalistic bibtex parser.

Known limitations (by design) to keep things simple:

- No support for @preamble entries.
- No support for string concatenation with #.
- No support for string definitions with @string.
- No support for macros in field values, except for the month abbreviations `jan` to `dec`,
  which BibTeX styles define.
  Other macros, e.g. `journal = jcp`, are rejected.
- No support for comments with @comment.
- A field that appears twice in one entry is rejected,
  also when the names differ only in case.
- No special handling of LaTeX commands or special characters.
- Overwrites fields __KEY__ and __ETYPE__ if present in the BibTeX entry.
"""

from importlib import resources

from lark import Lark, Token, Transformer
from lark.exceptions import LarkError

from stepup.core.exceptions import ReportedError

__all__ = ("BibtexParseError", "format_bib", "parse_bib")


class BibtexParseError(ReportedError, RuntimeError):
    """The BibTeX input cannot be parsed."""


MONTH_MACROS = frozenset(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
)


class BibTransformer(Transformer):
    def start(self, items):
        return [x for x in items if isinstance(x, dict)]

    def entry(self, items):
        items = [item for item in items if not isinstance(item, Token)]
        etype, key, fields = items
        entry = {}
        lines = {}
        for name_token, value in fields:
            name = name_token.lower()
            if name in entry:
                raise BibtexParseError(
                    f"Entry {key} has the field {name} twice, "
                    f"on lines {lines[name]} and {name_token.line}. "
                    "Remove one of them, because it is not clear which value is right."
                )
            entry[name] = _expand_macro(key, name, value)
            lines[name] = name_token.line
        entry["__ETYPE__"] = str(etype)
        entry["__KEY__"] = str(key)
        return entry

    def entry_type(self, items):
        return str(items[0]).lower()

    def key(self, items):
        return str(items[0])

    def field_list(self, items):
        # The grammar is left-recursive: items holds the preceding fields as a list and one field.
        fields = []
        for item in items:
            if isinstance(item, list):
                fields.extend(item)
            elif isinstance(item, tuple):
                fields.append(item)
        return fields

    def field(self, items):
        # The name is kept as a token, to report its line number.
        return items[0], items[-1]

    def value(self, items):
        result = items[0]
        if isinstance(result, Token):
            # A macro is kept as a token, to be checked once the entry key is known.
            return result if result.type == "NAME" else str(result)
        if result[0] == "{" and result[-1] == "}":
            return result[1:-1]
        if result[0] == '"' and result[-1] == '"':
            return result[1:-1]
        return result

    def braced_text(self, items):
        return "".join(str(x) for x in items)

    def quoted_text(self, items):
        return "".join(str(x) for x in items)


def _expand_macro(key: str, name: str, value: str | Token) -> str:
    """Return the value of a field, replacing a month macro by its name in lowercase.

    Raises
    ------
    BibtexParseError
        When the value is a macro other than a month abbreviation.
    """
    if not isinstance(value, Token):
        return value
    month = value.lower()
    if name == "month" and month in MONTH_MACROS:
        return month
    raise BibtexParseError(
        f"Entry {key} on line {value.line} has a field {name} = {value} with a BibTeX macro, "
        "which is only supported for the months jan to dec. "
        f"Write the value of the field in braces, e.g. {name} = {{...}}."
    )


PARSER = Lark(
    resources.files(__package__).joinpath("bibtex.lark").read_text(encoding="utf-8"),
    start="start",
    parser="lalr",
    lexer="contextual",
    # strict=True,
    # debug=True,
    transformer=BibTransformer(),
)


def parse_bib(text: str) -> list[dict]:
    try:
        return PARSER.parse(text)
    except LarkError as e:
        raise BibtexParseError(str(e)) from e


def format_bib(entries: list[dict], indent: str = " ") -> str:
    """Format BibTeX entries as text.

    Every value is written in braces,
    except for a field `month` with the value `jan` to `dec`, which is written as a macro.
    """
    out = []
    for entry in entries:
        out.append(f"@{entry['__ETYPE__']}{{{entry['__KEY__']}")
        for key, value in sorted(entry.items()):
            if key in ("__ETYPE__", "__KEY__"):
                continue
            if key == "month" and value in MONTH_MACROS:
                out.append(f",\n{indent}{key} = {value}")
            else:
                out.append(f",\n{indent}{key} = {{{value}}}")
        out.append("\n}\n")
        out.append("\n")
    if out:
        out.pop()  # remove last extra newline
    return "".join(out)
