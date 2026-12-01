"""Validation routines."""

from __future__ import annotations

from math import isnan
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from typing import Any, TypeVar

    T = TypeVar("T")


# * Dataframe/excel utils
def nan_to_none(x: Any) -> Any:
    """Convert possible nan value to None"""
    if x is None or isinstance(x, str):
        return x

    try:  # pylint: disable=too-many-try-statements
        if isnan(x):
            return None
    except TypeError:
        pass
    return x


def validate_timestamp(x: str | None) -> str:
    if x is None:
        from datetime import UTC, datetime

        return str(datetime.now(UTC))

    return x


def test_out(x: Any) -> Any:
    if x is None:
        return False

    if isinstance(x, str):
        x = x.lower().strip()

        if not x or x == "in":
            return False
        if x == "out":
            return True
        msg = f"Bad string value {x}"
        raise ValueError(msg)

    if isinstance(x, bool):
        return x

    try:  # pylint: disable=too-many-try-statements)
        if isnan(x):
            return False
    except TypeError:
        pass

    return x


def no_null(x: T) -> T:
    import numpy as np
    import pandas as pd

    if np.any(pd.isnull(cast("np.ndarray[Any, Any]", x))):
        msg = "Null values found"
        raise ValueError(msg)
    return x


def like_string(query: str) -> tuple[bool, str]:
    r"""
    Prepare string for "like" comparison.

    Examples
    --------
    >>> like_string(r"a*bc")
    (True, 'a%bc')

    >>> like_string(r"a\*bc")
    (False, 'a*bc')
    """

    import re

    # first, check for any unescaped * or ?
    if re.search(r"[^\\][*?]", query) is None:
        # No unescaped * or ?.
        query = query.replace(r"\*", "*").replace(r"\?", "?")
        return False, query

    # Have unescaped * or ?
    query = (
        query
        .replace(r"\*", r"#DUMMYSTAR")
        .replace(r"\?", r"#DUMMYQUESTION")
        .replace(r"_", r"\_")
        .replace(r"%", r"\%")
        .replace(r"?", r"_")
        .replace(r"*", r"%")
        .replace(r"#DUMMYSTAR", "*")
        .replace(r"#DUMMYQUESTION", "?")
    )

    return True, query


def possible_int_to_str(s: Any) -> str:
    if isinstance(s, str):
        return s
    return str(int(s))


def normalize_year(v: Any, cutoff: int = 50) -> Any:
    # Handle strings like "98" or "2024" (and ignore non-numeric strings so Pydantic fails normally)
    if isinstance(v, str):
        v = v.strip()
        if not v.isdigit():
            return v
        v = int(v)

    # Expand 2-digit integers (0-99) to 4-digit years
    # Adjust the cutoff (e.g., 50) depending on whether you are handling birth years or future dates
    if isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 99:  # ruff: ignore[magic-value-comparison]
        return 2000 + v if v <= cutoff else 1900 + v

    return v
