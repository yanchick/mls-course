---
marp: true
html: true
size: "4:3"
paginate: true
math: katex
footer: "Лекция 5 · Celery и обработка ML-задач · ИТМО"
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
## Лекция 5. Celery и обработка тяжёлых ML-задач

Ян · ИТМО
Неделя 6 · Модуль М5

---

<!-- _class: outline -->

## План лекции

1. Проблема: долгий inference блокирует API
2. Архитектура Celery: broker, worker, backend
3. Задача process\_ml\_request
4. Retry с экспоненциальной задержкой
5. Прогресс: update\_state
6. Лимиты: 3 параллельные задачи на пользователя
7. Сохранение результатов
8. Мониторинг: Flower и Prometheus
9. Режим «агент + ревью»: спека очереди
10. Практика 5: ML-очередь

---

## Где мы на карте курса

| Неделя | Модуль | Артефакт | Статус |
|:-:|:-:|---|:-:|
| 4–5 | М3–М4 | БД + auth | сдан |
| **6** | **М5 · очередь** | **асинхронный ML-конвейер** | **сегодня** |
| 7 | М6 · биллинг | кредиты и платежи | далее |

<div class="alert">Сегодня сервис становится <strong>настоящим ML-сервисом</strong>: пользователь отправляет работу и получает её в фоне — как в Midjourney («position #142» из Лекции 1).</div>

---

## Спека модуля М5

<div class="block">
  <div class="title">Spec: М5 — очередь</div>
  <div class="body">Задача process\_ml\_request · retry с backoff · прогресс и статусы · лимит 3 задачи на пользователя · edge cases (воркер умер, Redis лежал, задача зависла) · acceptance criteria</div>
</div>

Режим: **агент + ревью**. Спека пишете до промпта агенту.

---

## Что в спеке М5 «доказывает» понимание

- разделение transient/permanent с примерами своего сервиса
- формула лимита: откуда берётся «3» (конфиг тарифа)
- сценарий дубликата submit и его разруливание
- измеримые non-functional: submit < 200 мс, задача < 120 с

Спека, где всё «очевидно», не отвечает ни на один вопрос ревью.


---

<!-- _class: lead -->

# Часть 1
## Проблема: долгий inference в HTTP

---

## Что происходит при синхронном инференсе

![Синхронный инференс](tikz/sync-blocking.svg)

Пока модель считает 30 секунд, соединение висит. 100 таких пользователей = 100 открытых соединений и ни одного ответа.

---

## Три вида потерь от синхронного подхода

| Потеря | Механика |
|---|---|
| таймауты клиента | браузер обрывает через 30–60 с — работа пропала |
| блокировка worker'ов uvicorn | обычные CRUD-запросы тоже ждут |
| нет прогресса | пользователь не знает: «работает или умерло?» |

<div class="alert">Плюс повторные попытки клиента: пользователь жмёт «отправить» ещё раз → модель считает <strong>вдвое</strong> больше.

---

## Пользовательский опыт: две версии

<div class="cols">
<div>

**Синхронно**
- кнопка «крутится» 40 секунд
- закрыл вкладку — потерял
- ошибка таймаута — «что было-то?»

</div>
<div>

**С очередью**
- «принято, идёт работа, 25%»
- закрыл вкладку — результат в истории
- ошибка — «задача не удалась, кредиты возвращены»

</div>
</div>

Очередь меняет не только скорость, но и <strong>честность</strong> сервиса перед пользователем.
</div>

---

## Решение: очередь

<div class="mermaid">
flowchart LR
  U["Пользователь"] -->|"POST /ml/submit"| API["FastAPI"]
  API -->|"задача"| Q[("Redis<br/>broker")]
  API -->|"task_id, мгновенно"| U
  Q --> W["Celery worker<br/>Predictor.predict"]
  W -->|"результат"| DB[("MLRequest<br/>в PostgreSQL")]
  U -->|"GET /ml/status"| API
  API --> DB
  style API fill:#1B50A0,color:#fff
  style W fill:#123A75,color:#fff
</div>

API лишь принимает и отвечает `task_id`; модель считает в отдельном процессе.

---

## Три уровня масштабирования инференса

<div class="cols">
<div>

**Вертикальный**
- больше воркеров в контейнере
- быстрее CPU

</div>
<div>

**Горизонтальный**
- `docker compose up --scale worker=3`
- очередь раздаёт честно (prefetch=1)

</div>
</div>

<div class="block">
  <div class="title">Плюс третий: пакетирование</div>
  <div class="body">Батч из 50 отзывов быстрее, чем 50 одиночных вызовов. Задачи дробятся на батчи — win из М2 работает и в очереди.</div>
</div>

---

## Что это даёт сразу

<div class="cols">
<div>

**Пользователю**
- мгновенный ответ
- прогресс-бар
- «позиция в очереди» как в Midjourney

</div>
<div>

**Сервису**
- API остаётся отзывчивым
- worker'ы масштабируются отдельно
- retries и лимиты — центрально

</div>
</div>

---

<!-- _class: lead -->

# Часть 2
## Архитектура Celery

---

## Три компонента: broker, worker, backend

![Celery архитектура](tikz/celery-architecture.svg)

Broker передаёт сообщения, worker считает, backend хранит результаты.

---

## Redis как broker: почему он

- уже в стеке (М1, rate limiting в М4)
- простая семантика очередей
- Celery «из коробки»: `broker='redis://...'`

Альтернатива RabbitMQ — надёжнее для огромных объёмов; в нашем масштабе Redis достаточно, и он же даст нам счётчики лимитов.

---

## FastAPI BackgroundTasks: когда НЕ достаточно

```python
# из FastAPI
background_tasks.add_task(heavy_predict, texts)
```

| | BackgroundTasks | Celery |
|---|:-:|:-:|
| где выполняется | в том же процессе | отдельные воркеры |
| переживает рестарт API | нет | **да** |
| retry/лимиты/Flower | нет | да |
| для ML-сервиса | мелочь после ответа | **наш случай** |

BackgroundTasks умирают вместе с uvicorn — а тяжёлые задачи именно переживают рестарты.


---

## Приложение Celery: workers/celery\_app.py

```python
from celery import Celery

celery_app = Celery(
    "mlsvc",
    broker="redis://localhost:6379/0",
    backend="db+postgresql://.../mlsvc",
    include=["workers.ml_tasks"],
)

celery_app.conf.update(
    task_track_started=True,
    worker_prefetch_multiplier=1,
)
```

`include` — где искать задачи; `prefetch=1` — честная раздача задач.

---

## Prefetch: почему prefetch\_multiplier=1

<div class="example">
  <div class="title">Плохо: prefetch=10</div>
  Воркер забирает 10 задач «про запас». 9 из них ждут, пока он доделает первую тяжёлую — а другие воркеры простаивают.
</div>

prefetch=1: воркер берёт задачу только когда свободен. Для длинного ML это критично.

---

## Concurrency воркера

```bash
celery -A workers.celery_app worker   --concurrency=4
```

- 4 процесса-воркера внутри контейнера
- модель в памяти каждого процесса: 4 × 12 МБ — ок для sklearn
- для тяжёлых моделей: concurrency=1–2 и больше контейнеров


---

## Задача: workers/ml\_tasks.py

```python
@celery_app.task(bind=True, name="ml.process")
def process_ml_request(self, user_id, request_id, texts):
    predictor = get_predictor()        # кэш процесса
    result = predictor.predict_batch(texts)
    save_result(request_id, result)    # PostgreSQL
    return {"request_id": request_id,
            "count": len(result)}
```

Задача — обычная функция с декоратором. bind\_=True даёт доступ к `self` (retry, state).

---

## Схема потоков данных задачи

<div class="mermaid">
flowchart TD
  T["задача: user\_id, request\_id, texts"] --> V["валидация входа<br/>(повторная, в воркере)"]
  V --> B["батчи по 50"]
  B --> I["predict\_batch"]
  I --> SP["save\_partial → MLRequest"]
  SP -->|"ещё батчи"| B
  B -->|"конец"| F["update\_state PROGRESS → 100%"]
  F --> D["статус done в БД"]
  style T fill:#1B50A0,color:#fff
  style D fill:#123A75,color:#fff
</div>

Воркер валидирует ещё раз: между submit и выполнением могло «испортиться» всё что угодно.


---

## Модель в памяти воркера

<div class="block">
  <div class="title">Загрузили один раз на процесс</div>
  <div class="body">`get_predictor()` с `lru_cache` (М2) — модель живёт в процессе воркера между задачами. Загрузка 2 секунды случается при старте воркера, а не на каждой задаче.

---

## Холодный старт воркера

<div class="example">
  <div class="title">Что происходит при `docker compose up`</div>
  Контейнер → импорт воркера → загрузка модели (2–5 с) → соединение с Redis и БД → готовы. Увеличивая масштаб, учитываем: каждый новый воркер греется заново.
</div>

Плюс один аргумент, почему модель лёгкая (М2): скейл воркеров не «замораживает» очередь на минуты.

---

## Что бы сломалось без очереди: сводка

| Симптом | Причина |
|---|:-:|
| 502 при 10 пользователях | воркеры заблокированы |
| «двойные» результаты | повторные submit без idempotency |
| история «висит» | нет обновления статуса |
| деньги «исчезают» | нет refund при failure |

Каждая строчка из этой таблицы — реальный кейс студенческого проекта без М5.

</div>
</div>

---

<!-- _class: lead -->

# Часть 3
## Эндпоинты submit и status

---

## POST /ml/submit: принять и вернуть task\_id

```python
@app.post("/ml/submit")
async def submit(req: SubmitIn,
                 user = Depends(get_current_user),
                 db = Depends(get_db)):
    check_user_task_limit(user.id, db)     # ≤ 3 активных
    request_id = await create_ml_request(db, user.id, req)
    task = process_ml_request.delay(user.id, request_id,
                                    req.texts)
    return {"task_id": task.id,
            "request_id": request_id}
```

Эндпоинт делает 3 быстрые операции и возвращает идентификаторы.

---

## Idempotency-Key на submit

```python
@app.post("/ml/submit")
async def submit(req: SubmitIn,
                 idem_key: str | None = Header(None),
                 ...):
    existing = await find_by_idem(user.id, idem_key)
    if existing:
        return existing          # повтор = прежний task_id
```

- клиент ретрает сеть → не создаёт дубли
- ключ живёт в MLRequest отдельным полем
- это же ключ станет idempotency у платежей (М6) — один паттерн на курс


---

## GET /ml/status/{task\_id}

```python
@app.get("/ml/status/{task_id}")
async def status(task_id: str,
                 user = Depends(get_current_user)):
    res = AsyncResult(task_id, app=celery_app)
    return {"state": res.state,
            "meta": res.info if res.info else {}}
```

Состояния: PENDING → STARTED → PROGRESS → SUCCESS / FAILURE.

---

## Связь статусов с таблицей М3

| Celery state | MLRequest.status | Видит пользователь |
|---|:-:|---|
| PENDING | pending | «в очереди» |
| STARTED | processing | «в работе» |
| PROGRESS | processing + meta | «25/50/75%» |
| SUCCESS | done | «готово, скачать» |
| FAILURE | failed | «ошибка, кредиты вернулись» |

Две системы статусов согласованы в спеке — иначе дашборд покажет чепуху.


---

## Цикл жизни MLRequest

<div class="mermaid">
flowchart LR
  P["pending<br/>(submit)"] --> S["started<br/>(worker взял)"]
  S --> G["progress 25/50/75%"]
  G --> D["done<br/>(результат в БД)"]
  S --> F["failed<br/>(retry исчерпан)"]
  F --> R["кредиты возвращены"]
  style P fill:#1B50A0,color:#fff
  style D fill:#123A75,color:#fff
</div>

Статус в БД — источник правды для истории (М3), Celery state — для realtime-опроса.

---

## Почему два места для статуса, а не одно

<div class="cols">
<div>

**Celery state (Redis/backend)**
- realtime, обновляется в рантайме
- может «забыться» при чистке Redis

</div>
<div>

**MLRequest (PostgreSQL)**
- вечная история
- источник для дашборда и аналитики

</div>
</div>

Итог: Celery — «сторож», БД — «архив».

---

## Валидация входа в submit

```python
class SubmitIn(BaseModel):
    texts: list[str] = Field(min_length=1, max_length=5000)
```

- пустой список → 422 до постановки в очередь
- слишком большой список → 422, не «молчаливый» запуск на 4 часа
- лимит размера — часть контракта спеки, а не «постфактум»


---

## Прогресс: update\_state

```python
@celery_app.task(bind=True)
def process_ml_request(self, user_id, request_id, texts):
    total = len(texts)
    for i in range(0, total, 50):
        batch = texts[i:i+50]
        part = predictor.predict_batch(batch)
        save_partial(request_id, part)
        self.update_state(state="PROGRESS",
                          meta={"current": min(i+50, total),
                                "total": total})
```

Дашборд (М7) рисует прогресс-бар по этому meta.

---

## Polling статуса: контракт

```
GET /ml/status/{task_id}
→ 200 {"state": "PROGRESS", "meta": {"current": 250, "total": 1000}}
→ 200 {"state": "SUCCESS", "meta": {"request_id": 42}}
→ 403 если task_id чужого пользователя
```

- 403 — задача привязана к владельцу, чужой статус не отдаём
- polling интервал: 1–2 с, backoff на PENDING


---

<!-- _class: lead -->

# Часть 4
## Retry и надёжность

---

## Экспоненциальная задержка

![Retry backoff](tikz/retry-backoff.svg)

Повторы с растущей паузой: внешняя причина (сеть, память) успевает исчезнуть.

---

## acks\_late: задача не теряется при смерти воркера

```python
celery_app.conf.update(
    task_acks_late=True,
    task_reject_on_worker_lost=True,
)
```

- по умолчанию: взял задачу = «принял» (умер — потеряна)
- acks\_late: подтверждение после выполнения → задача вернётся в очередь
- обязательный компаньон: <strong>идемпотентность</strong>, иначе дубль


---

## Конфигурация retry

```python
@celery_app.task(bind=True,
                 autoretry_for=(TransientError,),
                 retry_backoff=2,          # 2, 4, 8, 16 с
                 retry_backoff_max=60,
                 retry_jitter=True,        # разсинхронизация
                 max_retries=4)
def process_ml_request(self, ...): ...
```

Jitter раскидывает повторяющиеся воркеры — меньше «оркестра ударов».

---

## Soft и hard time limit

```python
@celery_app.task(soft_time_limit=120, time_limit=150)
def process_ml_request(...): ...
```

- soft: задача получает исключение → может завершиться аккуратно
- hard: процесс убит — зависшая задача не «висит» вечность
- без лимитов зависший predict навсегда занимает воркера


---

## Что ретраить, а что нет

| Ошибка | Ретраить? | Почему |
|---|:-:|---|
| сеть к PostgreSQL мигнула | да | само пройдёт |
| модель не загрузилась (OOM) | да, с задержкой | возможно, память освободилась |
| входные данные некорректны | **нет** | повтор не изменит ответ |
| нет кредитов | **нет** | это бизнес-логика, не сбой |

Retraем только **transient** — иначе очередь крутится по кругу.

---

## Тест retry: как воспроизвести сбой

```python
def test_retry_on_transient():
    with patch("workers.ml_tasks.predictor") as pred:
        pred.predict_batch.side_effect = [
            TransientError(), TransientError(), "ok"]
        result = process_ml_request.apply(args=(...))
        assert result.state == "SUCCESS"
```

`task_always_eager=True` — задачи выполняются синхронно в тестах; сетевые сбои имитируем моками.


---

## Идемпотентность задачи

<div class="block">
  <div class="title">Задача может выполниться дважды</div>
  <div class="body">Сетевой сбой между воркером и broker → Celery повторит задачу. Результат должен быть одинаковым: пишем по `request_id` с upsert, а не `INSERT` вторым дублем.

---

## Дубликат в двух местах: submit и задача

<div class="cols">
<div>

**submit (API)**
- idempotency-key → не создать вторую задачу
- 409 при явном дубликате без ключа

</div>
<div>

**задача (worker)**
- upsert по request\_id
- повторное выполнение не меняет результат

</div>
</div>

Два разных механизма, потому что «повтор» может случиться на любом уровне.
</div>
</div>

---

## Dead letter: что делать с застрявшими

- `max_retries` исчерпан → задача FAILURE, `MLRequest.status='failed'`
- кредиты **возвращаются** (refund из М3)
- алерт в мониторинг: если failed\_total растёт — смотрим воркеров

---

## Резерв и возврат: связка с М3

<div class="mermaid">
flowchart LR
  S["submit: резерв"] --> R["задача в очереди"]
  R -->|"success"| C["списание резерва"]
  R -->|"failure"| RF["возврат резерва"]
  style C fill:#123A75,color:#fff
  style RF fill:#1B50A0,color:#fff
</div>

Поля `reserved_credits` из М3 — это и есть «деньги в очереди». Возврат обязан писать в журнал транзакций.


«Сломанная задача — тоже результат»: пользователь получает понятный отказ, а не тишину.

---

## Типичные крахи очереди и защиты

| Проблема | Защита |
|---|:-:|
| зависший predict | soft/hard time limit |
| «вечный» retry | max\_retries |
| потеря при смерти воркера | acks\_late |
| дубль после возврата | idempotency + upsert |

Четыре настройки — четыре краха, которых не случится.


---

<!-- _class: lead -->

# Часть 5
## Лимиты на пользователя

---

## Зачем лимит 3 параллельные задачи

<div class="example">
  <div class="title">Без лимита</div>
  Один скрипт запускает 500 задач → очередь забита, все остальные ждут, воркеры съедены одним пользователем.
</div>

Лимит = справедливое sharing: никто не должен монополизировать очередь.

---

## Лимит и тарифы: превью М6

<div class="block">
  <div class="title">Планы из брифа</div>
  <div class="body">Free: 3 параллельных, 100 кр/мес · Pro: 6 параллельных, 1000 кр/мес. Константа лимита — из конфига тарифа, не «3» в коде задачи.</div>
</div>

В М6 лимиты поедут из таблицы планов — уже сейчас читаем их через конфиг.


---

## Проверка лимита: перед submit

```python
def check_user_task_limit(user_id, db):
    active = (db.execute(
        select(func.count()).select_from(MLRequest)
        .where(MLRequest.user_id == user_id,
               MLRequest.status.in_(["pending", "processing"])))
    ).scalar()
    if active >= 3:
        raise HTTPException(429,
            "Слишком много активных задач (макс. 3)")
```

Счётчик по статусам в БД — не по Celery state: БД — источник правды.

---

## Тест лимита: 5 запросов за один ход

```python
async def test_task_limit(client):
    for _ in range(3):
        r = await client.post("/ml/submit", json=REQ)
        assert r.status_code == 200
    r = await client.post("/ml/submit", json=REQ)
    assert r.status_code == 429
```

В тестовой БД очереди нет — ставим «фейковый» Celery (`task_always_eager=True`) и статусы руками.


---

## Race между лимитом и submit

<div class="example">
  <div class="title">Тонкость</div>
  Два одновременных submit при 2 активных задачах: оба видят 2, оба пускают → 4. Для курса допустимо; для перфекционизма — `SELECT ... FOR UPDATE` на строку баланса (М3) или атомарный счётчик в Redis.
</div>

Упомяните этот edge case в спеке — именно так пишут взрослое ревью.

---

<!-- _class: lead -->

# Часть 6
## Сохранение результатов

---

## Куда писать результат

| Объём | Хранение |
|---|---|
| таблица результатов (метки + score) | PostgreSQL, JSONB в MLRequest |
| CSV/Excel-файл отчёта | объектное хранилище или файл + ссылка |
| большие артефакты | S3/Object Storage (вне курса) |

Правило: **метаданные и статус — в БД**, полезная нагрузка — там, где удобно клиенту.

---

## Файл отчёта: генерация в воркере

```python
import csv, io

buf = io.StringIO()
w = csv.writer(buf)
w.writerow(["text", "label", "score"])
for r in rows:
    w.writerow([r["text"], r["label"], r["score"]])

result_path = f"results/{request_id}.csv"
save_object(result_path, buf.getvalue())
```

- в MLRequest — ссылка `result_path`
- дашборд даёт «скачать отчёт» по этой ссылке
- большие данные никогда не лежат целиком в JSONB


---

## save\_result: upsert по request\_id

```python
async def save_result(request_id, rows):
    async with SessionLocal() as db:
        async with db.begin():
            await db.execute(
                update(MLRequest)
                .where(MLRequest.id == request_id)
                .values(status="done",
                        result=rows))
```

Работает синхронно из Celery (обёртка `asyncio.run`) или через sync-движок воркера.

---

<!-- _class: lead -->

# Часть 7
## Мониторинг очереди

---

## Flower: веб-интерфейс задач

![Flower](tikz/flower-ui.svg)

`celery -A workers.celery_app flower` → порт 5555. Кто выполняется, что провалилось, сколько воркеров.

---

## Проверка end-to-end в Flower

1. `docker compose up` — worker + flower
2. submit 2 задач → в Flower видны STARTED
3. одна задача с «сломанным» вводом → FAILURE + retry-график
4. result\_backend: SUCCESS со значением

Это демонстрация практики: экран Flower — часть сдачи.

---

## Демонстрация практики 5 (что показывать)

1. `docker compose up` — всё поднимается одной командой
2. Swagger: login → submit → task\_id
3. `/ml/status` — прогресс 25% → 50% → done
4. Flower: задачи, время, воркеры
5. 4-й submit → 429
6. история в БД: статусы и кредиты сходятся

Сценарий «регистрация → пополнение → ML-запрос → результат» наполовину собран.



---

## Prometheus-метрики очереди

| Метрика | Тип | Что показывает |
|---|:-:|---|
| tasks\_succeeded\_total | Counter | пропускная способность |
| tasks\_failed\_total | Counter | здоровье воркеров |
| task\_duration\_seconds | Histogram | латентность задач |
| queue\_length | Gauge | backlog растёт? |

Gauge backlog — ранний сигнал: воркеров мало или задачи тяжелеют.

---

## Уведомление «задача готова»: мост к М7

<div class="mermaid">
sequenceDiagram
  participant W as воркер
  participant DB as PostgreSQL
  participant B as Telegram (М7)
  W->>DB: статус done
  Note over DB: событие готово
  DB-->>B: «задача готова»
  B-->>W: пользователь получил уведомление
</div>

Каналы: polling дашборда (просто) или событие (телеграм). Оба кормятся от одной и той же записи в БД.

---

## Мониторинг-превью: что добавить в код уже сейчас

```python
# при завершении задачи
ml_tasks_total.labels(state="success").inc()
duration = time.perf_counter() - t0
task_duration.observe(duration)
```

Counter и Histogram — те же типы, что изучим в М9. Кодировка метрик в М5 экономит неделю М9.



---

## Мини-дашборд М9 заранее

<div class="mermaid">
flowchart LR
  W["Celery worker"] -->|"metrics"| P["Prometheus"]
  API["FastAPI"] -->|"metrics"| P
  P --> G["Grafana<br/>RPS, latency, queue"]
  P --> AM["Alertmanager"]
  AM -->|"failed > X"| TG["Telegram"]
  style P fill:#1B50A0,color:#fff
</div>

Схему закладываем сегодня: метрики кодируются в М5, отображаются в М9.

---

## Гирлянда событий: от submit к алерту

<div class="mermaid">
flowchart LR
  S["submit 429 подряд"] -->|"сигнал"| M["метрика submits\_rejected\_total"]
  M --> A["алерт: один пользователь\n забивает очередь?"]
  A --> T["Telegram дежурному"]
  style M fill:#1B50A0,color:#fff
</div>

Даже «отказы» — метрика. Лимит, который никто не измеряет, — просто молчаливое зло.


---

<!-- _class: quiz -->

**Проверка понимания**

1. Почему API не запускает predict напрямую даже для «маленького» файла?
2. Что произойдёт, если воркер упал посреди задачи с idempotency или без неё?
3. Почему счётчик активных задач считаем по БД, а не по Celery state?

---

<!-- _class: lead -->

# Часть 8
## Режим «агент + ревью»

---

## Спека очереди: что обязательно написать

<div class="block">
  <div class="title">Разделы спеки М5</div>
  <div class="body">
  - User stories: «отправляю CSV — получаю результат в истории»
  - Контракт: submit → task\_id; status → state+meta
  - Edge cases: воркер умер / Redis лежал / задача зависла / дубликат submit
  - Non-functional: submit < 200 мс, лимит 3 задачи, retry ≤ 4
  </div>
</div>

---

## Промпт агенту на очередь

```text
Реализуй Celery-очередь по specs/m5-queue.md:
- workers/celery_app.py: broker+backend из .env
- задача ml.process: батчи по 50, update_state PROGRESS,
  upsert результата в MLRequest по request_id
- autoretry для TransientError: backoff 2, jitter, max 4
- эндпоинты /ml/submit (лимит 3 активных) и /ml/status
Тесты: submit+status happy path, лимит 429, повтор submit
после сбоя — без дублей результата.
```

---

## Ревью: очередь — место ошибок агента

1. Retry на **всё подряд** (включая нет данных) → бесконечный цикл
2. `result.get()` в async-эндпоинте → блокировка
3. Счётчик лимита по Celery state → рассыпается на рестарте
4. Прогресс пишется в Redis, но результат в БД без upsert
5. Задача принимает пользовательские данные «как есть» — нужна валидация

---

## Общий чек-лист ревью Celery-кода

1. Prefetch=1, concurrency осознан
2. acks\_late + идемпотентность парой
3. Retry только для transient, max\_retries конечен
4. Time limits есть
5. Прогресс: state=PROGRESS, meta полон
6. Результат: upsert по request\_id
7. Лимит по БД, 429 с понятным текстом
8. Тесты: happy path, лимит, retry, дубль


---

<!-- _class: lead -->

# Часть 9
## Практика 5

---

## Практика 5: что делаем

<div class="block">
  <div class="title">Задание недели</div>
  <div class="body">
  1) Celery в docker-compose (worker + flower) ·
  2) задача `process_ml_request` с батчами и прогрессом ·
  3) эндпоинты `/ml/submit`, `/ml/status/{task\_id}` ·
  4) лимит 3 активных задач ·

---

## Конфигурация лимитов из тарифов

```python
LIMITS = {"free": 3, "pro": 6, "admin": 20}

def max_parallel(user) -> int:
    return LIMITS.get(user.role, 3)
```

В М6 это уедет в таблицу планов; интерфейс `max_parallel` сохранится — ревью любят заменяемые константы.

  5) retry с backoff и jitter ·
  6) тест: 5 запросов — 3 в работе, 2 отклонены (429).

---

## docker-compose для очереди

```yaml
services:
  redis:  {image: redis:7, ports: ["6379:6379"]}
  worker:
    build: {context: .}
    command: celery -A workers.celery_app worker -c 4
    depends_on: [redis, postgres]
  flower:
    command: celery -A workers.celery_app flower
    ports: ["5555:5555"]
```

Очередь — ещё один сервис в композиции, к контейнеризации вернёмся в М8.

  </div>
</div>

Режим: **агент + ревью**.

---

## Критерии приёмки практики 5

| # | Критерий | Проверка |
|:-:|---|---|
| 1 | submit возвращает task\_id < 200 мс | тест latency |
| 2 | статус меняется pending → done | polling в тесте |
| 3 | прогресс по батчам виден в meta | Flower/тест |
| 4 | сбой задачи → failed + возврат кредитов | тест |
| 5 | лимит: 4-й submit → 429 | тест |
| 6 | Flower показывает задачи | docker compose up |

---

## Типичные ошибки недели

1. Redis в docker-compose забыт → задачи «исчезают»
2. Нет idempotency → после сбоя в истории два результата
3. Прогресс не обновляется → дашборд в М7 «висит»
4. Лимит не реализован → один пользователь забивает очередь
5. Result backend не настроен → status всегда PENDING

---

## Итоги лекции

<div class="block">
  <div class="title">Что вы теперь умеете</div>
  <div class="body">
  - объяснять, почему инференс живёт в воркере, а не в HTTP
  - проектировать очередь: broker, worker, backend, статусы
  - настраивать retry с backoff и различать transient/permanent
  - ограничивать пользователей лимитами и отвечать 429
  - видеть очередь в Flower и готовить её к метрикам М9
  </div>
</div>

---

## Анонс лекции 6

<div class="block">
  <div class="title">М6: Биллинг и монетизация</div>
  <div class="body">Модели монетизации: freemium, кредиты, подписки · Yookassa и вебхуки · idempotency-ключи и HMAC-подписи · состояния платежа · middleware проверки баланса · промокоды/лояльность (вариант из брифа).</div>
</div>

**К следующей паре:** очередь работает, submit→status→done проходит end-to-end.

---

<!-- _class: quiz -->

## Финальный квиз

<div class="quiz">1. Задача упала на 5-й попытке. Опишите все последствия в вашей системе: что видит пользователь, что происходит с кредитами, что видит дежурный в Flower.<br><br>2. Почему лимит «3 активные задачи» нельзя проверять только по состоянию Celery?<br><br>3. Агент добавил retry на ошибку «нет кредитов». Чем это плохо и как исправить?</div>

---

<!-- _class: lead -->

# Спасибо
## Вопросы?

*«Очередь — это обещание: твою работу посчитают, даже если ты закроешь вкладку.»*

**К следующей паре:** submit → status → done end-to-end.

<script src="https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.min.js"></script>
<script>mermaid.initialize({startOnLoad: true, theme: "default"});</script>
