# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
r"""Split BibTeX name lists and names into their parts, following the rules of BibTeX.

A name list, e.g. the value of an `author` field, is split with `split_names()`,
and each name is split into its First, von, Last and Jr parts with `split_name()`.
The rules are those of `format.name$` in BibTeX 0.99,
as described in ["Tame the BeaST" by Nicolas Markey](https://ctan.org/tex-archive/documentation/bibtex/tamethebeast):

- Names in a list are separated by the word `and`, in any case,
  surrounded by whitespace and outside braces.
- A name has one of three forms:
  `First von Last`, `von Last, First` or `von Last, Jr, First`.
  Commas inside braces do not count, e.g. in `{Barnes, Noble and Co.}`.
- The words of a name are separated by whitespace, `~` or `-` outside braces.
  A brace group counts as one word with the text around it, e.g. `{van der Waals}`.
- The von part consists of the words that start with a lowercase letter,
  except that the Last part always contains at least one word.
  In the form without commas, the von part runs from the first to the last lowercase word,
  and the First part consists of the words before it.
  Without a von part, the Last part also contains the words joined to its first word
  by a separator that starts with `-`,
  e.g. `Smith-Jones` in `John Smith-Jones` and in `John Smith- Jones`,
  but not in `John Smith -Jones`.
- The case of a word is that of its first letter outside braces.
  A brace group at the start of a special character, e.g. `{\"O}`,
  takes the case of the letter it represents, or has no case when it contains no letter.
  Other brace groups are skipped.
  A word without a case never belongs to the von part.

The known deviations from BibTeX 0.99 are:

- Letters outside ASCII, e.g. `Ö`, have a case, as in biber and Typst.
  BibTeX 0.99e takes the case of a word from its first ASCII letter instead,
  e.g. it reads `Ángel` as lowercase and puts it in the von part of `Ángel Martín`.
- A name with more than two commas outside braces is rejected with a `BibtexNameError`,
  because such a name is usually a mistake.
  BibTeX reports an error but still splits the name.
  The same holds for a name that ends with a comma outside braces, e.g. `Smith, John,`,
  which BibTeX splits as if the comma were absent.
"""

import re

import attrs

from stepup.core.exceptions import ReportedError

__all__ = ("BibtexName", "BibtexNameError", "normalize_name", "split_name", "split_names")


class BibtexNameError(ReportedError, ValueError):
    """A name cannot be split into its parts."""


@attrs.define(frozen=True)
class BibtexName:
    """The parts of a name as recognized by BibTeX.

    Every part is a substring of the name, with the separators between its words unchanged,
    or an empty string when the part is absent.
    """

    first: str = ""
    """The given names, e.g. `Johannes Diderik`."""

    von: str = ""
    """The lowercase particles before the last name, e.g. `van der`."""

    last: str = ""
    """The last name, e.g. `Waals`."""

    jr: str = ""
    """The suffix after the last name, e.g. `Jr.` or `III`."""


AND_PATTERN = re.compile(r"\s+and\s+", re.IGNORECASE)

WORD_SEPARATORS = frozenset(" \t\n\r\f\v~-")

# Special characters whose case follows from the command name, e.g. `\AA` or `\ss`.
SPECIAL_LETTER_COMMANDS = frozenset(
    ["OE", "oe", "AE", "ae", "AA", "aa", "O", "o", "L", "l", "i", "j", "ss"]
)


def split_names(names: str) -> list[str]:
    """Split a BibTeX name list into names.

    Parameters
    ----------
    names
        The field value, e.g. of `author` or `editor`, without the outer braces or quotes.

    Returns
    -------
    names
        The names, without the surrounding whitespace.
        An empty list is returned when `names` contains only whitespace.
    """
    if names.strip() == "":
        return []
    depths = _brace_depths(names)
    result = []
    begin = 0
    for match in AND_PATTERN.finditer(names):
        if depths[match.start()] == 0:
            result.append(names[begin : match.start()].strip())
            begin = match.end()
    result.append(names[begin:].strip())
    return result


def split_name(name: str) -> BibtexName:
    """Split a single name into its First, von, Last and Jr parts.

    Parameters
    ----------
    name
        One name from a name list, as returned by `split_names()`.

    Returns
    -------
    parts
        The parts of the name.

    Raises
    ------
    BibtexNameError
        When the name contains more than two commas outside braces,
        or ends with a comma outside braces.
    """
    parts = _split_commas(name.strip())
    if len(parts) > 1 and len(_split_words(parts[-1])) == 0:
        raise BibtexNameError(
            f"The name '{name}' ends with a comma. "
            "Remove it, or put a comma that is part of the name in braces."
        )
    if len(parts) > 3:
        raise BibtexNameError(
            f"Too many commas in the name '{name}'. Put a comma that is part of the name in braces."
        )
    if len(parts) == 1:
        words = _split_words(parts[0])
        lowercase = [_word_case(word) == "lower" for word, _ in words[:-1]]
        if any(lowercase):
            von_begin = lowercase.index(True)
            von_end = len(lowercase) - lowercase[::-1].index(True)
        else:
            von_begin = max(len(words) - 1, 0)
            while von_begin > 0 and words[von_begin - 1][1].startswith("-"):
                von_begin -= 1
            von_end = von_begin
        return BibtexName(
            first=_join_words(words[:von_begin]),
            von=_join_words(words[von_begin:von_end]),
            last=_join_words(words[von_end:]),
        )
    words = _split_words(parts[0])
    lowercase = [_word_case(word) == "lower" for word, _ in words[:-1]]
    von_end = len(lowercase) - lowercase[::-1].index(True) if any(lowercase) else 0
    return BibtexName(
        first=parts[-1],
        von=_join_words(words[:von_end]),
        last=_join_words(words[von_end:]),
        jr=parts[1] if len(parts) == 3 else "",
    )


def normalize_name(name: str) -> str:
    """Rewrite a single name in the normalized form `von Last, Jr, First`.

    The normalized name splits into the same parts as the original,
    apart from the separators between words:
    whitespace is reduced to a single space, `~` and `-` are kept,
    and separators at the start or end of a part are dropped.
    The parts are written as follows:

    - `von Last, First` when there is no Jr part, e.g. `van der Waals, Johannes Diderik`.
    - `von Last, Jr, First` with a Jr part, e.g. `Ford, Jr., Henry`.
    - `von Last` without a First part, e.g. `Aristotle` or `{World Health Organization}`.

    Parameters
    ----------
    name
        One name from a name list, as returned by `split_names()`.

    Returns
    -------
    normalized
        The name in the normalized form.
        Applying this function to it again gives the same result.

    Raises
    ------
    BibtexNameError
        When the name contains more than two commas outside braces,
        ends with a comma outside braces, or has no Last part.
    """
    parts = split_name(name)
    first, von, last, jr = (
        _normalize_separators(part) for part in (parts.first, parts.von, parts.last, parts.jr)
    )
    if last == "":
        raise BibtexNameError(f"The name '{name}' has no last name.")
    head = last if von == "" else f"{von} {last}"
    if first == "":
        # A name with commas always has a First part, because it does not end with a comma.
        # Without commas, a name has no First part only when it starts with the von part
        # or consists of the Last part alone, so `head` is split in the same way.
        return head
    if jr != "":
        return f"{head}, {jr}, {first}"
    return f"{head}, {first}"


def _normalize_separators(part: str) -> str:
    """Reduce whitespace between the words of a part to one space, and drop outer separators."""
    words = _split_words(part)
    if len(words) == 0:
        return ""
    result = []
    for word, sep in words[:-1]:
        result.append(word)
        result.append("".join(char for char in sep if not char.isspace()) or " ")
    result.append(words[-1][0])
    return "".join(result)


def _brace_depths(text: str) -> list[int]:
    """Return the brace depth at each character, counting every brace like BibTeX does.

    An opening brace has the depth of the text before it,
    and a closing brace has the depth of the text inside it.
    """
    depths = []
    depth = 0
    for char in text:
        if char == "{":
            depths.append(depth)
            depth += 1
        elif char == "}":
            depths.append(depth)
            depth -= 1
        else:
            depths.append(depth)
    return depths


def _split_commas(name: str) -> list[str]:
    """Split a name at the commas outside braces, and strip the whitespace around each part."""
    depths = _brace_depths(name)
    parts = []
    begin = 0
    for pos, char in enumerate(name):
        if char == "," and depths[pos] == 0:
            parts.append(name[begin:pos].strip())
            begin = pos + 1
    parts.append(name[begin:].strip())
    return parts


def _split_words(part: str) -> list[tuple[str, str]]:
    """Split a part of a name into words, each with the separator that follows it.

    The separator of the last word is an empty string.
    """
    depths = _brace_depths(part)
    words = []
    word_begin = None
    sep_begin = None
    for pos, char in enumerate(part):
        if char in WORD_SEPARATORS and depths[pos] == 0:
            if word_begin is not None:
                sep_begin = pos
                words.append([part[word_begin:pos], ""])
                word_begin = None
        elif word_begin is None:
            if words:
                words[-1][1] = part[sep_begin:pos]
            word_begin = pos
    if word_begin is not None:
        words.append([part[word_begin:], ""])
    return [tuple(word) for word in words]


def _join_words(words: list[tuple[str, str]]) -> str:
    """Join words with their separators, without the separator after the last word."""
    if len(words) == 0:
        return ""
    return "".join(word + sep for word, sep in words[:-1]) + words[-1][0]


def _word_case(word: str) -> str | None:
    """Return the case of a word, `"upper"` or `"lower"`, or `None` when it has no case."""
    depth = 0
    pos = 0
    while pos < len(word):
        char = word[pos]
        if char == "{":
            if depth == 0 and word.startswith("{\\", pos):
                return _special_case(word[pos + 1 :])
            depth += 1
        elif char == "}":
            depth -= 1
        elif depth == 0 and (char.isupper() or char.islower()):
            return "upper" if char.isupper() else "lower"
        pos += 1
    return None


def _special_case(text: str) -> str | None:
    r"""Return the case of the special character at the start of `text`, e.g. `\"O}`."""
    match = re.match(r"\\([a-zA-Z]+|.)", text)
    if match is None:
        return None
    if match.group(1) in SPECIAL_LETTER_COMMANDS:
        return "upper" if match.group(1)[0].isupper() else "lower"
    depth = 1
    for char in text[match.end() :]:
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                break
        elif char.isupper() or char.islower():
            return "upper" if char.isupper() else "lower"
    return None
