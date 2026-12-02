from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Usuario
from tests.factories import auth_header, criar_empresa, criar_usuario


@pytest.fixture
def upload_tmp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))
    return tmp_path


def _upload(
    client: TestClient,
    db_session: Session,
    admin: Usuario,
    *,
    cnpj: str,
    tipo: str = "balanco",
) -> int:
    empresa = criar_empresa(db_session, cnpj=cnpj)
    r = client.post(
        "/documentos",
        data={"empresa_id": empresa.id_empresa, "tipo_documento": tipo},
        files={"arquivo": ("doc.pdf", b"conteudo", "application/pdf")},
        headers=auth_header(admin),
    )
    assert r.status_code == 201
    return r.json()["id_documento"]


def test_upload_documento_staff(
    client_db: TestClient, db_session: Session, upload_tmp: Path
) -> None:
    admin = criar_usuario(db_session, email="ad@x.com", cpf="70000000001", papel="admin")
    empresa = criar_empresa(db_session, cnpj="70000000000001")
    r = client_db.post(
        "/documentos",
        data={"empresa_id": empresa.id_empresa, "tipo_documento": "balanco"},
        files={"arquivo": ("balanco.pdf", b"conteudo", "application/pdf")},
        headers=auth_header(admin),
    )
    assert r.status_code == 201
    body = r.json()
    assert body["validado"] == "pendente"
    assert body["tipo_documento"] == "balanco"
    assert (upload_tmp / str(empresa.id_empresa) / "balanco" / "balanco.pdf").exists()


def test_upload_contratante_proibido(
    client_db: TestClient, db_session: Session, upload_tmp: Path
) -> None:
    contratante = criar_usuario(db_session, email="c@x.com", cpf="70000000002", papel="contratante")
    empresa = criar_empresa(db_session, cnpj="70000000000002")
    r = client_db.post(
        "/documentos",
        data={"empresa_id": empresa.id_empresa, "tipo_documento": "balanco"},
        files={"arquivo": ("b.pdf", b"x", "application/pdf")},
        headers=auth_header(contratante),
    )
    assert r.status_code == 403


def test_upload_tipo_invalido(client_db: TestClient, db_session: Session, upload_tmp: Path) -> None:
    admin = criar_usuario(db_session, email="ad@x.com", cpf="70000000003", papel="admin")
    empresa = criar_empresa(db_session, cnpj="70000000000003")
    r = client_db.post(
        "/documentos",
        data={"empresa_id": empresa.id_empresa, "tipo_documento": "invalido"},
        files={"arquivo": ("b.pdf", b"x", "application/pdf")},
        headers=auth_header(admin),
    )
    assert r.status_code == 422


def test_upload_empresa_inexistente(
    client_db: TestClient, db_session: Session, upload_tmp: Path
) -> None:
    admin = criar_usuario(db_session, email="ad@x.com", cpf="70000000004", papel="admin")
    r = client_db.post(
        "/documentos",
        data={"empresa_id": 999999, "tipo_documento": "cnpj"},
        files={"arquivo": ("b.pdf", b"x", "application/pdf")},
        headers=auth_header(admin),
    )
    assert r.status_code == 404
    assert r.json()["code"] == "EMPRESA_NAO_ENCONTRADA"


def test_validar_documento(client_db: TestClient, db_session: Session, upload_tmp: Path) -> None:
    admin = criar_usuario(db_session, email="ad@x.com", cpf="70000000005", papel="admin")
    did = _upload(client_db, db_session, admin, cnpj="70000000000005")
    r = client_db.post(f"/documentos/{did}/validar", headers=auth_header(admin))
    assert r.status_code == 200
    body = r.json()
    assert body["validado"] == "valido"
    assert body["analista_id"] == admin.id_usuario


def test_reprovar_documento(client_db: TestClient, db_session: Session, upload_tmp: Path) -> None:
    admin = criar_usuario(db_session, email="ad@x.com", cpf="70000000006", papel="admin")
    did = _upload(client_db, db_session, admin, cnpj="70000000000006")
    r = client_db.post(
        f"/documentos/{did}/reprovar",
        json={"observacao": "ilegível"},
        headers=auth_header(admin),
    )
    assert r.status_code == 200
    body = r.json()
    assert body["validado"] == "invalido"
    assert body["observacao"] == "ilegível"
    assert body["analista_id"] == admin.id_usuario


def test_download_documento(client_db: TestClient, db_session: Session, upload_tmp: Path) -> None:
    admin = criar_usuario(db_session, email="ad@x.com", cpf="70000000007", papel="admin")
    did = _upload(client_db, db_session, admin, cnpj="70000000000007")
    r = client_db.get(f"/documentos/{did}/arquivo", headers=auth_header(admin))
    assert r.status_code == 200
    assert r.content == b"conteudo"
