# Tasks — Documentos

## 1. Config + model + migration
- [x] 1.1 `config.py`: `upload_dir` (default `uploads`) + `.env.example`
- [x] 1.2 `Documento` + `observacao` (`Text | None`)
- [x] 1.3 Migration `add observacao a documentos` + `alembic upgrade head`

## 2. Exceções
- [x] 2.1 `exceptions.py`: `DocumentoNaoEncontradoError`

## 3. Schemas
- [x] 3.1 `documento.py`: `DocumentoResponse`; `ReprovarDocumento` (observacao); `TipoDocumento` (Literal dos 5 tipos)

## 4. Service
- [x] 4.1 `documento_service.py`: `criar` (valida empresa, salva arquivo em `upload_dir/{empresa}/{tipo}/`, registra `pendente`)
- [x] 4.2 listar (filtro empresa_id), obter, caminho do arquivo p/ download
- [x] 4.3 `validar` (→ valido, analista_id) e `reprovar` (→ invalido, analista_id, observacao)

## 5. Router
- [x] 5.1 `POST /documentos` (multipart: empresa_id, tipo_documento, arquivo) — staff
- [x] 5.2 `GET /documentos` (filtro empresa_id) e `GET /documentos/{id}` (staff)
- [x] 5.3 `GET /documentos/{id}/arquivo` (download, staff)
- [x] 5.4 `POST /documentos/{id}/validar` e `/reprovar` (staff)
- [x] 5.5 Incluir router no `main`

## 6. Testes
- [x] 6.1 upload (staff) → `pendente` + arquivo salvo; contratante → 403
- [x] 6.2 tipo inválido → 422; empresa inexistente → 404
- [x] 6.3 `validar` → valido (analista_id gravado)
- [x] 6.4 `reprovar` com observação → invalido
- [x] 6.5 `GET` lista/detalhe e download

## 7. Lint/validação
- [x] 7.1 `ruff check .` e `ruff format .`
- [x] 7.2 `pytest` verde (70 testes)
- [x] 7.3 Round-trip da migration nova
