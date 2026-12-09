# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Load the YAML configuration file of a console script."""

import io
from collections.abc import Callable
from typing import Any, TypeVar

import cattrs
import yaml
from cattrs.cols import is_any_set, is_mapping, is_sequence, list_structure_factory
from cattrs.errors import IterableValidationError, IterableValidationNote

from stepup.core.exceptions import ReportedError
from stepup.core.path import StrPath

from .text_files import read_text_utf8

__all__ = ("ConfigFileError", "load_config_file")


_T = TypeVar("_T")


class ConfigFileError(ReportedError, ValueError):
    """A configuration file is not valid YAML or does not describe a valid configuration."""


def load_config_file(path_config: StrPath, cls: type[_T]) -> _T:
    """Load a configuration from a YAML file that contains a mapping.

    The file is validated strictly:
    a key may appear only once in a mapping, keys that are not fields of `cls` are rejected,
    and values are not converted to the type of a field.
    For example, a string is rejected where a list or a boolean is expected,
    and an integer where a string is expected.

    Parameters
    ----------
    path_config
        The YAML file.
        An empty file is an empty mapping.
    cls
        The `attrs` class whose fields are the keys of the mapping.
        Its fields may contain booleans, integers, floats, strings, enums, lists, sets, tuples,
        dictionaries and nested `attrs` classes.

    Returns
    -------
    config
        The configuration.

    Raises
    ------
    ConfigFileError
        When the file is not valid UTF-8 or YAML, contains a key twice in a mapping,
        does not contain a mapping, or contains values that do not fit the fields of `cls`.
    """
    stream = io.StringIO(read_text_utf8(path_config, ConfigFileError))
    # The name is shown in the position of a YAML error.
    stream.name = str(path_config)
    try:
        data = yaml.load(stream, Loader=_UniqueKeyLoader)
    except yaml.YAMLError as exc:
        raise ConfigFileError(f"Cannot parse {str(path_config)!r}: {exc}") from exc
    if data is None:
        data = {}
    elif not isinstance(data, dict):
        raise ConfigFileError(
            f"Expecting a mapping at the top level of {str(path_config)!r}, "
            f"got {type(data).__name__}."
        )
    try:
        return _make_converter().structure(data, cls)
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
    if isinstance(exc, _InvalidValueError):
        return f"invalid value ({exc})"
    # cattrs passes no type for an error raised when the structured values are passed to the class,
    # and its default description of such an error is only "invalid value".
    if isinstance(exc, ValueError) and type_ is None and len(exc.args) > 0:
        return f"invalid value ({exc})"
    if isinstance(exc, cattrs.ForbiddenExtraKeysError):
        # YAML reads keys such as `1`, `true`, `yes` or `null` as other types than strings,
        # which the default description of this error cannot sort or join.
        keys = sorted(
            key if isinstance(key, str) else f"{_describe(key)} (not a string)"
            for key in exc.extra_fields
        )
        return f"extra fields found ({', '.join(keys)})"
    return cattrs.v.format_exception(exc, type_)


class _UniqueKeyLoader(yaml.SafeLoader):
    """A safe YAML loader that rejects a key that appears twice in a mapping."""

    def construct_mapping(self, node: yaml.Node, deep: bool = False) -> dict:
        if isinstance(node, yaml.MappingNode):
            keys = set()
            for key_node, _ in node.value:
                # Only the keys written in this mapping are compared,
                # so that they may override the keys merged with `<<`.
                if key_node.tag == "tag:yaml.org,2002:merge":
                    continue
                key = self.construct_object(key_node, deep=True)
                try:
                    duplicate = key in keys
                except TypeError:
                    # The parent class reports an unhashable key.
                    continue
                if duplicate:
                    raise yaml.constructor.ConstructorError(
                        "while constructing a mapping",
                        node.start_mark,
                        f"found duplicate key {key!r}",
                        key_node.start_mark,
                    )
                keys.add(key)
        return super().construct_mapping(node, deep)


class _InvalidValueError(ValueError):
    """A value in a configuration file does not fit the type of its field."""


# The types that each scalar field accepts, and their description in error messages.
_SCALAR_TYPES: dict[type, tuple[tuple[type, ...], str]] = {
    bool: ((bool,), "true or false"),
    int: ((int,), "an integer"),
    float: ((int, float), "a number"),
    str: ((str,), "a string"),
}


def _describe(value: Any) -> str:
    """Describe a value from a YAML file in an error message."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, list):
        return "a list"
    if isinstance(value, dict):
        return "a mapping"
    return repr(value)


def _structure_scalar(value: Any, type_: type) -> Any:
    """Return a scalar value unchanged, after checking that it has the given type."""
    accepted, expected = _SCALAR_TYPES[type_]
    # A boolean is an integer in Python, but not in YAML.
    if not isinstance(value, accepted) or (type_ is not bool and isinstance(value, bool)):
        raise _InvalidValueError(f"expected {expected}, got {_describe(value)}")
    return value


def _is_collection(type_: Any) -> bool:
    """Return `True` for the collection types that are structured from a YAML list or mapping."""
    return (
        is_mapping(type_)
        or is_sequence(type_)
        or is_any_set(type_)
        or getattr(type_, "__origin__", type_) is tuple
    )


def _structure_collection_factory(
    type_: Any, converter: cattrs.Converter
) -> Callable[[Any, Any], Any]:
    """Create a hook that rejects anything but a YAML mapping or list for a collection type.

    Without this check, cattrs would structure a string as a list of its characters,
    and a mapping as a list of its keys.
    """
    if is_mapping(type_):
        accepted, expected = dict, "a mapping"
        hook = converter.gen_structure_mapping(type_)
    else:
        accepted, expected = list, "a list"
        origin = getattr(type_, "__origin__", type_)
        args = getattr(type_, "__args__", ())
        if origin is tuple and len(args) > 0 and ... not in args:
            hook = _hetero_tuple_hook(type_, converter)
        elif origin is tuple or is_any_set(type_):
            # The items are structured as a list, which is then converted,
            # because cattrs 24 has no public factories for sets and tuples.
            list_type = list[args[0]] if len(args) > 0 else list
            hook = _converted_list_hook(
                list_structure_factory(list_type, converter),
                list_type,
                tuple if origin is tuple else frozenset if origin is frozenset else set,
            )
        else:
            hook = list_structure_factory(type_, converter)

    def structure(value: Any, _: Any) -> Any:
        if not isinstance(value, accepted):
            raise _InvalidValueError(f"expected {expected}, got {_describe(value)}")
        return hook(value, type_)

    return structure


def _hetero_tuple_hook(type_: Any, converter: cattrs.Converter) -> Callable[[Any, Any], Any]:
    """Create a hook that structures a list into a tuple with one type for each item."""
    item_types = type_.__args__
    item_hooks = [converter.get_structure_hook(item_type) for item_type in item_types]

    def structure(value: list, _: Any) -> tuple:
        if len(value) != len(item_types):
            raise _InvalidValueError(
                f"expected a list of {len(item_types)} items, got {len(value)} items"
            )
        items = []
        errors = []
        for index, (item, item_type, item_hook) in enumerate(
            zip(value, item_types, item_hooks, strict=True)
        ):
            try:
                items.append(item_hook(item, item_type))
            except (ValueError, TypeError, cattrs.BaseValidationError) as exc:
                # The note gives the index of the item in the error message.
                note = IterableValidationNote(f"Structuring item {index}", index, item_type)
                exc.__notes__ = [*getattr(exc, "__notes__", []), note]
                errors.append(exc)
        if len(errors) > 0:
            raise IterableValidationError(f"While structuring {type_!r}", errors, type_)
        return tuple(items)

    return structure


def _converted_list_hook(
    list_hook: Callable[[Any, Any], list], list_type: Any, result_type: type
) -> Callable[[Any, Any], Any]:
    """Create a hook that structures a list of `list_type` and converts it to `result_type`."""

    def structure(value: Any, _: Any) -> Any:
        return result_type(list_hook(value, list_type))

    return structure


def _make_converter() -> cattrs.Converter:
    """Create a converter that rejects values of the wrong type instead of converting them."""
    converter = cattrs.Converter(forbid_extra_keys=True)
    for type_ in _SCALAR_TYPES:
        converter.register_structure_hook(type_, _structure_scalar)
    converter.register_structure_hook_factory(_is_collection, _structure_collection_factory)
    return converter
