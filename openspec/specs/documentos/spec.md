# documentos

## Purpose

Upload e validação dos documentos da empresa contratante (Balanço, DRE, planilhas gerenciais,
CNPJ, Contrato Social). Storage local; o analista valida ou reprova (com observação). Mutações
restritas ao staff (admin/analista).

## Requirements

### Requirement: Upload document (staff)

The system SHALL allow admins and analistas to upload a document (multipart) for an existing empresa, restricted to the obligatory types, storing the file and creating a record with `validado = "pendente"`.

#### Scenario: Staff uploads a document

- GIVEN an admin or analista and an existing empresa
- WHEN `POST /documentos` (multipart) with `empresa_id`, a valid `tipo_documento` and a file
- THEN the response is 201 with the document
- AND its `validado` is `pendente` and the file is stored

#### Scenario: Contratante cannot upload

- GIVEN a user whose papel is `contratante`
- WHEN `POST /documentos`
- THEN the response is 403 with code `AUTH_SEM_PERMISSAO`

#### Scenario: Invalid type rejected

- GIVEN an admin
- WHEN `POST /documentos` with a `tipo_documento` outside the allowed set
- THEN the response is 422

#### Scenario: Unknown empresa rejected

- GIVEN an admin
- WHEN `POST /documentos` with a non-existent `empresa_id`
- THEN the response is 404 with code `EMPRESA_NAO_ENCONTRADA`

### Requirement: List, read and download documents (staff)

The system SHALL expose `GET /documentos` (optionally filtered by `empresa_id`), `GET /documentos/{id}` and `GET /documentos/{id}/arquivo` (download) to authenticated staff.

#### Scenario: Staff downloads a document

- GIVEN an uploaded document
- WHEN `GET /documentos/{id}/arquivo`
- THEN the response is 200 with the file content

### Requirement: Validate or reject a document (analista)

The system SHALL let admins/analistas validate (`POST /documentos/{id}/validar` → `valido`) or reject (`POST /documentos/{id}/reprovar` with `observacao` → `invalido`) a document, recording the `analista_id`.

#### Scenario: Validate a document

- GIVEN a `pendente` document
- WHEN `POST /documentos/{id}/validar`
- THEN `validado` becomes `valido` and `analista_id` is set to the current user

#### Scenario: Reject a document with a reason

- GIVEN a `pendente` document
- WHEN `POST /documentos/{id}/reprovar` with an `observacao`
- THEN `validado` becomes `invalido`, `observacao` is stored and `analista_id` is set
