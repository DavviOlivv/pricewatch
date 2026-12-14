# Pricewatch

API REST em Python 3.12+ para monitorar cotações de moedas/ativos (ex.: `USD-BRL`, `EUR-BRL`, `BTC-BRL`), registrar histórico de preços em SQLite e verificar o disparo de alertas de preço-alvo.

---

## Stack

- **Python 3.12+** com **[`uv`](https://docs.astral.sh/uv/)** (`pyproject.toml` + `uv.lock`)
- **FastAPI** + **Uvicorn** para os endpoints REST e `lifespan`
- **Pydantic v2** + **pydantic-settings** para validação e configuração via ambiente
- **httpx** (assíncrono) integrado à **AwesomeAPI** (gratuita e sem chave de API)
- **SQLAlchemy 2.0** (`DeclarativeBase`, `Mapped`, `mapped_column`) com **SQLite**
- **Ruff** (lint e formatação) + **mypy** (`strict = true` + plugin Pydantic)
- **pytest** + **pytest-asyncio** + **pytest-httpx** para testes unitários e de integração

---

## Estrutura do Projeto

```text
pricewatch/
├── src/pricewatch/
│   ├── __init__.py      # Versão do pacote
│   ├── config.py        # Settings via pydantic-settings (prefixo PRICEWATCH_)
│   ├── database.py      # Engine SQLite, Base declarativa e session factory
│   ├── models.py        # Modelos ORM (Target e PriceRecord) em SQLAlchemy 2.0
│   ├── schemas.py       # Schemas Pydantic v2 (request/response)
│   ├── client.py        # Cliente HTTP assíncrono (httpx) para AwesomeAPI
│   ├── services.py      # Regras de negócio (alvos, checagem, alertas e histórico)
│   └── main.py          # App FastAPI, lifespan, exception handlers e rotas
├── tests/
│   ├── conftest.py      # Fixtures compartilhadas (SQLite em memória, TestClient, mocks)
│   ├── test_client.py   # Testes unitários do cliente HTTP com pytest-httpx
│   └── test_api.py      # Testes de integração dos endpoints REST
├── .github/workflows/
│   └── ci.yml           # Pipeline CI (ruff, mypy, pytest)
├── pyproject.toml
└── README.md
```

---

## Instalação e Execução

### Pré-requisitos
- Python 3.12+
- [`uv`](https://docs.astral.sh/uv/getting-started/installation/)

### Instalar dependências e iniciar a API

```bash
uv sync
uv run uvicorn pricewatch.main:app --reload
```

*(Também é possível iniciar com `uv run pricewatch`.)*

A API fica disponível em `http://127.0.0.1:8000` e o Swagger UI em `http://127.0.0.1:8000/docs`.

---

## Variáveis de Ambiente

Todas as configurações aceitam variáveis com prefixo `PRICEWATCH_` (ou arquivo `.env`):

| Variável | Padrão | Descrição |
| --- | --- | --- |
| `PRICEWATCH_DATABASE_URL` | `sqlite:///./pricewatch.db` | URL de conexão SQLAlchemy |
| `PRICEWATCH_QUOTE_API_BASE_URL` | `https://economia.awesomeapi.com.br/json/last` | Base URL do provedor de cotações |
| `PRICEWATCH_HTTP_TIMEOUT_SECONDS` | `10.0` | Timeout (s) das chamadas externas |
| `PRICEWATCH_HOST` | `127.0.0.1` | Host do servidor via `uv run pricewatch` |
| `PRICEWATCH_PORT` | `8000` | Porta do servidor via `uv run pricewatch` |

---

## Exemplos com `curl`

### 1. Cadastrar um alvo (`POST /targets`)

`direction` é opcional e usa `"below"` por padrão (`current_price <= target_price`). Também aceita `"above"` (`current_price >= target_price`).

```bash
curl -s -X POST http://127.0.0.1:8000/targets \
  -H "Content-Type: application/json" \
  -d '{"pair": "USD-BRL", "target_price": "5.50"}'
```

```json
{
  "id": 1,
  "pair": "USD-BRL",
  "target_price": "5.50",
  "direction": "below",
  "created_at": "2026-12-14T13:50:00Z"
}
```

Alerta de alta (`direction: "above"`):

```bash
curl -s -X POST http://127.0.0.1:8000/targets \
  -H "Content-Type: application/json" \
  -d '{"pair": "BTC-BRL", "target_price": "500000.00", "direction": "above"}'
```

### 2. Listar alvos (`GET /targets`)

```bash
curl -s http://127.0.0.1:8000/targets
```

### 3. Checar preço atual e alerta (`POST /targets/{id}/check`)

```bash
curl -s -X POST http://127.0.0.1:8000/targets/1/check
```

```json
{
  "record_id": 1,
  "target_id": 1,
  "pair": "USD-BRL",
  "target_price": "5.50",
  "direction": "below",
  "current_price": "5.4215",
  "alert_triggered": true,
  "checked_at": "2026-12-14T13:51:10Z"
}
```

### 4. Consultar histórico do alvo (`GET /targets/{id}/history`)

```bash
curl -s http://127.0.0.1:8000/targets/1/history
```

```json
[
  {
    "id": 1,
    "target_id": 1,
    "price": "5.4215",
    "alert_triggered": true,
    "checked_at": "2026-12-14T13:51:10Z"
  }
]
```

### 5. Healthcheck (`GET /health`)

```bash
curl -s http://127.0.0.1:8000/health
```

---

## Lint, Tipagem e Testes

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy src
uv run pytest -v
```
