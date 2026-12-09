# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Sanitize a BibTeX file.

The checks and cleanups are configured with `SanitizeBibtexConfig`,
and the `sr-sanitize-bibtex` console script applies them to a BibTeX file.
"""

import argparse
import enum
import inspect
import re
import shutil
import string
import sys
import tempfile
import unicodedata
import urllib.parse
from collections.abc import Callable, Collection, Sequence

import attrs
from pyiso4.ltwa import Abbreviate, Pattern
from pyiso4.prefix_tree import PrefixTree

from stepup.core.api import amend
from stepup.core.exceptions import ReportedError, StepUpError
from stepup.core.extapi import (
    check_input_file,
    console_script,
    prepare_output_file,
    report_write_error,
)
from stepup.core.hash import compute_file_digest
from stepup.core.path import (
    Path,
    StrPath,
    check_extension,
    lower_extension,
    make_path_out,
    to_slash,
)

from .arguments import CITATION_EXTENSIONS
from .bibtex_names import BibtexNameError, normalize_name, split_name, split_names
from .bibtex_parser import BibtexEntry, format_bibtex, parse_bibtex
from .config_file import load_config_file
from .latex_aux import parse_aux_argument
from .text_files import read_text_utf8

__all__ = ("SanitizeBibtexConfig", "main")


@enum.unique
class DuplicatePolicy(enum.Enum):
    """The policies for entries that share a BibTeX key or a DOI."""

    FAIL = "fail"
    """Report the duplicates as an error and stop without writing output."""

    MERGE = "merge"
    """Merge the duplicates into one entry, and report conflicting field values as errors."""

    IGNORE = "ignore"
    """Keep the duplicates as they are."""


@enum.unique
class FieldPolicy(enum.Enum):
    """The policy for a field of an entry type in `SanitizeBibtexConfig.entry_policies`."""

    MUST = "must"
    """The field is required, and an entry without it is reported as an error."""

    MAY = "may"
    """The field is optional, and it is kept when present."""


def _lowercase_policies(
    policies: dict[str, dict[str, FieldPolicy]],
) -> dict[str, dict[str, FieldPolicy]]:
    """Return a copy of the entry policies with lowercase entry types and field names.

    Parameters
    ----------
    policies
        The field policies for each entry type, as given in the configuration file.

    Raises
    ------
    ValueError
        When two entry types, or two fields of one entry type, only differ in case.
    """
    result = {}
    for etype, fields in policies.items():
        if etype.lower() in result:
            raise ValueError(f"Entry policy {etype!r} is given twice, ignoring case")
        lower_fields = result[etype.lower()] = {}
        for field, policy in fields.items():
            if field.lower() in lower_fields:
                raise ValueError(
                    f"Field {field!r} of entry policy {etype!r} is given twice, ignoring case"
                )
            lower_fields[field.lower()] = policy
    return result


def plain_journal(journal: str) -> str | None:
    r"""Convert a journal name from LaTeX to plain text.

    Parameters
    ----------
    journal
        The journal name as written in a BibTeX field.

    Returns
    -------
    plain
        The journal name without braces and with `\&` replaced by `&`,
        or `None` when it contains other LaTeX commands.
    """
    plain = journal.replace(r"\&", "&").replace("{", "").replace("}", "")
    return None if "\\" in plain else plain


def _plain_abbreviations(custom: dict[str, str]) -> dict[str, str]:
    r"""Return a copy of the custom abbreviations, with keys and values converted to plain text.

    Parameters
    ----------
    custom
        The custom abbreviations, as given in the configuration file.

    Raises
    ------
    ValueError
        When a key or value contains a LaTeX command other than `\&`,
        or when two keys are the same in plain text.
    """
    result = {}
    for key, value in custom.items():
        plain_key = plain_journal(key)
        plain_value = plain_journal(value)
        if plain_key is None or plain_value is None:
            raise ValueError(
                f"Custom abbreviation {key!r}: {value!r} contains a LaTeX command other than \\&"
            )
        if plain_key in result:
            raise ValueError(f"Custom abbreviation {key!r} is given twice in plain text")
        result[plain_key] = plain_value
    return result


DEFAULT_IGNORED_CITATIONS = (
    "REVTEX41Control",
    "REVTEX42Control",
    "apsrev41Control",
    "apsrev42Control",
    "aip41Control",
    "aapm41Control",
    "apsrmp41Control",
    "sor41Control",
    "achemso-control",
)


@attrs.define(kw_only=True)
class SanitizeBibtexConfig:
    """The settings of `sr-sanitize-bibtex`, loaded from a YAML configuration file.

    Every setting defaults to the most permissive and least invasive choice.
    Stricter settings are recommended,
    but each one must be enabled explicitly in the configuration file,
    so that its effect is a deliberate choice.
    """

    duplicate_key: DuplicatePolicy = attrs.field(default=DuplicatePolicy.IGNORE)
    """The policy for entries with the same BibTeX key: fail, merge or ignore."""

    normalize_doi: bool = attrs.field(default=False)
    """When `True`, the DOIs in the entries are normalized.

    Whitespace and prefixes such as `doi:` or `https://doi.org/` are removed,
    and the DOI is converted to lowercase.
    Percent escapes (e.g. `%2F`) are only decoded in a DOI with such a prefix,
    because a bare DOI is not percent-encoded.
    The escapes `%7B` and `%7D` of braces are kept,
    because BibTeX cannot read an unbalanced brace in a field value.
    A DOI that does not start with `10.` or has no slash is reported as an error.
    An empty DOI is treated as a missing one.
    """

    duplicate_doi: DuplicatePolicy = attrs.field(default=DuplicatePolicy.IGNORE)
    """The policy for entries with the same DOI: fail, merge or ignore.

    DOIs are compared as they appear in the entries,
    so two spellings of the same DOI only match when `normalize_doi` is `True`.
    Entries with an empty DOI are treated as entries without a DOI.
    """

    drop_entry_types: list[str] = attrs.field(
        default=attrs.Factory(list), converter=lambda types: [etype.lower() for etype in types]
    )
    """The entry types to remove from the BibTeX file, e.g. `software`.

    Entry types are compared case-insensitively.
    """

    entry_policies: dict[str, dict[str, FieldPolicy]] = attrs.field(
        default=attrs.Factory(dict), converter=_lowercase_policies
    )
    """The field policies (must or may) for each entry type.

    When this is not empty, every entry is checked against the policies of its type.
    Fields without a policy are removed from the entry,
    and missing required fields and entry types without policies are reported as errors.
    Entry types and field names are compared case-insensitively.

    An entry with a `sanitize` field, e.g. `sanitize = {misc.dataset}`,
    is checked against the policies of the type given in that field,
    which need not be a real BibTeX entry type.
    """

    normalize_whitespace: bool = attrs.field(default=False)
    """When `True`, every run of whitespace in a field value is replaced by a single space.

    Unicode spaces, such as the non-breaking space, count as whitespace too.
    A tie (`~`) is not whitespace and is kept.
    """

    normalize_pages: bool = attrs.field(default=False)
    """When `True`, the `pages` field is normalized.

    Page ranges are written with a double hyphen, e.g. `123--456`.
    Every en dash in the `pages` field becomes `--`,
    and the whitespace around the value is removed.
    A value is a range when it consists of two page numbers
    separated by a run of hyphens, dashes or minus signs,
    and the second number is not smaller than the first.
    A page number has ASCII digits, optionally after letters, which must be the same for both,
    e.g. `S1-S12` becomes `S1--S12`.
    When the first number is larger, e.g. in `034101-1`,
    the value may be an article number with a page or a shortened range.
    The whitespace around its separator is removed,
    and the separator becomes `-`, unless it consists of ASCII hyphens only.
    Other values, e.g. `S-12` or `1-2-3`, are kept.
    """

    abbreviate_journals: bool = attrs.field(default=False)
    r"""When `True`, journal names are abbreviated following the ISO 4 standard.

    This affects the fields `journal` and `journaltitle`, the latter being the name in biblatex.
    Other journal fields of biblatex, e.g. `shortjournal` and `journalsubtitle`, are kept.
    The abbreviations are generated with pyiso4, unless `custom_abbreviations` provides one.
    A journal name that contains a period is considered abbreviated already and is kept.
    An abbreviated journal name must therefore be written with periods, e.g. `J. Chem. Phys.`
    A journal name that looks like an abbreviation without periods, e.g. `J Chem Phys`,
    is an error, because pyiso4 would abbreviate it again and drop words.
    Such a name is recognized by a word that is a common abbreviation, e.g. `J`, `Phys` or `Chem`.
    A false alarm is silenced by a custom abbreviation that maps the name to itself.
    A journal name that pyiso4 cannot abbreviate is kept unchanged with a warning.
    A warning is also printed when pyiso4 drops a single capital letter or `Ed`,
    e.g. the section letter in `Physica A`.
    Before a journal name is abbreviated, it is converted to plain text:
    all braces are removed and `\&` becomes `&`.
    A `&` in the abbreviation is written as `\&`.
    A journal name with other LaTeX commands, e.g. the accent in `f{\"u}r`,
    is kept unchanged with a warning.
    Such a journal name is abbreviated when it is written in Unicode, e.g. `für`.

    Removing the braces is safe,
    because bibliography styles do not change the case of journal names.
    As of TeX Live 2026, none of its BibTeX styles apply `change.case$` to `journal`.
    The standard biblatex styles do not change the case of `journaltitle` either,
    unless the field format `titlecase` is redefined to do so,
    e.g. with `\DeclareFieldFormat{titlecase}{\MakeSentenceCase*{#1}}`.
    Such a field format must then exclude `journaltitle`.

    The abbreviations of pyiso4 may change with its version,
    also without a release of StepUp Report.
    After such an upgrade, a check with `sanitize_bibtex()` without `fix` or `dest` may fail
    until the BibTeX file is rewritten, e.g. with `sr-sanitize-bibtex --fix`.
    A custom abbreviation keeps the abbreviation of a journal fixed.
    """

    custom_abbreviations: dict[str, str] = attrs.field(factory=dict, converter=_plain_abbreviations)
    r"""Journal abbreviations that take precedence over those generated by pyiso4.

    A key can be a full journal name, or an abbreviation by pyiso4 that needs a correction.
    A journal name equal to a value is kept unchanged,
    so a value without periods is not abbreviated again.
    Keys and values are converted to plain text like the journal names,
    so `&` and `\&` are equivalent, and braces are removed.
    They may not contain other LaTeX commands.
    These are only used when `abbreviate_journals` is `True`.
    """

    normalize_braces: bool = attrs.field(default=False)
    """When `True`, redundant braces are removed and words with capitals are protected by braces.

    This only affects the fields `title` and `booktitle`,
    and the title fields of biblatex:
    `subtitle`, `titleaddon`, `maintitle`, `mainsubtitle`, `maintitleaddon`,
    `booksubtitle`, `booktitleaddon`, `eventtitle`, `eventtitleaddon`,
    `issuetitle`, `issuesubtitle`, `issuetitleaddon`, `origtitle`, `reprinttitle`,
    `shorttitle` and `indextitle`.
    Journal names are not changed,
    because bibliography styles do not change their case.
    LaTeX commands, their arguments and math are copied verbatim.
    A brace group is removed when it contains no uppercase letter and no command,
    and a doubled group loses one pair, e.g. `{{DFT}}` becomes `{DFT}`.
    A word with a capital beyond its first character is wrapped in braces,
    e.g. `CamelCase` becomes `{CamelCase}`,
    unless it already contains a brace group, a command or math.
    """

    check_names: bool = attrs.field(default=False)
    """When `True`, the names in `author`, `editor` and other name list fields are checked.

    The other name list fields are those of biblatex:
    `afterword`, `annotator`, `bookauthor`, `commentator`, `editora`, `editorb`, `editorc`,
    `foreword`, `holder`, `introduction`, `shortauthor`, `shorteditor`, `sortname`
    and `translator`.
    A name with more than two commas outside braces,
    or that ends with a comma outside braces, e.g. `Smith, John,`, is reported as a mistake,
    and then nothing is written.
    A comma that is part of a name must be in braces, e.g. `{Barnes, Noble and Co.}`.
    This check is also performed when `normalize_names` or `sort` is `True`.
    """

    normalize_names: bool = attrs.field(default=False)
    """When `True`, the names in the fields of `check_names` are written in a normalized form.

    Every name is written as `von Last, Jr, First`, or as `von Last, First` without a Jr part,
    e.g. `John Smith` becomes `Smith, John`
    and `Johannes Diderik van der Waals` becomes `van der Waals, Johannes Diderik`.
    A name without a First part is written as `von Last`, e.g. `{World Health Organization}`.
    The names in a field are separated by ` and `,
    whitespace between words is reduced to a single space,
    and the hyphens and ties (`~`) between words are kept.
    The normalized names are split into the same parts as the original ones
    by biber, Typst and `split_name()`,
    and by BibTeX 0.99e when every word starts with an ASCII letter or a special character,
    e.g. `{\\'A}ngel`.
    BibTeX 0.99e takes the case of a word from its first ASCII letter,
    so it reads `Ángel Martín` as a von part and a Last part without a First part,
    unlike the normalized form `Martín, Ángel`.
    With BibTeX 0.99e and a style that abbreviates first names, e.g. `abbrv`,
    a First part that starts with a letter outside ASCII breaks pdfLaTeX, normalized or not,
    because BibTeX keeps only the first byte of the initial.
    This can be avoided by writing the letter as a special character, e.g. `{\\'A}ngel`,
    by setting `STEPUP_REPORT_BIBTEX=upbibtex`, or by using biblatex with biber.
    A name without a Last part, e.g. `, John`, is reported as a mistake.
    The names are checked as with `check_names`,
    and the names in a field are only normalized when all of them are valid.
    The names are normalized before duplicate entries are merged,
    so that names written in different forms do not cause merge conflicts.
    """

    sort: bool = attrs.field(default=False)
    """When `True`, the entries are sorted by year, then by first author, then by title.

    The first author is compared by the Last part of the name, without the von part,
    e.g. `Waals` in `Johannes Diderik van der Waals`.
    When an entry has no `author`, the first `editor` is used instead.
    When an entry has a `date`, as in biblatex,
    the year is taken from the four digits it starts with,
    e.g. `2020` from `2020-05-12`, `2020/2021` or `2020~`,
    and `year` is ignored, as biber does when both are present.
    A `date` that does not start with four digits, e.g. `/2020`, `-0044` or `198X`,
    counts as a missing year.
    Names and titles are compared case-insensitively,
    without braces, LaTeX commands and accents, e.g. `{\\"O}zt{\\"u}rk` as `ozturk`.
    A missing year, name or title counts as an empty string, which sorts first.
    The names are checked as with `check_names`,
    and the entries are only sorted when all names are valid.
    """

    ignored_citations: list[str] = attrs.field(
        default=attrs.Factory(lambda: list(DEFAULT_IGNORED_CITATIONS))
    )
    """The control citations, which are not checked against the entries.

    A control citation is a citation that a template writes to the aux file of LaTeX
    for an entry in a database that it generates, not in your BibTeX file.
    Without this setting, it would be reported as a missing reference.
    The default list contains the following keys, as of TeX Live 2026:

    | Key | Written by |
    | --- | --- |
    | `REVTEX41Control` | `revtex4-1.cls` (REVTeX 4.1, not in TeX Live 2026) |
    | `REVTEX42Control` | `revtex4-2.cls` |
    | `apsrev41Control` | `revtex4-1.cls`, society `aps` (REVTeX 4.1, not in TeX Live 2026) |
    | `apsrev42Control` | `aps4-2.rtx` |
    | `aip41Control` | `aip4-2.rtx` |
    | `aapm41Control` | `aapm4-2.rtx` |
    | `apsrmp41Control` | `apsrmp4-2.rtx` |
    | `sor41Control` | `sor4-2.rtx` |
    | `achemso-control` | `achemso.cls` and `achemso.sty` |

    Keys are compared case-sensitively.
    This setting only matters when the citations of the document are checked.
    A value in the configuration file replaces the default list,
    so when you add a key, also list the default keys that still apply to your document.
    """

    @classmethod
    def from_file(cls, fn_yaml: StrPath | None) -> "SanitizeBibtexConfig":
        """Load the configuration from a YAML file.

        Parameters
        ----------
        fn_yaml
            The path of the YAML file.
            When `None`, the default settings are used.

        Returns
        -------
        config
            The configuration.

        Raises
        ------
        ConfigFileError
            When the file is invalid, or contains keys that are not settings.
        """
        if fn_yaml is None:
            return cls()
        return load_config_file(fn_yaml, cls)


RETURN_CODE_SUCCESS = 0
RETURN_CODE_CHANGED = 1
RETURN_CODE_BROKEN = 2


@console_script("sr-sanitize-bibtex")
def main(argv: Sequence[str] | None = None) -> int:
    """Run the `sr-sanitize-bibtex` console script.

    Returns
    -------
    returncode
        One of the following:

        - `0` when the BibTeX file needs no cleanup,
          or when the cleaned copy given by `dest` is written or already up to date.
        - `1` when the BibTeX file needs a cleanup.
          With `--fix`, the cleanup is applied,
          and the step still fails, so that the changes can be reviewed.
        - `2` when problems remain that must be fixed by hand.
          Nothing is written in this case.
    """
    args = parse_args(argv)
    check_input_file(args.bib, "bib")
    for path_cites in args.cites:
        check_input_file(path_cites, "--cites")
    if args.config is not None:
        check_input_file(args.config, "--config")
    config = SanitizeBibtexConfig.from_file(args.config)
    if args.path_out is not None:
        prepare_output_file(args.path_out)

    print("📂 Load", args.bib)
    entries = parse_bibtex(read_text_utf8(args.bib))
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

    if len(config.entry_policies) > 0:
        print("🔨 Apply and check entry policies")
        if not clean_entries(entries, config.entry_policies):
            retcode = RETURN_CODE_BROKEN

    # Check for potential problems that cannot be fixed automatically, not optional.
    print("🔨 Check for potential mistakes in BibTeX keys")
    if not case_consistent_keys(entries):
        retcode = RETURN_CODE_BROKEN

    if config.normalize_whitespace:
        print("🔨 Normalize whitespace")
        normalize_whitespace(entries)

    if config.normalize_pages:
        print("🔨 Normalize pages")
        normalize_pages(entries)

    if config.abbreviate_journals:
        print("🔨 Abbreviate journal names")
        if not abbreviate_journal_iso(entries, config.custom_abbreviations):
            retcode = RETURN_CODE_BROKEN

    if config.normalize_braces:
        print("🔨 Normalize braces in title fields")
        normalize_braces(entries)

    # Normalize the names before they are compared when merging entries.
    names_valid = True
    if config.normalize_names:
        print("🔨 Check and normalize names")
        names_valid = check_names(entries, normalize=True)
        if not names_valid:
            retcode = RETURN_CODE_BROKEN
    elif config.check_names or config.sort:
        print("🔨 Check names")
        names_valid = check_names(entries)
        if not names_valid:
            retcode = RETURN_CODE_BROKEN

    if config.duplicate_key == DuplicatePolicy.MERGE:
        print("🔨 Merge references by BibTeX key")
        if merge_entries(entries, "key", lambda entry: entry.key):
            retcode = RETURN_CODE_BROKEN
        print(f"    {len(entries)} entries left")
    if config.duplicate_doi == DuplicatePolicy.MERGE:
        print("🔨 Merge references by DOI")
        if merge_entries(entries, "doi", get_doi):
            retcode = RETURN_CODE_BROKEN
        print(f"    {len(entries)} entries left")

    # Check the citations only after all steps that may drop entries or their keys.
    if len(args.cites) > 0:
        ignored = set(config.ignored_citations)
        # A dict keeps the order of first appearance, so the report is reproducible.
        citations = {}
        for path_cites in args.cites:
            print("📂 Load", path_cites)
            new = [citation for citation in read_citations(path_cites) if citation not in ignored]
            print(f"    Found {len(new)} citations")
            citations.update(dict.fromkeys(new))
        print(f"    Found {len(citations)} unique citations")
        if len(citations) == 0:
            print("    ❓ Not checking citations, because none were found.")
        else:
            print("🔨 Checking unused and missing citations")
            if not check_citations(entries, citations):
                retcode = RETURN_CODE_BROKEN

    if config.sort and names_valid:
        print("🔨 Sort by year, first author and title")
        sort_entries(entries)

    if args.fix:
        return write_output(entries, args.bib, retcode)
    if args.path_out is not None:
        retcode = write_output(entries, args.path_out, retcode)
        return RETURN_CODE_SUCCESS if retcode == RETURN_CODE_CHANGED else retcode
    return check_output(entries, args.bib, retcode)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse and check the command-line arguments of `sr-sanitize-bibtex`.

    Returns
    -------
    args
        The parsed arguments.
        The extra attribute `path_out` is the output file derived from `dest`,
        or `None` when no cleaned copy is written.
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
        help="Destination of a cleaned copy: "
        "omitted, a directory with a trailing slash, or a file. "
        "The BibTeX file itself is left unchanged. "
        "When omitted, no copy is written, and the BibTeX file is only checked, "
        "unless --fix is given. "
        "When it is a directory, the copy has the name of the BibTeX file. "
        "A file must have the extension .bib. "
        "It cannot be combined with --fix.",
    )
    parser.add_argument(
        "--fix",
        default=False,
        action="store_true",
        help="Rewrite the BibTeX file in place when it needs a cleanup. "
        "The script then fails, so that the changes can be reviewed before the next build. "
        "It cannot be combined with dest.",
    )
    parser.add_argument(
        "--cites",
        metavar="PATH",
        type=Path,
        nargs="+",
        action="extend",
        default=[],
        help="One or more files with the citations of documents, used to report unused entries "
        "and missing citations, of which the latter are an error. "
        "An entry is unused when no file cites it, "
        "and a citation is missing when any file cites a key without an entry. "
        "The option can be repeated, and its values are added to those of the earlier ones. "
        "The extension of each file selects its format, and only .aux is supported for now: "
        "the aux file of a LaTeX document. "
        "More aux files may be loaded if they are referenced with \\include. "
        "The citations written for biblatex are not recognized, so they are not checked. "
        "The citations are checked against the entries of the cleaned BibTeX file only, "
        "so each document must have exactly one database, "
        "not counting those generated by templates (see the setting ignored_citations). "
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
        if args.fix and args.dest is not None:
            raise StepUpError("`dest` and `--fix` are mutually exclusive.")
        for path_cites in args.cites:
            check_extension(path_cites, CITATION_EXTENSIONS, "--cites")
        if args.config is not None:
            check_extension(args.config, (".yaml", ".yml"), "--config")
    except StepUpError as exc:
        parser.error(str(exc))
    return args


def check_duplicate_keys(entries: list[BibtexEntry]) -> bool:
    """Report duplicate BibTeX keys and return `True` when there are none."""
    first_entries = {}
    valid = True
    for entry in entries:
        first = first_entries.setdefault(entry.key, entry)
        if first is not entry:
            print(f"    ‼️ Duplicate BibTeX entries: {_locate(first)} and {_locate(entry)}")
            valid = False
    return valid


def check_duplicate_dois(entries: list[BibtexEntry]) -> bool:
    """Report duplicate DOIs and return `True` when there are none."""
    first_entries = {}
    valid = True
    for entry in entries:
        doi = get_doi(entry)
        if doi is not None:
            first = first_entries.setdefault(doi, entry)
            if first is not entry:
                print(
                    f"    ‼️ Duplicate DOI in {_locate(first, 'doi')} "
                    f"and {_locate(entry, 'doi')}: {doi}"
                )
                valid = False
    return valid


def _locate(entry: BibtexEntry, field: str | None = None) -> str:
    """Return the key of an entry, followed by its line number when it is known.

    Parameters
    ----------
    entry
        The entry to locate.
    field
        When given, the line number of this field is used instead of that of the entry.

    Returns
    -------
    location
        The key, e.g. `smith2020`, or the key and the line, e.g. `smith2020 (line 12)`.
    """
    line = entry.line if field is None else entry.lines.get(field)
    return entry.key if line is None else f"{entry.key} (line {line})"


def parse_aux(fn_aux: StrPath) -> list[str]:
    r"""Return the citation keys in a LaTeX aux file, in order and with repetitions.

    As in BibTeX, the aux files loaded with `\@input{...}` are read recursively.
    LaTeX writes such a line for every file included with `\include`.
    The loaded aux files are amended as inputs of the step,
    and their paths are relative to the directory of `fn_aux`,
    which is where LaTeX and BibTeX run.

    Parameters
    ----------
    fn_aux
        The main aux file.

    Returns
    -------
    citations
        The citation keys in the main aux file and in the aux files it loads.

    Raises
    ------
    ReportedError
        When a loaded aux file does not exist.
    """
    path_aux = Path(fn_aux)
    citations = []
    _parse_aux_file(path_aux, path_aux.parent, citations, {path_aux.normpath()})
    return citations


def _parse_aux_file(path_aux: Path, root: Path, citations: list[str], seen: set[Path]):
    r"""Append the citation keys in an aux file, and in the aux files it loads, to `citations`.

    Parameters
    ----------
    path_aux
        The aux file to read.
    root
        The directory with respect to which the paths in `\@input{...}` are interpreted.
    citations
        The list to which the citation keys are appended.
    seen
        The normalized paths of the aux files read so far, including `path_aux`.
        An aux file that is loaded again is skipped, so that a cycle cannot hang the parser.
    """
    # Only the citations matter, so text in another encoding elsewhere is harmless.
    with open(path_aux, encoding="utf-8", errors="replace") as f:
        for line in f:
            keys = parse_aux_argument("citation", line)
            if keys is not None:
                citations.extend(keys.split(","))
            name = parse_aux_argument("@input", line)
            if name is None:
                continue
            path_nested = (root / name).normpath()
            if path_nested in seen:
                continue
            seen.add(path_nested)
            if not path_nested.is_file():
                raise ReportedError(
                    f"The aux file {path_aux} loads {path_nested}, which is missing."
                )
            amend(inp=path_nested)
            _parse_aux_file(path_nested, root, citations, seen)


CITATION_READERS: dict[str, Callable[[StrPath], list[str]]] = {".aux": parse_aux}
"""The function that reads the citation keys from a file, for each extension in lower case.

The keys are the same as in `CITATION_EXTENSIONS`.
"""


def read_citations(fn_cites: StrPath) -> list[str]:
    """Return the citation keys in a file, in order and with repetitions.

    Parameters
    ----------
    fn_cites
        The file with the citations of a document,
        in the format selected by its extension, see `CITATION_READERS`.

    Returns
    -------
    citations
        The citation keys.
    """
    return CITATION_READERS[lower_extension(fn_cites)](fn_cites)


def check_citations(entries: list[BibtexEntry], citations: Collection[str]) -> bool:
    r"""Report unused entries and missing citations.

    The citation `*`, written by `\nocite{*}`, cites all entries.

    Returns
    -------
    valid
        `True` when every citation has an entry.
        Unused entries do not affect this result.
    """
    # Check for undefined references
    defined = {entry.key for entry in entries}
    valid = True
    for citation in citations:
        if citation != "*" and citation not in defined:
            print("    💀 Missing reference:", citation)
            valid = False

    # Report unused entries
    if "*" in citations:
        return valid
    for entry in entries:
        if entry.key not in citations:
            print("    🧹 Unused key:", _locate(entry))
            continue
    return valid


def drop_entry_types(entries: list[BibtexEntry], drop: Collection[str]):
    """Remove the entries of the given lowercase types from `entries`."""
    result = []
    for entry in entries:
        if entry.etype in drop:
            print(f"    🧹 Dropping irrelevant entry type @{entry.etype}:", _locate(entry))
            continue
        result.append(entry)
    entries[:] = result


def clean_entries(
    entries: list[BibtexEntry], entry_policies: dict[str, dict[str, FieldPolicy]]
) -> bool:
    """Apply the entry policies to the entries in place.

    See `SanitizeBibtexConfig.entry_policies` for the rules.

    Returns
    -------
    valid
        `True` when every entry has a policy and all its required fields.
    """
    valid = True
    for entry in entries:
        etype = entry.etype
        where = _locate(entry)
        old_fields = entry.fields
        new_fields = {}
        if "sanitize" in old_fields:
            new_fields["sanitize"] = old_fields.pop("sanitize")
            etype = new_fields["sanitize"].lower()
        entry_policy = entry_policies.get(etype)
        if entry_policy is None:
            print(f"    🤔 {where}: @{etype} is not configured")
            valid = False
            continue
        for field, policy in entry_policy.items():
            if policy == FieldPolicy.MUST:
                if field not in old_fields:
                    print(f"    🫥 {where}: @{etype} missing field {field}")
                    valid = False
                else:
                    new_fields[field] = old_fields.pop(field)
            else:
                assert policy == FieldPolicy.MAY
                if field in old_fields:
                    new_fields[field] = old_fields.pop(field)
        for field in old_fields:
            print(f"    💨 {_locate(entry, field)}: @{etype} discarding field {field}")
        entry.fields = new_fields
    return valid


def case_consistent_keys(entries: list[BibtexEntry]) -> bool:
    """Report BibTeX keys that only differ in case and return `True` when there are none.

    Such keys are most likely typos.
    Identical keys are not reported, because the setting `duplicate_key` governs them.
    """
    # The first entry of each spelling, grouped by the lowercase key.
    id_case_map = {}
    for entry in entries:
        id_case_map.setdefault(entry.key.lower(), {}).setdefault(entry.key, entry)

    valid = True
    for spellings in id_case_map.values():
        if len(spellings) > 1:
            located = " ".join(_locate(spellings[key]) for key in sorted(spellings))
            print("    👻 BibTeX entry keys that only differ by case:", located)
            valid = False
    return valid


DOI_PREFIX = re.compile(r"^(?:https?://(?:www\.)?(?:dx\.)?doi\.org/|doi:)\s*", re.IGNORECASE)
ENCODED_BRACE = re.compile(r"(%7[bd])", re.IGNORECASE)


def get_doi(entry: BibtexEntry) -> str | None:
    """Return the DOI of an entry, or `None` when it has no DOI or an empty one."""
    doi = entry.fields.get("doi")
    if doi is None or doi.strip() == "":
        return None
    return doi


def normalize_doi(entries: list[BibtexEntry]) -> bool:
    """Normalize the DOIs in the entries and return `True` when all of them are valid.

    See `SanitizeBibtexConfig.normalize_doi` for the rules.
    """
    valid = True
    for entry in entries:
        doi = get_doi(entry)
        if doi is not None:
            doi, nprefix = DOI_PREFIX.subn("", doi.strip())
            # Only a DOI written as a URI is percent-encoded.
            # Decoding a bare DOI would turn `%25` into another escape on every run.
            if nprefix > 0:
                # The split puts the encoded braces at the odd indices.
                parts = ENCODED_BRACE.split(doi)
                parts[::2] = [urllib.parse.unquote(part) for part in parts[::2]]
                doi = "".join(parts)
            doi = doi.strip().lower()
            if doi.count("/") == 0 or not doi.startswith("10."):
                print(f"    🤕 Invalid DOI in {_locate(entry, 'doi')}:", doi)
                valid = False
            entry.fields["doi"] = doi
    return valid


def normalize_whitespace(entries: list[BibtexEntry]):
    """Replace every run of whitespace in the field values by a single space.

    See `SanitizeBibtexConfig.normalize_whitespace` for the rules.
    """
    for entry in entries:
        for name, value in entry.fields.items():
            entry.fields[name] = re.sub(r"\s+", " ", value)


# All dash punctuation (Unicode category Pd, as of Unicode 17.0) and the minus sign.
HYPFUN_REGEX = (
    "[\\-\u058a\u05be\u1400\u1806\u2010-\u2015\u2212\u2e17\u2e1a\u2e3a\u2e3b\u2e40"
    "\u2e5d\u301c\u3030\u30a0\ufe31\ufe32\ufe58\ufe63\uff0d\U00010d6e\U00010ead]"
)


PAGE_PAIR = re.compile(rf"([A-Za-z]*)([0-9]+)\s*({HYPFUN_REGEX}+)\s*([A-Za-z]*)([0-9]+)")


def normalize_pages(entries: list[BibtexEntry]):
    """Normalize the `pages` field of the entries.

    See `SanitizeBibtexConfig.normalize_pages` for the rules.
    """
    for entry in entries:
        pages = entry.fields.get("pages")
        if pages is not None:
            entry.fields["pages"] = normalize_pages_value(pages)


def normalize_pages_value(pages: str) -> str:
    """Return the normalized value of a `pages` field.

    See `SanitizeBibtexConfig.normalize_pages` for the rules.

    Parameters
    ----------
    pages
        The value of the `pages` field.

    Returns
    -------
    normalized
        The value with the en dashes, the range separator and the whitespace normalized.
    """
    # LaTeX reads `--` as an en dash.
    pages = pages.replace("\u2013", "--").strip()
    match = PAGE_PAIR.fullmatch(pages)
    if match is None:
        return pages
    prefix1, number1, separator, prefix2, number2 = match.groups()
    if prefix1 != prefix2:
        return pages
    if _digit_key(number1) <= _digit_key(number2):
        separator = "--"
    elif separator.strip("-") != "":
        separator = "-"
    return f"{prefix1}{number1}{separator}{prefix2}{number2}"


def _digit_key(digits: str) -> tuple[int, str]:
    """Return a key that sorts strings of ASCII digits by their numeric value, of any length."""
    digits = digits.lstrip("0")
    return len(digits), digits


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


# Words that occur in journal abbreviations without periods, e.g. in PubMed exports,
# but not as words in full journal titles.
# Common English words and full LTWA words, e.g. `Math`, `Bull` or `Environ`, are left out,
# because they also appear in full titles.
UNPERIODED_ABBREVIATIONS = frozenset(
    {
        "J",
        "Phys",
        "Chem",
        "Comput",
        "Lett",
        "Proc",
        "Natl",
        "Acad",
        "Soc",
        "Appl",
        "Biol",
        "Commun",
        "Mater",
        "Theor",
        "Mech",
        "Technol",
        "Sci",
        "Annu",
        "Biochem",
        "Biophys",
        "Condens",
        "Nucl",
        "Electrochem",
        "Catal",
        "Geophys",
        "Astrophys",
        "Polym",
        "Spectrosc",
        "Int",
        "Eur",
        "Adv",
        "Rev",
        "Eng",
        "Syst",
        "Mol",
    }
)


def _journal_words(journal: str) -> list[str]:
    """Split a journal name into words, without surrounding punctuation."""
    return [word.strip(string.punctuation) for word in journal.split()]


def _dropped_words(original: str, abbrev: str) -> list[str]:
    """Return the single capital letters and `Ed` that are missing from the abbreviation.

    As of pyiso4 0.1.6, these words are dropped as stopwords,
    while they are often meaningful in journal names,
    e.g. the section letter in `Physica A` or the edition in `Angew Chem Int Ed`.
    """
    abbrev_words = _journal_words(abbrev)
    dropped = []
    for word in _journal_words(original):
        if re.fullmatch("[A-Z]|Ed", word) is not None:
            if word in abbrev_words:
                abbrev_words.remove(word)
            else:
                dropped.append(word)
    return dropped


def abbreviate_journal_iso(entries: list[BibtexEntry], custom: dict[str, str]) -> bool:
    """Replace journal names by their ISO 4 abbreviation.

    See `SanitizeBibtexConfig.abbreviate_journals` and `SanitizeBibtexConfig.custom_abbreviations`
    for the rules.

    Parameters
    ----------
    entries
        The BibTeX entries, of which the fields in `JOURNAL_FIELDS` are modified in place.
    custom
        The custom abbreviations, with keys and values in plain text.

    Returns
    -------
    valid
        `True` when no journal name looks like an abbreviation without periods.
    """
    abbreviator = create_abbreviator()
    custom_values = set(custom.values())
    valid = True
    for entry in entries:
        for field in JOURNAL_FIELDS:
            journal = entry.fields.get(field)
            if journal is None or "." in journal:
                continue
            plain = plain_journal(journal)
            if plain is None:
                print(
                    f"    🤕 Journal of {_locate(entry, field)} not abbreviated, "
                    f"contains LaTeX commands: {journal}"
                )
                continue
            if plain in custom:
                abbrev = custom[plain]
            elif plain in custom_values:
                abbrev = plain
            elif not UNPERIODED_ABBREVIATIONS.isdisjoint(_journal_words(plain)):
                print(
                    f"    ❌ Journal of {_locate(entry, field)} "
                    f"looks like an abbreviation without periods: {plain}"
                )
                print("       Write it with periods, or add it to custom_abbreviations.")
                valid = False
                continue
            else:
                try:
                    abbrev = abbreviator(plain, remove_part=False)
                except (LookupError, ValueError) as exc:
                    print(
                        f"    🤕 Journal of {_locate(entry, field)} not abbreviated, "
                        f"pyiso4 failed with {exc!r}: {plain}"
                    )
                    continue
                if abbrev in custom:
                    abbrev = custom[abbrev]
                else:
                    dropped = _dropped_words(plain, abbrev)
                    if len(dropped) > 0:
                        print(
                            f"    ⚠️ pyiso4 dropped {' '.join(dropped)} "
                            f"from the journal of {_locate(entry, field)}: {plain}"
                        )
                        print("       Add a custom abbreviation if the dropped words are needed.")
            if abbrev != plain:
                print(f"    📓 {plain} -> {abbrev}")
            entry.fields[field] = abbrev.replace("&", r"\&")
    return valid


def normalize_braces(entries: list[BibtexEntry]):
    """Normalize the braces in the fields of `TITLE_FIELDS`.

    See `brace_words()` for the rules.
    """
    for entry in entries:
        for name in TITLE_FIELDS:
            value = entry.fields.get(name)
            if value is not None:
                entry.fields[name] = brace_words(value)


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
      Escaped special characters, such as `\&`, count as plain text,
      but those at the start of a word stay outside the braces, e.g. `\#MeToo` becomes `\#{MeToo}`,
      because BibTeX changes the case inside a group that starts with a backslash.
    - A group that contains an escaped brace, e.g. `{\}a, b\{}`, is kept,
      because BibTeX also counts escaped braces.

    Whitespace is preserved,
    a value with unbalanced braces, as counted by LaTeX or by BibTeX, is returned unchanged,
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
    if not _bibtex_balanced(title):
        return title
    result = _wrap_words(_strip_redundant_groups(title))
    return result if _bibtex_balanced(result) else title


def _bibtex_balanced(text: str) -> bool:
    """Return `True` when the braces are balanced as BibTeX counts them, escaped ones included."""
    depth = 0
    for char in text:
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth < 0:
                return False
    return depth == 0


@attrs.frozen
class _Token:
    """A piece of a LaTeX string, as produced by `_tokenize()`."""

    kind: str
    r"""The type of the token, which is one of:

    - `space`: a run of whitespace,
    - `text`: plain text or an escaped special character such as `\&`,
    - `group`: a brace group, including its braces,
    - `latex`: a command with its arguments, or math.
    """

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
    """Return the position after the brace group starting at `pos`, or `None` when unbalanced."""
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
    """Return the position after the math starting at `pos`.

    The math starts with `opening` and ends with `closing`, which defaults to `opening`.
    When the math is not closed, the length of `text` is returned.
    """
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
    if content == "" or "\\{" in content or "\\}" in content or _contains_latex(tokens):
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
    """Wrap words with a capital beyond their first character in braces, see `brace_words()`."""
    tokens = _tokenize(text)
    if tokens is None:
        return text
    result = []
    word = []

    def flush():
        word_text = "".join(token.text for token in word)
        if all(token.kind == "text" for token in word) and NEEDS_BRACES.match(word_text):
            # The loop stops in time, because escaped characters are not uppercase letters.
            nlead = 0
            while word[nlead].text.startswith("\\"):
                nlead += 1
            lead = "".join(token.text for token in word[:nlead])
            word_text = f"{lead}{{{word_text[len(lead) :]}}}"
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


def merge_entries(
    entries: list[BibtexEntry], label: str, identify: Callable[[BibtexEntry], str | None]
) -> bool:
    """Merge the entries that have the same identifier.

    Each group of entries is merged into its first entry,
    which keeps its BibTeX key and receives the fields it lacks from the others.
    Entries without an identifier, or with an empty one, are kept as they are
    and moved to the end.

    Parameters
    ----------
    entries
        The BibTeX entries, which are modified in place.
    label
        The name of the identifier in the printed messages, e.g. `key` or `doi`.
    identify
        A function that returns the identifier of an entry, or `None` when it has none.

    Returns
    -------
    conflict
        `True` when merged entries have different entry types,
        or different values for the same field.
        Unlike the return value of the checks in this module, `True` signals a problem here.
    """
    lookup = {}
    missing_identifier = []
    merge_conflict = False
    for entry in entries:
        identifier = identify(entry)
        if identifier is None or identifier.strip() == "":
            print(f"    👽 Cannot merge entry without {label}:", _locate(entry))
            missing_identifier.append(entry)
            continue
        other = lookup.setdefault(identifier)
        if other is None:
            lookup[identifier] = entry
            continue
        if entry.etype != other.etype:
            print(
                f"    😭 Same {label}={identifier}, different entry type "
                f"in {_locate(entry)} and {_locate(other)}:"
            )
            print(f"        {entry.etype}")
            print(f"        {other.etype}")
            merge_conflict = True
        for name, value in entry.fields.items():
            if name not in other.fields:
                other.fields[name] = value
                if name in entry.lines:
                    other.lines[name] = entry.lines[name]
            elif other.fields[name] != value:
                print(
                    f"    😭 Same {label}={identifier}, different {name} "
                    f"in {_locate(entry, name)} and {_locate(other, name)}:"
                )
                print(f"        {value}")
                print(f"        {other.fields[name]}")
                merge_conflict = True
        print(f"    🔗 Merged entries with same {label} = {identifier}")
    result = list(lookup.values()) + missing_identifier
    entries[:] = result
    return merge_conflict


# The journal fields described in `SanitizeBibtexConfig.abbreviate_journals`.
JOURNAL_FIELDS = ("journal", "journaltitle")

# The title fields described in `SanitizeBibtexConfig.normalize_braces`.
TITLE_FIELDS = (
    "title",
    "booktitle",
    "subtitle",
    "titleaddon",
    "maintitle",
    "mainsubtitle",
    "maintitleaddon",
    "booksubtitle",
    "booktitleaddon",
    "eventtitle",
    "eventtitleaddon",
    "issuetitle",
    "issuesubtitle",
    "issuetitleaddon",
    "origtitle",
    "reprinttitle",
    "shorttitle",
    "indextitle",
)

# The name list fields described in `SanitizeBibtexConfig.check_names`.
NAME_FIELDS = (
    "author",
    "editor",
    "afterword",
    "annotator",
    "bookauthor",
    "commentator",
    "editora",
    "editorb",
    "editorc",
    "foreword",
    "holder",
    "introduction",
    "shortauthor",
    "shorteditor",
    "sortname",
    "translator",
)


def check_names(entries: list[BibtexEntry], normalize: bool = False) -> bool:
    """Report the invalid names in the fields of `NAME_FIELDS`, and optionally normalize them.

    Parameters
    ----------
    entries
        The BibTeX entries, which are modified in place when `normalize` is `True`.
    normalize
        When `True`, the names are also normalized with `normalize_name()`,
        as described in `SanitizeBibtexConfig.normalize_names`.
        A field is only rewritten when all its names are valid.

    Returns
    -------
    valid
        `True` when all names are valid.
    """
    valid = True
    for entry in entries:
        for field in NAME_FIELDS:
            names = split_names(entry.fields.get(field, ""))
            if len(names) == 0:
                continue
            normalized = []
            for name in names:
                try:
                    normalized.append(normalize_name(name) if normalize else split_name(name))
                except BibtexNameError as exc:
                    print(f"    🤕 Field {field} of {_locate(entry, field)}: {exc}")
                    valid = False
            if normalize and len(normalized) == len(names):
                entry.fields[field] = " and ".join(normalized)
    return valid


def sort_entries(entries: list[BibtexEntry]):
    """Sort the entries by year, first author and title.

    The order is described in `SanitizeBibtexConfig.sort`.

    The names must have been validated with `check_names()`.
    """

    def keyfn(entry: BibtexEntry) -> tuple[str, str, str]:
        fields = entry.fields
        names = split_names(fields.get("author") or fields.get("editor") or "")
        last = split_name(names[0]).last if names else ""
        return (_sort_year(fields), _sort_text(last), _sort_text(fields.get("title", "")))

    entries.sort(key=keyfn)


DATE_YEAR = re.compile(r"^\d{4}")


def _sort_year(fields: dict[str, str]) -> str:
    """Return the year of an entry, from `date` when present, else from `year`."""
    date = fields.get("date")
    if date is None:
        return fields.get("year", "")
    match = DATE_YEAR.match(date)
    return "" if match is None else match.group()


# Commands for letters that do not consist of an ASCII letter with an accent, e.g. `\o` for ø.
SORT_LETTERS = {
    "aa": "a",
    "AA": "a",
    "ae": "ae",
    "AE": "ae",
    "oe": "oe",
    "OE": "oe",
    "o": "o",
    "O": "o",
    "l": "l",
    "L": "l",
    "i": "i",
    "j": "j",
    "ss": "ss",
}


def _sort_text(text: str) -> str:
    """Return the text without braces, LaTeX commands and accents, in lowercase."""
    text = re.sub(r"\\([a-zA-Z]+|.)", lambda match: SORT_LETTERS.get(match.group(1), ""), text)
    text = unicodedata.normalize("NFKD", text.replace("{", "").replace("}", ""))
    text = "".join(char for char in text if not unicodedata.combining(char))
    return " ".join(text.replace("~", " ").split()).casefold()


def check_output(entries: list[BibtexEntry], fn_bib: str, retcode: int) -> int:
    """Report whether the BibTeX file needs a cleanup, without writing anything.

    Parameters
    ----------
    entries
        The cleaned BibTeX entries.
    fn_bib
        The BibTeX file that was checked.
    retcode
        The provisional return code from the checks,
        either `RETURN_CODE_CHANGED` or `RETURN_CODE_BROKEN`.

    Returns
    -------
    retcode
        The final return code, which is `RETURN_CODE_SUCCESS`
        when the BibTeX file already has the cleaned contents.
    """
    if retcode == RETURN_CODE_BROKEN:
        print(f"💥 Broken bibliography: {fn_bib}")
    elif Path(fn_bib).read_bytes() == format_bibtex(entries).encode("utf-8"):
        print("😀 No cleanup needed:", fn_bib)
        retcode = RETURN_CODE_SUCCESS
    else:
        print("🔧 A cleanup is needed:", fn_bib)
        print("    Run with --fix to rewrite it, or with dest to write a cleaned copy.")
    return retcode


def write_output(entries: list[BibtexEntry], fn_out: str, retcode: int) -> int:
    """Write the cleaned BibTeX file, unless it is broken or unchanged.

    Parameters
    ----------
    entries
        The BibTeX entries.
    fn_out
        The output file.
    retcode
        The provisional return code from the checks,
        either `RETURN_CODE_CHANGED` or `RETURN_CODE_BROKEN`.

    Returns
    -------
    retcode
        The final return code, which is `RETURN_CODE_SUCCESS`
        when the output file already has the cleaned contents.
    """
    if retcode == RETURN_CODE_CHANGED:
        # Write out a single BibTeX database.
        with tempfile.TemporaryDirectory("sr-sanitize-bibtex") as dn_tmp:
            fn_tmp = Path(dn_tmp) / "tmp.bib"
            with open(fn_tmp, "w", encoding="utf-8", newline="\n") as f:
                f.write(format_bibtex(entries))

            # Check if the file has changed.
            if Path(fn_out).is_file():
                old_hash = compute_file_digest(fn_out)
                new_hash = compute_file_digest(fn_tmp)
                if old_hash == new_hash:
                    retcode = RETURN_CODE_SUCCESS
            if retcode == RETURN_CODE_CHANGED:
                with report_write_error(fn_out):
                    shutil.copy(fn_tmp, fn_out)
                print("💾 Please check the new or corrected file:", fn_out)
            else:
                print("😀 No changes to", fn_out)
    else:
        print(f"💥 Broken bibliography. Not writing: {fn_out}")

    return retcode


if __name__ == "__main__":
    sys.exit(main())
