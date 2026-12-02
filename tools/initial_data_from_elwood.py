"""Create initial data from files"""
# pylint: disable=duplicate-code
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

data_root = Path("data/srm-data-copy")
fixed_root = Path("data/fix")

# * analyte mapping --------------------------------------------------------------------
_analytes = {
    "FY11/SRM 2639a-R.xls": {"analyte": "CO", "diluent": "N2"},
    "FY11/SRM1659a-R.xls": {"analyte": "CH4", "diluent": "AIR"},
    "FY11/SRM1666b-R.xls": {"analyte": "C3H8", "diluent": "AIR"},
    "FY11/SRM1668-R.xls": {"analyte": "C3H8", "diluent": "AIR"},
    "FY11/SRM1683b-R2 version.xls": {"analyte": "NO", "diluent": "N2"},
    "FY11/SRM1684b-R2.xls": {"analyte": "NO", "diluent": "N2"},
    "FY11/SRM1684b-RP.xls": {"analyte": "NO", "diluent": "N2"},
    "FY12/SRM1687bNO-R.xls": {"analyte": "NO", "diluent": "N2"},
    "FY12/SRM2619-R.xls": {"analyte": "CO2", "diluent": "N2"},
    "FY12/SRM2740a-R.xls": {"analyte": "CO", "diluent": "N2"},
    "FY12/SRM2751-R.xls": {"analyte": "CH4", "diluent": "AIR"},
    "FY12/SRM2764-R.xls": {"analyte": "C3H8", "diluent": "AIR"},
    "FY13/SRM1659a-RV2.xls": {"analyte": "CH4", "diluent": "AIR"},
    "FY13/SRM1661a-RV3.xls": {"analyte": "SO2", "diluent": "N2"},
    "FY13/SRM1678c-R.xls": {"analyte": "CO", "diluent": "N2"},
    "FY13/SRM1680b-RV3.xls": {"analyte": "CO", "diluent": "N2"},
    "FY13/SRM1681b-RV3.xls": {"analyte": "CO", "diluent": "N2"},
    "FY13/SRM1693a-RV3.xls": {"analyte": "SO2", "diluent": "N2"},
    "FY13/SRM1720-CO2-R.xls": {"analyte": "CO2", "diluent": "AIR"},
    "FY13/SRM1720-CO2-RV2.xls": {"analyte": "CO2", "diluent": "AIR"},
    "FY13/SRM1720-CO2-Ra.xls": {"analyte": "CO2", "diluent": "AIR"},
    "FY13/SRM2635a-CO-RV2.xls": {"analyte": "CO", "diluent": "N2"},
    "FY13/SRM2659a-RV3.xls": {"analyte": "O2", "diluent": "N2"},
    "FY13/SRM2745-RV2.xls": {"analyte": "CO2", "diluent": "N2"},
    "FY13/SRM2750-RV3.xls": {"analyte": "CH4", "diluent": "AIR"},
    "FY14/1721 CH4-RV3.xls": {"analyte": "CH4", "diluent": "AIR"},
    "FY14/1721 CO2-RV3.xls": {"analyte": "CO2", "diluent": "AIR"},
    "FY14/1721 N2O-RV3.xls": {"analyte": "N20", "diluent": "AIR"},
    "FY14/SRM1661a-RV3.xls": {"analyte": "SO2", "diluent": "N2"},
    "FY14/SRM1665b-RV3.xls": {"analyte": "C3H8", "diluent": "AIR"},
    "FY14/SRM1679_SeriesK_CEL-RV3.xls": {"analyte": "CO", "diluent": "N2"},
    "FY14/SRM1685b_SeriesM_NO_CEL-RV3.xls": {
        "analyte": "NO",
        "diluent": "N2",
    },
    "FY14/SRM1718-RV3.xls": {"analyte": "N20", "diluent": "AIR"},
    "FY14/SRM1720-CO-RV3.xls": {"analyte": "CO", "diluent": "AIR"},
    "FY14/SRM2631a-NO-RV3.xls": {"analyte": "NO", "diluent": "N2"},
    "FY14/SRM2631a-NOx-RV3.xls": {"analyte": "NOx", "diluent": "N2"},
    "FY14/SRM2637-RV3.xls": {"analyte": "CO", "diluent": "N2"},
    "FY15/SRM1685b_SeriesM_CEL_NO_CEL-RV4.xls": {
        "analyte": "NO",
        "diluent": "N2",
    },
    "FY15/SRM1685b_SeriesM_CEL_NOx_CEL-RV4.xls": {
        "analyte": "NOx",
        "diluent": "N2",
    },
    "FY15/SRM1686b_SeriesN_CAG_NO_CEL-RV3.xls": {
        "analyte": "NO",
        "diluent": "N2",
    },
    "FY15/SRM1686b_SeriesN_CAG_NOx_CEL-RV3.xls": {
        "analyte": "NOx",
        "diluent": "N2",
    },
    "FY15/SRM1721_SeriesA_GCR_CEL-RV3.xls": {
        "analyte": "CH4",
        "diluent": "AIR",
    },
    "FY16/SRM1667b_SeriesK_GCR_CEL-RV4.xls": {
        "analyte": "C3H8",
        "diluent": "AIR",
    },
    "FY16/SRM1669b_SeriesJ_KJS_CEL-RV4.xls": {
        "analyte": "C3H8",
        "diluent": "AIR",
    },
    "FY16/SRM1693a_SeriesN_MEK_CEL-RV4.xls": {
        "analyte": "SO2",
        "diluent": "N2",
    },
    "FY16/SRM2631a_SeriesG_QA_MEK_CEL-RV4.xls": {
        "analyte": "NO",
        "diluent": "N2",
    },
    "FY16/SRM2636a_SeriesG_KJS_CEL-RV4.xls": {
        "analyte": "CO",
        "diluent": "N2",
    },
    "FY17/SRM1684b_SeriesU_JC_NO_CEL-RV4.1.xls": {
        "analyte": "NO",
        "diluent": "N2",
    },
    "FY17/SRM1684b_SeriesU_JC_NO_CEL-RV4.1allstds.xls": {
        "analyte": "NO",
        "diluent": "N2",
    },
    "FY17/SRM1687b_SeriesM_CEL_NO_CEL-RV4.1.xls": {
        "analyte": "NO",
        "diluent": "N2",
    },
    "FY17/SRM1687b_SeriesM_CEL_NO_CEL-RV4.xls": {
        "analyte": "NO",
        "diluent": "N2",
    },
    "FY17/SRM1687b_SeriesM_CEL_NOx_CEL-RV4.1.xls": {
        "analyte": "NOx",
        "diluent": "N2",
    },
    "FY17/SRM1687b_SeriesM_CEL_NOx_CEL-RV4.xls": {
        "analyte": "NOx",
        "diluent": "N2",
    },
    "FY17/SRM2622a_SeriesF_WRM_CEL-2ndorder-RV4.1.xls": {
        "analyte": "CO2",
        "diluent": "N2",
    },
    "FY17/SRM2622a_SeriesF_WRM_CEL-RV4.1.xls": {
        "analyte": "CO2",
        "diluent": "N2",
    },
    "FY17/SRM2629a_SeriesH_JC_NO_CEL-RV4.1.xls": {
        "analyte": "NO",
        "diluent": "N2",
    },
    "FY17/SRM2630_SeriesF_CEL_NO_CEL-RV4.xls": {
        "analyte": "NO",
        "diluent": "N2",
    },
    "FY17/SRM2630_SeriesF_CEL_NOx_CEL-RV4.xls": {
        "analyte": "NOx",
        "diluent": "N2",
    },
    "FY18/SRM1674b_SeriesI_WRM_CEC-RV4.1.xls": {
        "analyte": "CO2",
        "diluent": "N2",
    },
    "FY18/SRM1696a/SRM1696a_SeriesE_KJH_MEK_CEC-2ndOrder-allcylinders-RV6.xls": {
        "analyte": "SO2",
        "diluent": "N2",
    },
    "FY18/SRM2620a/SRM2620a_SeriesH_KJH_CEC-RV4.1.xls": {
        "analyte": "CO2",
        "diluent": "N2",
    },
    "FY18/SRM2620a/SRM2620a_SeriesH_KJH_Height_CEC-RV5.xls": {
        "analyte": "CO2",
        "diluent": "N2",
    },
    "FY18/SRM2628a/SRM2628a-SeriesI-JC-CEL-RV4.1-all-ORIGINAL-2017Dec05.xls": {
        "analyte": "NO",
        "diluent": "N2",
    },
    "FY18/SRM2628a/SRM2628a_SeriesI_JC_CEL-all-RV5.xls": {
        "analyte": "NO",
        "diluent": "N2",
    },
    "FY18/SRM2629a/SRM2629a_SeriesH_JC_NO_CEC-RV5.xls": {
        "analyte": "NO",
        "diluent": "N2",
    },
    "FY18/SRM2635a/SRM2635a-CO-RV2-from2013.xls": {
        "analyte": "CO",
        "diluent": "N2",
    },
    "FY18/SRM2635a/SRM2635a-CO-RV2-from2013_CEC-RV5.xls": {
        "analyte": "CO",
        "diluent": "N2",
    },
    "FY18/SRM2647a/SRM2647a_SeriesD_WRM_CEC-RV5.xls": {
        "analyte": "C3H8",
        "diluent": "N2",
    },
    "FY18/SRM2659a_SeriesF_KJH_MEK_CEC-RV4.2.xls": {
        "analyte": "O2",
        "diluent": "N2",
    },
    "FY19/SRM1661a/SRM1661a_Series J_KJH_CEC-RV6.xls": {
        "analyte": "SO2",
        "diluent": "N2",
    },
    "FY19/SRM1665b/SRM1665b_SeriesK_CEC+QL_CEC-RV6.1.xls": {
        "analyte": "C3H8",
        "diluent": "AIR",
    },
    "FY19/SRM1681b/SRM1681b_SeriesM_WRM_CEC-RV6.1.xls": {
        "analyte": "CO",
        "diluent": "N2",
    },
    "FY19/SRM1689a/all_ratios/SRM1689a_SeriesB_KJH_CEC-RV6-allratios.xls": {
        "analyte": "SO2",
        "diluent": "N2",
    },
    "FY19/SRM1689a/last_homog_only/SRM1689a_SeriesB_KJH_CEC-RV6-lasthomog.xls": {
        "analyte": "SO2",
        "diluent": "N2",
    },
    "FY19/SRM1696a/SRM1696a_SeriesE_KJH_MEK_CEC-2ndOrder-allcylinders-RV6.xls": {
        "analyte": "SO2",
        "diluent": "N2",
    },
    "FY19/SRM2638a/SRM2638a_SeriesG_WRM_CEC-RV6.xls": {
        "analyte": "CO",
        "diluent": "N2",
    },
    "FY19/SRM2657a/SRM2657a_SeriesE_KJH_CEC-RV6.xls": {
        "analyte": "O2",
        "diluent": "N2",
    },
    "FY20/SRM1661a/SRM1661a_Series J_KJH_CEC-RV6.2.xls": {
        "analyte": "SO2",
        "diluent": "N2",
    },
    "FY20/SRM1666b/SRM1666b_SeriesL_CEC+QL_CEC-RV6.3-allPSMs.xls": {
        "analyte": "C3H8",
        "diluent": "AIR",
    },
    "FY20/SRM2628a/SRM2628a_SeriesI_JC_CEC-updated-RV6.1.xls": {
        "analyte": "NO",
        "diluent": "N2",
    },
    "FY20/SRM2628a/old/testingonly/SRM2628a_SeriesI_JC_CEC-RV5.xls": {
        "analyte": "NO",
        "diluent": "N2",
    },
    "FY20/SRM2629a/SRM2629a_SeriesH_JC_NO_CEC-updated-RV6.1.xls": {
        "analyte": "NO",
        "diluent": "N2",
    },
    "FY20/SRM2629a/SRM2629a_SeriesH_JC_NO_CEC-updated-RV6.1_1%Uoverride.xls": {
        "analyte": "NO",
        "diluent": "N2",
    },
    "FY21/SRM1662a/SRM1662a_SeriesI_KJH_CEC-RV6.4.xls": {
        "analyte": "SO2",
        "diluent": "N2",
    },
    "FY21/SRM1667b/SRM1667b_SeriesL_WRM_CEC-RV6.4.xls": {
        "analyte": "C3H8",
        "diluent": "AIR",
    },
    "FY21/SRM1683b/SRM1683b_SeriesW_WAK_CEC-RV6.3.xls": {
        "analyte": "NO",
        "diluent": "N2",
    },
    "FY21/SRM2658a/SRM2658a_SeriesE_KJH_CEC-RV6.4.xls": {
        "analyte": "O2",
        "diluent": "N2",
    },
    "FY21/SRM2745/SRM2745_SeriesE_WRM_CEC-RV6.3.xls": {
        "analyte": "CO2",
        "diluent": "N2",
    },
    "FY22/SRM1694a/SRM1694a_SeriesK_KJH_CEC-RV6.4.xls": {
        "analyte": "SO2",
        "diluent": "N2",
    },
    "FY22/SRM1694a/first_run/SRM1694a_SeriesK_KJH_CEC-RV6.4.xls": {
        "analyte": "SO2",
        "diluent": "N2",
    },
    "FY25/SRM2627a/SRM2627a_SeriesI_CAG+CEC_CEC-RV6.4.xls": {
        "analyte": "NO",
        "diluent": "N2",
    },
    "FY25/SRM2631a/SRM2631a_SeriesH_JEN(LSC)_NO_CEC-RV6.4.xls": {
        "analyte": "NO",
        "diluent": "N2",
    },
    "FY25/SRM2631a/SRM2631a_SeriesH_QA_LSC_CEC-RV6.4.xls": {
        "analyte": "NO",
        "diluent": "N2",
    },
    "FY25/SRM2751/SRM2751_SeriesE_IAA_CEC-RV6.4.xls": {
        "analyte": "CH4",
        "diluent": "AIR",
    },
    "FY26/SRM1658a/SRM1658a_SeriesG_IAA+CEC_CEC-RV6.4.xls": {
        "analyte": "CH4",
        "diluent": "AIR",
    },
}

ANALYTE_MAPPING = {Path(path): v for path, v in _analytes.items()}


def _get_path_relative_to_root(path: Path) -> Path:
    for root in (data_root, fixed_root):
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
    "FY14/SRM1661a-RV3.xls": {"version": "rv3-2"},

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
    "FY18/SRM1696a/SRM1696a_SeriesE_KJH_MEK_CEC-2ndOrder-allcylinders-RV6.xls": {"version": "rv6-1-fy18"},
    "FY19/SRM1696a/SRM1696a_SeriesE_KJH_MEK_CEC-2ndOrder-allcylinders-RV6.xls": {"version": "rv6-1-fy19"},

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
    "FY18/SRM2635a/SRM2635a-CO-RV2-from2013.xls": {"version": "rv2-1", "skip": True}
}
# fmt: on

_versions = {
    **_versions_duplicates,
    # Need NIST Serial numbers
    # - missing all serials
    "FY15/SRM1693a_SeriesM_MEK_CEL-RV3.xls": {"skip": True},
    "FY15/SRM1720_SeriesA_MEK_CEL-RV3.xls": {"skip": True},
    "FY14/SRM1720-N2O-RV3.xls": {"skip": True},
    "FY13/SRM1720-CH4-RV2.xls": {"skip": True},
    # - Bad SampleIDs in `Vendor Data` sheet.
    # - ID `212-E10` should be `212-E-10`.
    "FY25/SRM2751/SRM2751_SeriesE_IAA_CEC-RV6.4.xls": {
        "skip": True,
    },
    # - Missing uncertainty in `RCertification.Analysis Function Coefficients` table
    # - Missing Correlation coefficients in `RCertification.Correlation Coefficients` table
    "FY18/SRM2628a/SRM2628a_SeriesI_JC_CEL-all-RV5.xls": {
        "skip": True,
    },
    # - Bad `SampleID=56-G21` in `Ratios`.  Renames "56-GERROR-21"
    # - Swapped `SampleID` and `SampleNo` columns
    "FY14/SRM2637-RV3.xls": {"skip": True},
    # - Swapped `SampleID` and `SampleNo` columns
    "FY13/SRM1681b-RV3.xls": {"skip": True},
    # - Missing 2 serials, but inconsistent
    #   Also bad `LS ID` in `Past LS.Past lot standards` table
    "FY14/SRM1720-CO-RV3.xls": {"skip": True},
    # - Bad "extra" data `cylinder_results`
    # - Bad "test" column in `outliers`
    "FY13/SRM1720-CO2-RV2.xls": {"skip": True},
    # - Swapped `SampleID` and `SampleNo` columns
    "FY13/SRM2745-RV2.xls": {"skip": True},
    # - Blank "port" value in `Ratios` table (line 144 of spreadsheet)
    "FY12/SRM2740a-R.xls": {"skip": True},
    # - Swapped `SampleID` and `SampleNo`
    "FY12/SRM2619-R.xls": {"skip": True},
    # - Missing values for "Past Concentration" in "Past LS.past_lot_standards" table.
    "FY12/SRM2764-R.xls": {"skip": True},
    # - Swapped `SampleID` and `SampleNo`
    "FY11/SRM1668-R.xls": {"skip": True},
}

VERSION_MAPPING: dict[Path, Any] = {
    data_root / path: v for path, v in _versions.items()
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
        data_root.glob("FY11/**/*R.xls"),
        data_root.glob("FY1[2-9]/**/*R*.xls"),
        data_root.glob("FY2*/**/SRM*RV*.xls"),
        # add in "fix" data
        Path("data/fix").glob("**/*.xls"),
    )
    bad_paths: dict[str, str] = {}
    good_paths: list[Path | None] = []

    for path in paths:
        with Session(engine) as session:
            logger.info("Path %s", path)
            try:
                good_paths.append(add_srm(session, path=path))
            except Exception as e:  # ruff: ignore[blind-except]
                bad_paths[str(path)] = str(e)
                logger.warning("Error with path %s", path)

    _ = Path("tmp/errors.json").write_text(json.dumps(bad_paths), encoding="utf-8")

    logger.info("Processed paths %s", [g for g in good_paths if g is not None])

    return False


if __name__ == "__main__":
    raise SystemExit(main())
