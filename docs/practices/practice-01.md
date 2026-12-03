---
title: Практика 01 — Архитектура и skeleton
---


# Практика 1 — Архитектура и skeleton

> [!info] Карточка
> **Модуль:** М1 · **Неделя:** 2 · **Режим:** руками
> **Дедлайн:** до начала практики 2
> **Артефакты:** `docs/specs/01-architecture.md`, skeleton проекта, `/health`, `docker-compose.local.yml`
> **Связанное:** [Шаблон спеки](templates/spec.md), [Обзор практик](index.md)

## Чему учит практика

- Обосновывать архитектуру под продукт, а не выбирать «модное».
- Раскладывать монолит на модули с явными границами.
- Настраивать конфиги, логи и локальную инфраструктуру один раз и правильно.

## Задание

### Шаг 1. Архитектурная спека

Заполните [Шаблон спеки](templates/spec.md) и сохраните как `docs/specs/01-architecture.md`. Обязательно:

- **Компоненты:** API, ML-core, worker, БД, Redis, дашборд.
- **Стек:** FastAPI, PostgreSQL, Redis, Celery, Streamlit, Docker — с одной строкой обоснования каждого.
- **Границы модулей:** что отвечает `app/`, `ml/`, `workers/`, `dashboard/`; что можно менять независимо.
- **Потоки:** запрос → API → очередь → worker → БД → клиент.
- **Решение:** почему модульный монолит, а не микросервисы/монолит; при каком росте вынесли бы сервис.

### Шаг 2. Окружение и зависимости

```bash
python --version        # 3.11+
poetry init
poetry add fastapi "uvicorn[standard]" pydantic-settings structlog \
  "sqlalchemy[asyncio]" asyncpg alembic
poetry add --group dev pytest pytest-asyncio httpx ruff
```

Структура:

```
app/
├─ api/            # роутеры
├─ core/           # config.py, logging.py
├─ models/         # SQLAlchemy-модели (появятся в П3)
├─ repositories/
├─ services/
└─ main.py
ml/
workers/
dashboard/
docs/specs/
tests/
```

### Шаг 3. Конфиг

`app/core/config.py` на `pydantic-settings`: `APP_ENV`, `APP_VERSION`, `DATABASE_URL`, `REDIS_URL`, `JWT_SECRET`, `LOG_LEVEL`. Никаких секретов по умолчанию для прода; локальные значения — в `.env`, в репозиторий — только `.env.example`.

### Шаг 4. Логирование

structlog в JSON: `timestamp`, `level`, `event`, `request_id`, `path`, `status_code`. В локальном режиме допустим человекочитаемый вывод, в `APP_ENV=prod` — только JSON.

### Шаг 5. `/health`

Эндпоинт проверяет не только процесс, но и зависимости:

```json
{
  "status": "ok",
  "version": "0.1.0",
  "env": "local",
  "checks": {"db": "ok", "redis": "ok"}
}
```

Если БД или Redis недоступны — `503` и `"status": "degraded"` с указанием, что упало. Таймаут проверки — 1–2 секунды, чтобы health не висел.

### Шаг 6. Локальная инфраструктура

`docker-compose.local.yml`: PostgreSQL 16 и Redis 7, порты наружу, volume для данных, `healthcheck` у обоих. Приложение запускается локально через uvicorn и ходит в контейнеры по `localhost`.

### Шаг 7. README

Три команды запуска с нуля:

```bash
cp .env.example .env
docker compose -f docker-compose.local.yml up -d
poetry install && poetry run uvicorn app.main:app --reload
```

## Что сдать

| Артефакт | Где лежит |
|---|---|
| Архитектурная спека | `docs/specs/01-architecture.md` |
| Skeleton с границами модулей | репозиторий |
| `/health` с проверкой зависимостей | `app/main.py` |
| Конфиг и логи | `app/core/` |
| Локальный compose | `docker-compose.local.yml` |
| `.env.example`, `.gitignore`, README | корень |

## Критерии приёмки

- [ ] `docker compose -f docker-compose.local.yml up -d` поднимает PostgreSQL и Redis, оба healthy.
- [ ] `uvicorn app.main:app` стартует без ошибок, `/health` отвечает `200`.
- [ ] `/health` возвращает `503`, если остановить БД (проверяется на демо).
- [ ] Все настройки — из окружения; `.env` не закоммичен.
- [ ] Логи структурированные, есть `request_id`.
- [ ] В спеке обоснован модульный монолит и описаны границы.
- [ ] README позволяет поднять проект с нуля.
- [ ] Нет «папок на будущее» без зоны ответственности.

## Микрозадание на приёмке

Добавить в `/health` проверку Redis (если ещё нет) или новый флаг `APP_ENV` в ответ — за 3 минуты, без агента.

## Типичные ошибки

- Секреты в репозитории или дефолтный `JWT_SECRET`.
- `Settings()` и клиенты БД создаются при импорте модуля.
- `/health` всегда `200` — «мониторинг же есть».
- Модули импортируют друг друга напрямую, границы только на бумаге.
- README описывает запуск, которого никто не проверял.

## Вопросы, к которым надо быть готовым

1. Почему модульный монолит, а не микросервисы уже сейчас?
2. Где граница между `app/` и `ml/` и что можно менять независимо?
3. Что вернёт `/health` при недоступной БД и кто это увидит?
4. Чем локальный compose отличается от продового?

## Материалы

- [Лекция 1](../lectures/lecture-01/index.md)
- [Шаблон спеки](templates/spec.md)
- [Обзор практик](index.md)
