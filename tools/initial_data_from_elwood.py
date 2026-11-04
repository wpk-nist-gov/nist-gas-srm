"""Create initial data from files"""
# pylint: disable=duplicate-code
# ruff:file-ignore[undocumented-public-function]

import json
import logging
from collections.abc import Sequence
from itertools import chain
from pathlib import Path

import pandas as pd
from nist_gas_srm_backend import crud  # deptry: ignore[DEP004]
from nist_gas_srm_backend.core.db import engine, init_db  # deptry: ignore[DEP004]
from sqlmodel import (
    Session,
)

from nist_gas_srm import basemodels

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# * Options ----------------------------------------------------------------------------
def init() -> None:
    with Session(engine) as session:
        init_db(session)


def add_srm(
    session: Session,
    # srm_query: str,
    path: Path,
) -> None:
    excelfile = pd.ExcelFile(path)

    # do this to circumvent issues covered
    # here: https://github.com/fastapi/sqlmodel/issues/453
    srm_metadata = basemodels.srm.SRMCreate.from_excel(excelfile)
    logger.info("metadata %s", srm_metadata.model_dump_json())

    _ = crud.add_srm_from_excel_obj(
        session=session,
        srmdata_create=srm_metadata,
        excelfile=excelfile,
    )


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

    root = Path("tmp/srm-data")

    paths = chain(
        root.glob("FY1[5-9]/**/SRM*RV*.xls"),
        root.glob("FY2*/**/SRM*RV*.xls"),
    )
    bad_paths: dict[str, str] = {}

    for path in paths:
        with Session(engine) as session:
            logger.info("Path %s", path)
            try:
                add_srm(session, path=path)
            except Exception as e:  # ruff: ignore[blind-except]
                bad_paths[str(path)] = str(e)
                logger.warning("Error with path %s", path)

    _ = Path("tmp/errors.json").write_text(json.dumps(bad_paths), encoding="utf-8")

    return False


if __name__ == "__main__":
    raise SystemExit(main())
