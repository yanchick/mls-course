---
marp: true
html: true
size: "4:3"
paginate: true
math: katex
footer: "Лекция 9 · Observability и безопасность · ИТМО"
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
## Лекция 9. Observability и безопасность

Ян · ИТМО
Неделя 10 · Модуль М9

---

<!-- _class: outline -->

## План лекции

1. Три кита observability
2. Логи: structlog и request\_id
3. Метрики: Counter, Histogram, Gauge
4. HTTP-метрики: instrumentator
5. Бизнес-метрики: кредиты и задачи
6. Дашборд Grafana
7. Алерты: правила и Alertmanager
8. Rate limiting по тарифам
9. CORS и базовая безопасность
10. Практика 9: мониторинг

---

## Где мы на карте курса

| Неделя | Модуль | Артефакт | Статус |
|:-:|:-:|---|:-:|
| 9 | М8 | Docker + тесты + CI | сдан |
| **10** | **М9 · мониторинг** | **метрики и алерты** | **сегодня** |
| 11 | М10 · деплой | прод с HTTPS | далее |

<div class="alert">Наблюдаемость — это глаза сервиса: без неё деплой (М10) — выстрел в темноте, а защита проекта — «кажется, работает».</div>

---

## Спека модуля М9

<div class="block">
  <div class="title">Spec: М9 — мониторинг</div>
  <div class="body">Метрики (типы, названия, лейблы) · правила алертов с порогами · rate limiting по тарифам · CORS · edge cases (тишина мониторинга, шум алертов) · acceptance criteria</div>
</div>

---

<!-- _class: lead -->

# Часть 1
## Три кита observability

---

## Логи, метрики, трейсы

![Три кита](tikz/three-pillars.svg)

Разные данные решают разные вопросы: что случилось, как работает, где было медленно.

---

## Согласованность китов на примере инцидента

1. **метрика**: p95 latency вырос в 10 раз → что-то не так
2. **логи**: request\_id=A7 → «DB timeout на списании»
3. **трейс** (опц.): span SQL = 2.1 с → медленный запрос
4. **фикс**: индекс из EXPLAIN (М3)
5. **алерт**: тишине — конец

Полный цикл observability на примере одной жалобы.


---

## Киты в нашем стеке

| Кит | Инструмент курса | Где живёт |
|---|:-:|---|
| логи | structlog | stdout контейнера |
| метрики | prometheus\_client | /metrics, скрапится |
| трейсы | OpenTelemetry | (опц.) экспортёр |

stdout-логи собираются `docker logs` (М8) и далее — стек логирования М10.


---

## Какой кит для какого вопроса

| Вопрос | Кит |
|---|:-:|
| «Пользователь 42 жаловался: что с ним случилось?» | логи по user\_id |
| «Насколько сервис здоров прямо сейчас?» | метрики |
| «Где тратится время в цепочке запрос → очередь → БД?» | трейсы |

<div class="alert">Мини-сервис курса: киты 1–2 обязательны, трейсинг — опциональное расширение.

---

## Сколько стоит наблюдаемость

<div class="cols">
<div>

**Затраты**
- конфиг prometheus+grafana — вечер
- метрики в коде — десятки строк
- дашборд — 5 панелей

</div>
<div>

**Выгода**
- на защите: показать живой график
- при инциденте: найти причину за минуты
- в М10: healthchecks и деплой опираются на /health и /metrics

</div>
</div></div>

---

<!-- _class: lead -->

# Часть 2
## Логи

---

## Логи в проде: JSON со структурами

```json
{"ts": "2026-12-01T10:03:22Z", "level": "info",
 "event": "ml.request.completed",
 "user_id": 42, "request_id": "ab-77",
 "duration_ms": 812, "credits": 10}
```

Мы шли к этому с М1: structlog + JSON-формат. Сегодня — последние штрихи.

---

## Настройка structlog: финальный конфиг

```python
structlog.configure(
    processors=[
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.JSONRenderer(),
    ],
)
```

merge\_contextvars — то самое слияние request\_id/user\_id в каждый лог-вызов.


---

## Настройка structlog: финальный конфиг

```python
structlog.configure(
    processors=[
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.JSONRenderer(),
    ],
)
```

merge\_contextvars — то самое слияние request\_id/user\_id в каждый лог-вызов.


---

## Лог ошибки: полный разбор

```json
{"ts": "...", "level": "error",
 "event": "ml.task.failed",
 "request_id": "ab-77", "user_id": 42,
 "attempt": 4, "exc": "TransientError: DB timeout"}
```

- level=error → алерт
- request\_id → полный след по логам
- attempt → видно, что это был 4-й retry


---

## Request ID: нить сквозь сервис

```python
# middleware: id на входе запроса
request.state.request_id = request.headers.get(
    "X-Request-Id", str(uuid4()))
# structlog.contextvars.bind_contextvars(
#     request_id=...)
```

- логи API и воркера одного запроса несут один request\_id
- `X-Request-Id` можно принять от клиента (шлюз) или сгенерировать


---

## Где рождается request\_id

<div class="mermaid">
sequenceDiagram
  participant C as клиент
  participant M as middleware
  participant W as воркер
  C->>M: запрос
  M->>M: X-Request-Id или uuid4
  M->>W: задача с request\_id
  W->>W: bind контекст
  W-->>M: результат
  M-->>C: X-Request-Id в ответе
</div>

Пользователь может прислать свой request\_id из ответа — поиск по логам мгновенный.

---

## Что логируем и чего не логируем

| Логируем | Не логируем |
|:-:|:-:|
| события, статусы, ошибки | пароли, токены, ключи |
| user\_id, request\_id | персональные тексты отзывов целиком |
| латентности, размеры | содержимое webhook payload'ов |

<div class="alert">Логи — это БД, которую читают разные люди. Пишите так, как не постесняетесь показать на защите.</div>

---

## Уровни логов: когда что

---

## Пример: лог ML-задачи от submit до done

```json
{"event":"ml.submit", "user_id":42, "request_id":"ab-77"}
{"event":"ml.task.started", "request_id":"ab-77"}
{"event":"ml.task.progress", "current":500, "total":1000}
{"event":"ml.request.completed", "duration_ms":812}
```

Четыре строки — вся история запроса. По request\_id собираются в один след.


| Level | Ситуация |
|---|:-:|
| info | нормальные события (login, request) |
| warning | нештатно, но обработано (retry, 429) |
| error | сбой (задача упала, БД недоступна) |

Error-level → алерт. Если error'ы в рутине — порог алерта замусорится.

---

## Лог-driven метрика: мост китов

```python
# ошибки не только логируются, но и считаются
logger.error("ml.task.failed", request_id=rid)
ml_requests_total.labels(status="failed").inc()
```

Логи отвечают «что случилось», метрика — «как часто». Событие фиксируется в обоих китах.


---

<!-- _class: lead -->

# Часть 3
## Метрики

---

## Три типа метрик Prometheus

![Типы метрик](tikz/metric-types.svg)

Counter растёт, Gauge прыгает, Histogram копит распределение.

---

## Где счётчик живёт в коде

```python
@app.post("/ml/submit")
async def submit(...):
    ml_requests_total.labels(status="pending").inc()
    try:
        task = process.delay(...)
    except Exception:
        ml_requests_total.labels(status="rejected").inc()
        raise
```

Счётчик рядом с событием, а не «где-то в конце».

---

## Согласованность метрик и БД: тест

```python
async def test_metrics_match_db(client):
    for _ in range(3):
        await client.post("/api/v1/predict", json=REQ)
    metrics = await get_metrics(client)
    db_count = await count_requests(test_db)
    assert ml_total(metrics) == db_count
```

Метрики, которые врут, хуже отсутствия метрик. Сверка с БД — обязательный тест.
 Пропущенные статусы = метрики не сходятся с БД.
 Тип выбирается по смыслу вопроса.

---

## HTTP-метрики: instrumentator

```python
from prometheus_fastapi_instrumentator import Instrumentator

app = FastAPI(...)
Instrumentator().instrument(app).expose(app)
```

Автоматически: `http_requests_total` (по методу/пути/статусу) и

---

## Взаимодействие Prometheus и API

<div class="mermaid">
flowchart LR
  P["Prometheus<br/>scrape каждые 15 с"] -->|"GET /metrics"| A["FastAPI"]
  A -->|"текст протокола"| P
  P -->|"хранит серии"| TS[("TSDB")]
  G["Grafana"] -->|"PromQL"| TS
  style P fill:#1B50A0,color:#fff
</div>

Push не нужен: Prometheus сам приходит за данными. Наш код лишь инкрементит счётчики.

---

## Логи и минимизация данных

- логируем id, а не email/имя
- тексты отзывов — только длина, не содержание
- IP — при необходимости, с ретенцией
- ретенция: старые логи ротируются (М10)

Данные, которых нет, невозможно утечь.


`http_request_duration_seconds` (histogram). RPS и p95 — без кода.

---

## Свои метрики: код М5 в контексте

```python
from prometheus_client import Counter, Histogram

ml_requests_total = Counter(
    "ml_requests_total", "ML requests",
    ["status", "model_version"])

ml_duration = Histogram(
    "ml_request_duration_seconds", "ML latency",
    buckets=[0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10])

ml_requests_total.labels(
    status="done", model_version="v3").inc()
ml_duration.observe(0.812)
```

Названия, лейблы и buckets — из спеки М9, не из головы кода.

---

## Bucket'ы: грани гистограммы = продукт

```python
buckets=[0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10]
```

- грань 0.1 = «укладываемся в латентный бюджет» (М2)
- грань 1 и 5 = границы UX (секунды терпимы / нет)
- слишком мелкие грани = раздутое хранилище без смысла

Buckets — это выбор порогов, а не техническая случайность.


---

## Лейблы: их немного и осмысленно

| Лейбл | Ок? | Почему |
|---|:-:|---|
| status | да | кардинальность 4–5 |
| model\_version | да | единицы |
| user\_id | **нет** | кардинальность взрывается: по метрике на пользователя |

<div class="example"><div class="title">Правило</div>Лейбл = измеримая категория. Идентификатор конкретного пользователя — это запрос к логам/БД, не метрика.</div>

---

<!-- _class: lead -->

# Часть 4
## Бизнес-метрики

---

## Бизнес-метрики: что продаёт мониторинг

| Метрика | Тип | Сигнал |
|---|:-:|---|
| ml\_requests\_total | counter | продукт живёт |
| ml\_credits\_spent\_total | counter | деньги тратятся |
| ml\_tasks\_failed\_ratio | ratio | качество падает |
| queue\_backlog | gauge | воркеров мало |
| submits\_rejected\_total (429) | counter | лимит душит рост |

Технический сервис измеряет RPS; продуктовый — деньги и конверсию.

---

## Воронка продукта в метриках

```text
registered → submitted → succeeded → paid
```

| Шаг | Метрика |
|---|---|
| registered | users\_total (м.б. из БД) |
| submitted | ml\_requests\_total |
| succeeded | ml\_requests\_total{status="done"} |
| paid | ml\_credits\_spent\_total |

Разрывы воронки = пункты роста. Это дашборд, который оценивают на защите.


---

## Дашборд Grafana: что рисуем

![Дашборд](tikz/grafana-dashboard.svg)

Панели: RPS, p95 latency, ошибки, кредиты, очередь.

---

## Панель за панелью: дизайн дашборда

| Панель | Запрос | Отвечает на |
|---|:-:|---|
| RPS | rate(http\_requests\_total) | жив ли трафик |
| p95 latency | histogram\_quantile | укладываемся ли в бюджет |
| Errors | rate по 5xx/failed | что сломалось |
| Кредиты/час | rate(ml\_credits\_spent) | есть ли продукт |
| Backlog | queue\_backlog | успевает ли очередь |

Каждая панель = вопрос из спеки. Панель без вопроса — мусор на экране.

---

## Дашборд на защите: 60-секундный рассказ

1. «Вот трафик: растёт с запуска»
2. «p95 в бюджете, кроме всплеска вторника — вот его причина»
3. «Ошибки после исправления ушли в ноль»
4. «Кредиты: видно, что платят»
5. «Очередь: чистим батчами, backlog не растёт»

Мониторинг превращает защиту из рассказа в показ данных.

 Одна страница — вся правда о сервисе.

---

## PromQL: примеры запросов

---

## PromQL: примеры запросов

```text
rate(http_requests_total{status="200"}[5m])

histogram_quantile(0.95,
  rate(http_request_duration_seconds_bucket[5m]))

sum(rate(ml_credits_spent_total[1h])) by (model_version)
```

Три запроса закрывают 80% вопросов «что происходит».

---

## Читаем график: типичные картины

| Картина | Диагноз |
|---|:-:|
| RPS ровный, latency растёт | БД/очередь под нагрузкой |
| RPS падает, ошибок нет | продукт «тихо» уходит |
| пила в 429 | лимит душит честных |
| кредиты стоят | конверсия в ML нулевая |

Чтение графиков — навык, который тренируется именно на своих данных.

---

## Метрики на защите: 60-секундный рассказ

1. «Вот трафик: растёт с запуска»
2. «p95 в бюджете, кроме всплеска вторника — вот его причина»
3. «Ошибки после исправления ушли в ноль»
4. «Кредиты: видно, что платят»
5. «Очередь: backlog не растёт»

Мониторинг превращает защиту из рассказа в показ данных.



---

## Читаем график: типичные картины

| Картина | Диагноз |
|---|:-:|
| RPS ровный, latency растёт | БД/очередь под нагрузкой |
| RPS падает, ошибок нет | продукт «тихо» уходит |
| пила в 429 | лимит душит честных |
| кредиты стоят | конверсия в ML нулевая |

Чтение графиков — навык, который тренируется именно на своих данных.


```text
rate(http_requests_total{status="200"}[5m])

histogram_quantile(0.95,
  rate(http_request_duration_seconds_bucket[5m]))

sum(rate(ml_credits_spent_total[1h])) by (model_version)
```

Три запроса закрывают 80% вопросов «что происходит».

---

<!-- _class: lead -->

# Часть 5
## Алерты

---

## Алерт: правило + канал

![Алерт-флоу](tikz/alert-flow.svg)

Метрика пересекает порог → Alertmanager → Telegram дежурному. Учебный вариант — webhook в личный чат.

---

## Alertmanager: группировка и тишина

```yaml
route:
  group_by: [alertname, service]
  group_wait: 30s
  repeat_interval: 4h
receivers: [{name: "telegram"}]
```

- group\_wait: собрать всплеск в одно сообщение
- repeat\_interval: не дёргать каждые 30 секунд
- silences: заглушить на время работ


---

## Правила алертов (из спеки)

---

## Алерт-рунбук: текст сообщения

```
[mlsvc] failed_ratio > 20% (10m)
seen: 23 failed / 95 total
runbook: specs/m9-monitoring.md#failed-ratio
график: http://grafana.local/d/mlsvc
```

- что сломано, насколько, что делать и где смотреть
- сообщение без runbook = алерт, который игнорируют


| Правило | Условие | Действие |
|---|---|---|
| ошибки ML | failed\_ratio > 20% за 10 мин | telegram |
| очередь | backlog > 100 за 15 мин | telegram |
| тишина | 0 успешных задач за 30 мин | telegram (критично!) |
| деньги | credits < 0 у любого | telegram немедленно |

<div class="alert">«Тишина» — самый ценный алерт

---

## Пороги: как их выбирать без магии

```text
не «> 5 ошибок» а:
failed_ratio > 0.2 И длительность 10 минут
```

- смотрим исторические данные: норма 2% → порог 20% далёк от шума
- длительность отсекает одиночные всплески
- пороги записаны в спеке = защищаемы
: сервис, который молчит, сломан сильнее сервиса, который шумит ошибками.</div>

---

## Шум: враг алертинга

<div class="cols">
<div>

**Источники шума**
- пороги «наугад»
- алерты на info-события
- один инцидент → 20 сообщений

</div>
<div>

**Правила против шума**
- порог + длительность (не «один промах»)
- группировка Alertmanager
- runbook-ссылка в каждом алерте

</div>
</div>

---

<!-- _class: lead -->

# Часть 6
## Безопасность сервиса

---

## Rate limiting по тарифам: slowapi

![Rate limit](tikz/rate-limit.svg)

free: 60 запросов/час · pro: 1000/час.

---

## Тест лимита: 61-й запрос

```python
async def test_rate_limit_free(client, as_free_user):
    for _ in range(60):
        r = await client.get("/api/v1/history")
        assert r.status_code == 200
    r = await client.get("/api/v1/history")
    assert r.status_code == 429
    assert "Retry-After" in r.headers
```

Параметризуем по ролям: free 61 → 429, pro 61 → 200.
 Лимит зависит от роли — хранится в Redis, считается по user\_id.

---

## Сумма лимитов: два окна

<div class="block">
  <div class="title">Скользящее окно</div>
  <div class="body">60 запросов за любой час, а не «с 10:00 до 11:00». Пользователь не «выстреливает» весь лимит в первую секунду нового окна.</div>
</div>

Для курса достаточно; для перфекционизма — token bucket.


---

## slowapi в коде

```python
from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=lambda r: current_user(r).id,
                  storage_uri=settings.redis_url)

@app.get("/api/v1/history")
@limiter.limit(lambda: user_rate_limit(request))
async def history(...): ...
```

429 с Retry-After — честный контракт для клиентов.

---

## Тест лимита: 61-й запрос

```python
async def test_rate_limit_free(client, as_free_user):
    for _ in range(60):
        r = await client.get("/api/v1/history")
        assert r.status_code == 200
    r = await client.get("/api/v1/history")
    assert r.status_code == 429
    assert "Retry-After" in r.headers
```

Параметризуем по ролям: free 61 → 429, pro 61 → 200.


---

## Rate limit и UI: как видит пользователь

| Лимит исчерпан | Что показывает UI |
|---|---|
| history API | «Слишком часто, подождите N сек» |
| submit | 429 → оранжевый баннер |
| бот | сообщение с Retry-After |

Коды уже единые (М7): 429 + Retry-After — интерфейс, а не «тайна сервера».


---

## CORS: кто может звать наш API

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://app.myservice.ru"],
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization"],
)
```

- `*` — только для локальной разработки
- прод: точный список origins (дашборд, если он на другом домене)

---

## Заголовки безопасности (мини-набор)

| Заголовок | Зачем |
|---|---|
| Strict-Transport-Security | только HTTPS (М10) |
| X-Content-Type-Options: nosniff | не угадывать MIME |
| X-Frame-Options: DENY | не встраивать в iframe |

Caddy добавляет их одной строкой (М10) — записываем в спеку М10 заранее.


---

## Безопасность сводкой: что уже сделано и что проверить

| Угроза | Защита | Где сделано |
|---|:-:|:-:|
| SQL-инъекции | ORM-параметры | М3 |
| брутфорс логина | rate limiting + блокировки | М4, М9 |
| подделка платежей | HMAC вебхуков | М6 |
| перегруз ML | лимиты задач и запросов | М5, М9 |
| утечка секретов | .env + .dockerignore | М1, М8 |

Ревью на защиту: каждую строку таблицы вы должны уметь показать в коде.

---

## Трейсинг (опционально): OpenTelemetry

<div class="mermaid">
flowchart LR
  R["запрос"] --> S1["span: FastAPI"]
  S1 --> S2["span: Celery задача"]
  S2 --> S3["span: SQL"]
  S2 --> S4["span: predict"]
  S1 --> T["собрать трассу<br/>Jaeger/Tempo"]
  S2 --> T
  style T fill:#1B50A0,color:#fff
</div>

Дерево spans показывает, где именно потрачено 800 мс.

---

## Трейсинг: минимальная включаемость

```python
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
FastAPIInstrumentor.instrument_app(app)
```

- одна строка — трейсы HTTP
- экспортёр в консоль/Jaeger
- включается флагом окружения, выключается без правок кода
 Полезно при нескольких сервисах; для монолита — приятное растяжение.

---

## SLO: измеримость вместо «работает»

<div class="block">
  <div class="title">Пример SLO для курса</div>
  <div class="body">99% запросов /api/v1/predict отвечают &lt; 2 с за 30 дней. Бюджет ошибок = 1%. Если бюджет сожжён — релизы фич останавливаются в пользу стабильности.</div>
</div>

Промежуток между «работает» и инженерией: измеримый договор с пользователем.

---

## SLO и дашборд: связи

| Что измеряем | Из чего SLO |
|---|:-:|
| доступность | 99% запросов не 5xx |
| латентность | 99% &lt; 2 с |
| корректность ML | доля failed &lt; 5% |

SLO — третья строка в дашборде: зелёный/жёлтый/красный прямо по договору.



---

<!-- _class: quiz -->

**Проверка понимания**

1. Почему user\_id нельзя делать лейблом метрики?
2. Что означает «алерт на тишину» и почему он критичен?
3. Что защищает ORM от SQL-инъекций, чего не даёт ручная конкатенация строк?

---

<!-- _class: lead -->

# Часть 7
## Агент + ревью

---

## Промпт агенту на М9

```text
Реализуй по specs/m9-monitoring.md:
- instrumentator + метрики: ml_requests_total(status, version),
  ml_credits_spent_total, ml_task_duration (buckets),
  queue_backlog (Gauge)
- middleware request_id + bind_contextvars
- slowapi лимиты: free 60/ч, pro 1000/ч (из тарифа)
- CORS по списку origins из конфига
- правила алертов: yaml + Alertmanager → Telegram webhook
Тесты: лимит 429, метрика инкрементится, request_id в логах.
```

---

## Чек-лист ревью мониторинга

1. Названия метрик по спеке (без «придумал за секунду»)
2. Кардинальность лейблов разумна
3. request\_id проходит через API и воркер
4. Лимиты берутся из тарифа, не «60» в коде
5. Алерты: порог + длительность, runbook-текст
6. Нет секретов в метриках/логах
7. Тест «61-й запрос → 429» существует и зелёный

---

<!-- _class: lead -->

# Часть 8
## Практика 9

---

## Практика 9: что делаем

<div class="block">
  <div class="title">Задание недели</div>
  <div class="body">
  1) instrumentator в app/main.py ·
  2) кастомные метрики (requests, credits, duration) ·
  3) Grafana-дашборд из 5 панелей ·
  4) slowapi: лимиты по тарифам ·

---

## Redis как хранилище лимитов

```python
limiter = Limiter(
    key_func=lambda r: user_id(r),
    storage_uri=settings.redis_url,
)
```

- счётчики в Redis: переживают рестарт API
- общий лимит для дашборда и бота (М7)
- TTL окна: 1 час — скользящее окно проще фиксированного

  5) правило алерта «кредиты < 0» → Telegram ·

---

## Стенд мониторинга в compose

```yaml
services:
  prometheus: {image: prom/prometheus, volumes: [./prom.yml]}
  grafana: {image: grafana/grafana, ports: ["3000:3000"]}
```

- prom.yml: scrape\_configs → api:8000/metrics
- Grafana: дашборд в json-файле → версионируется с проектом

---

## Дашборд как код: json в репозитории

```text
grafana/
  dashboard.json        # панели, запросы
  datasource.yml        # куда смотреть
```

- дашборд версионируется: изменения в PR
- перенос на прод (М10) = копирование файлов
- «пошамакал в UI и потерял» — не наш случай

- всё локально, без облака — как в курсе

  6) тест: 61-й запрос free → 429.

---

## Что показывать на демо практики 9

1. `curl localhost:8000/metrics` — сырые метрики
2. Grafana: дёргаем predict → панели оживают
3. 61 запрос free → 429, панель показывает всплеск
4. Telegram: приходит алерт
5. дашборд-скриншот в PR — критерий приёмки

Мониторинг — модуль, который «показывается», а не читается в коде.

---

## Синхронизация метрик и БД: тест

```python
async def test_metrics_match_db(client):
    # 3 запроса через API
    for _ in range(3):
        await client.post("/api/v1/predict", json=REQ)
    metrics = await get_metrics(client)
    db_count = await count_requests(test_db)
    assert ml_total(metrics) == db_count
```

Метрики, которые врут, хуже отсутствия метрик. Сверка с БД — обязательный тест.


  </div>
</div>

---

## Критерии приёмки практики 9

| # | Критерий | Проверка |
|:-:|---|---|
| 1 | /metrics отдаёт http\_\* и ml\_\* | curl |
| 2 | Grafana: RPS, p95, ошибки, кредиты, очередь | скриншот |
| 3 | 61-й запрос free → 429, pro — нет | тест |
| 4 | request\_id в логах API и воркера | grep |
| 5 | алерт «кредиты < 0» приходит в Telegram | демонстрация |
| 6 | названия метрик по спеке | ревью |

---

## Типичные ошибки недели

1. Лейбл user\_id на Counter → Prometheus захлёбывается
2. Алерт на каждое событие → отключают канал на второй день
3. Лимиты «жёстко в коде» → смена тарифа = релиз
4. /metrics без защиты → выливает внутренности наружу (зафильтровать)
5. Дашборд из дефолтных панелей → «RPS 0» не отвечает ни на один бизнес-вопрос

---

## Итоги лекции

<div class="block">
  <div class="title">Что вы теперь умеете</div>
  <div class="body">
  - различать киты observability и осознанно выбирать инструмент
  - писать структурные логи с корреляцией через request\_id
  - выпускать метрики правильных типов и с правильными лейблами
  - рисовать дашборд, который отвечает на продуктовые вопросы
  - настраивать алерты с порогом, длительностью и каналом
  </div>
</div>

---

## Анонс лекции 10

<div class="block">
  <div class="title">М10: Продакшен-деплой</div>
  <div class="body">VPS и firewall · reverse proxy (Caddy) и HTTPS · prod-compose · масштабирование воркеров · бэкапы pg\_dump → Object Storage · финальный сценарий «одной командой».</div>
</div>

**К следующей паре:** дашборд с бизнес-метриками и живой алерт в Telegram.

---

<!-- _class: quiz -->

## Финальный квиз

<div class="quiz">1. Придумайте метрику вашего сервиса, у которой лейблом хочется сделать user\_id. Как сохранить пользу и не взорвать кардинальность?<br><br>2. «Сервис отвечает, но молчит» — какие три метрики различат живой простой и мёртвый сервис?<br><br>3. Агент вынес 429-лимиты в константы модуля. Что спросить на ревью и как надо было?</div>

---

<!-- _class: lead -->

# Спасибо
## Вопросы?

*«То, что не измеряется, не работает. То, что не алертится, не чинится.»*

**К следующей паре:** метрики и алерты в бою.

<script src="https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.min.js"></script>
<script>mermaid.initialize({startOnLoad: true, theme: "default"});</script>
