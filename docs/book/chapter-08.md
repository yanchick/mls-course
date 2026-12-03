---
title: Глава 08. Миграции, репозитории и полная схема данных
---



# Глава 8. Миграции, репозитории и полная схема данных

> *«Схема — это код, который живёт дольше всего кода в проекте. Её эволюцию нужно ставить под контроль первым, а не последним».*
>
> В главе 7 появились модели `User` и `MLRequest`; в этой главе схема вырастает до полной — с балансами, тарифами, платежами и транзакциями, — а её эволюция переходит под управление Alembic. К концу главы эндпоинты перестанут ходить в сессию напрямую: доступ к данным абстрагируют репозитории.

**В этой главе:**

- поймёшь, зачем миграции и почему `create_all` не годится в проде;
- поставишь Alembic, напишешь первую миграцию — и узнаешь, чего `autogenerate` не видит;
- соберёшь полную схему SentimentApp: `User`, `CreditBalance`, `SubscriptionPlan`, `MLRequest`, `Payment`, `CreditTransaction`;
- внедришь паттерн **Repository** — `UserRepository`, `CreditRepository` с `charge_credits` под `FOR UPDATE` из главы 6;
- применишь **Unit of Work** для операций «всё или ничего»;
- засеешь тарифы Free и Pro.

## 8.1. Зачем миграции

Схема — не камень: за жизнь проекта она меняется десятки раз. Регистрация потребовала `hashed_password` в `users` (глава 11); биллинг — таблицу платежей (глава 13); ML-модуль — колонку с версией модели в `ml_requests` (глава 12). Каждое изменение должно примениться к базе, **на которой уже живут данные**, — и данные потерять нельзя.

```python
# как НЕ надо
Base.metadata.create_all(engine)
```

**Листинг 8.1 (антипример).** `create_all` — и почему он не годится. Он создаёт **только отсутствующие** таблицы: новая колонка в существующую таблицу не попадёт никогда; ошибки не будет — и ты не узнаешь, что продакшен живёт по старой схеме. Отката нет, истории нет, у двух окружений — разные схемы без объяснений. `create_all` хорош ровно для одного: «сбросить и создать с нуля» в тестах.

**Миграция** — это версионированный шаг изменения схемы: файл с кодом «вперёд» (`upgrade`) и «назад» (`downgrade`). Применённые миграции фиксируются в самой базе (таблица `alembic_version`), и любое окружение — локальное, CI, прод — можно привести к нужной версии одной командой. Это та же SDD-нить «спека → код → проверка», что и в главах 1–2: спека схемы — модели, код — миграции, проверка — применение к базе с данными.

```mermaid
timeline
    title Schema evolution as migrations
    Section Chapter 7
        users : ml_requests : first migration
    Section Chapter 8
        credit_balances : plans : payments : credit_transactions : full ER
    Section Chapter 11 (auth)
        users + hashed_password : migration 5
    Section Chapter 12-13
        ml_requests + model_version : payments + idempotency
```

**Рис. 8.1.** Эволюция схемы как лента миграций. На рисунке 8.1 видно ленту шагов: даже первые две таблицы мы применяем как миграцию — «специальный случай для старта» не нужен, и любой сбой любого шага откатывается. В главах 11 и 12 схема продолжит расти — той же лентой.

Проверь себя: чем миграция отличается от «пересоздать базу по моделям»? Тем, что миграция описывает **путь** из старого состояния в новое и может выполняться на живых данных: колонка добавляется с дефолтом, данные заполняются обратимым скриптом. Пересоздание — только для пустой базы, которых в проде не бывает.

Второй аргумент за миграции — многолюдность. Схема одна, а разработчиков и окружений много: у тебя локально база свежая, у коллеги — трёхнедельной давности, в CI — пустая, в проде — с миллионом строк. Без миграций синхронизация этих миров — переписка в чате («а ты применила тот патч?»); с миграциями — одна команда `upgrade head`, которая знает, что применено, а что нет, по самой базе. Оркестрация «сначала миграции, потом приложение» станет частью деплоя в главе 16, а в главе 18 — шагом CI.

## 8.2. Alembic: установка и настройка

```bash
poetry add alembic
poetry run alembic init alembic
```

**Листинг 8.2.** Установка и инициализация Alembic. Команда создаёт каталог `alembic/` с `env.py` (сценарий подключения к базе) и `alembic.ini` (настройки).

```python
# alembic/env.py — фрагмент, синхронный шаблон
from alembic import context
from sqlalchemy import engine_from_config, pool

from app.models.base import Base  # noqa: F401  — импорт регистрирует модели
import app.models  # noqa: F401

config = context.config
config.set_main_option("sqlalchemy.url", settings.database_url_sync)

target_metadata = Base.metadata


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
```

**Листинг 8.3.** `alembic/env.py` — ключевые строки. Две вещи обязательны: `target_metadata = Base.metadata` — то, из чего autogenerate будет сравнивать схему; и импорт **всех** моделей — Alembic видит только те классы, которые зарегистрированы в метадате на момент сравнения (отсюда реэкспорт в `app/models/__init__.py`).

Заметка про синхронный/асинхронный шаблон: миграции могут исполняться и через async-движок (шаблон `alembic init -t async`), но у Alembic **синхронная** природа — команды CLI выполняют миграции по одному соединению, и в проде их запускает разовый контейнер-джоба (глава 16). Мы берём синхронный шаблон с `database_url_sync` из конфига (глава 5) — тот же URL, но с драйвером psycopg2; модели при этом общие с API (раздел 7.9).

Проверь себя: почему URL в `alembic.ini` — плохо, а `settings.database_url_sync` — хорошо? Потому что конфиг из `.env` уже решает «откуда брать значения» для всех окружений; дублирование URL в ini — второе место, которое разъедется. Одно место истины на конфиг — то же правило, что и для DTO в главе 4.

## 8.3. Создание и правка миграций

```bash
poetry run alembic revision --autogenerate -m "initial schema"
poetry run alembic upgrade head
```

**Листинг 8.4.** Первая миграция. `--autogenerate` сравнивает модели с базой и генерирует `upgrade`/`downgrade`; `upgrade head` применяет все неприменённые миграции по порядку. Откат — `alembic downgrade -1` (на шаг назад) или `downgrade <revision>` (до конкретной).

```python
# alembic/versions/xxxx_initial_schema.py — фрагмент
"""initial schema

Revision ID: a1b2c3d4e5f6
Revises:
Create Date: 2026-11-30
"""
from alembic import op
import sqlalchemy as sa


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )


def downgrade() -> None:
    op.drop_table("users")
```

**Листинг 8.5.** Сгенерированный файл миграции. Обрати внимание на имена ограничений (`uq_users_email`) — это работает naming convention из листинга 7.4а: имена детерминированы, и `downgrade` по имени находит ограничение в любой базе.

Чего autogenerate **не** видит — и это надо дописывать руками:

| Изменение | Замечает autogenerate? | Что делать |
|---|---|---|
| Новые/удалённые таблицы и колонки | Да | — |
| Индексы и UNIQUE по колонкам | Да | — |
| Индексы по выражениям (`lower(email)`) | Нет | Дописать `op.create_index(..., postgresql_using=...)` |
| CHECK-ограничения | Нет | `op.create_check_constraint(...)` руками |
| Дефолты, заданные `server_default` | Частично | Проверить сгенерированное |
| Изменение ENUM-типа (новое значение) | Нет | `op.execute("ALTER TYPE ... ADD VALUE ...")` |
| Переименование колонки | Падение на `drop+add` | `op.alter_column(..., new_column_name=...)` |

**Рис. 8.2.** Шесть «слепых зон» autogenerate. Смотри на нижние строки: самое коварное — переименование. Autogenerate видит «колонка пропала, колонка появилась» и готовит `DROP` с потерей данных; правильный путь — переписать руками на `alter_column`. Правило: **сгенерированную миграцию всегда читают перед `upgrade`** — это спека изменения, а не чёрный ящик.

Отдельный вид — **data-миграции**: изменение данных, а не схемы. Классический случай из нашей практики: добавить колонку и заполнить её для существующих строк.

```python
# миграция: новая колонка + заполнение старых строк
def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("display_name", sa.String(100), nullable=True),
    )
    op.execute(
        "UPDATE users SET display_name = split_part(email, '@', 1)"
    )
    # теперь можно сделать NOT NULL: данных без значения больше нет
    op.alter_column("users", "display_name", nullable=False)


def downgrade() -> None:
    op.drop_column("users", "display_name")
```

**Листинг 8.6.** Data-миграция: заполнение при добавлении. Три шага — «добавить nullable → заполнить → сделать NOT NULL» — единственный безопасный способ добавить обязательную колонку в живую таблицу: попытка сразу `nullable=False` упадёт на первой строке без значения. То же правило выучит любая миграция в главе 13 (тарифы) и в главе 14.

> [!warning] Типичные ошибки
> **«Править уже применённую миграцию вместо новой»** (раздел 8.3). Миграция, применённая к базе хоть где-то, — история, а не код: правка ломает контрольную сумму и сравнение окружений. Если миграция уехала в прод — пишется новая, исправляющая; если успел только ты — `downgrade` и «переписать» до применения в CI.

Проверь себя: чем downgrade отличается от «undo»? Тем, что его надо **писать**: autogenerate генерирует и forward, и backward, но рукописные data-миграции часто содержат только `upgrade`. Миграция без рабочего `downgrade` — это миграция с односторонней дороги: допустимо, но решение надо зафиксировать в комментарии и на ревью.

## 8.4. Паттерн Repository

Эндпоинты из главы 7 строят запросы прямо в обработчике. На трёх эндпоинтах это терпимо, на тридцати — копипаста фильтров и сортировок, расползающаяся по коду. **Repository** абстрагирует доступ к данным: объект с методами «получить», «создать», «списать», — и эндпоинты перестают знать SQL вообще.

```python
# app/db/repositories.py
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import MLRequest, RequestStatus, User


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, user_id: int) -> User | None:
        return await self._session.get(User, user_id)

    async def get_by_email(self, email: str) -> User | None:
        stmt = select(User).where(User.email == email)
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def add(self, user: User) -> User:
        self._session.add(user)
        await self._session.flush()   # INSERT отправлен, id присвоен
        return user


class MLRequestRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_uid(self, uid: UUID, user_id: int) -> MLRequest | None:
        stmt = select(MLRequest).where(
            MLRequest.request_uid == uid, MLRequest.user_id == user_id
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def list_for_user(self, user_id: int, limit: int, offset: int) -> list[MLRequest]:
        stmt = (
            select(MLRequest)
            .where(MLRequest.user_id == user_id)
            .order_by(MLRequest.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list((await self._session.execute(stmt)).scalars())

    async def add(self, request: MLRequest) -> MLRequest:
        self._session.add(request)
        await self._session.flush()
        return request
```

**Листинг 8.7.** Репозитории пользователей и запросов. Заметь: `flush()`, а не `commit()` — репозиторий не решает, когда транзакция завершится (это дело `get_db` из листинга 7.18 и Unit of Work из раздела 8.5); он только отправляет SQL и получает `id`.

Польза видна на двух уровнях. **Эндпоинты не пишут SQL**: обработчик становится «принял DTO → вызвал метод сервиса → вернул ответ» — сравни с листингом 7.19, где запрос строился прямо в теле. **Логика тестируема**: сервис с репозиторием проверяется с in-memory заглушкой — те же `dependency_overrides` из главы 5, только на слое данных.

```python
# app/api/requests.py — эндпоинт с репозиторием
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.repositories import MLRequestRepository
from app.db.session import get_db

router = APIRouter(tags=["requests"])


@router.get("/requests/{request_uid}")
async def get_request(
    request_uid: UUID,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
) -> dict:
    repo = MLRequestRepository(db)
    request = await repo.get_by_uid(request_uid, user_id)
    if request is None:
        raise HTTPException(status_code=404, detail="Request not found")
    return {
        "request_uid": str(request.request_uid),
        "status": request.status,
        "result": request.result,
    }
```

**Листинг 8.8.** Тот же эндпоинт через репозиторий. Смотри на тело: ни одного `select` — только вызовы и ответ. Когда мы будем добавлять фильтр по статусу или сортировку, правки пойдут в `MLRequestRepository`, а не в каждый эндпоинт.

> [!tip] Попробуй сам
> Переведи эндпоинт `GET /requests` из листинга 7.20 на `MLRequestRepository.list_for_user` и напиши для него тест с подменой репозитория (приём из листинга 5.4). Проверь, что тест не поднимает PostgreSQL — только `dependency_overrides`.

## 8.5. Unit of Work

Списание кредитов — операция из трёх шагов: заблокировать строку баланса, обновить баланс, вставить транзакцию (листинг 6.12). **Unit of Work** — обёртка, которая выполняет такую группу операций «всё или ничего» и знает, где `commit`, а где `rollback`.

```python
# app/db/unit_of_work.py
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.repositories import CreditRepository, MLRequestRepository, UserRepository


class UnitOfWork:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.users = UserRepository(session)
        self.requests = MLRequestRepository(session)
        self.credits = CreditRepository(session)


@asynccontextmanager
async def uow(session: AsyncSession) -> AsyncIterator[UnitOfWork]:
    try:
        yield UnitOfWork(session)
        await session.commit()
    except Exception:
        await session.rollback()
        raise
```

**Листинг 8.9.** Unit of Work как контекстный менеджер. Тот же yield-паттерн, что и `get_db` (листинг 7.18), но с явными границами: сервис работает с `uow.credits.charge(...)` — и при любой ошибке всё, что успел сделать блок, откатится.

Для биллинга SentimentApp это не абстракция ради абстракции: «списать кредиты и создать запрос» должно быть атомарным, иначе есть окно, где кредиты списаны, а запрос не создан — пользователь заплатил за воздух. В главе 13 то же требование встретится на платежах («зачислить кредиты и закрыть платёж»), и `uow` переедет туда без изменений — потому что операция и там «всё или ничего».

Главный метод биллинга — списание под `FOR UPDATE` из главы 6 — живёт в `CreditRepository`:

```python
# app/db/repositories.py — дополнение
from decimal import Decimal

from sqlalchemy import select

from app.models import CreditBalance, TransactionReason


class InsufficientCreditsError(Exception):
    """Баланса недостаточно для операции (409 в API)."""

    def __init__(self, user_id: int, amount: Decimal) -> None:
        super().__init__(f"insufficient credits for user {user_id}: need {amount}")
        self.user_id = user_id
        self.amount = amount


class CreditRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def charge_credits(
        self, user_id: int, amount: Decimal, reason: TransactionReason
    ) -> None:
        stmt = (
            select(CreditBalance)
            .where(CreditBalance.user_id == user_id)
            .with_for_update()        # блокировка строки до конца транзакции
        )
        balance = (await self._session.execute(stmt)).scalar_one()
        if balance.balance - balance.reserved_credits < amount:
            raise InsufficientCreditsError(user_id, amount)
        balance.balance -= amount
        await self._add_transaction(user_id, -amount, reason)

    async def refund_credits(
        self, user_id: int, amount: Decimal, reason: TransactionReason
    ) -> None:
        stmt = (
            select(CreditBalance)
            .where(CreditBalance.user_id == user_id)
            .with_for_update()
        )
        balance = (await self._session.execute(stmt)).scalar_one()
        balance.balance += amount
        await self._add_transaction(user_id, amount, reason)

    async def _add_transaction(
        self, user_id: int, amount: Decimal, reason: TransactionReason
    ) -> None:
        self._session.add(
            CreditTransaction(user_id=user_id, amount=amount, reason=reason)
        )
        await self._session.flush()
```

**Листинг 8.10.** `CreditRepository` — списание и возврат под блокировкой. Смотри на `with_for_update()`: это тот же `SELECT ... FOR UPDATE` из листинга 6.12, выраженный ORM-способом. Гонка двух списаний из главы 6 закрыта — и проверка «доступно = balance − reserved» живёт здесь, в одном месте, а не в каждом эндпоинте. Исключение `InsufficientCreditsError` — доменное: его ловит обработчик из главы 5 и превращает в осознанный 409; в главе 13 оно станет частью спеки биллинга вместе с остальными ошибками модуля.

## 8.6. Полная схема SentimentApp

Теперь собираем полную схему из спеки главы 2. Шесть сущностей, каждая — с обоснованием ключевых полей.

```python
# app/models/billing.py
import uuid
from datetime import datetime
from decimal import Decimal
from enum import Enum

from sqlalchemy import DateTime, Enum as SAEnum, ForeignKey, Numeric, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class Plan(str, Enum):
    FREE = "free"
    PRO = "pro"


class PaymentStatus(str, Enum):
    PENDING = "pending"
    SUCCEEDED = "succeeded"
    CANCELED = "canceled"


class TransactionReason(str, Enum):
    TOPUP = "topup"
    ML_REQUEST = "ml_request"
    REFUND = "refund"
    MONTHLY_GRANT = "monthly_grant"


class CreditBalance(Base):
    __tablename__ = "credit_balances"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"), primary_key=True
    )
    balance: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    reserved_credits: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="balance")
```

**Листинг 8.11.** `CreditBalance` — баланс как отдельная таблица (обоснование — глава 6, раздел 6.5). `reserved_credits` — деньги, зарезервированные под незавершённые задачи: запрос «взят в работу» ещё не потратил кредиты окончательно, но и не вернул их; разделение `balance` / `reserved` даёт биллингу честную арифметику «доступно = balance − reserved» и механизм отката при провале задачи (глава 12).

```python
# app/models/billing.py — продолжение


class SubscriptionPlan(Base):
    __tablename__ = "plans"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[Plan] = mapped_column(SAEnum(Plan, name="plan_name"), unique=True)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    monthly_credits: Mapped[int] = mapped_column()
    # Free: 100 кр/мес; Pro: 1000 кр/мес — из PRD (глава 1)


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    status: Mapped[PaymentStatus] = mapped_column(
        SAEnum(PaymentStatus, name="payment_status"), default=PaymentStatus.PENDING
    )
    yookassa_payment_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class CreditTransaction(Base):
    __tablename__ = "credit_transactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))  # минус — списание
    reason: Mapped[TransactionReason] = mapped_column(
        SAEnum(TransactionReason, name="transaction_reason")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
```

**Листинг 8.12.** Тарифы, платежи, транзакции. Обоснования полей: `price` и `amount` — `Numeric` (деньги, глава 6); `yookassa_payment_id` — nullable, потому что платёж создаётся **до** того, как платёжная система вернёт свой идентификатор, и `PENDING` — пока ответ не пришёл; у `CreditTransaction` `amount` со знаком — минус это списание, и отчёты из главы 6 (SUM по тратам) считают корректно.

```mermaid
erDiagram
    USERS ||--|| CREDIT_BALANCES : "has"
    USERS ||--o{ ML_REQUESTS : "sends"
    USERS ||--o{ PAYMENTS : "makes"
    USERS ||--o{ CREDIT_TRANSACTIONS : "owns"
    PLANS ||--o{ PLAN_FEATURES : "includes"
    FEATURES ||--o{ PLAN_FEATURES : "included in"

    USERS {
        bigint id PK
        varchar email UK
        boolean is_active
        timestamptz created_at
    }
    CREDIT_BALANCES {
        bigint user_id PK_FK
        numeric balance
        numeric reserved_credits
        timestamptz updated_at
    }
    ML_REQUESTS {
        bigint id PK
        uuid request_uid UK
        bigint user_id FK
        enum status
        json input_data
        json result
        numeric credits_charged
        timestamptz created_at
    }
    PAYMENTS {
        bigint id PK
        bigint user_id FK
        numeric amount
        enum status
        uuid yookassa_payment_id
        timestamptz created_at
    }
    CREDIT_TRANSACTIONS {
        bigint id PK
        bigint user_id FK
        numeric amount
        enum reason
        timestamptz created_at
    }
    PLANS {
        bigint id PK
        enum name
        numeric price
        int monthly_credits
    }
```

**Рис. 8.3.** Полная ER-диаграмма SentimentApp (без auth-полей — они приедут в главе 11, и миграция добавит их к `users`). Смотри на центральную роль `users`: все деньги и все задачи сходятся к пользователю, и это делает FK на `users.id` самой частой ссылкой схемы — на рисунке 8.3 видно, как все стрелки сходятся к центральной сущности. Ассоциативная таблица `plan_features` — та же N:M из главы 6.

Проверь себя: почему `credits_charged` в `MLRequest` — дублирование данных, которое не ломает 3НФ? Потому что это **снимок на момент операции**: сколько списали под эту задачу — исторический факт, не ссылка на текущее состояние тарифа. Копия «живого» значения (как `plan_name` в разделе 6.5) ломала бы нормализацию; фиксация прошлого — нет, и для расследования споров «почему списалось столько» эта колонка — главный свидетель.

## 8.7. Индексы под запросы

Схема без индексов под запросы — та же недоделка, что и запрос без индекса. Главный горячий путь SentimentApp — история запросов пользователя (дашборд, глава 14): «последние N задач пользователя, новые сверху».

```python
# app/models/ml_request.py — дополнение
from sqlalchemy import Index, desc

Index(
    "ix_ml_requests_user_created",
    MLRequest.user_id,
    desc(MLRequest.created_at),
)
```

**Листинг 8.13.** Составной индекс `(user_id, created_at DESC)` — прямой перенос решения из главы 6 в ORM-мир: порядок колонок тот же (сначала фильтр, потом сортировка), направление — под `ORDER BY created_at DESC`. Autogenerate заметит индекс и включит в миграцию — из «слепых зон» рисунка 8.2 это как раз замечаемое.

Почему `DESC` в индексе, если по умолчанию индексы строятся `ASC`? Потому что запрос сортирует по убыванию — новые сверху. PostgreSQL умеет читать B-tree «задом наперёд» для одиночного столбца, но для **составного** индекса «ASC по user_id, DESC по времени внутри пользователя» и «ASC по обоим» — это разные порядки внутри групп; обратный проход по смешанному порядку даст перестановки. Явный `DESC` на колонке сортировки гарантирует, что `ORDER BY` ляжет на индекс без сортировки на входе — и `EXPLAIN` из главы 6 это покажет.

Точечное правило для других запросов схемы: индекс на `payments.yookassa_payment_id` — под поиск «платёж по ответу платёжной системы» (глава 13, вебхуки), частичный индекс на `ml_requests (user_id) WHERE status = 'pending'` — под выборку задач в Celery (глава 12). Каждый — след конкретного запроса, как и завещала глава 6.

Проверка — та же, что в главе 6: `EXPLAIN` должен показать `Index Scan using ix_ml_requests_user_created`. Если утилита отчёта разрослась и начала сортировать по статусу — сначала запрос, потом индекс; обратный порядок мы запрещали ещё в главе 6.

## 8.8. Сидирование

Схема пуста после первой миграции — а тарифы нужны сразу: без `plans` нельзя зарегистрировать пользователя с балансом Free. **Seed** — разовые данные, без которых сервис не стартует.

```python
# scripts/seed.py
import asyncio

from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import settings
from app.models import Plan, SubscriptionPlan
from app.models.base import Base

SEED_PLANS = [
    {"name": Plan.FREE, "price": "0.00", "monthly_credits": 100},
    {"name": Plan.PRO, "price": "290.00", "monthly_credits": 1000},
]


async def seed() -> None:
    engine = create_async_engine(settings.database_url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)  # только в dev!
        for data in SEED_PLANS:
            await conn.execute(
                SubscriptionPlan.__table__.insert()
                .values(**data)
                .on_conflict_do_nothing(index_elements=["name"])
            )
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed())
```

**Листинг 8.14.** `scripts/seed.py` — создание тарифов. Обрати на два момента: `on_conflict_do_nothing` делает сидирование идемпотентным — запускать можно сколько угодно раз, дублей не будет; `create_all` здесь — технический долг для dev-окружения, в проде его не запускают (глава 8.1). Цены (`290.00`) — строкой, чтобы `Decimal` получил точное значение, а не binary-float с хвостом.

Проверь себя: почему seed идемпотентен, а миграция — нет? Миграция выполняется **один раз** и отмечается в `alembic_version` — повторный запуск не повторяет SQL. Seed не миграция: он может выполняться при каждом деплое, и поэтому обязан быть безопасным при повторе. Это те же правила идемпотентности, что и для POST-эндпоинтов в главе 3, — только на уровне данных.

> [!tip] Попробуй сам
> Добавь миграцию с новой колонкой `notes TEXT` в `ml_requests` и заполни её дефолтом «—» для старых строк по образцу data-миграции из листинга 8.6. Прогони `upgrade head`, проверь через psql (`\d ml_requests`), затем `downgrade -1` и убедись, что колонка исчезла. Оба направления должны работать — это и есть «обратимость».

## Типичные ошибки

> [!warning] Типичные ошибки
> **«Править уже применённую миграцию вместо новой»** (раздел 8.3). Миграция — история; правка ломает checksum и сравнение окружений. Применённую в прод — не трогаем, пишем следующую.
>
> **«create_all в проде»** (раздел 8.1). Он не меняет существующие таблицы и молча оставляет схему устаревшей. Единственный путь изменения схемы — миграции.
>
> **«Репозиторий с commit() внутри»** (разделы 8.4–8.5). Репозиторий, фиксирующий транзакцию, не может участвовать в «всё или ничего»: операция биллинга разваливается на две транзакции. Commit — на границе Unit of Work, репозиторий — только `flush`.

## Резюме

- Миграции — версионированные шаги эволюции схемы с `upgrade`/`downgrade`; `create_all` не годится в проде, потому что не меняет существующие таблицы и не откатывается.
- Alembic настраивается через `env.py` с `target_metadata = Base.metadata` и URL из конфига; импорт всех моделей обязателен.
- Autogenerate слеп к выражениям, CHECK, ENUM-изменениям и переименованиям — сгенерированную миграцию читают перед `upgrade`.
- Data-миграция «добавить колонку» идёт тремя шагами: nullable → заполнить → NOT NULL.
- **Repository** изолирует SQL: эндпоинты вызывают методы, логика тестируется с заглушками; репозиторий делает `flush`, а не `commit`.
- **Unit of Work** даёт «всё или ничего» для групп операций — фундамент биллинга и платежей.
- Полная схема SentimentApp: `User`, `CreditBalance` (balance + reserved), `SubscriptionPlan`, `MLRequest`, `Payment`, `CreditTransaction` — ER-диаграмма на рисунке 8.3.
- Индекс под горячий запрос — `(user_id, created_at DESC)` для истории задач.
- Seed тарифов Free/Pro идемпотентен: `on_conflict_do_nothing`.

> [!info] Состояние репозитория
> Глава 8 — полная схема и репозитории.
>
> ```
> sentiment-app/
> ├── alembic/
> │   ├── env.py                  # листинг 8.3
> │   └── versions/
> │       └── xxxx_initial_schema.py  # листинг 8.5
> ├── alembic.ini
> ├── app/
> │   ├── main.py                 # глава 5
> │   ├── api/
> │   │   ├── health.py           # глава 5
> │   │   ├── requests.py         # листинг 8.8 — через репозиторий
> │   │   └── reviews.py          # главы 3–4
> │   ├── core/                   # глава 5 (+ database_url_sync)
> │   ├── schemas/                # глава 4
> │   ├── models/
> │   │   ├── __init__.py         # реэкспорт всех моделей
> │   │   ├── base.py             # глава 7, naming convention
> │   │   ├── user.py             # глава 7
> │   │   ├── ml_request.py       # глава 7 + индекс (8.12)
> │   │   └── billing.py          # листинги 8.10–8.11
> │   ├── services/               # логика переезжает в главах 11–13
> │   └── db/
> │       ├── session.py          # глава 7
> │       ├── repositories.py     # листинги 8.7 (+ CreditRepository в 8.14 ниже)
> │       └── unit_of_work.py     # листинг 8.9
> ├── scripts/
> │   └── seed.py                 # листинг 8.13
> ├── tests/
> ├── docker-compose.local.yml    # глава 6
> ├── .env.example                # + DATABASE_URL_SYNC
> ├── pyproject.toml              # + alembic
> └── poetry.lock
> ```
>
> `schema.sql` из главы 6 удалён — таблицы теперь живут в моделях и миграциях; если нужен «физический» вид схемы, его показывает `alembic upgrade --sql head` или psql `\d`. Контекст базы на задачу (Celery) — в главе 12.

## Контрольные вопросы

Ответь своими словами; если ответ «не собирается» — вернись к разделу.

1. Почему `create_all` не годится в проде и что делает миграцию миграцией (раздел 8.1)?
2. Что обязан импортировать `env.py` и что будет без этого импорта (раздел 8.2)?
3. Назови три «слепые зоны» autogenerate и как их обходят (раздел 8.3)?
4. Почему «добавить обязательную колонку» — три шага, а не один (раздел 8.3)?
5. Зачем репозиторий делает `flush`, а не `commit` (раздел 8.4)?
6. Что даёт Unit of Work операции «списать кредиты и создать запрос» (раздел 8.5)?
7. Зачем в `CreditBalance` два поля — `balance` и `reserved_credits` (раздел 8.6)?
8. Почему `credits_charged` в `MLRequest` — не нарушение 3НФ (раздел 8.6)?
9. Почему seed идемпотентен, а миграция — «выполняется один раз» (раздел 8.8)?

## Что дальше

Схема полная, данные под контролем — но модель сентимент-анализа всё ещё «черный ящик»: в `ml_requests.result` лежит `null`, а ML-модуль из диаграммы 8.3 не существует. В главе 9 мы обучим модель тональности с воспроизводимым пайплайном и честной оценкой — и она станет тем, что Celery-воркер из главы 12 будет вызывать, списав кредиты из репозиториев этой главы.
