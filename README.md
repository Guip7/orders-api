# Orders API

![CI](https://github.com/Guip7/orders-api/actions/workflows/ci.yml/badge.svg)

API de catálogo, estoque, pedidos e pagamentos, com foco em consistência
de estoque sob concorrência, idempotência e processamento assíncrono.

## Requisitos

- Python 3.12+
- [uv](https://docs.astral.sh/uv/)

## Instalação

    git clone https://github.com/Guip7/orders-api.git
    cd orders-api
    uv sync
    uv run pre-commit install

## Como rodar

    uv run uvicorn app.main:app --app-dir src --reload

A documentação interativa fica em http://localhost:8000/docs

## Desenvolvimento

### Configurar o ambiente

    uv sync
    uv run pre-commit install

O `uv sync` instala as dependências, incluindo as de desenvolvimento.
O `pre-commit install` ativa as verificações automáticas a cada commit
(precisa ser feito uma vez em cada máquina).

### Qualidade de código

| Comando | O que faz |
|---|---|
| `uv run ruff check .` | Procura erros e problemas de estilo (lint) |
| `uv run ruff check --fix .` | Corrige automaticamente o que for possível |
| `uv run ruff format .` | Formata o código no padrão do projeto |
| `uv run mypy` | Verifica a tipagem |
| `uv run pre-commit run --all-files` | Roda todas as verificações em todos os arquivos |

O pre-commit executa Ruff e mypy automaticamente a cada `git commit`.
Se alguma verificação falhar, o commit é barrado até o problema ser corrigido.

### Rodando com Docker

    cp .env.example .env
    docker compose up --build

API em http://localhost:8000/docs. Para derrubar: `docker compose down`
(use `-v` para apagar também os dados do banco).


## Documentação do projeto

- [PRD](docs/prd.md)
- [ADR 001: Stack base](docs/adr/001-stack.md)

### Histórico das migrations de produtos

A revisão `e8c10507c55e` cria a tabela `products`, suas restrições e o
índice único de SKU. A revisão seguinte, `8b1aaeea8573`, é uma migration
sem operações de esquema: seus métodos `upgrade` e `downgrade` são vazios
(`pass`).

**Decisão:** manter essa revisão no histórico do Alembic. Mesmo sem mudar
as tabelas, ela pode estar registrada em `alembic_version` de um banco
que já executou as migrations. Remover ou alterar seu identificador pode
impedir o Alembic de localizar a revisão e interromper futuros upgrades
ou downgrades. Não foi possível verificar todos os bancos existentes;
um `alembic current` sem hash em um ambiente não prova que os demais
ambientes nunca aplicaram essa revisão.

Antes de aplicar migrations, confirme que está conectado ao banco correto
sem expor credenciais e consulte:

    uv run alembic heads
    uv run alembic current
    uv run alembic history

Se não houver revisão registrada, verifique também se as tabelas da aplicação
já existem: ausência de hash não significa ausência de estrutura. Em um banco
novo, sem estrutura da aplicação, use as migrations existentes com
`uv run alembic upgrade head`. Não gere outra migration inicial nem use
`stamp head` como atalho. Se houver tabelas sem histórico, investigue antes
de aplicar ou carimbar qualquer revisão.

Não execute downgrade em bancos com dados importantes sem backup e avaliação
do impacto. Qualquer futura remoção da revisão vazia exige confirmação de
que nenhum banco depende dela e validação da cadeia (uma única head, upgrade
e downgrade em PostgreSQL descartável).
