---
title: Глава 07. SQLAlchemy 2.0 ORM и async-доступ к данным
---



# Глава 7. SQLAlchemy 2.0: ORM и async-доступ к данным

> *«ORM — это не способ не учить SQL. Это способ не писать SQL в каждом из сорока мест».*
>
> В главе 6 мы создали схему руками и прогнали запросы руками. Теперь то же самое выражается на Python: таблицы станут классами, строки — объектами, а соединение с PostgreSQL — асинхронным, чтобы не блокировать event loop из главы 3.

**В этой главе:**

- поймёшь, что даёт **ORM** и когда он уместен, а когда честнее взять SQL;
- опишешь модели в стиле SQLAlchemy 2.0: `DeclarativeBase`, `Mapped[...]`, `mapped_column`;
- создашь модели `User` и `MLRequest` и свяжешь их: `ForeignKey`, `relationship`, `back_populates`;
- освоишь сессии: жизненный цикл объекта, `IntegrityError` при дубле email;
- увидишь проблему N+1 в логах SQL и вылечишь её eager loading;
- переключишься на **asyncpg** и `AsyncSession` и подключишь всё к FastAPI через `get_db`.

## 7.1. Зачем ORM

SQL из главы 6 ты писать умеешь. Вопрос — зачем ORM, если SQL уже работает. Четыре причины, каждая — про реальную боль:

**Объекты вместо строк.** Результат SQL-запроса — кортеж значений; чтобы получить `user.email`, надо помнить порядок колонок или городить фабрику объектов. ORM возвращает объекты с типами, и обращения проверяются на этапе кода, а не на этапе продакшена.

**Параметризация.** SQL, склеенный из f-строк (`f"SELECT ... WHERE email = '{email}'"`), — это SQL-инъекция, нарисованная собственными руками: значение `email = "'; DROP TABLE users; --"` выполнит всё, что влезет. ORM параметризует значения по умолчанию, и «случайная инъекция» становится невозможной.

**Переиспользование.** Один и тот же запрос «активные отзывы пользователя» в API-эндпоинте, в отчёте и в Celery-задаче — это либо три строки SQL на трёх местах (и три места, где он разъедется), либо один метод репозитория. Паттерн **Repository** (глава 8) — про это.

**Портабельность типов.** Даты, JSON, UUID по-разному сериализуются в каждом драйвере; ORM берёт это на себя.

| Задача | SQLAlchemy Core | SQLAlchemy ORM |
|---|---|---|
| Обычный CRUD, связи, жизненный цикл объектов | Можно, но многословно | **Да — это его работа** |
| Сложные аналитические запросы, отчёты | **Да — ближе к SQL** | Можно, но читается хуже |
| Массовые вставки/обновления (тысячи строк) | **Да — меньше накладных расходов** | Не стоит (unit of work дорожает) |
| Юнит-тесты бизнес-логики | — | **Да** (объекты и сессии подменяемы) |

**Рис. 7.1.** Core против ORM: когда что. Смотри на последнюю строку: тестируемость — главный аргумент ORM для MVP, где логика меняется каждую неделю. Мы работаем на ORM и спускаемся в Core/SQL для отчётов и массовых операций — на рисунке 7.1 это видно по колонкам «когда что».

Словарь терминов, без которого дальше никуда: **Engine** — пул соединений с базой (создаётся один на приложение); **Session** — «рабочий блокнот» транзакции: объекты, которые ты прочитал и изменил, живут в ней и отправляются в базу при `commit()`.

Проверь себя: чем ORM-параметризация лучше «мы всё равно валидируем Pydantic»? Валидация защищает контракт API, но запросы строятся и в других местах: в фильтрах отчётов, в Celery-задаче, при миграции данных. Защита на уровне драйвера — единственная, которая работает при любом источнике значения; то же рассуждение, что и с ограничениями СУБД в главе 6.

Покажем инъекцию наглядно, потому что абстрактное «это опасно» мало кого убеждает:

```python
# КАК НЕ НАДО: SQL из f-строки
from sqlalchemy import text


def bad_search(session, email: str):
    session.execute(
        text(f"SELECT * FROM users WHERE email = '{email}'")
    )
```

**Листинг 7.1 (антипример).** SQL-инъекция на f-строке. Значение `email = "x' OR '1'='1"` вернёт **всех** пользователей; значение с `'; DROP TABLE users; --` выполнит и вторую команду. Валидация Pydantic этого не ловит — строка синтаксически валидна и проходит `min_length`. Спасает только параметризация, которую ORM делает всегда. И ещё одна причина: рукописный SQL с конкатенацией не ловится линтерами — угроза видна только в ревью, а ревью — это ты через месяц.

## 7.2. Подключение к БД

```python
# учебный пример: SQLite, без настроек
from sqlalchemy import create_engine

engine = create_engine("sqlite:///study.db", echo=True)
```

**Листинг 7.2.** Engine для учебных примеров (SQLite). Строка-URL определяет всё: диалект, хост, базу. `echo=True` печатает каждый SQL-запрос в консоль — в этой главе он включён **намеренно**: N+1 из раздела 7.8 мы увидим именно так. Для SentimentApp же — PostgreSQL и async-драйвер:

```python
# app/db/session.py
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import settings

engine = create_async_engine(
    settings.database_url,   # postgresql+asyncpg://...
    echo=False,              # в проде SQL-логи — через структурированный лог, не echo
    pool_size=10,
    max_overflow=5,
)

session_factory = async_sessionmaker(engine, expire_on_commit=False)
```

**Листинг 7.3.** `app/db/session.py` — настоящий engine SentimentApp. Схема URL: `postgresql+asyncpg://user:password@host:5432/db` — диалект + драйвер (глава 6, `.env`). `pool_size`/`max_overflow` — предел соединений: API с пятьюдесятью конкурентными запросами не откроет пятьдесят соединений, а ограничится пятнадцатью и подождёт свободный.

Пул — не деталь, а связующее звено с главой 6: постоянные соединения дороги (каждое — процесс PostgreSQL в памяти СУБД), поэтому SQLAlchemy держит десять готовых и переиспользует. Перекос «больше пул — быстрее» работает до предела СУБД: у PostgreSQL `max_connections` конечен, и десять API-реплик по двадцать соединений каждая его исчерпают быстрее, чем упадёт какой-нибудь запрос. Практическое правило для MVP: пул 10–20 на процесс и `max_overflow` — небольшой запас, а расчёт «сколько процессов × пул ≤ max_connections» — в главе 16.

Зачем же тогда листинг 7.2 с SQLite? Для тестов и обучения: SQLite не требует сервера, и учебные CRUD-примеры крутятся в файле. Но различие диалектов реально: в SQLite нет `UUID`, `NUMERIC` и сетевых таймаутов, поэтому «зелёные» на SQLite тесты не гарантируют работу на PostgreSQL — в главе 18 тесты интеграции пойдут на настоящем PostgreSQL в Docker, а SQLite останется для чисто юнит-сценариев.

Проверь себя: почему `expire_on_commit=False`? По умолчанию SQLAlchemy после `commit()` объявляет все объекты «просроченными», и следующее обращение к атрибуту тянет из базы ещё один SELECT — в async-мире это неожиданный и дорогой сюрприз (`MissingGreenlet`, раздел 7.9). Для API-сценария, где объект отдаётся ответом сразу, отключение — осознанный выбор.

## 7.3. Декларативные модели в стиле 2.0

```python
# app/models/base.py
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """База всех моделей SentimentApp."""
```

**Листинг 7.4.** `app/models/base.py`. Один класс `Base` — одна метадата: из неё Alembic (глава 8) узнаёт всю схему.

В `Base` стоит сразу добавить **соглашение об именах** (naming convention) — правило, по которому SQLAlchemy даёт имена индексам, FK и уникальным ограничениям:

```python
# app/models/base.py — расширенная версия
from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase


convention = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=convention)
```

**Листинг 7.4а.** Соглашение об именах в метадате. Зачем это сейчас, а не в главе 8? Потому что без соглашения PostgreSQL сам наименует ограничения (`users_email_key`, случайные номера при дублирующихся именах), и миграции перестанут быть воспроизводимыми: на одной базе FK называется одним именем, на другой — другим, и Alembic не сможет его откатить. Соглашение задаётся **до** первой модели — переименовать ограничения после того, как они разъехались по базам, — это ручная работа в каждой базе.

Стиль 2.0 — аннотации и `mapped_column`. Старый стиль (`Column(...)`) ещё встречается в туториалах и живом коде; сравни:

```python
# старый стиль (1.x) — один абзац, чтобы узнавать его в чужом коде
from sqlalchemy import Column, Integer, String


class UserLegacy(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    email = Column(String(255), unique=True)


# стиль 2.0 — наш выбор
from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
```

**Листинг 7.5.** Старый и новый стиль рядом. В стиле 2.0 тип колонки выводится из аннотации (`Mapped[int]` → INTEGER с PK), а `mapped_column` добавляет детали. Польза не эстетическая: mypy и IDE теперь проверяют обращения к полям, а опечатка `user.emial` падает на этапе статической проверки, а не в проде.

Правила, которые мы соблюдаем во всех моделях: `__tablename__` — всегда явно (автогенерация от имени класса даёт `user` вместо `users` и ломает миграции); `created_at` — с серверным дефолтом `server_default=func.now()`, чтобы время ставила СУБД, а не код; `nullable` — из `Optional`-аннотации.

Колонки `id`, `created_at` повторяются в каждой модели — это кандидат на **миксин**: класс с общими полями, который модели наследуют. Мы воздержимся: два поля дублируются три-четыре раза, а наследование моделей добавляет слой непрозрачности, который в MVP не окупается. Порог, на котором миксин становится оправданным, — когда появляется, скажем, `soft_delete`-поведение из главы 6, общий для половины таблиц; это случится, когда таблиц станет десять и больше.

```mermaid
classDiagram
    class Base {
        <<DeclarativeBase>>
        +metadata
    }
    class User {
        +int id
        +str email
        +bool is_active
        +datetime created_at
        +list~MLRequest~ requests
        +CreditBalance balance
    }
    class MLRequest {
        +int id
        +UUID request_uid
        +int user_id
        +RequestStatus status
        +dict input_data
        +dict result
    }
    Base <|-- User
    Base <|-- MLRequest
    User "1" --> "0..*" MLRequest : requests
```

**Рис. 7.2.** Модели как классы: наследование и связи. Смотри на стрелку `Base <|--`: на рисунке 7.2 видно, что обе модели наследуют метаданные, и именно через `Base.metadata` Alembic увидит всю схему (глава 8). Связь `User "1" --> "0..*" MLRequest` — та же 1:N, что и на ER-диаграмме главы 6, но на уровне классов.

## 7.4. Модель User

```python
# app/models/user.py
from datetime import datetime

from sqlalchemy import Boolean, DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # auth-поля (hashed_password) появятся в главе 11 — упомянуты здесь,
    # чтобы схема User не переезжала потом «внезапно»
```

**Листинг 7.6.** `app/models/user.py`. Это тот же `users` из `schema.sql` (листинг 6.6), выраженный на Python. Обрати внимание: auth-поля мы **сознательно не добавляем** — их место в главе 11; комментарий в модели фиксирует это решение, чтобы будущая миграция не была сюрпризом.

## 7.5. Связи

Связи — то, ради чего ORM стоит его накладных расходов. Три случая на домене SentimentApp.

**1:N — пользователь и его запросы.**

```python
# app/models/ml_request.py
import uuid
from datetime import datetime
from enum import Enum

from sqlalchemy import DateTime, Enum as SAEnum, ForeignKey, JSON, Numeric, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class RequestStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    DONE = "done"
    FAILED = "failed"


class MLRequest(Base):
    __tablename__ = "ml_requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    request_uid: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), default=uuid.uuid4, unique=True
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    status: Mapped[RequestStatus] = mapped_column(
        SAEnum(RequestStatus, name="request_status"), default=RequestStatus.PENDING
    )
    input_data: Mapped[dict] = mapped_column(JSON)
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    credits_charged: Mapped[int] = mapped_column(Numeric(12, 2), default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="requests")
```

**Листинг 7.7.** `app/models/ml_request.py`. `ForeignKey("users.id")` — FK на уровне колонки; `relationship(back_populates=...)` — «объектная» сторона связи. Поле `status` — будущий конечный автомат задачи (pending → processing → done/failed), на котором держится асинхронный контур главы 12; `request_uid` — публичный идентификатор, который клиент получает в ответе на постановку задачи (числовой PK наружу не показываем — тот же принцип, что с DTO в главе 4).

Три типа колонок заслуживают пояснений. `SAEnum(RequestStatus, name="request_status")` создаёт в PostgreSQL настоящий ENUM-тип — со всеми ограничениями: добавить значение в ENUM можно миграцией (`ALTER TYPE ... ADD VALUE`), но удалить/переименовать — больно. Альтернатива — `VARCHAR` с CHECK (как в главе 6); ENUM выигрывает читаемостью схемы и валидацией в psql, VARCHAR — гибкостью миграций. Мы берём ENUM и в главе 8 увидим, как его переносит Alembic. `UUID(as_uuid=True)` — для публичного идентификатора: UUID не выдаёт внутренний счётчик (по PK `42` можно было бы перебрать чужие задачи), и генерируется приложением, а не СУБД — задача знает свой uid ещё до INSERT, что удобно при постановке в Celery. `JSON` маппится в `JSONB` на PostgreSQL (глава 6): в `input_data` и `result` лежат словари без структуры — то, что не участвует в фильтрах.

```python
# app/models/user.py — дополнение
from sqlalchemy.orm import relationship


class User(Base):
    # ... колонки из листинга 7.6
    requests: Mapped[list["MLRequest"]] = relationship(back_populates="user")
    balance: Mapped["CreditBalance | None"] = relationship(
        back_populates="user", uselist=False
    )
```

**Листинг 7.8.** Обратные стороны связи. `back_populates` синхронизирует обе стороны: добавил в `user.requests` — у объекта запроса появится `user`. `uselist=False` превращает 1:N в **1:1**: у пользователя один баланс, и `user.balance` — объект, а не список.

Отдельный вопрос — **каскады**: что происходит с «детьми», когда удаляют «родителя». `cascade="all, delete-orphan"` удаляет связанные объекты вместе с родителем; `cascade="save-update, merge"` (дефолт) лишь подключает их к сессии. Опасность каскадов двойная: во-первых, они тихо генерируют массу DELETE (на проде — на тысячи строк); во-вторых, ORM-каскад работает **через сессию**, а не через СУБД — удалив пользователя обходным путём (например, руками через psql), ты получишь сирот. Настоящее удаление на уровне СУБД — это `ON DELETE CASCADE` на FK (глава 6); ORM-каскады — про жизненный цикл объектов внутри приложения. В SentimentApp мы каскады почти не используем — по той же причине, что и `DELETE FROM users`: soft delete и сохранение истории.

```mermaid
stateDiagram-v2
    [*] --> transient: User(email=...)
    transient --> pending: session.add()
    pending --> persistent: session.commit() (flush + INSERT)
    [*] --> persistent: session.get() / select()
    persistent --> persistent: change attribute (dirty)
    persistent --> detached: session.close()
    detached --> [*]: use id or DTO
    note right of detached
        lazy access to relations
        raises DetachedInstanceError
    end note
```

**Рис. 7.3.** Состояния ORM-объекта. Смотри на переход в detached — там живут «загадочные» ошибки новичка: объект пережил сессию и больше не может лениво грузить связи. Правило из раздела 7.6 показано стрелкой-выходом: между сессиями передают id или DTO, а не объекты.

**N:M — ассоциативная таблица** из главы 6 (тарифы и возможности) выражается таблицей-связкой с двумя FK; в ORM её поля описываются как у обычной модели, а «удобные» отношения между `Plan` и `Feature` (через `association`) строятся поверх. Полное описание — в главе 8, где мы собираем полную схему.

```mermaid
erDiagram
    USER ||--o{ ML_REQUEST : "sends"
    USER ||--|| CREDIT_BALANCE : "has"

    USER {
        int id PK
        string email UK
        bool is_active
        datetime created_at
    }
    ML_REQUEST {
        int id PK
        uuid request_uid UK
        int user_id FK
        string status
        json input_data
        json result
        datetime created_at
    }
```

**Рис. 7.4.** Модель ↔ таблица: обе стороны одной связи. Смотри на соответствие: на рисунке 7.4 видно, как колонки из ER-схемы главы 6 стали аннотированными полями; FK `user_id` остался колонкой, а связь «отправляет» стала атрибутом `user.requests` на стороне объекта. ORM не заменяет схему — он её отражает; если модель и таблица разошлись, миграции ловят это (глава 8).

Проверь себя: почему `request.user` и `user.requests` — два объявления одной связи, а не два независимых? Потому что SQLAlchemy не догадывается о смысловых связях; `back_populates` говорит: «эти два атрибута — одна связь с двух сторон». Забудешь одну сторону — обновления не синхронизируются, и `user.requests` не увидит новый запрос до перечитывания из базы.

Связи — то место, где «проверить типы» бессильно: `back_populates` принимает **строки**, и опечатка в имени обнаружится только при первом обращении. Страховка: держать обе стороны связи в одном коммите и запускать тесты, которые реально читают связи (листинг из «Попробуй сам» ниже их частично покрывает).

## 7.6. Сессии

Сессия — рабочая единица ORM. Жизненный цикл: открыли → читали/создали → `commit()` (или `rollback()`) → закрыли. Объекты в сессии бывают в четырёх состояниях, и понимать их стоит хотя бы для того, чтобы читать трейсы: **transient** (создан, сессии не касается), **pending** (добавлен в сессию, `INSERT` ещё не ушёл), **persistent** (в базе, отслеживается), **detached** (в базе, сессия закрыта).

```python
# учебный CRUD на синхронной сессии (SQLite из листинга 7.2)
from sqlalchemy import select


def create_user_sync(engine, email: str) -> int:
    with Session(engine) as session:
        user = User(email=email)
        session.add(user)
        session.commit()          # INSERT уходит сюда, а не в add()
        return user.id            # id присвоен после commit
```

**Листинг 7.9.** Жизненный цикл сессии. Заметь: `session.add(user)` ничего не отправляет в базу — объект становится pending; всё уезжает единым INSERT в `commit()`. Это и есть unit of work: batching по умолчанию.

Состояния объекта стоит видеть в динамике: `user = User(email=...)` — **transient** (база о нём не знает); `session.add(user)` — **pending** (ждёт отправки в ближайший flush); `session.commit()` — **persistent** (в базе, отслеживается; внутри commit сначала происходит `flush` — отправка SQL без завершения транзакции, — и это важно: до commit можно увидеть ошибку ограничения СУБД); `session.close()` — **detached** (объект жив, но обращения к незагруженным связям падают). Detached — источник половины загадочных ошибок у новичков: объект взяли в одном эндпоинте и передали в другой запрос, а он больше не «подключён» к сессии. Правило: объекты не переживают сессию; между сессиями передают id или DTO (глава 4), а не ORM-объекты.

Ошибки тоже приходят через сессию. Классический случай — дубль email:

```python
from sqlalchemy.exc import IntegrityError


def register_user(session, email: str) -> User:
    user = User(email=email)
    session.add(user)
    try:
        session.commit()
    except IntegrityError:               # UNIQUE на email (глава 6)
        session.rollback()
        raise ValueError(f"email {email} already registered")
    return user
```

**Листинг 7.10.** `IntegrityError` и rollback. `IntegrityError` — общее исключение для всех нарушений ограничений СУБД (UNIQUE, FK, CHECK); после него сессия обязана быть отброшена — в rollback. В главе 11 этот паттерн переедет в сервис регистрации и превратится в осознанный 409.

Почему не «одна сессия на всё приложение»? Три причины: сессия не потокобезопасна (параллельные запросы FastAPI смешались бы в одной транзакции); долгоживущая сессия накапливает отслеживаемые объекты и растёт в памяти; изоляция ломается — «старые» объекты из вчерашних запросов маскируют реальные данные. Правило: **сессия на запрос** (в API) или **на задачу** (в Celery), и собирается она зависимостью — см. раздел 7.10.

## 7.7. CRUD в стиле 2.0

Чтение в стиле 2.0 — это конструирование запроса функцией `select()`:

```python
from sqlalchemy import select


def list_user_requests(session, user_id: int, limit: int = 10, offset: int = 0):
    stmt = (
        select(MLRequest)
        .where(MLRequest.user_id == user_id)
        .order_by(MLRequest.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return session.scalars(stmt).all()
```

**Листинг 7.11.** SELECT в стиле 2.0. Прочитай как SQL из главы 6: WHERE по пользователю, ORDER BY время, LIMIT/OFFSET — те же пагинационные параметры из главы 3, только типизированные. `scalars()` говорит «верни объекты MLRequest, а не кортежи».

Фильтры посложнее собираются теми же выражениями: `and_()`, `or_()`, `in_()`, `like()`. Фильтр «недавние незавершённые задачи пользователя»:

```python
from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, select


def recent_active_requests(session, user_id: int):
    week_ago = datetime.now(timezone.utc) - timedelta(days=7)
    stmt = select(MLRequest).where(
        and_(
            MLRequest.user_id == user_id,
            MLRequest.created_at >= week_ago,
            MLRequest.status.in_([RequestStatus.PENDING, RequestStatus.PROCESSING]),
        )
    )
    return session.scalars(stmt).all()
```

**Листинг 7.12.** Составной фильтр. `.in_()` — это `WHERE status IN (...)`; обращение к перечислению `RequestStatus` гарантирует, что в SQL уйдут только корректные значения. И обрати внимание на сравнение дат: `week_ago` вычислен в UTC — потому что в базе `TIMESTAMPTZ` (глава 6), и смешение таймзон в фильтрах — классический источник «отчёт показывает завтрашний день».

Счётчики и проверка существования — отдельные формы запроса:

```python
from sqlalchemy import func, select

stmt_count = select(func.count()).select_from(User).where(User.is_active)
total = session.scalar(stmt_count)      # число, не объекты

stmt_exists = select(
    select(User).where(User.email == email).exists()
)
has_user = session.scalar(stmt_exists)  # bool
```

**Листинг 7.13.** COUNT и EXISTS. `session.scalar()` возвращает одно значение. Обрати внимание на EXISTS-форму: она эффективнее COUNT, когда вопрос «есть ли хоть один», — база остановит сканирование на первой строке. Проверка «email занят» перед регистрацией (глава 11) — именно она.

Остальные операции:

```python
# получить по PK
request = session.get(MLRequest, 42)

# обновить: persistent-объект меняется атрибутами, commit отправляет UPDATE
request.status = RequestStatus.DONE
request.result = {"sentiment": "positive"}
session.commit()

# удалить
session.delete(request)
session.commit()
```

**Листинг 7.14.** Get/update/delete в ORM. Обрати внимание на обновление: нет «сделать UPDATE» — есть «изменить атрибут у отслеживаемого объекта», и unit of work сам построит UPDATE по изменённым колонкам. Это удобно и одновременно опасно: любой случайный `request.status = ...` в коде тихо поедет в базу при ближайшем commit — дисциплина «менять только в сервисах» из главы 5 спасает.

Сравнение «то же самое на SQL» — мостик к главе 6: `select(MLRequest).where(...)` — это `SELECT ... FROM ml_requests WHERE ...`, `session.get()` — `SELECT ... WHERE id = ...` по PK, изменение атрибута — `UPDATE ... SET ...`. ORM не магия — генератор того же SQL, и `echo=True` из листинга 7.1 позволит тебе это увидеть.

> [!tip] Попробуй сам
> Напиши CRUD для `User` в стиле 2.0: `create_user`, `get_user`, `list_active_users` (с фильтром `is_active`), `deactivate_user`. Прогони на SQLite из листинга 7.2 с `echo=True` и сверь напечатанный SQL с тем, что ты писал руками в главе 6, — совпадение запросов тебя удивит.

## 7.8. JOIN и eager loading

Связь из листинга 7.8 позволяет написать `user.requests` — и получить сюрприз, если запросов в цикле много:

```python
# КАК НЕ НАДО: N+1
for user in session.scalars(select(User).limit(50)):
    print(user.email, len(user.requests))   # SELECT ... WHERE user_id = ?
```

**Листинг 7.15.** N+1: один запрос на список + один SELECT на каждого пользователя. На 50 пользователях — 51 запрос; на дашборде с 1000 пользователей — 1001. Причём локально с SQLite всё «летает», и проблема всплывает на проде — на сетевых задержках, каждая из которых умножается на число запросов.

```mermaid
flowchart LR
    subgraph NPlus1["N+1 (lazy loading)"]
        Q1["SELECT users LIMIT 50"] --> L1["loop: 50×\nSELECT requests\nWHERE user_id = ?"]
        L1 --> T1["51 queries"]
    end
    subgraph Eager["Eager loading"]
        Q2["SELECT users LIMIT 50"] --> Q3["SELECT requests\nWHERE user_id IN (...)"]
        Q3 --> T2["2 queries"]
    end
```

**Рис. 7.5.** N+1 против eager loading: 51 запрос против двух. Смотри на правую ветку: `selectinload` собирает id всех пользователей и выгребает их запросы одним `WHERE ... IN`. Для 1:N обычно `selectinload` (два запроса), для N:1 и 1:1 — `joinedload` (один запрос с JOIN).

Лечение — тот же запрос с подсказкой:

```python
from sqlalchemy.orm import selectinload


def list_users_with_requests(session, limit: int = 50):
    stmt = (
        select(User)
        .options(selectinload(User.requests))
        .limit(limit)
    )
    return session.scalars(stmt).unique().all()
```

**Листинг 7.16.** «После»: `selectinload(User.requests)`. Обращения `user.requests` в цикле больше не вызывают SQL — данные уже загружены. На логах (`echo=True` или структурный лог из главы 5) это видно немедленно: одна пачка `SELECT ... WHERE user_id IN (…)` вместо пятидесяти одиночных.

Выбор между `selectinload` и `joinedload` — вопрос формы данных. `joinedload` делает один запрос с `LEFT JOIN` и «размножает» строки родителя: 50 пользователей × 20 запросов у каждого = 1000 строк результата, которые ORM собирает обратно в объекты. `selectinload` делает два запроса и не размножает. Практическое правило: для N:1 и 1:1 (связь «много к одному» не размножает строки) — `joinedload`; для 1:N — `selectinload`; для сложных случаев (связь связи) комбинируй — но сначала спроси, не нужен ли вместо этого отдельный запрос. Есть и третья стратегия — `raise_loader`: явный запрет на ленивую загрузку, при котором неосторожное обращение к связи падает сразу, а не тормозит на проде. В больших проектах это настраивают глобально; мы оставим lazy по умолчанию и дисциплину подсказок — для книги с одной-двумя связями на модель её достаточно.

> [!tip] Попробуй сам
> Найди N+1 по логам: включи `echo=True`, напиши цикл по пользователям с обращением к `user.requests` и посчитай SQL-запросы в логе. Потом добавь `selectinload` и посчитай снова. Разницу в числах запиши — она станет аргументом в код-ревью на всю жизнь.

## 7.9. Асинхронный доступ

Почему FastAPI нужен async-драйвер — мы уже знаем из главы 3: синхронный вызов в `async def` замораживает event loop. SQLAlchemy 2.0 делает async полноценным: **asyncpg** — драйвер PostgreSQL, `create_async_engine` и `AsyncSession` — асинхронная обёртка над теми же моделями.

| | sync (psycopg2) | async (asyncpg) |
|---|---|---|
| API запросов | `session.execute(...)` | `await session.execute(...)` |
| Блокирует event loop | Да (нужен run_in_executor) | Нет |
| Драйвер | psycopg2 / psycopg | asyncpg |
| Для FastAPI-эндпоинтов | Годится, но тратит поток | **Да — родной путь** |
| Для Celery-воркеров | **Да** (воркеры синхронные) | Не нужно |

**Рис. 7.6.** sync против async. Смотри на последнюю строку: Celery-воркеры синхронны, и у них своя сессия — асинхронность нужна там, где event loop, то есть в API. Это не «два мира», это один ORM в двух обёртках.

```python
# async-сессия в действии
from sqlalchemy.ext.asyncio import AsyncSession


async def get_user_request(
    session: AsyncSession, user_id: int, request_uid: uuid.UUID
) -> MLRequest | None:
    stmt = (
        select(MLRequest)
        .where(
            MLRequest.user_id == user_id,
            MLRequest.request_uid == request_uid,
        )
    )
    result = await session.execute(stmt)
    return result.scalar_one_or_none()
```

**Листинг 7.17.** Async-запрос. На рисунке 7.6 различия сведены в таблицу: от sync — только `await` и `AsyncSession`: модели, запросы, unit of work — те же.

Тонкость, которая будет важна в главе 12: Celery-воркеры синхронны, и тащить в них async-движок незачем. Правильная организация — два движка из одного описания URL: `create_async_engine` для API и `create_engine` (обычный, с psycopg2) для воркеров, у каждого свой пул под свою нагрузку. Модели при этом **общие**: `app/models/` не знает, кем исполняются запросы, — и это ещё одно следствие границ модулей из главы 5: слой данных не зависит от способа исполнения.

На рисунке 7.3 переход в detached показан отдельной стрелкой. Знаменитая ловушка async-SQLAlchemy — **MissingGreenlet**: она возникает, когда ты обращаешься к lazy relationship (`user.requests`) **вне** активного await — точнее, когда ленивая загрузка пытается запуститься там, где event loop не готов её ждать. В async-мире правило: **всё, что ходит в базу, — через await или загружено заранее** (eager loading из раздела 7.8). Eager loading перестаёт быть «оптимизацией» и становится требованием корректности — ещё один довод, что N+1 надо искать всегда, а не «когда затормозит».

> [!warning] Типичные ошибки
> **«Обращаться к relationship в цикле без eager loading»** (раздел 7.8). на рисунке 7.5 разница — 51 запрос против двух; N+1 незаметен на маленькой базе и всплывает на проде. Правило: собираешься обращаться к связи — пиши `selectinload`/`joinedload` в запросе; увидел каскад SELECT в логах — ищи цикл.
>
> **«Одна сессия на всё приложение»** (раздел 7.6). Сессия не потокобезопасна, копит объекты и ломает изоляцию. Сессия — на запрос или на задачу; собирается зависимостью.
>
> **«Забыть rollback после IntegrityError»** (раздел 7.6). После исключения сессия в «сломанном» состоянии — следующий `commit()` спровоцирует `PendingRollbackError`. Правило: поймал `IntegrityError` — `rollback()` немедленно.
>
> **«Передавать ORM-объекты между запросами»** (раздел 7.6). Объект вне сессии — detached: связи не грузятся, изменения не фиксируются. Между сессиями передают id или DTO из главы 4, а не объекты.

## 7.10. Интеграция с FastAPI

Последний шаг — соединить всё: сессия на запрос через yield-зависимость из главы 5 и первый эндпоинт, читающий настоящие данные.

```python
# app/db/session.py — дополнение
from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession


async def get_db() -> AsyncIterator[AsyncSession]:
    async with session_factory() as session:
        yield session
        await session.commit()
```

**Листинг 7.18.** Зависимость `get_db` — тот же yield-паттерн из листинга 5.3, только с настоящей сессией. `async with` гарантирует закрытие при любом исходе; `commit()` после `yield` фиксирует изменения, которые сервис сделал в этом запросе.

```python
# app/api/requests.py
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models import MLRequest, RequestStatus, User

router = APIRouter(tags=["requests"])


@router.get("/requests/{request_uid}")
async def get_request(
    request_uid: uuid.UUID,
    user_id: int = Depends(get_current_user_id),   # из листинга 5.5
    db: AsyncSession = Depends(get_db),
) -> dict:
    stmt = select(MLRequest).where(
        MLRequest.request_uid == request_uid,
        MLRequest.user_id == user_id,
    )
    request = (await db.execute(stmt)).scalar_one_or_none()
    if request is None:
        raise HTTPException(status_code=404, detail="Request not found")
    return {
        "request_uid": str(request.request_uid),
        "status": request.status,
        "result": request.result,
    }
```

**Листинг 7.19.** Первый эндпоинт на настоящих данных. Смотри на фильтр: `user_id == user_id_из_токена` — пользователь не может читать чужие задачи, и это правило живёт в запросе, а не в отдельном if-е. Эндпоинт уже знает про статусы из листинга 7.7 — и когда в главе 12 Celery начнёт их менять, этот эндпоинт заработает без правок.

Симметричный эндпоинт — список задач пользователя с пагинацией из главы 3 и eager loading из раздела 7.8:

```python
@router.get("/requests")
async def list_requests(
    limit: int = 10,
    offset: int = 0,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
) -> dict:
    stmt = (
        select(MLRequest)
        .where(MLRequest.user_id == user_id)
        .order_by(MLRequest.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    items = (await db.execute(stmt)).scalars().all()
    return {
        "total": len(items),
        "limit": limit,
        "offset": offset,
        "items": [
            {"request_uid": str(r.request_uid), "status": r.status, "result": r.result}
            for r in items
        ],
    }
```

**Листинг 7.20.** Список задач. Это перевод листинга 3.9 (учебный CRUD на словаре) на настоящую базу — сравни: словарь не умел ни фильтров, ни сортировки, ни пережить перезапуск. Заметка на будущее: `total` здесь считается по отданной странице, а не по таблице — честный `total` требует второго `SELECT COUNT(*)`, и в главе 14, когда появится дашборд, мы решим, нужен ли он.

```mermaid
flowchart LR
    C["Client"] -->|"GET /requests/{uid}"| R["Router\napp/api/requests.py"]
    R -->|"Depends"| D1["get_current_user_id\n(ch. 11)"]
    R -->|"Depends"| D2["get_db\nyield AsyncSession"]
    D2 --> S["Service logic"]
    S -->|"await session.execute()"| P[("PostgreSQL\nvia asyncpg")]
    S -->|"response_model"| C
```

**Рис. 7.7.** Место темы в архитектуре: запрос через зависимости к базе. Смотри на рисунке 7.7, как связь с главой 5: `get_db` — та же yield-зависимость, что на рисунке 5.1, но теперь с настоящим `AsyncSession`; путь запроса из рисунка 5.4 обрёл базу на правом краю. В главе 8 база обретёт полную схему и репозитории.

Проверь себя: почему `get_db` делает `commit()` после `yield`, а не каждый сервис сам? По той же причине, что и в главе 5: дисциплина транзакции — в одном месте. Сервисы только изменяют объекты; фиксация — на границе запроса. Если понадобится «несколько транзакций в одном запросе» (биллинг с резервами, глава 8), сессию отдадут без авто-commit, и Unit of Work возьмёт управление на себя — это будет видно явно.

## Типичные ошибки

> [!warning] Типичные ошибки
> **«Обращаться к relationship в цикле без eager loading»** (раздел 7.8). N+1 незаметен локально и всплывает на проде; каскад SELECT в логах — его след. Подсказка eager loading — в запросе, а не после него.
>
> **«Обращаться к lazy-связи в async-коде»** (раздел 7.9). `user.requests` без `await` — это `MissingGreenlet`: ленивая загрузка не может исполниться в event loop. Загружай связи заранее или явно awaited-запросом.
>
> **«Одна сессия на всё приложение»** (раздел 7.6). Сессия не потокобезопасна, копит объекты, ломает изоляцию. Сессия — на запрос или на задачу, собирается зависимостью.
>
> **«Забыть rollback после IntegrityError»** (раздел 7.6). После исключения сессия в «сломанном» состоянии — следующий `commit()` спровоцирует `PendingRollbackError`. Правило: поймал `IntegrityError` — `rollback()` немедленно.

## Резюме

- ORM возвращает объекты вместо кортежей, параметризует значения (защита от инъекций), переиспользуется через репозитории; Core — для отчётов и массовых операций.
- Engine — пул соединений, один на приложение; Session — рабочая единица транзакции, одна на запрос или задачу.
- Стиль 2.0: `DeclarativeBase`, `Mapped[...]`, `mapped_column`; типы выводятся из аннотаций, mypy проверяет обращения к полям.
- `ForeignKey` + `relationship` + `back_populates` выражают 1:N и 1:1 (`uselist=False`); N:M — через ассоциативную таблицу.
- Unit of work: `add()` не отправляет данные — их отправляет `commit()`; `IntegrityError` требует немедленного rollback.
- N+1 — один запрос на список плюс запрос на каждый элемент; лечится `selectinload`/`joinedload` и виден в логах SQL.
- Async: `create_async_engine`, `AsyncSession`, `await session.execute()`; eager loading в async — требование корректности, а не оптимизация.
- `get_db` — yield-зависимость с сессией на запрос; первый настоящий эндпоинт `/requests/{request_uid}` читает данные с фильтром по владельцу.

> [!info] Состояние репозитория
> Глава 7 — модели и async-доступ.
>
> ```
> sentiment-app/
> ├── app/
> │   ├── main.py               # глава 5
> │   ├── api/
> │   │   ├── health.py         # листинг 5.16
> │   │   ├── requests.py       # листинг 7.19 — новый
> │   │   └── reviews.py        # главы 3–4
> │   ├── core/                 # глава 5
> │   ├── schemas/              # глава 4
> │   ├── models/
> │   │   ├── __init__.py       # реэкспорт моделей
> │   │   ├── base.py           # листинг 7.4
> │   │   ├── user.py           # листинги 7.6, 7.8
> │   │   └── ml_request.py     # листинг 7.7
> │   ├── services/             # пока пусто — логика переезжает в главе 8
> │   └── db/
> │       ├── __init__.py
> │       └── session.py        # листинги 7.3, 7.18
> ├── tests/
> │   ├── test_schemas.py       # глава 4
> │   └── test_crud.py          # из «Попробуй сам» (SQLite, echo)
> ├── docker-compose.local.yml  # глава 6
> ├── schema.sql                # глава 6 (уйдёт в главе 8)
> ├── .env.example
> ├── pyproject.toml            # + sqlalchemy, asyncpg
> └── poetry.lock
> ```
>
> `schema.sql` доживает последние две главы: в главе 8 таблицы переедут в модели и миграции Alembic, и SQL-файл уйдёт из репозитория.

## Контрольные вопросы

Ответь своими словами; если ответ «не собирается» — вернись к разделу.

1. Назови четыре причины ORM против «мы умеем SQL» и аргументы таблицы Core vs ORM (раздел 7.1)?
2. Чем ORM-стиль 2.0 отличается от старого `Column(...)` и что это даёт кроме эстетики (раздел 7.3)?
3. Что делают `ForeignKey`, `relationship` и `back_populates` по отдельности (раздел 7.5)?
4. Что такое unit of work и почему `session.add()` ничего не отправляет в базу (раздел 7.6)?
5. Что такое N+1, как его увидеть в логах и чем лечится (раздел 7.8)?
6. Почему в async-коде lazy-загрузка связи ломается с `MissingGreenlet` (раздел 7.9)?
7. Зачем FastAPI async-драйвер, если Celery-воркеры синхронные (раздел 7.9)?
8. Почему `commit()` в `get_db` — после `yield`, а не в сервисах (раздел 7.10)?

## Что дальше

Модели есть, но таблицы создаются `schema.sql` руками — схема не управляется версиями, а откат невозможен. В главе 8 мы передаём схему Alembic: миграции с автогенерацией и откатом, полная схема SentimentApp с балансами, платежами и транзакциями, паттерн Repository с `charge_credits` под `FOR UPDATE` из главы 6 — и сидирование тарифов.
