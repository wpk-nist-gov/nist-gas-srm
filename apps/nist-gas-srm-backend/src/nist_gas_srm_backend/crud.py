"""Basic crud operations"""

import logging
import uuid
from collections.abc import Iterable, Sequence
from typing import Any, cast, overload

import pandas as pd
from sqlalchemy.engine.result import ScalarResult
from sqlalchemy.sql.elements import BinaryExpression, ColumnElement
from sqlmodel import Session, and_ as sql_and_, or_ as sql_or_, select

from nist_gas_srm import basemodels
from nist_gas_srm.basemodels.keys import IDPrimaryKey
from nist_gas_srm.excel.interface import excel_to_json

from . import models

FORMAT = "[%(name)s - %(levelname)s] %(message)s"
logging.basicConfig(level=logging.INFO, format=FORMAT)
logger = logging.getLogger(__name__)


def create_srm(
    *, session: Session, srmdata_create: basemodels.srm.SRMCreate
) -> models.SRMTable:
    obj = models.SRMTable.model_validate(srmdata_create)
    session.add(obj)
    session.commit()
    session.refresh(obj)
    return obj


def update_srm(
    *,
    session: Session,
    db_srmdata: models.SRMTable,
    srmdata_in: basemodels.srm.SRMUpdate,
) -> models.SRMTable:
    srmdata_data = srmdata_in.model_dump(exclude_unset=True)

    _ = db_srmdata.sqlmodel_update(srmdata_data)
    session.add(db_srmdata)
    session.commit()
    session.refresh(db_srmdata)
    return db_srmdata


# def _get_sql_and_from_model(
#     query: basemodels.srm.SRMQuery,
#     model: type[SQLModel] = models.SRMTable,
# ) -> ColumnElement[bool]:
#     return sql_and_(
#         *(
#             getattr(model, attr) == value
#             for attr, value in query.model_dump(exclude_unset=True).items()
#         )
#     )

# def _get_where_from_srm_query(
#     srm_query: str | basemodels.srm.SRMQuery | Iterable[str | basemodels.srm.SRMQuery],
#     model: type[SQLModel] = models.SRMTable,
# ) -> ColumnElement[bool]:

#     if isinstance(srm_query, str):
#         srm_query = basemodels.srm.SRMQuery.from_srm_query(srm_query)

#     if isinstance(srm_query, basemodels.srm.SRMQuery):
#         return  _get_sql_and_from_model(srm_query, model=model)

#     srm_query = basemodels.srm.SRMQuery.from_srm_queries(srm_query)
#     return sql_or_(
#         *(_get_sql_and_from_model(obj, model=model) for obj in srm_query)
#     )


def _get_sql_and_from_model_fuzzy(
    query: str | basemodels.srm.SRMQuery,
    model: type[models.SRMTable] = models.SRMTable,
) -> ColumnElement[bool] | BinaryExpression[bool]:

    is_like_query, query = basemodels.srm.SRMQuery.validate_srm_query_maybe_like(query)
    if isinstance(query, str):
        if is_like_query:
            return model.srm_string_id.ilike(query, escape="\\")
        return model.srm_string_id == query

    params = query.model_dump(exclude_unset=True)
    logger.info("params %s", params)

    return sql_and_(*(getattr(model, attr) == value for attr, value in params.items()))


def _get_where_from_srm_query_maybe_fuzzy(
    srm_query: str | basemodels.srm.SRMQuery | Iterable[str | basemodels.srm.SRMQuery],
    model: type[models.SRMTable] = models.SRMTable,
) -> ColumnElement[bool] | BinaryExpression[bool]:

    if isinstance(srm_query, str | basemodels.srm.SRMQuery):
        return _get_sql_and_from_model_fuzzy(srm_query)

    return sql_or_(
        *(_get_sql_and_from_model_fuzzy(obj, model=model) for obj in srm_query)
    )


# @overload
# def _get_where_from_srm_table_id(
#     table_id: uuid.UUID,
#     model: type[models.SRMTable] = models.SRMTable,
# ) -> bool: ...
# @overload
# def _get_where_from_srm_table_id(
#     table_id: Sequence[uuid.UUID],
#     model: type[models.SRMTable] = models.SRMTable,
# ) -> ColumnElement[bool]: ...


# def _get_where_from_srm_table_id(
#     table_id: uuid.UUID | Sequence[uuid.UUID],
#     model: type[models.SRMTable] = models.SRMTable,
# ) -> bool | ColumnElement[bool]:
#     if isinstance(table_id, uuid.UUID):
#         return model.id == table_id
#     return sql_or_(
#         *(_get_where_from_srm_table_id(obj, model=model) for obj in table_id)
#     )


@overload
def _get_where_from_table_id(
    table_id: uuid.UUID,
    model: type[IDPrimaryKey] = models.SRMTable,
) -> bool: ...
@overload
def _get_where_from_table_id(
    table_id: Sequence[uuid.UUID],
    model: type[IDPrimaryKey] = models.SRMTable,
) -> ColumnElement[bool]: ...


def _get_where_from_table_id(
    table_id: uuid.UUID | Sequence[uuid.UUID],
    model: type[IDPrimaryKey] = models.SRMTable,
) -> bool | ColumnElement[bool]:
    if isinstance(table_id, uuid.UUID):
        return model.id == table_id
    return sql_or_(*(_get_where_from_table_id(obj, model=model) for obj in table_id))


# def _get_where_from_srm_query_regex(
#     srm_query_regex: str | Iterable[str],
#     model: type[models.SRMTable] = models.SRMTable,
#     case_insensitive: bool = True,
# ) -> ColumnElement[bool] | BinaryExpression[bool]:

#     if isinstance(srm_query_regex, str):
#         if case_insensitive:
#             srm_query_regex = rf"(?i){srm_query_regex}"
#         return model.srm_string_id.regexp_match(srm_query_regex)

#     return sql_or_(
#         *(_get_where_from_srm_query_regex(obj, model=model) for obj in srm_query_regex)
#     )


def _get_srm_result(
    *,
    session: Session,
    srm_number: int | None = None,
    batch: str | None = None,
    lot: str | None = None,
    srm_query: str
    | basemodels.srm.SRMQuery
    | Sequence[str | basemodels.srm.SRMQuery]
    | None = None,
    table_id: uuid.UUID | Sequence[uuid.UUID] | None = None,
    # table_id_name: SubTableType = None,
    measurements_table_id: uuid.UUID | Sequence[uuid.UUID] | None = None,
    standard_analysis_table_id: uuid.UUID | Sequence[uuid.UUID] | None = None,
    rcert_table_id: uuid.UUID | Sequence[uuid.UUID] | None = None,
) -> ScalarResult[models.SRMTable]:

    query = select(models.SRMTable)
    for model, table_id_ in [
        (models.SRMTable, table_id),
        (models.Measurements, measurements_table_id),
        (models.StandardAnalysisTable, standard_analysis_table_id),
        (models.RCertTable, rcert_table_id),
    ]:
        if table_id is not None:
            where_ = _get_where_from_table_id(  # pyright: ignore[reportUnknownVariableType]
                cast("Any", table_id_),
                model=cast("Any", model),
            )
            if model != models.SRMTable:
                query = query.join(model)
            query = query.where(where_)  # pyright: ignore[reportUnknownArgumentType]
            return session.exec(query)

    if srm_query is not None:
        where_ = _get_where_from_srm_query_maybe_fuzzy(srm_query)
        query = query.where(where_)
        return session.exec(query)

    srm_query = basemodels.srm.SRMQuery.from_params_exclude_none(
        srm_number=srm_number, batch=batch, lot=lot
    )
    if srm_query.model_dump(exclude_unset=True):
        where_ = _get_where_from_srm_query_maybe_fuzzy(srm_query)
        query = query.where(where_)

    return session.exec(query)


def get_srm(
    *,
    session: Session,
    srm_number: int | None = None,
    batch: str | None = None,
    lot: str | None = None,
    srm_query: str | basemodels.srm.SRMQuery | None = None,
    table_id: uuid.UUID | None = None,
) -> models.SRMTable:
    """Get single srm"""
    return _get_srm_result(
        session=session,
        srm_number=srm_number,
        batch=batch,
        lot=lot,
        srm_query=srm_query,
        table_id=table_id,
    ).one()


def get_srms(
    *,
    session: Session,
    srm_number: int | None = None,
    batch: str | None = None,
    lot: str | None = None,
    srm_query: Sequence[str | basemodels.srm.SRMQuery] | None = None,
    table_id: Sequence[uuid.UUID] | None = None,
    measurements_table_id: Sequence[uuid.UUID] | None = None,
    standard_analysis_table_id: Sequence[uuid.UUID] | None = None,
    rcert_table_id: Sequence[uuid.UUID] | None = None,
    one: bool = False,
) -> Sequence[models.SRMTable]:
    """Get multiple srm"""
    result = _get_srm_result(
        session=session,
        srm_number=srm_number,
        batch=batch,
        lot=lot,
        srm_query=srm_query,
        table_id=table_id,
        measurements_table_id=measurements_table_id,
        standard_analysis_table_id=standard_analysis_table_id,
        rcert_table_id=rcert_table_id,
    )

    if one:
        return [result.one()]
    return result.all()


def get_rcert(
    *,
    session: Session,
    srm_number: int | None = None,
    batch: str | None = None,
    lot: str | None = None,
    srm_query: str | basemodels.srm.SRMQuery | None = None,
    table_id: uuid.UUID | None = None,
) -> models.RCertTable:

    return get_srm(
        session=session,
        srm_number=srm_number,
        batch=batch,
        lot=lot,
        srm_query=srm_query,
        table_id=table_id,
    ).rcert


def get_rcerts(
    *,
    session: Session,
    srm_number: int | None = None,
    batch: str | None = None,
    lot: str | None = None,
    srm_query: Sequence[str | basemodels.srm.SRMQuery] | None = None,
    table_id: Sequence[uuid.UUID] | None = None,
    one: bool = False,
) -> Sequence[models.RCertTable]:

    return [
        _.rcert
        for _ in get_srms(
            session=session,
            srm_number=srm_number,
            batch=batch,
            lot=lot,
            srm_query=srm_query,
            table_id=table_id,
            one=one,
        )
    ]


def get_measurement(
    *,
    session: Session,
    srm_number: int | None = None,
    batch: str | None = None,
    lot: str | None = None,
    srm_query: str | basemodels.srm.SRMQuery | None = None,
    table_id: uuid.UUID | None = None,
) -> models.Measurements:

    return get_srm(
        session=session,
        srm_number=srm_number,
        batch=batch,
        lot=lot,
        srm_query=srm_query,
        table_id=table_id,
    ).measurements


def get_measurements(
    *,
    session: Session,
    srm_number: int | None = None,
    batch: str | None = None,
    lot: str | None = None,
    srm_query: Sequence[str | basemodels.srm.SRMQuery] | None = None,
    table_id: Sequence[uuid.UUID] | None = None,
    one: bool = False,
) -> Sequence[models.Measurements]:

    return [
        _.measurements
        for _ in get_srms(
            session=session,
            srm_number=srm_number,
            batch=batch,
            lot=lot,
            srm_query=srm_query,
            table_id=table_id,
            one=one,
        )
    ]


def get_standard_analysis(
    *,
    session: Session,
    srm_number: int | None = None,
    batch: str | None = None,
    lot: str | None = None,
    srm_query: str | basemodels.srm.SRMQuery | None = None,
    table_id: uuid.UUID | None = None,
) -> models.StandardAnalysisTable:

    return get_srm(
        session=session,
        srm_number=srm_number,
        batch=batch,
        lot=lot,
        srm_query=srm_query,
        table_id=table_id,
    ).standard_analysis


def get_standard_analyses(
    *,
    session: Session,
    srm_number: int | None = None,
    batch: str | None = None,
    lot: str | None = None,
    srm_query: Sequence[str | basemodels.srm.SRMQuery] | None = None,
    table_id: Sequence[uuid.UUID] | None = None,
    one: bool = False,
) -> Sequence[models.StandardAnalysisTable]:

    return [
        _.standard_analysis
        for _ in get_srms(
            session=session,
            srm_number=srm_number,
            batch=batch,
            lot=lot,
            srm_query=srm_query,
            table_id=table_id,
            one=one,
        )
    ]


def add_srm_item(
    *,
    session: Session,
    srm: models.SRMTable,
    obj: models.measurements.MeasurementsSubTableType,
) -> None:
    """Add raw data item (row)."""
    obj.srmdata = srm
    session.add(obj)
    session.commit()


def add_rcert_item(
    *,
    session: Session,
    srm: models.SRMTable,
    obj: models.rcert.RCertSubTableType,
) -> None:
    """Add rcert item (row)."""
    obj.rcertdata = srm.rcert
    session.add(obj)
    session.commit()


def create_srm_item(
    *,
    session: Session,
    srmdata_id: int,
    item_in: basemodels.measurements.MeasurementsSubTableCreateType,
    cls: type[models.measurements.MeasurementsSubTableType],
) -> models.measurements.MeasurementsSubTableType:

    db_item = cls.model_validate(item_in, update={"srmdata_id": srmdata_id})
    session.add(db_item)
    session.commit()
    session.refresh(db_item)
    return db_item


def create_rcert_item(
    *,
    session: Session,
    rcert_id: int,
    item_in: basemodels.rcert.RCertSubTableCreateType,
    cls: type[models.rcert.RCertSubTableType],
) -> models.rcert.RCertSubTableType:
    db_item = cls.model_validate(item_in, update={"rcert_id": rcert_id})
    session.add(db_item)
    session.refresh(db_item)
    return db_item


# ruff:file-ignore[commented-out-code]
# the "other" way of doing it.  Have a hack that seems to work for now below
# def add_srm_from_excel_obj(
#     *,
#     session: Session,
#     srmdata_create: basemodels.srm.SRMCreate,
#     srmxls: read_excel.SRMExcelFile,
# ) -> models.SRMTable:

#     data: dict[str, Any] = {
#         name: list(read_excel.frame_to_list_of_models(caller(srmxls), cls))
#         for name, caller, cls in models.SRMDATA_NAME_CALLER_CLS
#     }

#     data_rcert: dict[str, Any] = {
#         name: list(read_excel.frame_to_list_of_models(caller(srmxls.rcert), cls))
#         for name, caller, cls in models.RCERTDATA_NAME_CALLER_CLS
#     }

#     data["rcert"] = models.RCertTable(**data_rcert)

#     srm = models.SRMTable(**srmdata_create.model_dump(), **data)
#     session.add(srm)
#     session.commit()
#     session.refresh(srm)
#     return srm


def add_srm_from_excel_obj(
    *,
    session: Session,
    srmdata_create: basemodels.srm.SRMCreate,
    excelfile: pd.ExcelFile,
) -> models.SRMTable:

    data = excel_to_json(
        excelfile,
        model=basemodels.srm.SRMCompleteCreate,
    )
    data.update(srmdata_create.model_dump())

    srmdata_in = basemodels.srm.SRMCompleteCreate.model_validate(data)

    return add_srm_from_create(session=session, srmdata_in=srmdata_in)


def add_srm_from_create(
    *,
    session: Session,
    srmdata_in: basemodels.srm.SRMCreate,
) -> models.SRMTable:

    # NOTE: this only works with the _FixMixin in models.py
    # see https://github.com/fastapi/sqlmodel/issues/293
    srm = models.SRMTable.model_validate(srmdata_in)
    session.add(srm)
    session.commit()
    session.refresh(srm)
    return srm


def delete_srm(*, session: Session, srm: models.SRMTable) -> None:
    session.delete(srm)
    session.commit()
