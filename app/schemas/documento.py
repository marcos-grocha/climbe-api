from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

TipoDocumento = Literal["balanco", "dre", "planilhas_gerenciais", "cnpj", "contrato_social"]


class DocumentoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_documento: int
    empresa_id: int
    tipo_documento: str
    url: str | None
    validado: str
    analista_id: int | None
    observacao: str | None


class ReprovarDocumento(BaseModel):
    observacao: str
