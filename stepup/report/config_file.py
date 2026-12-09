# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Load the YAML configuration file of a console script."""

from collections.abc import Mapping
from typing import Any, TypeVar

import cattrs
import yaml

from stepup.core.exceptions import ReportedError
from stepup.core.path import StrPath

__all__ = ("ConfigFileError", "load_config_file")


_T = TypeVar("_T")


class ConfigFileError(ReportedError, ValueError):
    """A configuration file is not valid YAML or does not describe a valid configuration."""


def load_config_file(
    path_config: StrPath,
    cls: type[_T],
    converter: cattrs.Converter,
    defaults: Mapping[str, Any] | None = None,
) -> _T:
    """Load a configuration from a YAML file that contains a mapping.

    Parameters
    ----------
    path_config
        The YAML file.
        An empty file is an empty mapping.
    cls
        The `attrs` class whose fields are the keys of the mapping.
    converter
        The converter that structures the mapping into an instance of `cls`.
    defaults
        Values for keys that are missing in the file.

    Returns
    -------
    config
        The configuration.

    Raises
    ------
    ConfigFileError
        When the file is not valid YAML, does not contain a mapping,
        or contains values that do not fit the fields of `cls`.
    """
    with open(path_config, encoding="utf-8") as fh:
        try:
            data = yaml.safe_load(fh)
        except yaml.YAMLError as exc:
            raise ConfigFileError(f"Cannot parse {str(path_config)!r}: {exc}") from exc
    if data is None:
        data = {}
    elif not isinstance(data, dict):
        raise ConfigFileError(
            f"Expecting a mapping at the top level of {str(path_config)!r}, "
            f"got {type(data).__name__}."
        )
    if defaults is not None:
        data = {**defaults, **data}
    try:
        return converter.structure(data, cls)
    except cattrs.BaseValidationError as exc:
        # Report what is wrong with each value instead of the nested exception group,
        # of which most frames sit in the structuring code that cattrs generates.
        lines = cattrs.transform_error(exc, repr(str(path_config)), _format_exception)
        problems = "".join(f"\n  {line}" for line in lines)
        raise ConfigFileError(
            f"The configuration file {str(path_config)!r} cannot be used:{problems}"
        ) from exc


def _format_exception(exc: BaseException, type_: type | None) -> str:
    """Describe one invalid value, keeping the message of an `attrs` converter or validator."""
    # cattrs passes no type for an error raised when the structured values are passed to the class,
    # and its default description of such an error is only "invalid value".
    if isinstance(exc, ValueError) and type_ is None and len(exc.args) > 0:
        return f"invalid value ({exc})"
    return cattrs.v.format_exception(exc, type_)
