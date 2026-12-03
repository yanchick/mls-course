---
title: Глава 16. Docker контейнеризация всего стека
---


# Глава 16. Docker: контейнеризация всего стека

> *«У меня работает» — самая дорогая фраза в разработке. Она означает: работает на одной машине, в одном окружении, в один момент времени — и больше нигде.»*
>
> К пятнадцатой главе SentimentApp состоит из пяти процессов: FastAPI, Celery-воркер, PostgreSQL, Redis и Streamlit. Пока они запускаются вручную в четырёх терминалах, сервис существует только на твоём ноутбуке. В этой главе мы упакуем каждый процесс в контейнер и научимся поднимать весь стек одной командой — так, чтобы «как у меня» стало воспроизводимым определением, а не оправданием.

**В этой главе:**

- поймёшь, чем контейнер отличается от виртуальной машины и почему это важно для ML-сервиса;
- освоишь образ, контейнер, слой и базовые команды Docker;
- напишешь Dockerfile с правильным порядком слоёв и `.dockerignore`;
- соберёшь multi-stage образ, в котором нет ни dev-зависимостей, ни датасетов, ни компилятора;
- сделаешь отдельные образы для API и для воркера;
- опишешь весь стек в `docker-compose.yml` с сетями, volume, healthcheck и `env_file`;
- научишься отличать локальный compose от продакшен-версии — и не путать их.

## 16.1. Зачем контейнеры

Программа зависит не только от кода. Ей нужны интерпретатор нужной версии, библиотеки нужных версий, системные пакеты (`libpq`, `gcc`, `libgomp` для scikit-learn), переменные окружения, файлы модели и права на них. Всё это вместе называется **окружением** (environment), и именно оно ломается чаще всего.

Классический сценарий: на ноутбуке Python 3.11 и `scikit-learn==1.4`, на сервере — Python 3.9 и `scikit-learn==1.1`; модель, сохранённая через `joblib`, при загрузке падает с `InconsistentVersionWarning` и тихо выдаёт другие вероятности. Или: локально `psycopg2` собрался, потому что был `gcc`, а в минимальном образе его нет. Или: `.env` был, а в контейнере нет.

Контейнер решает это тем, что **везёт окружение с собой**. Образ — это файловая система приложения плюс метаданные о том, как его запускать. Контейнер — запущенный экземпляр образа. Один и тот же образ на ноутбуке, в CI и на VPS ведёт себя одинаково, потому что внутри него один и тот же Python, одни и те же библиотеки и один и тот же код.

Важно сразу развести два понятия, которые постоянно путают: контейнер — **не** виртуальная машина. Это процесс (или группа процессов) на хосте, изолированный ядрами Linux: namespaces (что видит процесс: своя файловая система, свой сетевой стек, свои PID) и cgroups (сколько ресурсов ему можно). Ядро общее с хостом, поэтому запуск занимает миллисекунды, а не минуты.

| Критерий | Виртуальная машина | Контейнер |
|---|---|---|
| Что изолируется | Полная ОС со своим ядром | Процесс; ядро общее с хостом |
| Размер | Гигабайты | Десятки–сотни мегабайт |
| Старт | Десятки секунд | Доли секунды |
| Плотность на хосте | Единицы | Десятки |
| Изоляция | Сильнее (своё ядро) | Слабее, но достаточно для сервисов |
| Когда выбирать | Разные ОС, жёсткая изоляция, legacy | Веб-сервисы, воркеры, CI |

**Таблица 16.1.** VM против контейнера. Для SentimentApp ответ однозначный: контейнеры. Нам не нужны разные ядра — нужны одинаковые Python-окружения для пяти процессов, которые должны запускаться на одной машине и в CI.

Для ML-сервиса у контейнеров есть отдельный бонус: **модель становится частью артефакта**. Каталог `models/sentiment/v1/` (глава 10) копируется в образ, и версия кода и версия модели едут вместе. Это не значит, что модель нельзя обновлять без пересборки — можно, через volume (раздел 16.6), — но по умолчанию у тебя есть воспроизводимая пара «код + модель», которую можно откатить одним тегом.

```mermaid
flowchart LR
    subgraph VM["Виртуальная машина"]
        direction TB
        A1["App"] --> A2["Библиотеки"] --> A3["Гостевая ОС"] --> A4["Гипервизор"]
    end
    subgraph CT["Контейнеры"]
        direction TB
        B1["FastAPI + libs"] --> B3["Общее ядро Linux"]
        B2["Celery + libs"] --> B3
    end
    HW["Железо / хост"] --- A4
    HW --- B3
    style B3 fill:#d7eed7,stroke:#2e7d32
    style A3 fill:#fdebc8,stroke:#b8860b
```

**Рис. 16.1.** Где проходит граница изоляции. На рисунке 16.1 видно, что виртуальная машина дублирует целую ОС, а контейнеры делят одно ядро и потому легче на порядок. Для нас это значит: пять контейнеров SentimentApp спокойно живут на VPS с 4 ГБ памяти, тогда как пять виртуальных машин туда не поместятся.

## 16.2. Docker с нуля

Три сущности, которые надо держать в голове:

- **Образ** (image) — неизменяемый шаблон: слои файловой системы плюс конфигурация запуска (`CMD`, `ENV`, `EXPOSE`). Образы состоят из слоёв; каждый слой — результат одной инструкции Dockerfile.
- **Контейнер** (container) — запущенный образ плюс тонкий записываемый слой сверху. Изменения в контейнере не попадают в образ; удалил контейнер — изменения исчезли.
- **Реестр** (registry) — хранилище образов с тегами: Docker Hub, GitHub Container Registry, Yandex Container Registry. `push`/`pull` — это про реестр.

Слои — не деталь реализации, а причина, по которой сборка бывает быстрой или медленной. Docker кэширует каждый слой и переиспользует его, пока не изменилась инструкция и всё, что было до неё. Поэтому порядок инструкций в Dockerfile — архитектурное решение (раздел 16.3).

Первые команды, которые нужны каждый день:

```bash
# hello world без Dockerfile
docker run --rm hello-world

# собрать образ из Dockerfile в текущей папке с тегом sentiment-api:dev
docker build -f Dockerfile.fastapi -t sentiment-api:dev .

# запустить контейнер, пробросив порт 8000
docker run --rm -p 8000:8000 --env-file .env sentiment-api:dev

# что запущено
docker ps

# логи конкретного контейнера
docker logs -f sentiment-api

# зайти внутрь запущенного контейнера
docker exec -it sentiment-api bash

# размеры образов и слоёв
docker images
docker history sentiment-api:dev
```

**Листинг 16.1.** Базовые команды. `--rm` удаляет контейнер после остановки — иначе `docker ps -a` через неделю покажет сотню мёртвых контейнеров. `-p 8000:8000` — это `хост:контейнер`; внутри приложение обязано слушать `0.0.0.0`, а не `127.0.0.1`, иначе порт будет проброшен, но снаружи контейнера никто не достучится. `docker exec` — главный инструмент отладки: зашёл внутрь, проверил, есть ли файл модели, какие переменные окружения, работает ли DNS до `postgres`.

Есть ещё одна команда, которая экономит часы: `docker compose config`. Она печатает итоговый compose после подстановки переменных и позволяет увидеть, что `DATABASE_URL` действительно тот, о котором ты думаешь, а не дефолт из `.env`, забытый полгода назад.

> [!warning] Типичные ошибки
> **1. Данные внутри контейнера.** Симптом: перезапустил `docker compose up` — пользователи и платежи исчезли. Причина: PostgreSQL хранит данные в своём записываемом слое, а контейнер пересоздаётся. Лекарство: volume для данных (раздел 16.6), а для локальной разработки — ещё и понимание, что `docker compose down -v` удаляет базу.
> **2. `latest` как единственный тег.** Симптом: «вчера работало, сегодня нет», потому что образ пересобрали и перезалили. Лекарство: тег по git-commit или версии (`sentiment-api:1.4.2`, `sentiment-api:sha-abc1234`), `latest` — только как указатель.

## 16.3. Dockerfile

Dockerfile — рецепт образа. Инструкции, которые нужно знать:

| Инструкция | Что делает | Типичная ошибка |
|---|---|---|
| `FROM` | базовый образ | `python:3.11` вместо `python:3.11-slim` — лишние сотни МБ |
| `WORKDIR` | рабочая папка внутри | забыть — и `COPY` кладёт файлы в `/` |
| `COPY` | копирует файлы из контекста | `COPY . .` до установки зависимостей |
| `RUN` | выполняет команду при сборке | ставить dev-зависимости в прод-образ |
| `ENV` | переменные окружения образа | класть туда секреты |
| `EXPOSE` | документирует порт | думать, что это публикует порт |
| `CMD` | команда запуска | `CMD uvicorn ...` в shell-форме без `exec` |
| `ENTRYPOINT` | «исполняемый файл» контейнера | смешивать с `CMD` без понимания |

**Таблица 16.2.** Инструкции Dockerfile. `EXPOSE` — документация, а не проброс: порт публикуется только `-p` или `ports:` в compose. `CMD` в shell-форме (`CMD uvicorn app.main:app`) запускается через `/bin/sh -c`, и SIGTERM не доходит до uvicorn — контейнер убивается по таймауту. Поэтому — exec-форма: `CMD ["uvicorn", "app.main:app", ...]`.

Главное правило Dockerfile — **от дорогого и редкого к дешёвому и частому**. Зависимости меняются редко, код — постоянно. Значит, сначала копируем файлы зависимостей и ставим их, потом копируем код. Тогда правка одной строки в `app/main.py` не переустанавливает `scikit-learn` на три минуты.

```text
# .dockerignore
.git
.gitignore
.venv
__pycache__
*.pyc
.pytest_cache
.mypy_cache
.ruff_cache
htmlcov
.coverage
.env
.env.*
!.env.example
tests
docs
notebooks
data
*.ipynb
models/**/*.pkl
!models/sentiment/v1/model.joblib
!models/sentiment/v1/metadata.json
```

**Листинг 16.2.** `.dockerignore`. Контекст сборки отправляется демону целиком, и без этого файла в него попадут `.git` (сотни мегабайт истории), `.venv` (гигабайты), датасеты и ноутбуки. Обрати внимание на исключения: модель `v1` нужна в образе, а остальные `.pkl` — нет. `.env` исключён всегда: секреты приходят в контейнер во время запуска, а не при сборке.

Отдельно про `tests`: в прод-образ тесты не нужны, их гоняет CI в отдельном образе (глава 19). Это не экономия места ради экономии — это принцип минимального образа: чем меньше внутри, тем меньше поверхность атаки (глава 18) и тем быстрее `pull` на сервере.

## 16.4. Multi-stage сборки

Наивный образ Python-сервиса с ML выглядит так: базовый `python:3.11` (1 ГБ), `build-essential` для сборки `numpy`/`psycopg` (ещё 300 МБ), dev-зависимости (pytest, ruff, mypy — ещё 200 МБ), кэши pip, тесты, ноутбуки. Итог — 1.5–2 ГБ, из которых в рантайме нужна половина.

**Multi-stage** (многоэтапная сборка) решает это так: в первом stage (`builder`) мы собираем всё, что нужно для установки, во втором (`runtime`) — копируем только результат. Компилятор, заголовки и кэш pip остаются в builder и в финальный образ не попадают.

```dockerfile
# Dockerfile.fastapi
# ---------- stage 1: builder ----------
FROM python:3.11-slim AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    POETRY_VIRTUALENVS_IN_PROJECT=true \
    POETRY_NO_INTERACTION=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential libpq-dev curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
RUN pip install "poetry==1.8.3"
COPY pyproject.toml poetry.lock ./
RUN poetry install --only main --no-root

# ---------- stage 2: runtime ----------
FROM python:3.11-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH"

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 curl \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 appuser

WORKDIR /app
COPY --from=builder /app/.venv /app/.venv
COPY app ./app
COPY ml ./ml
COPY workers ./workers
COPY models/sentiment/v1 ./models/sentiment/v1
COPY alembic.ini ./
COPY migrations ./migrations

USER appuser
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=20s --retries=3 \
    CMD curl -fsS http://localhost:8000/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
```

**Листинг 16.3.** `Dockerfile.fastapi`, multi-stage. Разберём решения. `poetry install --only main --no-root` ставит только прод-зависимости: pytest и ruff остаются в builder. `POETRY_VIRTUALENVS_IN_PROJECT=true` создаёт `.venv` внутри `/app`, и во втором stage мы копируем его одной папкой — не нужно повторять установку. `libpq5` есть в runtime, а `libpq-dev` и `build-essential` — только в builder: первая нужна для подключения к PostgreSQL, вторые — для сборки. `PYTHONUNBUFFERED=1` обязателен для логов: без него Python буферизует stdout, и в `docker logs` ты увидишь записи с задержкой в минуты, а при падении контейнера — вообще ничего.

`USER appuser` — не украшение. Процесс под root внутри контейнера при побеге из него получает root на хосте (если не включён user namespace remapping). Для сервиса, который принимает файлы пользователей, это принципиально. `HEALTHCHECK` пригодится в compose: оркестратор будет знать, что контейнер не просто «запущен», а отвечает на `/health` из главы 3.

Про `--workers 2`: на VPS с 2 CPU это разумный старт. Но помни, что каждый воркер — отдельный процесс со своей копией модели; при 4 ГБ памяти и модели на 300 МБ два воркера — предел, дальше начнётся OOM. Это тот случай, когда «больше воркеров» не значит «быстрее».

> [!tip] Попробуй сам
> Собери образ дважды: первый раз как есть, второй — поменяв одну строку в `app/main.py`. Посмотри на вывод `docker build`: первый раз все слои собираются, второй — до `COPY app ./app` идут из кэша за секунды. Затем поменяй `pyproject.toml` (добавь пустую строку в конец) и собери снова: кэш умрёт на слое `poetry install`, и ты увидишь на практике, почему порядок `COPY` — главное решение в Dockerfile.

## 16.5. Dockerfiles SentimentApp

Воркеру нужен тот же код и те же зависимости, но другая команда запуска. Соблазн — унаследовать `Dockerfile.celery` от готового API-образа (`FROM sentiment-api:latest`), и это работает, но создаёт скрытую зависимость порядка сборки: на чистой машине `docker compose build worker` упадёт, если образа ещё нет. Для учебного проекта важнее предсказуемость, поэтому воркер собирается своим multi-stage файлом с тем же паттерном: builder с зависимостями, runtime с venv и кодом.

```dockerfile
# Dockerfile.celery
FROM python:3.11-slim AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    POETRY_VIRTUALENVS_IN_PROJECT=true \
    POETRY_NO_INTERACTION=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential libpq-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
RUN pip install "poetry==1.8.3"
COPY pyproject.toml poetry.lock ./
RUN poetry install --only main --no-root

FROM python:3.11-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH"

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 appuser

WORKDIR /app
COPY --from=builder /app/.venv /app/.venv
COPY app ./app
COPY ml ./ml
COPY workers ./workers
COPY models/sentiment/v1 ./models/sentiment/v1

USER appuser

CMD ["celery", "-A", "workers.celery_app.celery_app", "worker", \
     "--loglevel=INFO", "--concurrency=2", "-Q", "ml"]
```

**Листинг 16.4.** `Dockerfile.celery`, самостоятельная multi-stage сборка. Отличие от API — `CMD`, отсутствие `curl`/healthcheck (воркер не HTTP-сервис, его здоровье видно по метрикам из главы 17) и `libgomp1` — системная библиотека, нужная части сборок numpy/scikit-learn для параллельных вычислений. Паттерн builder/runtime тот же, поэтому кэш слоёв работает так же предсказуемо. `--concurrency=2` — два процесса на воркер: для sklearn-инференса это CPU-bound, и больше процессов, чем ядер, даст только переключения контекста. `-Q ml` — слушаем только очередь `ml` из главы 12: если позже появится очередь `emails`, воркер не будет хватать чужие задачи.

Сборка двух образов независима, но код и версии Python-зависимостей в них одинаковые — за этим следит lock-файл. В CI (глава 19) собираются оба, и тег `github.sha` у них совпадает: невозможно задеплоить API одной версии, а воркер другой.

Третий образ — дашборд — повторяет тот же паттерн: builder с `poetry install --only main`, runtime с venv, `COPY dashboard ./dashboard`, `CMD ["streamlit", "run", "dashboard/app.py", "--server.port=8501", "--server.address=0.0.0.0"]`. Отдельный `Dockerfile.dashboard` нужен, потому что у Streamlit свои зависимости (`streamlit`, `httpx`, `pandas`) и нет смысла тащить их в API-образ, который должен оставаться маленьким.

```mermaid
flowchart TB
    subgraph B["Stage builder"]
        B1["python:3.11-slim"] --> B2["apt: gcc, libpq-dev"]
        B2 --> B3["poetry install --only main"]
        B3 --> B4[".venv + lock"]
    end
    subgraph R["Stage runtime"]
        R1["python:3.11-slim"] --> R2["apt: libpq5, curl"]
        R2 --> R3["COPY .venv"]
        R3 --> R4["COPY app, ml, workers, model"]
        R4 --> R5["USER appuser"]
        R5 --> R6["CMD uvicorn"]
    end
    B4 -->|"только venv"| R3
    style B fill:#fdebc8,stroke:#b8860b
    style R fill:#d7eed7,stroke:#2e7d32
```

**Рис. 16.2.** Что переезжает из builder в runtime. На рисунке 16.2 видно, что компилятор, dev-зависимости и кэш pip остаются в первом stage: во второй попадает только виртуальное окружение и код. Разница в размере для типичного ML-сервиса — 1.6 ГБ против 600–700 МБ, а `pull` на сервере ускоряется втрое.

## 16.6. Docker Compose

Docker Compose описывает несколько контейнеров как один стек: кто с кем в сети, что куда монтируется, кто от кого зависит и когда считается здоровым. Для локальной разработки это замена «четырём терминалам», для продакшена — минимальный оркестратор, которого хватает до масштаба, описанного в главе 19.

```yaml
# docker-compose.yml — локальная разработка
name: sentiment

services:
  postgres:
    image: postgres:16
    environment:
      POSTGRES_USER: sentiment
      POSTGRES_PASSWORD: sentiment
      POSTGRES_DB: sentiment
    ports:
      - "5432:5432"
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U sentiment -d sentiment"]
      interval: 5s
      timeout: 3s
      retries: 10

  redis:
    image: redis:7
    command: ["redis-server", "--appendonly", "yes"]
    ports:
      - "6379:6379"
    volumes:
      - redisdata:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10

  api:
    build:
      context: .
      dockerfile: Dockerfile.fastapi
    env_file: .env
    environment:
      DATABASE_URL: postgresql+asyncpg://sentiment:sentiment@postgres:5432/sentiment
      REDIS_URL: redis://redis:6379/0
    ports:
      - "8000:8000"
    command: ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy
    volumes:
      - ./app:/app/app
      - ./models:/app/models

  worker:
    build:
      context: .
      dockerfile: Dockerfile.celery
    env_file: .env
    environment:
      DATABASE_URL: postgresql+psycopg://sentiment:sentiment@postgres:5432/sentiment
      CELERY_BACKEND_URL: postgresql+psycopg://sentiment:sentiment@postgres:5432/sentiment
      REDIS_URL: redis://redis:6379/0
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy
    volumes:
      - ./app:/app/app
      - ./workers:/app/workers
      - ./models:/app/models

  beat:
    build:
      context: .
      dockerfile: Dockerfile.fastapi
    command: ["celery", "-A", "workers.celery_app.celery_app", "beat", "--loglevel=INFO"]
    env_file: .env
    environment:
      DATABASE_URL: postgresql+psycopg://sentiment:sentiment@postgres:5432/sentiment
      CELERY_BACKEND_URL: postgresql+psycopg://sentiment:sentiment@postgres:5432/sentiment
      REDIS_URL: redis://redis:6379/0
    depends_on:
      redis:
        condition: service_healthy
    volumes:
      - ./workers:/app/workers

  flower:
    image: mher/flower:2.0
    command: ["celery", "--broker=redis://redis:6379/0", "flower", "--port=5555"]
    ports:
      - "5555:5555"
    depends_on:
      redis:
        condition: service_healthy

  dashboard:
    build:
      context: .
      dockerfile: Dockerfile.dashboard
    environment:
      API_URL: http://api:8000
    ports:
      - "8501:8501"
    depends_on:
      api:
        condition: service_started

volumes:
  pgdata:
  redisdata:
```

**Листинг 16.5.** `docker-compose.yml` для разработки. Ключевые места. **Имена хостов** — имена сервисов: внутри сети compose `postgres` и `redis` резолвятся в контейнеры, поэтому `localhost` в `DATABASE_URL` здесь был бы ошибкой (он указывает на сам контейнер `api`). **Два разных URL к одной базе**: API использует `asyncpg`, воркер — `psycopg`, как в главе 12. **`depends_on` с `condition: service_healthy`** ждёт healthcheck, а не просто старта контейнера: без этого API падает на первом подключении, потому что PostgreSQL ещё инициализируется. **Volume `./models:/app/models`** перекрывает модель из образа локальной папкой — удобно для экспериментов, но в проде так делать нельзя (раздел 16.6.1). **`./app:/app/app`** даёт hot reload: меняешь файл на хосте — видишь изменение в контейнере. **`beat`** — планировщик периодических задач Celery: он ставит в очередь отчёт о глубине очереди из главы 17; без него расписание не сработает, хотя воркер будет жив.

Порты `5432` и `6379` проброшены наружу только для отладки (psql, redis-cli). В продакшен-compose их не будет: база не должна быть доступна из интернета даже с паролем.

Проверка стека — не «открылся ли Swagger», а сквозной сценарий: `docker compose up -d`, `docker compose ps` (все `healthy`), регистрация, загрузка CSV, результат. Если что-то не так, порядок отладки такой: `docker compose logs api --tail=100`, потом `docker compose exec postgres psql -U sentiment -c "\dt"`, потом `docker compose exec redis redis-cli ping`.

### 16.6.1. Локальный compose и продакшен-compose

Один compose на все случаи — соблазн, который заканчивается тем, что в прод уезжает `--reload`, проброшенный наружу PostgreSQL и volume с исходниками. Поэтому файлов два, и они отличаются не «парой строк», а философией.

| Параметр | `docker-compose.yml` (dev) | `docker-compose.prod.yml` |
|---|---|---|
| Код | volume с хоста, hot reload | внутри образа, неизменяемый |
| Образы | `build:` локально | `image:` из registry с тегом |
| Порты БД/Redis | проброшены для отладки | только внутри сети |
| Секреты | `.env` | env сервера / secrets |
| API | `uvicorn --reload` | `uvicorn --workers 2` без reload |
| Миграции | вручную | `entrypoint.sh` до старта |
| Ресурсы | без лимитов | `deploy.resources.limits` |
| Модель | volume с хоста | из образа, версия зафиксирована |

**Таблица 16.3.** Два compose — две задачи. Dev-версия оптимизирована под скорость правок, prod — под предсказуемость и безопасность. Продакшен-файл мы соберём в главе 19, но правило запомни сейчас: **если файл называется `docker-compose.yml` и в нём есть `--reload`, это не продакшен**, как бы он ни был запущен.

```mermaid
flowchart TB
    subgraph NET["Сеть sentiment_default"]
        API["api :8000"]
        W["worker"]
        DB[("postgres")]
        R[("redis")]
        F["flower :5555"]
        D["dashboard :8501"]
        BT["beat"]
    end
    U["Браузер / Streamlit"] -->|"8000"| API
    API -->|"SQL asyncpg"| DB
    API -->|"send_task"| R
    R -->|"consume"| W
    W -->|"SQL psycopg"| DB
    F -->|"monitor"| R
    BT -->|"schedule"| R
    D -->|"HTTP"| API
    style API fill:#dbeafe,stroke:#1e40af
    style W fill:#fdebc8,stroke:#b8860b
    style DB fill:#d7eed7,stroke:#2e7d32
    style R fill:#f9d5d5,stroke:#b33
```

**Рис. 16.3.** Топология стека в compose. На рисунке 16.3 видно, что наружу смотрят только `api`, `dashboard` и `flower`, а база и Redis доступны лишь внутри сети. Обрати внимание: worker и api ходят в одну базу разными драйверами — это следствие решения из главы 12 и причина, по которой в compose два разных `DATABASE_URL`.

```mermaid
sequenceDiagram
    autonumber
    participant Dev as "Разработчик"
    participant D as "docker compose"
    participant P as "postgres"
    participant A as "api"
    participant R as "redis"
    participant W as "worker"

    Dev->>D: up -d
    D->>P: start + healthcheck
    D->>R: start + healthcheck
    P-->>D: healthy
    R-->>D: healthy
    D->>A: start (depends_on healthy)
    D->>W: start (depends_on healthy)
    A->>P: SELECT 1 (lifespan)
    W->>R: BRPOP queue=ml
    Dev->>A: POST /ml/submit
    A->>R: send_task
    R-->>W: задача
    W->>P: UPDATE ml_requests
```

**Рис. 16.4.** Порядок старта стека. На рисунке 16.4 видно, почему `condition: service_healthy` важнее простого `depends_on`: контейнер PostgreSQL существует сразу, но принимать соединения начинает через секунды, и API, стартовавший «одновременно», упадёт на первом же запросе в lifespan.

> [!warning] Типичные ошибки
> **1. `COPY . .` до установки зависимостей.** Симптом: любая правка в README пересобирает `scikit-learn` три минуты. Причина: слой `COPY . .` изменился, и все последующие слои инвалидированы. Лекарство: сначала `COPY pyproject.toml poetry.lock`, потом `poetry install`, и только потом `COPY app`.
> **2. Секреты в образе.** Симптом: `docker history` показывает `ENV JWT_SECRET=...`, и секрет есть у любого, кто скачал образ. Причина: `ENV`/`ARG` на этапе сборки. Лекарство: секреты только в runtime (`env_file`, secrets), а если секрет случайно попал в слой — пересобрать образ и **ротировать** секрет, а не просто удалить строку.
> **3. `localhost` вместо имени сервиса.** Симптом: `Connection refused` к `localhost:5432` из контейнера `api`. Причина: внутри контейнера `localhost` — он сам. Лекарство: имена сервисов compose (`postgres`, `redis`) и проверка `docker compose exec api getent hosts postgres`.
> **4. Запуск от root.** Симптом: файлы, созданные контейнером, принадлежат root на хосте; том с моделью не читается. Лекарство: `USER appuser` и одинаковый UID в образе и на хосте.

## 16.7. Что мы получили и что осталось

К этому моменту у тебя есть воспроизводимый стек: `git clone`, `cp .env.example .env`, `docker compose up` — и SentimentApp работает целиком. Это уже огромный шаг: исчезли «а у меня другая версия Python» и «забыл поднять Redis». Но контейнеры решают проблему окружения, а не проблему эксплуатации. Они не скажут, что воркер умер, что кредиты уходят в минус или что латентность выросла вдвое. Этим займётся следующая глава.

Проверь себя: чем образ отличается от контейнера? Образ — неизменяемый шаблон, контейнер — его запущенный экземпляр с тонким записываемым слоем. Зачем multi-stage? Чтобы в финальный образ не попали компилятор, dev-зависимости и кэши — он меньше, быстрее и безопаснее. Что хранить в volume? Всё, что должно пережить контейнер: данные PostgreSQL, состояние Redis (если важна очередь), модель при локальной разработке. Код — никогда: код живёт в образе.

> [!info] Состояние репозитория
> - **Создано:** `Dockerfile.fastapi`, `Dockerfile.celery`, `Dockerfile.dashboard`, `.dockerignore`, `docker-compose.yml`.
> - **Дополнено:** `app/core/config.py` (`celery_backend_url`, `frontend_url`), `README.md` (запуск одной командой).
> - **Инфраструктура:** сеть compose, volume `pgdata` и `redisdata`, healthcheck для PostgreSQL и Redis, `flower` на 5555, `dashboard` на 8501.
> - **Наследует:** `/health` из главы 3, настройки из главы 5, модель и `metadata.json` из главы 10, `celery_app` и очередь `ml` из главы 12, вебхук и пакеты из главы 13, дашборд из главы 14, тестовую БД из главы 15.
> - **Дальше по нити:** в главе 17 контейнеры начнут отдавать метрики, в главе 19 этот же compose превратится в продакшен-версию с Caddy и CI.

## Резюме

- Разобрали разницу между контейнером и виртуальной машиной: общее ядро, изоляция процессов, миллисекунды на старт.
- Освоили образ, контейнер, слой и реестр; выучили команды `build`, `run`, `ps`, `logs`, `exec`, `history`.
- Собрали `Dockerfile.fastapi` с правильным порядком слоёв, `.dockerignore` и non-root пользователем.
- Сделали multi-stage сборку: dev-зависимости и компилятор остаются в builder, в runtime — только venv, код и модель.
- Отделили образ воркера от образа API: общая база, разный `CMD`, отдельная очередь `ml`.
- Описали стек в `docker-compose.yml`: сеть, volume, healthcheck, `env_file`, два разных `DATABASE_URL`.
- Развели dev- и prod-compose по восьми параметрам и зафиксировали правило «`--reload` — не продакшен».
- Поняли границу: контейнеры дают воспроизводимость, но не наблюдаемость.
