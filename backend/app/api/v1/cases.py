from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.api_schemas import ManualCasesRequestIn, ManualCasesResponseOut
from app.services.manual_cases_service import (
    parsear_csv_casos,
    upsert_casos_manuales,
)

router = APIRouter(tags=["Registro Operativo (Brecha Mensual)"])


@router.post(
    "/cases/manual",
    response_model=ManualCasesResponseOut,
    summary="Registro rápido manual de emergencias diarias (fuente MANUAL_GERESA)",
)
def register_manual_cases(
    payload: ManualCasesRequestIn,
    db: Session = Depends(get_db),
) -> ManualCasesResponseOut:
    try:
        resultado = upsert_casos_manuales(
            db=db,
            registros=payload.to_pairs(),
            allow_override_official=payload.allow_override_official,
        )
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    return ManualCasesResponseOut(**resultado)


@router.post(
    "/cases/upload-csv",
    response_model=ManualCasesResponseOut,
    summary="Carga masiva CSV (fecha,asma) de atenciones recientes (fuente MANUAL_GERESA)",
)
async def upload_cases_csv(
    file: UploadFile = File(
        ..., description="Archivo CSV con columnas obligatorias 'fecha' y 'asma'."
    ),
    allow_override_official: bool = Query(
        default=False,
        description="Debe ser true para sobrescribir fechas con dato oficial protegido.",
    ),
    db: Session = Depends(get_db),
) -> ManualCasesResponseOut:
    raw_bytes = await file.read()
    try:
        registros = parsear_csv_casos(raw_bytes)
        resultado = upsert_casos_manuales(
            db=db,
            registros=registros,
            allow_override_official=allow_override_official,
        )
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    return ManualCasesResponseOut(**resultado)
