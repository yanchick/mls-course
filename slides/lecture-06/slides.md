---
marp: true
html: true
size: "4:3"
paginate: true
math: katex
footer: "Лекция 6 · Биллинг и монетизация · ИТМО"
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
## Лекция 6. Система биллинга и подписок

Ян · ИТМО
Неделя 7 · Модуль М6

---

<!-- _class: outline -->

## План лекции

1. Модели монетизации SaaS
2. Платёжные шлюзы: Yookassa и Stripe
3. Пакеты кредитов и тарифные планы
4. Сценарий покупки: от клика до баланса
5. Вебхуки: idempotency и HMAC
6. Состояния платежа
7. Middleware check\_credits
8. Журнал кредитных транзакций
9. Варианты брифа: промокоды, лояльность, рефералы
10. Практика 6: биллинг

---

## Где мы на карте курса

| Неделя | Модуль | Артефакт | Статус |
|:-:|:-:|---|:-:|
| 5–6 | М4–М5 | auth + очередь | сдан |
| **7** | **М6 · биллинг** | **кредиты и платежи** | **сегодня** |
| 8 | М7 · интерфейсы | дашборд + API | далее |

<div class="alert">М6 — модуль, где сервис начинает <strong>зарабатывать</strong>. Рубрика финала: «УТП, ЦА, финмодель» — финмодель без работающего биллинга не защитить.</div>

---

## Спека модуля М6

<div class="block">
  <div class="title">Spec: М6 — биллинг</div>
  <div class="body">Модели и состояния платежа · эндпоинты purchase/webhook/balance · idempotency и проверка подписи · edge cases (дубликат вебхука, сбой между шлюзом и БД, отрицательный баланс) · acceptance criteria</div>
</div>

---

<!-- _class: lead -->

# Часть 1
## Модели монетизации

---

## Три модели SaaS-монетизации

![Модели монетизации](tikz/monetization-models.svg)

Курс — **кредиты** (pay-per-use) в ядре; freemium и подписка — вокруг него.

---

## Freemium: free tier как маркетинг

<div class="block">
  <div class="title">Зачем отдавать бесплатно</div>
  <div class="body">Free: 100 кредитов/мес — пользователь пробует ценность без риска. Цена для сервиса: реальные расходы на инференс. Ограничители: месячные капы, rate limit, лимит параллельных задач (М5).</div>
</div>

Конверсия free → paid — продуктовая метрика, которую измеряет биллинг.

---

## Ещё две модели — и почему не они

<div class="cols">
<div>

**Только подписка без кредитов**
- тяжёлые пользователи «убивают» сервер
- нет смысла экономить вызовы

</div>
<div>

**Реклама/данные**
- репутационные риски
- не в брифе курса

</div>
</div>

Кредиты — компромисс: платит тот, кто реально грузит модель.


---

## Кредиты: pay-per-use

| Плюс | Минус |
|---|---|
| платят по факту ценности | непредсказуемый счёт у клиента |
| честно для тяжёлых задач | нужен учёт каждого списания |
| легко объяснить (1 кредит = 1 отзыв) | дешёвые операции «разбивают» цену |

1 отзыв = 1 кредит — главное продуктовое решение: **понятная цена**.

---

## Приоритет списания: политика

```
1. monthly_left (сгорает 1-го числа — тратим первым)
2. balance (пакетные — не сгорают, тратим вторым)
3. отказ, если и это не покрыло cost
```

Правило: то, что теряет ценность, тратим первым. Записывается в спеку как <strong>политика списания</strong> — и покрывается тестом.


---

## Подписка: предсказуемые деньги

<div class="example">
  <div class="title">Планы из брифа</div>
  Free: 100 кр/мес, 0 ₽ · Pro: 1000 кр/мес, 499 ₽/мес · пакеты докупаются сверху.
</div>

Подписка даёт прогнозируемый MRR; кредиты гасят пики нагрузки. Вместе — классическая модель «SaaS с overage».

---

## Финмодель: минимум для защиты

| Показатель | Смысл |
|---|---|
| MRR | подписочный доход в месяц |
| ARPU | средний доход на пользователя |
| CAC | сколько стоит привлечь |
| LTV | сколько принесёт за жизнь |

LTV > 3 × CAC — условие живучести. Биллинг (М6) — источник данных, дашборд (М7) — витрина этих цифр.


---

## Матрица: когда что выбирать

| Продукт | Модель | Почему |
|---|:-:|---|
| OpenAI API | кредиты (токены) | каждый вызов стоит вычислений |
| Midjourney | подписка | удобство > учёт каждой картинки |
| Zoom | подписка | фиксированная ценность |

Ваш сервис гибрид: подписка + кредиты + пакеты — как бриф и требует.

---

## Продуктовая упаковка ценности (связь с М0)

<div class="block">
  <div class="title">Что продаём на странице оплаты</div>
  <div class="body">Не «1000 кредитов», а «1000 отзывов, разобранных за минуту». Название пакета, польза, цена, гарантия возврата при ошибке ML — всё это текст, который дизайнит продукт.</div>
</div>

Биллинг — ещё и продуктовый интерфейс: формулировки цен влияют на конверсию.


---

<!-- _class: lead -->

# Часть 2
## Платёжные шлюзы

---

## Роль платёжного шлюза

<div class="block">
  <div class="title">Мы не принимаем карты сами</div>
  <div class="body">PCI DSS, споры, возвраты — всё это делает шлюз. Наш код: «создай платёж на 400 ₽» → «получи подтверждение через вебхук» → «начисли кредиты».</div>
</div>

Шлюз — внешний модуль, с которым говорим через API + вебхуки.

---

## Sandbox: как безопасно разрабатывать

```python
settings.yookassa_shop_id = "test_shop"
settings.yookassa_secret  = "test_..."
```

- sandbox-ключи в `.env` — тот же код, фейковый шлюз
- платежи не берут реальные деньги
- переход на прод = смена env, не кода

Конфигурация вместо ветвлений: код не знает, в каком он окружении.


---

## Yookassa vs Stripe

| | Yookassa | Stripe |
|---|:-:|:-:|
| регион | **РФ, карты РФ, СБП** | международный |
| валюты | ₽ | $, €, десятки |
| идентификация | ИП/ООО РФ | нужен юридический носитель |
| для курса | **sandbox из коробки** | тоже sandbox |

Выбор — из брифа: Yookassa sandbox, контракт абстрагируем интерфейсом.

---

## Абстракция шлюза: интерфейс

```python
class PaymentGateway(Protocol):
    async def create_payment(self, amount_rub, metadata) -> str
    async def verify_webhook(self, raw, headers) -> WebhookEvent
```

- биллинг зависит от интерфейса, не от Yookassa напрямую
- тесты подменяют gateway фейковым (как репозитории в М3)
- смена шлюза = одна реализация, не переписывание биллинга


---

## Двусторонний обмен с шлюзом

<div class="mermaid">
flowchart LR
  API["наш API<br/>/billing/purchase"] -->|"создать платёж"| G["Yookassa"]
  G -->|"payment\_url"| API
  U["пользователь"] -->|"платит"| G
  G -->|"webhook: payment.succeeded"| API
  API -->|"начислить кредиты"| DB[("PostgreSQL")]
  style API fill:#1B50A0,color:#fff
  style G fill:#123A75,color:#fff
</div>

Первое направление — запросы; второе — события шлюза. Модель «request + webhook» повторится в деплое и интеграциях.

---

<!-- _class: lead -->

# Часть 3
## Пакеты и тарифы

---

## Пакеты кредитов (из брифа)

| Пакет | Кредиты | Цена |
|:-:|:-:|:-:|
| Стартовый | 100 | 50 ₽ |
| Большой | 1000 | 400 ₽ |

- цена за кредит падает с ростом пакета (стимул покупать больше)
- `CreditPackage` — таблица справочников, сидируется в М3
- покупка пакета не отменяет подписку: они независимы

---

## Эндпоинты биллинга

| Эндпоинт | Что делает |
|---|---|
| GET `/billing/packages` | список пакетов и планов |
| POST `/billing/purchase` | создаёт платёж, возвращает payment\_url |
| POST `/billing/webhook` | приём события шлюза |
| GET `/billing/balance` | текущий баланс и резервы |

Все — под auth из М4; webhook дополнительно защищён подписью.

---

## Purchase: что ещё нужно клиенту

```
POST /billing/purchase  → 200 {"payment_url": "..."}
```

- клиент делает redirect на payment\_url
- после оплаты шлюз возвращает пользователя на return\_url
- но статус узнаёт <strong>вебхуком</strong>, не возвратом пользователя

Возврат пользователя — UX; вебхук — деньги. Не смешиваем.


---

## GET /billing/balance

```json
{
  "balance": 845,
  "reserved": 10,
  "monthly_credits_left": 155,
  "plan": "Pro"
}
```

Один ответ для дашборда и Telegram-бота: и то, и другое — клиент одного API (М7).

---

## История баланса: зачем она нужна

```
GET /billing/history
→ [{amount: +100, reason: "purchase:pay_12", ts: ...},
   {amount: -5,  reason: "ml:request:431", ts: ...}]
```

- споры с пользователями решаются журналом
- дашборд М7 рисует движение кредитов
- аудит утечки/бага — по reason'ам


---

<!-- _class: lead -->

# Часть 4
## Сценарий покупки

---

## Полный сценарий покупки кредита

![Сценарий покупки](tikz/purchase-flow.svg)

Ключевое: начисление происходит **только** по вебхуку, не по «надежда что оплата прошла».

---

## Код: создание платежа

```python
@app.post("/billing/purchase")
async def purchase(pkg_id: int,
                   user = Depends(get_current_user),
                   db = Depends(get_db)):
    pkg = await packages_repo.get(db, pkg_id)
    payment = await yookassa.create_payment({
        "amount": {"value": f"{pkg.price_rub}.00",
                   "currency": "RUB"},
        "confirmation": {"type": "redirect"},
        "metadata": {"user_id": user.id,
                     "package": pkg.id,
                     "idem": str(uuid4())},
    })
    await payments_repo.create(db, user.id, payment.id,
                               pkg.price_rub)
    return {"payment_url": payment.confirmation.confirmation_url}
```

`metadata` — наш мост: шлюз вернёт его в вебхуке.

---

## Начисление кредитов

```python
async def grant_credits(db, user_id, credits, payment_id):
    async with db.begin():
        await db.execute(
            update(CreditBalance)
            .where(CreditBalance.user_id == user_id)
            .values(balance=CreditBalance.balance + credits))
        db.add(CreditTransaction(user_id=user_id,
               amount=credits, reason=f"purchase:{payment_id}"))
```

Тот же шаблон, что refund в М3: баланс + журнал, одной транзакцией.

---

## Три проверки перед начислением

1. **Подпись** — это действительно шлюз
2. **Статус события** — payment.succeeded, не waiting
3. **Статус платежа у нас** — не terminal

Только все три → начислить. Любая провалена → не начислять.

---

## Ответы вебхука: контракт

| Ситуация | Ответ |
|---|:-:|
| ок, обработали | 200 |
| дубликат события | 200 (шлюз должен увидеть успех) |
| плохая подпись | 403 |
| наш внутренний сбой | 500 → шлюз повторит |

Тонкость: дубликат отвечает <strong>200</strong>, иначе шлюз ретраит вечно.

---

## Два баланса: подписочный и пакетный

```python
class CreditBalance(Base):
    ...
    balance: Mapped[int]          # купленные пакетные
    monthly_left: Mapped[int]     # из подписки
    reserved_credits: Mapped[int] # «в очереди» (М5)
```

- списание: сначала monthly\_left, затем balance
- инвариант: monthly\_left + balance - reserved >= 0
- оба движения — в журнале с reason


---

<!-- _class: lead -->

# Часть 5
## Вебхуки: надёжность

---

## Что такое вебхук и почему он ненадёжен

<div class="mermaid">
sequenceDiagram
  participant G as Yookassa
  participant A as /billing/webhook
  G->>A: POST payment.succeeded
  A-->>G: 200 OK
  Note over G,A: сеть мигнула — G не увидел 200
  G->>A: POST ещё раз (retry)
  A-->>G: 200 OK (дважды!)
</div>

Шлюз ретрает события: один и тот же платёж может прийти **много раз**. Дважды начислить кредиты = подарить деньги.

---

## Откуда ретраи: поведение шлюза

- недоступность нашего endpoint'а → повтор через минуты/часы
- политика шлюза: до успешного 200 или N попыток
- значит endpoint должен быть <strong>дешёвым и идемпотентным</strong>

Наш вебхук — самый нагруженный публичный эндпоинт: без auth, без лимитов, но с подписью.


---

## Idempotency: дубль = «уже сделали»

```python
@app.post("/billing/webhook")
async def webhook(event: WebhookIn, db = Depends(get_db)):
    if await payments_repo.already_processed(db,
                                             event.object.id):
        return {"status": "ok"}     # дубль молча ок
    ...
```

`Payment.status` в БД — наш журнал «что обработано». Повторное событие находит запись в terminal-статусе и отвечает 200.

---

## Проверка подлинности: HMAC

![HMAC подпись](tikz/webhook-hmac.svg)

Только шлюз (и наш сервер) знают секрет → фейковый вебхук не начислит кредиты.

---

## Что проверяет и что не проверяет подпись

| Подпись защищает | Подпись НЕ защищает |
|---|:-:|
| от фейковых событий | от ретраев легитимного события |
| от подмены суммы | от «правильного» события при нашем сбое |

Поэтому подпись — первая линия, идемпотентность — вторая. Обе обязательны.


---

## Код: проверка подписи

```python
def verify_signature(raw_body: bytes,
                     received: str,
                     secret: str) -> bool:
    expected = hmac.new(secret.encode(), raw_body,
                        hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, received)
```

`compare_digest` — константное время: защита от timing-атак. Endpoint принимает **raw body**, не распарсенный.

---

## Порядок обработки вебхука

```python
raw = await request.body()
if not verify_signature(raw, request.headers["X-Signature"],
                        settings.yk_webhook_secret):
    raise HTTPException(403)

event = WebhookIn.model_validate_json(raw)
```

Подпись до парсинга: распарсить «наш» JSON и потом проверять — уже поздно.

---

## Где хранить секрет вебхука

- `.env`-файл: `YK_WEBHOOK_SECRET`
- окружение контейнера (М8)
- <strong>никогда</strong>: код, git, логи, ответы API

Ротация — как jwt\_secret из М4: шлюзу сообщаем новый, старый держим одно обновление.


---

<!-- _class: lead -->

# Часть 6
## Состояния платежа

---

## Машина состояний Payment

![Состояния платежа](tikz/payment-states.svg)

Terminal-статусы: succeeded, failed, canceled — из них начисления/отказы не меняются повторно.

---

## Код переходов

```python
async def apply_event(db, payment_id, new_status):
    p = await payments_repo.get(db, payment_id)
    if p.status in ("succeeded", "failed", "canceled"):
        return                      # terminal — дубль не страшен
    p.status = new_status
    if new_status == "succeeded":
        await grant_credits(db, p.user_id, p.credits, p.id)
```

Функция идемпотентна по построению: terminal-статус — «короткое замыкание».

---

## Альтернатива: таблица processed\_events

```python
class ProcessedWebhook(Base):
    __tablename__ = "processed_webhooks"
    event_id: Mapped[str] = mapped_column(unique=True)
    processed_at: Mapped[datetime]
```

- вставка события → уникальный индекс отпугивает дубли
- конфликт вставки = «уже обработали»
- полезно, когда платежей много и по разным типам событий

Один из двух механизмов обязателен; для курса достаточно статусов Payment.


---

## Что если сбой между шлюзом и нами

<div class="example">
  <div class="title">Платёж прошёл, вебхук не дошёл</div>
  Пользователь заплатил, кредиты не начислены — самая дорогая ошибка сервиса.
</div>

Защита:
1. шлюз ретрает вебхуки — главное, чтобы endpoint отвечал 200
2. сверка: фоновая задача периодически запрашивает статус «подвисших» платежей
3. алерт М9: платежи в pending дольше X минут

---

<!-- _class: lead -->

# Часть 7
## Списание за ML-запрос

---

## Middleware check\_credits

```python
async def check_credits(user, db, cost):
    bal = await credits_repo.get(db, user.id)
    if bal.balance < cost:
        raise HTTPException(402,
            "Недостаточно кредитов, пополните баланс")
```

- 402 Payment Required — правильный код для «денег нет»
- проверка до постановки в очередь (М5)
- стоимость: из тарифа или пакета (ML-операция по прайсу)

---

## Прайсинг ML-операций

```python
PRICES = {
    "sentiment_single": 1,
    "sentiment_batch_100": 50,
    "sentiment_batch_1000": 400,
}
```

- цена — из конфига, не из кода задачи
- большие батчи — со скидкой (стимул)
- изменение прайса — релиз конфига, не «залез в код»

Прайс — тоже контракт: он в спеке и в тестах.


---

## Списание и задача: чья это зона

<div class="mermaid">
flowchart TD
  A["POST /ml/submit"] --> B["check\_credits<br/>(billing)"]
  B --> C["резерв кредитов<br/>(billing API)"]
  C --> D["задача в очередь<br/>(М5)"]
  D -->|"успех"| E["списание резерва"]
  D -->|"неудача"| F["возврат резерва"]
  style B fill:#1B50A0,color:#fff
  style C fill:#123A75,color:#fff
</div>

Биллинг владеет деньгами; Celery владеет задачами. Взаимодействие — через функции репозитория кредитов, не через SQL в воркере.

---

## Журнал CreditTransaction

```python
class CreditTransaction(Base):
    __tablename__ = "credit_transactions"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    amount: Mapped[int]                    # +10 / -5
    reason: Mapped[str]                    # purchase / ml / refund
    payment_id: Mapped[str | None]
    created_at: Mapped[datetime]
```

Инвариант из М3: сумма журнала = текущий баланс. Тест это доказывает.

---

## Тест инварианта: журнал = баланс

```python
async def test_journal_matches_balance(db, uid):
    await random_billing_storm(uid)     # покупки, списания, рефанды

    b = await balance(db, uid)
    j = await journal_sum(db, uid)
    assert b == j
```

Billing-storm тест: случайная смесь операций, инвариант в конце. Ловит почти все ошибки биллинга разом.

---

## Проверка баланса и списание: атомарность

```python
result = await db.execute(
    update(CreditBalance)
    .where(CreditBalance.user_id == uid,
           CreditBalance.balance >= cost)
    .values(balance=CreditBalance.balance - cost)
    .returning(CreditBalance.balance))
if result.rowcount == 0:
    raise NotEnoughCreditsError()
```

Тот же атомарный UPDATE из М3 — здесь он становится биллинговой логикой.

---

## Возврат кредитов при отказе ML: чья зона

<div class="mermaid">
flowchart LR
  W["воркер: задача failed"] -->|"вызов функции"| BR["billing repo.refund"]
  BR --> T["транзакция: возврат + журнал"]
  T --> DB[("PostgreSQL")]
  style BR fill:#1B50A0,color:#fff
</div>

Воркер не знает SQL — он вызывает функцию биллинга. Границы модулей живут и внутри воркера.



---

## Месячные капы подписки

<div class="block">
  <div class="title">Как считаем</div>
  <div class="body">Pro: 1000 кр/мес. 1-го числа — пополнение подписочного пакета. Докупленные пакетные кредиты — отдельно, сгорают по своим правилам. В балансе различаем <code>monthly_left</code> и <code>bundle_left</code>.</div>
</div>

Упрощённо для курса: два поля в CreditBalance — но различие честное и тестируемое.

---

## Месячный пересчёт: когда и как

<div class="mermaid">
flowchart LR
  C["cron 1-го числа"] --> T["задача Celery"]
  T --> Q["для каждого активного пользователя"]
  Q --> S["monthly\_left = план.credits\_per\_month"]
  S --> J["запись в журнал: reason=monthly\_reset"]
  style T fill:#1B50A0,color:#fff
</div>

Celery-задача с расписанием (celery beat) — это ещё и мост к фоновым пересчётам варианта Б (лояльность).


---

<!-- _class: lead -->

# Часть 8
## Варианты брифа

---

## Вариант А: промокоды

![Промокоды](tikz/promo-codes.svg)

Fix-скидка или %; одноразовые и многоразовые; срок действия; валидация **до** создания платежа.

---

## Промокоды: модель

```python
class PromoCode(Base):
    code: Mapped[str] = mapped_column(unique=True)
    discount_percent: Mapped[int | None]
    discount_fixed: Mapped[int | None]
    max_uses: Mapped[int | None]
    used_count: Mapped[int] = mapped_column(default=0)
    expires_at: Mapped[datetime | None]
```

- валидация: существует, не истёк, used\_count < max\_uses
- использование: атомарный `UPDATE ... WHERE used_count < max_uses`
- edge case из спеки: два пользователя применяют одноразовый код одновременно


---

## Вариант Б: уровни лояльности

<div class="mermaid">
flowchart LR
  T["фоновая задача,<br/>1-е число"] --> S["считаем активность<br/>за месяц"]
  S --> L1["Bronze: 0%"]
  S --> L2["Silver: 5%"]
  S --> L3["Gold: 10% скидка"]
  L1 --> N["пересчёт уровня<br/>и уведомление"]
  L2 --> N
  L3 --> N
  style T fill:#1B50A0,color:#fff
</div>

Пересчёт — фоновая задача (Celery из М5!), скидка — коэффициент при создании платежа.

---

## Уровни лояльности: edge cases варианта Б

- пользователь за месяц ничего не потратил → понижение? (мягкое: уведомить, не менять)
- два уровня одновременно для одного заказа? (фиксируем уровень на момент создания платежа)
- пересчёт упал → данные на прошлый месяц (идемпотентный пересчёт)

Каждый пункт — запись в спеке: именно за это финальная рубрика даёт баллы.


---

## Вариант В: рефералы и кэшбэк

<div class="block">
  <div class="title">Два баланса</div>
  <div class="body">Основной (купленные кредиты) и бонусный (реферальный кэшбэк). Правило списания: сначала бонусный, затем основной. Плюс: приглашённый сделал первый платёж → пригласившему бонус.</div>
</div>

Экспертный вариант: требует аккуратного журнала, но это отличный материал для защиты.

---

## Рефералы: модель

```python
class Referral(Base):
    inviter_id: Mapped[int]
    invitee_id: Mapped[int]
    bonus_granted: Mapped[bool] = mapped_column(default=False)
```

- приглашённый первый платёж → транзакция: бонус пригласившему
- бонус в bonus\_balance, списание — приоритет бонусного
- флаг bonus\_granted — идемпотентность события «первый платёж»


---

## Как выбрать вариант

| Вариант | Сложность | Риск |
|:-:|:-:|:-:|
| А: промокоды | низкая | почти нет |
| Б: лояльность | средняя | пересчёт уровня |
| В: рефералы | высокая | два баланса, приоритеты |

<div class="alert">Из брифа — <strong>одна на выбор</strong>. Лучше сделанный А, чем наполовину В. Вариант честно фиксируется в спеке М6.</div>

---

## Что делает вариант А «низким» по сложности

- одна таблица + один эндпоинт валидации
- переиспользует: атомарный UPDATE (М3), транзакции (М3), конфиг (М1)
- тесты — по шаблону гонки из М3

Правильный выбор варианта = переиспользовать то, что уже построено.

---

## Списание при пакетных задачах

```
submit 500 отзывов × 1 кр = 500 кредитов
```

- резерв 500 до постановки в очередь
- при частичном успехе: списываем по факту обработанных батчей
- краевой случай в спеке: сервис упал на 300-м отзыве — списываем 300 или 0?

Решение записать в спеке М6 — это и есть продуктовое мышление.

---

## Refund без юзера: возврат денег (обзорно)

- если оплата прошла, а сервис не смог (ML сломался катастрофически) — возврат через шлюз
- `refund(payment_id)` — шлюз возвращает деньги пользователю
- журнал: отрицательная транзакция + reason=refund

Для курса — упоминание в спеке; реализация — необязательный stretch.



---

<!-- _class: quiz -->

**Проверка понимания**

1. Почему начисление кредитов только в вебхуке, а не в ответе на purchase?
2. Что защищает от «подарка денег» при повторном вебхуке?
3. Почему `hmac.compare_digest`, а не `==`?

---

<!-- _class: lead -->

# Часть 9
## Режим «агент + ревью»

---

## Особенности ревью биллинга

<div class="block">
  <div class="title">Самая опасная генерация курса</div>
  <div class="body">Агент отлично пишет «обычную» логику платежей, но: забывает raw body для подписи, теряет транзакционность начисления, путает webhook retry с бизнес-ошибкой.</div>
</div>

Ревью по чек-листу — обязательный этап, не «посмотрел и ок».

---

## Спека М6: промпт агенту

```text
Реализуй биллинг по specs/m6-billing.md:
- эндпоинты: packages, purchase, webhook, balance
- Yookassa sandbox: create_payment, metadata c user_id,
  package, idem
- webhook: HMAC до парсинга (raw body), idempotency по
  статусам Payment, начисление транзакцией с журналом
- check_credits: 402, атомарное списание
Тесты: дубликат вебхука, плохая подпись, 402, инвариант
журнал=баланс.
```



---

## Чек-лист ревью биллинга

1. Подпись проверяется до парсинга, raw body
2. `compare_digest` для HMAC
3. Начисление в транзакции с журналом
4. Terminal-статусы коротко замыкают дубли
5. payment\_id уникален в БД
6. Ошибки не раскрывают детали шлюза клиенту
7. 402/409/403 различаются осмысленно
8. Тесты: дубликат вебхука, фейковая подпись, сбой между шагами

---

<!-- _class: lead -->

# Часть 10
## Практика 6

---

## Практика 6: что делаем

<div class="block">
  <div class="title">Задание недели</div>
  <div class="body">
  1) эндпоинты packages / purchase / webhook / balance ·
  2) Yookassa sandbox: создание платежа + payment\_url ·
  3) вебхук с проверкой HMAC и идемпотентностью ·
  4) начисление кредитов транзакцией с журналом ·
  5) middleware check\_credits на ML ·
  6) + один вариант из брифа (А/Б/В).
  </div>
</div>

Режим: **агент + ревью**.

---

## Sandbox-демонстрация практики

1. Swagger: login → packages → purchase → payment\_url
2. Оплата в sandbox-интерфейсе Yookassa
3. Вебхук приходит → баланс вырос
4. Повтор вебхука вручную (curl) → баланс не меняется
5. Плохая подпись (curl) → 403
6. ML-запрос без кредитов → 402

Каждый шаг = строка acceptance criteria из спеки.


---

## Критерии приёмки практики 6

| # | Критерий | Проверка |
|:-:|---|---|
| 1 | purchase возвращает payment\_url в sandbox | Swagger |
| 2 | вебхук с верной подписью начисляет кредиты | тест |
| 3 | повторный вебхук не дублирует начисление | тест |
| 4 | вебхук с плохой подписью → 403 | тест |
| 5 | 402 на ML без кредитов | тест |
| 6 | журнал транзакций сходится с балансом | тест-инвариант |
| 7 | вариант брифа работает по спеке | демонстрация |

---

## Типичные ошибки недели

1. Подпись после парсинга JSON → любой «шлюз» начислит кредиты
2. Начисление вне транзакции → баланс без журнала
3. Нет идемпотентности → дубликаты вебхуков дарят деньги
4. payment\_id не уникален → сломанная сверка
5. Проверка баланса в конце, а не до постановки задачи

---

## Итоги лекции

<div class="block">
  <div class="title">Что вы теперь умеете</div>
  <div class="body">
  - выбирать модель монетизации и объяснять её
  - интегрировать шлюз: purchase → payment\_url → вебхук
  - защищать вебхуки подписью и идемпотентностью
  - списывать/начислять кредиты транзакциями с журналом
  - строить маркетинговую механику поверх честного ядра
  </div>
</div>

---

## Анонс лекции 7

<div class="block">
  <div class="title">М7: Интерфейсы и внешний API</div>
  <div class="body">Streamlit: state, формы, прогресс-бары · страницы Dashboard/New Request/History/Billing · Telegram-бот (опционально) · REST API с пагинацией и фильтрами · API-ключи для внешних клиентов · один бэкенд — много клиентов.</div>
</div>

**К следующей паре:** sandbox-покупка начисляет кредиты, вебхук идемпотентен.

---

<!-- _class: quiz -->

## Финальный квиз

<div class="quiz">1. Пользователь дважды нажал «Купить». Опишите путь обоих запросов и почему кредиты начислятся ровно один раз.<br><br>2. Вебхук приходит с верной подписью, но платёж в БД уже succeeded. Что происходит и почему это не баг?<br><br>3. Выберите вариант брифа и сформулируйте один edge case, который вы обязаны записать в спеку.</div>

---

<!-- _class: lead -->

# Спасибо
## Вопросы?

*«Каждый вебхук приходит дважды. Биллинг — это код, который это принял заранее.»*

**К следующей паре:** биллинг в sandbox + вариант брифа.

<script src="https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.min.js"></script>
<script>mermaid.initialize({startOnLoad: true, theme: "default"});</script>
