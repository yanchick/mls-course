---
title: Глава 18. Безопасность векторы атак и защита
---


# Глава 18. Безопасность: векторы атак и защита

> *«Безопасность — не функция, которую добавляют в конце, а свойство, которое либо есть у архитектуры, либо нет. Вопрос не «взломают ли нас», а «сколько это будет стоить атакующему и нам».»*
>
> SentimentApp принимает файлы, хранит деньги и вызывает модель. Каждый из этих трёх фактов — причина, по которой им заинтересуются. В этой главе мы не будем строить крепость: мы закроем дешёвые и массовые атаки, которые составляют 95% реальных инцидентов небольших SaaS, — и научимся видеть, где проходит граница разумного.

**В этой главе:**

- составишь карту угроз для SaaS и поймёшь, кому и зачем нужен твой сервис;
- разберёшь принцип defense in depth на пяти уровнях;
- настроишь CORS так, чтобы браузерный дашборд работал, а чужие сайты — нет;
- сделаешь rate limiting по тарифам: 60 запросов в час для free, 1000 для pro;
- увидишь SQL-инъекцию вживую и поймёшь, почему ORM спасает не всегда;
- закроешь XSS на уровне ответов и интерфейса;
- научишься хранить секреты так, чтобы они не утекали через образ и git;
- соберёшь чек-лист безопасности MVP с привязкой к главам.

## 18.1. Карта угроз

Первое, что нужно понять: атакуют не «хакеры» вообще, а конкретные люди с конкретной мотивацией. Для сервиса сентимент-анализа мотиваций четыре:

- **Деньги.** Украсть кредиты, получить бесплатный инференс, подделать платёж, вывести бонусы. Это самый частый мотив для SaaS с балансом.
- **Ресурсы.** Использовать твой сервис как бесплатный вычислитель: загрузить миллион строк, занять все воркеры, положить очередь. Цель — не данные, а твой CPU.
- **Данные.** Выкачать чужие отзывы, историю, email. Для SentimentApp это меньше риска, чем для медицины, но персональные данные в отзывах есть всегда.
- **Репутация и спам.** Подменить результаты, залить мусор, использовать API для рассылки или накрутки.

```mermaid
flowchart LR
    M["Мотив"] --> M1["Деньги"]
    M --> M2["Ресурсы"]
    M --> M3["Данные"]
    M --> M4["Спам / репутация"]
    M1 --> V1["Подделка вебхука"]
    M1 --> V2["Гонка списаний"]
    M2 --> V3["Огромный CSV"]
    M2 --> V4["Брутфорс логина"]
    M3 --> V5["IDOR: чужой task_id"]
    M3 --> V6["SQL-инъекция"]
    M4 --> V7["XSS в дашборде"]
    V1 --> C1["HMAC + idempotency"]
    V2 --> C2["FOR UPDATE, транзакция"]
    V3 --> C3["Лимиты размера и очереди"]
    V4 --> C4["Rate limit на /auth/login"]
    V5 --> C5["Проверка владельца"]
    V6 --> C6["Параметризация"]
    V7 --> C7["Экранирование + CSP"]
    style M1 fill:#f9d5d5,stroke:#b33
    style C1 fill:#d7eed7,stroke:#2e7d32
    style C2 fill:#d7eed7,stroke:#2e7d32
    style C4 fill:#d7eed7,stroke:#2e7d32
    style C5 fill:#d7eed7,stroke:#2e7d32
```

**Рис. 18.1.** Карта «мотив → вектор → средство». На рисунке 18.1 видно, что большинство угроз закрывается не экзотическими средствами, а теми, что мы уже построили: транзакциями (глава 13), проверкой владельца (глава 12), HMAC (глава 13). Безопасность — это во многом дисциплина использования того, что уже есть.

Отдельно про **IDOR** (Insecure Direct Object Reference) — самую недооценённую уязвимость API. Она звучит скучно: «пользователь подставил чужой идентификатор». На практике это `GET /ml/status/{task_id}` без проверки, что задача принадлежит тому, кто спрашивает. В главе 12 мы такую проверку сделали; в этой главе — проверим, что она есть везде: история, платежи, API-ключи.

**Defense in depth** (эшелонированная защита) — принцип, по которому один слой не считается достаточным. Если сломали валидацию — сработает параметризация; если украли токен — сработает короткий срок жизни и ротация; если положили API — сработает лимит на очередь и алерт.

```mermaid
flowchart TB
    U["Пользователь / атакующий"] --> F
    subgraph L1["1. Сеть"]
        F["Firewall: 80/443<br/>SSH только по ключу"]
    end
    F --> E
    subgraph L2["2. Край"]
        E["Caddy: TLS, лимит тела<br/>rate limit на логин"]
    end
    E --> A
    subgraph L3["3. Аутентификация"]
        A["JWT: подпись, exp<br/>RBAC по тарифам"]
    end
    A --> P
    subgraph L4["4. Приложение"]
        P["Pydantic: валидация<br/>проверка владельца, CORS"]
    end
    P --> D
    subgraph L5["5. Данные"]
        D["Параметризация SQL<br/>минимум прав, бэкапы"]
    end
    style L1 fill:#eef2ff,stroke:#4338ca
    style L3 fill:#dbeafe,stroke:#1e40af
    style L5 fill:#d7eed7,stroke:#2e7d32
```

**Рис. 18.2.** Пять уровней защиты SentimentApp. На рисунке 18.2 видно, что ни один уровень не является «главным»: атака должна пройти все пять, чтобы навредить. Именно поэтому мы не тратим все силы на один идеальный слой — дешевле сделать пять разумных.

Принцип «защищаемся от дешёвых атак» звучит цинично, но он верен для MVP. Ты не защитишься от целевой атаки с бюджетом; но массовый бот, который перебирает пароли, парсит API и заливает мусор, должен упираться в лимиты и 429 — иначе ты будешь платить за чужой интерес.

## 18.2. CORS

**CORS** (Cross-Origin Resource Sharing) — механизм браузера, который решает, может ли страница с одного origin (`https://app.sentiment.ru`) читать ответы с другого (`https://api.sentiment.ru`). Важно: CORS — не защита сервера от запросов. Запрос дойдёт и без CORS; браузер просто не даст **прочитать ответ** скрипту с чужого сайта.

Частая ошибка — поставить `allow_origins=["*"]` «чтобы заработало». С `allow_credentials=True` браузер такой конфигурации не разрешит вовсе (спецификация запрещает `*` вместе с credentials), а без credentials ты открываешь чтение ответов любому сайту — включая фишинговую страницу, которая от твоего имени дёргает API, если токен лежит в cookie.

```python
# app/main.py — CORS
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    expose_headers=["X-Request-ID"],
    max_age=600,
)
```

```python
# app/core/config.py — дополнение
from pydantic import field_validator


class Settings(BaseSettings):
    ...
    cors_origins: list[str] = ["http://localhost:8501"]

    @field_validator("cors_origins")
    @classmethod
    def no_wildcard(cls, value: list[str]) -> list[str]:
        if "*" in value:
            raise ValueError("wildcard CORS is forbidden; list explicit origins")
        return value
```

**Листинг 18.1.** CORS для SentimentApp. `allow_credentials=False`, потому что мы используем `Authorization: Bearer`, а не cookie: браузер не прикладывает токен автоматически, и CSRF-риск резко ниже. Валидатор в настройках не даёт выстрелить в ногу через `.env`: `CORS_ORIGINS=["*"]` уронит приложение на старте, а не тихо откроет API. В продакшене список — конкретные домены дашборда и лендинга; `localhost:8501` остаётся только в dev-конфиге.

Если дашборд и API живут на одном домене за Caddy (`/api/*` проксируется), CORS вообще не нужен: origin один. Это самый простой и самый безопасный вариант, и в главе 19 мы к нему придём.

## 18.3. Rate limiting

**Rate limiting** (ограничение частоты) — ответ на вопрос «сколько запросов в единицу времени можно». Без него: бот перебирает пароли, парсер выкачивает историю, один пользователь загружает CSV на 50 МБ и занимает все воркеры. С ним: атакующий упирается в 429, а честный пользователь почти не замечает ограничения.

Лимиты SentimentApp привязаны к тарифам из главы 13:

| Тариф | Логин | ML-запросы | История | API-ключи |
|---|---|---|---|---|
| free | 5/мин | 60/час | 60/час | 1 |
| pro | 20/мин | 1000/час | 1000/час | 5 |
| admin | 60/мин | без лимита | без лимита | 10 |

**Таблица 18.1.** Лимиты по тарифам. Логин ограничен жёстче остального: именно там живёт брутфорс. `admin` без лимита — не «привилегия», а удобство отладки; в проде лучше и ему поставить потолок, чтобы скомпрометированный админ не положил сервис.

```bash
poetry add slowapi
```

```python
# app/core/rate_limit.py
from fastapi import Request
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.core.security import decode_token


def rate_key(request: Request) -> str:
    """Ключ лимита: пользователь + тариф, иначе IP."""
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        try:
            payload = decode_token(auth.removeprefix("Bearer "))
            return f"user:{payload['sub']}:{payload.get('role', 'free')}"
        except Exception:
            pass
    return f"ip:{get_remote_address(request)}"


def limit_for(key: str) -> str:
    """Строка лимита для slowapi: зависит от тарифа."""
    tariff = key.rsplit(":", 1)[-1] if key.startswith("user:") else "free"
    return {"pro": "1000/hour", "admin": "100000/hour"}.get(tariff, "60/hour")


limiter = Limiter(key_func=rate_key, default_limits=["1000/hour"])
```

```python
# app/main.py — подключение лимитера
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.core.rate_limit import limiter

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)
```

```python
# app/api/ml.py — лимит на эндпоинт
from fastapi import APIRouter, Depends, Request

from app.core.rate_limit import limit_for, limiter

router = APIRouter(prefix="/ml", tags=["ml"])


@router.post("/submit", status_code=202)
@limiter.limit(limit_for)
async def submit(
    request: Request,
    payload: MLSubmitRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ...
```

**Листинг 18.2.** Rate limiting по тарифам. Приём с ключом `user:<id>:<role>` позволяет `limit_for` узнать тариф, не ходя в БД: роль уже в JWT (глава 11). `default_limits=["1000/hour"]` — страховка для эндпоинтов без явного декоратора: забыть лимит легко, а тысяча запросов в час с одного IP уже неприятна. Почему не 200? Потому что `/health` и `/metrics` тоже проходят через middleware: Prometheus скрейпит каждые 15 секунд (240 запросов в час), и слишком низкий общий лимит отключил бы мониторинг раньше, чем защитил API. `@limiter.limit(limit_for)` в slowapi принимает callable, который получает ключ и возвращает строку лимита.

Важно: лимит по умолчанию считается по IP. За Caddy IP клиента — это IP прокси, если не настроить `X-Forwarded-For` и `trusted_proxies`. Иначе весь трафик выглядит как один клиент, и лимит free-пользователя начнёт бить по всем. В главе 19 настроим Caddy так, чтобы реальный IP доезжал.

Ответ 429 должен быть полезным: сколько ждать и что делать.

```python
# app/core/errors.py — обработчик 429
from fastapi import Request
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded


async def rate_limit_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    detail = str(getattr(exc, "detail", ""))
    # slowapi формирует строку вида "60 per 1 hour" или "5 per 1 minute"
    retry_after = 3600 if "hour" in detail else 60

    return JSONResponse(
        status_code=429,
        headers={"Retry-After": str(retry_after)},
        content={
            "error": {
                "code": "rate_limited",
                "message": "Too many requests. Slow down or upgrade your plan.",
                "retry_after_seconds": retry_after,
                "upgrade_url": "/billing/packages",
            }
        },
    )
```

**Листинг 18.3.** Осмысленный 429. `Retry-After` — стандартный заголовок, по которому клиент (и наш Streamlit-дашборд) понимает, когда повторить. Здесь окно определяется по тексту `detail`: для лимитов в час — 3600 секунд, для минутных — 60. Это упрощение допустимо, потому что формат `detail` стабилен в пределах одной версии slowapi; если обновишь библиотеку — проверь тестом, что `Retry-After` остался осмысленным. Тело в едином формате `{"error": {...}}` из главы 5 даёт машиночитаемый `code` и человекочитаемое сообщение. Ссылка на тарифы — не реклама, а подсказка: часть пользователей действительно упрётся в free-лимит и захочет апгрейд.

```mermaid
flowchart TD
    R["Запрос"] --> J{"Есть Bearer-токен?"}
    J -->|"да"| P["decode_token<br/>sub, role"]
    J -->|"нет"| IP["Ключ: ip:адрес"]
    P --> K["Ключ: user:id:role"]
    IP --> T{"Тариф?"}
    K --> T
    T -->|"free"| L1["60/hour"]
    T -->|"pro"| L2["1000/hour"]
    T -->|"admin"| L3["100000/hour"]
    L1 --> C{"Счётчик в Redis<br/>меньше лимита?"}
    L2 --> C
    L3 --> C
    C -->|"да"| OK["Выполнить запрос"]
    C -->|"нет"| E["429 + Retry-After<br/>+ upgrade_url"]
    style E fill:#f9d5d5,stroke:#b33
    style OK fill:#d7eed7,stroke:#2e7d32
```

**Рис. 18.3.** Как выбирается лимит. На рисунке 18.3 видно, что тариф берётся из уже проверенного JWT, а не из запроса к БД: лимитер работает на каждом запросе и не должен добавлять сетевой вызов. Анонимный трафик падает в ветку по IP — именно её и защищает `client_ip` за прокси из главы 19.

> [!tip] Попробуй сам
> Зарегистрируй free-пользователя и отправь 61 запрос на `/ml/submit` в цикле (достаточно пустых батчей, чтобы не жечь кредиты). Убедись, что 61-й вернул `429` с `Retry-After`, а в Prometheus вырос `http_requests_total{status="429"}`. Затем повтори с токеном pro и проверь, что лимит другой. Это упражнение проверяет сразу три вещи: ключ лимита, тариф в JWT и метрику.

## 18.4. Инъекции

**Инъекция** — ситуация, когда данные пользователя интерпретируются как код или команда. В веб-API три классических вида: SQL, XSS и NoSQL.

### SQL-инъекция

Она выглядит так: строка запроса собирается конкатенацией, и пользовательский ввод меняет логику запроса.

```python
# КАК НЕ НАДО
email = request.query_params["email"]
query = f"SELECT id, email FROM users WHERE email = '{email}'"
await session.execute(text(query))
```

**Листинг 18.4.** Уязвимый запрос. Если `email` равен `' OR '1'='1`, запрос вернёт всех пользователей. Если `'; DROP TABLE users; --`, всё зависит от прав и от того, разрешает ли драйвер несколько инструкций. Это не гипотетика: SQL-инъекция десятилетиями держится в топе OWASP.

ORM с параметризацией спасает, потому что значения передаются отдельно от текста запроса:

```python
# app/repositories/user_repository.py
from sqlalchemy import select

stmt = select(User).where(User.email == email)
user = (await session.execute(stmt)).scalar_one_or_none()
```

**Листинг 18.5.** Безопасный вариант. SQLAlchemy отправит `WHERE email = $1` и передаст значение отдельным параметром — база не будет парсить его как SQL. Это работает и для `insert`, и для `update`, и для `delete`.

Но ORM спасает **не всегда**. Как только появляется сырой SQL — динамическая сортировка, сложный отчёт, `text()` — параметризация снова становится твоей обязанностью:

```python
# КАК НЕ НАДО: сортировка подставляется в текст
sort = request.query_params.get("sort", "created_at")
query = text(f"SELECT * FROM ml_requests ORDER BY {sort} LIMIT 50")
```

```python
# app/repositories/ml_request_repository.py
from sqlalchemy import text

ALLOWED_SORTS = {
    "created_at": "created_at",
    "credits": "credits_charged",
    "status": "status",
}

sort_column = ALLOWED_SORTS.get(request.query_params.get("sort"), "created_at")
query = text(
    f"SELECT id, status, credits_charged FROM ml_requests "
    f"WHERE user_id = :user_id ORDER BY {sort_column} DESC LIMIT :limit"
)
rows = (await session.execute(
    query, {"user_id": user.id, "limit": 50}
)).mappings().all()
```

**Листинг 18.6.** Сырой SQL с белым списком. Идентификаторы (имена таблиц и колонок) нельзя параметризовать — поэтому единственный безопасный способ подставить сортировку — **сопоставить** пользовательский ввод с фиксированным словарём. `ALLOWED_SORTS.get(..., "created_at")` отбрасывает всё неизвестное. Значения (`user_id`, `limit`) идут параметрами. Правило: в f-строку попадает только то, что ты сам написал в коде, никогда — то, что пришло от пользователя.

```mermaid
sequenceDiagram
    autonumber
    participant U as "Пользователь"
    participant API as "FastAPI"
    participant DB as "PostgreSQL"

    U->>API: email = ' OR '1'='1
    Note over API: НЕБЕЗОПАСНО:<br/>f"WHERE email = '{email}'"
    API->>DB: SELECT ... WHERE email = '' OR '1'='1'
    DB-->>API: все строки таблицы
    API-->>U: чужие данные

    U->>API: email = ' OR '1'='1
    Note over API: БЕЗОПАСНО:<br/>select(User).where(User.email == email)
    API->>DB: SELECT ... WHERE email = $1
    Note right of DB: $1 = "' OR '1'='1"<br/>как строка, не как SQL
    DB-->>API: 0 строк
    API-->>U: 401 / пусто
```

**Рис. 18.4.** Один ввод — два исхода. На рисунке 18.4 видно, что разница не в «фильтрации опасных символов», а в том, **кто парсит ввод**: при конкатенации — база, при параметризации — драйвер, который передаёт значение отдельно от текста запроса. Поэтому экранирование кавычек — плохая замена параметризации: оно ломается на кодировках и на нестандартных драйверах.

Отдельно — про права БД. Приложение должно ходить в базу пользователем, у которого есть только `SELECT/INSERT/UPDATE/DELETE` на свои таблицы, без `DROP` и без доступа к `pg_catalog`. Это второй слой: даже если инъекция случится, `DROP TABLE` не сработает.

### XSS

**XSS** (Cross-Site Scripting) — внедрение скрипта в страницу, которую смотрит другой пользователь. В API-сервисе главный вектор — не сам JSON, а интерфейс, который его показывает. Streamlit по умолчанию экранирует текст, но `st.markdown(..., unsafe_allow_html=True)` и `st.components.v1.html` отключают защиту.

Правила для SentimentApp простые:

1. **API отдаёт данные, не HTML.** Никаких `"<b>"` в ответах; форматирование — дело клиента.
2. **Pydantic валидирует длину и допустимые символы.** Отзыв на 10 МБ с тегами — не отзыв.
3. **Интерфейс экранирует.** В Streamlit — не использовать `unsafe_allow_html` для пользовательских данных; в шаблонах — автоэкранирование.
4. **CSP** на уровне Caddy: для API — `default-src 'none'`, для дашборда — политика, совместимая со Streamlit (он использует inline-скрипты и websocket), собранная в report-only режиме. Она не спасёт API, но спасёт страницу от сторонних скриптов.

```python
# app/schemas/review.py — ограничение полезной нагрузки
from pydantic import BaseModel, Field, field_validator


class ReviewItem(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    rating: int | None = Field(default=None, ge=1, le=5)

    @field_validator("text")
    @classmethod
    def strip_control_chars(cls, value: str) -> str:
        cleaned = "".join(ch for ch in value if ch.isprintable() or ch in "\n\t")
        return cleaned.strip()
```

**Листинг 18.7.** Валидация отзыва. `max_length=5000` — не только про XSS: это защита от «отзыва» на 10 МБ, который раздувает JSONB и очередь. Фильтр управляющих символов убирает `\x00` и прочие байты, которые ломают драйверы и логи. Это не заменяет экранирование на клиенте, но уменьшает поверхность.

### NoSQL-инъекция

В SentimentApp NoSQL нет, но принцип стоит знать: в MongoDB запрос `{"email": {"$ne": null}}` вернёт первого пользователя, если тело запроса передаётся в базу без проверки типов. Лекарство то же — схема: Pydantic-поле `email: EmailStr` не пропустит объект вместо строки.

## 18.5. Секреты

**Секрет** — значение, знание которого даёт доступ: пароль БД, `JWT_SECRET`, ключ ЮKassa, токен Telegram-бота. Три правила, которые закрывают 90% утечек:

1. **Секрет не в коде и не в образе.** `.env` в `.gitignore` с первого дня (глава 5), в Dockerfile — ни `ENV`, ни `ARG` с секретом. Если секрет попал в слой, он останется в истории образа даже после удаления строки — образ надо пересобрать и секрет **ротировать**.
2. **Секрет не в логах.** structlog с `SecretStr` из главы 5 не печатает значение; но `log.info("config", **settings.model_dump())` напечатает всё. Явно исключай поля или логируй только имена.
3. **Секрет ротируется.** Смена `JWT_SECRET` разлогинивает всех — это нормальная цена компрометации; смена пароля БД требует перезапуска; ключ ЮKassa перевыпускается в кабинете. Храни секреты так, чтобы их можно было поменять без правки кода.

```python
# app/core/config.py — секреты как SecretStr
from pydantic import SecretStr


class Settings(BaseSettings):
    jwt_secret: SecretStr
    yookassa_secret_key: SecretStr
    yookassa_webhook_secret: SecretStr
    telegram_bot_token: SecretStr | None = None
```

```yaml
# docker-compose.prod.yml — секреты через файлы
services:
  api:
    secrets:
      - jwt_secret
      - yookassa_secret_key
    environment:
      JWT_SECRET_FILE: /run/secrets/jwt_secret

secrets:
  jwt_secret:
    external: true
  yookassa_secret_key:
    external: true
```

**Листинг 18.8.** Секреты в настройках и в compose. `SecretStr` защищает от случайной печати, но не от `model_dump()` — об этом помни. Docker secrets монтируют файл в `/run/secrets/...`, а приложение читает его при старте (например, в `Settings` через `@field_validator` или отдельный загрузчик). Для одиночного VPS без Swarm проще `env_file` с правами `600`, но принцип тот же: секрет живёт в окружении сервера, а не в git.

> [!warning] Типичные ошибки
> **1. `JWT_SECRET` в коде или в дефолте прода.** Симптом: любой, кто видел репозиторий, может подписать токен с `role: admin`. Причина: дефолт `"change-me"` доехал до прода. Лекарство: поле без дефолта в прод-конфиге, проверка на старте, ротация.
> **2. `CORS *` вместе с credentials.** Симптом: «не работает логин из дашборда», и кто-то ставит `allow_origins=["*"], allow_credentials=True`. Браузер такое не пропустит, а если убрать credentials — откроет чтение ответов всем. Лекарство: явный список origin, Bearer-токен вместо cookie.
> **3. Лимит по IP за прокси.** Симптом: после деплоя все пользователи получают 429 одновременно. Причина: Caddy не передаёт реальный IP, и rate limiter видит один адрес. Лекарство: `trusted_proxies`, `X-Forwarded-For`, проверка `rate_key`.
> **4. Логирование тел запросов целиком.** Симптом: в логах пароли, токены и тексты отзывов. Лекарство: логировать метаданные (длина, хеш, `user_id`), не тело.

## 18.6. Чек-лист безопасности MVP

Этот список — не «прочитать и забыть», а пройти перед деплоем. Каждый пункт уже реализован в главе, указанной справа; если галочки нет — это долг, а не пожелание.

| Угроза | Средство | Глава |
|---|---|---|
| Поддельный вебхук | HMAC-подпись, `compare_digest` | 13 |
| Двойное начисление | idempotency key, таблица событий | 13 |
| Гонка списаний | `SELECT ... FOR UPDATE`, одна транзакция | 13 |
| Чужой `task_id` / платёж | проверка `user_id` на каждом чтении | 12, 13 |
| Брутфорс логина | лимит 5/мин, задержка, алерт | 18 |
| Перебор паролей по базе | bcrypt/argon2 + соль | 11 |
| Кража токена | access 15 мин, refresh с ротацией | 11 |
| SQL-инъекция | параметризация, белый список сортировок | 18 |
| XSS в дашборде | экранирование, CSP, без `unsafe_allow_html` | 18 |
| Огромный CSV | лимит размера тела и строк | 14, 18 |
| Утечка секретов | `.env` вне git, secrets, ротация | 5, 18 |
| Открытая база | порты только внутри сети, firewall | 16, 19 |
| Забытые dev-ручки | `DEBUG=false`, `/docs` закрыт в проде | 19 |
| Отсутствие следов | `request_id`, аудит `CreditTransaction` | 17 |

**Таблица 18.2.** Чек-лист безопасности MVP. Он же — карта для код-ревью: ревьюер идёт по строкам и проверяет, что средство на месте. Для продакшена добавь TLS (глава 19), бэкапы с проверкой восстановления (глава 19) и обновление зависимостей (`pip-audit` в CI, глава 19).

Проверь себя: чем плох `CORS *`? Он разрешает любому сайту читать ответы твоего API из браузера пользователя, а с credentials вообще не работает по спецификации — то есть либо небезопасно, либо не работает. Почему ORM не всегда спасает от инъекций? Потому что сырой SQL, динамические имена колонок и `text()` обходят параметризацию; ORM защищает только те запросы, которые сам строит. Где хранить секреты? В окружении сервера или secrets-хранилище, с ограниченными правами и возможностью ротации; никогда — в git, образе или логах.

## Резюме

- Составили карту угроз: деньги, ресурсы, данные, спам — и сопоставили каждому мотиву вектор и средство.
- Разобрали defense in depth на пяти уровнях: сеть, край, аутентификация, приложение, данные.
- Настроили CORS с явным списком origin и валидатором, запрещающим `*`.
- Сделали rate limiting по тарифам через slowapi: ключ «пользователь + роль», лимиты 60/1000 в час.
- Вернули осмысленный 429 с `Retry-After` и ссылкой на тарифы.
- Увидели SQL-инъекцию вживую и закрыли её параметризацией и белым списком сортировок.
- Закрыли XSS на уровне схем, интерфейса и CSP; вспомнили NoSQL-инъекцию.
- Зафиксировали три правила секретов: не в коде, не в логах, ротация.
- Собрали чек-лист из четырнадцати пунктов с привязкой к главам.

> [!info] Состояние репозитория
> - **Создано:** `app/core/rate_limit.py`, `app/core/errors.py`, `ops/alertmanager.yml` (канал безопасности), `security-checklist.md`.
> - **Дополнено:** `app/main.py` (CORS, limiter, обработчик 429), `app/core/config.py` (`cors_origins`, секреты), `app/api/ml.py` и `app/api/auth.py` (лимиты), `app/schemas/review.py` (ограничения длины).
> - **Настройки:** лимиты free 60/час, pro 1000/час, логин 5/мин; CORS только для дашборда; `SecretStr` для всех ключей.
> - **Наследует:** JWT и роли из главы 11, проверку владельца из главы 12, HMAC и идемпотентность из главы 13, лимиты `/api/v1` из главы 14, compose из главы 16, метрики 429 из главы 17.
> - **Дальше по нити:** в главе 19 firewall, TLS и non-root пользователь закроют сетевой уровень, а `pip-audit` в CI — уровень зависимостей.

## Что дальше

Локально сервис защищён разумно, но он всё ещё живёт на ноутбуке. Пора выставить его в интернет: VPS, домен, TLS, CI/CD, миграции до старта, бэкапы и масштабирование воркеров. Этим займётся глава 19.
