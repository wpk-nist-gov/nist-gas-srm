"""srm models"""
# ruff:file-ignore[manual-from-import]

from collections.abc import Iterable
from datetime import UTC, datetime
from functools import partial
from typing import (
    TYPE_CHECKING,
    Annotated,
    Any,
    ClassVar,
    Self,
    TypeAlias,
    cast,
)

from openpyxl import Workbook
from pydantic import BeforeValidator
from sqlalchemy import Column, DateTime
from sqlalchemy.ext.hybrid import hybrid_property
from sqlmodel import (
    VARCHAR,
    Field,
    SQLModel,
    UniqueConstraint,
    col,
)
from sqlmodel._compat import SQLModelConfig  # ruff:ignore[import-private-name]

# pylint: disable=consider-using-from-import
import nist_gas_srm.basemodels.measurements as measurements
import nist_gas_srm.basemodels.rcert as rcert
import nist_gas_srm.basemodels.standard_analysis as stdanal
from nist_gas_srm import excel
from nist_gas_srm.core import validate
from nist_gas_srm.core.missing import MISSING
from nist_gas_srm.core.typing import SubTableType
from nist_gas_srm.core.utils import (
    JSON_PATTERN,
    SRM_PATTERN,
    infer_lot_from_nist_serial_number,
)

from .keys import IDPrimaryKeyPublic
from .utils import (
    LowerString,
    OptionalLowerString,
    srm_params_to_srm_query,
)

if TYPE_CHECKING:
    from io import BytesIO
    from pathlib import Path

    import pandas as pd
    from openpyxl.cell.cell import Cell


class Message(SQLModel):
    """Generic message"""

    message: str


class FromSRMQuery(SQLModel):
    @classmethod
    def from_srm_query(cls, srm_query: str | Self, **kwargs: Any) -> Self:
        """
        Match patterns like:

        "{srm_number}{batch}?-{lot}" with batch/lot optional

        or

        '{"srm_number": ...., "batch": ..., "lot": ...}'

        """

        if not isinstance(srm_query, str):
            return srm_query

        if JSON_PATTERN.match(srm_query) is not None:
            out = cls.model_validate_json(srm_query)
            if kwargs:
                return cls.model_validate(out, update=kwargs)
            return out

        if (m := SRM_PATTERN.match(srm_query)) is not None:
            return cls.model_validate(
                {k: v for k, v in m.groupdict().items() if v is not None},
                update=kwargs,
            )
        return cls.model_validate(kwargs)

    @classmethod
    def validate_srm_query_maybe_like(
        cls, srm_query: str | Self
    ) -> tuple[bool, str | Self]:

        if not isinstance(srm_query, str):
            return False, srm_query

        if JSON_PATTERN.match(srm_query) is not None:
            return False, cls.model_validate_json(srm_query)

        return validate.like_string(srm_query)

    @classmethod
    def from_srm_queries(cls, srm_queries: Iterable[str | Self]) -> list[Self]:
        if isinstance(srm_queries, str):
            srm_queries = [srm_queries]
        return [cls.from_srm_query(srm_query) for srm_query in srm_queries]

    @classmethod
    def from_params_exclude_none(cls, **kwargs: Any) -> Self:
        kwargs = {k: v for k, v in kwargs.items() if v is not None}
        return cls.model_validate(kwargs)

    @classmethod
    def from_params_exclude_missing(cls, **kwargs: Any) -> Self:
        kwargs = {k: v for k, v in kwargs.items() if v is not MISSING}
        return cls.model_validate(kwargs)


class SRMBase(SQLModel):
    """Metadata base class"""

    __table_args__ = (
        UniqueConstraint(
            "srm_number",
            "batch",
            "lot",
            "fy",
            "version",
            "analyte",
            "diluent",
            name="unique_user_product",
        ),
    )

    model_config = SQLModelConfig(ignored_types=(hybrid_property,))

    nominal: str | None = Field(sa_column=Column("nominal", VARCHAR), default=None)
    units: str = "ppm"

    srm_number: int = Field(index=True)
    batch: OptionalLowerString = None
    lot: LowerString
    fy: Annotated[int | None, BeforeValidator(validate.normalize_year)] = None
    version: str | None = None
    analyte: str | None = None
    diluent: str | None = None

    source: str | None = None
    timestamp: Annotated[datetime, BeforeValidator(validate.validate_timestamp)] = (
        Field(
            sa_column=Column(DateTime(timezone=True), nullable=False),
            default_factory=lambda: datetime.now(UTC),
        )
    )

    @hybrid_property
    def srm_string_id(self) -> str:
        return srm_params_to_srm_query(
            srm_number=self.srm_number, batch=self.batch, lot=self.lot
        )

    @srm_string_id.inplace.expression
    @classmethod
    def _srm_string_id_expression(cls) -> Any:
        from sqlalchemy import String, func

        return func.concat(
            func.cast(col(cls.srm_number), String),
            func.coalesce(cls.batch, ""),
            func.concat("-", cls.lot),
        )


class SRMPublic(SRMBase, IDPrimaryKeyPublic):
    pass


class SRMCreate(SRMBase, FromSRMQuery):
    sheet_name: ClassVar[excel.interface.SheetNames] = excel.interface.SheetNames.ratio

    # NOTE row and column are base 1, NOT base 0
    row_column_mapping: ClassVar[dict[str, tuple[int, int]]] = {
        "srm_query": (21, 11),
        "nominal": (22, 11),
        "units": (23, 11),
    }

    @classmethod
    def from_excel(
        cls, excelfile_or_path: "Path | BytesIO | pd.ExcelFile", **kwargs: Any
    ) -> Self:
        with excel.utils.as_excelfile(excelfile_or_path) as excelfile:
            get_value = partial(
                excel.utils.get_value_from_worksheet,
                xls=excelfile,
                sheet_name=excel.utils.validate_sheet_name(
                    cls.sheet_name.value, excelfile
                ),
            )

            data = {
                k: validate.possible_int_to_str(get_value(rowx=rowx - 1, colx=colx - 1))
                for k, (rowx, colx) in cls.row_column_mapping.items()
            }

            if (lot_template := get_value(rowx=2 - 1, colx=1 - 1)) is None:
                msg = "No samples to infer lot from"
                raise ValueError(msg)

        srm_query = data.pop("srm_query")

        data["lot"] = infer_lot_from_nist_serial_number(lot_template)

        data.update(kwargs)
        return cls.from_srm_query(srm_query, **data)

    def meta_to_excel(self, workbook: Workbook) -> None:
        """Write metadata to excel object"""
        data = {
            "srm_query": f"SRM {self.srm_number}{self.batch or ''}",
            "nominal": self.nominal or "",
            "units": self.units or "",
        }

        worksheet = workbook[
            excel.utils.validate_sheet_name(self.sheet_name.value, None)
        ]

        for key, (rowx, colx) in self.row_column_mapping.items():
            if key in data:
                target_cell = cast("Cell", worksheet.cell(row=rowx, column=colx))
                target_cell.value = data[key]


class SRMUpdate(SQLModel):
    name: str | None = None
    timestamp: datetime | None = None


class SRMQuery(FromSRMQuery):
    srm_number: int | None = None
    batch: OptionalLowerString = None
    lot: OptionalLowerString = None
    fy: Annotated[int | None, BeforeValidator(validate.normalize_year)] = None
    version: str | None = None
    analyte: str | None = None
    diluent: str | None = None


class SRMQueryFuzzy(SQLModel):
    srm_number: int | str | None = None
    batch: OptionalLowerString = None
    lot: OptionalLowerString = None
    version: OptionalLowerString = None


# * Public combinations
class SRMCompletePublic(SRMPublic):
    measurements: measurements.MeasurementsCompletePublic
    standard_analysis: stdanal.StandardAnalysisCompletePublic
    rcert: rcert.RCertCompletePublic


class SRMMeasurementsCompletePublic(SRMPublic):
    measurements: measurements.MeasurementsCompletePublic


class SRMStandardAnalysisCompletePublic(SRMPublic):
    standard_analysis: stdanal.StandardAnalysisCompletePublic


class SRMRCertCompletePublic(SRMPublic):
    rcert: rcert.RCertCompletePublic


class SRMMeasurementsPublic(SRMPublic):
    measurements: measurements.MeasurementsPublic


class SRMStandardAnalysisPublic(SRMPublic):
    standard_analysis: stdanal.StandardAnalysisPublic


class SRMRCertPublic(SRMPublic):
    rcert: rcert.RCertPublic


# * Create combinations
class SRMCompleteCreate(SRMCreate):
    measurements: measurements.MeasurementsCompleteCreate
    standard_analysis: stdanal.StandardAnalysisCompleteCreate
    rcert: rcert.RCertCompleteCreate


class SRMMeasurementsCompleteCreate(SRMCreate):
    measurements: measurements.MeasurementsCompleteCreate


class SRMStandardAnalysisCompleteCreate(SRMCreate):
    standard_analysis: stdanal.StandardAnalysisCompleteCreate


class SRMRCertCompleteCreate(SRMCreate):
    rcert: rcert.RCertCompleteCreate


class SRMMeasurementsCreate(SRMCreate):
    measurements: measurements.MeasurementsCreate


class SRMStandardAnalysisCreate(SRMCreate):
    standard_analysis: stdanal.StandardAnalysisCreate


class SRMRCertCreate(SRMCreate):
    rcert: rcert.RCertCreate


SRMPublicTypes: TypeAlias = (
    SRMPublic
    | SRMCompletePublic
    | SRMMeasurementsPublic
    | SRMMeasurementsCompletePublic
    | SRMStandardAnalysisPublic
    | SRMStandardAnalysisCompletePublic
    | SRMRCertPublic
    | SRMRCertCompletePublic
)


PUBLIC_TYPES_COMPLETE_SUBTABLE_MAPPING: dict[
    tuple[SubTableType, bool], type[SRMPublicTypes]
] = {
    (None, False): SRMPublic,
    (None, True): SRMCompletePublic,
    ("measurements", False): SRMMeasurementsPublic,
    ("measurements", True): SRMMeasurementsCompletePublic,
    ("standard-analysis", False): SRMStandardAnalysisPublic,
    ("standard-analysis", True): SRMStandardAnalysisCompletePublic,
    ("rcert", False): SRMRCertPublic,
    ("rcert", True): SRMRCertCompletePublic,
}
