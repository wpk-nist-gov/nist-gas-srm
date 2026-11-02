# pyright: reportUnreachable=false

import sys

if sys.version_info >= (3, 12):
    from typing import override
else:
    from typing_extensions import override


if sys.version_info >= (3, 15):
    from typing import TypedDict
else:
    from typing_extensions import TypedDict

__all__ = [
    "TypedDict",
    "override",
]
