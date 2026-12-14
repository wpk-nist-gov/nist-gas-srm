"""RCertification model"""
# ruff:file-ignore[commented-out-code,missing-todo-link,line-contains-todo]

import uuid
from typing import Annotated, TypeAlias, cast

import pandas as pd
from openpyxl import Workbook
from pydantic import BeforeValidator
from sqlmodel import (
    Field,
    SQLModel,
)
from sqlmodel._compat import SQLModelConfig  # ruff:ignore[import-private-name]

from nist_gas_srm.core import validate
from nist_gas_srm.core.compat import SQLAliasChoices
from nist_gas_srm.core.typing_compat import override
from nist_gas_srm.excel.interface import SheetNames, SQLDataFrameInterface
from nist_gas_srm.excel.utils import (
    get_value_from_worksheet,
    maybe_dropna,
    simple_write_to_excel,
    skipper,
)

from .keys import (
    IDPrimaryKeyPublic,
    SRMForeignKey,
    SRMForeignKeyUpdate,
)
from .utils import (
    TestOutAnn,
    TestOutOptionalAnn,
    to_pascal,
)


# * RCertification ---------------------------------------------------------------------
class RCertForeignKey(SQLModel):
    rcert_id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        nullable=False,
        foreign_key="rcert_table.id",
        ondelete="CASCADE",
        validation_alias="rcert_id",
    )


class _RCertForeignKeyUpdate(SQLModel):
    # rcert_id: uuid.UUID
    pass


# ** RCert
# NOTE(wpk): include SQLModel here to make linter happy
class RCertBase(SRMForeignKey, SQLModel):
    """Points back to srm_table"""


class RCertPublic(RCertBase, IDPrimaryKeyPublic):
    pass


class RCertCreate(RCertBase):
    pass


class RCertUpdate(SRMForeignKeyUpdate):
    pass


# ** SRMValues
# Each of these point back to rcert
class RCertSRMValuesBase(RCertForeignKey):
    """RCert.srm_values"""

    model_config = SQLModelConfig(populate_by_name=True)

    value: float = Field(validation_alias="SRM Value")
    uncert: float = Field(validation_alias="SRM uncertainty")
    uncert_ci95: float = Field(validation_alias="SRM 95 % C.L.")
    uhistorical: Annotated[float | None, BeforeValidator(validate.nan_to_none)] = Field(
        # TODO(wpk): total hack for now.  Just map Degrees of Freedom to uHistorical
        validation_alias=SQLAliasChoices("uHistorical", "Degrees of Freedom"),
    )

    ls_value: float = Field(validation_alias="LS Value")
    ls_uncert: float = Field(validation_alias="LS uncertainty")
    ls_uncert_ci95: float = Field(validation_alias="LS 95 % C.L.")


class RCertSRMValuesPublic(RCertSRMValuesBase, IDPrimaryKeyPublic):
    pass


class RCertSRMValuesCreate(RCertSRMValuesBase, SQLDataFrameInterface):
    dataframe_name = "rcert.srm_values"
    sheet_name = SheetNames.rcert

    @classmethod
    def excel_to_dataframe_transposed(
        cls, excelfile: pd.ExcelFile
    ) -> pd.DataFrame | None:
        return cls._get_optional_frame(
            excelfile,
            usecols="A:B",
            header=None,
            skiprows=skipper(include={47, 48, 49, 52, 53, 54, 55}),
            names=["name", "value"],
        )

    @override
    @classmethod
    def excel_to_dataframe(cls, excelfile: pd.ExcelFile) -> pd.DataFrame | None:
        if (df := cls.excel_to_dataframe_transposed(excelfile)) is None:
            return df
        new = cast(
            "pd.DataFrame",
            pd.pivot(df.assign(dummy=0).set_index("dummy"), columns="name")["value"],
        )

        return new.rename_axis(columns=None, index=None)

    @override
    @classmethod
    def dataframe_to_excel(cls, obj: pd.DataFrame, workbook: Workbook) -> None:
        """Simplest case"""
        if obj.empty:
            return
        keys = [k for k in cls.colnames_to_dbnames() if k != "rcert_id"]
        df = obj[keys].T.reset_index()
        simple_write_to_excel(
            df,
            worksheet=workbook[cls.validated_sheet_name()],
            start=(48, "A"),
            fill_from=(48, "A"),
            header=False,
            rows=[48, 49, 50, 53, 54, 55, 56],
        )


class RCertSRMValuesUpdate(_RCertForeignKeyUpdate):
    value: float | None = None
    uncert: float | None = None
    uncert_ci95: float | None = None
    uhistorical: Annotated[float | None, BeforeValidator(validate.nan_to_none)] = None

    ls_value: float | None = None
    ls_uncert: float | None = None
    ls_uncert_ci95: float | None = None


# ** Historical values
class RCertHistoricalValuesBase(RCertForeignKey):
    model_config = SQLModelConfig(populate_by_name=True)

    value: float = Field(validation_alias="Value")
    uncert: float = Field(validation_alias=SQLAliasChoices("u(Value)", "u"))
    uncert_ci95: float = Field(validation_alias=SQLAliasChoices("U95(Value)", "U95"))


class RCertHistoricalValuesPublic(RCertHistoricalValuesBase, IDPrimaryKeyPublic):
    pass


class RCertHistoricalValuesCreate(RCertHistoricalValuesBase, SQLDataFrameInterface):
    dataframe_name = "rcert.historical_values"
    sheet_name = SheetNames.rcert

    @classmethod
    def excel_to_dataframe_transposed(
        cls, excelfile: pd.ExcelFile
    ) -> pd.DataFrame | None:
        return cls._get_optional_frame(
            excelfile,
            usecols="G:H",
            header=None,
            skiprows=skipper(include={79, 80, 81}),
            names=["name", "value"],
        )

    @override
    @classmethod
    def excel_to_dataframe(cls, excelfile: pd.ExcelFile) -> pd.DataFrame | None:
        if (df := cls.excel_to_dataframe_transposed(excelfile)) is None:
            return df
        new = cast(
            "pd.DataFrame",
            pd.pivot(df.assign(dummy=0).set_index("dummy"), columns="name")["value"],
        )
        new = new.rename_axis(columns=None, index=None).dropna(how="all")
        if len(new) > 0:
            return new
        return None

    @override
    @classmethod
    def dataframe_to_excel(cls, obj: pd.DataFrame, workbook: Workbook) -> None:
        """Simplest case"""
        if obj.empty:
            return
        keys = [k for k in cls.colnames_to_dbnames() if k != "rcert_id"]
        df = obj[keys].T.reset_index()
        simple_write_to_excel(
            df,
            worksheet=workbook[cls.validated_sheet_name()],
            start=(80, "G"),
            fill_from=(79, "G"),
            header=False,
            rows=[80, 81, 82],
        )


class RCertHistoricalValuesUpdate(_RCertForeignKeyUpdate):
    value: float | None = None
    uncert: float | None = None
    uncert_ci95: float | None = None


# ** Standard Values
class RCertStandardsValuesBase(RCertForeignKey):
    """Rcert.standards_values"""

    model_config = SQLModelConfig(populate_by_name=True)

    primary_standard: int = Field(validation_alias="Primary Standards")
    value: float = Field(validation_alias="Value")
    uncert: float = Field(validation_alias="Uncert (k=2)")
    predicted: float = Field(validation_alias="Predicted")
    predicted_uncert: float = Field(validation_alias="Predicted Uncert (k=2)")


class RCertStandardsValuesPublic(RCertStandardsValuesBase, IDPrimaryKeyPublic):
    pass


class RCertStandardsValuesCreate(RCertStandardsValuesBase, SQLDataFrameInterface):
    dataframe_name = "rcert.standards_values"
    sheet_name = SheetNames.rcert

    @override
    @classmethod
    def excel_to_dataframe(cls, excelfile: pd.ExcelFile) -> pd.DataFrame | None:
        out = cls._get_optional_frame(
            excelfile,
            strip_trailing_numbers=True,
            usecols="A:E",
            skiprows=skipper(lower=58, upper=68),
        )

        if out is not None:
            columns = list(out.columns)
            columns[-1] = "Predicted " + columns[-1]
            out.columns = columns

            out = maybe_dropna(out, how="all", subset=out.columns[1:])

        return out

    @override
    @classmethod
    def dataframe_to_excel(cls, obj: pd.DataFrame, workbook: Workbook) -> None:
        """Simplest case"""
        simple_write_to_excel(
            obj,
            worksheet=workbook[cls.validated_sheet_name()],
            start=(60, "A"),
            fill_from=(60, "B"),
            header=False,
        )


class RCertStandardsValuesUpdate(_RCertForeignKeyUpdate):
    value: float | None = None
    uncert: float | None = None
    predicted: float | None = None
    predicted_uncert: float | None = None


# ** Additional lot standards
_ADDITIONAL_LOT_STANDARDS_ALIASES = ["Additional LSs", "Additional Lot Standards"]


class RCertAdditionalLotStandardsBase(RCertForeignKey):
    model_config = SQLModelConfig(populate_by_name=True)

    name: str = Field(
        validation_alias=SQLAliasChoices(*_ADDITIONAL_LOT_STANDARDS_ALIASES)
    )
    number: int = Field(validation_alias="LS #")

    value: float = Field(validation_alias="Value")
    uncert: float = Field(validation_alias="Uncert")
    uncert_ci95: float = Field(validation_alias="95% CI")  # 95 % confidence interval


class RCertAdditionalLotStandardsPublic(
    RCertAdditionalLotStandardsBase, IDPrimaryKeyPublic
):
    pass


class RCertAdditionalLotStandardsCreate(
    RCertAdditionalLotStandardsBase, SQLDataFrameInterface
):
    dataframe_name = "rcert.additional_lot_standards"
    sheet_name = SheetNames.rcert

    @override
    @classmethod
    def excel_to_dataframe(cls, excelfile: pd.ExcelFile) -> pd.DataFrame | None:

        # Check if have correct table.
        # Older versions of R script do not create the AdditionalLotStandards table
        if (
            get_value_from_worksheet(
                excelfile, cls.validated_sheet_name(excelfile), rowx=71, colx="A"
            )
            not in _ADDITIONAL_LOT_STANDARDS_ALIASES
        ):
            return None

        return cls._get_optional_frame(
            excelfile, usecols="A:E", skiprows=skipper(lower=71, upper=75)
        )

    @override
    @classmethod
    def dataframe_to_excel(cls, obj: pd.DataFrame, workbook: Workbook) -> None:
        """Simplest case"""
        simple_write_to_excel(
            obj,
            worksheet=workbook[cls.validated_sheet_name()],
            start=(73, "A"),
            fill_from=(73, "B"),
            header=False,
        )


class RCertAdditionalLotStandardsUpdate(_RCertForeignKeyUpdate):
    name: str | None = None
    number: int | None = None
    value: float | None = None
    uncert: float | None = None
    uncert_ci95: float | None = None


# ** Cylinder results
class RCertCylinderResultsBase(RCertForeignKey):
    model_config = SQLModelConfig(populate_by_name=True)

    serial: Annotated[str, BeforeValidator(validate.nist_serial)] = Field(
        index=True, validation_alias="Sample"
    )
    value: float = Field(validation_alias="Value")
    uncert: float = Field(validation_alias=SQLAliasChoices("Uncert", "uncertainty"))
    uncert_ci95: float = Field(validation_alias="95% CI")


class RCertCylinderResultsPublic(RCertCylinderResultsBase, IDPrimaryKeyPublic):
    model_config = SQLModelConfig(populate_by_name=True)


class RCertCylinderResultsCreate(RCertCylinderResultsBase, SQLDataFrameInterface):
    dataframe_name = "rcert.cylinder_results"
    sheet_name = SheetNames.rcert

    @override
    @classmethod
    def excel_to_dataframe(cls, excelfile: pd.ExcelFile) -> pd.DataFrame | None:
        return cls._get_optional_frame(
            excelfile,
            usecols="M:P",
            skiprows=46,
            strip_trailing_numbers=True,
        )

    @override
    @classmethod
    def dataframe_to_excel(cls, obj: pd.DataFrame, workbook: Workbook) -> None:
        """Simplest case"""
        simple_write_to_excel(
            obj,
            worksheet=workbook[cls.validated_sheet_name()],
            start=(48, "M"),
            fill_from=(47, "M"),
            header=False,
            extra_fill_columns=["Q", "R", "S", "T", "U"],
        )


class RCertCylinderResultsUpdate(_RCertForeignKeyUpdate):
    serial: Annotated[str | None, BeforeValidator(validate.nist_serial)] = None
    value: float | None = None
    uncert: float | None = None
    uncert_ci95: float | None = None


# ** Historical cylinder results
class RCertHistoricalCylinderResultsBase(RCertCylinderResultsBase):
    pass


class RCertHistoricalCylinderResultsPublic(
    RCertHistoricalCylinderResultsBase, IDPrimaryKeyPublic
):
    model_config = SQLModelConfig(populate_by_name=True)


class RCertHistoricalCylinderResultsCreate(
    RCertHistoricalCylinderResultsBase, SQLDataFrameInterface
):
    dataframe_name = "rcert.historical_cylinder_results"
    sheet_name = SheetNames.rcert

    @override
    @classmethod
    def excel_to_dataframe(cls, excelfile: pd.ExcelFile) -> pd.DataFrame | None:

        # check for historical values table
        if (
            get_value_from_worksheet(
                excelfile, cls.validated_sheet_name(excelfile), rowx=46, colx="W"
            )
            != "Sample"
        ):
            return None

        return cls._get_optional_frame(
            excelfile,
            usecols="W:Z",
            skiprows=46,
            strip_trailing_numbers=True,
        )

    @override
    @classmethod
    def dataframe_to_excel(cls, obj: pd.DataFrame, workbook: Workbook) -> None:
        """Simplest case"""
        simple_write_to_excel(
            obj,
            worksheet=workbook[cls.validated_sheet_name()],
            start=(48, "W"),
            fill_from=(47, "W"),
            header=False,
            extra_fill_columns=["AA", "AB", "AC", "AD", "AE"],
        )


class RCertHistoricalCylinderResultsUpdate(RCertCylinderResultsUpdate):
    pass


# ** Analysis function coefficients
class RCertAnalysisFunctionCoefficientsBase(RCertForeignKey):
    order: int
    value: float
    uncert: float


class RCertAnalysisFunctionCoefficientsPublic(
    RCertAnalysisFunctionCoefficientsBase, IDPrimaryKeyPublic
):
    pass


class RCertAnalysisFunctionCoefficientsCreate(
    RCertAnalysisFunctionCoefficientsBase, SQLDataFrameInterface
):
    dataframe_name = "rcert.analysis_function_coefficients"
    sheet_name = SheetNames.rcert

    @override
    @classmethod
    def excel_to_dataframe(cls, excelfile: pd.ExcelFile) -> pd.DataFrame | None:
        out = maybe_dropna(
            cls._get_optional_frame(
                excelfile,
                usecols="G:H",
                skiprows=skipper(lower=46, upper=50),
                names=["value", "uncert"],
            ),
            how="all",
        )
        if out is not None:
            out = out.assign(order=range(len(out)))
        return out

    @override
    @classmethod
    def dataframe_to_excel(cls, obj: pd.DataFrame, workbook: Workbook) -> None:
        """Simplest case"""
        simple_write_to_excel(
            obj.drop("order", axis=1),
            worksheet=workbook[cls.validated_sheet_name()],
            start=(48, "G"),
            fill_from=(48, "G"),
            header=False,
        )


class RCertAnalysisFunctionCoefficientsUpdate(_RCertForeignKeyUpdate):
    order: int | None = None
    value: float | None = None
    uncert: float | None = None


# ** Correlation coefficients
class RCertCorrelationCoefficientsBase(RCertForeignKey):
    order: int
    order_other: int
    value: float


class RCertCorrelationCoefficientsPublic(
    RCertCorrelationCoefficientsBase, IDPrimaryKeyPublic
):
    pass


class RCertCorrelationCoefficientsCreate(
    RCertCorrelationCoefficientsBase, SQLDataFrameInterface
):
    dataframe_name = "rcert.correlation_coefficients"
    sheet_name = SheetNames.rcert

    @classmethod
    def excel_to_dataframe_matrix(cls, excelfile: pd.ExcelFile) -> pd.DataFrame | None:
        out = cls._get_optional_frame(
            excelfile,
            usecols="G:J",
            skiprows=skipper(lower=52, upper=56),
        )

        if (out := maybe_dropna(out, how="all")) is not None:
            out = out.assign(order=range(len(out)))

        return maybe_dropna(out, how="all", axis=1)

    @override
    @classmethod
    def excel_to_dataframe(cls, excelfile: pd.ExcelFile) -> pd.DataFrame | None:

        if (df := cls.excel_to_dataframe_matrix(excelfile)) is None:
            return df

        return pd.melt(
            df.rename(columns=lambda x: x if x == "order" else int(x[1:])),
            id_vars="order",
            var_name="order_other",
        )

    @override
    @classmethod
    def dataframe_to_excel(cls, obj: pd.DataFrame, workbook: Workbook) -> None:
        """Simplest case"""
        df = pd.pivot(obj, index="order", columns="order_other")
        simple_write_to_excel(
            df,
            worksheet=workbook[cls.validated_sheet_name()],
            start=(54, "G"),
            fill_from=(54, "G"),
            header=False,
        )


class RCertCorrelationCoefficientsUpdate(_RCertForeignKeyUpdate):
    order: int | None = None
    order_other: int | None = None
    value: float | None = None


# ** outliers
class RCertOutliersBase(RCertForeignKey):
    model_config = SQLModelConfig(
        alias_generator=to_pascal,
        populate_by_name=True,
    )

    serial: Annotated[str, BeforeValidator(validate.nist_serial)] = Field(
        index=True, validation_alias="SampleID"
    )
    ratio: float
    # TODO(wpk): make this a bool with where test == "OUT"
    test_out: TestOutAnn
    value: float


class RCertOutliersPublic(RCertOutliersBase, IDPrimaryKeyPublic):
    pass


class RCertOutliersCreate(RCertOutliersBase, SQLDataFrameInterface):
    dataframe_name = "rcert.outliers"
    sheet_name = SheetNames.rcert

    @override
    @classmethod
    def excel_to_dataframe(cls, excelfile: pd.ExcelFile) -> pd.DataFrame | None:

        # Start position depends on r code version
        def _find_start_row() -> tuple[int, int] | None:
            for row, col in ((78, 0), (71, 0), (71, 1)):
                if (
                    get_value_from_worksheet(
                        excelfile,
                        cls.validated_sheet_name(excelfile),
                        rowx=row,
                        colx=col,
                    )
                    == "SampleID"
                ):
                    return row, col
            return None

        if (start_row_col := _find_start_row()) is None:
            return None
        start_row, start_col = start_row_col

        return cls._get_optional_frame(
            excelfile,
            usecols=list(range(start_col, start_col + 4)),
            skiprows=start_row,
        )

    @override
    @classmethod
    def dataframe_to_excel(cls, obj: pd.DataFrame, workbook: Workbook) -> None:
        """Simplest case"""
        simple_write_to_excel(
            obj,
            worksheet=workbook[cls.validated_sheet_name()],
            start=(80, "A"),
            fill_from=(80, "A"),
            header=False,
        )


class RCertOutliersUpdate(_RCertForeignKeyUpdate):
    serial: Annotated[str | None, BeforeValidator(validate.nist_serial)] = None
    ratio: float | None = None
    # TODO(wpk): make this a bool with where test == "OUT"
    test_out: TestOutOptionalAnn = None
    value: float | None = None


RCertSubTableCreateType: TypeAlias = (
    RCertSRMValuesCreate
    | RCertStandardsValuesCreate
    | RCertAdditionalLotStandardsCreate
    | RCertCylinderResultsCreate
    | RCertAnalysisFunctionCoefficientsCreate
    | RCertCorrelationCoefficientsCreate
    | RCertOutliersCreate
    | RCertHistoricalValuesCreate
    | RCertHistoricalCylinderResultsCreate
)


# * Complete ---------------------------------------------------------------------------
class RCertCompletePublic(RCertPublic):
    srm_values: list[RCertSRMValuesPublic] = []
    standards_values: list[RCertStandardsValuesPublic] = []
    additional_lot_standards: list[RCertAdditionalLotStandardsPublic] = []
    cylinder_results: list[RCertCylinderResultsPublic] = []
    analysis_function_coefficients: list[RCertAnalysisFunctionCoefficientsPublic] = []
    correlation_coefficients: list[RCertCorrelationCoefficientsPublic] = []
    outliers: list[RCertOutliersPublic] = []
    historical_values: list[RCertHistoricalValuesPublic] = []
    historical_cylinder_results: list[RCertHistoricalCylinderResultsPublic] = []


class RCertCompleteCreate(RCertCreate):
    srm_values: list[RCertSRMValuesCreate] = []
    standards_values: list[RCertStandardsValuesCreate] = []
    additional_lot_standards: list[RCertAdditionalLotStandardsCreate] = []
    cylinder_results: list[RCertCylinderResultsCreate] = []
    analysis_function_coefficients: list[RCertAnalysisFunctionCoefficientsCreate] = []
    correlation_coefficients: list[RCertCorrelationCoefficientsCreate] = []
    outliers: list[RCertOutliersCreate] = []
    historical_values: list[RCertHistoricalValuesCreate] = []
    historical_cylinder_results: list[RCertHistoricalCylinderResultsCreate] = []
