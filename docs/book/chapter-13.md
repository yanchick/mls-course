---
title: Глава 13. Биллинг кредиты, платежи и вебхуки
---


# Глава 13. Биллинг: кредиты, платежи и вебхуки

> *«Деньги — единственная часть SaaS, где «почти работает» равно «теряет деньги». Поэтому биллинг проектируют как банк: с журналом, блокировками и идемпотентностью».*
>
> В главе 12 задача научилась резервировать кредиты и возвращать их при сбое. Но резервировать пока нечего: баланс создаётся нулевым, а пополнить его негде. В этой главе мы строим биллинг целиком — от пакетов кредитов и платёжного шлюза до вебхуков, которые приходят «когда-нибудь и, возможно, дважды», и маркетинговых механик, которые превращают цену в продукт. После этой главы SentimentApp умеет брать деньги и, что важнее, не терять их при сбоях.

**В этой главе:**

- переведёшь модели монетизации из главы 1 в таблицы и код: тарифы, пакеты, лимиты;
- сравнишь Stripe и ЮKassa и построишь поток покупки «создать платёж → редирект → вебхук»;
- сделаешь эндпоинты `GET /billing/packages`, `POST /billing/purchase`, `GET /billing/balance`;
- построишь обработку вебхуков с проверкой подлинности, идемпотентностью и состояниями платежа;
- обеспечишь атомарность списания и разберёшь гонки «два одновременных списания»;
- введёшь аудит через `CreditTransaction` и научишься отвечать на споры пользователей;
- спроектируешь три маркетинговые механики: промокоды, уровни лояльности, рефералку с кэшбэком;
- зафиксируешь три правила из брифа: приоритет бонусов, анти-фрод, правила скидок в БД.

## 13.1. Модели монетизации в коде

В главе 1 мы выбрали кредиты за строку плюс тарифы Free/Pro. Пора превратить это в данные. В главе 8 уже есть `SubscriptionPlan` (Free: 100 кредитов в месяц, Pro: 1000), `CreditBalance` с полями `balance` и `reserved_credits`, `Payment` и `CreditTransaction`. Не хватает двух сущностей: **пакета кредитов** (что можно купить) и **правил цены** (сколько кредитов стоит операция). Первое — таблица, второе — тоже таблица, а не константа в коде: цены меняются чаще, чем код, и каждое изменение не должно требовать деплоя.

```python
# app/models/billing.py — дополнение
from sqlalchemy import Boolean, Integer

from app.models.base import Base


class CreditPackage(Base):
    __tablename__ = "credit_packages"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True)
    credits: Mapped[int] = mapped_column(Integer)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
```

```python
# app/services/pricing.py
from decimal import Decimal

from app.models import CreditPackage

CREDIT_PER_ROW = Decimal("1")
MIN_CHARGE = Decimal("1")


def quote_rows(rows: int) -> Decimal:
    """Сколько кредитов стоит батч из rows строк."""
    return max(MIN_CHARGE, CREDIT_PER_ROW * rows)


def package_by_code(packages: list[CreditPackage], code: str) -> CreditPackage:
    for package in packages:
        if package.code == code and package.is_active:
            return package
    raise ValueError(f"unknown package: {code}")
```

**Листинг 13.1.** Пакеты и правила цены. `code` — стабильный машинный идентификатор (`starter`, `pro_1000`), по нему приходят покупки из интерфейсов; `credits` и `price` — данные, которые маркетинг меняет без релиза. `quote_rows` пока простая, но именно она станет точкой, куда в разделе 13.7 встроятся скидки лояльности и промокоды: все интерфейсы спрашивают цену здесь, а не считают её у себя.

Пакеты из брифа: 100 кредитов за 50 ₽ (стартовый), 1000 за 400 ₽ (выгоднее на 20%), 5000 за 1800 ₽ (для агентств). Тариф Free даёт 100 кредитов в месяц; Pro — 1000 в месяц и более высокий rate limit (глава 18). Тариф — это не «пакет, который купили», а **регулярное начисление**: раз в месяц фоновая задача (Celery beat, раздел 13.7) начисляет `monthly_credits` и пишет `CreditTransaction` с причиной `monthly_grant`.

```python
# scripts/seed_billing.py
from decimal import Decimal

from sqlalchemy import select

from app.db.sync_session import session_factory
from app.models import CreditPackage, Plan, SubscriptionPlan


def seed() -> None:
    with session_factory() as session:
        if session.scalar(select(SubscriptionPlan).limit(1)) is None:
            session.add_all(
                [
                    SubscriptionPlan(name=Plan.FREE, price=Decimal("0"),
                                     monthly_credits=100),
                    SubscriptionPlan(name=Plan.PRO, price=Decimal("990"),
                                     monthly_credits=1000),
                ]
            )
        if session.scalar(select(CreditPackage).limit(1)) is None:
            session.add_all(
                [
                    CreditPackage(code="starter", credits=100, price=Decimal("50")),
                    CreditPackage(code="pro_1000", credits=1000, price=Decimal("400")),
                    CreditPackage(code="agency_5000", credits=5000, price=Decimal("1800")),
                ]
            )
        session.commit()


if __name__ == "__main__":
    seed()
```

**Листинг 13.2.** `scripts/seed_billing.py`. Идемпотентный сид: повторный запуск не создаёт дублей, поэтому его можно смело вызывать в `entrypoint.sh` (глава 19). Цены — `Decimal`, а не `float`: та же причина, что в главе 6, — 0.1 + 0.2 в деньгах не должно давать 0.30000000000000004.

Проверь себя: почему пакет — отдельная таблица, а не поле в `Payment`? Потому что пакет — каталог (его показывают до покупки, его кэшируют, его меняют), а платёж — факт покупки. Смешав их, ты не сможешь изменить цену пакета, не переписав историю платежей; а история должна оставаться неизменной.

## 13.2. Платёжные шлюзы

Платёжный шлюз — внешний сервис, который принимает деньги и сообщает нам, что они пришли. Выбор шлюза — продуктовое решение не меньше, чем техническое.

| Критерий | Stripe | ЮKassa |
|---|---|---|
| География | глобально, но не РФ для приёма | Россия, СНГ |
| Валюта и документы | мультивалютность, чеки через Stripe Tax | рубли, чеки 54-ФЗ из коробки |
| Комиссия | ~2.9% + $0.30 | ~2.8–3.5% в зависимости от оборота |
| Sandbox | отличный, тестовые карты | хороший, тестовый магазин |
| Подписки | встроенный Billing | через автоплатежи и сохранённые карты |
| Документация | эталонная | достаточная, местами на русском |

**Таблица 13.1.** Stripe против ЮKassa. Для SentimentApp с российской аудиторией и рублёвыми ценами выбор — ЮKassa: чеки 54-ФЗ и локальные карты важнее элегантности API. В книге мы пишем адаптер, а не «код под ЮKassa»: интерфейс `PaymentGateway` с методами `create_payment` и `fetch_payment`, реализация — `YooKassaGateway`, и замена на Stripe — это новый класс, а не переписывание биллинга.

Поток покупки состоит из четырёх шагов, и в нём есть важная асимметрия: **деньги приходят не в ответе на запрос, а отдельным вебхуком**. Ответ API создания платежа означает только «платёж создан», а не «оплачен».

```mermaid
sequenceDiagram
    autonumber
    participant U as "Пользователь"
    participant D as "Дашборд"
    participant API as "FastAPI /billing"
    participant YK as "ЮKassa"
    participant DB as "PostgreSQL"

    U->>D: нажимает «Купить 1000 кредитов»
    D->>API: POST /billing/purchase {package_id}
    API->>DB: INSERT payment (pending)
    API->>YK: POST /v3/payments + Idempotence-Key
    YK-->>API: payment_id + confirmation_url
    API->>DB: yookassa_payment_id = ...
    API-->>D: 200 {payment_url}
    D-->>U: редирект на страницу оплаты
    U->>YK: вводит карту, подтверждает
    YK-->>U: возврат на return_url
    YK->>API: POST /billing/webhook (payment.succeeded)
    API->>YK: GET /v3/payments/{id} — проверка
    API->>DB: BEGIN; payment=succeeded; credits += 1000; COMMIT
    API-->>YK: 200 OK
    D->>API: GET /billing/balance (polling)
    API-->>D: balance вырос
```

**Рис. 13.1.** Полный поток покупки. На рисунке видно, что пользователь возвращается в дашборд **раньше**, чем приходит вебхук: между шагами 11 и 14 есть окно, когда деньги уже списаны, а кредиты ещё нет. Поэтому дашборд не должен показывать «оплачено» по факту редиректа — только по факту изменившегося баланса. Это же окно — главная причина, по которой вебхук обязан быть надёжным: если он потеряется, пользователь заплатил и не получил ничего.

Клиент шлюза — тонкая обёртка над HTTP. Важно, что **идемпотентность запроса создания** обеспечивается заголовком `Idempotence-Key`: если сеть моргнула и мы повторили запрос, ЮKassa вернёт тот же платёж, а не создаст второй.

```python
# app/services/gateway.py
import uuid
from decimal import Decimal

import httpx

from app.core.config import settings


class PaymentGateway:
    async def create_payment(
        self, *, amount: Decimal, description: str, return_url: str,
        metadata: dict, idempotence_key: str,
    ) -> dict: ...

    async def fetch_payment(self, payment_id: str) -> dict: ...


class YooKassaGateway(PaymentGateway):
    BASE_URL = "https://api.yookassa.ru/v3"

    def __init__(self) -> None:
        self._client = httpx.AsyncClient(
            base_url=self.BASE_URL,
            auth=(settings.yookassa_shop_id, settings.yookassa_secret),
            timeout=10.0,
        )

    async def create_payment(
        self, *, amount: Decimal, description: str, return_url: str,
        metadata: dict, idempotence_key: str,
    ) -> dict:
        response = await self._client.post(
            "/payments",
            headers={"Idempotence-Key": idempotence_key},
            json={
                "amount": {"value": f"{amount:.2f}", "currency": "RUB"},
                "capture": True,
                "confirmation": {"type": "redirect", "return_url": return_url},
                "description": description,
                "metadata": metadata,
            },
        )
        response.raise_for_status()
        return response.json()

    async def fetch_payment(self, payment_id: str) -> dict:
        response = await self._client.get(f"/payments/{payment_id}")
        response.raise_for_status()
        return response.json()


def new_idempotence_key() -> str:
    return str(uuid.uuid4())
```

**Листинг 13.3.** `app/services/gateway.py`. Абстракция `PaymentGateway` — не преждевременная архитектура, а способ тестировать биллинг без сети: в главе 15 мы подменим её фейком через `dependency_overrides`, и тесты станут быстрыми и детерминированными. `metadata` — место, куда мы кладём `user_id` и `package_id`: вебхук вернёт их обратно, и обработчик не будет угадывать, чей это платёж. `idempotence_key` генерируется на каждый **наш** запрос покупки и сохраняется в `Payment` — при повторе используем тот же ключ.

## 13.3. Эндпоинты биллинга

Три эндпоинта закрывают базовый сценарий: посмотреть каталог, купить, проверить баланс.

```python
# app/schemas/billing.py
from decimal import Decimal

from pydantic import BaseModel


class PackageOut(BaseModel):
    id: int
    code: str
    credits: int
    price: Decimal


class PurchaseRequest(BaseModel):
    package_id: int


class PurchaseResponse(BaseModel):
    payment_id: int
    payment_url: str
    amount: Decimal


class BalanceOut(BaseModel):
    balance: Decimal
    reserved: Decimal
    available: Decimal
```

**Листинг 13.4.** Схемы биллинга. `available` вычисляется как `balance - reserved` и отдаётся наружу явно: пользователь должен видеть не «баланс 100, но задача не идёт», а «доступно 40». Это та же арифметика, что в `CreditRepository.charge_credits` (глава 8), и она должна совпадать в API и в БД — иначе поддержка будет объяснять расхождение вместо того, чтобы его чинить.

```python
# app/api/billing.py
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import settings
from app.db.session import get_db
from app.models import CreditBalance, CreditPackage, Payment, PaymentStatus, User
from app.schemas.billing import (
    BalanceOut, PackageOut, PurchaseRequest, PurchaseResponse,
)
from app.services.gateway import YooKassaGateway, new_idempotence_key

router = APIRouter(prefix="/billing", tags=["billing"])


@router.get("/packages", response_model=list[PackageOut])
async def list_packages(db: AsyncSession = Depends(get_db)) -> list[PackageOut]:
    stmt = select(CreditPackage).where(CreditPackage.is_active.is_(True))
    packages = (await db.execute(stmt)).scalars().all()
    return [PackageOut.model_validate(p) for p in packages]


@router.post("/purchase", response_model=PurchaseResponse)
async def purchase(
    payload: PurchaseRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PurchaseResponse:
    package = await db.get(CreditPackage, payload.package_id)
    if package is None or not package.is_active:
        raise HTTPException(status_code=404, detail="package not found")

    payment = Payment(
        user_id=user.id,
        amount=package.price,
        status=PaymentStatus.PENDING,
        idempotence_key=new_idempotence_key(),
    )
    db.add(payment)
    await db.commit()

    gateway = YooKassaGateway()
    remote = await gateway.create_payment(
        amount=package.price,
        description=f"{package.credits} credits",
        return_url=f"{settings.frontend_url}/billing?payment={payment.id}",
        metadata={"payment_id": payment.id, "user_id": user.id,
                  "package_id": package.id},
        idempotence_key=payment.idempotence_key,
    )
    payment.yookassa_payment_id = remote["id"]
    await db.commit()

    return PurchaseResponse(
        payment_id=payment.id,
        payment_url=remote["confirmation"]["confirmation_url"],
        amount=package.price,
    )


@router.get("/balance", response_model=BalanceOut)
async def get_balance(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> BalanceOut:
    balance = await db.get(CreditBalance, user.id)
    return BalanceOut(
        balance=balance.balance,
        reserved=balance.reserved_credits,
        available=balance.balance - balance.reserved_credits,
    )
```

**Листинг 13.5.** `app/api/billing.py`. Смотри на порядок в `purchase`: сначала `INSERT payment` и `commit`, потом запрос в шлюз. Если сделать наоборот и шлюз ответит, а коммит упадёт — у нас будет оплаченный платёж, о котором мы ничего не знаем. `yookassa_payment_id` остаётся `NULL`, пока шлюз не ответил (глава 8 предусмотрела это `nullable`). И `commit` здесь дважды, а не один: между ними — сетевой вызов, и держать транзакцию открытой на время HTTP-запроса нельзя.

В `Payment` в этом листинге появляется поле, которого не было в главе 8 — `idempotence_key`. Это нормальная эволюция схемы: миграция `add idempotence key to payments` добавляет колонку `String(64), unique=True`. Мы не правим старую миграцию (глава 8), а добавляем новую — привычка, которая сэкономит тебе прод.

> [!warning] Типичные ошибки
> **1. Считать оплату по редиректу.** Симптом: пользователь вернулся на `return_url`, дашборд показал «Оплачено», кредитов нет. Причина: редирект — это браузер, его можно подделать, он не доказывает оплату. Лекарство: кредиты начисляются **только** в обработчике вебхука и только после проверки платежа у шлюза.
> **2. Хранить секретный ключ шлюза в коде или в репозитории.** Симптом: ключ в git-истории, даже если файл удалён. Лекарство: секреты — в env/секрет-менеджере (глава 18), а `yookassa_secret` — только через `settings`.

## 13.4. Вебхуки: сердце надёжности

Вебхук — HTTP-запрос от шлюза к нам: «платёж `2c9f...` прошёл». У него три неприятных свойства, и все три надо обработать. Он может прийти **дважды** (шлюз повторил, потому что не дождался нашего `200`). Он может прийти **с опозданием** (через минуты после оплаты). И он может прийти **от кого угодно** — URL вебхука публичный, и злоумышленник может отправить поддельное уведомление, чтобы начислить себе кредиты.

Начнём с подлинности. ЮKassa не подписывает уведомления HMAC-подписью: рекомендованный способ — проверить, что запрос пришёл с их IP, и **перепроверить платёж запросом к API**. Это надёжнее подписи: даже идеально подписанное уведомление может врать о сумме, а `GET /v3/payments/{id}` — источник истины. Но контракт «провайдер-агностичного» вебхука мы всё равно строим с HMAC-проверкой: для внутренних сервисов и для шлюзов, которые подпись поддерживают, это дешёвый первый фильтр, отсекающий мусор до похода в базу.

```python
# app/services/webhooks.py
import hashlib
import hmac

from app.core.config import settings


def verify_hmac(raw_body: bytes, signature: str | None) -> bool:
    """HMAC-SHA256 от сырого тела запроса. Для шлюзов, поддерживающих подпись."""
    if not signature:
        return False
    expected = hmac.new(
        settings.webhook_secret.encode(), raw_body, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, signature)
```

**Листинг 13.6.** Проверка HMAC. Три детали, которые ломают наивные реализации: подпись считается от **сырого тела** (не от распарсенного JSON — порядок ключей и пробелы меняются), сравнение — через `compare_digest` (обычное `==` утекает по времени и позволяет подбирать подпись побайтно), и `webhook_secret` — отдельный секрет, не `JWT_SECRET`: компрометация одного не должна открывать другой.

Теперь идемпотентность. Нам нужна таблица обработанных событий: уникальный ключ события — и всё, что пришло повторно, отсекается на уровне БД, а не на уровне «а давай проверим, вдруг уже было».

```python
# app/models/billing.py — дополнение
from sqlalchemy.dialects.postgresql import JSONB


class PaymentEvent(Base):
    __tablename__ = "payment_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    provider_event_id: Mapped[str] = mapped_column(String(128), unique=True)
    payment_id: Mapped[int] = mapped_column(ForeignKey("payments.id"))
    event_type: Mapped[str] = mapped_column(String(64))
    payload: Mapped[dict] = mapped_column(JSONB)
    processed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
```

**Листинг 13.7.** `PaymentEvent` — журнал вебхуков. `provider_event_id` уникален: ЮKassa присылает `object.id` платежа и тип события, но для строгой идемпотентности мы формируем ключ `f"{event}:{payment_id}:{status}"`. Если тот же вебхук придёт второй раз, `INSERT` упадёт с `IntegrityError` — и это **ожидаемый** путь, а не ошибка: мы отвечаем `200`, потому что шлюзу важно знать, что мы приняли уведомление, а не что мы его применили заново.

```python
# app/api/billing.py — вебхук
from fastapi import Request
from sqlalchemy.exc import IntegrityError


@router.post("/webhook", include_in_schema=False)
async def yookassa_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> dict:
    raw_body = await request.body()
    signature = request.headers.get("X-Signature")
    if settings.webhook_hmac_enabled and not verify_hmac(raw_body, signature):
        raise HTTPException(status_code=401, detail="bad signature")

    event = await request.json()
    obj = event.get("object", {})
    payment_id = obj.get("id")
    event_type = event.get("event", "")
    if not payment_id or not event_type:
        raise HTTPException(status_code=400, detail="malformed event")

    payment = await db.scalar(
        select(Payment).where(Payment.yookassa_payment_id == payment_id)
        .with_for_update()
    )
    if payment is None:
        raise HTTPException(status_code=404, detail="unknown payment")

    event_key = f"{event_type}:{payment_id}:{obj.get('status')}"
    db.add(PaymentEvent(
        provider_event_id=event_key,
        payment_id=payment.id,
        event_type=event_type,
        payload=event,
    ))
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        return {"status": "duplicate"}

    if payment.status == PaymentStatus.SUCCEEDED:
        await db.commit()
        return {"status": "already_processed"}

    gateway = YooKassaGateway()
    remote = await gateway.fetch_payment(payment_id)   # источник истины
    if remote["status"] != "succeeded":
        payment.status = PaymentStatus.CANCELED if remote["status"] == "canceled" else payment.status
        await db.commit()
        return {"status": "not_succeeded"}

    if Decimal(remote["amount"]["value"]) != payment.amount:
        await db.rollback()
        raise HTTPException(status_code=409, detail="amount mismatch")

    payment.status = PaymentStatus.SUCCEEDED
    await _grant_credits(db, payment, remote)
    await db.commit()
    return {"status": "ok"}
```

**Листинг 13.8.** Обработчик вебхука. Разберём защиту по слоям: HMAC (если включён) отсекает мусор; `SELECT ... FOR UPDATE` по платежу сериализует два одновременных вебхука; `PaymentEvent` с уникальным ключом отсекает повтор; проверка `status == SUCCEEDED` — второй рубеж на случай, если событие другое, а платёж уже закрыт; `fetch_payment` не даёт подделать сумму и статус; сравнение суммы с нашей записью ловит расхождение. Только после всех проверок — начисление.

`_grant_credits` — короткая функция, которая делает ровно одно: увеличивает баланс и пишет транзакцию. Она должна быть в **той же транзакции**, что и `payment.status = SUCCEEDED`: иначе возможен платёж «успешен, но без кредитов».

```python
# app/api/billing.py — начисление
async def _grant_credits(db: AsyncSession, payment: Payment, remote: dict) -> None:
    package_id = int(remote["metadata"]["package_id"])
    package = await db.get(CreditPackage, package_id)
    if package is None:
        raise HTTPException(status_code=500, detail="package vanished")

    balance = await db.get(CreditBalance, payment.user_id, with_for_update=True)
    balance.balance += package.credits
    db.add(CreditTransaction(
        user_id=payment.user_id,
        amount=package.credits,
        reason=TransactionReason.TOPUP,
    ))
```

**Листинг 13.9.** Начисление кредитов. Кредиты берутся из **пакета в нашей БД**, а не из суммы вебхука: сумма проверена на предыдущем шаге, но цена пакета — наша истина, и если маркетинг поменял цену между покупкой и вебхуком, пользователь получит ровно то, что купил. `with_for_update=True` у `db.get` — блокировка строки баланса, та же, что в главе 12.

```mermaid
stateDiagram-v2
    [*] --> pending: POST /billing/purchase
    pending --> succeeded: payment.succeeded
    pending --> canceled: payment.canceled
    pending --> pending: webhook not delivered
    succeeded --> [*]
    canceled --> [*]
```

**Рис. 13.2.** Состояния платежа. На рисунке видно, что `succeeded` — терминальное состояние: из него нет пути назад даже при повторном вебхуке. Петля `pending → pending` — не ошибка, а нормальная работа: шлюз повторяет уведомление, пока не получит `200`. Именно поэтому обработчик обязан быть идемпотентным, а не «одноразовым».

> [!tip] Попробуй сам
> Заведи тестовый магазин в ЮKassa, получи тестовые `shopId` и секретный ключ, проведи платёж тестовой картой `5555 5555 5555 4477` и поймай вебхук локально через `ngrok http 8000` (или аналог). Отправь вебхук дважды — руками через `curl` — и убедись, что кредиты начислились один раз, а второй ответ — `{"status": "duplicate"}`. Затем отправь вебхук с чужой суммой и посмотри, как сработает `409 amount mismatch`.

## 13.5. Атомарность списания

В главе 12 списание живёт в задаче, потому что только там известна точная стоимость (число строк). Но защита нужна ещё на входе: если у пользователя ноль кредитов, нет смысла создавать запись и гонять воркер — нужно сразу ответить «пополни баланс». Это и есть **middleware по смыслу, dependency по реализации**: отдельная зависимость, которая стоит перед ML-эндпоинтами.

```python
# app/api/deps.py — дополнение
from decimal import Decimal

from fastapi import Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models import CreditBalance, User


async def check_credits(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Проверка «есть ли вообще деньги». Точная стоимость резервируется в задаче."""
    balance = await db.get(CreditBalance, user.id)
    if balance is None or balance.balance - balance.reserved_credits <= 0:
        raise HTTPException(
            status_code=402,
            detail="no credits available, top up your balance",
        )
```

**Листинг 13.10.** Зависимость `check_credits`. Она сознательно **не** списывает: цена зависит от числа строк, которое станет известно после валидации, а списание — это блокировка и аудит, которым место в одной транзакции с созданием запроса. Здесь только быстрый отказ: `402 Payment Required` — точный по смыслу код, который клиент умеет отличить от `401` (не залогинен) и `429` (слишком много задач).

Подключается она к роутеру, а не к каждому обработчику:

```python
# app/api/ml.py — фрагмент
router = APIRouter(
    prefix="/ml",
    tags=["ml"],
    dependencies=[Depends(check_credits)],
)
```

**Листинг 13.11.** Защита ML-роутера. Все эндпоинты под `/ml` теперь требуют ненулевого доступного баланса. Это грубая проверка, и она не заменяет резерв в задаче: между «проверили» и «зарезервировали» есть окно, в котором пользователь может отправить десять задач и потратить всё. Точная арифметика — только под `FOR UPDATE`, и она уже написана в `workers/billing.py`.

Теперь гонка, ради которой всё это. Два запроса одновременно пытаются списать по 40 кредитов с баланса 50.

```mermaid
sequenceDiagram
    autonumber
    participant A as "Задача A"
    participant B as "Задача B"
    participant DB as "PostgreSQL"

    A->>DB: BEGIN
    A->>DB: SELECT balance FOR UPDATE
    DB-->>A: 50 (строка заблокирована)
    B->>DB: BEGIN
    B->>DB: SELECT balance FOR UPDATE
    Note over B,DB: ждёт блокировку
    A->>DB: balance = 10; INSERT transaction(-40)
    A->>DB: COMMIT — блокировка снята
    DB-->>B: 10 (строка разблокирована)
    B->>B: available = 10 < 40 → отказ
    B->>DB: ROLLBACK
    Note over B: задача failed, кредиты не списаны
```

**Рис. 13.3.** Гонка двух списаний и её решение. На рисунке 13.3 видно, что второй запрос не «увидел 50 и списал» — он дождался блокировки и прочитал **актуальное** значение. Без `FOR UPDATE` оба прочитали бы 50, оба списали бы, и баланс ушёл бы в −30. Это тот же сценарий, что в главе 6, но теперь он стоит денег, а не учебных баллов.

Две ошибки, которые встречаются в биллинге чаще всего — и обе выглядят логично. Первая: **списать до проверки**. Код «уменьшить баланс, потом проверить, хватило ли» создаёт отрицательный баланс, который потом приходится «прощать» вручную. Проверка и списание — одна транзакция под одной блокировкой. Вторая: **списать после инференса без резерва**. Тогда при падении воркера после успешного инференса непонятно, списывать или нет; а при падении до — пользователь получил результат бесплатно. Резерв — это обязательство: деньги взяты, но ещё не признаны доходом, и у него есть явный жизненный цикл.

> [!warning] Типичные ошибки
> **1. Двойное списание при гонке.** Симптом: два списания по 40 при балансе 50, баланс отрицательный. Причина: `SELECT` без `FOR UPDATE` и проверка «в памяти». Лекарство: блокировка строки, проверка и списание в одной транзакции.
> **2. Начисление кредитов вне транзакции с платежом.** Симптом: платёж `succeeded`, кредитов нет (или наоборот). Причина: два `commit`. Лекарство: `payment.status`, баланс и `CreditTransaction` — один `commit` (листинг 13.8).
> **3. Возврат «на глаз».** Симптом: при разборе спора непонятно, сколько и за что вернули. Причина: `balance += X` без записи в `credit_transactions`. Лекарство: любое движение денег — только через транзакцию с причиной.

## 13.6. Аудит операций

`CreditTransaction` — не «лог для красоты», а бухгалтерская книга. У неё четыре поля и одна задача: по любому вопросу «куда делись мои кредиты» дать ответ, не восстанавливая историю по косвенным признакам. `amount` со знаком (минус — списание), `reason` из перечисления (`topup`, `ml_request`, `refund`, `monthly_grant`), `created_at` и `user_id`.

Правило простое: **ни одно изменение баланса не происходит без записи в журнал**. В главе 12 это уже соблюдено — `reserve_credits` пишет `ML_REQUEST`, `release_reserved` пишет `REFUND`; в этой главе `_grant_credits` пишет `TOPUP`. Если когда-нибудь появится админская кнопка «начислить вручную», у неё будет причина `manual_adjustment`, а не «просто UPDATE».

Сверка (reconciliation) — запрос, который должен сходиться всегда:

```sql
-- app/sql/reconcile_credits.sql
SELECT
    b.user_id,
    b.balance,
    b.reserved_credits,
    COALESCE(SUM(t.amount), 0) AS ledger_sum
FROM credit_balances b
LEFT JOIN credit_transactions t ON t.user_id = b.user_id
GROUP BY b.user_id, b.balance, b.reserved_credits
HAVING b.balance <> COALESCE(SUM(t.amount), 0);
```

**Листинг 13.12.** Сверка баланса с журналом. Запрос возвращает пустоту, если всё честно: сумма всех транзакций равна текущему балансу (резерв — отдельная величина, он не входит в `balance`). Этот запрос стоит поставить в мониторинг (глава 17) как метрику «количество расхождений»: ноль — норма, единица — инцидент, а не «наверное, округление».

Почему журнал спасает в спорах? Потому что он отвечает на вопрос «что произошло» с точностью до секунды и суммы, а баланс — только «сколько сейчас». Пользователь пишет «списали дважды за одну загрузку»; ты открываешь транзакции, видишь две записи `ml_request` с одинаковым временем и разными `request_uid` — и понимаешь, что это две разные задачи (пользователь дважды нажал «Отправить»), а не баг. Без журнала остаётся верить или не верить.

Проверь себя: почему `reserved_credits` не входит в сумму транзакций? Потому что резерв — это не движение денег, а их **перемещение внутри баланса**: `balance` уменьшился, `reserved` вырос, сумма осталась той же. Транзакция `ml_request` фиксирует именно уменьшение `balance`, а снятие резерва при успехе — уже не движение, поэтому второй записи нет. Если бы мы писали и её, журнал перестал бы сходиться с балансом.

## 13.7. Маркетинговые механики

Цена — не число в пакете, а система правил. Разберём три механики из брифа, у каждой — своя таблица и своё место в расчёте. Общий принцип: **правила живут в БД, а не в коде**; код умеет их применять, но не знает конкретных значений.

### А. Промокоды

```python
# app/models/marketing.py
class PromoKind(str, Enum):
    AMOUNT = "amount"        # скидка в рублях
    PERCENT = "percent"      # скидка в процентах


class PromoCode(Base):
    __tablename__ = "promo_codes"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True)
    kind: Mapped[PromoKind] = mapped_column(SAEnum(PromoKind, name="promo_kind"))
    value: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    valid_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    max_activations: Mapped[int] = mapped_column(Integer, default=0)  # 0 = без лимита
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class PromoActivation(Base):
    __tablename__ = "promo_activations"
    __table_args__ = (UniqueConstraint("promo_id", "user_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    promo_id: Mapped[int] = mapped_column(ForeignKey("promo_codes.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    payment_id: Mapped[int | None] = mapped_column(ForeignKey("payments.id"))
    activated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
```

**Листинг 13.13.** Промокоды. `UniqueConstraint("promo_id", "user_id")` — анти-фрод на уровне схемы: один пользователь активирует код один раз, и это гарантирует база, а не `if` в обработчике (гонка двух запросов обойдёт любой `if`). `max_activations=0` — «без общего лимита»; для ограниченных акций ставим число и увеличиваем счётчик в той же транзакции, что и активацию. `payment_id` связывает скидку с конкретной покупкой — без этого невозможно понять, сколько денег «съели» промокоды.

### Б. Уровни лояльности

```python
class LoyaltyLevel(Base):
    __tablename__ = "loyalty_levels"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(32), unique=True)   # bronze/silver/gold
    min_monthly_spend: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    discount_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2))


class UserLoyalty(Base):
    __tablename__ = "user_loyalty"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    level_id: Mapped[int] = mapped_column(ForeignKey("loyalty_levels.id"))
    period: Mapped[str] = mapped_column(String(7))   # "2026-11"
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
```

**Листинг 13.14.** Лояльность. Уровень определяется тратами за месяц (`min_monthly_spend`), а `period` фиксирует, за какой месяц он присвоен: без периода невозможно объяснить пользователю, почему в декабре скидка 10%, а в январе снова 0%. Пересчёт — фоновая задача Celery beat раз в месяц: `SUM(amount)` по `payments` со `status=succeeded` за период, выбор максимального подходящего уровня, upsert в `user_loyalty`. Это идеальный кандидат для beat: тяжёлый, редкий, не критичный к секундам.

### В. Рефералка и кэшбэк

Здесь появляется второй баланс — **бонусный**. Причина проста: бонусные кредиты нельзя вывести, они не должны смешиваться с купленными в отчётах о выручке, и у них другой срок жизни. Поэтому в `CreditBalance` добавляется колонка `bonus_balance`, а в `CreditTransaction` — причина `referral_bonus`.

```python
class Referral(Base):
    __tablename__ = "referrals"

    id: Mapped[int] = mapped_column(primary_key=True)
    referrer_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    referee_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True)
    bonus_granted: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
```

**Листинг 13.15.** Рефералка. `referee_id` уникален: один приглашённый засчитывается одному пригласившему, и «накрутить» рефералов, регистрируясь по кругу, нельзя. `bonus_granted` — флаг выплаты: бонус начисляется не в момент регистрации, а после **первой оплаты** приглашённого, иначе рефералка превращается в генератор бесплатных аккаунтов. Фоновая задача проверяет `payments` нового пользователя и выплачивает один раз.

```mermaid
erDiagram
    USERS ||--o{ PAYMENTS : "makes"
    USERS ||--|| CREDIT_BALANCES : "owns"
    USERS ||--o{ CREDIT_TRANSACTIONS : "has"
    USERS ||--o{ PROMO_ACTIVATIONS : "activates"
    PROMO_CODES ||--o{ PROMO_ACTIVATIONS : "activated as"
    USERS ||--o| USER_LOYALTY : "has level"
    LOYALTY_LEVELS ||--o{ USER_LOYALTY : "assigned to"
    USERS ||--o{ REFERRALS : "invites"
    USERS ||--o{ REFERRALS : "was invited"

    PROMO_CODES {
        bigint id PK
        varchar code UK
        enum kind
        numeric value
        int max_activations
    }
    PROMO_ACTIVATIONS {
        bigint id PK
        bigint promo_id FK
        bigint user_id FK
        bigint payment_id FK
    }
    LOYALTY_LEVELS {
        bigint id PK
        varchar name UK
        numeric min_monthly_spend
        numeric discount_percent
    }
    USER_LOYALTY {
        bigint user_id PK_FK
        bigint level_id FK
        varchar period
    }
    REFERRALS {
        bigint id PK
        bigint referrer_id FK
        bigint referee_id FK, UK
        boolean bonus_granted
    }
    CREDIT_BALANCES {
        bigint user_id PK_FK
        numeric balance
        numeric reserved_credits
        numeric bonus_balance
    }
```

**Рис. 13.4.** ER-фрагмент маркетинга. На рисунке видно, что все механики сходятся к `users` и деньгам, но не трогают `ml_requests`: скидки влияют на **цену покупки**, а не на стоимость инференса. Это граница ответственности: ML-модуль по-прежнему списывает `quote_rows`, а откуда взялись кредиты — его не касается.

Теперь расчёт цены. Он должен быть одним местом, где складываются правила, иначе дашборд, вебхук и поддержка посчитают по-разному.

```python
# app/services/pricing.py — продолжение
from dataclasses import dataclass


@dataclass(frozen=True)
class Quote:
    base: Decimal
    discount: Decimal
    total: Decimal
    applied: list[str]


def quote_package(
    package: CreditPackage,
    *,
    promo: PromoCode | None = None,
    loyalty_discount_percent: Decimal = Decimal("0"),
) -> Quote:
    applied: list[str] = []
    total = package.price

    if loyalty_discount_percent > 0:
        total = (total * (100 - loyalty_discount_percent) / 100).quantize(Decimal("0.01"))
        applied.append(f"loyalty:{loyalty_discount_percent}%")

    if promo is not None:
        if promo.kind == PromoKind.AMOUNT:
            total = max(Decimal("0"), total - promo.value)
        else:
            total = (total * (100 - promo.value) / 100).quantize(Decimal("0.01"))
        applied.append(f"promo:{promo.code}")

    return Quote(base=package.price, discount=package.price - total,
                 total=total, applied=applied)
```

**Листинг 13.16.** Расчёт цены. Порядок применения зафиксирован: сначала лояльность, потом промокод — и это не случайность. Если поменять порядок, при промокоде «−100 ₽» и скидке 10% итог будет разным, а значит, разные клиенты (дашборд и вебхук) смогут посчитать по-разному. Порядок — часть контракта, он описывается в спеке биллинга (приложение Б) и тестируется (глава 15). `quantize` до копеек обязателен: `Decimal` не прощает небрежности в деньгах.

Осталось изменить списание, чтобы бонусы тратились первыми. Это правило из брифа, и оно меняет `charge_credits`:

```python
# workers/billing.py — списание с приоритетом бонусов
def charge_with_bonus(session: Session, user_id: int, amount: Decimal) -> None:
    balance = session.execute(
        select(CreditBalance).where(CreditBalance.user_id == user_id).with_for_update()
    ).scalar_one()

    from_bonus = min(balance.bonus_balance, amount)
    from_main = amount - from_bonus

    if balance.balance - balance.reserved_credits < from_main:
        raise InsufficientCredits("not enough main credits")

    balance.bonus_balance -= from_bonus
    balance.balance -= from_main
    session.add(CreditTransaction(
        user_id=user_id, amount=-amount, reason=TransactionReason.ML_REQUEST
    ))
```

**Листинг 13.17.** Списание «сначала бонусы». Смотри на порядок: `from_bonus` ограничен суммой операции и остатком бонусов; остаток идёт с основного баланса, и именно он проверяется на доступность. В журнал пишется одна строка на всю сумму — для пользователя это одно списание, а разбивка по источникам видна в `bonus_balance` и в аудите выплат. Если хочешь видеть разбивку в журнале, добавь поле `source` (`bonus`/`main`) — но тогда одна операция даст две строки, и сверка из листинга 13.12 должна будет их складывать.

```mermaid
flowchart TD
    A["Списание amount"] --> B{"bonus_balance > 0?"}
    B -->|"да"| C["from_bonus = min(bonus, amount)"]
    B -->|"нет"| D["from_bonus = 0"]
    C --> E["from_main = amount - from_bonus"]
    D --> E
    E --> F{"balance - reserved >= from_main?"}
    F -->|"нет"| G["InsufficientCredits → 402/409"]
    F -->|"да"| H["bonus -= from_bonus<br/>balance -= from_main"]
    H --> I["CreditTransaction(-amount, ml_request)"]
```

**Рис. 13.5.** Приоритет списания. На рисунке видно, что бонусы не «скидка на баланс», а отдельный кошелёк, который опустошается первым. Это выгодно продукту: купленные кредиты не сгорают, пока есть бонусные, а бонусные нельзя обналичить. Проверь себя: почему нельзя просто увеличить `balance` на бонусы? Потому что тогда их не отличить от купленных — ни в отчёте о выручке, ни при возврате, ни при истечении срока.

## 13.8. Три правила из брифа

Бриф на проект фиксирует три правила, которые дороже любых красивых таблиц, потому что именно на них ломается биллинг в продакшене.

**Правило первое: приоритет списания.** Бонусы списываются раньше основных кредитов (листинг 13.17). Следствие для поддержки: пользователь с «100 кредитов и 50 бонусных» после операции на 30 увидит «100 и 20», а не «70 и 50». Это надо показывать в интерфейсе (глава 14), иначе первый же тикет будет «куда делись бонусы».

**Правило второе: анти-фрод.** Промокод нельзя активировать дважды, реферала нельзя засчитать дважды, бонус нельзя выплатить дважды. Все три гарантии — на уровне схемы: `UNIQUE(promo_id, user_id)`, `UNIQUE(referee_id)`, `bonus_granted` под блокировкой строки. Логика в коде — вторична; база должна не дать создать дубль даже при двух одновременных запросах.

**Правило третье: правила скидок — в БД, а не в коде.** Проценты лояльности, суммы промокодов, цены пакетов и лимиты тарифов живут в таблицах. Код умеет ответить на вопрос «какая цена для этого пользователя и этого пакета», но не содержит ответа. Это позволяет менять акции без релиза, проводить A/B-тесты цен и объяснять пользователю, почему цена именно такая, — не пересобирая контейнер.

## Резюме

- Перевели монетизацию в данные: пакеты кредитов, тарифы с месячным начислением, цена за строку как функция.
- Сравнили Stripe и ЮKassa и построили поток покупки с асимметрией «ответ ≠ оплата».
- Сделали каталог, покупку и баланс; `Payment` создаётся до шлюза, `yookassa_payment_id` — после.
- Построили вебхук с четырьмя слоями защиты: HMAC, блокировка, журнал событий, перепроверка платежа у шлюза.
- Обеспечили атомарность: `check_credits` для быстрого отказа, резерв под `FOR UPDATE` для точной арифметики.
- Ввели аудит: любое движение денег — запись в `CreditTransaction`; сверка баланса с журналом как метрика.
- Спроектировали три механики: промокоды с уникальностью активации, лояльность с периодом, рефералку с бонусным кошельком.
- Зафиксировали три правила брифа: бонусы первыми, анти-фрод на схеме, правила скидок в БД.

## Состояние репозитория

- **Создано:** `app/api/billing.py` (packages/purchase/balance/webhook), `app/services/billing.py` (`_grant_credits`), `app/services/webhooks.py` (HMAC), `app/services/gateway.py` (`PaymentGateway`, `YooKassaGateway`), `app/services/pricing.py` (`quote_rows`, `quote_package`), `app/models/marketing.py` (промокоды, лояльность, рефералка), `scripts/seed_billing.py`.
- **Дополнено:** `app/models/billing.py` (`CreditPackage`, `PaymentEvent`, `idempotence_key`, `bonus_balance`, причины транзакций); `app/api/deps.py` (`check_credits`); `app/api/ml.py` (зависимость на роутере); `app/core/config.py` (`yookassa_*`, `webhook_secret`, `frontend_url`).
- **Миграции:** `add credit packages and payment events`, `add idempotence key to payments`, `add marketing tables and bonus balance`.
- **Наследует:** `Payment`, `CreditBalance`, `CreditTransaction` из главы 8; резерв из главы 12; `get_current_user` из главы 11.
- **Дальше по нити:** в главе 14 дашборд покажет пакеты и баланс, а страница Billing — кнопку «Купить» с редиректом; в главе 15 вебхук станет главным тест-кейсом биллинга; в главе 17 появится алерт на расхождение сверки.

**Что дальше.** Деньги двигаются, задачи считаются — но пользоваться сервисом можно только через Swagger и `curl`. В главе 14 мы построим дашборд на Streamlit: логин, загрузка CSV, прогресс-бар, история и покупка кредитов, — а рядом внешний REST API `/api/v1/` с ключами, пагинацией и теми же контрактами, что у дашборда.
