---
title: Практика 03 — База данных и миграции
---


# Практика 3 — База данных и миграции

> [!info] Карточка
> **Модуль:** М3 · **Неделя:** 4 · **Режим:** руками
> **Дедлайн:** до начала практики 4
> **Артефакты:** модели, Alembic-миграция, репозитории, `scripts/seed.py`, `docs/specs/03-db.md`
> **Связанное:** [Шаблон спеки](templates/spec.md), [Обзор практик](index.md)

## Чему учит практика

- Проектировать схему под биллинг и историю ML-запросов.
- Делать миграции, которые применяются и откатываются.
- Держать инварианты баланса при конкурентных запросах.

## Схема данных

| Таблица | Поля | Ограничения |
|---|---|---|
| `users` | `id` UUID PK, `email` text, `created_at` timestamptz | `email UNIQUE NOT NULL` |
| `credit_balances` | `user_id` PK/FK, `balance` int, `reserved_credits` int, `updated_at` | `balance >= 0`, `reserved_credits >= 0` |
| `subscription_plans` | `id`, `name`, `credits_per_month` int, `price_rub` numeric(10,2) | `name UNIQUE` |
| `ml_requests` | `id` UUID, `user_id` FK, `status`, `input_data` jsonb, `result` jsonb, `credits_charged` int, `created_at`, `updated_at` | `status IN (pending, processing, done, failed)` |
| `payments` | `id` UUID, `user_id` FK, `amount` numeric(10,2), `status`, `yookassa_payment_id` text, `created_at` | `yookassa_payment_id UNIQUE` |

> Auth-поля (`hashed_password`, `role`) и `refresh_tokens` добавляются в П4; `credit_transactions` — в П6. Сейчас достаточно заложить `users` так, чтобы миграция П4 была безболезненной.

**Индексы.**

- `ml_requests (user_id, created_at DESC)` — история и лимит активных задач.
- `payments (user_id, created_at DESC)`, `payments (yookassa_payment_id)`.
- `users (email)` — через `UNIQUE`.

## Задание

### Шаг 1. Модели

SQLAlchemy 2.0, декларативные модели, `Mapped[...]`/`mapped_column`. Отдельный `Base`. Деньги — `Numeric`, кредиты — `int`; `float` для сумм запрещён.

### Шаг 2. Alembic

```bash
poetry run alembic init -t async alembic
# настроить env.py: metadata = Base.metadata, URL из настроек
poetry run alembic revision --autogenerate -m "init schema"
# прочитать сгенерированную миграцию глазами
poetry run alembic upgrade head
poetry run alembic downgrade -1
poetry run alembic upgrade head
```

Правило: autogenerate — черновик. Проверьте типы, `NOT NULL`, `UNIQUE`, `CHECK`, индексы; лишнее уберите, пропущенное добавьте вручную.

### Шаг 3. Репозитории

```python
class UserRepository:
    async def get_by_email(self, email: str) -> User | None: ...
    async def create(self, email: str) -> User: ...

class CreditRepository:
    async def get_balance(self, user_id: UUID) -> int: ...
    async def reserve(self, user_id: UUID, amount: int) -> bool: ...
    async def charge_reserved(self, user_id: UUID, amount: int) -> None: ...
    async def refund(self, user_id: UUID, amount: int) -> None: ...
```

Требования:

- `reserve` атомарен: проверка и изменение в одной транзакции, с блокировкой строки (`SELECT ... FOR UPDATE`) или атомарным `UPDATE ... WHERE balance - reserved >= amount`.
- При недостатке средств — `False`/доменная ошибка, баланс не меняется.
- `charge_reserved` переводит резерв в списание, `refund` возвращает резерв.
- Никакой бизнес-логики в роутерах и моделях.

### Шаг 4. Сидирование

`scripts/seed.py`, идемпотентный (upsert по `name`):

- Free — 100 кредитов/мес, 0 ₽.
- Pro — 1000 кредитов/мес, 990 ₽/мес.

Повторный запуск не создаёт дублей.

### Шаг 5. Тесты

- Успешное списание и возврат.
- Недостаток средств.
- Конкурентность: два параллельных `reserve` по 80 при балансе 100 → ровно один успешен, баланс не отрицательный.
- `upgrade head` на пустой БД и `downgrade -1`.

## Что сдать

| Артефакт | Где лежит |
|---|---|
| Модели | `app/models/` |
| Миграции | `alembic/versions/` |
| Репозитории | `app/repositories/` |
| Сиды | `scripts/seed.py` |
| Спека | `docs/specs/03-db.md` |
| Тесты | `tests/test_repositories.py` |

## Критерии приёмки

- [ ] `alembic upgrade head` на пустой БД создаёт всю схему.
- [ ] `downgrade -1` откатывает миграцию без ошибок, повторный `upgrade` проходит.
- [ ] Индекс `(user_id, created_at DESC)` есть в БД (проверить через `\d ml_requests`).
- [ ] `reserve` не допускает отрицательного баланса при гонке.
- [ ] `reserved_credits` реально используется, а не лежит мёртвым полем.
- [ ] `seed.py` идемпотентен.
- [ ] Нет `float` для денег; деньги — `Numeric`.
- [ ] Репозитории покрыты тестами, включая негативные сценарии.

## Микрозадание на приёмке

Добавить индекс или поле `updated_at` миграцией — 5 минут, без агента.

## Типичные ошибки

- Синхронный `create_engine` в async-приложении.
- Autogenerate принят без ревью: потеряны индексы/constraints.
- Индекс добавляют после наполнения таблицы и удивляются медленным запросам.
- Проверка баланса и списание — двумя транзакциями (lost update).
- `float` для рублей.
- Бизнес-логика расползлась по роутерам.
- `downgrade` не написан, миграции необратимы.

## Вопросы, к которым надо быть готовым

1. Зачем `reserved_credits`, если можно списать сразу?
2. Что произойдёт при двух параллельных списаниях на READ COMMITTED?
3. Почему индекс `(user_id, created_at DESC)` подходит для истории?
4. Чем `Numeric` лучше `float` для денег?

## Материалы

- [Лекция 3](../lectures/lecture-03/index.md)
- [Шаблон спеки](templates/spec.md)
- [Обзор практик](index.md)
