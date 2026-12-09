# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Sanitize a BibTeX file."""

import argparse
import enum
import inspect
import re
import shutil
import sys
import tempfile
import urllib.parse
from collections.abc import Collection, Sequence

import attrs
import cattrs
from pyiso4.ltwa import Abbreviate, Pattern
from pyiso4.prefix_tree import PrefixTree

from stepup.core.exceptions import PathError
from stepup.core.extapi import check_input_file, console_script
from stepup.core.hash import compute_file_digest
from stepup.core.path import Path, check_extension, make_path_out, to_slash

from .bibparser import format_bib, parse_bib
from .config_file import load_config_file

__all__ = ("BibsaneConfig", "main")


@enum.unique
class DuplicatePolicy(enum.Enum):
    """The three policies for duplicate entries."""

    FAIL = "fail"
    MERGE = "merge"
    IGNORE = "ignore"


@enum.unique
class FieldPolicy(enum.Enum):
    """The two policies for bibliography fields."""

    MUST = "must"
    MAY = "may"


def _lowercase_policies(
    policies: dict[str, dict[str, FieldPolicy]],
) -> dict[str, dict[str, FieldPolicy]]:
    """Return a copy of the citation policies with lowercase entry types and field names.

    Raises
    ------
    ValueError
        When two entry types, or two fields of one entry type, only differ in case.
    """
    result = {}
    for etype, fields in policies.items():
        if etype.lower() in result:
            raise ValueError(f"Citation policy {etype!r} is given twice, ignoring case")
        lower_fields = result[etype.lower()] = {}
        for field, policy in fields.items():
            if field.lower() in lower_fields:
                raise ValueError(
                    f"Field {field!r} of citation policy {etype!r} is given twice, ignoring case"
                )
            lower_fields[field.lower()] = policy
    return result


@attrs.define(kw_only=True)
class BibsaneConfig:
    """The configuration object controlling BibSane behavior.

    Note that the settings default to the most permissive and least invasive ones.
    We recommend the opposite settings, but you have to switch knowingly in the config file.
    """

    root: Path = attrs.field()
    """The parent directory of the configuration file."""

    duplicate_key: DuplicatePolicy = attrs.field(default=DuplicatePolicy.IGNORE)
    """The policy for duplicate BibTeX keys: fail, merge or ignore."""

    duplicate_doi: DuplicatePolicy = attrs.field(default=DuplicatePolicy.IGNORE)
    """The policy for duplicate DOIs: fail, merge or ignore.

    DOIs are compared as they appear in the entries,
    after normalization when `normalize_doi` is `True`.
    """

    drop_entry_types: list[str] = attrs.field(
        default=attrs.Factory(list), converter=lambda types: [etype.lower() for etype in types]
    )
    """The entry types to drop from the BibTeX database, case-insensitive."""

    normalize_doi: bool = attrs.field(default=False)
    """When `True`, the DOIs in the entries are normalized.

    Whitespace and prefixes such as `doi:` or `https://doi.org/` are removed,
    percent escapes are decoded, and the DOI is converted to lowercase.
    """

    normalize_whitespace: bool = attrs.field(default=False)
    """Set to `True` to normalize the whitespace in the field values."""

    fix_page_double_hyphen: bool = attrs.field(default=False)
    """When `True`, page ranges are written with a double hyphen, e.g. `123--456`.

    A run of hyphens, dashes or minus signs between two page numbers becomes `--`,
    and the whitespace around it is removed.
    A page field with more than two page numbers is reported as an invalid page range.
    """

    abbreviate_journals: bool = attrs.field(default=False)
    """Set to `True` to abbreviate journal names using ISO4."""

    custom_abbreviations: dict[str, str] = attrs.field(factory=dict)
    """Custom journal abbreviations.

    By default, pyiso4 is used to abbreviate journal names.
    The custom abbreviations can override those provided by pyiso4.
    """

    normalize_braces: bool = attrs.field(default=False)
    """Remove redundant braces and protect words with capitals in braces.

    This only affects the fields `title`, `booktitle` and `journal`.
    LaTeX commands, their arguments and math are copied verbatim.
    A brace group is removed when it contains no uppercase letter and no command,
    and a doubled group loses one pair, e.g. `{{DFT}}` becomes `{DFT}`.
    A word with a capital beyond its first character is wrapped in braces,
    e.g. `CamelCase` becomes `{CamelCase}`,
    unless it already contains a brace group, a command or math.
    """

    sort: bool = attrs.field(default=False)
    """Set to `True` to sort the entries by year and first author.

    The sort key is `{year}{first author lowercase last name}`.
    """

    citation_policies: dict[str, dict[str, FieldPolicy]] = attrs.field(
        default=attrs.Factory(dict), converter=_lowercase_policies
    )
    """The field policies (must or may) for each entry type.

    Entry types and field names are case-insensitive.
    An entry with a `bibsane` field, e.g. `bibsane = {misc.dataset}`,
    gets the policies of that type instead of its own entry type.
    """

    @classmethod
    def from_file(cls, fn_yaml: str):
        """Instantiate a configuration from a YAML config file.

        Raises
        ------
        ConfigFileError
            When the file is invalid, or contains keys that are not settings.
        """
        if fn_yaml is None:
            return cls(root=Path.cwd())
        defaults = {"root": Path(fn_yaml).parent}
        converter = cattrs.Converter(forbid_extra_keys=True)
        return load_config_file(fn_yaml, cls, converter, defaults)


RETURN_CODE_SUCCESS = 0
RETURN_CODE_CHANGED = 1
RETURN_CODE_BROKEN = 2


@console_script("sr-sanitize-bibtex")
def main(argv: Sequence[str] | None = None) -> int:
    """Run the `sr-sanitize-bibtex` console script.

    Returns
    -------
    returncode
        Zero when a file cleaned up in place needs no changes,
        or when the cleaned file given by `dest` is written or already up to date.
        One when the file cleaned up in place was changed, so that it can be checked.
        Two when problems remain that must be fixed by hand, in which case nothing is written.
    """
    args = parse_args(argv)
    check_input_file(args.bib, "bib")
    if args.aux is not None:
        check_input_file(args.aux, "--aux")
    if args.config is not None:
        check_input_file(args.config, "--config")
    config = BibsaneConfig.from_file(args.config)

    print("📂 Load", args.bib)
    with open(args.bib, encoding="utf-8") as f:
        entries = parse_bib(f.read())
    print(f"    Found {len(entries)} BibTeX entries")

    if config.duplicate_key == DuplicatePolicy.FAIL:
        print("🔨 Checking for duplicate BibTeX entry keys")
        if not check_duplicate_keys(entries):
            print("    ❌ Stop early due to duplicate BibTeX entry keys")
            return RETURN_CODE_BROKEN

    # The default return code, assuming some changes are made but no errors found.
    retcode = RETURN_CODE_CHANGED

    # Normalize the DOIs before they are compared to find duplicates.
    if config.normalize_doi:
        print("🔨 Normalize DOIs")
        if not normalize_doi(entries):
            retcode = RETURN_CODE_BROKEN

    if config.duplicate_doi == DuplicatePolicy.FAIL:
        print("🔨 Checking for duplicate DOIs")
        if not check_duplicate_dois(entries):
            print("    ❌ Stop early due to duplicate DOIs")
            return RETURN_CODE_BROKEN

    if len(config.drop_entry_types) > 0:
        print("🔨 Drop irrelevant entry types")
        drop_entry_types(entries, config.drop_entry_types)
        print(f"    {len(entries)} BibTeX entries left")

    if len(config.citation_policies) > 0:
        print("🔨 Apply and check citation policies")
        if not clean_entries(entries, config.citation_policies):
            retcode = RETURN_CODE_BROKEN

    # Check for potential problems that cannot be fixed automatically, not optional.
    print("🔨 Check for potential mistakes in BibTeX keys")
    if not case_consistent_keys(entries):
        retcode = RETURN_CODE_BROKEN

    if config.normalize_whitespace:
        print("🔨 Normalize whitespace")
        normalize_whitespace(entries)

    if config.fix_page_double_hyphen:
        print("🔨 Fix double hyphen in page ranges")
        if not fix_page_double_hyphen(entries):
            retcode = RETURN_CODE_BROKEN

    if config.abbreviate_journals:
        print("🔨 Abbreviate journal names")
        abbreviate_journal_iso(entries, config.custom_abbreviations)

    if config.normalize_braces:
        print("🔨 Normalize braces in titles, booktitles and journal names")
        normalize_braces(entries)

    if config.duplicate_key == DuplicatePolicy.MERGE:
        print("🔨 Merge references by BibTeX key")
        if merge_entries(entries, "__KEY__"):
            retcode = RETURN_CODE_BROKEN
        print(f"    {len(entries)} entries left")
    if config.duplicate_doi == DuplicatePolicy.MERGE:
        print("🔨 Merge references by DOI")
        if merge_entries(entries, "doi"):
            retcode = RETURN_CODE_BROKEN
        print(f"    {len(entries)} entries left")

    # Check the citations only after all steps that may drop entries or their keys.
    if args.aux is not None:
        print("📂 Load", args.aux)
        citations = parse_aux(args.aux)
        print(f"    Found {len(citations)} citations")
        citations = set(citations)
        print(f"    Found {len(citations)} unique citations")
        if len(citations) == 0:
            print("    ❓ Ignored aux file because it lacks citations.")
        else:
            print("🔨 Checking unused and missing citations")
            if not check_citations(entries, citations):
                retcode = RETURN_CODE_BROKEN

    if config.sort:
        print("🔨 Sort by Year + Author + Title")
        sort_entries(entries)

    fn_out = args.bib if args.path_out is None else args.path_out
    retcode = write_output(entries, fn_out, retcode)
    if args.path_out is not None and retcode == RETURN_CODE_CHANGED:
        retcode = RETURN_CODE_SUCCESS
    return retcode


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse and check the command-line arguments of `sr-sanitize-bibtex`.

    Returns
    -------
    args
        The arguments, with the output file derived from `dest` in `path_out`,
        which is `None` when the BibTeX file is cleaned up in place.
    """
    parser = argparse.ArgumentParser(
        prog="sr-sanitize-bibtex",
        description="Sanitize a BibTeX file.",
    )
    parser.add_argument("bib", type=Path, help="The BibTeX file to check and clean up.")
    parser.add_argument(
        "dest",
        nargs="?",
        type=to_slash,
        help="Output destination: omitted, a directory with a trailing slash, or a file. "
        "When omitted, the BibTeX file is overwritten when it needs a cleanup, "
        "and the script then fails, so that the changes can be reviewed before the next build. "
        "When it is a directory, the output has the name of the BibTeX file. "
        "A file must have the extension .bib.",
    )
    parser.add_argument(
        "--aux",
        metavar="PATH",
        type=Path,
        help="The aux file of the LaTeX document, used to report unused entries "
        "and missing citations, of which the latter are an error. "
        "When omitted, the citations are not checked.",
    )
    parser.add_argument(
        "--config",
        metavar="PATH",
        type=Path,
        help="The YAML configuration file. "
        "When omitted, a minimal cleanup is performed with the built-in defaults.",
    )
    args = parser.parse_args(argv)
    try:
        check_extension(args.bib, ".bib", "bib")
        args.path_out = (
            None
            if args.dest is None
            else make_path_out(args.bib, args.dest, ".bib", reject_existing_dir=True)
        )
        if args.aux is not None:
            check_extension(args.aux, ".aux", "--aux")
        if args.config is not None:
            check_extension(args.config, (".yaml", ".yml"), "--config")
    except PathError as exc:
        parser.error(str(exc))
    return args


def check_duplicate_keys(entries: list[dict]) -> bool:
    """Check for duplicate BibTeX entry keys."""
    seen_ids = set()
    valid = True
    for entry in entries:
        if entry["__KEY__"] in seen_ids:
            print(f"    ‼️ Duplicate BibTeX entry: {entry['__KEY__']}")
            valid = False
        seen_ids.add(entry["__KEY__"])
    return valid


def check_duplicate_dois(entries: list[dict]) -> bool:
    """Check for duplicate DOIs."""
    seen_dois = set()
    valid = True
    for entry in entries:
        doi = entry.get("doi")
        if doi is not None:
            if doi in seen_dois:
                print(f"    ‼️ Duplicate DOI: {doi}")
                valid = False
            seen_dois.add(doi)
    return valid


# List of citations to ignore, which are added by some LaTeX templates,
# but which are not correctly parsed by python-bibtexparser.
# Related issue: https://github.com/sciunto-org/python-bibtexparser/issues/384
IGNORED_CITATIONS = {"REVTEX41Control", "achemso-control"}


def parse_aux(fn_aux: str) -> list[str]:
    """Parse the relevant parts of a LaTeX aux file."""
    citations = []
    with open(fn_aux, encoding="utf-8") as f:
        for line in f:
            parse_aux_line("citation", line, citations)
    # Filter out bogus citations
    return [citation for citation in citations if citation not in IGNORED_CITATIONS]


def parse_aux_line(prefix: str, line: str, words: list[str]):
    """Parse a (simple) line from a LaTeX aux file."""
    if line.startswith(rf"\{prefix}{{"):
        if not (line.endswith("}\n") and line.count("{") == 1 and line.count("}") == 1):
            print("    🤕 Cannot parse aux line:", line.strip())
            return
        words.extend(line[line.find("{") + 1 : -2].split(","))


def check_citations(entries: list[dict], citations: Collection[str]) -> bool:
    """Report unused citations and complain about missing ones.

    The citation `*`, written by `\\nocite{*}`, cites all entries.
    """
    # Check for undefined references
    defined = {entry["__KEY__"] for entry in entries}
    valid = True
    for citation in citations:
        if citation != "*" and citation not in defined:
            print("    💀 Missing reference:", citation)
            valid = False

    # Report unused entries
    if "*" in citations:
        return valid
    for entry in entries:
        if entry["__KEY__"] not in citations:
            print("    🧹 Unused key:", entry["__KEY__"])
            continue
    return valid


def drop_entry_types(entries: list[dict], drop: Collection[str]):
    """Drop entries of the given types."""
    result = []
    for entry in entries:
        if entry["__ETYPE__"] in drop:
            print("    🧹 Dropping irrelevant entry type:", entry["__ETYPE__"])
            continue
        result.append(entry)
    entries[:] = result


def clean_entries(
    entries: list[dict], citation_policies: dict[str, dict[str, FieldPolicy]]
) -> bool:
    """Clean the irrelevant fields in each entry and complain about missing ones."""
    valid = True
    for old_entry in entries:
        etype = old_entry["__ETYPE__"]
        key = old_entry["__KEY__"]
        new_entry = {"__ETYPE__": etype, "__KEY__": key}
        if "bibsane" in old_entry:
            new_entry["bibsane"] = old_entry.pop("bibsane")
            etype = new_entry["bibsane"].lower()
        entry_policy = citation_policies.get(etype)
        if entry_policy is None:
            print(f"    🤔 {key}: @{etype} is not configured")
            valid = False
            continue
        for field, policy in entry_policy.items():
            if policy == FieldPolicy.MUST:
                if field not in old_entry:
                    print(f"    🫥 {key}: @{etype} missing field {field}")
                    valid = False
                else:
                    new_entry[field] = old_entry.pop(field)
            else:
                assert policy == FieldPolicy.MAY
                if field in old_entry:
                    new_entry[field] = old_entry.pop(field)
        if len(old_entry) > 0:
            for field in old_entry:
                if field not in ("__ETYPE__", "__KEY__"):
                    print(f"    💨 {key}: @{etype} discarding field {field}")
        old_entry.clear()
        old_entry.update(new_entry)
    return valid


def case_consistent_keys(entries: list[dict]) -> bool:
    """Detect potential mistakes in the BibTeX entry keys."""
    id_case_map = {}
    for entry in entries:
        id_case_map.setdefault(entry["__KEY__"].lower(), []).append(entry["__KEY__"])

    valid = True
    for groups in id_case_map.values():
        if len(groups) > 1:
            print("    👻 BibTeX entry keys that only differ by case:", " ".join(groups))
            valid = False
    return valid


DOI_PREFIX = re.compile(r"^(?:https?://(?:www\.)?(?:dx\.)?doi\.org/|doi:)\s*", re.IGNORECASE)


def normalize_doi(entries: list[dict]) -> bool:
    """Normalize the DOIs in the entries."""
    valid = True
    for entry in entries:
        doi = entry.get("doi")
        if doi is not None:
            doi = DOI_PREFIX.sub("", doi.strip())
            doi = urllib.parse.unquote(doi).strip().lower()
            if doi.count("/") == 0 or not doi.startswith("10."):
                print("    🤕 invalid DOI:", doi)
                valid = False
            entry["doi"] = doi
    return valid


def normalize_whitespace(entries: list[dict]):
    """Normalize the whitespace inside the field values."""
    for entry in entries:
        for key, value in list(entry.items()):
            entry[key] = re.sub(r"\s+", " ", value)


# All dash punctuation (Unicode category Pd, as of Unicode 17.0) and the minus sign.
HYPFUN_REGEX = (
    "[\\-\u058a\u05be\u1400\u1806\u2010-\u2015\u2212\u2e17\u2e1a\u2e3a\u2e3b\u2e40"
    "\u2e5d\u301c\u3030\u30a0\ufe31\ufe32\ufe58\ufe63\uff0d\U00010d6e\U00010ead]"
)


def fix_page_double_hyphen(entries: list[dict]) -> bool:
    """Fix page ranges for which no double hyphen is used."""
    valid = True
    for entry in entries:
        pages = entry.get("pages")
        if pages is not None:
            parts = [part.strip() for part in re.split(HYPFUN_REGEX, pages)]
            parts = [part for part in parts if part != ""]
            if len(parts) == 0:
                entry["pages"] = ""
            elif len(parts) == 1:
                entry["pages"] = parts[0]
            elif len(parts) == 2:
                entry["pages"] = "--".join(parts)
            else:
                print("    🤕 invalid page range:", pages)
                valid = False
    return valid


def create_abbreviator() -> Abbreviate:
    """Create a journal abbreviator from the LTWA and the stopwords of `pyiso4`.

    This does the same as `Abbreviate.create()`, except that it reads the data files as UTF-8.
    As of pyiso4 0.1.6, `Abbreviate.create()` reads them in the locale encoding,
    which fails on Windows with Python 3.14 and older, where that is the ANSI code page.
    """
    # The data files are taken from the defaults of `Abbreviate.create()`,
    # because their names change when pyiso4 updates the LTWA.
    defaults = inspect.signature(Abbreviate.create).parameters
    with open(defaults["ltwa_file"].default, encoding="utf-8") as fh:
        lines = fh.readlines()
    ltwa_prefix = PrefixTree()
    ltwa_suffix = PrefixTree()
    # The first line is the header of the CSV file.
    for line in lines[1:]:
        if line == "\n":
            continue
        pattern = Pattern.from_line(line)
        key = pattern.to_key()
        if pattern.start_with_dash:
            ltwa_suffix.insert(key[::-1], pattern)
        else:
            ltwa_prefix.insert(key, pattern)
    with open(defaults["stopwords"].default, encoding="utf-8") as fh:
        stopwords = [word.strip() for word in fh.readlines()]
    return Abbreviate(ltwa_prefix, ltwa_suffix, stopwords)


def abbreviate_journal_iso(entries: list[dict], custom: dict[str, str]):
    """Replace journal names by their ISO abbreviation."""
    abbreviator = create_abbreviator()
    for entry in entries:
        journal = entry.get("journal")
        if journal is not None and "." not in journal:
            # Pyiso4 0.1.6 cannot handle LaTeX escapes, which is critical for ampersands.
            journal = journal.replace(r"\&", "&")
            abbrev = custom.get(journal)
            if abbrev is None:
                abbrev = abbreviator(journal, remove_part=False)
            if abbrev != journal:
                print(f"    📓 {journal} -> {abbrev}")
            abbrev = custom.get(abbrev, abbrev)
            entry["journal"] = abbrev


def normalize_braces(entries: list[dict]):
    """Normalize the braces in the fields `title`, `booktitle` and `journal`.

    See `brace_words()` for the rules.
    """
    for entry in entries:
        for key in "title", "booktitle", "journal":
            value = entry.get(key)
            if value is not None:
                entry[key] = brace_words(value)


NEEDS_BRACES = re.compile(r"^.+[A-Z].*$")

# Escaped characters that are typeset as the character itself.
ESCAPED_TEXT = frozenset("&%$#_{}")


def brace_words(title: str) -> str:
    r"""Remove redundant braces from a field value and protect words with capitals.

    The value is treated as LaTeX:

    - Control sequences with their arguments (e.g. `\emph{in vitro}` or `\"{o}`)
      and math (`$...$`, `$$...$$`, `\(...\)`, `\[...\]`) are copied verbatim.
    - A brace group is removed when its content has no uppercase letter and no command,
      e.g. `{in vitro}` becomes `in vitro`.
      A doubled group loses one pair, e.g. `{{DFT}}` becomes `{DFT}`.
      Empty groups and groups with an uppercase letter or a command are kept.
    - A whitespace-separated word, punctuation included,
      is wrapped in braces when it has a capital beyond its first character,
      e.g. `IOData:` becomes `{IOData:}`.
      A word that contains a brace group, a command or math is not wrapped.
      Escaped special characters, such as `\&`, count as plain text.

    Whitespace is preserved,
    a value with unbalanced braces is returned unchanged,
    and applying the function twice gives the same result as applying it once.

    Parameters
    ----------
    title
        The field value, without the outer braces or quotes.

    Returns
    -------
    normalized
        The field value with normalized braces.
    """
    return _wrap_words(_strip_redundant_groups(title))


@attrs.define(frozen=True)
class _Token:
    """A piece of a LaTeX string, as produced by `_tokenize()`."""

    kind: str
    """One of `space`, `text`, `group` or `latex` (a command with its arguments, or math)."""

    text: str
    """The verbatim text of the token."""


def _tokenize(text: str) -> list[_Token] | None:
    """Split a LaTeX string into tokens, or return `None` when braces are unbalanced."""
    tokens = []
    pos = 0
    while pos < len(text):
        char = text[pos]
        if char.isspace():
            end = pos + 1
            while end < len(text) and text[end].isspace():
                end += 1
            kind = "space"
        elif char == "{":
            end = _skip_group(text, pos)
            if end is None:
                return None
            kind = "group"
        elif char == "}":
            return None
        elif char == "$":
            end = _skip_math(text, pos, "$$" if text.startswith("$$", pos) else "$")
            kind = "latex"
        elif char == "\\":
            nxt = text[pos + 1 : pos + 2]
            if nxt in ("(", "["):
                end = _skip_math(text, pos, "\\" + nxt, "\\" + {"(": ")", "[": "]"}[nxt])
                kind = "latex"
            elif nxt in ESCAPED_TEXT:
                end = pos + 2
                kind = "text"
            else:
                end = _skip_command(text, pos)
                if end is None:
                    return None
                kind = "latex"
        else:
            end = pos + 1
            while end < len(text) and not (text[end].isspace() or text[end] in "{}$\\"):
                end += 1
            kind = "text"
        tokens.append(_Token(kind, text[pos:end]))
        pos = end
    return tokens


def _skip_group(text: str, pos: int) -> int | None:
    """Return the position after the brace group starting at `pos`, or `None` if unbalanced."""
    depth = 0
    while pos < len(text):
        char = text[pos]
        if char == "\\":
            pos += 2
            continue
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return pos + 1
        pos += 1
    return None


def _skip_math(text: str, pos: int, opening: str, closing: str | None = None) -> int:
    """Return the position after the math starting at `pos`, or the end of an unclosed math."""
    if closing is None:
        closing = opening
    pos += len(opening)
    while pos < len(text):
        if text.startswith(closing, pos):
            return pos + len(closing)
        pos += 2 if text[pos] == "\\" else 1
    return len(text)


def _skip_command(text: str, pos: int) -> int | None:
    """Return the position after the command at `pos` and its arguments.

    The arguments are the brace groups that follow the command, optionally after whitespace,
    and the optional arguments in square brackets that follow it directly.
    `None` is returned when the braces in an argument are unbalanced.
    """
    end = pos + 1
    if end < len(text) and text[end].isalpha():
        while end < len(text) and text[end].isalpha():
            end += 1
    else:
        end = min(end + 1, len(text))
    while True:
        arg = end
        while arg < len(text) and text[arg].isspace():
            arg += 1
        if text.startswith("{", arg):
            end = _skip_group(text, arg)
            if end is None:
                return None
        elif text.startswith("[", end):
            close = text.find("]", end)
            if close < 0:
                return end
            end = close + 1
        else:
            return end


def _contains_latex(tokens: list[_Token]) -> bool:
    """Return `True` when the tokens contain a command or math, also inside groups."""
    for token in tokens:
        if token.kind == "latex":
            return True
        if token.kind == "group" and _contains_latex(_tokenize(token.text[1:-1])):
            return True
    return False


def _strip_redundant_groups(text: str) -> str:
    """Remove the brace groups that do not protect anything, see `brace_words()`."""
    tokens = _tokenize(text)
    if tokens is None:
        return text
    return "".join(
        _simplify_group(token.text) if token.kind == "group" else token.text for token in tokens
    )


def _simplify_group(group: str) -> str:
    """Return a brace group without redundant braces, see `brace_words()`."""
    content = group[1:-1]
    tokens = _tokenize(content)
    if content == "" or _contains_latex(tokens):
        return group
    # Undouble, e.g. {{DFT}} becomes {DFT}.
    while len(tokens) == 1 and tokens[0].kind == "group":
        content = content[1:-1]
        tokens = _tokenize(content)
        if content == "":
            return "{}"
    if any(char.isupper() for char in content):
        return f"{{{content}}}"
    return _strip_redundant_groups(content)


def _wrap_words(text: str) -> str:
    """Wrap the plain words with a capital beyond their first character in braces."""
    tokens = _tokenize(text)
    if tokens is None:
        return text
    result = []
    word = []

    def flush():
        word_text = "".join(token.text for token in word)
        if all(token.kind == "text" for token in word) and NEEDS_BRACES.match(word_text):
            word_text = f"{{{word_text}}}"
        result.append(word_text)
        word.clear()

    for token in tokens:
        if token.kind == "space":
            flush()
            result.append(token.text)
        else:
            word.append(token)
    flush()
    return "".join(result)


def merge_entries(entries: list[dict], field) -> bool:
    """Merge entries who have the same value for the given key."""
    lookup = {}
    missing_field = []
    merge_conflict = False
    for entry in entries:
        identifier = entry.get(field)
        if identifier is None:
            print(f"    👽 Cannot merge entry without {field}:", entry["__KEY__"])
            missing_field.append(entry)
        else:
            other = lookup.setdefault(identifier)
            if other is None:
                lookup[identifier] = entry
            else:
                for key, value in entry.items():
                    if key not in other:
                        other[key] = value
                    elif key != "__KEY__" and other[key] != value:
                        print(f"    😭 Same {field}={identifier}, different {key}:")
                        print(f"        {value}")
                        print(f"        {other[key]}")
                        merge_conflict = True
                print(f"    🔗 Merged entries with same {field} = {identifier}")
    result = list(lookup.values()) + missing_field
    entries[:] = result
    return merge_conflict


def sort_entries(entries: list[dict]):
    """Sort the entries in convenient way: by year, then by author."""

    def keyfn(entry):
        return (
            entry.get("year", "0000")
            + entry.get("__KEY__", "aaaa0000").lower()
            + entry.get("title", "Title").lower()
        )

    entries.sort(key=keyfn)


def write_output(entries: list[dict], fn_out: str, retcode: int) -> int:
    """Write out the fixed bibtex file, in case it has changed.

    Parameters
    ----------
    enties
        The list of BibTeX entries as dictionaries.
    fn_out
        The output filename.
    retcode
        The provisional return code, based on previous checks.

    Returns
    -------
    retcode
        The final return code.
    """
    if retcode == RETURN_CODE_CHANGED:
        # Write out a single BibTeX database.
        with tempfile.TemporaryDirectory("sr-sanitize-bibtex") as dn_tmp:
            fn_tmp = Path(dn_tmp) / "tmp.bib"
            with open(fn_tmp, "w", encoding="utf-8", newline="\n") as f:
                f.write(format_bib(entries))

            # Check if the file has changed.
            if Path(fn_out).is_file():
                old_hash = compute_file_digest(fn_out)
                new_hash = compute_file_digest(fn_tmp)
                if old_hash == new_hash:
                    retcode = RETURN_CODE_SUCCESS
            if retcode == RETURN_CODE_CHANGED:
                print("💾 Please check the new or corrected file:", fn_out)
                shutil.copy(fn_tmp, fn_out)
            else:
                print("😀 No changes to", fn_out)
    else:
        print(f"💥 Broken bibliography. Not writing: {fn_out}")

    return retcode


if __name__ == "__main__":
    sys.exit(main())
