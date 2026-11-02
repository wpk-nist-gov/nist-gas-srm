from __future__ import annotations

from contextlib import nullcontext
from typing import TYPE_CHECKING

import pytest

from nist_gas_srm.core import utils as mod

if TYPE_CHECKING:
    from collections.abc import Hashable, Iterable
    from typing import Any


@pytest.mark.parametrize(
    ("nested", "flat"),
    [
        (
            {"a": {"b": 1, "c": {"d": 2}}},
            {"a.b": 1, "a.c.d": 2},
        )
    ],
)
def test_flatten_dict(nested: dict[str, Any], flat: dict[str, Any]) -> None:

    assert mod.flatten_dict(nested) == flat
    assert mod.unflatten_dict(flat) == nested


@pytest.mark.parametrize(
    "nested",
    [{"a": {"b": 1, "c": {"d": 2}}}],
)
@pytest.mark.parametrize(
    ("keys", "kwargs", "expected"),
    [
        (
            ("a", "b"),
            {"split": None},
            nullcontext(1),
        ),
        ("a.b", {}, nullcontext(1)),
        (
            ("a", "c.d"),
            {},
            nullcontext(2),
        ),
        (
            "a.c.d",
            {},
            nullcontext(2),
        ),
        (
            "a.b.c",
            {"default": "hello"},
            nullcontext("hello"),
        ),
        (
            "a.b.c",
            {"factory": lambda: "there"},
            nullcontext("there"),
        ),
        (
            "a.b.c",
            {},
            pytest.raises(
                ValueError, match=r"Keys .* not found and no default or factor"
            ),
        ),
    ],
)
def test_get_in(
    nested: dict[str, Any],
    keys: Iterable[Hashable],
    kwargs: dict[str, Any],
    expected: Any,
) -> None:
    with expected as out:
        assert mod.get_in(keys, nested, **kwargs) == out
