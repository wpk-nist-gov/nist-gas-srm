"""Create initial data from files"""
# pylint: disable=duplicate-code,consider-using-namedtuple-or-dataclass
# ruff:file-ignore[undocumented-public-function]

from __future__ import annotations

import json
import logging
import re
from itertools import chain
from pathlib import Path
from typing import TYPE_CHECKING

import pandas as pd
from nist_gas_srm_backend import crud  # deptry: ignore[DEP004]
from nist_gas_srm_backend.core.db import engine, init_db  # deptry: ignore[DEP004]
from sqlmodel import (
    Session,
)

from nist_gas_srm import basemodels

if TYPE_CHECKING:
    from collections.abc import Sequence
    from typing import Any

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

data_root = Path("data")
data_srm_root = data_root / "srm-data-copy"
data_fixed_root = data_root / "fix"
parameters_path = data_root / "parameters.xlsx"
analytes_path = data_root / "analytes.json"

# * analyte mapping --------------------------------------------------------------------
_analytes: dict[str, dict[str, str]] = json.loads(
    analytes_path.read_text(encoding="utf-8")
)
ANALYTE_MAPPING = {Path(path): v for path, v in _analytes.items()}


def _get_path_relative_to_root(path: Path) -> Path:
    for root in (data_srm_root, data_fixed_root):
        if path.is_relative_to(root):
            return path.relative_to(root)
    return path


# * version mapping --------------------------------------------------------------------
# fmt: off
_versions_duplicates = {
    "FY11/SRM1659a-R.xls": {"version": "rv1-1"},
    "FY13/SRM1659a-RV2.xls": {"version": "rv2-1"},

    "FY19/SRM1661a/SRM1661a_Series J_KJH_CEC-RV6.xls": {"version": "rv6-1"},
    "FY20/SRM1661a/SRM1661a_Series J_KJH_CEC-RV6.2.xls": {"version": "rv6.2-1"},

    "FY13/SRM1661a-RV3.xls": {"version": "rv3-1"},
    "FY14/SRM1661a-RV3.xls": {"version": "rv3-1", "skip": True},

    "FY17/SRM1684b_SeriesU_JC_NO_CEL-RV4.1allstds.xls": {"version": "rv4.1-1-allstds"},
    "FY17/SRM1684b_SeriesU_JC_NO_CEL-RV4.1.xls": {"version": "rv4.1-1"},

    "FY15/SRM1685b_SeriesM_CEL_NO_CEL-RV4.xls": {"version": "rv4-1"},
    "FY14/SRM1685b_SeriesM_NO_CEL-RV3.xls": {"version": "rv3-1"},

    "FY17/SRM1687b_SeriesM_CEL_NO_CEL-RV4.1.xls": {"version": "rv4.1-1"},
    "FY17/SRM1687b_SeriesM_CEL_NO_CEL-RV4.xls": {"version": "rv4-1"},

    "FY17/SRM1687b_SeriesM_CEL_NOx_CEL-RV4.1.xls": {"version": "rv4.1-1"},
    "FY17/SRM1687b_SeriesM_CEL_NOx_CEL-RV4.xls": {"version": "rv4-1"},

    "FY19/SRM1689a/last_homog_only/SRM1689a_SeriesB_KJH_CEC-RV6-lasthomog.xls": {"version": "rv6-1-lasthomog"},
    "FY19/SRM1689a/all_ratios/SRM1689a_SeriesB_KJH_CEC-RV6-allratios.xls": {"version": "rv6-1-allratios"},

    # take closer look
    "FY22/SRM1694a/SRM1694a_SeriesK_KJH_CEC-RV6.4.xls": {"version": "rv6.4-1"},
    "FY22/SRM1694a/first_run/SRM1694a_SeriesK_KJH_CEC-RV6.4.xls": {"version": "rv6.4-1-firstrun"},

    # take closer look
    "FY18/SRM1696a/SRM1696a_SeriesE_KJH_MEK_CEC-2ndOrder-allcylinders-RV6.xls": {"version": "rv6-1"},
    "FY19/SRM1696a/SRM1696a_SeriesE_KJH_MEK_CEC-2ndOrder-allcylinders-RV6.xls": {"version": "rv6-1", "skip": True},  # identical to above

    "FY13/SRM1720-CO2-RV2.xls": {"version": "rv2-1"},
    "FY13/SRM1720-CO2-R.xls": {"version": "rv1-1"},
    "FY13/SRM1720-CO2-Ra.xls": {"version": "rv1-1a"},

    # take closer look
    "FY15/SRM1721_SeriesA_GCR_CEL-RV3.xls": {"version": "rv3-1-fy15"},
    "FY14/1721 CH4-RV3.xls": {"version": "rv3-1"},

    "FY18/SRM2620a/SRM2620a_SeriesH_KJH_Height_CEC-RV5.xls": {"version": "rv5-1"},
    "FY18/SRM2620a/SRM2620a_SeriesH_KJH_CEC-RV4.1.xls": {"version": "rv4.1-1"},

    "FY17/SRM2622a_SeriesF_WRM_CEL-RV4.1.xls": {"version": "rv4.1-1"},
    "FY17/SRM2622a_SeriesF_WRM_CEL-2ndorder-RV4.1.xls": {"version": "rv4.1-1-2ndorder"},

    "FY18/SRM2628a/SRM2628a-SeriesI-JC-CEL-RV4.1-all-ORIGINAL-2017Dec05.xls": {"version": "rv4.1-1"},
    "FY18/SRM2628a/SRM2628a_SeriesI_JC_CEL-all-RV5.xls": {"version": "rv5-1"},
    "FY20/SRM2628a/SRM2628a_SeriesI_JC_CEC-updated-RV6.1.xls": {"version": "rv6.1-1"},

    "FY18/SRM2629a/SRM2629a_SeriesH_JC_NO_CEC-RV5.xls": {"version": "rv5-1"},
    "FY17/SRM2629a_SeriesH_JC_NO_CEL-RV4.1.xls": {"version": "rv4.1-1"},
    "FY20/SRM2629a/SRM2629a_SeriesH_JC_NO_CEC-updated-RV6.1_1%Uoverride.xls": {"version": "rv6.1-1", "skip": True},
    "FY20/SRM2629a/SRM2629a_SeriesH_JC_NO_CEC-updated-RV6.1.xls": {"version": "rv6.1-1"},

    "FY14/SRM2631a-NO-RV3.xls": {"version": "rv3-1"},
    "FY16/SRM2631a_SeriesG_QA_MEK_CEL-RV4.xls": {"version": "rv4-1"},
    "FY25/SRM2631a/SRM2631a_SeriesH_JEN(LSC)_NO_CEC-RV6.4.xls": {"version": "rv6.4-1"},
    "FY25/SRM2631a/SRM2631a_SeriesH_QA_LSC_CEC-RV6.4.xls": {"version": "rv6.4-1-qa"},

    "FY13/SRM2635a-CO-RV2.xls": {"version": "rv2-1"},
    "FY18/SRM2635a/SRM2635a-CO-RV2-from2013_CEC-RV5.xls": {"version": "rv5-1"},
    "FY18/SRM2635a/SRM2635a-CO-RV2-from2013.xls": {"version": "rv2-1", "skip": True}  # identical to FY13/SRM2635a-CO-RV2.xls
}
# fmt: on

_versions_skip = {
    # Need NIST Serial numbers
    # - missing all serials
    "FY15/SRM1693a_SeriesM_MEK_CEL-RV3.xls": {
        "skip": True,
        "reason": "Missing nist serial number",
    },
    # - replace CylinderNo with SampleID in `Ratio Data` `Ratio Analysis` and `RCertification`
    # - above used FY13/SRM1720-CH4-RV2.xls `Vendor Data` table
    # - Check 1720-AL-01
    "FY15/SRM1720_SeriesA_MEK_CEL-RV3.xls": {
        "skip": True,
        "reason": "Missing nist serial number",
    },
    # - replace CylinderNo with SampleID in `Ratio Data` `Ratio Analysis` and `RCertification`
    # - above used FY13/SRM1720-CH4-RV2.xls `Vendor Data` table
    "FY14/SRM1720-N2O-RV3.xls": {"skip": True, "reason": "Missing nist serial number"},
    # - replace CC234378 with CC324378 in `Ratio Data` (which became 1720-A-29)
    # - replace CylinderNo with SampleID in `Ratio Data` `Ratio Analysis` and `R Certification`
    "FY13/SRM1720-CH4-RV2.xls": {"skip": True, "reason": "Missing nist serial number"},
    # - Bad SampleIDs in `Vendor Data` sheet.
    # - ID `212-E10` should be `212-E-10`.
    "FY25/SRM2751/SRM2751_SeriesE_IAA_CEC-RV6.4.xls": {
        "skip": True,
        "reason": "SampleID 212-E10 should be 212-E-10",
    },
    # - Missing uncertainty in `RCertification.Analysis Function Coefficients` table
    # - Missing Correlation coefficients in `RCertification.Correlation Coefficients` table
    "FY18/SRM2628a/SRM2628a_SeriesI_JC_CEL-all-RV5.xls": {
        "skip": True,
        "reason": "Missing uncertainty in `RCertification.Analysis Function Coefficients` table. Missing Correlation coefficients in `RCertification.Correlation Coefficients` table.",
    },
    # - Bad `SampleID=56-G21` in `Ratios`.  Renames "56-GERROR-21"
    "FY14/SRM2637-RV3.xls": {
        "skip": True,
        "reason": "Bad `SampleID=56-G21` in `Ratios`.  Renames `56-GERROR-21`",
    },
    # - Missing 2 serials, but inconsistent
    #   Also bad `LS ID` in `Past LS.Past lot standards` table
    "FY14/SRM1720-CO-RV3.xls": {
        "skip": True,
        "reason": "Missing serial numbers (inconsistent).  Bad `LS ID` in `Past LS.Past lot standards` table",
    },
    # - Bad `extra` data `cylinder_results`
    # - Bad `test` column in `outliers`
    "FY13/SRM1720-CO2-RV2.xls": {
        "skip": True,
        "reason": "Bad `extra` data `cylinder_results`. Bad `test` column in `outliers`.",
    },
    # - blank "port" value in `ratios` table (line 144 of spreadsheet)
    "FY12/SRM2740a-R.xls": {
        "skip": True,
        "reason": "Blank 'port' value in `ratios` table (line 144 of spreadsheet) (guess port 5). Missing batch number in `SRM#` cell of excel file",
    },
    # - Missing values for `Past Concentration` in `Past LS.past_lot_standards` table.
    "FY12/SRM2764-R.xls": {
        "skip": True,
        "reason": "Missing values for `Past Concentration` in `Past LS.past_lot_standards` table",
    },
    # Bad batch numbers
    "FY13/SRM1661a-RV3.xls": {
        "skip": True,
        "reason": "Missing batch number in `SRM#` of excel file",
    },
    "FY14/SRM1661a-RV3.xls": {
        "skip": True,
        "reason": "Missing batch number in `SRM#` of excel file",
    },
}

_versions = {
    **_versions_duplicates,
    **_versions_skip,
}

VERSION_MAPPING: dict[Path, Any] = {
    data_srm_root / path: v for path, v in _versions.items()
}

R_CODE_VERSION_RE = re.compile(
    r"""
    (?:.*?)
    (_|-)RV?
    (?P<version>[0-9\.]*)
    .*
    \.xls
    """,
    flags=re.IGNORECASE | re.VERBOSE,
)


# * Options ----------------------------------------------------------------------------
def init() -> None:
    with Session(engine) as session:
        init_db(session)


def add_srm(
    session: Session,
    # srm_query: str,
    path: Path,
) -> Path | None:

    if "old" in path.parts or VERSION_MAPPING.get(path, {}).get("skip", False):
        return None

    if (
        version := VERSION_MAPPING.get(path, {}).get("version")
    ) is None and R_CODE_VERSION_RE.match(path.name) is None:
        return None

    excelfile = pd.ExcelFile(path)
    path_relative = _get_path_relative_to_root(path)

    # do this to circumvent issues covered
    # here: https://github.com/fastapi/sqlmodel/issues/453
    srm_metadata = basemodels.srm.SRMCreate.from_excel(
        excelfile,
        version=version,
        **ANALYTE_MAPPING[path_relative],
        source=str(path_relative),
    )
    logger.info("metadata %s", srm_metadata.model_dump_json())

    _ = crud.add_srm_from_excel_obj(
        session=session,
        srmdata_create=srm_metadata,
        excelfile=excelfile,
    )

    return path


def main(argv: Sequence[str] | None = None) -> bool:
    from argparse import ArgumentParser

    parser = ArgumentParser()
    _ = parser.add_argument("--clean", action="store_true")

    options = parser.parse_args(argv)

    sqlite_file_path = Path("database.db")
    if options.clean:
        sqlite_file_path.unlink(missing_ok=True)

    logger.info("Creating initial data")
    init()
    logger.info("Initial data created")

    paths = chain(
        data_srm_root.glob("FY11/**/*R.xls"),
        data_srm_root.glob("FY1[2-9]/**/*R*.xls"),
        data_srm_root.glob("FY2*/**/SRM*RV*.xls"),
        Path("data/fix").glob("**/*.xls"),
    )
    bad_paths: dict[str, str] = {}
    good_paths: list[Path | None] = []

    for path in paths:
        with Session(engine) as session:
            logger.info("Path %s", path)
            # add_srm(session, path=path)  # ruff: ignore[commented-out-code]
            try:
                good_paths.append(add_srm(session, path=path))
            except Exception as e:  # ruff: ignore[catch-exception-or-base-exception]  # pylint: disable=broad-exception-caught
                bad_paths[str(path)] = str(e)
                logger.warning("Error with path %s", path)

    _ = Path("tmp/errors.json").write_text(json.dumps(bad_paths), encoding="utf-8")

    logger.info("Processed paths %s", [g for g in good_paths if g is not None])

    if bad_paths:
        msg = "Found bad paths"
        raise ValueError(msg)

    return False


if __name__ == "__main__":
    raise SystemExit(main())
