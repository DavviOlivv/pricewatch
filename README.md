# Pricewatch

API REST em Python 3.12+ para monitorar cotações de moedas/ativos (ex.: `USD-BRL`, `EUR-BRL`, `BTC-BRL`), registrar histórico de preços em SQLite e verificar o disparo de alertas de preço-alvo.

Projeto construído com foco em boas práticas de engenharia de software: arquitetura em camadas, tipagem estrita (`mypy --strict`), precisão decimal (`Decimal`), cliente HTTP assíncrono (`httpx`), testes isolados sem dependência de rede externa (`pytest-httpx`) e pipeline de CI.

---

## Stack Tecnológica

- **Python 3.12+** gerenciado com **[`uv`](https://docs.astral.sh/uv/)** (`pyproject.toml` + `uv.lock`)
- **FastAPI** + **Uvicorn** para a API REST e ciclo de vida (`lifespan`)
- **Pydantic v2** + **pydantic-settings** para validação de schemas e configuração por variáveis de ambiente
- **httpx** (assíncrono) integrado à **AwesomeAPI** (gratuita e sem necessidade de chave de API)
- **SQLAlchemy 2.0** (`DeclarativeBase`, `Mapped`, `mapped_column`) com **SQLite**
- **Ruff** (lint + formatação) e **mypy** (`strict = true` + plugin Pydantic)
- **pytest** + **pytest-asyncio** + **pytest-httpx** para testes unitários e de integração

---

## Estrutura do Projeto

```text
pricewatch/
├── src/pricewatch/
│   ├── __init__.py      # Metadados do pacote
│   ├── config.py        # Configurações via pydantic-settings (prefixo PRICEWATCH_)
│   ├── database.py      # Engine SQLite, Base declarativa e session factory
│   ├── models.py        # Modelos ORM (Target e PriceRecord) em SQLAlchemy 2.0
│   ├── schemas.py       # Schemas Pydantic v2 (validação e serialização)
│   ├── client.py        # Cliente HTTP assíncrono (httpx) para AwesomeAPI
│   ├── services.py      # Regras de negócio (alvos, checagem, alertas e histórico)
│   └── main.py          # App FastAPI, lifespan, exception handlers e endpoints
├── tests/
│   ├── conftest.py      # Fixtures isoladas (SQLite em memória e TestClient)
│   ├── test_client.py   # Testes unitários do cliente HTTP com pytest-httpx
│   └── test_api.py      # Testes de integração de todos os endpoints REST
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

### 1. Instalar dependências

```bash
uv sync
```

### 2. Iniciar o servidor localmente

```bash
uv run uvicorn pricewatch.main:app --reload
```

*(Ou diretamente via script do projeto: `uv run pricewatch`.)*

A API ficará disponível em `http://127.0.0.1:8000` e a documentação interativa (Swagger UI) em `http://127.0.0.1:8000/docs`.

---

## Configuração (Variáveis de Ambiente)

Todas as configurações podem ser sobrescritas via variáveis de ambiente com o prefixo `PRICEWATCH_` (ou arquivo `.env`):

| Variável | Padrão | Descrição |
| --- | --- | --- |
| `PRICEWATCH_DATABASE_URL` | `sqlite:///./pricewatch.db` | URL de conexão SQLAlchemy |
| `PRICEWATCH_QUOTE_API_BASE_URL` | `https://economia.awesomeapi.com.br/json/last` | Base URL do provedor de cotações |
| `PRICEWATCH_HTTP_TIMEOUT_SECONDS` | `10.0` | Timeout (em segundos) das requisições externas |
| `PRICEWATCH_HOST` | `127.0.0.1` | Host do servidor ao usar `uv run pricewatch` |
| `PRICEWATCH_PORT` | `8000` | Porta do servidor ao usar `uv run pricewatch` |

---

## Exemplos de Uso com `curl`

### 1. Cadastrar um alvo (`POST /targets`)

O campo `direction` é opcional e assume `"below"` por padrão (alerta dispara quando `current_price <= target_price`). Também aceita `"above"` (`current_price >= target_price`).

```bash
curl -s -X POST http://127.0.0.1:8000/targets \
  -H "Content-Type: application/json" \
  -d '{"pair": "USD-BRL", "target_price": "5.50"}'
```

Exemplo de resposta (`201 Created`):

```json
{
  "id": 1,
  "pair": "USD-BRL",
  "target_price": "5.50",
  "direction": "below",
  "created_at": "2026-12-14T13:50:00Z"
}
```

Também é possível cadastrar um alerta de alta (`direction: "above"`):

```bash
curl -s -X POST http://127.0.0.1:8000/targets \
  -H "Content-Type: application/json" \
  -d '{"pair": "BTC-BRL", "target_price": "500000.00", "direction": "above"}'
```

### 2. Listar alvos cadastrados (`GET /targets`)

```bash
curl -s http://127.0.0.1:8000/targets
```

### 3. Consultar preço atual e verificar alerta (`POST /targets/{id}/check`)

Consulta a cotação em tempo real na AwesomeAPI, persiste o snapshot no banco SQLite e indica se o alerta foi disparado:

```bash
curl -s -X POST http://127.0.0.1:8000/targets/1/check
```

Exemplo de resposta (`200 OK`):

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

### 4. Consultar histórico de preços do alvo (`GET /targets/{id}/history`)

Retorna as coletas registradas para o alvo em ordem da mais recente para a mais antiga:

```bash
curl -s http://127.0.0.1:8000/targets/1/history
```

Exemplo de resposta (`200 OK`):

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

## Qualidade de Código e Testes

Execute as verificações localmente com `uv`:

```bash
# Lint com Ruff
uv run ruff check .

# Verificação de formatação com Ruff
uv run ruff format --check .

# Checagem estática de tipos (strict) com mypy
uv run mypy src

# Testes unitários e de integração com pytest
uv run pytest -v
```
