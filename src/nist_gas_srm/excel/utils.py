from __future__ import annotations

import re
from contextlib import contextmanager
from functools import partial
from typing import TYPE_CHECKING, cast

import pandas as pd
from openpyxl.utils import column_index_from_string
from openpyxl.utils.dataframe import (
    dataframe_to_rows,  # pyright: ignore[reportUnknownVariableType]
)

if TYPE_CHECKING:
    from collections.abc import Callable, Container, Generator, Iterable, Sequence
    from io import BytesIO
    from pathlib import Path
    from typing import Any

    from openpyxl.cell.cell import Cell, MergedCell
    from openpyxl.styles.fills import PatternFill
    from openpyxl.workbook.workbook import Workbook
    from openpyxl.worksheet.worksheet import Worksheet


EXCEL_FILENAME_PATTERN = re.compile(
    r"srm(?P<srm_number>\d+)(?P<batch>\w*)_Series(?P<lot>\w*)_(.*).xls",
    flags=re.IGNORECASE,
)

strip_trailing_numbers = partial(re.compile(r"\.[1-9]+").sub, "")


def skipper(
    lower: int | None = None,
    upper: int | None = None,
    include: Container[int] | None = None,
) -> Callable[[int], bool]:
    def func(x: int) -> bool:
        return (
            (lower is not None and x < lower)
            or (upper is not None and x > upper)
            or (include is not None and x not in include)
        )

    return func


def maybe_dropna(df: pd.DataFrame | None, **kwargs: Any) -> pd.DataFrame | None:
    if df is not None:
        return cast("pd.DataFrame", df.dropna(**kwargs))
    return df


def get_frame(
    io: Any,
    sheet_name: str,
    how: Any = "all",
    **kwargs: Any,
) -> pd.DataFrame:
    return pd.read_excel(io, sheet_name=sheet_name, **kwargs).dropna(how=how)  # pyright: ignore[reportUnknownMemberType]


def validate_sheet_name(
    sheet_name: str | Iterable[str], excelfile: pd.ExcelFile | None
) -> str:
    """Find first sheet that exists"""
    if isinstance(sheet_name, str):
        # skip verify
        return sheet_name

    if excelfile is None:
        # get first, skip verify
        return next(iter(sheet_name))

    engine = cast("str | None", getattr(excelfile, "engine", None))
    book = cast("Any", excelfile.book)
    names: list[str]
    if engine == "xlrd":
        names = cast("list[str]", book.sheet_names())
    elif engine == "calamine":
        names = cast("list[str]", book.sheet_names)
    elif engine == "openpyxl":
        names = cast("list[str]", book.sheetnames)
    else:
        msg = f"Unknown engine {engine}"
        raise ValueError(msg)

    for sheet in sheet_name:
        if sheet in names:
            return sheet

    msg = f"Sheet(s) {sheet_name} not found in available sheets {names}."
    raise ValueError(msg)


def _get_value_from_worksheet(
    xls: pd.ExcelFile, sheet_name: str, rowx: int, colx: int | str
) -> Any:
    if isinstance(colx, str):
        colx = column_index_from_string(colx) - 1

    book = cast("Any", xls.book)
    engine = cast("str | None", getattr(xls, "engine", None))
    if engine == "xlrd":
        return book.sheet_by_name(sheet_name).cell_value(rowx=rowx, colx=colx)

    if engine == "openpyxl":
        return (
            book.get_sheet_by_name(sheet_name).cell(row=rowx + 1, column=colx + 1).value
        )

    if engine == "calamine":
        return book.get_sheet_by_name(sheet_name).to_python(skip_empty_area=False)[
            rowx
        ][colx]

    msg = f"Unknown engine={engine}"
    raise ValueError(msg)


def get_value_from_worksheet(
    xls: pd.ExcelFile,
    sheet_name: str,
    rowx: int,
    colx: int | str,
) -> Any:
    """
    Note that row and column are zero base indexed
    """
    try:
        return _get_value_from_worksheet(xls, sheet_name, rowx=rowx, colx=colx)
    except IndexError:
        return None


@contextmanager
def as_excelfile(
    path_or_excelfile: Path | BytesIO | pd.ExcelFile,
    **kwargs: Any,
) -> Generator[pd.ExcelFile]:
    if isinstance(path_or_excelfile, pd.ExcelFile):
        yield path_or_excelfile
    else:
        with pd.ExcelFile(path_or_excelfile, **kwargs) as xls:
            yield xls


def get_frame_with_len_check(
    path_or_excelfile: Path | BytesIO | pd.ExcelFile,
    sheet_name: str,
    usecols: str,
    rowx: int,
    colx: int | str,
    require_check: bool = True,
    **kwargs: Any,
) -> pd.DataFrame:

    with as_excelfile(path_or_excelfile) as xls:
        df = get_frame(xls, sheet_name=sheet_name, usecols=usecols, **kwargs)

        if require_check:
            if (
                val := get_value_from_worksheet(
                    xls, sheet_name=sheet_name, rowx=rowx, colx=colx
                )
            ) is None:
                msg = "No check value found"
                raise ValueError(msg)

            if (check := int(val)) != len(df):
                msg = f"Wrong check shape {check=} != {len(df)}"
                raise ValueError(msg)

    return df


def parse_excel_filename_to_metadata(name: str) -> dict[str, Any]:
    """
    Parse an excel filename to parameters
    """
    if (m := EXCEL_FILENAME_PATTERN.match(name)) is None:
        msg = f"Unable to parse ids from {name}"
        raise ValueError(msg)

    out = m.groupdict().copy()
    if not out["batch"]:
        out["batch"] = None

    return out


def optional_dataframe_func_wrapper(
    func: Callable[..., pd.DataFrame],
    xls: pd.ExcelFile,
    sheet_name: str,
    **kwargs: Any,
) -> pd.DataFrame | None:

    if sheet_name in xls.sheet_names:
        df = func(
            xls,
            sheet_name,
            **kwargs,
        )
        return None if df.empty else df
    return None


# * openpyxl
def get_fill_from_cell(cell: Cell | MergedCell) -> PatternFill:
    from copy import copy

    return cast("PatternFill", copy(cell.fill))


def validate_column(col: int | str) -> int:
    if isinstance(col, str):
        return column_index_from_string(col)
    return col


def _validate_start(start: tuple[int, int | str]) -> tuple[int, int]:
    row, col = start
    if isinstance(col, str):
        col = column_index_from_string(col)
    return (row, validate_column(col))


def simple_write_to_excel(
    obj: pd.DataFrame,
    worksheet: Worksheet,
    index: bool = False,
    header: bool = True,
    start: tuple[int, int | str] = (1, 1),
    fill_from: tuple[int, int | str] | None = (2, 1),
    rows: Sequence[int] | None = None,
    columns: Sequence[int | str] | None = None,
    extra_fill_columns: Sequence[int | str] | None = None,
) -> None:
    if obj.empty:
        return

    start = _validate_start(start)
    fill = (
        get_fill_from_cell(worksheet.cell(*_validate_start(fill_from)))
        if fill_from is not None
        else None
    )

    row_start, col_start = start

    columns_strict: Sequence[int] = (
        range(col_start, obj.shape[1] + col_start)
        if columns is None
        else [validate_column(col) for col in columns]
    )
    extra_fill_columns_: list[int] = (
        [validate_column(col) for col in extra_fill_columns]
        if extra_fill_columns
        else []
    )

    if rows is None:
        rows = range(row_start, obj.shape[0] + row_start + int(header))

    for r_idx, row in zip(
        rows, dataframe_to_rows(obj, index=index, header=header), strict=True
    ):
        for c_idx, value in zip(columns_strict, row, strict=True):
            target_cell = cast("Cell", worksheet.cell(row=r_idx, column=c_idx))
            target_cell.value = value
            if fill is not None:
                target_cell.fill = fill

        if extra_fill_columns and fill is not None:
            for c_idx in extra_fill_columns_:
                target_cell = cast("Cell", worksheet.cell(row=r_idx, column=c_idx))
                target_cell.fill = fill


@contextmanager
def xlsx_manager(
    path: Path, rich_text: bool = True, **kwargs: Any
) -> Generator[Workbook]:
    import openpyxl

    workbook = openpyxl.load_workbook(path, rich_text=rich_text, **kwargs)
    try:
        yield workbook
    finally:
        workbook.close()
