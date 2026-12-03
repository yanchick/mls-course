---
title: Глава 05. Dependency Injection, конфиги и структура проекта
---



# Глава 5. Dependency Injection, конфиги и структура проекта

> *«Объект, который создаёт сам свои зависимости, однажды проснётся завязанным на базу, очередь и время суток».*
>
> В главе 4 появился первый настоящий пакет — `app/schemas/`. В этой главе мы добавим то, без чего проект не переживёт вторую неделю разработки: способ передавать зависимости вместо их создания, конфигурацию вместо хардкода, логи вместо `print` и структуру каталогов, которая отражает архитектурную спеку из главы 2.

**В этой главе:**

- поймёшь, зачем нужен **Dependency Injection** и как `Depends` делает тесты и подмены тривиальными;
- освоишь yield-зависимости — «получил сессию → отдал → закрыл» — и lifespan-события;
- вынесешь конфигурацию в `pydantic-settings` и `.env`, а секреты — навсегда из кода;
- поставишь **structlog** и увидишь, почему логи продакшена — это JSON, а не текст;
- добавишь единый формат ошибок через `exception_handler`;
- соберёшь скелет SentimentApp: `app/api/`, `app/core/`, `app/schemas/`, `app/services/` и `main.py` из роутеров.

## 5.1. Зачем DI

Начнём с кода, который выглядит рабочим и которым хвалятся в туториалах:

```python
# app/api/bad_users.py — как НЕ надо
import psycopg2

_conn = psycopg2.connect("postgresql://user:password@localhost/db")


def get_user(user_id: int) -> dict:
    with _conn.cursor() as cur:
        cur.execute("SELECT id, email FROM users WHERE id = %s", (user_id,))
        return cur.fetchone()
```

**Листинг 5.1.** Глобальное соединение с базой. Три строки «подключения» — и три проблемы на вырост. **Во-первых, соединение создаётся при импорте**: поднять тест этого модуля без живой базы невозможно, а CI на свежей машине падает до первого теста. **Во-вторых, URL с паролем — в коде**: см. главу 3 про секреты. **В-третьих, подменить невозможно**: чтобы проверить логику обработчика без базы, придётся мутить `unittest.mock.patch` на глобальную переменную — и делать это в каждом тесте заново.

**Dependency Injection (DI)** — приём, при котором зависимость не создаётся внутри объекта, а передаётся ему снаружи. Обработчик не подключает базу сам — он говорит: «дай мне то, что отвечает за базу, а откуда ты её возьмёшь — моё дело не касается». В FastAPI это встроено и зовётся `Depends`.

```python
# app/api/users.py
from fastapi import Depends, FastAPI

app = FastAPI(title="SentimentApp")


class FakeDB:
    """БД-заглушка для учебных примеров и тестов."""

    _users = {1: {"id": 1, "email": "user@example.com"}}

    def get_user(self, user_id: int) -> dict | None:
        return self._users.get(user_id)


def get_db() -> FakeDB:
    return FakeDB()


@app.get("/users/{user_id}")
def get_user(user_id: int, db: FakeDB = Depends(get_db)) -> dict:
    user = db.get_user(user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user
```

**Листинг 5.2.** Тот же эндпоинт через `Depends`. Обработчик объявляет параметр `db: FakeDB = Depends(get_db)` — и FastAPI перед его вызовом сам вызовет `get_db()` и передаст результат. В тестах тот же `get_db` заменяется на заглушку, без патчей и мутаций глобального состояния.

Ключевое слово здесь — «сам». FastAPI кэширует зависимости в рамках одного запроса: если десять обработчиков и другие зависимости просят `get_db()`, база будет получена один раз. Это делает зависимости дешёвым универсальным механизмом, а не «ещё одним способом всё перемешать».

Yield-зависимости — следующий уровень: зависимость, которая выполняет **подготовку**, отдаёт результат, а после завершения запроса делает **уборку**.

```python
# app/db/session.py — учебная версия (без настоящей базы, см. главу 7)
from collections.abc import Iterator

from fastapi import Depends, Request


class FakeSession:
    def __init__(self) -> None:
        self._data: dict[str, dict] = {}

    def add(self, obj: dict) -> None:
        self._data[str(obj.get("id"))] = obj

    def commit(self) -> None: ...
    def rollback(self) -> None: ...


def get_db() -> Iterator[FakeSession]:
    session = FakeSession()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
```

**Листинг 5.3.** Yield-зависимость «получил → отдал → закрыл». Код до `yield` — подготовка (создали сессию), код после — завершение (commit при успехе, rollback при ошибке, close всегда). Обработчик получает `session` как обычный параметр и не знает ни про commit, ни про close — вся дисциплина транзакции описана в одном месте.

На рисунке 5.1 видно, что yield-зависимость работает как «обёртка» вокруг обработчика: вошла, отдала, дождалась ответа, прибрала.

```mermaid
sequenceDiagram
    autonumber
    participant R as Request
    participant D as get_db (yield)
    participant H as Handler
    R->>D: request arrives
    D->>D: session = FakeSession()
    D->>H: yield session
    H->>H: business logic
    H-->>D: return value
    alt success
        D->>D: session.commit()
    else exception
        D->>D: session.rollback()
        D-->>R: error propagates
    end
    D->>D: session.close()
```

**Рис. 5.1.** Жизненный цикл yield-зависимости. Смотри на ветку `alt`: commit и rollback происходят **после** ответа обработчика, а close — **в любом случае**. Именно поэтому transaction-дисциплина «всё или ничего» (глава 8, Unit of Work) строится на yield-зависимостях, а не на ручных вызовах в каждом эндпоинте.

Проверь себя: почему `session.commit()` стоит **после** `yield`, а не внутри обработчика? Потому что тогда дисциплина транзакции существовала бы в каждом обработчике отдельно — и в одном забыли, в другом написали дважды. Вся политика «когда фиксировать» — в одном месте; это то же правило «один барьер на входе», что и в главе 4, только для данных.

Переиспользование и подмена в тестах — вторая половина пользы. Тот же `get_db` подменяется одной строкой:

```python
# tests/test_users.py — загляд в главу 18
from fastapi.testclient import TestClient

from app.api.users import app, get_db


def test_get_user():
    class StubDB:
        def get_user(self, user_id: int) -> dict:
            return {"id": user_id, "email": "stub@example.com"}

    app.dependency_overrides[get_db] = StubDB
    client = TestClient(app)
    response = client.get("/users/1")
    assert response.status_code == 200
    assert response.json() == {"id": 1, "email": "stub@example.com"}
    app.dependency_overrides.clear()
```

**Листинг 5.4.** Подмена зависимости в тесте. Никакого `mock.patch`, никакого поднятия базы: словарь `dependency_overrides` говорит FastAPI «вместо get_db верни то, что я скажу». Тест проверяет логику эндпоинта, а не работоспособность PostgreSQL — у каждого теста своя ответственность.

Зависимости могут зависеть от других зависимостей — и это делает механизм полноценным, а не «синтаксическим сахаром»:

```python
# app/api/deps.py — набросок; настоящий auth в главе 11
from fastapi import Depends, HTTPException

from app.core.config import settings


def get_token_header() -> str:
    # пока заглушка; в главе 11 здесь будет парсинг JWT
    return "dev-token"


def get_current_user_id(token: str = Depends(get_token_header)) -> int:
    if token != "dev-token":
        raise HTTPException(status_code=401, detail="Invalid token")
    return 1
```

**Листинг 5.5.** Цепочка зависимостей. `get_current_user_id` зависит от `get_token_header`; FastAPI развернёт цепочку рекурсивно и кэширует каждый шаг в рамках запроса. Когда в главе 11 появится настоящий JWT, поменяется только `get_token_header` — все шестьдесят эндпоинтов, зависящих от `get_current_user_id`, узнают об этом автоматически. Это ровно тот эффект, ради которого DI и существует: зависимость — точка перехвата, а не строка кода, скопированная в двадцать мест.

> [!tip] Попробуй сам
> Добавь в листинг 5.2 зависимость `get_current_user`, которая «читает» пользователя из заголовка (пока — фиксированного). Подключи её к эндпоинту через `Depends` и убедись в Swagger UI, что параметр-зависимость появился в документации как Required header. Это черновик той самой зависимости, которую мы реализуем по-настоящему в главе 11 (auth).

## 5.2. Lifespan-события

Приложение, как процесс, имеет начало и конец. **Lifespan** — это асинхронный контекстный менеджер, в который FastAPI оборачивает всю жизнь приложения: код до входа в контекст — старт, код после выхода — остановка.

```python
# app/main.py — фрагмент
from contextlib import asynccontextmanager

from fastapi import FastAPI


@asynccontextmanager
async def lifespan(app: FastAPI):
    # --- старт ---
    print("loading ML model...")  # настоящий loader появится в главе 9
    yield
    # --- остановка ---
    print("shutting down...")


app = FastAPI(title="SentimentApp", lifespan=lifespan)
```

**Листинг 5.6.** Lifespan-события. Всё, что до `yield`, выполняется один раз при старте — до первого запроса; всё после — при остановке. Для SentimentApp на старте загружается ML-модель (это дорогая операция: её нельзя повторять на каждый запрос) и прогревается кэш; на остановке закрываются пул соединений и соединение с Redis.

Чего в lifespan быть **не** должно: всего, что относится к отдельному запросу. Lifespan выполняется один раз за жизнь процесса — и оттуда не видно ни пользователя, ни его запроса. Проверка «этот пользователь имеет право на это действие» — дело зависимостей (раздел 5.1), а не старта приложения. Если тебе хочется что-то «запомнить в lifespan для потом» — это почти всегда признак глобального состояния, и стоит спросить себя, не dependency ли это на самом деле.

```mermaid
sequenceDiagram
    autonumber
    participant P as Process start
    participant L as lifespan
    participant S as Server (uvicorn)
    participant H as Handlers
    P->>L: startup
    L->>L: load model, warm cache
    L->>S: yield (app ready)
    S->>H: serve requests
    S->>L: shutdown signal
    L->>L: close pools, flush buffers
    L-->>P: process exits
```

**Рис. 5.2.** Жизнь приложения вокруг lifespan. Смотри на строки 4–5: модель загружается **до** того, как сервер начнёт принимать трафик, — иначе первые пользователи получают «загревочные» таймауты. Мы вспомним это в главе 16, когда добавим healthcheck с разделением «процесс жив» и «приложение готово».

Проверь себя: почему модель нельзя загружать «лениво», при первом запросе? Технически можно — но первый пользователь дождётся секунды загрузки вместо миллисекунд ответа, и его запрос отвалится по таймауту, который настраивает не он. Lifespan делает тяжёлую подготовку предсказуемой: она случается в контролируемый момент, до приёма трафика.

## 5.3. Конфигурация

SentimentApp из главы 2 знает про себя много: URL базы, URL Redis, секрет для подписи токенов, тарифы кредитов. По принципу главы 3 всё это — не код, а **конфигурация**, и она не должна попадать в git. Инструмент — `pydantic-settings`: знакомый нам Pydantic, но читающий значения из окружения и `.env`-файла.

```bash
poetry add pydantic-settings
```

**Листинг 5.7.** Установка pydantic-settings.

```python
# app/core/config.py
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "SentimentApp"
    app_version: str = "0.1.0"

    database_url: str = "postgresql://sentiment:sentiment@localhost:5432/sentiment"
    redis_url: str = "redis://localhost:6379/0"

    jwt_secret: SecretStr = Field(default="change-me")
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15

    # тарифы из PRD (глава 1), кредиты за строку
    free_monthly_credits: int = 100
    pro_monthly_credits: int = 1000
    credits_per_row: int = 1


settings = Settings()
```

**Листинг 5.8.** `app/core/config.py` — класс Settings. Все значения имеют дефолты для локальной разработки, но **переопределяются** из `.env` или переменных окружения по имени поля в верхнем регистре (`DATABASE_URL=...` → `database_url`). Обрати внимание на `jwt_secret: SecretStr` — применение приёма из главы 4 (рис. 4.2): секрет в модели есть, в распечатке — нет.

```text
# .env.example — коммитится; настоящий .env — нет
DATABASE_URL=postgresql://sentiment:sentiment@localhost:5432/sentiment
REDIS_URL=redis://localhost:6379/0
JWT_SECRET=dev-only-secret-change-me
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=15
FREE_MONTHLY_CREDITS=100
PRO_MONTHLY_CREDITS=1000
CREDITS_PER_ROW=1
```

**Листинг 5.9.** `.env.example` — «шаблон» окружения. В `.gitignore` из главы 3 уже стоит `.env`: настоящий файл с секретами никогда не коммитится, а `.env.example` — всегда, чтобы коллега знал, **какие** переменные нужны, и мог завести свои. Это и есть SDD-нить на уровне окружения: спека переменных (example) → настройки (env) → проверка (приложение стартует и не падает на отсутствующем ключе).

Проверь себя: почему дефолты в `Settings` — не «секреты в коде»? Потому что это значения для локальной разработки, а не для прода: продакшен-контейнер получает настоящий `JWT_SECRET` из окружения (глава 16, Docker Compose), и дефолт просто не используется. Опасны не дефолты, а секреты, у которых **нет** пути переопределения.

Два пояснения к листингу 5.8. `extra="ignore"` говорит Settings пропускать переменные, которых нет в классе: в `.env` рядом с нашими лежат переменные самой ОС и других инструментов, и падать из-за каждой чужой — хуже, чем молча игнорировать (проверка «всё ли нужное есть» происходит сама: поля без дефолта и без значения в окружении упадут с внятной ошибкой валидации — тем самым 422-сообществом, которое мы разобрали в главе 4). Второе — в продакшене `.env`-файл не используется вовсе: значения приходят из переменных окружения контейнера (`environment:` в docker-compose, глава 16), а `.env` — это инструмент разработчика. Один класс читает оба способа, потому что переменные окружения имеют приоритет над `.env` по умолчанию.

> [!warning] Типичные ошибки
> **«Закоммитить .env с секретами»** (раздел 5.3). Коммит с секретом не откатывается удалением файла — секрет остаётся в истории git, и на GitHub он будет найден ботом-сканером раньше, чем ты заметишь. Правила: `.env` в `.gitignore` с первого дня, `.env.example` коммитится, при утечке секрет немедленно ротируется, а не «удаляется».

## 5.4. Структурированное логирование

`print()` не переживёт продакшен. Он не имеет уровней (что ошибка, а что отладка?), не имеет контекста (в каком запросе случилось?), и его невозможно искать: grep по тексту из сотен тысяч строк — это не отладка, а археология.

**structlog** решает это структурой: лог — не строка, а событие с полями. В продакшене записи сериализуются в JSON, и каждый лог — это документ, который можно искать по полям (`level=error AND request_id=abc123`).

```bash
poetry add structlog
```

**Листинг 5.10.** Установка structlog.

```python
# app/core/logging.py
import logging
import time
import uuid

import structlog


def add_request_id(
    logger, method_name: str, event_dict: dict
) -> dict:
    """Добавляет request_id, если его ещё нет."""
    event_dict.setdefault("request_id", str(uuid.uuid4()))
    return event_dict


def setup_logging(debug: bool = False) -> None:
    level = logging.DEBUG if debug else logging.INFO
    structlog.configure(
        processors=[
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.add_log_level,
            add_request_id,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(level),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str = "app") -> structlog.stdlib.BoundLogger:
    return structlog.get_logger(name)
```

**Листинг 5.11.** `app/core/logging.py` — настройка structlog. Три процессора собирают запись: время в ISO-формате, уровень, `request_id`. JSON-рендер включён всегда — в этой книге мы пишем конфиг один раз для прода и не делаем «отдельную красивую версию для разработки»; различает записи только уровень (`DEBUG` при `debug=True`).

Как выглядит результат — две записи из жизни SentimentApp:

```json
{"timestamp": "2026-11-30T12:00:00Z", "level": "info", "event": "batch_accepted", "request_id": "a1b2c3", "user_id": 42, "rows": 1000, "credits_reserved": 1000}
{"timestamp": "2026-11-30T12:00:07Z", "level": "error", "event": "ml_task_failed", "request_id": "a1b2c3", "task_id": "t-991", "error": "model load timeout"}
```

**Листинг 5.12.** Две записи лога в JSON. Смотри на `request_id`: обе записи — про один и тот же запрос, хотя одна случилась в API, а вторая — в Celery-воркере семь секунд спустя. Это **correlation ID**: сквозной идентификатор, по которому история одного запроса собирается из всех частей системы (и передаётся в очередь, глава 12). Такой поиск — одно поле, а не вечер чтения текстовых логов.

Откуда `request_id` берётся у каждого запроса — из middleware, которую мы обещали на рисунке 5.4:

```python
# app/core/middleware.py — фрагмент
import time
import uuid

from fastapi import FastAPI, Request

from app.core.logging import get_logger

logger = get_logger("http")


def register_request_logging(app: FastAPI) -> None:
    @app.middleware("http")
    async def request_logging(request: Request, call_next):
        request_id = request.headers.get("X-Request-Id", str(uuid.uuid4()))
        start = time.perf_counter()
        response = await call_next(request)
        logger.info(
            "http_request",
            request_id=request_id,
            method=request.method,
            path=request.url.path,
            status=response.status_code,
            duration_ms=round((time.perf_counter() - start) * 1000, 2),
        )
        response.headers["X-Request-Id"] = request_id
        return response
```

**Листинг 5.13.** Middleware логирования запроса. Каждый входящий запрос получает `request_id` (или берёт его от клиента — так прокси-цепочки коррелируют события), логируется со статусом и длительностью, и отдаёт `request_id` назад в заголовке. Именно эти записи станут метриками Prometheus в главе 17 — среднее время ответа и долю 5xx мы теперь считаем из логов почти бесплатно.

Проверь себя: чем структурированный лог лучше строкового, кроме поиска? Тем, что он **сравним агрегатно**: по полю `level=error` за сутки — график отказов для Grafana (глава 17); по `rows` — средний размер загрузок для продакшен-решений о тарифах (глава 13). Текстовый лог отвечает на вопрос «что случилось», структурированный — «что происходит».

## 5.5. Обработка ошибок

В главе 3 мы выбрасывали `HTTPException` с `detail` — и каждый эндпоинт сам решал, как выглядит ошибка. Противоречия здесь притаились: один разработчик пишет `{"detail": "..."}`, второй — `{"error": {"message": "..."}}`, и дашборд, который парсит ошибки, ломается на каждой второй. Решение — **exception handler**: глобальный обработчик, который переводит исключение в единый формат.

```python
# app/main.py — фрагмент
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.core.logging import get_logger

logger = get_logger(__name__)


@app.exception_handler(ValueError)
async def value_error_handler(request: Request, exc: ValueError) -> JSONResponse:
    logger.error(
        "value_error",
        path=request.url.path,
        message=str(exc),
    )
    return JSONResponse(
        status_code=400,
        content={"error": {"code": "bad_request", "message": str(exc)}},
    )
```

**Листинг 5.14.** `exception_handler` для ValueError. Лог — до ответа: каждый необработанный отказ фиксируется с путём и сообщением, а клиент получает **осознанный** 400 с телом `{"error": {...}}` вместо стектрейса-500.

Второй обработчик, который стоит поставить сразу, — для валидационных ошибок FastAPI: по умолчанию 422 возвращается в формате `{"detail": [...]}`, а нам нужен единый контракт `{"error": {...}}` на всё:

```python
# app/main.py — продолжение
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


@app.exception_handler(RequestValidationError)
async def validation_error_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "validation_error",
                "detail": exc.errors(),
            }
        },
    )
```

**Листинг 5.15.** Единый формат для 422. Смотри на деталь: `loc`/`msg`/`type` из главы 4 сохранены внутри `detail` — ничего не потеряно, но клиент читает один и тот же верхнеуровневый формат и для 400, и для 422, и для будущих доменных ошибок главы 11.

Различие 500 и осознанного отказа — то, о чём мы говорили в главе 3, теперь обретает код. **Осознанный отказ** — это ситуация, которую мы предвидели и которую можно описать словами: «недостаточно кредитов», «файл не CSV», «email занят». Она должна возвращать 4xx с понятным сообщением. **Необработанная ошибка** — это то, чего мы не предвидели; её правильный ответ — 500, запись в лог с полным стектрейсом и никаких внутренних деталей наружу (клиенту не нужно знать имена таблиц). В главе 11 мы добавим в этот механизм доменные исключения (`InsufficientCreditsError` и соседи), а правило уже одно: **ошибка — это часть контракта API, оформи её так же аккуратно, как успех.**

## 5.6. Скелет SentimentApp

Теперь соберём всё. Структура каталогов повторяет архитектурную спеку из главы 2: HTTP-слой отдельно, бизнес-логика отдельно, данные отдельно.

```text
sentiment-app/
├── app/
│   ├── __init__.py
│   ├── main.py               # сборка: FastAPI + роутеры + lifespan
│   ├── api/                  # HTTP-слой: роутеры, Depends
│   │   ├── __init__.py
│   │   ├── health.py         # GET /health
│   │   └── reviews.py        # CRUD отзывов (глава 3 → переезд)
│   ├── core/                 # инфраструктура, без бизнес-логики
│   │   ├── __init__.py
│   │   ├── config.py         # Settings (листинг 5.8)
│   │   └── logging.py        # structlog (листинг 5.11)
│   ├── schemas/              # DTO (глава 4)
│   │   ├── __init__.py
│   │   └── review.py
│   ├── models/               # SQLAlchemy-Entity (глава 7 — пока пусто)
│   │   └── __init__.py
│   ├── services/             # бизнес-логика (начнём в главе 7)
│   │   └── __init__.py
│   └── db/                   # сессии и репозитории (главы 7–8)
│       └── __init__.py
├── tests/
│   └── test_schemas.py       # из главы 4
├── .env.example              # листинг 5.9
├── pyproject.toml
└── poetry.lock
```

**Рис. 5.3.** Дерево каталогов SentimentApp после главы 5. Смотри на `app/core/`: это единственный пакет, который ничего не знает о бизнес-логике — только конфиг, логи и позже безопасность. Модули из спеки (глава 2) живут на уровне `app/api/` + `app/services/`, и границы из спеки становятся границами пакетов.

Роутеры — способ разложить эндпоинты по файлам, а не валить их в один `main.py`:

```python
# app/api/health.py
from fastapi import APIRouter

from app.core.config import settings

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict:
    return {"status": "ok", "version": settings.app_version}
```

**Листинг 5.16.** `app/api/health.py` — роутер. Обрати внимание на две перемены против главы 3: версия берётся из конфига (одна истина в Settings), а тег `tags=["health"]` группирует эндпоинты в Swagger UI.

```python
# app/main.py
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import health
from app.core.config import settings
from app.core.logging import setup_logging


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging(debug=False)
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=lifespan,
)

app.include_router(health.router)
```

**Листинг 5.17.** `app/main.py` — сборка приложения. Каждый новый модуль добавляется одной строкой `include_router`; `main.py` остаётся тонким, как и должен быть entrypoint: ничего не решать, только собирать. Отдельно подключи middleware из раздела 5.4 — `register_request_logging(app)` перед роутерами: middleware должна быть первым на пути запроса, иначе часть событий потеряет `request_id`.

Зафиксируем правило зависимостей между пакетами — оно станет «импортной» версией архитектурной спеки:

| Пакет | Может импортировать | Не может импортировать |
|---|---|---|
| `app/api/` | `app/services/`, `app/schemas/`, `app/core/` | `app/models/`, `app/db/` |
| `app/services/` | `app/db/`, `app/schemas/`, `app/core/` | `app/api/` |
| `app/db/` | `app/models/`, `app/core/` | `app/api/`, `app/services/` |
| `app/core/` | — (только внешние библиотеки) | любой пакет приложения |

**Рис. 5.5.** Правила зависимостей между пакетами. Смотри на `app/core/` — он ничего не импортирует из приложения и потому не может начать «знать» про HTTP или бизнес-логику. Это те же границы модулей из спеки (глава 2), записанные на языке импортов: нарушить их можно только явно, и такой импорт виден в code review за секунду.

```mermaid
flowchart LR
    C["Client"] -->|"HTTP request"| MW["Middleware:\nrequest_id, logging"]
    MW --> RT["Router:\napp/api/"]
    RT -->|"Depends"| DEP["Dependencies:\nget_db, auth (ch. 11)"]
    DEP --> H["Handler:\napi/endpoints"]
    H --> S["Service:\napp/services/\nbusiness logic"]
    S --> REP["Repository:\napp/db/ (ch. 8)"]
    REP --> DB[("PostgreSQL")]
    S --> Q["Celery task\n(ch. 12)"]
    H -->|"response_model"| MW
```

**Рис. 5.4.** Место темы в архитектуре SentimentApp: путь запроса через слои. Смотри на стрелки: запрос входит через middleware, получает `request_id`, попадает в роутер, тянет зависимости и доходит до обработчика; обработчик не ходит в базу напрямую — он вызывает сервис, сервис — репозиторий (появится в главе 8), репозиторий — PostgreSQL. Пунктирная ветка в очередь Celery — загляд в главу 12. У каждого слоя — одна ответственность, и вся эта структура уже видна в дереве каталогов на рисунке 5.3.

Проверь себя: почему обработчик не вызывает репозиторий напрямую, а идёт через сервис? Потому что иначе HTTP-слой знал бы о хранении, и тест на «недостаточно кредитов» требовал бы живой базы. Сервис — точка, в которой бизнес-правила живут и тестируются без HTTP и без БД; обработчик лишь переводит HTTP в вызов сервиса. Это паттерн, который будем соблюдать до конца книги.

> [!tip] Попробуй сам
> Вынеси свои настройки из кода в `.env`: пройдись по `app/` и найди все литералы, которые меняются между окружениями (URL, порты, лимиты). Перенеси их в `Settings` и `.env.example`, замени в коде на `settings.<поле>` и запусти приложение с изменённым `.env` — убедись, что `/health` возвращает новую версию из конфига.

## Типичные ошибки

> [!warning] Типичные ошибки
> **«Закоммитить .env с секретами»** (раздел 5.3). Секрет в истории git не «удаляется файлом» — он ротируется. `.env` в `.gitignore` с первого дня, `.env.example` — коммитится.
>
> **«Одна глобальная сессия/соединение на всё приложение»** (разделы 5.1, 5.3). Глобальное соединение не переживает обрыв сети, его невозможно подменить в тестах и оно станет узким местом на первом же параллельном тесте. Зависимость с yield-очисткой — правильный контур: сессия на запрос, дисциплина транзакции в одном месте.
>
> **«print() вместо логов»** (раздел 5.4). print не имеет уровня и контекста, не собирается в JSON и не ищется по полям. В проде такой лог либо выключен, либо бесполезен.
>
> **«Секреты в логах»** (разделы 5.3, 5.4). Логируя объект целиком, ты выносишь пароли и ключи в файлы, которые живут дольше кода. Правило: логируй **события и идентификаторы**, не payloads; секреты — только через `SecretStr` (глава 4, рис. 4.2).

## Резюме

- DI через `Depends` передаёт зависимости снаружи: обработчик не создаёт базу, а объявляет, что она нужна; зависимости кэшируются в рамках запроса.
- Yield-зависимость описывает полный цикл ресурса — подготовку, выдачу и уборку; дисциплина транзакции живёт в одном месте, а не в каждом обработчике.
- `dependency_overrides` подменяет зависимость в тесте одной строкой — без `mock.patch` и без поднятия инфраструктуры.
- Lifespan выполняет тяжёлую подготовку (загрузка модели) до приёма трафика и уборку при остановке.
- Конфигурация — `pydantic-settings`: `Settings` с дефолтами для разработки, переопределяемыми из `.env`; `.env` не коммитится, `.env.example` — коммитится.
- Логи — structlog в JSON: время, уровень, событие, `request_id` как correlation ID между API и воркером.
- `exception_handler` даёт единый формат ошибок и различает осознанный отказ (4xx с сообщением) и необработанную ошибку (500 + полный лог).
- Скелет SentimentApp собран: `api/`, `core/`, `schemas/`, `services/`, `models/`, `db/` — границы модулей из спеки стали границами пакетов.

> [!info] Состояние репозитория
> Глава 5 — каркас проекта.
>
> ```
> sentiment-app/
> ├── app/
> │   ├── main.py               # листинг 5.17: роутеры + lifespan
> │   ├── api/
> │   │   ├── __init__.py
> │   │   ├── health.py         # листинг 5.16
> │   │   └── reviews.py        # CRUD из глав 3–4, переезжает на роутер
> │   ├── core/
> │   │   ├── __init__.py
> │   │   ├── config.py         # листинг 5.8
> │   │   └── logging.py        # листинг 5.11
> │   ├── schemas/
> │   │   ├── __init__.py
> │   │   └── review.py         # листинг 4.13
> │   ├── models/__init__.py    # пусто до главы 7
> │   ├── services/__init__.py  # пусто до главы 7
> │   └── db/__init__.py        # пусто до глав 7–8
> ├── tests/
> │   └── test_schemas.py       # листинг 4.15
> ├── .env.example              # листинг 5.9
> ├── .gitignore
> ├── pyproject.toml
> ├── poetry.lock
> └── README.md
> ```
>
> Пакеты `models/`, `services/`, `db/` созданы пустыми — это «мебель по спеке»: комнаты есть, жильцы переезжают в главах 7–8. Пакет `core/` с этого момента почти не меняется до конца книги.

## Контрольные вопросы

Ответь своими словами; если ответ «не собирается» — вернись к разделу.

1. Назови три проблемы глобального соединения с БД и чем их закрывает DI (раздел 5.1)?
2. Что делает yield-зависимость до, во время и после ответа обработчика (раздел 5.1)?
3. Чем `dependency_overrides` лучше `mock.patch` для подмены зависимости (раздел 5.1)?
4. Что инициализируется в lifespan до приёма трафика и почему нельзя «лениво» (раздел 5.2)?
5. Какие значения живут в `.env`, а какие — в `.env.example`, и что происходит при утечке секрета (раздел 5.3)?
6. Почему логи — JSON и что даёт `request_id` между API и Celery-воркером (раздел 5.4)?
7. Чем осознанный отказ отличается от необработанной ошибки, и что возвращается в каждом случае (раздел 5.5)?
8. Почему обработчик не ходит в репозиторий напрямую (раздел 5.6)?

## Что дальше

Каркас готов, конфиг подключён, логи структурированы — но данные всё ещё живут в учебном словаре, а «словарь — не база», как мы выяснили в главе 3 (рис. 3.11). В главе 6 мы поставим PostgreSQL в Docker, изучим реляционную модель и SQL с нуля — и напишем руками те запросы, которые потом перестанем писать руками, доверив их ORM в главе 7.
