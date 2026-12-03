---
marp: true
html: true
size: "4:3"
paginate: true
math: katex
footer: "Лекция 8 · Docker и тестирование · ИТМО"
style: |
  :root {
    --beamer-blue: #1B50A0;
    --beamer-blue-dark: #123A75;
    --beamer-blue-light: #DCE8F8;
    --beamer-blue-mid: #7FA6DC;
  }
  section {
    font-family: "Latin Modern Sans", "CMU Sans", "Fira Sans", sans-serif;
    font-size: 24px;
    color: #1a1a1a;
    background: #ffffff;
  }
  h1, h2, h3 {
    color: var(--beamer-blue);
    font-weight: 700;
  }
  h1 { font-size: 1.5em; }
  h2 {
    font-size: 1.25em;
    border-bottom: 2.5px solid var(--beamer-blue);
    padding-bottom: 6px;
    margin-bottom: 20px;
  }
  h2::before {
    content: "";
    display: inline-block;
    width: 10px; height: 10px;
    background: var(--beamer-blue);
    margin-right: 10px;
  }
  strong { color: var(--beamer-blue-dark); }
  blockquote {
    border-left: 6px solid var(--beamer-blue);
    background: var(--beamer-blue-light);
    padding: 12px 18px;
    margin: 14px 0;
    color: #10305f;
  }
  blockquote p { margin: 0; }
  table {
    font-size: 0.8em;
    border-collapse: collapse;
    width: 100%;
  }
  th {
    background: var(--beamer-blue);
    color: #fff;
    padding: 6px 10px;
    text-align: left;
  }
  td { padding: 5px 10px; border-bottom: 1px solid var(--beamer-blue-mid); }
  tr:nth-child(even) td { background: #EFF4FB; }
  code {
    background: var(--beamer-blue-light);
    color: var(--beamer-blue-dark);
    padding: 1px 6px;
    border-radius: 3px;
    font-size: 0.9em;
  }
  pre { font-size: 0.72em; line-height: 1.35; }
  ul li { margin-bottom: 8px; }
  .block {
    border: 1.5px solid var(--beamer-blue);
    border-radius: 6px;
    margin: 12px 0;
    overflow: hidden;
  }
  .block .title {
    background: var(--beamer-blue);
    color: #fff;
    font-weight: 700;
    padding: 5px 14px;
    font-size: 0.88em;
  }
  .block .body { padding: 8px 16px; font-size: 0.88em; }
  .alert {
    background: var(--beamer-blue-light);
    border-left: 6px solid var(--beamer-blue);
    padding: 10px 16px;
    margin: 10px 0;
    font-size: 0.9em;
  }
  .example {
    background: #EEF4FC;
    border: 1px dashed var(--beamer-blue-mid);
    border-radius: 6px;
    padding: 8px 14px;
    margin: 10px 0;
    font-size: 0.86em;
  }
  .example .title { color: var(--beamer-blue); font-weight: 700; }
  .quiz {
    background: #10305f;
    color: #fff;
    border-radius: 8px;
    padding: 14px 20px;
    margin: 12px 0;
    font-size: 0.92em;
  }
  .quiz strong, .quiz em { color: #A8C6F0; }
  .cols { display: flex; gap: 26px; }
  .cols > div { flex: 1; }
  .center { text-align: center; }
  section.lead {
    background: linear-gradient(160deg, var(--beamer-blue-dark) 0%, var(--beamer-blue) 100%);
    text-align: left;
    color: #fff;
  }
  section.lead h1 { color: #fff; font-size: 1.9em; margin-bottom: 24px; }
  section.lead h2 { color: var(--beamer-blue-light); border: none; font-size: 1.1em; }
  section.lead h2::before { display: none; }
  section.lead p { color: var(--beamer-blue-light); font-size: 1.05em; }
  section.outline ol { columns: 2; column-gap: 60px; font-size: 0.95em; }
  section.outline ol li { margin-bottom: 6px; }
  footer {
    color: var(--beamer-blue);
    font-size: 16px;
  }

---


<!-- _class: lead -->

# Практикум по разработке ML-сервисов
## Лекция 8. Docker и тестирование

Ян · ИТМО
Неделя 9 · Модуль М8

---

<!-- _class: outline -->

## План лекции

1. Docker: образ, контейнер, слои
2. Multi-stage builds: «в прод не едут депенды для обучения»
3. Docker-compose полного сервиса
4. Тестирование: пирамида и инструментарий
5. Фикстуры: test\_db, async\_client, mock\_yookassa
6. Factory Boy: генерация данных
7. Что тестируем: auth, billing, ML-очередь
8. CI: GitHub Actions — lint → test → build
9. Агент + ревью: спека и чек-лист
10. Практика 8: контейнеризация проекта

---

## Где мы на карте курса

| Неделя | Модуль | Артефакт | Статус |
|:-:|:-:|---|:-:|
| 6–8 | М5–М7 | очередь, биллинг, интерфейсы | сдан |
| **9** | **М8 · Docker + тесты** | **контейнеры + CI** | **сегодня** |
| 10 | М9 · мониторинг | метрики и алерты | далее |

<div class="alert">Рубрика финала: «качество кода, тестов и спек — <strong>покрытие &gt; 70%</strong>» — это 30% оценки. М8 — модуль, который её закрывает.</div>

---

## Спека модуля М8

<div class="block">
  <div class="title">Spec: М8 — контейнеры и тесты</div>
  <div class="body">Dockerfiles (fastapi, celery) · compose с 5 сервисами · тест-кейсы по модулям · CI-пайплайн · edge cases (миграции при старте, перезапуск, покрытые ветки) · acceptance criteria</div>
</div>

Режим: **агент + тесты/CI** — агент генерирует, вы валидируете против спеки.

---

<!-- _class: lead -->

# Часть 1
## Docker: модель

---

## Образ, контейнер, слои

<div class="block">
  <div class="title">Три понятия</div>
  <div class="body"><strong>Образ</strong> — шаблон, собранный из слоёв (read-only) · <strong>Контейнер</strong> — запущенный экземпляр образа + writable-слой · <strong>Слой</strong> — инструкция Dockerfile: COPY, RUN, npm install и т.п.</div>
</div>

Слои кешируются: изменили только код — зависимости пересобираться не будут.

---

## Dockerfile: анатомия одной сборки

<div class="mermaid">
flowchart TD
  F["FROM python:3.11-slim"] --> W["WORKDIR /app"]
  W --> C1["COPY pyproject.toml..."]
  C1 --> R1["RUN poetry install"]
  R1 --> C2["COPY . ."]
  C2 --> CMD["CMD uvicorn"]
  style F fill:#1B50A0,color:#fff
  style R1 fill:#123A75,color:#fff
</div>

Каждая инструкция — слой в кеше. Ломали кеш «до» — пересобирается всё «после».

---

## Слои и время сборки: цифры

| Действие | Пересборка |
|---|:-:|
| поменяли один .py | секунды (кеш зависимостей жив) |
| поменяли pyproject.toml | минуты (poetry install заново) |
| поменяли Dockerfile до COPY | всё заново |

Отсюда правило: <strong>зависимости — раньше, код — позже</strong>.



---

## Кеш слоёв: порядок инструкций = скорость сборки

```dockerfile
# правильно: часто меняющееся — вниз
COPY pyproject.toml poetry.lock /app/
RUN poetry install --no-root
COPY . /app
```

```dockerfile
# анти-паттерн: COPY . первым
COPY . /app
RUN poetry install     # кеш ломается от любого файла
```

---

## Теги: latest — не версия

<div class="example">
  <div class="title">Правило</div>
  Образы тегируем <code>mlsvc-api:1.2.3</code> и git-sha, а не «latest». Откат в М10 — это указание предыдущего тега.

---

## .dockerignore: маленький, но важный файл

```
.git
.venv
__pycache__
.env          # ← секреты не едут в образ!
models/*.joblib.bak
tests/
```

`COPY . .` копирует всё, что не в .dockerignore — включая `.env`. Это классическая утечка секрета.

</div>

---

<!-- _class: lead -->

# Часть 2
## Multi-stage builds

---

## Проблема: сборочные зависимости не нужны в проде

| Этап | Что нужно |
|---|---|
| сборка (build) | poetry, gcc, dev-зависимости |
| рантайм (runtime) | только код + prod-зависимости + модель |

Образ с компилятором и poetry — лишние сотни МБ и лишняя поверхность атаки.

---

## Multi-stage: наглядно

![Multi-stage](tikz/multi-stage.svg)

Final-образ содержит только результат runtime-стадии.

---

## Dockerfile.fastapi

```dockerfile
FROM python:3.11-slim AS build
WORKDIR /app
COPY pyproject.toml poetry.lock ./
RUN pip install poetry && poetry install --no-root

FROM python:3.11-slim AS runtime
WORKDIR /app
COPY --from=build /app/.venv /app/.venv
COPY app/ app/
COPY models/ models/
ENV PATH="/app/.venv/bin:$PATH"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0"]
```

---

## Dockerfile.celery

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY --from=api:build /app/.venv /app/.venv
COPY app/ app/
COPY workers/ workers/
COPY models/ models/
ENV PATH="/app/.venv/bin:$PATH"
CMD ["celery", "-A", "workers.celery_app", "worker", "-c", "4"]
```

База — `python:3.11-slim`, венды переиспользованы из стадии build API-образа.

---

## ENTRYPOINT vs CMD: entrypoint.sh

```bash
#!/bin/bash
# entrypoint.sh
alembic upgrade head
exec "$@"
```

- миграции выполняются <strong>до</strong> старта процесса
- `exec "$@"` — замещает шелл процессом CMD (корректные сигналы)
- Celery-воркеру тоже нужны актуальные миграции (он пишет в БД)


---

## Размер образа: до и после

| Вариант | Размер |
|---|:-:|
| без multi-stage (со сборочными) | ~1.4 ГБ |
| multi-stage runtime | ~450 МБ |
| + модель в образе | +12 МБ (sklearn) |

Модель легкая — едем в образе

---

## Куда едет модель в контейнере

```
models/sentiment/v1/
  ├── pipeline.joblib     # в образе
  └── metadata.json       # в образе
```

- версия модели заморожена в версии образа — откат = откат образа
- обновление модели = пересборка + новый тег (CI делает сам)
; тяжёлые модели качаем из хранилища при старте (М10).

---

## Модель в образе: pro et contra

<div class="cols">
<div>

**В образе (наш случай)**
- нет внешней зависимости при старте
- версия модели = версия образа (просто откат)

---

## Сборка с тегом версии: путь образа

```bash
docker build -t mlsvc-api:1.2.3 -t mlsvc-api:latest .
docker tag mlsvc-api:1.2.3 registry/mlsvc-api:1.2.3
docker push registry/mlsvc-api:1.2.3
```

- версия = версия приложения + sha
- push в реестр — последний шаг CI (М10 возьмёт его для деплоя)


</div>
<div>

**Из хранилища при старте**
- модель меняется без пересборки образа
- но: нужен доступ к Object Storage и ретраи загрузки

</div>
</div>

---

<!-- _class: lead -->

# Часть 3
## docker-compose полного сервиса

---

## Пять сервисов одной командой

![Compose](tikz/compose-services.svg)

`docker compose up` поднимает всё: API, воркеры, очередь, БД, Flower.

---

## docker-compose.yml

```yaml
services:
  api:
    build: {context: ., target: runtime}
    ports: ["8000:8000"]
    env_file: .env
    depends_on: [postgres, redis]
    command: ./entrypoint.sh     # alembic upgrade head && uvicorn
  worker:
    build: {context: ., dockerfile: Dockerfile.celery}
    depends_on: [postgres, redis]
    deploy: {replicas: 2}
  flower:
    image: mher/flower
    ports: ["5555:5555"]
  postgres:
    image: postgres:16
    volumes: [pgdata:/var/lib/postgresql/data]
  redis:
    image: redis:7
volumes: {pgdata: {}}
```

---

## Сети и volumes

<div class="cols">
<div>

**Сеть**
- compose создаёт свою сеть
- сервисы видят друг друга по имени: `postgres:5432`
- наружу публикуем только 8000 и 5555

---

## Isolation: сеть и порты по умолчанию

<div class="example">
  <div class="title">Привычка курса</div>
  Внутренние сервисы (postgres, redis) <strong>не публикуют порты наружу</strong> без нужды. Доступ — только из сети compose. Иначе «тестовый Redis на 6379» открыл соседям по ноуту.
</div>


</div>
<div>

**Volumes**
- `pgdata` — данные БД переживают пересоздание
- `models/` — монтируем в api и worker
- отчёты — общий volume между worker и api

</div>
</div>

---

## env\_file: один источник конфигурации

```yaml
services:
  api:
    env_file: .env      # DB_URL, REDIS_URL, JWT_SECRET, YK_*
```

Тот же `.env`, что с М1: один набор переменных для локальной разработки и контейнеров.

---

## Локальный vs прод compose: два файла

| | compose.local | compose.yml (прод) |
|---|:-:|:-:|
| цель | разработка | деплой |
| порты наружу | все | только 80/443 (М10) |
| volume кода | монтируем | baked in image |
| рестарт | вручную | `restart: unless-stopped` |

Два файла = честная разница сред. Один «универсальный» файл — источник «у меня работало».


---

## depends\_on и порядок старта

```yaml
depends_on:
  postgres:
    condition: service_healthy
  redis:
    condition: service_started
```

`service_healthy` — ждём healthcheck Postgres. У API в entrypoint — свои ретраи на соединение (БД может стартовать медленнее).

---

## Healthchecks: /health как основа

```yaml
healthcheck:
  test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
  interval: 15s
  retries: 5
```

- compose, мониторинг и деплой читают один и тот же `/health` (М1)
- нездоровый контейнер = сигнал для рестарта/алерта
- если `/health` всегда ok — он бесполезен: проверить DB и Redis реально

---

## Логи контейнеров: что смотреть

```bash
docker compose logs -f api          # все логи api
docker compose logs -f worker 2>&1 | grep -i error
docker compose logs api --since 5m
```

JSON-логи (М1) уже удобны для grep и выгрузки — контейнер их лишь упаковывает.



---

<!-- _class: lead -->

# Часть 4
## Тестирование

---

## Пирамида тестов

![Пирамида](tikz/test-pyramid.svg)

Много быстрых юнит-тестов, средний слой интеграционных, несколько end-to-end.

---

## Что тест и что не тест

| Проверяем тестом | Проверяем руками/обзором |
|:-:|:-:|
| бизнес-логику (лимиты, балансы) | визуальный дизайн Streamlit |
| контракты API (коды, схемы) | «удобность» UX |
| интеграции через интерфейсы | формулировки текстов |

Тест — это исполняемая часть спеки: acceptance criteria превращаются в тесты напрямую.

---

## Метка slow и разметка тестов

```python
@pytest.mark.slow
def test_full_e2e_flow(...): ...

pytest -m "not slow"     # быстрый прогон
pytest -m slow           # перед мержом
```

E2E-тест полного сценария — 1 шт., он же — «дымовой» прогон деплоя (М10).



---

## Инструментарий

```bash
poetry add --group dev pytest pytest-asyncio \
  httpx factory-boy pytest-cov
```

| Инструмент | Роль |
|---|---|
| pytest | раннер и фикстуры |
| pytest-asyncio | async-тесты |
| httpx.AsyncClient | вызовы API без сети |
| factory-boy | генерация данных |
| pytest-cov | покрытие |

---

## Фикстура test\_db

```python
@pytest.fixture
async def test_db():
    engine = create_async_engine(TEST_DB_URL)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()
```

Чистая база на каждый тест — воспроизводимость вместо «порядок запуска имеет значение».

---

## Фикстура async\_client

```python
@pytest.fixture
async def client(test_db):
    app.dependency_overrides[get_db] = override_db(test_db)
    async with AsyncClient(app=app, base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()
```

`dependency_overrides` — подменяем get\_db: FastAPI сам отдаёт тестовую сессию.

---

## Патчинг зависимостей: что мокаем, а что нет

| Мокаем | Не мокаем |
|:-:|:-:|
| платёжный шлюз | SQLAlchemy-движок (реальный test-Postgres) |
| часы (frozen\_time) | валидацию Pydantic |
| сеть наружу | Celery в eager-режиме |

Правило: мокаем <strong>внешние границы</strong>, своё поведение — гоняем по-настоящему.


---

## Фикстура mock\_yookassa

```python
class FakeGateway:
    async def create_payment(self, amount, metadata):
        return SimpleNamespace(
            id=f"pay_{uuid4().hex[:8]}",
            confirmation=SimpleNamespace(
                confirmation_url="https://sandbox/pay"))

@pytest.fixture
def gateway():
    return FakeGateway()
```

Шлюз подменяется интерфейсом (М6) — тесты биллинга без сети и sandbox'а.

---

## Тест подписи вебхука: два случая

```python
def make_signature(body: bytes) -> str:
    return hmac.new(SECRET.encode(), body,
                    hashlib.sha256).hexdigest()

async def test_webhook_bad_signature(client):
    r = await client.post("/billing/webhook",
        json=hook, headers={"X-Signature": "deadbeef"})
    assert r.status_code == 403
    assert await balance(client) == 0     # ничего не начислено
```

Позитив и негатив на подписи — минимальная пара для «денежного» эндпоинта.


---

## Factory Boy: данные без боли

```python
class UserFactory(factory.Factory):
    class Meta:
        model = dict
    email = factory.Sequence(lambda n: f"user{n}@x.io")
    role = "free"

class MLRequestFactory(factory.Factory):
    class Meta:
        model = dict
    status = "done"
    credits_charged = factory.Faker("random_int", min=1, max=100)
```

---

## Покрытие: цель > 70%

```bash
pytest --cov=app --cov=workers --cov-report=term
```

| Модуль | Целевое покрытие |
|---|:-:|
| app/auth | ≥ 85% |
| app/billing | ≥ 85% |
| workers | ≥ 70% |
| dashboard (Streamlit) | не считаем |

<div class="alert">Покрытие — индикатор, не цель: 100% на CRUD и 10% на биллинге не спасёт. Критичные деньги — критичные тесты.</div>

---

<!-- _class: lead -->

# Часть 5
## Что тестируем: по модулям

---

## Тесты auth (tests/test\_auth.py)

```python
async def test_register_login_protected(client):
    r = await client.post("/auth/register", json=USER)
    assert r.status_code == 201
    r = await client.post("/auth/token", data=FORM)
    token = r.json()["access_token"]
    r = await client.get("/users/me",
        headers={"Authorization": f"Bearer {token}"})
    assert r.json()["email"] == USER["email"]
```

Сценарий «регистрация → логин → защищённый эндпоинт» — в одном тесте.

---

## Тесты billing (tests/test\_billing.py)

```python
async def test_webhook_idempotent(client, gateway):
    payment = await create_and_pay(client, gateway)
    hook = build_webhook(payment)          # с подписью
    r1 = await client.post("/billing/webhook",
                           json=hook, headers=SIGNED)
    r2 = await client.post("/billing/webhook",
                           json=hook, headers=SIGNED)
    assert await balance(client) == 100    # один раз!
```

Дубликат вебхука — тест, который спасает деньги.

---

## Структура tests/

```
tests/
  conftest.py        # фикстуры: test_db, client, gateway
  test_auth.py
  test_billing.py
  test_ml.py
  test_transactions.py
  factories.py
```

- conftest один на пакет — фикстуры не дублируются
- имя файла = модуль, который тестируем
- «медленные» тесты помечаем `@pytest.mark.slow` и гоняем отдельно


---

## Тесты ML-очереди (tests/test\_ml.py)

| Тест | Проверяет |
|---|---|
| submit → task\_id | happy path |
| 4-й submit → 429 | лимит |
| failure → refund | возврат кредитов |
| дубль submit → тот же task\_id | идемпотентность |
| status чужой задачи → 403 | приватность |

---

## Тест транзакций: гонка из М3 остаётся

```python
async def test_charge_race(test_db):
    await asyncio.gather(
        charge(session, uid, 10),
        charge(session, uid, 10))
    assert await balance(session, uid) == 5
```

Контейнеризация не отменяет — а наоборот, делает эти тесты обязательными для CI.

---

## Тесты: скорость и стабильность

<div class="cols">
<div>

**Скорость**
- юнит без БД — миллисекунды
- интеграционные с test\_db — сотни
- e2e через API — секунды (мало!)

</div>
<div>

**Стабильность**
- фикстуры пересоздают базу
- никаких sleep в тестах (polling с таймаутом)
- seed фиксирован (М2: seed в конфиге)

</div>
</div>

CI-время пайплайна цели: &lt; 3 минут — иначе разработчики начнут мержить «на глаз».

---

## Кеш Poetry в CI

```yaml
- uses: actions/cache@v4
  with:
    path: ~/.cache/pypoetry
    key: poetry-${{ hashFiles('poetry.lock') }}
```

Без кеша каждый прогон качает зависимости заново: +1–2 минуты к каждому PR.



---

<!-- _class: lead -->

# Часть 6
## CI: GitHub Actions

---

## Пайплайн: lint → test → build

![CI pipeline](tikz/ci-pipeline.svg)

Каждый PR проходит три стадии; красная — мерж запрещён.

---

## Защитные ветки (branch protection)

- PR обязателен, прямые push в main запрещены
- required checks: ruff, test, build
- обзор кода — даже самому себе (спека-первая дисциплина)

Пайплайн без защиты = пайплайн «для галочки».


---

## .github/workflows/test.yml

```yaml
on: [push, pull_request]
jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: pip install ruff
      - run: ruff check . && ruff format --check .
  test:
    services:
      postgres: {image: postgres:16, ...}
      redis: {image: redis:7}
    steps:
      - uses: actions/checkout@v4
      - run: pip install poetry && poetry install
      - run: poetry run pytest --cov=app --cov-fail-under=70
  build:
    needs: [lint, test]
    steps:
      - run: docker build -t mlsvc-api:${{ github.sha }} .
```

---

## Линтер: ruff

```bash
ruff check .          # ошибки и стилистические нарушения
ruff format --check . # формат
```

- правила в `pyproject.toml` — единый стиль для агента и вас

---

## import-linter в CI: границы модулей автоматически

```toml
[tool.importlinter]
contracts = [
  {name: "auth не знает о billing",
   type: "forbidden", source: "app.auth",
   forbidden: ["app.billing"]},
  {name: "UI только через HTTP",
   type: "forbidden", source: "dashboard",
   forbidden: ["sqlalchemy"]},
]
```

Правила М1 из спеки превращаются в машинную проверку — ревью границ больше не «на честном слове».

- линтер ловит «мёртвые» импорты — часть проверки границ модулей

---

## Стиль и границы: два линтера

| Инструмент | Что проверяет |
|---|:-:|
| ruff | стиль, ошибки, импорты |
| import-linter | границы модулей из спеки |

Оба в CI = «код выглядит одинаково и границы не растут» без участия людей.


---

## Как CI связан со спекой (мост курса)

<div class="mermaid">
flowchart LR
  S["спека: acceptance criteria"] --> T["тесты из критериев"]
  T --> CI["CI: ruff + pytest + build"]
  CI --> R["ревью: код vs спека"]
  R -->|"расхождение"| F["фикс или правка спеки"]
  style S fill:#1B50A0,color:#fff
  style CI fill:#123A75,color:#fff
</div>

Пайплайн — исполняемая часть спеки, а не «лишняя работа».


---

<!-- _class: lead -->

# Часть 7
## Агент + ревью

---

## Промпт агенту на М8

```text
Реализуй по specs/m8-containers-tests.md:
- Dockerfile.fastapi (multi-stage), Dockerfile.celery,
  docker-compose.yml с 5 сервисами и healthchecks
- tests/: auth, billing (вебхук-идемпотентность),
  ml (лимит 429), фикстуры test_db/async_client/
  mock_gateway, factories
- .github/workflows/test.yml: lint→test→build
Покрытие ≥ 70%, тесты независимы от порядка запуска.
```

---

## Чек-лист ревью контейнеров и тестов

1. Multi-stage: финальная стадия без poetry/gcc
2. COPY кода после COPY pyproject — кеш слоёв работает
3. depends\_on с healthcheck, entrypoint с миграциями
4. Тесты изолированы: test\_db пересоздаётся, gateway фейковый
5. Нет сетевых вызовов в юнит-тестах
6. CI: ruff + pytest + build; покрытие в fail-under

---

## Что дать агенту в спеке М8 (измеримость)

- перечисленные тест-кейсы (как минимум 10 названий)
- порог покрытия по модулям
- размер образа: < 700 МБ
- время CI: < 3 минут

Всё проверяется командой — спека исполняема.

7. Секреты не попадают в образ (`COPY .` — опасно, `.dockerignore`)

---

## Секреты в CI: что разрешено

- тестовые секреты — прямо в workflow (не настоящие!)
- прод-секреты — GitHub Secrets → env в деплой (М10)
- проверка: `git log` без секретов, образы без `.env`

<div class="example"><div class="title">Тест на утечку</div>grep секретной строки по всем файлам образа — <code>docker run --rm img sh -c 'grep -r "jwt_secret" .'</code> должен вернуть пусто.</div>

---

## Секреты в CI: что разрешено

- тестовые секреты — прямо в workflow (не настоящие!)
- прод-секреты — GitHub Secrets → env в деплой (М10)
- проверка: `git log` без секретов, образы без `.env`

<div class="example"><div class="title">Тест на утечку</div>grep секретной строки по всем файлам образа — <code>docker run --rm img sh -c 'grep -r "jwt_secret" .'</code> должен вернуть пусто.</div>

---

<!-- _class: lead -->

# Часть 8
## Практика 8

---

## Практика 8: что делаем

<div class="block">
  <div class="title">Задание недели</div>
  <div class="body">
  1) `Dockerfile.fastapi` + `Dockerfile.celery` (multi-stage) ·
  2) `docker-compose.yml`: api, worker ×2, flower, postgres, redis ·
  3) тесты: test\_auth, test\_billing, test\_ml + conftest ·
  4) покрытие ≥ 70% (`pytest-cov`) ·

---

## docker-compose для тестов: тот же стек

```yaml
services:
  postgres_test:
    image: postgres:16
    environment: {POSTGRES_DB: mlsvc_test}
  redis_test: {image: redis:7}
```

- CI поднимает тот же Postgres и Redis, что и локально
- test\_db URL указывает на `postgres_test`
- одинаковый стек локально = CI = прод (контейнеры и обещают это)

  5) GitHub Actions: lint → test → build.

---

## Сборка образа в CI: сохранение артефакта

```yaml
- run: docker build -t mlsvc-api:${{ github.sha }} .
- run: docker save mlsvc-api:${{ github.sha }} -o img.tar
- uses: actions/upload-artifact@v4
  with: {name: image, path: img.tar}
```

Собранный образ из CI — тот же, что уедет на сервер в М10 (один sha — одна сборка).

  </div>
</div>

---

## Критерии приёмки практики 8

| # | Критерий | Проверка |
|:-:|---|---|
| 1 | `docker compose up` поднимает 5 сервисов | ручной прогон |

---

## Что значит «полный сценарий в контейнерах»

1. compose up из чистого состояния (без локальных остатков)
2. миграции применились автоматически (entrypoint)
3. login → submit → вебхук sandbox → результат в истории
4. Flower показывает задачу
5. повторный `up` — данные на месте (volume)

Пять пунктов = пять строчек acceptance criteria спеки М8.

| 2 | полный сценарий работает в контейнерах | Swagger в 8000 |

---

## Демонстрация практики 8

1. `docker compose up --build` — всё поднимается
2. логи: миграции в entrypoint, воркеры подключились
3. pytest в CI — зелёный, покрытие в таблице
4. намеренно ломаем тест → CI красный → фикс → зелёный
5. образ: `docker images` — размер в норме

Сценарий «регистрация → пополнение → ML → результат» уже в контейнерах.

| 3 | размер образа api < 700 МБ | docker images |
| 4 | pytest зелёный, покрытие ≥ 70% | CI-лог |

---

## Общий volume: файлы между сервисами

```yaml
volumes: [reports:/app/reports]
services:
  worker: {volumes: [reports:/app/reports]}
  api:    {volumes: [reports:/app/reports]}
```

- воркер пишет `results/{id}.csv` (М5)
- API отдаёт на скачивание (М7)
- в проде заменится объектным хранилищем (М10) — интерфейс тот же

---

## Тесты для Celery: eager-режим

```python
# conftest.py
celery_app.conf.task_always_eager = True
celery_app.conf.broker_url = "memory://"
```

- задачи выполняются синхронно в тестах — без Redis
- retry и лимиты проверяются без реальной очереди
- отдельные интеграционные тесты с Redis — 2–3, не больше

| 5 | вебхук-дубликат не дублирует начисление | тест |

---

## Docker в один гипотетический «без»

<div class="example">
  <div class="title">Представьте сдачу без контейнеров</div>
  «На моей машине работает» → проверяющий ставит Python 3.9, Postgres 13, Redis 5 → полчаса настройки → «почему миграции не применены?». Контейнер — это защита проекта, которая <strong>стартует одной командой</strong>.
</div>

| 6 | CI красный при падении теста | намеренный коммит |

---

## Зачем «намеренный красный коммит»

<div class="block">
  <div class="title">Проверка пайплайна</div>
  <div class="body">Самый честный тест CI: сломать один тест и убедиться, что мерж заблокирован. Пайплайн, который «всегда зелёный», может быть просто отключён — проверяем, что он живой.</div>
</div>

---

## Типичные ошибки недели

1. `COPY . .` без `.dockerignore` → секреты и .venv в образе
2. Миграции забыты в entrypoint → «relation does not exist»
3. Тесты зависят от порядка → в CI красные, локально зелёные
4. Вебхук-тест без подписи → 403 и «почему не работает?»
5. Flower и Redis в прод-композе с публичными портами

---

## Итоги лекции

<div class="block">
  <div class="title">Что вы теперь умеете</div>
  <div class="body">
  - собирать компактные образы multi-stage
  - описывать весь сервис одним compose-файлом
  - писать изолированные async-тесты с фикстурами и фабриками
  - настраивать CI, который не пропустит красный PR
  </div>
</div>

---

## Анонс лекции 9

<div class="block">
  <div class="title">М9: Observability и безопасность</div>
  <div class="body">Три кита: логи, метрики, трейсы · structlog JSON в проде · Prometheus-метрики (Counter/Histogram/Gauge) · Grafana-дашборд с бизнес-метриками · алерты в Telegram · rate limiting по тарифам · CORS.</div>
</div>

**К следующей паре:** зелёный CI и контейнеры, поднимаемые одной командой.

---

<!-- _class: quiz -->

## Финальный квиз

<div class="quiz">1. Сборка без multi-stage: назовите три конкретных риска для прод-образа вашего сервиса.<br><br>2. Тест вебхука зелёный локально, красный в CI. Перечислите три возможные причины и как их исключить конструкцией фикстур.<br><br>3. Агент добавил `COPY . .` в конец Dockerfile. Что вы должны проверить перед ревью-approve?</div>

---

<!-- _class: lead -->

# Спасибо
## Вопросы?

*«Контейнер — это обещание, что локально и в проде будет одинаково. Тесты — обещание, что и завтра будет так же.»*

**К следующей паре:** зелёный CI.

<script src="https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.min.js"></script>
<script>mermaid.initialize({startOnLoad: true, theme: "default"});</script>
