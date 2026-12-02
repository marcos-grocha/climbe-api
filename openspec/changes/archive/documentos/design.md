# Design — Documentos

## Decisões e trade-offs

### 1. Documento vinculado à empresa (ER), não ao contrato
O ER/`models-base` modela `documentos.empresa_id` (não `contrato_id`). Sigo o modelo: documentos pertencem à **empresa**. Storage: `uploads/{empresa_id}/{tipo_documento}/`.
> ⚠️ **Confirmar:** por empresa (escolhido, fiel ao ER) vs por contrato (como o texto antigo do roadmap sugeria — exigiria migration trocando a FK).

### 2. Storage local configurável
Base em `settings.upload_dir` (default `uploads`, gitignored). Salvo `{upload_dir}/{empresa_id}/{tipo}/{nome_arquivo}`; `documentos.url` guarda o caminho relativo. Download via `FileResponse`. Nos testes, `upload_dir` aponta para um `tmp_path` (monkeypatch) — sem sujar o repo.
> ⚠️ **Confirmar:** disco local (escolhido, MVP) — o Drive vem em `google-drive`.

### 3. Tipos restritos (5 obrigatórios)
`tipo_documento` validado contra `Literal["balanco", "dre", "planilhas_gerenciais", "cnpj", "contrato_social"]`. Tipo fora da lista → 422.
> ⚠️ **Confirmar:** os slugs/valores acima.

### 4. Permissionamento
Upload, validar, reprovar, listar/baixar: `require_role(["admin","analista"])`. O upload self-service pelo contratante fica fora (sem vínculo usuário↔empresa) — coerente com a decisão de `crud-propostas`.

### 5. Validação sem transição estrita
`validar` seta `valido`; `reprovar` seta `invalido` + grava `observacao`; ambos gravam `analista_id`. Permitido reavaliar (sem travar por estado atual), pra simplificar. `observacao` é obrigatória no `reprovar`.

### 6. Migration: `observacao`
`documentos.observacao` (`Text`, nullable) — motivo da reprovação. O `validado` (já existe) é o status (`pendente`/`valido`/`invalido`).

### 7. Erros
`DocumentoNaoEncontradoError` (404 `DOCUMENTO_NAO_ENCONTRADO`); tipo inválido → 422 via `Literal` do schema; empresa inexistente → `EmpresaNaoEncontradaError`.

## Arquivos a criar/alterar

- `app/config.py` — `upload_dir` (+ `.env.example`)
- `app/models/documento.py` — + `observacao`
- `alembic/versions/*_add_observacao_a_documentos.py`
- `app/schemas/documento.py` — `DocumentoResponse`, `ReprovarDocumento`
- `app/services/documento_service.py`
- `app/routers/documentos.py` + `app/main.py`
- `app/exceptions.py` — `DocumentoNaoEncontradoError` (+)
- `tests/test_documentos.py`

## Estratégia de testes

Fixture aponta `settings.upload_dir` para `tmp_path`. `client_db` + factories. Cobre: upload (staff) cria `pendente` e grava arquivo; tipo inválido → 422; empresa inexistente → 404; `validar` → `valido` (com `analista_id`); `reprovar` com observação → `invalido`; `GET`/download; contratante não pode subir (403).
