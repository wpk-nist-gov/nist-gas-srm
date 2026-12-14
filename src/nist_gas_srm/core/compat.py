from typing import cast

from pydantic import AliasChoices


def SQLAliasChoices(*args: str) -> str:  # ruff: ignore[invalid-function-name]
    return cast("str", AliasChoices(*args))
