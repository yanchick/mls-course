---
title: Практика 08 — Docker и тесты
---


# Практика 8 — Docker и тесты

> [!info] Карточка
> **Модуль:** М8 · **Неделя:** 9 · **Режим:** агент + тесты/CI
> **Дедлайн:** до начала практики 9
> **Артефакты:** Dockerfiles, `docker-compose.yml`, тесты > 70%, GitHub Actions, `docs/specs/08-containers.md`
> **Связанное:** [Шаблон спеки](templates/spec.md), [Обзор практик](index.md)

## Чему учит практика

- Собирать многосервисное приложение в воспроизводимые образы.
- Писать async-тесты на реальной PostgreSQL, а не на SQLite.
- Запускать тесты автоматически и ловить регрессии до мержа.

## Docker

### Dockerfile.fastapi

Требования:

- Multi-stage: stage 1 — установка зависимостей через poetry, stage 2 — только runtime и код.
- `python:3.11-slim`, non-root пользователь, `.dockerignore`.
- Команда: `uvicorn app.main:app --host 0.0.0.0 --port 8000`.
- В runtime не попадают dev-зависимости, тесты, `.git`, `.env`, ноутбуки обучения.

### Dockerfile.celery

Тот же базовый образ, команда `celery -A workers.celery_app worker --loglevel=info`. Отдельный образ оправдан, если worker не нуждается в uvicorn-зависимостях; иначе допускается общий образ с другой командой — обоснуйте в спеке.

### docker-compose.yml

| Сервис | Назначение | Зависимости |
|---|---|---|
| `postgres` | БД | volume, healthcheck |
| `redis` | broker/backend | healthcheck |
| `fastapi` | API | db/redis healthy |
| `celery_worker` | инференс | db/redis healthy |
| `flower` | мониторинг задач | redis |
| `dashboard` | Streamlit | fastapi |
| `prometheus`/`grafana` | появятся в П9 | — |

Общее: сеть, volumes для `models/` и данных БД, healthchecks, `restart: unless-stopped`.

## Тесты

```
tests/
├─ conftest.py
├─ test_health.py
├─ test_auth.py
├─ test_billing.py
└─ test_ml_queue.py
```

Фикстуры:

| Фикстура | Что делает |
|---|---|
| `async_client` | `httpx.AsyncClient` с ASGI-транспортом |
| `test_db` | отдельная тестовая БД, схема на сессию, транзакция на тест |
| `mock_yookassa` | мок внешнего API и вебхука |
| `user_factory` | генерация пользователей с ролями |
| `auth_headers` | готовые заголовки для free/pro/admin |

Правила:

- Тесты не ходят в реальный платёжный шлюз и внешние API.
- Каждый тест изолирован: порядок запуска не влияет.
- Нет `sleep` вместо ожидания события/готовности.
- Негативные сценарии обязательны: 401/403/402/409/429, дубль вебхука, сбой задачи.

Покрытие:

```bash
poetry run pytest --cov=app --cov=ml --cov-report=term-missing --cov-fail-under=70
```

## CI

`.github/workflows/test.yml`:

1. checkout, setup Python 3.11, кэш poetry.
2. `poetry install`.
3. Поднять PostgreSQL и Redis сервисами workflow.
4. `ruff check .`.
5. `pytest` с покрытием.
6. Публикация отчёта (артефакт или комментарий).

Workflow запускается на `push` и `pull_request` в `main`. Красный CI блокирует мерж.

## Что сдать

| Артефакт | Где лежит |
|---|---|
| Dockerfiles | корень |
| Compose | `docker-compose.yml` |
| Тесты и фикстуры | `tests/` |
| CI | `.github/workflows/test.yml` |
| Спека | `docs/specs/08-containers.md` |
| Отчёт покрытия | артефакт CI или скриншот |

## Критерии приёмки

- [ ] `docker compose up --build` с нуля поднимает весь стек, приложение отвечает.
- [ ] Multi-stage: dev-зависимости и обучение не в runtime-образе.
- [ ] Контейнеры не от root; `.env` не в образе.
- [ ] Healthchecks и корректный порядок старта.
- [ ] Тесты идут на PostgreSQL, внешние API замоканы.
- [ ] Покрытие > 70%, отчёт воспроизводим.
- [ ] CI зелёный на PR и красный при внесённом дефекте (проверяется на демо).
- [ ] Тесты не флакают при повторном прогоне.

## Микрозадание на приёмке

Внести дефект в проверку баланса и показать, что тест/CI падает, — 5 минут.

## Типичные ошибки

- `COPY . .` до `poetry install` — кэш слоёв убит.
- В образ попадают `.env`, `.git`, тесты, dev-зависимости.
- Запуск от root.
- SQLite вместо PostgreSQL.
- `sleep 10` вместо healthcheck.
- CI зелёный, потому что тесты не запускаются.
- Покрытие считается по пустому набору тестов.

## Вопросы, к которым надо быть готовым

1. Почему multi-stage критичен для ML-сервиса?
2. Почему тесты биллинга нельзя гонять на SQLite?
3. Что кэшируется в CI и почему это ускоряет сборку?
4. Как вы убедились, что тесты действительно ловят дефекты?

## Материалы

- [Лекция 8](../lectures/lecture-08/index.md)
- [Шаблон спеки](templates/spec.md)
- [Обзор практик](index.md)
