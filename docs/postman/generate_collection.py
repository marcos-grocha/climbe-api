"""Gera a Postman Collection (v2.1) que cobre toda a Climbe API.

Saída: docs/postman/Squad-X-Climbe.postman_collection.json

Reexecute sempre que a API mudar:
    python docs/postman/generate_collection.py

A collection usa variáveis (`base_url`, `access_token`, `id_*`) e herda
autenticação Bearer no nível da collection. O request "Auth > Login" roda
um test script que salva o `access_token` automaticamente.
"""

from __future__ import annotations

import json
from pathlib import Path

BASE = "{{base_url}}"

OUT = Path(__file__).resolve().parent / "Squad-X-Climbe.postman_collection.json"


def url(path: str, query: list[dict] | None = None) -> dict:
    parts = [p for p in path.split("/") if p]
    raw = BASE + "/" + "/".join(parts)
    u: dict = {"raw": raw, "host": [BASE], "path": parts}
    if query:
        enabled = [q for q in query if not q.get("disabled")]
        if enabled:
            u["raw"] = raw + "?" + "&".join(f"{q['key']}={q['value']}" for q in enabled)
        u["query"] = query
    return u


def raw_json(obj: dict) -> dict:
    return {
        "mode": "raw",
        "raw": json.dumps(obj, indent=2, ensure_ascii=False),
        "options": {"raw": {"language": "json"}},
    }


def req(
    name: str,
    method: str,
    path: str,
    *,
    body: dict | None = None,
    query: list[dict] | None = None,
    noauth: bool = False,
    desc: str | None = None,
    events: list[dict] | None = None,
) -> dict:
    request: dict = {"method": method, "header": [], "url": url(path, query)}
    if body is not None:
        request["body"] = body
    if noauth:
        request["auth"] = {"type": "noauth"}
    if desc:
        request["description"] = desc
    item: dict = {"name": name, "request": request, "response": []}
    if events:
        item["event"] = events
    return item


def folder(name: str, items: list[dict], desc: str | None = None) -> dict:
    f: dict = {"name": name, "item": items}
    if desc:
        f["description"] = desc
    return f


# --- Auth: login salva o token automaticamente -----------------------------

login_event = [
    {
        "listen": "test",
        "script": {
            "type": "text/javascript",
            "exec": [
                "if (pm.response.code === 200) {",
                "    const json = pm.response.json();",
                "    pm.collectionVariables.set('access_token', json.access_token);",
                "    console.log('access_token salvo na collection.');",
                "} else {",
                "    console.log('Login falhou:', pm.response.code, pm.response.text());",
                "}",
            ],
        },
    }
]

login_body = {
    "mode": "urlencoded",
    "urlencoded": [
        {"key": "username", "value": "{{admin_email}}", "type": "text"},
        {"key": "password", "value": "{{admin_password}}", "type": "text"},
    ],
}

# --- Documentos: upload multipart ------------------------------------------

doc_upload_body = {
    "mode": "formdata",
    "formdata": [
        {"key": "empresa_id", "value": "{{id_empresa}}", "type": "text"},
        {
            "key": "tipo_documento",
            "value": "balanco",
            "type": "text",
            "description": "balanco | dre | planilhas_gerenciais | cnpj | contrato_social",
        },
        {"key": "arquivo", "type": "file", "src": []},
    ],
}

# --- Pastas ----------------------------------------------------------------

health = folder(
    "Health",
    [
        req("Liveness", "GET", "health", noauth=True, desc="App de pé. Não toca o banco."),
        req("Readiness (DB)", "GET", "health/db", noauth=True, desc="Verifica o banco via SELECT 1."),
    ],
    "Sondas de saúde. Sem autenticação.",
)

auth = folder(
    "Auth",
    [
        req(
            "Login",
            "POST",
            "auth/login",
            body=login_body,
            noauth=True,
            events=login_event,
            desc=(
                "OAuth2 password flow (form-urlencoded: username/password). "
                "Em caso de sucesso, salva o access_token na variável da collection."
            ),
        ),
        req("Me", "GET", "auth/me", desc="Dados do usuário autenticado."),
    ],
    "Autenticação JWT.",
)

cargos = folder(
    "Cargos",
    [
        req("Listar", "GET", "cargos", desc="Qualquer usuário autenticado."),
        req("Criar", "POST", "cargos", body=raw_json({"nome_cargo": "Analista Financeiro"}), desc="admin"),
        req(
            "Atualizar",
            "PATCH",
            "cargos/{{id_cargo}}",
            body=raw_json({"nome_cargo": "Analista Sênior"}),
            desc="admin",
        ),
        req("Remover", "DELETE", "cargos/{{id_cargo}}", desc="admin"),
    ],
    "CRUD de cargos.",
)

usuarios = folder(
    "Usuários",
    [
        req(
            "Trocar minha senha",
            "POST",
            "usuarios/me/senha",
            body=raw_json({"senha_atual": "senha123", "nova_senha": "novaSenha123"}),
            desc="Usuário autenticado troca a própria senha.",
        ),
        req("Listar", "GET", "usuarios", desc="admin"),
        req("Obter", "GET", "usuarios/{{id_usuario}}", desc="admin"),
        req(
            "Criar",
            "POST",
            "usuarios",
            body=raw_json(
                {
                    "nome_completo": "Maria Analista",
                    "cargo_id": 1,
                    "cpf": "123.456.789-00",
                    "email": "maria.analista@climbe.local",
                    "contato": "(11) 99999-0000",
                    "papel": "analista",
                    "senha": "senha123",
                }
            ),
            desc="admin. papel: admin | analista | contratante.",
        ),
        req(
            "Atualizar",
            "PATCH",
            "usuarios/{{id_usuario}}",
            body=raw_json(
                {
                    "nome_completo": "Maria A. Silva",
                    "cargo_id": 2,
                    "contato": "(11) 98888-0000",
                    "papel": "analista",
                    "situacao": "ativo",
                }
            ),
            desc="admin. situacao: ativo | inativo.",
        ),
        req("Remover (desativar)", "DELETE", "usuarios/{{id_usuario}}", desc="admin. Soft delete."),
    ],
    "CRUD de usuários.",
)

servicos = folder(
    "Serviços",
    [req("Listar", "GET", "servicos", desc="Qualquer usuário autenticado.")],
    "Catálogo de serviços (somente leitura).",
)

empresas = folder(
    "Empresas",
    [
        req("Listar", "GET", "empresas", desc="admin | analista"),
        req("Obter", "GET", "empresas/{{id_empresa}}", desc="admin | analista"),
        req(
            "Criar",
            "POST",
            "empresas",
            body=raw_json(
                {
                    "razao_social": "Acme Comércio LTDA",
                    "nome_fantasia": "Acme",
                    "cnpj": "12.345.678/0001-90",
                    "logradouro": "Av. Paulista",
                    "numero": "1000",
                    "bairro": "Bela Vista",
                    "cidade": "São Paulo",
                    "uf": "SP",
                    "cep": "01310-100",
                    "telefone": "(11) 3000-0000",
                    "email": "contato@acme.com.br",
                    "representante_nome": "João Silva",
                    "representante_cpf": "111.222.333-44",
                    "representante_contato": "(11) 99999-1111",
                    "servico_ids": [1, 2],
                }
            ),
            desc="admin | analista",
        ),
        req(
            "Atualizar",
            "PATCH",
            "empresas/{{id_empresa}}",
            body=raw_json(
                {
                    "nome_fantasia": "Acme Brasil",
                    "telefone": "(11) 3000-9999",
                    "servico_ids": [1],
                }
            ),
            desc="admin | analista. servico_ids: null não altera; lista substitui.",
        ),
        req("Remover", "DELETE", "empresas/{{id_empresa}}", desc="admin | analista"),
    ],
    "CRUD de empresas (contratantes).",
)

propostas = folder(
    "Propostas",
    [
        req("Listar", "GET", "propostas", desc="admin | analista"),
        req("Obter", "GET", "propostas/{{id_proposta}}", desc="admin | analista"),
        req(
            "Criar",
            "POST",
            "propostas",
            body=raw_json({"empresa_id": 1}),
            desc="admin | analista. Nasce com status 'rascunho'.",
        ),
        req(
            "Atualizar",
            "PATCH",
            "propostas/{{id_proposta}}",
            body=raw_json({"empresa_id": 2}),
            desc="admin | analista",
        ),
        req("Remover", "DELETE", "propostas/{{id_proposta}}", desc="admin | analista"),
        req("Enviar", "POST", "propostas/{{id_proposta}}/enviar", desc="Transição → enviada."),
        req(
            "Aprovar",
            "POST",
            "propostas/{{id_proposta}}/aprovar",
            desc="Transição → aprovada. Gera o contrato automaticamente.",
        ),
        req("Recusar", "POST", "propostas/{{id_proposta}}/recusar", desc="Transição → recusada."),
    ],
    "Propostas e máquina de estados de status.",
)

contratos = folder(
    "Contratos",
    [
        req("Listar", "GET", "contratos", desc="admin | analista"),
        req("Obter", "GET", "contratos/{{id_contrato}}", desc="admin | analista"),
        req(
            "Atualizar",
            "PATCH",
            "contratos/{{id_contrato}}",
            body=raw_json(
                {
                    "data_inicio": "2026-07-01",
                    "data_fim": "2027-06-30",
                    "prazo_entrega": "2026-07-15",
                    "recorrente": True,
                }
            ),
            desc="admin | analista",
        ),
        req("Encerrar", "POST", "contratos/{{id_contrato}}/encerrar", desc="admin | analista"),
    ],
    "Contratos gerados a partir de propostas aprovadas.",
)

documentos = folder(
    "Documentos",
    [
        req(
            "Upload",
            "POST",
            "documentos",
            body=doc_upload_body,
            desc="admin | analista. multipart/form-data. Selecione o arquivo no campo 'arquivo'.",
        ),
        req(
            "Listar",
            "GET",
            "documentos",
            query=[{"key": "empresa_id", "value": "{{id_empresa}}", "disabled": True}],
            desc="admin | analista. Habilite o filtro empresa_id se quiser.",
        ),
        req("Obter", "GET", "documentos/{{id_documento}}", desc="admin | analista"),
        req(
            "Baixar arquivo",
            "GET",
            "documentos/{{id_documento}}/arquivo",
            desc="admin | analista. Faz download do binário.",
        ),
        req("Validar", "POST", "documentos/{{id_documento}}/validar", desc="admin | analista"),
        req(
            "Reprovar",
            "POST",
            "documentos/{{id_documento}}/reprovar",
            body=raw_json({"observacao": "Documento ilegível, favor reenviar."}),
            desc="admin | analista",
        ),
    ],
    "Upload, validação e download de documentos das empresas.",
)

# --- Collection ------------------------------------------------------------

collection = {
    "info": {
        "name": "Squad-X | Climbe",
        "description": (
            "Climbe API — coleção completa.\n\n"
            "Fluxo: rode **Auth > Login** primeiro (preenche `access_token`). "
            "Os demais requests herdam o Bearer automaticamente.\n\n"
            "Variáveis: `base_url`, `admin_email`, `admin_password`, "
            "`access_token` e os `id_*` usados nos path params."
        ),
        "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
    },
    "auth": {
        "type": "bearer",
        "bearer": [{"key": "token", "value": "{{access_token}}", "type": "string"}],
    },
    "variable": [
        {"key": "base_url", "value": "http://localhost:8000"},
        {"key": "admin_email", "value": "admin@climbe.local"},
        {"key": "admin_password", "value": "change-me-admin-password"},
        {"key": "access_token", "value": ""},
        {"key": "id_cargo", "value": "1"},
        {"key": "id_usuario", "value": "1"},
        {"key": "id_empresa", "value": "1"},
        {"key": "id_proposta", "value": "1"},
        {"key": "id_contrato", "value": "1"},
        {"key": "id_documento", "value": "1"},
    ],
    "item": [
        health,
        auth,
        cargos,
        usuarios,
        servicos,
        empresas,
        propostas,
        contratos,
        documentos,
    ],
}


def main() -> None:
    OUT.write_text(json.dumps(collection, indent=2, ensure_ascii=False), encoding="utf-8")
    total = sum(len(f["item"]) for f in collection["item"])
    print(f"OK: {OUT.name} — {len(collection['item'])} pastas, {total} requests.")


if __name__ == "__main__":
    main()
