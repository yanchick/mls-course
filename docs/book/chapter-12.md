---
title: Глава 12. Асинхронные задачи Celery и очередь ML-запросов
---


# Глава 12. Асинхронные задачи: Celery и очередь ML-запросов

> *«Пользователь не должен ждать, пока модель думает. Он должен видеть, что работа идёт, — и заниматься своими делами».*
>
> В главе 11 у ML-эндпоинта появился владелец: теперь мы знаем, кто просит предсказание. Но сам эндпоинт остался синхронным — он вызывает модель прямо в обработчике запроса. Для одного отзыва это 5 миллисекунд, для CSV на 10 000 строк — минуты, в течение которых занят и процесс API, и соединение, и браузер пользователя. В этой главе мы разрезаем сервис на две части: быструю (принять задачу и ответить `202 Accepted`) и медленную (посчитать её в отдельном процессе). Между ними встанет очередь на Redis, а исполнять задачи будет Celery-воркер. Это первый шаг, после которого SentimentApp перестаёт быть учебным API и становится сервисом, который выдерживает нагрузку.

**В этой главе:**

- поймёшь, почему синхронный инференс убивает API, и увидишь это на замере;
- разберёшь архитектуру очереди: broker, worker, backend — и чем они отличаются;
- настроишь Celery-приложение на Redis и PostgreSQL;
- напишешь первую задачу и запустишь её через `.delay()`;
- обеспечишь надёжность: retry с экспоненциальным backoff, `acks_late`, идемпотентность;
- научишься показывать прогресс и согласуешь статусы Celery с полем `status` в `MLRequest`;
- соберёшь полную задачу `process_ml_request`: резерв кредитов → инференс → результат → возврат при ошибке;
- сделаешь эндпоинты `POST /ml/submit` и `GET /ml/status/{task_id}`;
- добавишь лимит «не больше трёх задач в работе» и подключишь Flower.

## 12.1. Проблема синхронного ML

Начнём с честного эксперимента, а не с теории. Представь, что эндпоинт выглядит так:

```python
# app/api/ml.py — как НЕ надо
import time

from fastapi import APIRouter

router = APIRouter(tags=["ml"])


@router.post("/ml/predict")
async def predict_sync(text: str) -> dict:
    time.sleep(2)          # здесь был бы инференс на 2 секунды
    return {"label": "positive"}
```

**Листинг 12.1.** Синхронный инференс внутри `async def`. В реальном коде вместо `time.sleep` стоял бы вызов `predictor.predict(text)`, но поведение то же: на две секунды обработчик перестаёт отдавать управление.

Что произойдёт, если такой эндпоинт вызовут десять пользователей одновременно? Первый запрос займёт две секунды, остальные девять встанут в очередь и будут ждать не своей очереди на CPU, а **своего** двухсекундного слота: последний получит ответ через 20 секунд. Хуже того, `time.sleep` (и любой синхронный вызов — `joblib.load`, `predict_proba`, запрос в синхронную БД) блокирует **event loop** — цикл событий, который в одном потоке обслуживает все корутины ASGI-приложения. Пока он заблокирован, приложение не принимает новые соединения и не отвечает даже на `/health`: контейнер выглядит мёртвым, оркестратор его перезапускает, пользователи видят таймауты. Один тяжёлый запрос останавливает весь сервис — это и есть «синхронный ML убивает API».

```mermaid
sequenceDiagram
    autonumber
    participant U1 as "Пользователь 1"
    participant U2 as "Пользователь 2"
    participant API as "FastAPI (один event loop)"
    participant M as "Модель"

    U1->>API: POST /ml/predict (10 000 строк)
    API->>API: await ... но внутри time.sleep(2)
    Note over API: event loop заблокирован
    U2->>API: POST /ml/predict (1 отзыв)
    Note over U2: соединение принято ядром,<br/>но обработчик не запускается
    API->>M: инференс 2 секунды
    M-->>API: результат
    API-->>U1: 200 OK
    API->>M: только теперь инференс U2
    M-->>API: результат
    API-->>U2: 200 OK (спустя ~4 секунды)
```

**Рис. 12.1.** Что происходит с event loop при синхронном инференсе. Обрати внимание на второй запрос: он пришёл в момент, когда цикл занят, и ждал не модели, а освобождения цикла. На рисунке 12.1 видно, что «async» в сигнатуре функции ничего не гарантирует: асинхронность — это свойство кода внутри, а не декоратора.

Отсюда два вывода, которые определяют всю главу. Первый: **тяжёлую работу нельзя делать в процессе API**. Даже если обернуть вызов в `run_in_executor`, процесс останется один, а память модели и CPU будут делиться с обработкой HTTP — под нагрузкой это превращается в лотерею. Второй: **пользователю не нужно ждать синхронно**. Загрузка CSV — это операция на минуты; правильный интерфейс для неё — «задача принята, следи за статусом», а не висящий браузер. Оба вывода ведут к одному архитектурному решению: отдельный процесс-исполнитель и очередь между ним и API.

Есть и третий, менее очевидный, но важный для биллинга: синхронный инференс **негде передумать**. Если модель упала на середине батча, деньги уже списаны или ещё не списаны — в зависимости от того, где стоял вызов; откатить нечего, потому что нет объекта «задача», который можно перевести в `failed` и вернуть кредиты. Асинхронная задача — это единица работы с собственным жизненным циклом, и именно она позволит в разделе 12.7 сделать «списать → посчитать → подтвердить или вернуть».

> [!warning] Типичные ошибки
> **1. Тяжёлая задача прямо в async-эндпоинте.** Симптом: под нагрузкой падает `/health`, Docker перезапускает контейнер, Grafana показывает провалы. Причина: `predict`, `time.sleep`, синхронный драйвер БД или `requests` внутри `async def`. Лекарство: очередь (эта глава) или, в крайнем случае, `run_in_executor` — но не «просто await».
> **2. `async def` как заклинание.** Обработчик объявлен async, внутри вызывается блокирующая библиотека — и event loop встаёт. Async-функция без единого `await` у блокирующего вызова ведёт себя как синхронная, только называется иначе. Проверяй: если внутри нет `await` или вызов не помечен как thread-offload, это блокирующий код.

## 12.2. Архитектура очередей

Очередь задач — это три роли, которые полезно держать раздельно. **Producer** (продюсер) создаёт задачу и кладёт её в очередь; у нас это FastAPI. **Broker** (брокер) — хранилище очереди: он принимает сообщения и отдаёт их исполнителям; у нас это Redis. **Worker** (воркер) — отдельный процесс, который забирает сообщение, выполняет код и записывает результат; у нас это Celery-воркер. Четвёртая роль — **backend результатов** (result backend): хранилище, куда воркер кладёт статус и возвращаемое значение задачи; у нас это PostgreSQL. Без backend'а продюсер не может спросить «ну как там задача?».

```mermaid
flowchart LR
    U["Пользователь"] -->|"POST /ml/submit"| API["FastAPI<br/>producer"]
    API -->|"1. INSERT ml_request<br/>status=pending"| DB[("PostgreSQL")]
    API -->|"2. task.delay(request_uid)"| R[("Redis<br/>broker")]
    API -->|"3. 202 Accepted + task_id"| U
    R -->|"4. забрать задачу"| W["Celery worker"]
    W -->|"5. прочитать запрос"| DB
    W -->|"6. reserve / predict / commit"| DB
    W -->|"7. update_state PROGRESS"| R
    U -->|"GET /ml/status/{task_id}"| API
    API -->|"8. status из Celery / ml_request"| R
    API --> DB
    W -->|"9. результат"| DB
```

**Рис. 12.2.** Путь ML-задачи в SentimentApp. На рисунке видно разделение ответственности: Redis хранит **транспорт** (сообщение и оперативный статус), PostgreSQL — **продуктовую истину** (запись `ml_request` с результатом и списанными кредитами). API не ждёт воркера: он отвечает после шага 3, а всё остальное происходит без участия пользовательского соединения.

Почему брокер — Redis, а не RabbitMQ? Для MVP Redis уже в стеке (глава 2), он поднимается одной строкой в Compose, и его пропускной способности хватает с запасом. RabbitMQ надёжнее в сценариях со сложной маршрутизацией, подтверждениями и приоритетами, но добавляет ещё один сервис и концепции, которые на этом этапе не окупаются. Почему backend — PostgreSQL, а не Redis? Потому что результат задачи нам нужен надолго и вместе с остальными данными: `ml_requests.result` переживает рестарт Redis и попадает в бэкапы (глава 19). Redis как backend хорош для «горячих» статусов, но не для аудита.

Альтернативы Celery стоит знать по именам, чтобы не изобретать своё. **RQ** (Redis Queue) — минималистичный: очередь в Redis, воркеры в отдельных процессах, меньше настроек и меньше возможностей (нет встроенных retry-политик и сложных цепочек). **Dramatiq** — современный конкурент с аккуратным API и хорошими гарантиями, популярный в новых проектах. **Arq** — asyncio-нативный, если весь воркер хочется держать в async. Мы выбираем Celery по одной причине: это де-факто стандарт в ML-инфраструктуре, у него больше всего примеров, интеграций (Flower, beat, очереди) и ответов на Stack Overflow — а для книги важна не элегантность, а узнаваемость кода в реальных проектах.

Отдельно зафиксируем, чего в этой архитектуре **нет**. Нет прямого вызова воркера из API; нет общего состояния в памяти между процессами (поэтому `app.state.predictor` из главы 10 не переедет в воркер автоматически); нет гарантии «ровно один раз» — есть «хотя бы один раз», и из этого вырастает требование идемпотентности (раздел 12.5). Все три «нет» — не недостатки, а свойства, которые надо явно обработать.

## 12.3. Celery-приложение

Celery-приложение — это объект, который знает, где брокер, где backend и какие задачи существуют. Он создаётся один раз в модуле и импортируется и продюсером (чтобы вызвать `.delay()`), и воркером (чтобы найти задачи по имени).

```bash
poetry add "celery[redis]" flower
```

```python
# workers/celery_app.py
from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "sentiment",
    broker=settings.redis_url,
    backend=settings.celery_backend_url,
    include=["workers.ml_tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    result_expires=60 * 60 * 24 * 7,
    task_default_queue="ml",
    task_routes={"workers.ml_tasks.*": {"queue": "ml"}},
)
```

**Листинг 12.2.** `workers/celery_app.py`. Разберём параметры, потому что каждый из них — принятое решение, а не копипаста из туториала. `broker=redis_url` и `backend=db+postgresql://...` — два разных хранилища с разными задачами (раздел 12.2). `task_serializer="json"` — сообщения в очереди читаемы и безопасны: pickle-сериализация позволяет исполнить произвольный код при десериализации, и включать её без нужды нельзя. `task_acks_late=True` — подтверждение задачи происходит **после** выполнения, а не при получении: если воркер упал посреди инференса, задача вернётся в очередь, а не потеряется. Обратная сторона — задача может выполниться дважды, и это ровно та причина, по которой нужна идемпотентность. `worker_prefetch_multiplier=1` — воркер берёт по одной задаче за раз; дефолтные 4 означают, что один воркер забирает четыре задачи и держит их в памяти, пока считает первую, — для тяжёлых ML-задач это неравномерная загрузка. `task_default_queue="ml"` и `task_routes` — отдельная очередь для ML: позже в неё можно добавить второй пул воркеров (например, с GPU), не меняя код продюсера.

В конфиг (глава 5) добавляются две переменные:

```python
# app/core/config.py — дополнение
class Settings(BaseSettings):
    # ... прежние поля ...
    redis_url: str = "redis://localhost:6379/0"
    celery_backend_url: str = "postgresql+psycopg://sentiment:secret@localhost:5432/sentiment"
```

**Листинг 12.3.** Настройки очереди. `redis_url` уже был нужен для кэша в главе 2; `celery_backend_url` — синхронный URL (драйвер `psycopg`), потому что Celery работает в синхронных процессах и asyncpg ему не подходит. Это не дублирование: API ходит в базу через `postgresql+asyncpg://`, воркер — через `postgresql+psycopg://`, и оба смотрят в одну базу.

Запуск воркера — отдельная команда, отдельный процесс:

```bash
celery -A workers.celery_app.celery_app worker \
  --loglevel=INFO \
  --concurrency=2 \
  --queues=ml
```

**Листинг 12.4.** Команда запуска воркера. `--concurrency=2` — два дочерних процесса; для модели на 5–10 МБ и CPU-инференса это разумный старт (в Docker Compose этот же параметр станет переменной, глава 16). `--queues=ml` — воркер слушает только ML-очередь, чтобы будущие фоновые задачи (рассылки, пересчёт лояльности из главы 13) не конкурировали с инференсом.

Проверь себя: чем backend отличается от broker? Broker — транспорт: сообщение живёт там до получения воркером и удаляется после подтверждения. Backend — хранилище результатов и статусов: он нужен продюсеру, чтобы узнать «готово ли», и живёт дольше сообщения. Если перепутать, получится либо «результат пропал вместе с сообщением», либо «очередь растёт, потому что результаты никто не удаляет».

## 12.4. Первая задача

Задача Celery — обычная Python-функция, обёрнутая декоратором `@shared_task`. `shared_task` не требует импорта конкретного приложения и позволяет тестировать задачу без поднятого Celery — полезное свойство, которое пригодится в главе 15.

```python
# workers/ml_tasks.py
from workers.celery_app import celery_app


@celery_app.task(name="workers.ml_tasks.multiply")
def multiply(x: int, y: int) -> int:
    return x * y
```

**Листинг 12.5.** Hello-world задача. У неё есть имя (`name=`), по которому её находят продюсер и воркер: имя — часть контракта, и менять его без миграции сообщений в очереди нельзя.

```python
# запуск из Python-консоли или из эндпоинта
from workers.ml_tasks import multiply

result = multiply.delay(6, 7)      # сообщение ушло в Redis, вернулся AsyncResult
print(result.id)                   # task_id, например 8f14e45f-...
print(result.get(timeout=10))      # 42 — блокирующее ожидание, только для отладки
```

**Листинг 12.6.** `delay()` и результат. `delay()` — сокращение для `apply_async(args=(6, 7))`: он сериализует аргументы, кладёт сообщение в брокер и немедленно возвращает `AsyncResult` с `id`. `.get()` блокирует вызывающий поток до результата — в API так делать нельзя (мы только что видели, чем это кончается); в консоли и тестах — можно и удобно.

Теперь важный архитектурный вопрос: **что считать идентификатором задачи?** У Celery есть свой `task_id`, у нас — `request_uid` (UUID из главы 8, `unique` в `ml_requests`). Держать два идентификатора и таблицу соответствий — лишняя сущность. Решение: передаём `task_id=str(request_uid)` при постановке задачи, и тогда `request_uid` — это одновременно ключ записи в БД и адрес задачи в Celery. Эндпоинт статуса принимает `task_id`, ищет `ml_request` по `request_uid` — и не зависит от того, жив ли ещё result backend.

```python
# постановка задачи с явным task_id
from uuid import uuid4

request_uid = uuid4()
celery_app.send_task(
    "workers.ml_tasks.process_ml_request",
    args=[str(request_uid)],
    task_id=str(request_uid),
    queue="ml",
)
```

**Листинг 12.7.** Постановка задачи с `task_id = request_uid`. `send_task` вместо `.delay()` выбран сознательно: API не импортирует код задачи (а значит, не тянет sklearn и модель в процесс веб-сервера) — он знает только имя задачи и аргументы. Это слабая связанность, которая позже позволит вынести воркер в отдельный контейнер с другим набором зависимостей (глава 16) и даже в отдельный репозиторий, не меняя API.

> [!tip] Попробуй сам
> Подними Redis (`docker run -p 6379:6379 redis:7`) и воркер из листинга 12.4, затем запусти `multiply.delay(6, 7)` из консоли. Зайди в Flower (`celery -A workers.celery_app.celery_app flower`) и найди задачу по `task_id`: посмотри её состояние, время выполнения и аргументы. Затем останови воркер и отправь задачу снова — сообщение останется в очереди, и ты увидишь, что `delay()` не требует живого воркера. Это и есть главное свойство очереди: продюсер и исполнитель развязаны во времени.

## 12.5. Надёжность

Очередь обещает доставку «хотя бы один раз». Это значит, что задача может выполниться дважды: воркер упал после инференса, но до подтверждения — брокер вернул сообщение, новый воркер начал с начала. Может и не выполниться ни разу, если сообщение потерялось при падении Redis без персистентности. Надёжность строится из трёх механизмов: **повторов** (когда ошибка временная), **подтверждений** (когда воркер упал) и **идемпотентности** (когда повтор всё-таки случился).

Начнём с повторов. У Celery есть автоповтор и ручной `self.retry`. Автоповтор удобен для однотипных ошибок, ручной — когда нужно различать «сеть моргнула» и «пользователь прислал пустой CSV». Второе повторять бессмысленно: оно будет падать столько же раз, сколько разрешено попыток, и просто задержит честный `failed`.

```python
# workers/ml_tasks.py — фрагмент с retry
from celery import shared_task
from workers.celery_app import celery_app


@celery_app.task(
    bind=True,
    name="workers.ml_tasks.process_ml_request",
    max_retries=3,
    default_retry_delay=5,
    rate_limit="30/m",
    acks_late=True,
)
def process_ml_request(self, request_uid: str) -> dict:
    try:
        return _process(request_uid, task=self)
    except TransientError as exc:
        # экспоненциальный backoff: 5, 10, 20 секунд
        raise self.retry(exc=exc, countdown=5 * (2 ** self.request.retries))
```

**Листинг 12.8.** Политика повторов. `max_retries=3` — четыре попытки всего; больше для инференса не нужно, а «вечный retry» — способ забить очередь мёртвыми задачами. `countdown=5 * 2 ** retries` — экспоненциальный backoff: 5, 10, 20 секунд; смысл в том, чтобы не долбить упавший ресурс каждую секунду и дать ему шанс восстановиться. `rate_limit="30/m"` — не больше 30 запусков в минуту на воркер: защита от «шторма» задач, если API внезапно принял тысячу загрузок. `acks_late=True` на уровне задачи дублирует настройку приложения — полезно, потому что она читается рядом с кодом и переживёт чужой `celery_app`.

Важно: `self.retry` **выбрасывает** специальное исключение, поэтому код после него не выполняется, а `except` не должен ловить его повторно. И ещё: повтор — это новый запуск с теми же аргументами, но **не** с тем же состоянием: всё, что задача успела записать в БД, останется записанным. Отсюда — идемпотентность.

**Идемпотентность** — свойство операции, при котором повторное выполнение даёт тот же результат, что и однократное. Для SentimentApp критичны две вещи: кредиты не должны списаться дважды, и результат не должен «мигать» между версиями. Первое решается статусом и резервом: перед списанием задача смотрит на `ml_request.status` и `credits_charged`; если запись уже в `done` — выходит сразу, если кредиты уже зарезервированы этим запуском — не резервирует снова. Второе — тем, что запись результата идёт одной транзакцией: либо новый результат и `done`, либо ничего.

```python
# workers/ml_tasks.py — защита от повтора
from sqlalchemy import select

from app.db.sync_session import session_factory
from app.models import MLRequest, RequestStatus


def _load_request(session, request_uid: str) -> MLRequest:
    stmt = select(MLRequest).where(MLRequest.request_uid == request_uid)
    request = session.execute(stmt).scalar_one_or_none()
    if request is None:
        raise ValueError(f"ml_request {request_uid} not found")
    return request


def _already_done(session, request_uid: str) -> bool:
    request = _load_request(session, request_uid)
    return request.status == RequestStatus.DONE
```

**Листинг 12.9.** Проверка «уже сделано». Это дешёвый ранний выход: при повторной доставке сообщения после успешного выполнения задача не тратит CPU и не трогает деньги. Обрати внимание, что проверка идёт по `request_uid`, а не по `task_id`: `task_id` мы сами приравняли к `request_uid` (листинг 12.7), поэтому это одно и то же значение, но семантика в коде остаётся продуктовой.

Есть тонкий случай, который стоит проговорить: задача упала **после** резерва, но **до** инференса. `status` остался `processing`, `credits_charged` уже положителен, `reserved` в балансе держит сумму. Повторная попытка увидит `credits_charged > 0` и не будет резервировать заново — она продолжит с того места, где остановилась, а при окончательном провале вернёт резерв. Именно поэтому `credits_charged` пишется **в момент резерва**, а не после успеха: это флаг «деньги уже взяты под эту задачу».

> [!warning] Типичные ошибки
> **1. Неидемпотентная задача.** Симптом: у пользователя списалось 200 кредитов за 100 строк, в логах — две записи об одном `request_uid`. Причина: `acks_late` + падение воркера + повтор + списание без проверки статуса. Лекарство: ранний выход по `status == done`, резерв один раз на `credits_charged == 0`, все изменения — в одной транзакции.
> **2. Повторять всё подряд.** Симптом: задача с битым JSON крутится четыре раза и наконец падает, очередь забита. Причина: `autoretry_for=(Exception,)`. Лекарство: повторять только временные ошибки (`TransientError`: таймаут БД, недоступный Redis, `OperationalError`), а детерминированные ошибки валидации сразу переводить в `failed` и возвращать кредиты.
> **3. Задача держит открытую транзакцию во время инференса.** Симптом: «idle in transaction» в `pg_stat_activity`, блокировки на строке баланса висят минутами. Причина: `with_for_update()` взят до `predict_batch`. Лекарство: резерв — короткая транзакция, инференс — вне транзакции, запись результата — новая короткая транзакция (раздел 12.7).

## 12.6. Прогресс и статусы

Пользователь, загрузивший CSV на 10 000 строк, имеет право видеть, что происходит. Два источника статуса нужно различать. **Статус Celery** — транспортный: `PENDING`, `STARTED`, `PROGRESS`, `SUCCESS`, `FAILURE`, `RETRY`. **Статус продукта** — поле `MLRequest.status`: `pending`, `processing`, `done`, `failed` (глава 7). Первый живёт в result backend и может исчезнуть по `result_expires`; второй — в PostgreSQL и является истиной для интерфейса.

```mermaid
stateDiagram-v2
    [*] --> pending: POST /ml/submit
    pending --> processing: worker picks task
    processing --> processing: PROGRESS update
    processing --> done: result saved
    processing --> failed: retries exhausted
    failed --> [*]
    done --> [*]
    note right of processing
        Celery STARTED or PROGRESS
        MLRequest processing
    end note
    note right of done
        Celery SUCCESS
        MLRequest done
    end note
    note right of failed
        Celery FAILURE
        MLRequest failed
    end note
```

**Рис. 12.3.** Соответствие статусов Celery и `MLRequest.status`. На рисунке видно, что продуктовых состояний четыре, а транспортных шесть: `RETRY` и `PENDING` Celery не имеют отдельных значений в БД — `RETRY` остаётся `processing`, потому что для пользователя «задача выполняется» без разницы, первая это попытка или вторая. `PROGRESS` — тоже не отдельный статус продукта, а прогресс внутри `processing`.

Прогресс передаётся через `update_state`:

```python
# workers/ml_tasks.py — фрагмент прогресса
self.update_state(
    state="PROGRESS",
    meta={"current": processed, "total": total, "percent": round(processed / total * 100)},
)
```

**Листинг 12.10.** Отчёт о прогрессе. `meta` — произвольный JSON, который Celery кладёт в backend; эндпоинт статуса достанет его и покажет дашборду (глава 14). Обновляй не на каждой строке, а раз в батч (например, каждые 500 строк): запись в backend — это сетевой вызов, и 10 000 обновлений превратят оптимизацию в узкое место.

## 12.7. Задача process_ml_request

Теперь собираем всё вместе. Задача делает пять шагов в строгом порядке: проверить, не сделана ли уже → зарезервировать кредиты → посчитать батчами → сохранить результат и подтвердить резерв → при любой ошибке вернуть резерв и пометить `failed`.

Сначала — синхронный слой доступа к данным для воркера. В главе 8 репозитории написаны на `AsyncSession`, потому что их использует FastAPI; Celery-воркер синхронный, и тянуть в него `asyncio.run` на каждую задачу — плохая идея (свой event loop на задачу, конфликты с пулами соединений). Честное решение: отдельный модуль с теми же операциями, но на синхронной сессии; контракт (имена, семантика, типы) совпадает, драйвер — разный.

```python
# app/db/sync_session.py
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings

sync_engine = create_engine(
    settings.celery_backend_url,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=5,
)
session_factory = sessionmaker(bind=sync_engine, expire_on_commit=False)
```

**Листинг 12.11.** Синхронная сессия для воркера. `pool_pre_ping=True` проверяет соединение перед выдачей из пула — воркер живёт долго, и «мёртвое» соединение после рестарта PostgreSQL иначе всплывёт как случайная ошибка. `expire_on_commit=False` позволяет читать поля объекта после `commit()` без дополнительного запроса — в задаче это экономит десяток SELECT'ов.

```python
# workers/billing.py
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import CreditBalance, CreditTransaction, TransactionReason


class InsufficientCredits(Exception):
    pass


def reserve_credits(session: Session, user_id: int, amount: Decimal) -> None:
    """Перевести amount из balance в reserved. Идемпотентно на уровне вызывающего."""
    stmt = (
        select(CreditBalance)
        .where(CreditBalance.user_id == user_id)
        .with_for_update()
    )
    balance = session.execute(stmt).scalar_one()
    available = balance.balance - balance.reserved_credits
    if available < amount:
        raise InsufficientCredits(f"need {amount}, available {available}")
    balance.balance -= amount
    balance.reserved_credits += amount
    session.add(
        CreditTransaction(user_id=user_id, amount=-amount, reason=TransactionReason.ML_REQUEST)
    )


def commit_reserved(session: Session, user_id: int, amount: Decimal) -> None:
    """Инференс успешен: резерв списывается окончательно, транзакция уже записана."""
    stmt = (
        select(CreditBalance)
        .where(CreditBalance.user_id == user_id)
        .with_for_update()
    )
    balance = session.execute(stmt).scalar_one()
    balance.reserved_credits -= amount


def release_reserved(session: Session, user_id: int, amount: Decimal) -> None:
    """Инференс провален: резерв возвращается на баланс, в аудит — refund."""
    stmt = (
        select(CreditBalance)
        .where(CreditBalance.user_id == user_id)
        .with_for_update()
    )
    balance = session.execute(stmt).scalar_one()
    balance.reserved_credits -= amount
    balance.balance += amount
    session.add(
        CreditTransaction(user_id=user_id, amount=amount, reason=TransactionReason.REFUND)
    )
```

**Листинг 12.12.** `workers/billing.py` — резерв, подтверждение, возврат. Три функции, три перехода. `reserve_credits` двигает сумму из доступного в зарезервированное и сразу пишет транзакцию «списание»: в аудите (глава 13) это будет означать «деньги взяты под задачу», даже если задача ещё считается. `commit_reserved` только снимает резерв — баланс уже уменьшен, второй транзакции не нужно, иначе пользователь заплатит дважды. `release_reserved` возвращает сумму и пишет `REFUND` — пара «списание/возврат» в `credit_transactions` даёт чистый ноль, и это видно в отчётах.

Теперь сама задача:

```python
# workers/ml_tasks.py — полная задача
import logging
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select

from app.db.sync_session import session_factory
from app.models import MLRequest, RequestStatus
from ml.predictor import SentimentPredictor
from workers.billing import (
    InsufficientCredits,
    commit_reserved,
    release_reserved,
    reserve_credits,
)
from workers.celery_app import celery_app

logger = logging.getLogger(__name__)

BATCH_SIZE = 500
CHUNK_FOR_PROGRESS = 500

_predictor: SentimentPredictor | None = None


def get_predictor() -> SentimentPredictor:
    """Один экземпляр модели на процесс воркера."""
    global _predictor
    if _predictor is None:
        _predictor = SentimentPredictor()
    return _predictor


class TransientError(Exception):
    """Временная ошибка: имеет смысл повторить."""


@celery_app.task(
    bind=True,
    name="workers.ml_tasks.process_ml_request",
    max_retries=3,
    default_retry_delay=5,
    rate_limit="30/m",
    acks_late=True,
)
def process_ml_request(self, request_uid: str) -> dict:
    uid = UUID(request_uid)

    with session_factory() as session:
        request = session.execute(
            select(MLRequest).where(MLRequest.request_uid == uid)
        ).scalar_one()
        if request.status == RequestStatus.DONE:
            return {"request_uid": request_uid, "status": "already_done"}

        request.status = RequestStatus.PROCESSING
        reviews: list[str] = request.input_data["reviews"]
        user_id = request.user_id
        session.commit()

        cost = Decimal(len(reviews))          # 1 кредит за строку
        if request.credits_charged == 0:
            try:
                reserve_credits(session, user_id, cost)
                request.credits_charged = cost
                session.commit()
            except InsufficientCredits as exc:
                session.rollback()
                _fail(session, uid, "insufficient_credits")
                return {"request_uid": request_uid, "status": "failed"}

    try:
        predictor = get_predictor()
        results: list[dict] = []
        total = len(reviews)
        for start in range(0, total, BATCH_SIZE):
            chunk = reviews[start : start + BATCH_SIZE]
            results.extend(predictor.predict_batch(chunk))
            processed = min(start + BATCH_SIZE, total)
            self.update_state(
                state="PROGRESS",
                meta={"current": processed, "total": total,
                      "percent": round(processed / total * 100)},
            )
    except Exception as exc:                   # инференс упал — вернуть деньги
        logger.exception("inference failed for %s", request_uid)
        final_attempt = self.request.retries >= self.max_retries
        with session_factory() as session:
            release_reserved(session, user_id, cost)
            if final_attempt:
                _fail(session, uid, "inference_error")
            else:
                _reset_charge(session, uid)    # следующий retry зарезервирует заново
            session.commit()
        raise self.retry(exc=TransientError(str(exc)), countdown=5 * (2 ** self.request.retries))

    with session_factory() as session:
        request = session.execute(
            select(MLRequest).where(MLRequest.request_uid == uid).with_for_update()
        ).scalar_one()
        request.result = {"predictions": results}
        request.status = RequestStatus.DONE
        commit_reserved(session, user_id, cost)
        session.commit()

    return {"request_uid": request_uid, "status": "done", "rows": len(results)}


def _fail(session, uid: UUID, error: str) -> None:
    request = session.execute(
        select(MLRequest).where(MLRequest.request_uid == uid).with_for_update()
    ).scalar_one()
    request.status = RequestStatus.FAILED
    request.result = {"error": error}
    session.commit()


def _reset_charge(session, uid: UUID) -> None:
    """Перед повтором обнуляем отметку о резерве: деньги уже возвращены."""
    request = session.execute(
        select(MLRequest).where(MLRequest.request_uid == uid).with_for_update()
    ).scalar_one()
    request.credits_charged = 0
    request.status = RequestStatus.PROCESSING
```

**Листинг 12.13.** `workers/ml_tasks.py` — полная задача. Разберём порядок, потому что «почему именно так» здесь важнее строк. **Первая транзакция** переводит запись в `processing` и фиксирует выбранные отзывы; никакой блокировки на время инференса не держится. **Резерв** идёт отдельной короткой транзакцией с `FOR UPDATE` и только если `credits_charged == 0` — это защита от двойного списания при повторе. **Инференс** идёт вне транзакции: батчами по 500 строк, с отчётом прогресса; если он падает, мы возвращаем резерв и **только потом** бросаем `retry` — иначе повтор попытается зарезервировать снова, а старый резерв останется висеть. **Финал** — одна транзакция: результат, `done`, снятие резерва. Если процесс умрёт между инференсом и финалом, повтор увидит `credits_charged > 0`, не будет списывать заново и просто пересчитает (предсказание детерминировано) — это и есть идемпотентность на практике. Служебные `_fail` и `_reset_charge` внизу задают два разных исхода: терминальный `failed` и промежуточный сброс перед повтором. `_reset_charge` обнуляет `credits_charged`, потому что деньги уже возвращены; без него повтор подтвердил бы несуществующий резерв и увёл `reserved_credits` в минус — ошибка, которую видно только на сверке (раздел 13.6).

Почему `credits_charged` — `Decimal(len(reviews))`, а не `len(reviews)`? Колонка — `Numeric(12, 2)` (глава 8), и сравнивать `Decimal` с `int` в SQLAlchemy можно, но лучше держать типы согласованными: цена в этой книге всегда `Decimal`. Почему не учитываем сложность текста (длина, язык)? Для MVP — фиксированная цена за строку; тарифы, скидки и бонусы появятся в главе 13, и тогда `cost` станет результатом вызова `pricing.quote(user, rows)`, а не умножением.

```mermaid
sequenceDiagram
    autonumber
    participant API as "FastAPI"
    participant DB as "PostgreSQL"
    participant R as "Redis"
    participant W as "Celery worker"

    API->>DB: INSERT ml_request (pending)
    API->>R: send_task(task_id=request_uid)
    API-->>API: 202 Accepted
    R->>W: deliver task
    W->>DB: status=processing
    W->>DB: BEGIN; SELECT balance FOR UPDATE
    W->>DB: reserve: balance -= cost, reserved += cost
    W->>DB: COMMIT
    loop "каждые 500 строк"
        W->>W: predict_batch(chunk)
        W->>R: update_state PROGRESS
    end
    W->>DB: BEGIN; result=..., status=done
    W->>DB: reserved -= cost; COMMIT
    Note over W,DB: ошибка → refund: reserved -= cost, balance += cost
    W-->>R: SUCCESS
```

**Рис. 12.4.** Жизненный цикл задачи с деньгами. На рисунке видно, что транзакции короткие и их три, а инференс — между второй и третьей. Именно поэтому падение воркера не оставляет «вечный лок» на балансе пользователя: блокировка живёт миллисекунды, а не минуты инференса.

## 12.8. Эндпоинты API

Теперь API-сторона. Два эндпоинта: принять задачу и отдать её статус.

```python
# app/schemas/ml.py
from pydantic import BaseModel, Field


class MLSubmitRequest(BaseModel):
    reviews: list[str] = Field(min_length=1, max_length=20_000)


class MLSubmitResponse(BaseModel):
    task_id: str
    status: str = "pending"
    rows: int
    credits_reserved: float


class MLStatusResponse(BaseModel):
    task_id: str
    status: str
    percent: int | None = None
    result: dict | None = None
```

**Листинг 12.14.** Схемы ML-эндпоинтов. `max_length=20_000` — не украшение: без верхней границы один пользователь может прислать миллион строк, и это упадёт не на валидации, а на памяти воркера. Верхняя граница — часть контракта, её обсуждают с продуктом (глава 1) и отражают в тарифе.

```python
# app/api/ml.py
from decimal import Decimal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import MLRequest, RequestStatus, User
from app.schemas.ml import MLStatusResponse, MLSubmitRequest, MLSubmitResponse
from workers.celery_app import celery_app

router = APIRouter(prefix="/ml", tags=["ml"])

MAX_ACTIVE_TASKS = 3
CREDIT_PER_ROW = Decimal("1")


@router.post("/submit", status_code=status.HTTP_202_ACCEPTED,
             response_model=MLSubmitResponse)
async def submit_ml_request(
    payload: MLSubmitRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MLSubmitResponse:
    active = await db.scalar(
        select(func.count()).select_from(MLRequest).where(
            MLRequest.user_id == user.id,
            MLRequest.status.in_([RequestStatus.PENDING, RequestStatus.PROCESSING]),
        )
    )
    if active >= MAX_ACTIVE_TASKS:
        raise HTTPException(status_code=429, detail="too many active tasks")

    request = MLRequest(
        request_uid=uuid4(),
        user_id=user.id,
        status=RequestStatus.PENDING,
        input_data={"reviews": payload.reviews},
    )
    db.add(request)
    await db.commit()

    celery_app.send_task(
        "workers.ml_tasks.process_ml_request",
        args=[str(request.request_uid)],
        task_id=str(request.request_uid),
        queue="ml",
    )
    return MLSubmitResponse(
        task_id=str(request.request_uid),
        rows=len(payload.reviews),
        credits_reserved=float(CREDIT_PER_ROW * len(payload.reviews)),
    )


@router.get("/status/{task_id}", response_model=MLStatusResponse)
async def get_ml_status(
    task_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MLStatusResponse:
    request = await db.scalar(
        select(MLRequest).where(
            MLRequest.request_uid == task_id, MLRequest.user_id == user.id
        )
    )
    if request is None:
        raise HTTPException(status_code=404, detail="task not found")

    percent = None
    if request.status == RequestStatus.PROCESSING:
        info = celery_app.AsyncResult(task_id).info
        if isinstance(info, dict):
            percent = info.get("percent")

    return MLStatusResponse(
        task_id=task_id,
        status=request.status.value,
        percent=percent,
        result=request.result,
    )
```

**Листинг 12.15.** `app/api/ml.py`. Три решения, на которые стоит посмотреть. `status_code=202` — семантика «принято в обработку»: не `200` (работа не сделана) и не `201` (ресурс создан, но главное — не это). Проверка лимита — обычный `COUNT` по активным задачам; на масштабе её заменит Redis-счётчик, но для MVP индекса `(user_id, status)` достаточно. `get_ml_status` ищет запись **по пользователю**: чужой `task_id` вернёт 404, а не чужие результаты — авторизация на уровне строки, та же привычка, что в главе 8.

Почему `percent` берётся из Celery, а `result` — из БД? Потому что прогресс — транспортная, быстро меняющаяся информация (её место в Redis), а результат — продуктовая (её место в PostgreSQL). Если Redis перезапустится, пользователь потеряет только проценты, но не результат; если Celery удалит старые записи по `result_expires`, эндпоинт продолжит работать.

## 12.9. Лимиты и мониторинг

Лимит «не больше трёх задач в работе» — не только защита от перегрузки, но и продуктовая механика: без него один пользователь с CSV-скриптом займёт всю очередь. Проверка стоит **до** создания записи (листинг 12.15), поэтому лишние задачи не попадают в БД и не тратят кредиты.

```mermaid
flowchart TD
    A["POST /ml/submit"] --> B{"JWT валиден?"}
    B -->|"нет"| E401["401 Unauthorized"]
    B -->|"да"| C{"активных задач < 3?"}
    C -->|"нет"| E429["429 Too Many Requests"]
    C -->|"да"| D{"reviews не пустые<br/>и ≤ 20 000?"}
    D -->|"нет"| E422["422 Validation Error"]
    D -->|"да"| F["INSERT ml_request<br/>status=pending"]
    F --> G["send_task → Redis"]
    G --> H["202 Accepted<br/>task_id"]
    H --> I["GET /ml/status/{task_id}<br/>polling"]
```

**Рис. 12.5.** Порядок проверок при приёме задачи. На рисунке видно, что дорогие операции (запись в БД, постановка в очередь) стоят после всех проверок: отказ на любом шаге не создаёт мусорных записей и не тратит ресурсы. Тот же порядок будет у middleware `check_credits` в главе 13 — сначала «можно ли», потом «делаем».

Для наблюдения за очередью — **Flower**: веб-интерфейс Celery, который показывает задачи, воркеров, время выполнения и графики. Запускается отдельным процессом:

```bash
celery -A workers.celery_app.celery_app flower --port=5555
```

**Листинг 12.16.** Flower. В Docker Compose (глава 16) он станет сервисом `flower`, а в продакшене его закроют авторизацией и внутренней сетью: это диагностический инструмент, а не публичная страница.

> [!tip] Попробуй сам
> Отправь пять задач подряд (например, через цикл в консоли или `curl` в Swagger) и убедись, что три уходят в работу, а две получают `429`. Затем открой Flower и посмотри, как задачи переходят `PENDING → STARTED → PROGRESS → SUCCESS`. Убей воркер в середине инференса (Ctrl+C) и запусти снова: задача должна вернуться в очередь и завершиться, а кредиты — списаться ровно один раз. Проверь это в `credit_transactions`: там должна быть ровно одна запись `ml_request` на задачу.

## Резюме

- Убедились на замере, что синхронный инференс блокирует event loop и превращает один тяжёлый запрос в простой всего API.
- Развели три роли очереди: producer (FastAPI), broker (Redis), worker (Celery), и добавили backend результатов (PostgreSQL) как источник продуктовой истины.
- Настроили Celery-приложение: JSON-сериализация, `acks_late`, prefetch=1, отдельная очередь `ml`.
- Написали первую задачу и научились ставить её с `task_id = request_uid` — без таблицы соответствий.
- Обеспечили надёжность: retry с экспоненциальным backoff только для временных ошибок, ранний выход по `done`, резерв один раз на задачу.
- Согласовали статусы: четыре продуктовых состояния против шести транспортных; прогресс — в Redis, результат — в PostgreSQL.
- Собрали `process_ml_request`: короткие транзакции вокруг денег, инференс вне транзакции, возврат резерва при провале.
- Сделали `POST /ml/submit` (202) и `GET /ml/status/{task_id}` с проверкой владельца и лимитом в три активные задачи.
- Подключили Flower для наблюдения за очередью.

## Состояние репозитория

- **Создано:** `workers/celery_app.py`, `workers/ml_tasks.py`, `workers/billing.py` (синхронный резерв/подтверждение/возврат), `app/db/sync_session.py`, `app/api/ml.py`, `app/schemas/ml.py`.
- **Дополнено:** `app/core/config.py` (`redis_url`, `celery_backend_url`); `app/main.py` — роутер `ml`; зависимости `celery[redis]`, `flower`.
- **Схема БД:** без изменений — `ml_requests` из главы 8 уже содержит `status`, `input_data`, `result`, `credits_charged`; `request_uid` работает и как `task_id`.
- **Наследует:** `MLRequest` и `CreditBalance` из глав 7–8, `get_current_user` из главы 11, `SentimentPredictor` из главы 10 (загружается один раз на процесс воркера).
- **Дальше по нити:** в главе 13 резерв станет частью биллинговой спеки: тот же `reserve → commit/release` появится в оплате, а `CreditTransaction` — в аудите. В главе 15 задача получит тест с замоканным `sentiment`, в главе 17 — метрики длительности.

**Что дальше.** Задачи считаются, деньги резервируются — но пополнить баланс пока негде: `CreditBalance` создаётся пустым при регистрации, а `Payment` никто не заполняет. В главе 13 мы построим биллинг: пакеты кредитов, платёжный шлюз, вебхуки с проверкой подписи и идемпотентностью, аудит операций и маркетинговые механики — промокоды, лояльность и рефералку.
