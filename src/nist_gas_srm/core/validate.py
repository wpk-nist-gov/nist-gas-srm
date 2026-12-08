"""Validation routines."""

from __future__ import annotations

from logging import getLogger
from math import isnan
from typing import TYPE_CHECKING, cast

from .utils import LOT_TEMPLATE_PATTERN

if TYPE_CHECKING:
    from typing import Any, TypeVar

    import pandas as pd

    T = TypeVar("T")


logger = getLogger(__name__)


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


def nist_serial(s: str | None) -> str | None:
    if s is None or LOT_TEMPLATE_PATTERN.match(s) is not None:
        return s
    msg = f"Serial {s} invalid"
    raise ValueError(msg)


def verify_dataframe_nist_serial_number(
    df: pd.DataFrame | None,
    serial_name: str = "SampleID",
    number_name: str = "SampleNo",
    fail_fast: bool = False,
    prefix: str = "",
) -> None:
    if df is None:
        return

    from .utils import parse_nist_serial_number

    errors: list[tuple[Any, Any]] = []
    for _, (serial, number) in df[[serial_name, number_name]].iterrows():
        n = parse_nist_serial_number(serial)["sample"]
        if int(n) != int(number):
            errors.append((serial, number))
            if fail_fast:
                break

    if errors:
        msg = f"{prefix}Bad SampleID/SampleNo."
        for error in errors:
            logger.error("%sSampleID %s inconsistent with SampleNo %s", prefix, *error)
            msg += f"\n  SampleID {error[0]} inconsistent with SampleNo {error[1]}."
        raise ValueError(msg)
