"""Utilities."""

from __future__ import annotations

import itertools
import operator
import re
from collections.abc import MutableMapping
from pathlib import Path
from typing import TYPE_CHECKING, cast

from .missing import MISSING

if TYPE_CHECKING:
    from collections.abc import Callable, Hashable, Iterable, Mapping
    from typing import Any, TypeVar

    from .missing import MissingType

    T = TypeVar("T")


JSON_PATTERN = re.compile(r".*\{.*\}.*", flags=re.DOTALL)

SRM_PATTERN = re.compile(
    r"""
    (?:srm)?        # Optional prefix
    \s*             # Optional whitespace
    (?P<srm_number> # SRM number
    \d+
    )
    \s*             # Optional whitespace
    (?P<batch>      # Optional batch
    \w+
    )?
    (?:-            # Lot number
    (?P<lot>
        [a-z0-9_-]+
    )
    )?
    (?:\.(r|v)      # Optional revision/version
    (?P<version>
        \S+
    )
    )?
    """,
    flags=re.IGNORECASE | re.VERBOSE,
)

LOT_TEMPLATE_PATTERN = re.compile(
    r"""
    (?P<series>\d+)
    -
    (?P<lot>[a-z]+)
    -
    (?P<sample>\d+)
    """,
    flags=re.IGNORECASE | re.VERBOSE,
)


LOT_TEMPLATE_FALLBACK_PATTERN = re.compile(
    r"""
    (?P<series>\d+)
    -
    (?P<sample>\d+)
    -
    (?P<lot>[a-z]+)
    """,
    flags=re.IGNORECASE | re.VERBOSE,
)


def parse_nist_serial_number(s: str) -> dict[str, str]:
    for pattern in (LOT_TEMPLATE_PATTERN, LOT_TEMPLATE_FALLBACK_PATTERN):
        if (m := pattern.match(s)) is not None:
            return m.groupdict()

    msg = f"Failed to parse nist serial number {s}"
    raise ValueError(msg)


def infer_lot_from_nist_serial_number(s: str) -> str:
    """Convert sample id to lot"""
    d = parse_nist_serial_number(s)
    return f"{d['series']}-{d['lot']}-{'X' * len(d['sample'])}"


def flatten_dict(
    d: MutableMapping[str, Any], parent_key: str = "", sep: str = "."
) -> dict[str, Any]:
    """Convert nested dict to flat dict."""
    items: list[tuple[str, Any]] = []
    for k, v in d.items():
        # Combine the parent key with the current key
        new_key = f"{parent_key}{sep}{k}" if parent_key else k

        # If the value is another dictionary, recurse deeper
        if isinstance(v, MutableMapping):
            items.extend(
                flatten_dict(
                    cast("MutableMapping[str, Any]", v), new_key, sep=sep
                ).items()
            )
        else:
            items.append((new_key, v))

    return dict(items)


def unflatten_dict(flat_dict: dict[str, Any], separator: str = ".") -> dict[str, Any]:
    """Convert flat dict to nested dict"""
    expanded_dict: dict[str, Any] = {}

    for flat_key, value in flat_dict.items():
        # Split the compound key into individual keys
        keys = flat_key.split(separator)
        current_level = expanded_dict

        # Traverse and build the inner dictionaries
        for key in keys[:-1]:
            if key not in current_level:
                current_level[key] = {}
            current_level = current_level[key]

        # Assign the value to the deepest key
        current_level[keys[-1]] = value

    return expanded_dict


def get_in(
    keys: str | Iterable[Hashable],
    nested_dict: Mapping[Any, Any],
    *,
    split: str | None = ".",
    default: Any | MissingType = MISSING,
    factory: Callable[[], Any] | None = None,
) -> Any:
    """
    >>> foo = {"a": {"b": {"c": 1}}}
    >>> get_in(["a", "b"], foo)
    {'c': 1}

    """
    from functools import reduce

    if isinstance(keys, str):
        keys = [keys]

    if split is not None:
        keys = itertools.chain.from_iterable(
            cast(
                "Iterable[Hashable]", key.split(split) if isinstance(key, str) else key
            )
            for key in keys
        )

    try:
        return reduce(
            cast("Callable[..., Any]", operator.getitem),
            keys,
            nested_dict,
        )
    except (KeyError, IndexError, TypeError):
        if factory is not None:
            return factory()
        if default is not MISSING:
            return default

    msg = f"Keys {list(keys)} not found and no default or factory"
    raise ValueError(msg)


def maybe_get_path(x: Any) -> Path | str:
    try:
        return Path(x)
    except TypeError:
        return str(x)
