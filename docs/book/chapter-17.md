---
title: Глава 17. Observability логи, метрики, алерты
---


# Глава 17. Observability: логи, метрики, алерты

> *«Сервис, о котором ты узнаёшь от пользователя, — это не сервис, а слух. Наблюдаемость начинается там, где ты узнаёшь первым.»*
>
> В главе 16 стек стал воспроизводимым, но остался чёрным ящиком: контейнеры запущены, а что внутри — неизвестно. Если воркер падает на каждом десятом отзыве, если кредиты уходят в минус, если p95 вырос с 80 мс до 4 секунд — ты узнаешь об этом из гневного письма. В этой главе мы поставим три прибора: структурированные логи с `request_id`, метрики Prometheus и алерты, которые звонят раньше пользователя.

**В этой главе:**

- разберёшь три столпа наблюдаемости и чем она отличается от мониторинга;
- доведёшь structlog до продакшен-формата и протянешь `request_id` от API до воркера;
- научишься считать метрики: Counter, Histogram, Gauge — и не плодить лейблы;
- добавишь технические и бизнес-метрики в SentimentApp;
- поднимешь Prometheus и Grafana в compose и соберёшь первую панель;
- поймёшь, когда трейсы окупаются, а когда это преждевременная роскошь;
- настроишь алерты на бизнес-события: минус на балансе, рост ошибок, застрявшая очередь.

## 17.1. Три столпа

**Наблюдаемость** (observability) — свойство системы отвечать на вопросы о своём внутреннем состоянии по внешним сигналам. **Мониторинг** — набор заранее известных проверок: «жив ли», «не выше ли CPU 90%». Разница в вопросах. Мониторинг отвечает на «что сломалось», наблюдаемость — на «почему» и «у кого именно».

Классическая тройка сигналов:

- **Логи** — дискретные события с контекстом: «задача `a1b2` упала на строке 47, `IntegrityError`, пользователь 12». Дорогие по объёму, богатые по смыслу.
- **Метрики** — числа, агрегированные во времени: сколько запросов, какая латентность, сколько кредитов списано. Дешёвые, но без контекста.
- **Трейсы** — путь одного запроса через сервисы: API → Redis → worker → PostgreSQL, с длительностью каждого шага.

```mermaid
flowchart TB
    Q["Вопрос: почему у пользователя 12 задача висит 4 минуты?"]
    Q --> L["Логи<br/>request_id=abc, task=a1b2<br/>«retry 3/3, ReadTimeout»"]
    Q --> M["Метрики<br/>queue_depth=812<br/>p95=4200ms"]
    Q --> T["Трейсы<br/>API 12ms → Redis 3ms<br/>→ worker 4180ms → DB 40ms"]
    L --> A["Ответ: Redis переполнен,<br/>воркеры не успевают"]
    M --> A
    T --> A
    style Q fill:#dbeafe,stroke:#1e40af
    style A fill:#d7eed7,stroke:#2e7d32
```

**Рис. 17.1.** Три сигнала отвечают на один вопрос по-разному. На рисунке 17.1 видно, что метрики первыми показывают **масштаб** проблемы, логи дают **конкретный случай**, а трейсы — **где именно** потерялось время. Без метрик ты будешь искать иголку в логах; без логов не поймёшь, какая задача упала; без трейсов не отличишь медленную БД от медленной модели.

Для SaaS важен ещё один разрез: **технические** и **бизнес-метрики**. «CPU 40%» не говорит, зарабатывает ли продукт. «Списано 12 000 кредитов за час, из них 800 — с ошибкой» говорит. В этой главе мы будем мониторить не сервер, а продукт: сколько задач, сколько денег, сколько отказов.

## 17.2. Логи

В главе 5 мы начали structlog: JSON-формат и поля `timestamp`, `level`, `event`, `request_id`. Теперь доведём до состояния, в котором логи можно искать и связывать.

Три принципа. Первый: **лог — событие, а не предложение**. Не `"user 12 charged 100 credits"`, а `event="credits_charged", user_id=12, amount=100, reason="ml_request"`. По полям можно фильтровать, по тексту — только читать глазами. Второй: **контекст прикрепляется один раз**. `request_id`, `user_id`, `path` должны появляться в каждой записи внутри запроса, а не передаваться параметром в каждую функцию. Третий: **уровни имеют смысл**. `info` — бизнес-события (задача создана, платёж обработан), `warning` — деградация (retry, медленный запрос), `error` — то, что требует внимания, `debug` — только локально.

```python
# app/core/logging.py
import logging
import sys
import uuid
from contextvars import ContextVar

import structlog
from structlog.contextvars import bind_contextvars, merge_contextvars

request_id_ctx: ContextVar[str] = ContextVar("request_id", default="-")


def bind_request_id(request_id: str | None = None) -> str:
    value = request_id or uuid.uuid4().hex[:12]
    request_id_ctx.set(value)
    bind_contextvars(request_id=value)
    return value


def configure_logging(level: str = "INFO") -> None:
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, level.upper()),
    )
    structlog.configure(
        processors=[
            merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(ensure_ascii=False),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(
            getattr(logging, level.upper())
        ),
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


log = structlog.get_logger()
```

**Листинг 17.1.** `app/core/logging.py`. `merge_contextvars` — ключевой процессор: он добавляет в каждую запись всё, что привязано к контексту, включая `request_id`, поэтому `log.info("task_started")` в глубине сервиса автоматически содержит идентификатор запроса. `TimeStamper(utc=True)` — время в UTC: локальное время сервера в другом часовом поясе превращает корреляцию логов и метрик в головоломку. `JSONRenderer(ensure_ascii=False)` оставляет кириллицу читаемой — иначе текст отзыва превратится в `\u043e\u0442...`. `cache_logger_on_first_use=True` ускоряет логирование, но означает, что конфигурацию нельзя менять после первого лога — в тестах это иногда мешает, поэтому `configure_logging` вызывается ровно один раз при старте.

Чтобы `request_id` появлялся сам, нужен middleware. Он же кладёт идентификатор в заголовок ответа — это позволяет пользователю прислать его в поддержку, а тебе — найти все записи по одному запросу.

```python
# app/main.py — middleware
import time

from fastapi import FastAPI, Request

from app.core.logging import bind_request_id, log

app = FastAPI(title="SentimentApp")


@app.middleware("http")
async def request_context(request: Request, call_next):
    request_id = bind_request_id(request.headers.get("X-Request-ID"))
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        log.exception("request_failed", path=request.url.path,
                      method=request.method)
        raise
    elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
    response.headers["X-Request-ID"] = request_id
    log.info("request_finished", path=request.url.path,
             method=request.method, status=response.status_code,
             duration_ms=elapsed_ms)
    return response
```

**Листинг 17.2.** Middleware контекста. Если клиент прислал `X-Request-ID` (например, наш дашборд или внешний интегратор), мы его сохраняем: тогда цепочка «браузер → шлюз → API» имеет один идентификатор во всех системах. Если нет — генерируем. `log.exception` внутри `except` важен: он пишет трейсбек, а не только сообщение, и делает это до того, как FastAPI вернёт 500.

Дальше — самое интересное: как `request_id` попадает в Celery-воркер, который живёт в другом процессе. Ответ: через заголовки задачи.

```python
# app/api/ml.py — передача контекста в очередь
from celery import current_app
from app.core.logging import request_id_ctx

current_app.send_task(
    "workers.ml_tasks.process_ml_request",
    args=[request.id],
    task_id=request.request_uid,
    headers={"request_id": request_id_ctx.get()},
)
```

```python
# workers/ml_tasks.py — приём контекста
from celery import Task
from app.core.logging import bind_request_id, log


class ContextTask(Task):
    def __call__(self, *args, **kwargs):
        headers = self.request.headers or {}
        bind_request_id(headers.get("request_id"))
        log.info("task_received", task_id=self.request.id, name=self.name)
        return super().__call__(*args, **kwargs)


@celery_app.task(base=ContextTask, bind=True, name="workers.ml_tasks.process_ml_request")
def process_ml_request(self, request_id: int) -> None:
    ...
```

**Листинг 17.3.** Сквозной `request_id`. Воркер не знает про HTTP, но получает заголовок задачи и привязывает тот же идентификатор. Теперь `grep abc123` по логам API и воркера даёт полную историю: запрос принят, задача поставлена, воркер начал, воркер упал, retry, успех. Без этого поиск «почему задача висела» начинается с сопоставления времени с точностью до секунды — и обычно заканчивается ничем.

```mermaid
sequenceDiagram
    autonumber
    participant U as "Клиент"
    participant API as "FastAPI"
    participant R as "Redis"
    participant W as "Celery worker"
    participant DB as "PostgreSQL"

    U->>API: POST /ml/submit (X-Request-ID: abc123)
    API->>API: bind_request_id("abc123")
    API->>DB: INSERT ml_requests
    API->>R: send_task(headers={request_id: abc123})
    API-->>U: 202 + X-Request-ID: abc123
    R-->>W: задача с headers
    W->>W: bind_request_id("abc123")
    W->>DB: UPDATE status=processing
    W->>W: inference
    W->>DB: UPDATE status=done
    Note over API,W: один grep abc123 → вся история
```

**Рис. 17.2.** Путь correlation ID через процессы. На рисунке 17.2 видно, что идентификатор рождается на границе API и путешествует в заголовке задачи: воркер не «угадывает» его по времени, а получает явно. Это единственный надёжный способ связать синхронный и асинхронный контуры.

> [!warning] Типичные ошибки
> **1. Логи без `request_id`.** Симптом: ошибка есть, а к какому запросу относится — непонятно; в логах двадцать одинаковых `task failed`. Лекарство: middleware + contextvars + заголовки задач, как в листингах 17.2–17.3.
> **2. Логирование целых объектов.** Симптом: в JSON-логе `input_data` на 200 КБ, диск кончается за неделю, а секреты и персональные данные утекают в хранилище логов. Лекарство: логируй идентификаторы и агрегаты (`rows=500`), а не полезную нагрузку; для отзыва — длину и хеш, не текст.
> **3. `print()` и f-строки.** Симптом: логи есть, но их нельзя фильтровать по уровню и полям. Лекарство: один логгер, структурные поля, никаких `print` в коде приложения.

## 17.3. Метрики

Метрика — число с именем, метками и временной меткой. Prometheus забирает метрики сам (**pull**): раз в 15 секунд стучится на `/metrics` и сохраняет значения. Приложение не отправляет ничего наружу — это удобно: если сервис умер, Prometheus это увидит по отсутствию ответа.

Четыре типа, которых хватает почти всегда:

| Тип | Что считает | Пример в SentimentApp |
|---|---|---|
| Counter | только растёт | `ml_requests_total`, `http_requests_total` |
| Histogram | распределение значений по бакетам | `ml_request_duration_seconds`, `http_request_duration_seconds` |
| Gauge | текущее значение, растёт и падает | `ml_queue_depth`, `celery_active_tasks` |
| Summary | квантили на клиенте | почти не нужен: квантили считает Prometheus |

**Таблица 17.1.** Типы метрик. Summary выглядит удобно, но квантили нельзя агрегировать между инстансами: p95 двух подов — не p95 сервиса. Для нас это значит: Histogram + `histogram_quantile` в PromQL, а не Summary.

```python
# app/core/metrics.py
from prometheus_client import Counter, Gauge, Histogram

ML_REQUESTS = Counter(
    "ml_requests_total",
    "ML requests by status and tariff",
    ["status", "tariff"],
)
ML_ROWS = Counter(
    "ml_rows_total",
    "Processed review rows",
    ["tariff"],
)
ML_DURATION = Histogram(
    "ml_request_duration_seconds",
    "End-to-end ML request duration",
    ["model_version"],
    buckets=(0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 30, 60),
)
CREDITS_SPENT = Counter(
    "ml_credits_spent_total",
    "Credits charged for ML work",
    ["tariff", "model_version"],
)
QUEUE_DEPTH = Gauge(
    "ml_queue_depth",
    "Tasks waiting in the ml queue",
)
```

**Листинг 17.4.** `app/core/metrics.py`. Имена — по конвенции Prometheus: `<namespace>_<unit>_total` для счётчиков, `_seconds` для времени, `_bytes` для размера. `buckets` подобраны под наш SLA (глава 10: p95 < 100 мс на отзыв, но батч из 500 строк — секунды), а не «по умолчанию»: дефолтные бакеты Prometheus (0.005…10) дают плохую точность на секундных операциях.

Лейблы — самая опасная часть метрик. Каждый уникальный набор лейблов — отдельная временная серия, и Prometheus хранит их все. `user_id` в лейбле — классическая ошибка: тысяча пользователей даст тысячу серий, память вырастет, а запросы станут медленными. **Правило: лейблы — из маленького фиксированного множества** (тариф, статус, версия модели, эндпоинт). Всё, что имеет высокую кардинальность (пользователь, `task_id`, email), живёт в БД и достаётся запросом, а не лейблом.

Именно поэтому в листинге 17.4 нет `user_id`, хотя план главы упоминает его. «Топ-10 пользователей по тратам» — это SQL-отчёт по `credit_transactions` (глава 13), а не метрика; панель Grafana может показывать его через отдельный экспортёр, но не через лейбл на счётчике. Это тот случай, когда инженерное правило важнее буквы плана: кардинальность убивает Prometheus быстрее, чем трафик.

```python
# app/main.py — подключение метрик
from prometheus_fastapi_instrumentator import Instrumentator

Instrumentator(
    should_group_status_codes=True,
    excluded_handlers=["/metrics", "/health"],
).instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)
```

**Листинг 17.5.** Автоматические HTTP-метрики. `prometheus-fastapi-instrumentator` даёт `http_requests_total` и `http_request_duration_seconds` с лейблами `method`, `handler`, `status` — этого достаточно для базовых панелей. `excluded_handlers` убирает сам `/metrics` и healthcheck: иначе скрейп создаёт метрики о скрейпе и графики становятся самоподобными. `include_in_schema=False` прячет служебный эндпоинт из Swagger — пользователю API он не нужен.

```python
# app/api/ml.py — бизнес-события
from app.core.metrics import CREDITS_SPENT, ML_DURATION, ML_REQUESTS, ML_ROWS

ML_REQUESTS.labels(status="accepted", tariff=user.tariff).inc()
# ... после успешной задачи
ML_REQUESTS.labels(status="done", tariff=user.tariff).inc()
ML_ROWS.labels(tariff=user.tariff).inc(len(reviews))
CREDITS_SPENT.labels(tariff=user.tariff,
                     model_version=result["model_version"]).inc(cost)
ML_DURATION.labels(model_version=result["model_version"]).observe(elapsed)
```

**Листинг 17.6.** Бизнес-метрики в обработчике. Счётчик `ML_REQUESTS` с лейблом `status` даёт сразу четыре полезных отношения: долю ошибок (`failed / total`), конверсию оплаты в работу, распределение по тарифам, динамику принятых задач. `CREDITS_SPENT` — это выручка в кредитах: график «кредиты в час» падает раньше, чем график RPS, и это сигнал «что-то сломали в биллинге или в очереди».

`QUEUE_DEPTH` обновляется не приложением, а отдельным экспортёром или периодической задачей: `redis.llen("ml")` раз в 15 секунд. Проще всего — маленький sidecar-скрипт или `celery inspect` в cron; в SentimentApp мы делаем это фоновой задачей Celery beat, чтобы не плодить процессы:

```python
# workers/beat.py
from celery.schedules import crontab

from app.core.metrics import QUEUE_DEPTH
from workers.celery_app import celery_app


@celery_app.on_after_configure.connect
def setup_periodic(sender, **kwargs):
    sender.add_periodic_task(15.0, report_queue_depth.sgn(), name="queue-depth")


@celery_app.task
def report_queue_depth() -> None:
    import redis
    from app.core.config import settings

    client = redis.from_url(settings.redis_url)
    QUEUE_DEPTH.set(client.llen("ml"))
```

**Листинг 17.7.** Gauge глубины очереди. `llen("ml")` — длина списка, в который Celery кладёт сообщения; это приблизительная, но достаточная метрика «сколько ждёт». Точное число активных задач даёт `celery inspect active`, но он дорогой и не предназначен для частого вызова: на проде `inspect` раз в 15 секунд сам создаёт нагрузку на брокер. `beat` только ставит задачу по расписанию; выполняет её воркер, поэтому gauge оказывается в том процессе, который отдаёт `/metrics`, и его видно на скрейпе `worker:9108`.

У метрики есть тонкость с несколькими воркерами: у каждого свой gauge, и Prometheus получает разные значения с разных инстансов. Это нормально, пока `llen` читается из общего Redis: значения совпадают с точностью до момента скрейпа. Если воркеры начнут считать глубину по-своему (например, только свою очередь), панель придётся агрегировать через `max`, а не `sum` — иначе получится кратное завышение.

```mermaid
flowchart LR
    A["FastAPI<br/>/metrics"] -->|"scrape 15s"| P["Prometheus"]
    W["Celery worker<br/>/metrics :9108"] -->|"scrape 15s"| P
    B["Beat<br/>queue depth"] --> P
    P --> G["Grafana<br/>панели"]
    P --> AM["Alertmanager"]
    AM -->|"webhook"| TG["Telegram"]
    AM -->|"webhook"| API["FastAPI /alerts"]
    style P fill:#dbeafe,stroke:#1e40af
    style G fill:#d7eed7,stroke:#2e7d32
    style TG fill:#fdebc8,stroke:#b8860b
```

**Рис. 17.3.** Конвейер метрик. На рисунке 17.3 видно разделение ролей: приложение только отдаёт числа, Prometheus хранит и агрегирует, Grafana рисует, Alertmanager решает, кому и когда сообщить. Приложение не знает ни про Grafana, ни про Telegram — и это правильно: смена канала алертов не должна требовать деплоя сервиса.

## 17.4. Бизнес-метрики

Разница между «техническими» и «бизнес-метриками» — не в инструменте, а в вопросе. Технические отвечают «жив ли», бизнес-метрики — «работает ли продукт». Для SentimentApp четыре обязательных:

1. **Кредиты в час** (`rate(ml_credits_spent_total[1h])`) — потребление продукта. Падение на 70% при том же RPS означает, что задачи выполняются бесплатно (баг в биллинге) или что пользователи ушли.
2. **Доля ошибок по тарифам** (`ml_requests_total{status="failed"}`) — если у free-пользователей ошибок 30%, а у pro 2%, проблема не в модели, а в лимитах или в очереди.
3. **p95 латентности по версии модели** — регрессия после обновления артефакта видна здесь раньше, чем в жалобах.
4. **Глубина очереди и возраст старейшей задачи** — «сколько ждёт» важнее «сколько в работе»: 500 задач, которые выполняются за минуту, — норма; 5 задач, старейшая из которых ждёт 40 минут, — инцидент.

Возраст старейшей задачи — метрика, которую легко пропустить и которая ловит самый неприятный класс отказов: воркер жив, но не обрабатывает очередь (например, застрял на `FOR UPDATE` или на сетевом вызове без таймаута).

```promql
# доля ошибок ML за 5 минут
sum(rate(ml_requests_total{status="failed"}[5m]))
  /
sum(rate(ml_requests_total[5m]))

# p95 длительности батча по версии модели
histogram_quantile(
  0.95,
  sum by (le, model_version) (rate(ml_request_duration_seconds_bucket[5m]))
)

# кредиты в час по тарифам
sum by (tariff) (increase(ml_credits_spent_total[1h]))

# очередь не пустеет 10 минут
avg_over_time(ml_queue_depth[10m]) > 50
```

**Листинг 17.8.** Четыре PromQL-запроса, которые станут панелями. `rate(...[5m])` — скорость роста счётчика в секунду; `increase(...[1h])` — сколько прибавилось за час. `histogram_quantile` работает только с `_bucket`-сериями и требует `le` в группировке — забыть `le` означает получить бессмысленное число. `avg_over_time` для gauge сглаживает всплески: одиночный скачок очереди — не инцидент, устойчивый рост — инцидент.

## 17.5. Grafana

Prometheus хранит данные, Grafana их показывает. Ставить её в compose — пять строк; важнее, что должно быть на панели. Хороший дашборд отвечает на вопросы в порядке приоритета: «работает ли продукт», «что с деньгами», «где деградация», «что сломано».

```yaml
# docker-compose.yml — дополнение
services:
  prometheus:
    image: prom/prometheus:v2.54.1
    volumes:
      - ./ops/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./ops/alerts.yml:/etc/prometheus/alerts.yml:ro
      - promdata:/prometheus
    command:
      - "--config.file=/etc/prometheus/prometheus.yml"
      - "--storage.tsdb.retention.time=15d"
    ports:
      - "9090:9090"

  grafana:
    image: grafana/grafana:11.1.0
    environment:
      GF_SECURITY_ADMIN_PASSWORD: ${GRAFANA_PASSWORD}
      GF_USERS_ALLOW_SIGN_UP: "false"
    volumes:
      - grafanadata:/var/lib/grafana
      - ./ops/grafana/provisioning:/etc/grafana/provisioning:ro
    ports:
      - "3000:3000"
    depends_on:
      - prometheus

volumes:
  promdata:
  grafanadata:
```

```yaml
# ops/prometheus.yml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

rule_files:
  - /etc/prometheus/alerts.yml

scrape_configs:
  - job_name: api
    metrics_path: /metrics
    static_configs:
      - targets: ["api:8000"]

  - job_name: worker
    metrics_path: /metrics
    static_configs:
      - targets: ["worker:9108"]

  - job_name: node
    static_configs:
      - targets: ["node-exporter:9100"]
```

**Листинг 17.9.** Prometheus и Grafana в compose, конфиг скрейпа. `retention.time=15d` — компромисс между историей и диском: для MVP двух недель хватает, а сырые метрики за год никому не нужны (для долгосрочных трендов есть recording rules и внешнее хранилище). `metrics_path: /metrics` у воркера требует, чтобы воркер поднял HTTP-сервер метрик (`prometheus_client.start_http_server(9108)` в `celery_app.py`) — без этого scrape будет получать `connection refused`.

Панели первой очереди:

| Панель | Запрос | Зачем |
|---|---|---|
| RPS по эндпоинтам | `sum by (handler) (rate(http_requests_total[5m]))` | видеть нагрузку и её источник |
| p95 / p99 latency | `histogram_quantile(0.95, ...)` | SLA и регрессии |
| Доля 5xx | `sum(rate(http_requests_total{status=~"5.."}[5m]))` | здоровье API |
| Кредиты в час | `sum by (tariff) (increase(ml_credits_spent_total[1h]))` | продукт и деньги |
| Очередь | `ml_queue_depth` + `avg_over_time` | застрявшие задачи |
| p95 инференса | `histogram_quantile(0.95, ... ml_request_duration_seconds_bucket)` | деградация модели |
| CPU / RAM | `node_*` от node_exporter | ресурсы |

**Таблица 17.2.** Минимальный дашборд SentimentApp. Семь панелей — это не «чем больше, тем лучше»: каждая отвечает на вопрос, который задают в инциденте. Панель без такого вопроса — украшение, а украшения на дежурном дашборде мешают.

Импорт готового дашборда (Dashboard ID 3662 для FastAPI, 1860 для Node Exporter) экономит вечер, но не отменяет главного: **панели под свои метрики**. Готовый дашборд не знает про `ml_credits_spent_total`, и его придётся дополнять.

## 17.6. Трейсы

Трейс — дерево **спанов**: один спан на каждый шаг с длительностью, атрибутами и ссылкой на родителя. В SentimentApp трейс одного запроса выглядит так: `POST /ml/submit` (12 мс) → `INSERT ml_request` (3 мс) → `send_task` (2 мс); а в воркере — отдельный трейс `process_ml_request` (4.2 с) → `reserve_credits` (8 мс) → `predict_batch` (4.1 с) → `save_result` (15 мс).

Трейсы окупаются, когда сервисов больше двух и непонятно, **где** теряется время. Пока у тебя один API и один воркер, метрик p95 и логов с `request_id` обычно хватает. Поэтому в книге трейсинг — опциональный раздел: инструмент мощный, но добавляет зависимости, агента и нагрузку.

```python
# app/core/tracing.py — опционально
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor


def setup_tracing(service_name: str, endpoint: str) -> None:
    provider = TracerProvider(
        resource=Resource.create({"service.name": service_name})
    )
    provider.add_span_processor(
        BatchSpanProcessor(OTLPSpanExporter(endpoint=f"{endpoint}/v1/traces"))
    )
    trace.set_tracer_provider(provider)


tracer = trace.get_tracer("sentiment")
```

**Листинг 17.10.** Минимальная настройка OpenTelemetry. `BatchSpanProcessor` отправляет спаны пачками, а не по одному — иначе на каждый запрос будет лишний HTTP. `service.name` обязателен: без него в Jaeger все спаны смешаются в один безымянный сервис. Дальше — `FastAPIInstrumentor.instrument_app(app)` и `CeleryInstrumentor().instrument()`, и контекст трейса поедет через заголовки задач так же, как `request_id`.

Ключевое решение: **не включать трейсинг в MVP по умолчанию**. Он полезен на этапе, когда появился второй сервис или внешний шлюз, и вреден, когда ты ещё не умеешь читать метрики. Сначала логи и метрики, потом трейсы — не наоборот.

Проверь себя: чем наблюдаемость отличается от мониторинга? Мониторинг отвечает на заранее известные вопросы («жив ли», «не выше ли CPU»), наблюдаемость позволяет задать новый вопрос по данным («почему у пользователя 12 задача висела 4 минуты»). Зачем лейблы в метриках? Чтобы разрезать агрегат по измерению — тарифу, статусу, версии; без лейблов график один и не отвечает «у кого». Что такое correlation ID? Идентификатор, который связывает все записи и спаны одного запроса через процессы; он не заменяет трейс, но делает логи сквозными.

## 17.7. Алерты

Алерт — это не график, а действие. Плохой алерт будит ночью из-за всплеска, который прошёл сам; хороший — приходит, когда ломается то, что нельзя починить утром. Принцип: **алертим на симптомы для пользователя и на деньги, а не на причину**. «CPU 85%» — причина, которая может быть нормой. «Доля ошибок > 5% пять минут» — симптом.

```yaml
# ops/alerts.yml
groups:
  - name: sentiment-business
    rules:
      - alert: CreditsNegative
        expr: credit_balance_min < 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "Баланс ушёл в минус"
          description: "Минимальный баланс: {{ $value }} кредитов; найди пользователя запросом по credit_balances"

      - alert: MlErrorRateHigh
        expr: |
          sum(rate(ml_requests_total{status="failed"}[5m]))
            /
          sum(rate(ml_requests_total[5m])) > 0.05
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Доля ошибок ML выше 5% десять минут"

      - alert: QueueStuck
        expr: ml_queue_depth > 50
        for: 10m
        labels:
          severity: critical
        annotations:
          summary: "Очередь не пустеет: {{ $value }} задач"

      - alert: LatencyRegression
        expr: |
          histogram_quantile(
            0.95,
            sum by (le) (rate(ml_request_duration_seconds_bucket[10m]))
          ) > 2
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "p95 инференса выше 2 секунд"

      - alert: NoCreditsSpent
        expr: sum(increase(ml_credits_spent_total[1h])) == 0
        for: 1h
        labels:
          severity: warning
        annotations:
          summary: "Час без единого списания — биллинг или трафик?"
```

**Листинг 17.11.** Правила алертов. `for` — обязательная часть: без него любой всплеск при 15-секундном скрейпе превращается в уведомление. `NoCreditsSpent` выглядит странно, но ловит тихий отказ: сервис отвечает 200, задачи «выполняются», а деньги не списываются — ровно та ошибка, которую не видно на графиках RPS. `CreditsNegative` требует метрики `credit_balance_min`: её отдаёт отдельный экспортёр, который раз в минуту делает `SELECT min(balance) FROM credit_balances`. Пользователя по отрицательному балансу ищут запросом в БД, а не лейблом — иначе кардинальность снова выросла бы вместе с числом клиентов.

Маршрутизация в Telegram — десять строк в Alertmanager:

```yaml
# ops/alertmanager.yml
route:
  receiver: telegram
  group_by: [alertname]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
receivers:
  - name: telegram
    telegram_configs:
      - bot_token_file: /etc/alertmanager/token
        chat_id: -1001234567890
        parse_mode: HTML
        send_resolved: true
```

**Листинг 17.12.** Alertmanager → Telegram. `group_by: [alertname]` склеивает одинаковые алерты в одно сообщение: иначе падение базы породит пятьдесят уведомлений «endpoint недоступен». `send_resolved: true` присылает «всё хорошо» — это важнее, чем кажется: без него дежурный не знает, чинить ли ещё. `repeat_interval: 4h` напоминает о нерешённом, но не спамит каждые пять минут.

```mermaid
stateDiagram-v2
    [*] --> Inactive
    Inactive --> Pending: expr истинно
    Pending --> Inactive: условие пропало
    Pending --> Firing: прошло for
    Firing --> Resolved: условие пропало
    Resolved --> [*]
    note right of Pending
        for: 10m
        защита от всплесков
    end note
    note right of Firing
        уведомление в Telegram
        repeat_interval 4h
    end note
```

**Рис. 17.4.** Жизненный цикл алерта. На рисунке 17.4 видно, что между «условие стало истинным» и «человек получил сообщение» есть пауза `for`: она отсекает короткие всплески. Если поставить `for: 0`, ты будешь получать уведомления о каждом скрейпе, где ошибка попала в окно, и через неделю отключишь алерты совсем — худший из возможных исходов.

> [!tip] Попробуй сам
> Добавь метрику на своё ключевое действие — например, `dashboard_logins_total` или `csv_upload_bytes`. Подними Prometheus и Grafana, построй панель «за последний час» и вызови действие десять раз. Затем сломай его намеренно (передай битый CSV) и убедись, что на графике видно рост ошибок, а в логах — тот же `request_id`, что в ответе API.

> [!warning] Типичные ошибки
> **1. Алерт на CPU.** Симптом: ночные уведомления «CPU 90%», сервис работает нормально. Причина: алерт на причину, а не на симптом. Лекарство: алертить на латентность, ошибки, деньги и возраст очереди; CPU — только как панель для разбора.
> **2. Метрика с `user_id` в лейбле.** Симптом: Prometheus съел память, запросы тормозят. Лекарство: фиксированные лейблы, топы — через SQL.
> **3. Нет `for`.** Симптом: шторм уведомлений на каждый деплой. Лекарство: `for` не меньше 5–10 минут для предупреждений.
> **4. Алерт, который некуда отправить.** Симптом: правило есть, но Telegram-бот не настроен, и алерт «сработал в пустоту». Лекарство: раз в месяц проверять канал тестовым уведомлением — как бэкап, который не восстанавливали.

## Резюме

- Развели наблюдаемость и мониторинг: первая отвечает на новые вопросы, второй — на заранее известные.
- Связали три сигнала: логи дают случай, метрики — масштаб, трейсы — место потери времени.
- Довели structlog до JSON с полями и протянули `request_id` из HTTP в Celery через заголовки задач.
- Освоили Counter, Histogram, Gauge и правило фиксированных лейблов; отказались от `user_id` в метриках.
- Добавили технические (`http_*`) и бизнес-метрики (`ml_credits_spent_total`, `ml_queue_depth`).
- Подняли Prometheus и Grafana в compose, собрали минимальный дашборд из семи панелей.
- Разобрали, когда трейсы окупаются, и почему в MVP они опциональны.
- Настроили алерты на деньги, ошибки, очередь и латентность с маршрутизацией в Telegram.

> [!info] Состояние репозитория
> - **Создано:** `app/core/metrics.py`, `app/core/tracing.py` (опционально), `workers/beat.py`, `ops/prometheus.yml`, `ops/alerts.yml`, `ops/alertmanager.yml`, `ops/grafana/provisioning/`.
> - **Дополнено:** `app/core/logging.py` (`bind_request_id`, JSON-рендер), `app/main.py` (middleware, `/metrics`), `app/api/ml.py` (бизнес-метрики), `workers/ml_tasks.py` (`ContextTask`), `workers/celery_app.py` (HTTP-сервер метрик на 9108), `docker-compose.yml` (prometheus, grafana, alertmanager).
> - **Инфраструктура:** retention 15 дней, скрейп 15 секунд, отдельные джобы для API, воркера и node_exporter.
> - **Наследует:** structlog из главы 5, `celery_app` и `send_task` из главы 12, `CreditTransaction` и баланс из главы 13, `/health` из главы 3, compose из главы 16.
> - **Дальше по нити:** в главе 18 метрики помогут увидеть атаку (всплеск 429 и логинов), в главе 19 Prometheus и Grafana переедут на прод-сервер вместе с node_exporter.

## Что дальше

Сервис теперь виден: ты знаешь, сколько задач, денег и ошибок. Следующий вопрос — кто и как может это сломать намеренно. В главе 18 разберём карту угроз, CORS, rate limiting по тарифам и то, почему ORM не всегда спасает от инъекций.
