---
marp: true
html: true
size: "4:3"
paginate: true
math: katex
footer: "Лекция 3 · Реляционные БД и SQLAlchemy (async) · ИТМО"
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
  section.outline ol { columns: 2; column-gap: 60px; font-size: 1.05em; }
  footer {
    color: var(--beamer-blue);
    font-size: 16px;
  }
---

<!-- _class: lead -->

# Практикум по разработке ML-сервисов
## Лекция 3. Реляционные БД и SQLAlchemy (async)

Ян · ИТМО
Неделя 4 · Модуль М3

---

<!-- _class: outline -->

## План лекции

1. Почему асинхронная БД важна для FastAPI
2. asyncpg vs psycopg2
3. SQLAlchemy 2.0 async: сессии и запросы
4. Alembic: миграции и downgrade
5. Индексы: составные индексы и EXPLAIN
6. Транзакции и уровни изоляции
7. Консистентность биллинга: списание кредитов
8. Паттерн Repository
9. Схема БД курса и сидирование
10. Практика 3: модели данных

---

## Где мы на карте курса

| Неделя | Модуль | Артефакт | Статус |
|:-:|:-:|---|:-:|
| 1–2 | М0–М1 | PRD, skeleton, спека | сдан |
| 3 | М2 | модель + Predictor | сдан |
| **4** | **М3 · БД и ORM** | **схема + миграции + CRUD** | **сегодня** |
| 5 | М4 · auth | JWT-система | далее |

<div class="alert">БД — это память сервиса. Сегодня закладываем данные так, чтобы auth (М4), очередь (М5) и биллинг (М6) легли на них без переделок.</div>

---

## Спека модуля М3

<div class="block">
  <div class="title">Spec: М3 — Схема БД</div>
  <div class="body">Модели и их поля · индексы (включая `(user_id, created_at)` для MLRequest) · транзакции · edge cases (гонка списания, пустая БД, конфликт миграций) · acceptance criteria</div>
</div>

Режим: **руками**. Последний модуль перед «агент + ревью» — фундамент должен быть именно вашим.

---

<!-- _class: lead -->

# Часть 1
## Почему асинхронная БД

---

## Event loop: что делает FastAPI, пока ждёт

<div class="block">
  <div class="title">Однопоточность на async/await</div>
  <div class="body">FastAPI обрабатывает десятки запросов в одном процессе: пока один запрос «спит» в ожидании ответа, цикл событий обслуживает другие. Но это работает, только если <strong>все</strong> ожидания асинхронные.</div>
</div>

БД-запрос — самое частое ожидание. Синхронный драйвер = блокировка цикла.

---

## Синхронный драйвер: блокировка event loop

![Блокировка event loop](tikz/eventloop-blocking.svg)

Пока синхронный запрос к БД занимает 40 мс, **никакие другие запросы не обслуживаются**.

---

## Асинхронный драйвер: цикл живёт

![Асинхронный контур](tikz/eventloop-async.svg)

Тот же запрос 40 мс, но цикл обслуживает 50 параллельных запросов тем же процессом.

---

## asyncpg vs psycopg2

| Критерий | psycopg2 | asyncpg |
|---|:-:|:-:|
| API | синхронный | **асинхронный** |
| event loop | блокирует | освобождает |
| SQLAlchemy async | через run\_in\_thread | **нативно** |
| производительность | высокая | сопоставима/выше |
| зрелость | очень высокая | стабильная |

<div class="alert">Для FastAPI выбор: <code>postgresql+asyncpg://...</code> в DB\_URL. psycopg2 оставляем разве что для утилит-скриптов.</div>

---

## Пул соединений

<div class="block">
  <div class="title">Почему не «соединение на запрос»</div>
  <div class="body">Установка соединения с Postgres — 1–5 мс и слот сервера. Пул держит N готовых соединений и раздаёт их из очереди.</div>
</div>

```python
engine = create_async_engine(
    settings.db_url,
    pool_size=10,        # постоянных соединений
    max_overflow=20,     # временных при пике
    pool_pre_ping=True,  # проверять мёртвые
)
```

---

## Сколько соединений нужно

- Postgres по умолчанию: **max\_connections = 100**
- у нас: api (10–30) + celery-воркеры (10–20) + сервис-админ
- воркеры: `pool_size` меньше, они дольше держат сессию

<div class="alert">Перебор пула = «too many connections» при защите проекта. Правило: pool\_size × число процессов < max\_connections с запасом.

---

## Жизненный цикл соединения

<div class="mermaid">
flowchart LR
  P["запрос"] --> G["пул: выдать соединение"]
  G --> Q["очередь, если все заняты"]
  Q --> E["execute + commit"]
  E --> R["вернуть в пул<br/>(не закрыть!)"]
  style G fill:#1B50A0,color:#fff
  style R fill:#123A75,color:#fff
</div>

`pool_pre_ping` ловит соединения, умершие пока лежали в пуле (рестарт Postgres).</div>

---

## Измеряем выгоду, а не верим слайдам

<div class="example">
  <div class="title">Мини-эксперимент для практики</div>
  Эндпоинт делает 3 запроса к БД последовательно (по 15 мс). Замерьте ответ синхронного драйвера под 20 параллельными запросами и асинхронного. Разница на p95 — десятки раз.
</div>

Метрика попадёт в таблицу non-functional вашей спеки.

---

## Синхронный SQLAlchemy в async-приложении: костыль

```python
# если остался только sync-код: перекидываем в поток
result = await asyncio.to_thread(
    sync_engine.execute, stmt)
```

<div class="alert">Работает, но тратит поток и память на ожидание. В курсе — только чтобы осознать разницу; нормальный путь: <code>create_async_engine</code> + asyncpg.</div>

---

<!-- _class: quiz -->

**Проверка понимания 1**

1. Почему синхронный psycopg2 «убивает» FastAPI под нагрузкой?
2. Откуда берётся ошибка «too many connections» и как её спроектировать заранее?
3. Что такое pool\_pre\_ping и когда он экономит нервы?

---

<!-- _class: lead -->

# Часть 2
## SQLAlchemy 2.0 async

---

## Архитектура: слои SQLAlchemy

![Слои SQLAlchemy](tikz/sqla-layers.svg)

ORM — верхний слой удобства; Core остаётся ниже и доступен всегда.

---

## AsyncSession: жизнь одной сессии

```python
from sqlalchemy.ext.asyncio import (
    AsyncSession, async_sessionmaker, create_async_engine
)

engine = create_async_engine(settings.db_url, pool_size=10)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)

# FastAPI-зависимость
async def get_db():
    async with SessionLocal() as session:
        yield session
```

`expire_on_commit=False` — чтобы после commit объекты не перечитывались.

---

## Диаграмма слоёв по коду

<div class="cols">
<div>

**Что создаём один раз**
- `engine` — пул соединений
- `SessionLocal` — фабрика сессий

</div>
<div>

**Что создаём на запрос**
- сессия (`get_db`)
- транзакция (`begin`)
- репозитории поверх неё

</div>
</div>

Engine живёт с приложением; сессия — со смертью HTTP-запроса. Перепутали — либо утечка соединений, либо «Database is closed».

---

## select(): запрос вместо магии

```python
from sqlalchemy import select

stmt = select(MLRequest).where(
    MLRequest.user_id == user_id,
    MLRequest.status == "done",
).order_by(MLRequest.created_at.desc()).limit(20)

res = await db.execute(stmt)
rows = res.scalars().all()
```

<div class="alert">Всё явное: условия, порядок, лимит. Никаких «получить всё и отфильтровать в Python».</div>

---

## Ошибка новичков: await не там

```python
# НЕПРАВИЛЬНО
rows = db.execute(stmt)          # coroutine, не результат

# ПРАВИЛЬНО
res = await db.execute(stmt)
rows = res.scalars().all()
```

<div class="example"><div class="title">Мнемоника</div>Всё, что ходит в сеть (execute, commit, refresh, flush) — <strong>await</strong>. Всё локальное (scalars, first, all) — просто вызов.</div>

---

## Связи и ленивая загрузка: ловушка async

```python
req = (await db.execute(
    select(MLRequest).where(MLRequest.id == rid)
)).scalar_one()
req.user        # ← ленивый lazy load в async = ошибка!
```

В async нельзя лениво ходить по связям — нужно `selectinload`:

```python
stmt = select(MLRequest).options(
    selectinload(MLRequest.user)
)
```

---

## Паттерн «сессия на запрос»

<div class="mermaid">
flowchart TD
  R["HTTP-запрос"] --> D["deps.get_db:<br/>сессия открыта"]
  D --> H["обработчик:<br/>1–3 запроса к БД"]
  H --> C["commit (или rollback при ошибке)"]
  C --> Z["сессия закрыта"]
  style D fill:#1B50A0,color:#fff
  style C fill:#123A75,color:#fff
</div>

Одна сессия на один HTTP-запрос. Длиннее — держим транзакцию открытой зря; короче — умирает ленивая загрузка.

---

## Модели: типизированные колонки

```python
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import JSONB

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(
        String(255), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now())
```

`Mapped[str]` — это документация, валидация и подсказки IDE одновременно.

---

## update() и delete(): тоже await

```python
await db.execute(
    update(MLRequest)
    .where(MLRequest.id == rid)
    .values(status="done", result=payload))

await db.execute(
    delete(RefreshToken)
    .where(RefreshToken.expires_at < now))
```

Bulk-операции идут через Core, минуя объекты ORM — быстро и в одну транзакцию.

---

## flush, commit, rollback: три стадии

| Стадия | Что происходит |
|---|---|
| `flush()` | SQL уходит в БД, но транзакция не завершена |
| `commit()` | транзакция зафиксирована, изменения видны всем |
| `rollback()` | всё незакоммиченное откатывается |

`commit` вызывает flush автоматически. Явный flush нужен, чтобы получить id созданных строк до commit.

---

<!-- _class: lead -->

# Часть 3
## Alembic: миграции

---

## Зачем миграции, если можно «создать таблицы кодом»

<div class="cols">
<div>

**create_all()**
- работает один раз
- не умеет добавлять колонку к живой таблице
- чужой прод не обновит

</div>
<div>

**Alembic**
- история схемы: 0001, 0002, 0003...
- upgrade/downgrade — машинное направление
- автогенерация diff по моделям

</div>
</div>

В проде схема меняется часто. Миграция — код, который живёт в git.

---

## Инициализация Alembic

```bash
poetry add alembic
alembic init migrations
# в migrations/env.py — привязка к моделям:
from app.models import Base
target_metadata = Base.metadata
```

```python
# app/models.py
class Base(DeclarativeBase):
    pass
```

---

## Первая миграция: autogenerate

```bash
alembic revision --autogenerate -m "init schema"
# 0001_init_schema.py — diff между кодом и БД
alembic upgrade head
```

<div class="alert">Autogenerate — черновик, а не приговор: <strong>проверяйте</strong> сгенерированный diff руками. Он не знает о ваших переименованиях.</div>

---

## Что внутри миграции

```python
def upgrade():
    op.create_table(
        "ml_requests",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.ForeignKey("users.id")),
        sa.Column("status", sa.String, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True),
                  server_default=sa.func.now()),
    )
    op.create_index(
        "ix_mlreq_user_created",
        "ml_requests", ["user_id", sa.text("created_at DESC")],
    )

def downgrade():
    op.drop_table("ml_requests")
```

---

## Downgrade: почему обязательный

<div class="block">
  <div class="title">Практика 3 требует downgrade</div>
  <div class="body">`alembic downgrade -1` должен откатить миграцию без разрушения данных, которых не касается миграция. Проверка: upgrade → вставить строку → downgrade → upgrade → данные на месте.</div>
</div>

---

## Миграции и деплой (взгляд в М10)

```bash
# entrypoint.sh — перед стартом FastAPI
alembic upgrade head && \
  uvicorn app.main:app --host 0.0.0.0
```

Миграция выполняется **до** старта приложения: код не увидит полусхемы.

---

## Конфликт миграций: две ветки, две головы

<div class="example">
  <div class="title">Сценарий</div>
  Вы и сосед сделали autogenerate от одной точки → две «головы» 0002a и 0002b.
</div>

```bash
alembic heads        # видим две головы
alembic merge heads  # создаём 0003_merge
```

<div class="alert">Правило дисциплины: миграция идёт <strong>в одном PR</strong> с кодом, который её требует. Никогда не накапливаем «pending» миграции.</div>

---

<!-- _class: quiz -->

**Проверка понимания 2**

1. Что произойдёт в async-коде при ленивой загрузке связи и почему?
2. Чем `flush` отличается от `commit` и когда нужен именно flush?
3. Почему autogenerate нельзя применять без ревью?

---

<!-- _class: lead -->

# Часть 4
## Индексы

---

## Что делает индекс: таблица vs B-tree

![B-tree индекс](tikz/btree-index.svg)

Без индекса — полный скан всех строк. С индексом — спуск по дереву: O(log N).

---

## Составной индекс: наш главный случай

```sql
CREATE INDEX ix_mlreq_user_created
ON ml_requests (user_id, created_at DESC);
```

Зачем: экран «история моих запросов» = последние N запросов пользователя.

<div class="alert">Порядок колонок в составном индексе <strong>важен</strong>: индекс работает слева направо. `(user_id, created_at)` помогает фильтру по user\_id; обратный порядок — нет.</div>

---

## Проверка: EXPLAIN ANALYZE

```sql
EXPLAIN ANALYZE SELECT * FROM ml_requests
WHERE user_id = 42
ORDER BY created_at DESC LIMIT 20;
```

| Без индекса | С индексом |
|---|:-:|
| Seq Scan, cost ≈ 1200 | Index Scan, cost ≈ 12 |
| строки: 1 000 000 | строки: 20 |

Разница — **три порядка**. Такие цифры кладём в спеку.

---

## Пагинация: limit/offset против keyset

```sql
-- offset: смещение растёт со страницами
SELECT * FROM ml_requests
WHERE user_id = 42
ORDER BY created_at DESC LIMIT 20 OFFSET 10000;

-- keyset: «следующие после этой даты»
SELECT * FROM ml_requests
WHERE user_id = 42 AND created_at < :cursor
ORDER BY created_at DESC LIMIT 20;
```

<div class="alert">offset читает и выбрасывает 10 000 строк. Keyset работает одинаково быстро на любой странице — и наш составной индекс его идеально обслуживает.</div>

---

## JSONB: когда input\_data в нём нуждается

| Задача | Колонка | Индекс |
|---|:-:|:-:|
| сохранить вход/результат запроса | JSONB | не нужен |
| фильтровать «по содержимому JSON» | JSONB | GIN |
| строгий контракт полей | Pydantic-схема | — |

<div class="example"><div class="title">Правило</div>JSONB хранит «содержимое» запроса и результата. Поля, по которым <strong>ищем и фильтруем</strong>, — отдельные колонки: status, user\_id, credits\_charged.</div>

---

## Цена индексов

| Выгода | Цена |
|---|---|
| быстрый SELECT по колонке | замедленный INSERT/UPDATE |
| сортировка «бесплатна» | место на диске |
| уникальность | лоченые вставки |

<div class="example"><div class="title">Правило</div>Индекс создаём под <strong>конкретный запрос</strong> из спеки, а не «на всякий случай». Каждый индекс — решение с обоснованием.</div>

---

## Индексы в модели SQLAlchemy

```python
class MLRequest(Base):
    __tablename__ = "ml_requests"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    status: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        Index("ix_mlreq_user_created",
              "user_id", created_at.desc()),
    )
```

---

<!-- _class: lead -->

# Часть 5
## Транзакции и консистентность

---

## ACID в одном абзаце

<div class="block">
  <div class="title">Гарантии транзакции</div>
  <div class="body"><strong>A</strong>томарность — «всё или ничего» · <strong>C</strong>онсистентность — инварианты не нарушаются · <strong>I</strong>золяция — параллельные транзакции не видят чужих половинок · <strong>D</strong>олговечность — commit переживает падение.</div>
</div>

Биллинг — область, где каждая буква проверяется деньгами.

---

## async with session.begin()

```python
async with SessionLocal() as session:
    async with session.begin():
        session.add(new_request)
        await credit_repo.charge(user_id, 10)
    # commit внутри begin() при выходе без исключений
```

Транзакция — контекстный менеджер: ошибка в середине откатывает всё.

---

## Уровни изоляции: зачем READ COMMITTED

| Уровень | Аномалия, которую допускает |
|---|---|
| READ UNCOMMITTED | чужие незакоммиченные данные |
| **READ COMMITTED** | повторное чтение может увидеть другой результат |
| REPEATABLE READ | фантомные вставки |
| SERIALIZABLE | ничего, но дороже |

<div class="alert">PostgreSQL по умолчанию READ COMMITTED — для нас достаточно при условии, что <strong>критичные операции атомарны в SQL</strong> (см. далее).</div>

---

## Гонка «проверка-списание»: постановка задачи

![Гонка](tikz/check-then-debit-race.svg)

Две параллельные задачи читают один баланс и обе списывают — минус 2 кредита при одном.

---

## Наивное решение и почему оно ломается

```python
# НАИВНО: два шага
bal = (await db.execute(
    select(CreditBalance).where(CreditBalance.user_id == uid)
)).scalar_one()
if bal.balance >= cost:            # ← окно между чтением и записью
    bal.balance -= cost            # ← потерянный update
```

Между чтением и записью второй воркер успевает сделать то же самое.

---

## Правильное решение: атомарный UPDATE

```python
result = await db.execute(
    update(CreditBalance)
    .where(CreditBalance.user_id == uid,
           CreditBalance.balance >= cost)   # условие внутри SQL
    .values(balance=CreditBalance.balance - cost)
    .returning(CreditBalance.balance)
)
if result.rowcount == 0:
    raise NotEnoughCreditsError()   # условие не выполнилось
```

Проверка и списание — **один оператор**. Гонки нет в принципе.

---

## Запасной вариант: блокировка строки

```python
stmt = select(CreditBalance).where(
    CreditBalance.user_id == uid
).with_for_update()                 # SELECT ... FOR UPDATE

bal = (await db.execute(stmt)).scalar_one()
```

Вторая транзакция ждёт первую. Просто, но сериализует нагрузку — годится для старта, атомарный UPDATE — предпочтительный паттерн.

---

## Списание + создание запроса: одна транзакция

<div class="mermaid">
sequenceDiagram
  participant W as Worker
  participant DB as PostgreSQL
  W->>DB: BEGIN
  W->>DB: UPDATE balance = balance - 10<br/>WHERE balance >= 10
  alt rowcount = 0
    DB-->>W: нет денег
    W->>DB: ROLLBACK
  else ок
    W->>DB: INSERT ml_requests(...)
    W->>DB: INSERT credit_transactions(...)
    W->>DB: COMMIT
  end
</div>

Либо списано и записан запрос, либо ничего. Именно этот флоу — acceptance criteria М3.

---

## Возврат кредитов: тоже транзакция

```python
async def refund_credits(session, user_id, amount, reason):
    async with session.begin():
        await session.execute(
            update(CreditBalance)
            .where(CreditBalance.user_id == user_id)
            .values(balance=CreditBalance.balance + amount))
        session.add(CreditTransaction(
            user_id=user_id, amount=amount,
            reason=reason))         # "+ML failed refund"
```

Каждое движение денег — строка в журнале. Без журнала аудит невозможен.

---

## Инвариант баланса: как его проверить тестом

```python
async def test_balance_invariant(db, uid):
    for _ in range(50):
        await random_charge_or_refund(uid)

    # баланс никогда не отрицательный,
    # и сумма журнала = текущий баланс
    assert await balance(uid) >= 0
    assert await journal_sum(uid) == await balance(uid)
```

Инвариант «журнал = баланс» — сильнейший тест корректности биллинга, покрывающий все сценарии разом.

---

<!-- _class: quiz -->

**Проверка понимания 3**

1. Почему «прочитать баланс в Python, потом записать» ломается под параллельностью?
2. Что изменится, если убрать условие `balance >= cost` из UPDATE?
3. Почему возврат кредитов обязан писать в журнал транзакций?

---

<!-- _class: lead -->

# Часть 6
## Паттерн Repository

---

## Зачем репозиторий, если есть SQLAlchemy

<div class="cols">
<div>

**Без репозитория**
- SQL-запросы размазаны по эндпоинтам
- бизнес-правила дублируются
- тесты требуют настоящую БД везде

</div>
<div>

**С репозиторием**
- один модуль владеет таблицей
- правила в одном месте
- подменяется мок-объектом в тестах

</div>
</div>

Это паттерн границ модулей из Лекции 1, применённый к данным.

---

## Слои: endpoint → service → repository

<div class="mermaid">
flowchart TD
  E["эндпоинт FastAPI<br/>валидация Pydantic, HTTP-коды"] --> S["сервисный слой<br/>бизнес-правила: тарифы, лимиты"]
  S --> R["репозиторий<br/>SQL и транзакции"]
  R --> D[("PostgreSQL")]
  style E fill:#1B50A0,color:#fff
  style R fill:#123A75,color:#fff
</div>

HTTP-коды не просачиваются в репозиторий; SQL не просачивается в эндпоинт.

---

## Базовый репозиторий

```python
class CreditRepository:
    def __init__(self, session: AsyncSession):
        self._s = session

    async def get(self, user_id: int) -> CreditBalance:
        res = await self._s.execute(
            select(CreditBalance)
            .where(CreditBalance.user_id == user_id))
        return res.scalar_one()

    async def charge(self, user_id: int, cost: int) -> None:
        ...  # атомарный UPDATE из прошлой части

    async def refund(self, user_id: int, amount: int,
                     reason: str) -> None: ...
```

---

## UserRepository: аналогично

```python
class UserRepository:
    async def get_by_email(self, email: str) -> User | None: ...
    async def create(self, email: str) -> User: ...
    async def exists(self, user_id: int) -> bool: ...
```

Правило М1 в действии: `billing` **не** делает `select(User)` — он зовёт `UserRepository`. Чужие таблицы недоступны.

---

## Репозиторий в тестах: подмена

```python
class FakeCreditRepository:
    def __init__(self): self.charged = 0
    async def charge(self, uid, cost): self.charged += cost

# фикстура pytest
@pytest.fixture
def credit_repo():
    return FakeCreditRepository()

# тест эндпоинта без БД: репозиторий фейковый
```

Логика тарифов и лимитов проверяется **без PostgreSQL**; гонка — отдельным тестом с реальной БД.

---

## Что репозиторий НЕ делает

<div class="alert">
- не принимает HTTP-объекты (Request/Response) — только типы домена
- не знает о тарифах и ценах — это решение модуля billing
- не коммитит чужие транзакции: <code>begin()</code> — снаружи, у сервисного слоя
</div>

---

<!-- _class: lead -->

# Часть 7
## Схема БД курса

---

## ER-диаграмма: 5 таблиц

<div class="mermaid">
erDiagram
  USERS ||--|| CREDIT_BALANCE : has
  USERS ||--o{ ML_REQUEST : makes
  USERS ||--o{ PAYMENT : pays
  SUBSCRIPTION_PLAN ||--o{ USERS : priced-in
  USERS ||--o{ CREDIT_TRANSACTION : logged
  USERS { int id PK
          varchar email
          datetime created_at }
  CREDIT_BALANCE { int user_id FK
                   int balance
                   int reserved_credits }
  SUBSCRIPTION_PLAN { int id PK
                      varchar name
                      int credits_per_month
                      int price_rub }
  ML_REQUEST { int id PK
               int user_id FK
               varchar status
               jsonb input_data
               jsonb result
               int credits_charged }
  PAYMENT { int id PK
            int user_id FK
            int amount
            varchar status
            varchar yookassa_payment_id }
</div>

Поля авторизации (hashed\_password, role) добавим в М4 — сейчас не создаём.

---

## Constraints: сводка схемы

| Таблица | Ограничение | Зачем |
|---|:-:|---|
| User | unique(email) | два одинаковых логина |
| CreditBalance | FK → User + unique(user\_id) | один баланс на человека |
| CreditBalance | check(balance >= 0) | защита от отрицательного |
| MLRequest | FK → User, status in (4 значения) | корректная история |
| Payment | yookassa\_payment\_id unique | идемпотентность вебхуков (М6) |

Ограничения — часть спеки модуля М3, проверяются тестом на миграцию.

---

## Статусная модель MLRequest

<div class="mermaid">
flowchart LR
  P["pending"] --> PR["processing"]
  PR --> D["done"]
  PR --> F["failed"]
  F -.->|"refund кредитов"| D2["деньги возвращены"]
  style PR fill:#1B50A0,color:#fff
  style D fill:#123A75,color:#fff
</div>

Статус — строка с набором допустимых значений; проверяем на входе через Pydantic.

---

## Поля, которые приходят из брифа

| Таблица | Обязательные поля | Комментарий |
|---|---|---|
| User | id, email, created\_at | auth-поля — в М4 |
| CreditBalance | user\_id, balance, reserved\_credits | reserved — для очереди |
| SubscriptionPlan | id, name, credits\_per\_month, price\_rub | Free: 100, Pro: 1000 |
| MLRequest | id, user\_id, status, input\_data, result, credits\_charged | input/result — JSONB |
| Payment | id, user\_id, amount, status, yookassa\_payment\_id | платежи М6 |

---

## reserved_credits: зачем отдельное поле

<div class="block">
  <div class="title">Резерв под запущенную задачу</div>
  <div class="body">Задача отправилась в очередь — кредиты списывать рано (инференс ещё не сделан), а запретить параллельные запуски надо. Поэтому: резерв <code>reserved_credits</code> растёт при отправке, списание происходит при успехе, снятие резерва — при ошибке.</div>
</div>

---

## Сидирование: seed.py

```python
PLANS = [
    SubscriptionPlan(name="Free",
                     credits_per_month=100, price_rub=0),
    SubscriptionPlan(name="Pro",
                     credits_per_month=1000, price_rub=499),
]

async def seed():
    async with SessionLocal() as s:
        async with s.begin():
            for p in PLANS:
                s.add(p)
```

`python -m app.seed` после миграций. Идемпотентно: повторный запуск не дублирует.

---

## created_at и временные зоны

```python
created_at: Mapped[datetime] = mapped_column(
    DateTime(timezone=True),            # timestamptz в PG
    server_default=func.now())
```

<div class="alert">Всё время храним с зоной (timestamptz). Наивный <code>datetime</code> в биллинге — источник багов «почему дедлайн на 3 часа позже».</div>

---

## Уникальность и целостность на уровне БД

| Правило | Где живёт |
|---|:-:|
| email уникален | `unique=True` + индекс |
| user\_id существует | ForeignKey |
| balance >= 0 | CheckConstraint |
| status из списка | проверка Pydantic + константы кода |

```python
__table_args__ = (
    CheckConstraint("balance >= 0", name="ck_balance_nonneg"),
)
```

Контроль в БД — последняя линия обороны: он сработает, даже если все слои выше ошиблись.

---

<!-- _class: lead -->

# Часть 8
## Практика 3

---

## Практика 3: что делаем

<div class="block">
  <div class="title">Задание недели</div>
  <div class="body">
  1) модели: User, CreditBalance, SubscriptionPlan, MLRequest, Payment ·
  2) Alembic: init, autogenerate, upgrade, downgrade ·
  3) репозитории: UserRepository, CreditRepository (charge/refund) ·
  4) составной индекс `(user_id, created_at DESC)` ·
  5) seed.py: планы Free и Pro ·
  6) тесты: атомарное списание, гонка двух воркеров.
  </div>
</div>

Режим: **руками**.

---

## Мини-мост в М5: как очередь ляжет на эти таблицы

<div class="mermaid">
sequenceDiagram
  participant A as API /ml/submit
  participant R as CreditRepository
  participant Q as Celery
  A->>R: резерв 10 кредитов<br/>(reserved_credits += 10)
  A->>Q: задача process_ml_request
  Q-->>A: task_id
  Note over Q: worker берёт задачу (М5)
  Q->>R: списание резерва при успехе /<br/>возврат при ошибке (refund)
</div>

Поля `reserved_credits` и статусная модель MLRequest, созданные сегодня — ровно то, чего ждёт Celery в М5.

---

## Критерии приёмки практики 3

| # | Критерий | Проверка |
|:-:|---|---|
| 1 | 5 таблиц созданы миграцией 0001 | alembic upgrade head |
| 2 | downgrade -1 работает без потери чужих данных | ручной прогон |
| 3 | charge\_credits атомарен: 2 параллельных вызова = 1 списание | тест-гонка |
| 4 | история: индекс виден в EXPLAIN | EXPLAIN в PR-описании |
| 5 | seed идемпотентен | повторный запуск |
| 6 | репозитории изолируют таблицы | import-linter / ревью |

---

## Тест гонки: как заставить две транзакции столкнуться

```python
async def test_charge_race(db):
    # два «воркера» одновременно списывают по 10 из 15
    await asyncio.gather(
        credit_repo.charge(session, uid, 10),
        credit_repo.charge(session, uid, 10),
    )
    # ровно одно должно пройти, второе — NotEnoughCredits
    assert await balance(session, uid) == 5
```

---

## Тест-БД: отдельный контур

```python
@pytest.fixture
async def test_db():
    engine = create_async_engine("postgresql+asyncpg://.../test")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
```

Тесты идут против `test`-базы в том же compose.local — никакого доступа к данным разработки.

---

## Типичные ошибки недели

1. `expire_on_commit=True` в зависимостях → ленивые перечитывания после commit
2. индекс «(created\_at, user\_id)» вместо «(user\_id, created\_at)» → не работает для истории
3. списание двумя запросами → гонка, отрицательный баланс
4. автогенерация без ревью → колонки-призраки
5. тесты против живой прод-БД → где-то есть отдельный test-контур

---

## Итоги лекции

<div class="block">
  <div class="title">Что вы теперь умеете</div>
  <div class="body">
  - объяснять, почему async-драйвер необходим FastAPI
  - работать с AsyncSession: select, flush, commit, rollback
  - вести схему через Alembic с осмысленным downgrade
  - проектировать индексы под конкретные запросы и проверять EXPLAIN'ом
  - писать атомарные денежные операции и репозитории
  </div>
</div>

---

## Анонс лекции 4

<div class="block">
  <div class="title">М4: Пользователи и JWT-аутентификация</div>
  <div class="body">JWT-структура (header, payload, signature) · access 15 мин vs refresh 7 дней · bcrypt-хеши · OAuth2 Password Bearer · роли free/pro/admin и `require_role` · защита от rate limiting логина. С М4 включается режим «агент + ревью»: спека ваша, код генерирует агент.</div>
</div>

**К следующей паре:** 5 таблиц, миграции, репозитории с тестом гонки.

---

<!-- _class: quiz -->

## Финальный квиз

<div class="quiz">1. Воркер A прочитал баланс 15 и собирается списать 10. В это же время воркер B списывает 10 и успевает раньше. Что произойдёт в наивной реализации и как ваша схема это предотвращает?<br><br>2. Почему составной индекс `(created_at, user_id)` не спасёт экран «история пользователя»?<br><br>3. Найдите в схеме место, где М4 (auth) изменит существующие таблицы. Как миграция 0002 не сломает данные 0001?</div>

---

<!-- _class: lead -->

# Спасибо
## Вопросы?

*«Схема данных — это договор, который сервис заключает со своим будущим.»*

**К следующей паре:** модели + миграции + репозитории.

<script src="https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.min.js"></script>
<script>mermaid.initialize({startOnLoad: true, theme: "default"});</script>
