from typing import cast

from pydantic import AliasChoices


def SQLAliasChoices(*args: str) -> str:  # ruff: ignore[non-lowercase-function-name]
    return cast("str", AliasChoices(*args))
