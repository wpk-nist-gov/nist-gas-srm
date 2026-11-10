from __future__ import annotations

from contextlib import nullcontext
from typing import TYPE_CHECKING

import numpy as np
import pandas as pd
import pytest

from nist_gas_srm.excel import utils as mod

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path
    from typing import Any

    from ..conftest import ExcelEngines


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        (
            "SRM2627a_SeriesI_CAG+CEC_CEC-RV6.4.xls",
            {
                "srm_number": "2627",
                "batch": "a",
                "lot": "I",
            },
        ),
        (
            "SRM2627_SeriesI_CAG+CEC_CEC-RV6.4.xls",
            {
                "srm_number": "2627",
                "batch": None,
                "lot": "I",
            },
        ),
    ],
)
def test_parse_excel_filename_to_metadata(name: str, expected: dict[str, str]) -> None:
    assert mod.parse_excel_filename_to_metadata(name) == expected


@pytest.mark.parametrize(
    ("rows", "params", "expected"),
    [
        ([0, 1, 2], {"lower": 1}, [True, False, False]),
        (
            range(3),
            {"upper": 1},
            [False, False, True],
        ),
        (range(3), {"include": [0, 2]}, [False, True, False]),
        (range(3), {"include": [0, 2], "upper": 1}, [False, True, True]),
    ],
)
def test_skipper(rows: list[int], params: dict[str, Any], expected: list[bool]) -> None:
    func = mod.skipper(**params)
    assert [func(x) for x in rows] == expected


@pytest.mark.parametrize(
    "df",
    [None, pd.DataFrame({"a": [1, 2, 3], "b": [1, np.nan, 3]})],
)
def test_maybe_dropna(df: pd.DataFrame | None) -> None:

    out = mod.maybe_dropna(df, how="any")

    if df is None:
        assert out is None

    else:
        assert out is not None
        pd.testing.assert_frame_equal(out, df.dropna(how="any"))


EXAMPLE_PATHS = ["example_data.xls", "example_data.xlsx"]


EXCEL_PATH_ENGINE_MARK = pytest.mark.parametrize(
    ("example_excelfile_path", "example_excelfile_engine"),
    [
        (
            "example_data.xls",
            "xlrd",
        ),
        (
            "example_data.xls",
            "calamine",
        ),
        (
            "example_data.xlsx",
            "openpyxl",
        ),
        (
            "example_data.xlsx",
            "calamine",
        ),
    ],
    indirect=["example_excelfile_path", "example_excelfile_engine"],
)


@EXCEL_PATH_ENGINE_MARK
def test_get_frame(
    example_excelfile_path: Path,
    example_excelfile_engine: ExcelEngines,
    example_excelfile: pd.ExcelFile,
) -> None:
    a = mod.get_frame(example_excelfile, sheet_name="Ratio Data", usecols="A:I")
    b = pd.read_excel(  # pyright: ignore[reportUnknownMemberType]
        example_excelfile_path,
        engine=example_excelfile_engine,
        sheet_name="Ratio Data",
        usecols="A:I",
    ).dropna(how="all")
    pd.testing.assert_frame_equal(a, b)


@EXCEL_PATH_ENGINE_MARK
@pytest.mark.parametrize(
    ("sheet_name", "rowx", "colx", "expected"),
    [
        ("Ratio Data", 16, "L", 472),
        ("Ratio Data", 16, "Y", None),
    ],
)
def test_get_value_from_worksheet(
    example_excelfile: pd.ExcelFile,
    sheet_name: str,
    rowx: int,
    colx: str | int,
    expected: Any,
) -> None:
    a = mod.get_value_from_worksheet(
        example_excelfile,
        sheet_name=sheet_name,
        rowx=rowx,
        colx=colx,
    )
    assert a == expected


@EXCEL_PATH_ENGINE_MARK
def test_as_excelfile(
    example_excelfile_path: Path,
    example_excelfile_engine: ExcelEngines,
) -> None:
    with mod.as_excelfile(
        example_excelfile_path, engine=example_excelfile_engine
    ) as xls:
        assert isinstance(xls, pd.ExcelFile)
        assert getattr(xls, "engine", None) == example_excelfile_engine


@EXCEL_PATH_ENGINE_MARK
@pytest.mark.parametrize(
    ("sheet_name", "expected"),
    [
        ("hello", nullcontext("hello")),
        ("RCertification", nullcontext("RCertification")),
        (
            ("hello", "RCertification"),
            nullcontext("RCertification"),
        ),
        (
            ("hello", "there"),
            pytest.raises(ValueError, match=r"Sheet.*"),
        ),
    ],
)
def test_validate_sheet_name(
    example_excelfile: pd.ExcelFile,
    sheet_name: str | Iterable[str],
    expected: Any,
) -> None:
    with expected as e:
        assert mod.validate_sheet_name(sheet_name, excelfile=example_excelfile) == e


@pytest.mark.parametrize(
    ("sheet_name", "expected"),
    [
        ("a", "a"),
        (("a", "b"), "a"),
    ],
)
def test_validate_sheet_name_no_excefile(sheet_name: Any, expected: str) -> None:
    assert mod.validate_sheet_name(sheet_name, None) == expected
