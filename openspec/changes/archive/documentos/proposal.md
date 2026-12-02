# Proposal: Documentos

## Intent

Upload e validação dos documentos da empresa contratante (Balanço, DRE, planilhas gerenciais, CNPJ, Contrato Social). O analista valida ou reprova (com observação). É insumo do relatório e do fluxo de execução do contrato.

## Scope

- `POST /documentos` — upload via **multipart/form-data** (`empresa_id`, `tipo_documento`, `arquivo`); salva o arquivo em disco e cria o registro com `validado = "pendente"`.
- `GET /documentos` (filtro opcional por `empresa_id`), `GET /documentos/{id}`, `GET /documentos/{id}/arquivo` (download).
- **Validação pelo analista**: `POST /documentos/{id}/validar` → `valido`; `POST /documentos/{id}/reprovar` (com `observacao`) → `invalido`. Grava `analista_id`.
- **Tipos restritos** aos 5 obrigatórios.
- **Migration**: adiciona `observacao` em `documentos` (motivo da reprovação).

## Out of scope

- Upload self-service pelo contratante → exige vínculo usuário↔empresa (futuro); por ora o staff faz o upload.
- Envio dos arquivos pro Google Drive → `google-drive` (Semana 3).
- Notificação de documento inválido → `notificacoes`.

## Approach

Storage **local** em `uploads/{empresa_id}/{tipo_documento}/{arquivo}` (pasta já no `.gitignore`), com diretório-base configurável (`settings.upload_dir`, default `uploads`) — facilita apontar para um tmp nos testes. O caminho relativo vai em `documentos.url`. Router `documentos.py`; regras em `services/documento_service.py`. Mutações por `require_role(["admin","analista"])`. Reaproveita o handler `{detail, code}`.

## Issues

Closes **#15 — Upload de documentos** e **#16 — Validação de documentos pelo analista**.
