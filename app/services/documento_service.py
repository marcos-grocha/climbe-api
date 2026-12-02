from __future__ import annotations

from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.exceptions import DocumentoNaoEncontradoError
from app.models import Documento, Usuario
from app.services.empresa_service import obter_empresa


def _salvar_arquivo(empresa_id: int, tipo_documento: str, arquivo: UploadFile) -> str:
    destino_dir = Path(settings.upload_dir) / str(empresa_id) / tipo_documento
    destino_dir.mkdir(parents=True, exist_ok=True)
    nome = Path(arquivo.filename or "arquivo").name  # evita path traversal
    destino = destino_dir / nome
    with destino.open("wb") as saida:
        saida.write(arquivo.file.read())
    return destino.as_posix()


def criar_documento(
    db: Session, empresa_id: int, tipo_documento: str, arquivo: UploadFile
) -> Documento:
    obter_empresa(db, empresa_id)  # valida a empresa (404 se não existe)
    url = _salvar_arquivo(empresa_id, tipo_documento, arquivo)
    documento = Documento(empresa_id=empresa_id, tipo_documento=tipo_documento, url=url)
    db.add(documento)
    db.commit()
    db.refresh(documento)
    return documento


def listar_documentos(db: Session, empresa_id: int | None = None) -> list[Documento]:
    stmt = select(Documento).order_by(Documento.id_documento)
    if empresa_id is not None:
        stmt = stmt.where(Documento.empresa_id == empresa_id)
    return list(db.scalars(stmt))


def obter_documento(db: Session, id_documento: int) -> Documento:
    documento = db.get(Documento, id_documento)
    if documento is None:
        raise DocumentoNaoEncontradoError
    return documento


def validar_documento(db: Session, id_documento: int, analista: Usuario) -> Documento:
    documento = obter_documento(db, id_documento)
    documento.validado = "valido"
    documento.observacao = None
    documento.analista_id = analista.id_usuario
    db.commit()
    db.refresh(documento)
    return documento


def reprovar_documento(
    db: Session, id_documento: int, analista: Usuario, observacao: str
) -> Documento:
    documento = obter_documento(db, id_documento)
    documento.validado = "invalido"
    documento.observacao = observacao
    documento.analista_id = analista.id_usuario
    db.commit()
    db.refresh(documento)
    return documento
