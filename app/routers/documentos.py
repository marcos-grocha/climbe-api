from __future__ import annotations

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.auth import require_role
from app.exceptions import DocumentoNaoEncontradoError
from app.models import Documento, Usuario
from app.schemas.documento import DocumentoResponse, ReprovarDocumento, TipoDocumento
from app.services import documento_service

router = APIRouter(prefix="/documentos", tags=["documentos"])
_staff = Depends(require_role(["admin", "analista"]))


@router.post(
    "", response_model=DocumentoResponse, status_code=status.HTTP_201_CREATED, dependencies=[_staff]
)
def upload(
    empresa_id: Annotated[int, Form()],
    tipo_documento: Annotated[TipoDocumento, Form()],
    arquivo: Annotated[UploadFile, File()],
    db: Annotated[Session, Depends(get_db)],
) -> Documento:
    return documento_service.criar_documento(db, empresa_id, tipo_documento, arquivo)


@router.get("", response_model=list[DocumentoResponse], dependencies=[_staff])
def listar(
    db: Annotated[Session, Depends(get_db)], empresa_id: int | None = None
) -> list[Documento]:
    return documento_service.listar_documentos(db, empresa_id)


@router.get("/{id_documento}", response_model=DocumentoResponse, dependencies=[_staff])
def obter(id_documento: int, db: Annotated[Session, Depends(get_db)]) -> Documento:
    return documento_service.obter_documento(db, id_documento)


@router.get("/{id_documento}/arquivo", dependencies=[_staff])
def baixar(id_documento: int, db: Annotated[Session, Depends(get_db)]) -> FileResponse:
    documento = documento_service.obter_documento(db, id_documento)
    caminho = Path(documento.url) if documento.url else None
    if caminho is None or not caminho.exists():
        raise DocumentoNaoEncontradoError
    return FileResponse(caminho, filename=caminho.name)


@router.post("/{id_documento}/validar", response_model=DocumentoResponse)
def validar(
    id_documento: int,
    db: Annotated[Session, Depends(get_db)],
    analista: Annotated[Usuario, Depends(require_role(["admin", "analista"]))],
) -> Documento:
    return documento_service.validar_documento(db, id_documento, analista)


@router.post("/{id_documento}/reprovar", response_model=DocumentoResponse)
def reprovar(
    id_documento: int,
    dados: ReprovarDocumento,
    db: Annotated[Session, Depends(get_db)],
    analista: Annotated[Usuario, Depends(require_role(["admin", "analista"]))],
) -> Documento:
    return documento_service.reprovar_documento(db, id_documento, analista, dados.observacao)
