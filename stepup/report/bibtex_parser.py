# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
r"""Minimalistic BibTeX parser, which reads a BibTeX file as a list of `BibtexEntry` objects.

What does not belong to an entry is dropped:

- Text outside entries, including comment lines starting with `%`.
- Comment lines starting with `%` between the fields of an entry,
  which biber accepts, but BibTeX does not.
- `@comment` blocks, e.g. the metadata that JabRef writes.

Values are read with the lexical rules of BibTeX:
braces are always counted, also when escaped as `\{` or `\}`,
and a double quote outside braces ends a quoted value, also when escaped as `\"`.
A concatenation of literal values with `#` is joined into one value.

What cannot be represented is rejected with a `BibtexParseError`:

- `@string` and `@preamble` entries.
- Macros in field values, except for the month abbreviations `jan` to `dec`,
  which BibTeX styles define.
  Other macros, e.g. `journal = jcp`, and concatenations with any macro are rejected.
- A field that appears twice in one entry,
  also when the names differ only in case.
- A `crossref` field, also an empty one,
  because an entry with a `crossref` field is not complete without the entry it refers to.
- A `%` followed by `@` on the same line, or a `@comment` block that contains an `@`,
  because BibTeX reads an entry at the `@`, while biber ignores it.

There is no special handling of LaTeX commands or special characters.
"""

from importlib import resources

import attrs
from lark import Lark, Token, Transformer
from lark.exceptions import LarkError, UnexpectedInput, UnexpectedToken

from stepup.core.exceptions import ReportedError

__all__ = ("BibtexEntry", "BibtexParseError", "format_bibtex", "parse_bibtex")


class BibtexParseError(ReportedError, RuntimeError):
    """The BibTeX input cannot be parsed."""


@attrs.define
class BibtexEntry:
    """A BibTeX entry.

    The fields can be modified in place, but the entry type and key cannot be reassigned.
    """

    etype: str = attrs.field(on_setattr=attrs.setters.frozen)
    """The entry type in lowercase, e.g. `article`."""

    key: str = attrs.field(on_setattr=attrs.setters.frozen)
    """The citation key, e.g. `smith2020`."""

    fields: dict[str, str] = attrs.field(factory=dict)
    """The field values, with lowercase field names as keys."""

    lines: dict[str, int] = attrs.field(factory=dict, eq=False)
    """The line numbers of the fields in the BibTeX file they were read from.

    A field that was not read from a file has no line number.
    This attribute is ignored when entries are compared.
    """

    line: int | None = attrs.field(default=None, eq=False)
    """The line of the `@` that starts the entry in the BibTeX file it was read from.

    It is `None` when the entry was not read from a file.
    This attribute is ignored when entries are compared.
    """


MONTH_MACROS = frozenset(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
)

UNSUPPORTED_ENTRY_TYPES = {
    "string": "Replace every use of the macro by its value in braces, e.g. journal = {...}.",
    "preamble": "Move its contents to the preamble of the LaTeX document.",
}


class BibtexTransformer(Transformer):
    def start(self, items):
        return [x for x in items if isinstance(x, BibtexEntry)]

    def comment(self, items):
        body = items[-1]
        if "@" in body:
            raise BibtexParseError(
                f"The @comment block on line {items[0].line} contains an @. "
                "BibTeX ignores only the text up to that @ and reads an entry from there, "
                "while biber ignores the whole block. "
                "Remove the @ or the block."
            )

    def comment_body(self, items):
        return "".join(items)

    def entry(self, items):
        etype, key, *fields = (item for item in items if not isinstance(item, Token))
        entry = BibtexEntry(etype, key, line=items[0].line)
        for name_token, parts in fields:
            name = name_token.lower()
            if name == "crossref":
                raise BibtexParseError(
                    f"Entry {key} on line {name_token.line} has a field {name_token}, "
                    "which is not supported. "
                    "Copy the fields it inherits from the entry it refers to, "
                    "and remove the crossref field."
                )
            if name in entry.fields:
                raise BibtexParseError(
                    f"Entry {key} has the field {name} twice, "
                    f"on lines {entry.lines[name]} and {name_token.line}. "
                    "Remove one of them, because it is not clear which value is right."
                )
            entry.fields[name] = _join_parts(key, name, parts)
            entry.lines[name] = name_token.line
        return entry

    def entry_type(self, items):
        etype = items[0].lower()
        hint = UNSUPPORTED_ENTRY_TYPES.get(etype)
        if hint is not None:
            raise BibtexParseError(
                f"The @{items[0]} on line {items[0].line} is not supported. {hint}"
            )
        return etype

    def key(self, items):
        return str(items[0])

    def field(self, items):
        # The name is kept as a token, to report its line number.
        return items[0], items[-1]

    def value(self, items):
        # A macro is kept as a token, to be checked once the entry key is known.
        parts = []
        for item in items:
            if not isinstance(item, Token):
                parts.append(item)
            elif item.type == "INT":
                parts.append(str(item))
            elif item.type == "NAME":
                parts.append(item)
        return parts

    def braced_value(self, items):
        return "".join(items[1:-1])

    def quoted_value(self, items):
        return "".join(items[1:-1])

    def nested(self, items):
        return "".join(items)


def _join_parts(key: str, name: str, parts: list[str | Token]) -> str:
    """Return the value of a field, joining the parts of a concatenation with `#`.

    A month macro is replaced by its name in lowercase.

    Raises
    ------
    BibtexParseError
        When a part is a macro other than a month abbreviation,
        or when a concatenation contains a macro.
    """
    macros = [part for part in parts if isinstance(part, Token)]
    if len(macros) == 0:
        return "".join(parts)
    macro = macros[0]
    if len(parts) > 1:
        raise BibtexParseError(
            f"Entry {key} on line {macro.line} has a field {name} "
            f"that concatenates the BibTeX macro {macro} with other parts. "
            "Macros cannot be expanded, so write the value of the field in braces, "
            f"e.g. {name} = {{...}}."
        )
    month = macro.lower()
    if name == "month" and month in MONTH_MACROS:
        return month
    raise BibtexParseError(
        f"Entry {key} on line {macro.line} has a field {name} = {macro} with a BibTeX macro, "
        "which is only supported for the months jan to dec. "
        f"Write the value of the field in braces, e.g. {name} = {{...}}."
    )


def _check_comment(token: Token) -> Token:
    """Reject a comment line that contains an `@`."""
    if "@" in token:
        raise BibtexParseError(
            f"Line {token.line} contains a % followed by an @. "
            "BibTeX has no comments and reads an entry from the @, "
            "while biber ignores the rest of the line. "
            "Remove the line or the @."
        )
    return token


PARSER = Lark(
    resources.files(__package__).joinpath("bibtex.lark").read_text(encoding="utf-8"),
    start="start",
    parser="lalr",
    lexer="contextual",
    lexer_callbacks={"COMMENT": _check_comment},
    transformer=BibtexTransformer(),
)


def parse_bibtex(text: str) -> list[BibtexEntry]:
    """Parse BibTeX entries.

    Parameters
    ----------
    text
        The contents of a BibTeX file.

    Returns
    -------
    entries
        The entries in the order of the text, with their line numbers and those of their fields.

    Raises
    ------
    BibtexParseError
        When the text is not valid BibTeX,
        or when it contains something that cannot be represented, see the module docstring.
    """
    try:
        return PARSER.parse(text)
    except UnexpectedToken as e:
        if e.token.type != "$END":
            raise BibtexParseError(_describe_unexpected(e, text)) from e
        # The @ of the unfinished entry or @comment is still on the value stack.
        starts = [
            token.line
            for token in e.state.value_stack
            if isinstance(token, Token) and token.type == "AT"
        ]
        where = f" on line {starts[-1]}" if len(starts) > 0 else ""
        raise BibtexParseError(
            f"The BibTeX input ends inside the entry that starts{where}. "
            "Check that the braces are balanced, also the escaped ones like \\{, "
            "which BibTeX counts too, and that the entry is closed."
        ) from e
    except UnexpectedInput as e:
        raise BibtexParseError(_describe_unexpected(e, text)) from e
    except LarkError as e:
        raise BibtexParseError(str(e)) from e


def _describe_unexpected(e: UnexpectedInput, text: str) -> str:
    """Describe a syntax error with its location and context."""
    return (
        f"Unexpected input in BibTeX on line {e.line}, column {e.column}:\n\n"
        f"{e.get_context(text).rstrip()}\n\n"
        "Common causes are a missing comma between fields, "
        "unbalanced braces (BibTeX also counts escaped braces like \\{), "
        'and a \\" in a quoted value, which BibTeX reads as the end of the value. '
        'Write an escaped double quote in braces, e.g. {\\"o}.'
    )


def format_bibtex(entries: list[BibtexEntry], indent: str = " ") -> str:
    """Format BibTeX entries as text.

    Every value is written in braces,
    except for a field `month` with the value `jan` to `dec`, which is written as a macro.
    """
    out = []
    for entry in entries:
        out.append(f"@{entry.etype}{{{entry.key}")
        for name, value in sorted(entry.fields.items()):
            if name == "month" and value in MONTH_MACROS:
                out.append(f",\n{indent}{name} = {value}")
            else:
                out.append(f",\n{indent}{name} = {{{value}}}")
        out.append("\n}\n")
        out.append("\n")
    if out:
        out.pop()  # remove last extra newline
    return "".join(out)
