---
title: Глава 15. Тестирование пирамида, фикстуры, моки
---


# Глава 15. Тестирование: пирамида, фикстуры, моки

> *«Биллинг без тестов — это биллинг, который однажды спишет дважды. Вопрос не «если», а «в какой чёрную пятницу».»*
>
> До этой главы всё проверялось руками: ты нажимал кнопки в Swagger, отправлял `curl`, смотрел в базу. Так можно собрать MVP, но нельзя поддерживать продукт: каждое изменение в списании кредитов или вебхуке требует повторного ручного прогона, а человек забывает. В этой главе мы построим пирамиду тестов — от быстрых юнит-тестов цены до E2E-сценария «логин → задача → результат» — и научимся тестировать то, что дороже всего: деньги и асинхронность.

**В этой главе:**

- поймёшь, зачем тесты SaaS-сервису и что тестировать в первую очередь;
- освоишь pytest: `assert`, параметризация, фикстуры;
- научишься тестировать FastAPI асинхронно через `httpx.AsyncClient`;
- поднимешь тестовую БД с миграциями и откатом транзакций;
- соберёшь `conftest.py` с фикстурами `async_client`, `db_session`, `auth_headers`;
- замокаешь платёжный шлюз и проверишь вебхук без сети;
- сгенерируешь данные через Factory Boy;
- напишешь тесты auth, billing и ML — по одному полному образцу;
- настроишь покрытие > 70% и поймёшь, почему 100% — плохая цель.

## 15.1. Зачем тесты в SaaS

Тест — это исполняемая спецификация. Он фиксирует не «как написано», а «что должно быть верно»: «повторный вебхук не начисляет кредиты дважды», «пользователь без баланса получает 402», «чужой `task_id` возвращает 404». Когда через полгода кто-то (возможно, ты) поменяет `charge_credits`, тест скажет, что именно сломалось, — до того, как это увидит пользователь.

В SaaS цена регрессии неодинакова. Опечатка в тексте — копейки. Ошибка в списании — деньги, тикеты и доверие. Ошибка в вебхуке — «оплатил, но кредитов нет» — деньги и репутация одновременно. Поэтому порядок такой: сначала тестируем **деньги и доступ**, потом **ML-контракт**, потом всё остальное. Пирамида тестов отражает не важность, а стоимость и скорость: внизу много быстрых юнит-тестов, наверху мало медленных E2E.

```mermaid
flowchart TB
    E2E["E2E: 5–10 тестов<br/>логин → submit → результат<br/>медленно, реальная БД"]
    INT["Интеграционные: 30–50<br/>эндпоинт + БД + моки<br/>средне"]
    UNIT["Юнит: 100+<br/>цены, валидация, политики<br/>миллисекунды"]
    E2E --- INT --- UNIT
    style E2E fill:#f9d5d5,stroke:#b33
    style INT fill:#fdebc8,stroke:#b8860b
    style UNIT fill:#d7eed7,stroke:#2e7d32
```

**Рис. 15.1.** Пирамида тестов SentimentApp. На рисунке 15.1 видно, что чем выше уровень, тем меньше тестов и тем дороже каждый: E2E поднимает приложение, БД и часто очередь, а юнит-тест цены — это чистая функция без инфраструктуры. Перевёрнутая пирамида («много E2E, мало юнитов») — классическая ошибка: тесты медленные, флаки, и их перестают запускать.

Что тестировать в первую очередь, если времени мало? Четыре вещи: **расчёт цены** (юнит), **списание и возврат кредитов** (интеграционный), **идемпотентность вебхука** (интеграционный), **доступ** (401/403/404 на чужие данные). Всё остальное — после. ML-модель тестируется отдельно и иначе: не «правильный ли ответ на конкретный текст», а «форма ответа, диапазон вероятностей, сумма вероятностей = 1».

## 15.2. pytest с нуля

pytest — стандарт тестирования в Python. Тест — функция с префиксом `test_`, проверка — `assert`. Запуск: `pytest`. Никаких `unittest.TestCase` и `self.assertEqual`, если не нужен legacy.

```bash
poetry add --group dev pytest pytest-asyncio pytest-cov respx factory-boy
```

```python
# tests/test_pricing.py
from decimal import Decimal

import pytest

from app.services.pricing import quote_rows


def test_quote_single_row():
    assert quote_rows(1) == Decimal("1.00")


@pytest.mark.parametrize(
    ("rows", "expected"),
    [(1, "1"), (100, "100"), (5000, "5000"), (0, "1")],
)
def test_quote_rows_parametrized(rows: int, expected: str):
    assert quote_rows(rows) == Decimal(expected)
```

**Листинг 15.1.** Первые тесты. `parametrize` — способ проверить таблицу случаев одной функцией: pytest подставит каждую пару и покажет, какой именно кейс упал. Обрати внимание на `rows=0`: `quote_rows` возвращает минимум 1 кредит — это продуктовое правило, и тест его фиксирует. `Decimal("1.00") == Decimal("1")` — `True`: `Decimal` сравнивает значение, а не строку, поэтому тест не зависит от масштаба.

Фикстура — функция, которая готовит данные и передаётся в тест по имени. Она может быть простой (словарь) или тяжёлой (поднятая БД), и pytest управляет её жизненным циклом через `scope`.

```python
# tests/test_pricing.py — фикстура
@pytest.fixture
def starter_package():
    from app.models import CreditPackage

    return CreditPackage(id=1, code="starter", credits=100, price=Decimal("50"))


def test_quote_package_with_promo(starter_package):
    from app.models.marketing import PromoCode, PromoKind
    from app.services.pricing import quote_package

    promo = PromoCode(code="WELCOME", kind=PromoKind.AMOUNT, value=Decimal("10"))
    quote = quote_package(starter_package, promo=promo)
    assert quote.total == Decimal("40.00")
    assert quote.discount == Decimal("10.00")
    assert quote.applied == ["promo:WELCOME"]
```

**Листинг 15.2.** Фикстура и тест скидки. Фикстура возвращает объект, не сохраняя его в БД: `quote_package` — чистая функция, ей достаточно модели в памяти. Это самый дешёвый и самый ценный тип теста: бизнес-правило проверяется без Postgres, Redis и FastAPI.

Про область видимости фикстур стоит сказать отдельно, потому что это главный источник «медленно» и «флаки». `scope="function"` (по умолчанию) создаёт фикстуру заново на каждый тест — правильный выбор для данных. `scope="session"` создаёт один раз на весь прогон — правильный для движка БД и схемы. `scope="module"` — компромисс для тяжёлых ресурсов, которые нельзя шарить между тестами, но можно между группой. Ошибка новичка — сделать `db_session` session-scope «для скорости»: тесты начинают видеть данные друг друга, и отладка превращается в археологию. Ошибка в обратную сторону — создавать движок на каждый тест: прогон растягивается на минуты, и тесты перестают запускать локально.

Слои `conftest.py` — ещё один приём, который экономит время в большом проекте. Корневой `tests/conftest.py` содержит инфраструктуру (движок, клиент, auth); `tests/api/conftest.py` — фикстуры конкретного слоя; `tests/unit/conftest.py` — ничего, потому что юнитам инфраструктура не нужна. Pytest собирает фикстуры по цепочке вверх, поэтому тест видит только то, что объявлено в его директории и выше. Это позволяет держать быстрые юнит-тесты действительно быстрыми: они не поднимают БД, даже если в корневом `conftest` она описана, — фикстура создаётся лениво, только если тест её запросил.

> [!warning] Типичные ошибки
> **1. Тесты, зависящие от порядка запуска.** Симптом: по отдельности зелёные, вместе — падают; или проходят при повторном запуске. Причина: общая БД без изоляции, глобальное состояние, `session_state`-подобные синглтоны. Лекарство: каждый тест получает своё окружение (транзакция с откатом или `TRUNCATE`), никаких «предыдущий тест уже создал пользователя».
> **2. `assert` на исключение без контекста.** `with pytest.raises(Exception)` ловит всё, включая опечатку в тесте. Указывай конкретный класс и, где важно, `match=` по сообщению.
> **3. Тест, который проверяет реализацию, а не поведение.** Симптом: рефакторинг без изменения поведения ломает десять тестов. Причина: проверки вида «вызван ли метод X». Лекарство: проверяй результат (баланс, статус, ответ API), а моки — только на границах (шлюз, Telegram).

## 15.3. Асинхронные тесты FastAPI

FastAPI-приложение асинхронное, значит, и клиент должен быть асинхронным. `httpx.AsyncClient` с `ASGITransport` обращается к приложению **в процессе**, без реального сокета и без `uvicorn`: быстро, детерминированно и с полноценным ASGI-стеком (middleware, зависимости, обработчики исключений).

```python
# tests/conftest.py — приложение и клиент
import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.fixture
async def async_client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
```

**Листинг 15.3.** Асинхронный клиент. `base_url="http://test"` обязателен: httpx требует абсолютный URL, даже если сеть не используется. Клиент создаётся на тест, а не глобально, — иначе состояние соединений перетекает между тестами.

Первый тест — `/health` из главы 3. Он кажется тривиальным, но проверяет главное: приложение импортируется, роутеры подключены, зависимости резолвятся. Если этот тест падает, остальные можно не запускать.

```python
# tests/test_health.py
import pytest


@pytest.mark.asyncio
async def test_health_ok(async_client):
    response = await async_client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
```

**Листинг 15.4.** Первый тест эндпоинта. `@pytest.mark.asyncio` включает плагин `pytest-asyncio`; в `pyproject.toml` стоит `asyncio_mode = "auto"`, и тогда маркер не нужен — но явный маркер понятнее в книге.

Тестовая БД — отдельная. Не «та же база, но аккуратно»: тесты должны иметь право удалять всё. Два подхода. Первый — `Base.metadata.create_all()` на старте: быстро, но не проверяет миграции. Второй — `alembic upgrade head` на тестовой базе: медленнее, зато ловит ошибки миграций, которые иначе всплывут в проде. Для SentimentApp делаем оба: схему для большинства тестов поднимаем через `create_all` (скорость), а миграции проверяем отдельным тестом `test_migrations.py` (корректность).

```python
# tests/test_migrations.py
import os
import subprocess


def test_migrations_upgrade_and_downgrade(test_database_url):
    env = {**os.environ, "DATABASE_URL": test_database_url}
    subprocess.run(["alembic", "upgrade", "head"], check=True, env=env)
    subprocess.run(["alembic", "downgrade", "base"], check=True, env=env)
```

**Листинг 15.5.** Тест миграций. Он медленный (десятки секунд), поэтому помечается `@pytest.mark.slow` и не гоняется на каждом сохранении файла, но обязательно входит в CI (глава 19). `downgrade base` проверяет, что откат существует и не падает, — это та самая страховка, которой не хватает в девяти проектах из десяти.

Какая база должна быть тестовой? Отдельная — и это не обсуждается. Варианты: локальный PostgreSQL в Docker (`docker run -p 5433:5432 postgres:16`), сервисный контейнер в CI (глава 19) или временная база, создаваемая на прогон. Последнее удобно, но медленно; для SentimentApp хватает одного `sentiment_test`, который чистится между тестами. Главное — **никогда** не указывать на dev-базу: тест, который удаляет таблицы, не должен иметь шанса дотянуться до данных, которые тебе дороги. Проверка простая: `test_database_url` приходит из env и обязана содержать `_test`; если нет — фикстура падает с понятным сообщением, а не запускается.

SQLite для тестов FastAPI — соблазн, который стоит отвергнуть. Он быстрее и не требует Docker, но не поддерживает `FOR UPDATE`, `JSONB`, `ENUM` в том же виде и ведёт себя иначе с транзакциями. Тесты на SQLite проверяют код, который в проде работает с PostgreSQL, — и пропускают именно те ошибки (блокировки, типы, каскады), которые дороже всего. Правило: тестовая БД той же породы, что прод.

`pytest-asyncio` требует аккуратности с event loop: в старых версиях приходилось объявлять `event_loop` вручную, в новых достаточно `asyncio_mode = "auto"` и `asyncio_default_fixture_loop_scope = "session"`. Если видишь ошибку «attached to a different loop» — почти всегда это фикстура, создавшая движок в одном loop, а использующая в другом. Лечение: один loop на сессию и движок, созданный внутри него.

## 15.4. conftest.py

`conftest.py` — место общих фикстур. Наша задача: дать каждому тесту **изолированную транзакцию**, которая откатывается в конце, и при этом позволить приложению делать `commit()` так, как оно делает в проде.

Приём — вложенная транзакция с savepoint. Внешняя транзакция открывается на соединении; `AsyncSession` привязывается к этому соединению с `join_transaction_mode="create_savepoint"`. Когда эндпоинт вызывает `commit()`, SQLAlchemy освобождает savepoint, но внешняя транзакция остаётся; в конце фикстура делает `rollback()` — и база возвращается в исходное состояние.

```python
# tests/conftest.py — БД и переопределение зависимости
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.db.session import get_db
from app.main import app
from app.models.base import Base


@pytest.fixture(scope="session")
def event_loop():
    import asyncio

    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="session")
async def engine(test_database_url):
    engine = create_async_engine(test_database_url, poolclass=NullPool)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest.fixture
async def db_session(engine):
    async with engine.connect() as connection:
        transaction = await connection.begin()
        session = AsyncSession(
            bind=connection,
            expire_on_commit=False,
            join_transaction_mode="create_savepoint",
        )
        try:
            yield session
        finally:
            await session.close()
            await transaction.rollback()


@pytest.fixture
async def client_with_db(db_session):
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()
```

**Листинг 15.6.** `tests/conftest.py`: движок, сессия, клиент. Разберём ключевые строки. `Base.metadata.drop_all` перед `create_all` — тестовая база всегда начинается с чистого листа, даже если предыдущий прогон упал. `join_transaction_mode="create_savepoint"` — то самое волшебство: `commit()` внутри эндпоинта не фиксирует данные навсегда. `dependency_overrides[get_db]` подменяет зависимость из главы 5 — приложение не знает, что работает с тестовой сессией. `clear()` в конце обязателен: иначе override протечёт в следующий тест.

Есть тонкость с областью видимости: `engine` — `session`-scope (создаём схему один раз), `db_session` — function-scope (своя транзакция на тест). Если сделать движок function-scope, каждый тест будет пересоздавать схему и прогон превратится в минуты. Если сделать сессию session-scope, тесты начнут видеть данные друг друга. Разделение — не оптимизация, а условие изоляции.

> [!tip] Попробуй сам
> Напиши тест, который создаёт пользователя, коммитит и проверяет, что он есть в `db_session`. Затем в соседнем тесте проверь, что пользователей ноль. Если второй тест видит первого — значит, транзакция не откатилась; найди, где потерялся `rollback`. Это упражнение быстрее любых объяснений показывает, почему `join_transaction_mode` важен.

## 15.5. Моки внешних API

Платёжный шлюз — сеть, деньги и чужая доступность. В тестах его быть не должно: тест обязан работать без интернета и без тестового магазина. Мок на границе `PaymentGateway` — правильная точка: биллинг тестируется целиком, а HTTP подменяется.

Два уровня моков. Первый — **подмена зависимости**: фейковый gateway, который возвращает заранее заданный ответ. Второй — **перехват HTTP** через `respx`, когда хочется проверить сам клиент (заголовки, тело запроса). Для большинства тестов достаточно первого; для `YooKassaGateway` — второй.

```python
# tests/conftest.py — фейковый шлюз
from decimal import Decimal


class FakeGateway:
    def __init__(self) -> None:
        self.created: list[dict] = []
        self.status = "pending"

    async def create_payment(self, *, amount: Decimal, description: str,
                             return_url: str, metadata: dict,
                             idempotence_key: str) -> dict:
        self.created.append({"amount": amount, "metadata": metadata})
        return {
            "id": f"yk-{len(self.created)}",
            "status": "pending",
            "confirmation": {"confirmation_url": "https://pay.test/1"},
        }

    async def fetch_payment(self, payment_id: str) -> dict:
        return {
            "id": payment_id,
            "status": self.status,
            "amount": {"value": "50.00", "currency": "RUB"},
            "metadata": {"package_id": "1", "user_id": "1"},
        }


@pytest.fixture
def fake_gateway():
    return FakeGateway()
```

**Листинг 15.7.** Фейковый шлюз. Он записывает созданные платежи (`created`) — это позволяет проверить, что сумма и метаданные ушли правильные, не разбирая HTTP. `fetch_payment` отдаёт статус, который тест может переключить: `fake_gateway.status = "succeeded"` — и вебхук «подтвердит» платёж.

```python
# tests/test_billing.py — вебхук с моком
import pytest


@pytest.mark.asyncio
async def test_webhook_grants_credits_once(client_with_db, db_session,
                                           fake_gateway, make_user):
    from app.models import CreditBalance, Payment

    # готовим пользователя, платёж и баланс
    user = await make_user(email="payer@example.com")
    payment = Payment(user_id=user.id, amount=50, status="pending",
                      yookassa_payment_id="yk-1", idempotence_key="key-1")
    db_session.add(payment)
    db_session.add(CreditBalance(user_id=user.id, balance=0, reserved_credits=0))
    await db_session.commit()

    fake_gateway.status = "succeeded"
    payload = {
        "event": "payment.succeeded",
        "object": {"id": "yk-1", "status": "succeeded"},
    }

    first = await client_with_db.post("/billing/webhook", json=payload)
    second = await client_with_db.post("/billing/webhook", json=payload)

    assert first.status_code == 200
    assert second.json()["status"] == "duplicate"

    balance = await db_session.get(CreditBalance, 1)
    assert balance.balance == 100
```

**Листинг 15.8.** Тест идемпотентности вебхука. Здесь проверяется ровно то, что дороже всего: два одинаковых уведомления дают одно начисление. Второй ответ — `duplicate`, и это не ошибка, а контракт со шлюзом. Тест не ходит в ЮKassa: `fake_gateway` подменён через `dependency_overrides` (в реальном `conftest` — фабрика `get_gateway`, возвращающая `fake_gateway`).

## 15.6. Factory Boy

Заполнять объекты руками (`User(email="a@b.c", role="free", ...)`) быстро надоедает, а при добавлении обязательного поля ломается каждый тест. Factory Boy генерирует правдоподобные объекты одной строкой и централизует «как выглядит пользователь».

```python
# tests/factories.py
import factory

from app.models import User


class UserFactory(factory.Factory):
    class Meta:
        model = User

    email = factory.Sequence(lambda n: f"user{n}@example.com")
    hashed_password = "not-a-real-hash"
    is_active = True
    role = "free"


class MLRequestFactory(factory.Factory):
    class Meta:
        model = MLRequest

    request_uid = factory.Faker("uuid4")
    user_id = 1
    status = RequestStatus.PENDING
    input_data = factory.LazyFunction(lambda: {"reviews": ["Отличный товар!"]})
    credits_charged = 0
```

**Листинг 15.9.** `tests/factories.py`. `Sequence` гарантирует уникальный email в рамках прогона — иначе тест на регистрацию упрётся в `UNIQUE`. `LazyFunction` для `input_data` создаёт новый словарь на каждый объект: мутабельный дефолт, общий для всех, — классическая ловушка Python. `factory.Factory` (а не `SQLAlchemyModelFactory`) выбран сознательно: сохранение делает асинхронный хелпер, потому что фабрика синхронная.

```python
# tests/conftest.py — асинхронное сохранение фабрик
@pytest.fixture
def make_user(db_session):
    async def _make(**overrides):
        user = UserFactory.build(**overrides)
        db_session.add(user)
        await db_session.flush()
        return user

    return _make
```

**Листинг 15.10.** Хелпер `make_user`. Он соединяет синхронную фабрику с асинхронной сессией: `build()` создаёт объект, `add` + `flush` отправляют `INSERT` и присваивают `id`. В тесте это выглядит как `user = await make_user(role="pro")` — и вся сложность спрятана.

## 15.7. Тест-кейсы

Теперь — три набора, по одному полному листингу-образцу на модуль. Остальные кейсы — в таблице после них; принцип один: проверяем поведение через API и состояние в БД, а не внутренние вызовы.

Чего сознательно **не** тестируем на этом уровне: ORM-запросы (это работа SQLAlchemy, а не наша), парсинг JSON (Pydantic), сетевые детали httpx. Если тест проверяет чужую библиотеку, он сломается при её обновлении и не поймает ни одного нашего бага. Тестируем стыки: «правильный ли статус вернули», «изменился ли баланс», «не утекло ли поле наружу».

### test_auth.py

```python
# tests/test_auth.py
import pytest

REGISTER = {"email": "new@example.com", "password": "sup3r-secret"}


@pytest.mark.asyncio
async def test_register_and_login(client_with_db):
    registered = await client_with_db.post("/auth/register", json=REGISTER)
    assert registered.status_code == 201
    assert registered.json()["email"] == "new@example.com"
    assert "hashed_password" not in registered.json()

    logged_in = await client_with_db.post(
        "/auth/login",
        data={"username": REGISTER["email"], "password": REGISTER["password"]},
    )
    assert logged_in.status_code == 200
    body = logged_in.json()
    assert body["access_token"]
    assert body["refresh_token"]


@pytest.mark.asyncio
async def test_duplicate_email_returns_409(client_with_db):
    await client_with_db.post("/auth/register", json=REGISTER)
    again = await client_with_db.post("/auth/register", json=REGISTER)
    assert again.status_code == 409


@pytest.mark.asyncio
async def test_wrong_password_returns_401(client_with_db):
    await client_with_db.post("/auth/register", json=REGISTER)
    response = await client_with_db.post(
        "/auth/login", data={"username": REGISTER["email"], "password": "wrong"}
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_protected_endpoint_requires_token(client_with_db):
    assert (await client_with_db.get("/billing/balance")).status_code == 401
```

**Листинг 15.11.** `tests/test_auth.py`. Четыре теста — четыре обязательных поведения: успешная регистрация не отдаёт хеш пароля (`response_model` из главы 4 работает), повторный email — `409` (а не `500` от `IntegrityError`), неверный пароль — `401` без подсказки «такой пользователь есть», защищённый эндпоинт без токена — `401`. Последний тест особенно важен: он ловит случай, когда кто-то добавил роутер и забыл зависимость.

### test_billing.py

Помимо вебхука из листинга 15.8, биллинг проверяется на покупку, баланс и расхождение суммы.

```python
# tests/test_billing.py — покупка и баланс
@pytest.mark.asyncio
async def test_purchase_creates_pending_payment(client_with_db, db_session,
                                                auth_headers, fake_gateway):
    headers = await auth_headers()
    response = await client_with_db.post(
        "/billing/purchase", json={"package_id": 1}, headers=headers
    )
    assert response.status_code == 200
    body = response.json()
    assert body["payment_url"].startswith("https://pay.test/")

    from app.models import Payment

    payment = await db_session.get(Payment, body["payment_id"])
    assert payment.status.value == "pending"
    assert payment.yookassa_payment_id == "yk-1"
```

**Листинг 15.12.** Покупка. Тест проверяет две вещи: пользователь получает URL для редиректа и в БД появляется платёж в состоянии `pending` с идентификатором шлюза. Второе важнее первого: именно эта запись потом найдётся вебхуком по `yookassa_payment_id`.

Таблица остальных кейсов биллинга:

| Кейс | Ожидание |
|---|---|
| вебхук `canceled` | платёж `canceled`, кредиты не начислены |
| вебхук с чужой суммой | `409`, платёж не закрыт |
| два разных вебхука по одному платежу | второе событие обработано, начисления нет |
| списание при `balance < amount` | `InsufficientCredits`, баланс не изменён |
| списание дважды подряд | второй вызов отклонён, журнал содержит одну операцию на каждую попытку |
| отзыв API-ключа | `401` на следующем запросе |

**Таблица 15.1.** Матрица тест-кейсов биллинга. Каждый пункт — либо тест, либо осознанно отложенный кейс с причиной; «проверим руками» в эту колонку не попадает.

### test_ml.py

Самый сложный тест: он пересекает API, очередь и БД. Здесь нельзя использовать транзакционный откат, потому что Celery-задача работает в **другом соединении** и не увидит незакоммиченные данные. Поэтому для E2E используем отдельную фикстуру с коммитами и очисткой таблиц между тестами.

```python
# tests/conftest.py — E2E-клиент с коммитами
@pytest.fixture
async def e2e_client(engine):
    from sqlalchemy import text

    transport = ASGITransport(app=app)

    async def override_get_db():
        async with AsyncSession(engine, expire_on_commit=False) as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()
    async with engine.begin() as conn:
        await conn.execute(text(
            "TRUNCATE credit_transactions, payments, ml_requests, "
            "credit_balances, refresh_tokens, users RESTART IDENTITY CASCADE"
        ))


@pytest.fixture
def eager_celery(monkeypatch, test_database_url):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    import workers.ml_tasks as tasks
    from ml.predictor import LABELS

    class FakePredictor:
        def predict_batch(self, texts):
            return [{"label": "positive",
                     "probabilities": {"negative": 0.05, "neutral": 0.05,
                                       "positive": 0.9},
                     "model_version": "test"} for _ in texts]

    sync_url = test_database_url.replace("+asyncpg", "+psycopg")
    tasks.session_factory = sessionmaker(
        bind=create_engine(sync_url), expire_on_commit=False
    )
    monkeypatch.setattr(tasks, "get_predictor", lambda: FakePredictor())
    celery_app.conf.task_always_eager = True
    celery_app.conf.task_eager_propagates = True
    yield
    celery_app.conf.task_always_eager = False
```

**Листинг 15.13.** Фикстуры E2E. `e2e_client` отдаёт настоящие коммиты, а после теста чистит таблицы через `TRUNCATE ... CASCADE` — порядок таблиц обратный зависимостям. `eager_celery` делает три вещи: подменяет фабрику сессий воркера на синхронный движок той же тестовой БД, подменяет модель на предсказуемый `FakePredictor` и включает `task_always_eager`, чтобы `send_task` выполнился синхронно. Это честный компромисс: тест проверяет контракт и деньги, но не проверяет реальную доставку через Redis — для неё есть отдельный интеграционный тест с `docker compose`.

```python
# tests/test_ml.py
import pytest


@pytest.mark.asyncio
async def test_submit_and_get_result(e2e_client, eager_celery, auth_headers):
    headers = await auth_headers()
    # баланс пополняем через хелпер или прямой INSERT в тесте
    response = await e2e_client.post(
        "/ml/submit",
        json={"reviews": ["Отличный товар!", "Ужасно"]},
        headers=headers,
    )
    assert response.status_code == 202
    task_id = response.json()["task_id"]

    status_response = await e2e_client.get(f"/ml/status/{task_id}", headers=headers)
    body = status_response.json()
    assert body["status"] == "done"
    assert len(body["result"]["predictions"]) == 2
    assert body["result"]["predictions"][0]["label"] == "positive"


@pytest.mark.asyncio
async def test_submit_without_credits_returns_402(e2e_client, auth_headers):
    headers = await auth_headers()          # баланс 0
    response = await e2e_client.post(
        "/ml/submit", json={"reviews": ["текст"]}, headers=headers
    )
    assert response.status_code == 402
```

**Листинг 15.14.** `tests/test_ml.py`. Первый тест проходит весь путь: `submit` → задача (в eager-режиме) → `status` → результат. Второй фиксирует продуктовое правило «без кредитов — `402`» на уровне API. Обрати внимание: в первом тесте после успеха стоит отдельно проверить баланс и `credit_transactions` — иначе можно не заметить, что задача выполнена бесплатно.

`auth_headers` — фикстура-фабрика, потому что почти каждому тесту нужен свежий пользователь:

```python
# tests/conftest.py — auth_headers
@pytest.fixture
def auth_headers(client_with_db):
    async def _make(email: str = "user@example.com", password: str = "secret123"):
        await client_with_db.post(
            "/auth/register", json={"email": email, "password": password}
        )
        response = await client_with_db.post(
            "/auth/login", data={"username": email, "password": password}
        )
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    return _make
```

**Листинг 15.15.** `auth_headers`. Одна строка `headers = await auth_headers()` — и тест авторизован. В E2E-версии фикстура должна работать с `e2e_client`, иначе пользователь останется в откатанной транзакции; поэтому в реальном `conftest` она параметризуется клиентом.

## 15.8. Покрытие

**Покрытие** (coverage) — доля строк кода, выполненных тестами. Это полезная метрика и плохая цель. Полезная — потому что показывает «слепые зоны»: модуль биллинга с 40% покрытия почти наверняка содержит непроверенные ветки ошибок. Плохая — потому что 100% достигается тестами без единого `assert`, и такая цифра ничего не значит.

```toml
# pyproject.toml
[tool.pytest.ini_options]
asyncio_mode = "auto"
addopts = "--cov=app --cov=workers --cov-report=term-missing --cov-fail-under=70"
markers = ["slow: долгие тесты, не для watch-режима"]

[tool.coverage.run]
branch = true
omit = ["app/migrations/*", "scripts/*", "bot/*", "dashboard/*"]

[tool.coverage.report]
exclude_lines = [
  "pragma: no cover",
  "raise NotImplementedError",
  "if TYPE_CHECKING:",
]
```

**Листинг 15.16.** Конфигурация покрытия. `branch = true` считает не только строки, но и ветки `if/else` — именно там прячутся непроверенные ошибки. `omit` исключает миграции (их проверяет отдельный тест), скрипты и интерфейсы (для дашборда и бота юнит-тестов почти нет, и это осознанно). `--cov-fail-under=70` — порог, который ломает CI, а не «рекомендация в README».

Что считать и что нет — вопрос дисциплины. Сознательно не покрываем: `if __name__ == "__main__"`, ветки «недостижимо по типам», интеграции с Telegram (проверяются вручную), `pragma: no cover` на редких защитных `raise`. Всё остальное — особенно биллинг и auth — должно быть выше 85%: там цена пропущенной ветки измеряется деньгами.

У покрытия есть три ловушки, в которые попадают почти все. Первая — **гонка за процентом**: тест, который вызывает функцию и ничего не проверяет, повышает coverage и не ловит багов; лечится код-ревью и правилом «каждый тест содержит `assert`». Вторая — **покрытие без веток**: строка `if error: raise` выполнена, но ветка `error=True` ни разу не проверена; лечится `branch = true` и тестами на отказы, а не только на успех. Третья — **покрытие как единственная метрика качества**: 90% покрытия при отсутствии теста на идемпотентность вебхука хуже, чем 75% с этим тестом.

Проверь себя: чем фикстура отличается от обычной функции? Фикстурой управляет pytest: он вызывает её до теста, кэширует по scope и корректно закрывает после; обычную функцию тест вызывает сам. Зачем мокать шлюз? Чтобы тест не зависел от сети, денег и доступности чужого сервиса и мог воспроизвести редкий сценарий (двойной вебхук, `canceled`, расхождение суммы) по команде. Что покрывать в первую очередь? Деньги и доступ: расчёт цены, списание/возврат, идемпотентность вебхука, 401/403/404 на чужие данные.

```mermaid
flowchart LR
    A["git push"] --> B["pytest unit"]
    B --> C["pytest integration<br/>+ Postgres service"]
    C --> D{"coverage ≥ 70%?"}
    D -->|"нет"| E["CI красный<br/>деплой запрещён"]
    D -->|"да"| F["pytest slow<br/>migrations"]
    F --> G["build image"]
    G --> H["deploy"]
    style E fill:#f9d5d5,stroke:#b33
    style H fill:#d7eed7,stroke:#2e7d32
```

**Рис. 15.2.** Тесты как ворота деплоя. На рисунке видно, что покрытие — не отчёт «для галочки», а условие прохода: ниже порога CI останавливает пайплайн до сборки образа. В главе 19 этот же поток станет workflow GitHub Actions, и `--cov-fail-under` превратится в одну строку YAML.

```mermaid
sequenceDiagram
    autonumber
    participant T as "pytest"
    participant C as "AsyncClient"
    participant A as "FastAPI app"
    participant D as "db_session"
    participant P as "PostgreSQL"

    T->>C: await client.post("/auth/register")
    C->>A: ASGI-вызов (без сети)
    A->>D: Depends(get_db)
    D->>P: BEGIN (outer)
    A->>D: INSERT users; commit()
    D->>P: SAVEPOINT release
    A-->>C: 201 Created
    C-->>T: response
    T->>T: assert ...
    Note over D,P: фикстура закрывается → ROLLBACK outer
    P-->>P: база как до теста
```

**Рис. 15.3.** Изоляция теста через savepoint. На рисунке видно, что приложение коммитит «по-настоящему» с его точки зрения, но внешняя транзакция удерживает изменения и откатывает их в конце. Это позволяет тестировать код с `commit()`, не изобретая для тестов особую ветку «не коммить».

> [!warning] Типичные ошибки
> **1. Тесты, зависящие от порядка запуска.** Симптом: зелёные по отдельности, красные вместе. Причина: общая БД, глобальные синглтоны, `dependency_overrides` без `clear()`. Лекарство: транзакция на тест + очистка override в `finally`.
> **2. Мок, который мокает слишком много.** Симптом: тест биллинга зелёный, прод падает на реальном шлюзе. Причина: замокан `create_payment` целиком, включая формирование тела. Лекарство: мок на границе (`PaymentGateway`), плюс отдельный тест клиента через `respx`.
> **3. E2E на транзакционном откате.** Симптом: задача не находит `ml_request`, хотя API её создал. Причина: воркер в другом соединении не видит незакоммиченные данные. Лекарство: для E2E — коммиты и `TRUNCATE` (листинг 15.13), для остальных — откат.

## Резюме

- Обосновали порядок тестирования: деньги и доступ первыми, ML-контракт вторым, всё остальное — по остаточному принципу.
- Освоили pytest: `assert`, `parametrize`, фикстуры; научились проверять чистые функции цены без инфраструктуры.
- Настроили асинхронные тесты через `httpx.AsyncClient` и `ASGITransport` — без сокета и `uvicorn`.
- Собрали `conftest.py`: движок на сессию, транзакция на тест, `dependency_overrides` для `get_db`.
- Замокали платёжный шлюз на границе и проверили идемпотентность вебхука.
- Подключили Factory Boy для данных и асинхронный хелпер сохранения.
- Написали тесты auth, billing и ML; разобрали, почему E2E требует коммитов и `TRUNCATE`.
- Настроили покрытие > 70% с branch coverage и порогом, который ломает CI.

## Состояние репозитория

- **Создано:** `tests/conftest.py`, `tests/factories.py`, `tests/test_pricing.py`, `tests/test_health.py`, `tests/test_auth.py`, `tests/test_billing.py`, `tests/test_ml.py`, `tests/test_migrations.py`.
- **Дополнено:** `pyproject.toml` (pytest, покрытие, маркеры), `app/main.py` (фабрика `get_gateway` для подмены).
- **Инфраструктура тестов:** тестовая БД `sentiment_test`, `TRUNCATE`-очистка для E2E, `task_always_eager` для очереди, `FakePredictor` вместо модели.
- **Наследует:** `get_db` из главы 5, auth-флоу из главы 11, задачу и резерв из главы 12, вебхук и пакеты из главы 13, контракты `/api/v1` из главы 14.
- **Дальше по нити:** в главе 16 тесты запустятся внутри контейнера, в главе 19 — в GitHub Actions; покрытие станет воротами деплоя.

**Что дальше.** Тесты зелёные на твоей машине — но на машине коллеги (и на сервере) другая версия Python, другие системные библиотеки и другой `pg_config`. Пора упаковать всё в контейнеры: в главе 16 мы напишем Dockerfile для API и воркера, multi-stage сборку и `docker-compose`, который поднимает весь стек одной командой.
