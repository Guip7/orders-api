# Catálogo • medição local do RNF01

A meta é servir a listagem em menos de 200 ms no percentil 95. O p95 indica
o tempo abaixo do qual ficam aproximadamente 95% das respostas.

## Como reproduzir

Use uma instância local descartável de PostgreSQL 16 com um banco vazio
chamado `orders_benchmark`. Configure `DATABASE_URL` para esse banco com
o driver asyncpg e defina `SECRET_KEY` de desenvolvimento. Confira o destino
antes do Alembic. A proteção do script só vale para a etapa de carga.

```bash
export PYTHONPATH=src
uv run alembic upgrade head
uv run python scripts/benchmark_catalog.py
```

O script insere 100 mil produtos ativos, todos com nomes iniciados por
“Caneca”, preços variados e 10% sem estoque. Ele recusa outro nome de banco,
um host externo ou uma tabela de produtos já ocupada. Nenhum registro é apagado.
Para repetir, use outro ambiente descartável vazio com o mesmo nome de banco.

## Resultados antes de índices adicionais

PostgreSQL 16 Alpine em Docker local, aplicação no WSL. O TestClient executou
5 consultas de aquecimento e 50 medições sequenciais por cenário, com o
percentil calculado por interpolação inclusiva. Cada página traz até 20 itens.

| Consulta | p95 local |
| --- | ---: |
| Primeira página | 19,56 ms |
| Busca por Caneca 9734 | 43,69 ms |
| Caneca em estoque até R$ 70 | 38,17 ms |

O script imprime os planos completos de `EXPLAIN (ANALYZE, BUFFERS)` para
duas consultas equivalentes às da primeira página. O banco pede 21 linhas
para descobrir se há uma próxima página.

| Consulta | Plano observado | Blocos em memória | Tempo SQL |
| --- | --- | ---: | ---: |
| Sem filtro de nome | Parallel Seq Scan, top-N heapsort, Gather Merge | 1.379 | 13,784 ms |
| Busca seletiva | Seq Scan, quicksort, 99.989 linhas descartadas | 1.334 | 35,730 ms |

A busca inspecionou a tabela inteira para devolver só 11 itens. Vale comparar
com um índice de trigramas no nome e um índice composto de data e ID para
a ordenação. Cada índice ocupa espaço e também precisa ser atualizado na escrita.

Os três cenários ficaram abaixo da meta neste ambiente. A medição inclui o
processamento da API e o acesso ao banco, sem o percurso HTTP externo ou
clientes concorrentes. Não há garantia de latência em produção.
