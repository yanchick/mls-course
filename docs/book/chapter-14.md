---
title: Глава 14. Интерфейсы Streamlit-дашборд и внешний REST API
---


# Глава 14. Интерфейсы: Streamlit-дашборд и внешний REST API

> *«У продукта может не быть красивого фронтенда, но не может не быть входа. Пользователь не будет отправлять `curl`-запросы, чтобы узнать тональность своих отзывов».*
>
> К этому моменту SentimentApp умеет всё, кроме одного: им нельзя пользоваться. Есть API, очередь, биллинг — и нет ни одной кнопки. В этой главе мы построим дашборд на Streamlit: логин, загрузку CSV, прогресс, историю и покупку кредитов, — а затем оформим внешний REST API `/api/v1/` с ключами и пагинацией. Главная идея главы: интерфейсов может быть много, а бизнес-логика — одна, в API.

**В этой главе:**

- поймёшь, почему интерфейс — это не «фронтенд», а один из клиентов одного бэкенда;
- разберёшь модель исполнения Streamlit: скрипт перезапускается на каждое взаимодействие;
- научишься хранить состояние в `st.session_state` и не терять его между перезапусками;
- сделаешь логин в дашборде через `/auth/login` и обработку протухшего токена;
- соберёшь четыре страницы: Dashboard, New Request, History, Billing;
- (опционально) подключишь Telegram-бота на aiogram с привязкой аккаунта;
- спроектируешь внешний API: версионирование, пагинация, фильтры, API-ключи;
- закрепишь единые контракты и напишешь первый E2E-тест.

## 14.1. Интерфейс ≠ фронтенд

Слово «фронтенд» тянет за собой картинку: React, сборка, дизайн-система. Но интерфейс — это любая поверхность, через которую человек или программа общается с сервисом. У SentimentApp их сразу три: веб-дашборд на Streamlit (для людей), Telegram-бот (для быстрых проверок) и внешний REST API (для интеграций и скриптов). Все три — **клиенты одного бэкенда**, и ни один из них не содержит бизнес-логики: ни списания кредитов, ни проверки лимитов, ни вызова модели.

```mermaid
flowchart TB
    subgraph Clients["Клиенты"]
        D["Streamlit dashboard<br/>Python"]
        T["Telegram bot<br/>aiogram"]
        E["External API client<br/>curl / SDK"]
    end
    subgraph Backend["Один бэкенд SentimentApp"]
        API["FastAPI<br/>/auth /ml /billing /api/v1"]
        W["Celery workers"]
    end
    subgraph Data["Данные"]
        DB[("PostgreSQL")]
        R[("Redis")]
    end
    D -->|"HTTPS + JWT"| API
    T -->|"HTTPS + JWT"| API
    E -->|"HTTPS + API key"| API
    API --> DB
    API --> R
    R --> W
    W --> DB
```

**Рис. 14.1.** Много-канальная архитектура. На рисунке видно, что все три клиента приходят в один и тот же API и получают одинаковые ответы. Разница только в способе аутентификации: человек — JWT, интеграция — API-ключ. Именно поэтому правило «не дублировать бизнес-логику в интерфейсах» — не эстетика, а условие корректности: три реализации списания кредитов разойдутся через месяц.

Что это значит на практике? Дашборд не считает цену задачи — он спрашивает `/billing/packages` и показывает ответ. Дашборд не решает, можно ли отправить задачу, — он получает `402` или `429` и показывает сообщение. Дашборд не хранит баланс как истину — он его отображает и обновляет после действий. Чем тоньше клиент, тем меньше в нём багов и тем дешевле добавить четвёртый канал (мобильное приложение, виджет на сайте).

> [!warning] Типичные ошибки
> **1. Дублировать бизнес-логику в каждом интерфейсе.** Симптом: в дашборде «одна цена», в боте «другая», в API «третья». Причина: каждый клиент считает скидку сам. Лекарство: цена и правила — только на сервере (`quote_package` из главы 13), клиент отображает.
> **2. Хранить токены и баланс в клиенте как истину.** Симптом: после оплаты дашборд показывает старый баланс, потому что «закэшировал». Лекарство: баланс — всегда ответ сервера; кэш допустим только как подсказка с явным обновлением.

## 14.2. Streamlit с нуля

Streamlit — Python-библиотека, которая превращает скрипт в веб-приложение без HTML и JavaScript. Ты пишешь сверху вниз: `st.title`, `st.button`, `st.dataframe` — и получаешь страницу. Главная особенность, которую надо понять до первой строки: **скрипт исполняется целиком на каждое взаимодействие**. Нажал кнопку — Streamlit перезапустил файл с начала, отрисовал новый результат и отправил браузеру diff. Это не «страница с обработчиками», а «функция от состояния».

```mermaid
sequenceDiagram
    autonumber
    participant B as "Браузер"
    participant S as "Streamlit server"
    participant SC as "app.py"
    participant API as "FastAPI"

    B->>S: открыть страницу
    S->>SC: выполнить скрипт с начала
    SC->>API: GET /billing/balance
    API-->>SC: balance
    SC-->>S: виджеты + данные
    S-->>B: HTML
    B->>S: нажата кнопка «Отправить»
    S->>SC: выполнить скрипт С НАЧАЛА
    Note over SC: локальные переменные потеряны,<br/>session_state сохранён
    SC->>API: POST /ml/submit
    API-->>SC: task_id
    SC-->>B: новый прогресс-бар
```

**Рис. 14.2.** Модель исполнения Streamlit. На рисунке 14.2 видно, что «нажатие кнопки» — это не вызов обработчика, а повторный запуск всего файла. Отсюда два следствия: любая переменная, объявленная без `st.session_state`, обнулится; любой сетевой запрос, стоящий на верхнем уровне, выполнится заново при каждом взаимодействии.

Именно поэтому состояние живёт в `st.session_state` — словаре, который Streamlit сохраняет между перезапусками скрипта в рамках сессии браузера.

```python
# dashboard/counter_demo.py
import streamlit as st

st.title("Счётчик за 15 строк")

if "count" not in st.session_state:
    st.session_state.count = 0

col1, col2 = st.columns(2)
if col1.button("+1"):
    st.session_state.count += 1
if col2.button("−1"):
    st.session_state.count -= 1

st.metric("Значение", st.session_state.count)
```

**Листинг 14.1.** Счётчик. Без `session_state` каждая кнопка создавала бы новый счётчик с нулём: скрипт запускается заново, `count = 0` выполняется снова. С `session_state.count` значение переживает перезапуск. Запуск: `streamlit run dashboard/counter_demo.py`.

Теперь о формах и файлах, потому что именно они нужны SentimentApp. `st.form` группирует поля и отправляет их одним событием (без перезапуска на каждый символ), `st.file_uploader` отдаёт загруженный файл как объект с `.read()`, `st.progress` рисует полосу, `st.dataframe` — таблицу. Всё это — обычные Python-вызовы, без единой строки вёрстки.

Есть и обратная сторона модели «скрипт целиком»: цена перезапуска. Каждый клик заново выполняет весь файл, включая сетевые запросы, которые стоят на верхнем уровне. Если на странице Dashboard запрос баланса стоит вне формы и вне условия, он выполнится и при нажатии кнопки «Купить» на другой странице — потому что это тот же скрипт. Отсюда практическое правило: дорогие вызовы — только внутри `if st.button(...)` или под `st.form_submit_button`, а повторяющиеся чтения — через `st.cache_data(ttl=...)`. Кэш Streamlit живёт в процессе и сбрасывается по TTL, поэтому для баланса он опасен (пользователь увидит старое число), а для справочника пакетов — идеален: цены меняются раз в неделю, а не раз в секунду.

`st.cache_data` требует, чтобы аргументы функции были хешируемыми. Наш `ApiClient` — объект с сокетом внутри, его хешировать нельзя; поэтому кэшируют функции-обёртки без клиента в аргументах, а клиент берут из `session_state` внутри. Это ещё один аргумент за тонкий клиент: чем меньше состояния в объекте, тем проще его кэшировать и тестировать.

Про навигацию: у Streamlit нет встроенного роутера, и `st.sidebar.radio` — самый простой способ переключать «страницы». Альтернатива — `st.navigation` и `st.Page` (появились в свежих версиях) — даёт URL на страницу и красивее выглядит в адресной строке, но добавляет концепций. Для MVP хватает радио: четыре страницы, один файл `app.py`, каждая страница — функция `render(client)`. Когда страниц станет двадцать, переедешь на `st.navigation`, не меняя логику внутри страниц, — ещё один выигрыш от того, что страница не знает, как её вызвали.

> [!tip] Попробуй сам
> Собери счётчик из листинга 14.1, добавь поле ввода (`st.text_input`) и кнопку «Сохранить», которая кладёт введённое в `st.session_state.saved`. Перезагрузи страницу браузера и убедись, что состояние сбросилось: `session_state` живёт в рамках сессии, а не в базе. Это поможет понять, почему после логина токен надо восстанавливать, а не рассчитывать на «память» дашборда.

## 14.3. Аутентификация в дашборде

Дашборд — обычный клиент, поэтому логин — это `POST /auth/login` с формой OAuth2 (глава 11) и сохранение пары токенов в `session_state`. Никаких куки и сессий на стороне Streamlit: состояние живёт в памяти процесса, и это приемлемый уровень изоляции для MVP.

```python
# dashboard/api_client.py
from typing import Any

import httpx


class ApiError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


class ApiClient:
    def __init__(self, base_url: str) -> None:
        self._client = httpx.Client(base_url=base_url, timeout=30.0)
        self.access_token: str | None = None
        self.refresh_token: str | None = None

    def login(self, email: str, password: str) -> None:
        response = self._client.post(
            "/auth/login",
            data={"username": email, "password": password},
        )
        if response.status_code != 200:
            raise ApiError(response.status_code, "Неверный email или пароль")
        tokens = response.json()
        self.access_token = tokens["access_token"]
        self.refresh_token = tokens["refresh_token"]

    def _headers(self) -> dict[str, str]:
        if self.access_token is None:
            raise ApiError(401, "Не авторизован")
        return {"Authorization": f"Bearer {self.access_token}"}

    def _request(self, method: str, url: str, **kwargs: Any) -> Any:
        response = self._client.request(method, url, headers=self._headers(), **kwargs)
        if response.status_code == 401 and self.refresh_token:
            self._refresh()
            response = self._client.request(method, url, headers=self._headers(), **kwargs)
        if response.status_code >= 400:
            raise ApiError(response.status_code, response.json().get("detail", "Ошибка"))
        return response.json()

    def _refresh(self) -> None:
        response = self._client.post(
            "/auth/refresh", json={"refresh_token": self.refresh_token}
        )
        if response.status_code != 200:
            self.access_token = None
            raise ApiError(401, "Сессия истекла, войди заново")
        self.access_token = response.json()["access_token"]

    def balance(self) -> dict:
        return self._request("GET", "/billing/balance")

    def packages(self) -> list[dict]:
        return self._request("GET", "/billing/packages")

    def purchase(self, package_id: int) -> dict:
        return self._request("POST", "/billing/purchase", json={"package_id": package_id})

    def submit(self, reviews: list[str]) -> dict:
        return self._request("POST", "/ml/submit", json={"reviews": reviews})

    def status(self, task_id: str) -> dict:
        return self._request("GET", f"/ml/status/{task_id}")

    def history(self, limit: int = 20, offset: int = 0) -> list[dict]:
        return self._request("GET", "/requests", params={"limit": limit, "offset": offset})
```

**Листинг 14.2.** `dashboard/api_client.py`. Три вещи, которые здесь важнее остального. **Единая точка ошибок**: `_request` превращает любой `4xx/5xx` в `ApiError`, и страницы не разбирают статусы вручную. **Прозрачный refresh**: на `401` клиент один раз обновляет токен и повторяет запрос — пользователь не видит «сессия истекла» каждые 15 минут. **Тонкость**: если refresh тоже вернул `401`, токен обнуляется, и следующий экран покажет форму логина, а не бесконечный цикл.

Хранить `ApiClient` в `session_state` — единственный способ не логиниться заново на каждое взаимодействие:

```python
# dashboard/app.py — инициализация
import streamlit as st

from dashboard.api_client import ApiClient, ApiError

API_URL = st.secrets.get("api_url", "http://localhost:8000")

if "client" not in st.session_state:
    st.session_state.client = ApiClient(API_URL)
client: ApiClient = st.session_state.client
```

**Листинг 14.3.** Клиент в состоянии сессии. `ApiClient` создаётся один раз и переживает перезапуски скрипта; его `access_token` живёт в памяти процесса Streamlit. При перезагрузке страницы браузера сессия новая, и логин потребуется снова — для MVP это нормально и даже безопаснее, чем токен в localStorage.

## 14.4. Страницы SentimentApp

Четыре страницы — минимальный продуктовый набор. Навигацию делаем через `st.sidebar.radio`; каждая страница — функция, которую вызывает `app.py`. Такой структуры достаточно, чтобы не превратить дашборд в один файл на тысячу строк.

### Dashboard

Приветствие, баланс, краткая статистика. Баланс берём с сервера при каждом открытии страницы — никакого кэша.

```python
# dashboard/pages/dashboard.py
import streamlit as st


def render(client) -> None:
    st.title("SentimentApp")
    try:
        balance = client.balance()
    except Exception as exc:
        st.error(f"Не удалось загрузить баланс: {exc}")
        return

    col1, col2, col3 = st.columns(3)
    col1.metric("Доступно кредитов", f"{balance['available']:.0f}")
    col2.metric("В резерве", f"{balance['reserved']:.0f}")
    col3.metric("Всего на балансе", f"{balance['balance']:.0f}")

    st.caption("1 кредит = 1 строка отзыва. Отправь CSV на странице «Новый запрос».")
```

**Листинг 14.4.** Страница Dashboard. `available` приходит с сервера (глава 13) и уже учитывает резерв — дашборд ничего не вычитает сам. Это тот самый принцип «клиент тонкий»: если завтра появится бонусный баланс, страница покажет новое поле, а не сломается.

### New Request

Главный сценарий: загрузка CSV, отправка, опрос статуса с прогресс-баром. Файл читаем через `pandas`, колонку с отзывами выбирает пользователь — это дешевле, чем требовать фиксированное имя колонки.

```python
# dashboard/pages/new_request.py
import time

import pandas as pd
import streamlit as st


def render(client) -> None:
    st.header("Новый запрос")
    uploaded = st.file_uploader("CSV с отзывами", type=["csv"])

    if uploaded is None:
        st.info("Загрузи CSV: одна колонка с текстом отзыва, до 20 000 строк.")
        return

    df = pd.read_csv(uploaded)
    column = st.selectbox("Колонка с отзывами", df.columns)
    reviews = df[column].dropna().astype(str).tolist()
    st.write(f"Строк к обработке: **{len(reviews)}**")

    if not st.button("Отправить", type="primary"):
        return

    try:
        submitted = client.submit(reviews)
    except Exception as exc:
        st.error(f"Не удалось отправить: {exc}")
        return

    task_id = submitted["task_id"]
    st.session_state.last_task_id = task_id
    progress = st.progress(0, text="Задача в очереди…")

    for _ in range(600):                      # до 10 минут
        status = client.status(task_id)
        percent = status.get("percent") or 0
        progress.progress(percent, text=f"{status['status']} — {percent}%")
        if status["status"] in ("done", "failed"):
            break
        time.sleep(1)

    if status["status"] == "done":
        st.success(f"Готово: {len(status['result']['predictions'])} строк")
        st.dataframe(pd.DataFrame(status["result"]["predictions"]))
    else:
        st.error(f"Задача завершилась со статусом {status['status']}")
```

**Листинг 14.5.** Страница New Request. Polling раз в секунду с ограничением на 600 итераций: бесконечный цикл в Streamlit означает «страница не отвечает», поэтому верхняя граница обязательна. Прогресс берётся из `percent`, который задача пишет в `update_state` (глава 12), — дашборд не считает проценты сам. `st.session_state.last_task_id` переживёт перезапуск скрипта и пригодится странице History.

### History

История — таблица с фильтрами и скачиванием результата. У нас уже есть `GET /requests` из главы 8; расширим его фильтрами по статусу и датам в разделе 14.6 и переиспользуем в `/api/v1/history`.

```python
# dashboard/pages/history.py
import pandas as pd
import streamlit as st


def render(client) -> None:
    st.header("История запросов")
    status_filter = st.selectbox("Статус", ["все", "done", "processing", "failed"])
    params = {} if status_filter == "все" else {"status": status_filter}

    requests = client._request("GET", "/requests", params=params)
    if not requests:
        st.info("Запросов пока нет.")
        return

    frame = pd.DataFrame(requests)
    st.dataframe(frame, use_container_width=True)

    done = [r for r in requests if r["status"] == "done"]
    if done:
        selected = st.selectbox(
            "Скачать результат", [r["request_uid"] for r in done]
        )
        detail = client._request("GET", f"/requests/{selected}")
        st.download_button(
            "Скачать CSV",
            data=pd.DataFrame(detail["result"]["predictions"]).to_csv(index=False),
            file_name=f"{selected}.csv",
            mime="text/csv",
        )
```

**Листинг 14.6.** Страница History. `_request` вызывается напрямую только для методов, которых нет в `ApiClient`; по мере роста страниц их стоит добавить в клиент, чтобы не размазывать HTTP по интерфейсу. Скачивание — `st.download_button` с CSV, собранным из результата: пользователь уносит данные с собой, и это важная продуктовая деталь — «результат не заперт в дашборде».

### Billing

Пакеты и кнопка «Купить». После редиректа на ЮKassa пользователь вернётся на `return_url`; дашборд не должен показывать «оплачено» сам — он опрашивает баланс, пока тот не изменится (или показывает «платёж обрабатывается»).

```python
# dashboard/pages/billing.py
import streamlit as st


def render(client) -> None:
    st.header("Пополнить баланс")
    balance = client.balance()
    st.metric("Доступно кредитов", f"{balance['available']:.0f}")

    for package in client.packages():
        col1, col2, col3 = st.columns([2, 1, 1])
        col1.write(f"**{package['credits']} кредитов**")
        col2.write(f"{package['price']} ₽")
        if col3.button("Купить", key=f"buy-{package['id']}"):
            result = client.purchase(package["id"])
            st.session_state.payment_url = result["payment_url"]
            st.info("Перенаправляем на оплату…")
            st.link_button("Открыть страницу оплаты", result["payment_url"])

    if st.button("Я оплатил, обновить баланс"):
        st.rerun()
```

**Листинг 14.7.** Страница Billing. `st.link_button` вместо автоматического редиректа — сознательный компромисс: Streamlit не умеет надёжно редиректить из скрипта, а кнопка даёт пользователю контроль. «Я оплатил» — это `st.rerun()`, который заново выполнит скрипт и запросит баланс; если вебхук ещё не пришёл, баланс не изменится, и это честно.

Отдельно стоит продумать, что видит пользователь в неудачных сценариях, потому что именно там интерфейс либо спасает, либо хоронит продукт. Ошибки `ApiError` уже содержат `status_code` и `detail`; страница должна переводить их в человеческие сообщения: `402` — «Закончились кредиты, пополни баланс» с кнопкой на Billing, `429` — «Уже три задачи в работе, дождись завершения», `422` — «В CSV нет колонки с текстом» (и подсветить, какая колонка выбрана), `401` после неудачного refresh — форма логина. Общее правило: код статуса решает, **что делать**, а не только **что сказать**; сообщение без действия («Ошибка 429») — это техдолг в интерфейсе.

Ограничение CSV на 20 000 строк (глава 12) стоит показать **до** отправки: `st.warning`, если строк больше, и кнопка «Отправить первые 20 000» — честнее, чем `422` после загрузки. Так же с размером файла: Streamlit по умолчанию ограничивает загрузку 200 МБ, и для CSV с отзывами это много; настройка `server.maxUploadSize` в конфиге дашборда (глава 19) должна быть согласована с лимитом API. Все эти мелочи — не «полировка», а часть контракта: интерфейс, который обещает больше, чем умеет бэкенд, создаёт тикеты быстрее, чем приносит пользу.

```mermaid
sequenceDiagram
    autonumber
    participant U as "Пользователь"
    participant D as "Streamlit"
    participant API as "FastAPI"
    participant YK as "ЮKassa"

    U->>D: выбирает CSV и жмёт «Отправить»
    D->>API: POST /ml/submit
    API-->>D: 202 {task_id}
    loop "каждую секунду"
        D->>API: GET /ml/status/{task_id}
        API-->>D: processing, percent
        D-->>U: progress bar
    end
    API-->>D: done + predictions
    D-->>U: таблица + кнопка «Скачать CSV»
    U->>D: «Купить 1000 кредитов»
    D->>API: POST /billing/purchase
    API-->>D: payment_url
    D-->>U: кнопка «Открыть оплату»
    U->>YK: оплата
    YK->>API: webhook payment.succeeded
    U->>D: «Я оплатил»
    D->>API: GET /billing/balance
    API-->>D: balance вырос
```

**Рис. 14.3.** Сквозной сценарий в интерфейсе. На рисунке видно, что дашборд ни разу не вызывает модель и не начисляет кредиты: он только отправляет запросы и показывает ответы. Все переходы состояний происходят на сервере, а Streamlit — тонкая проекция этих состояний в браузер.

## 14.5. Telegram-бот (опционально)

Бот нужен не «для галочки», а для сценария «проверить пару отзывов с телефона» и для push-уведомления «задача готова». Технически это ещё один клиент того же API, но с двумя особенностями: у Telegram нет формы логина, и инициатива исходит от пользователя в чате. Значит, нужна **привязка** аккаунта: пользователь получает в дашборде одноразовый код и отправляет его боту.

```python
# bot/main.py
import asyncio

import httpx
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import Message

from bot.config import settings

dp = Dispatcher()
http = httpx.AsyncClient(base_url=settings.api_url, timeout=30.0)
sessions: dict[int, str] = {}          # telegram_id -> JWT (в проде — Redis)


@dp.message(CommandStart())
async def start(message: Message) -> None:
    await message.answer(
        "Привет! Я SentimentApp.\n"
        "Получи код привязки в дашборде и отправь: /link КОД"
    )


@dp.message(F.text.startswith("/link "))
async def link(message: Message) -> None:
    code = message.text.split(maxsplit=1)[1].strip()
    response = await http.post("/telegram/link", json={"code": code,
                                                       "telegram_id": message.from_user.id})
    if response.status_code != 200:
        await message.answer("Код не подошёл или истёк.")
        return
    token = response.json()["access_token"]
    sessions[message.from_user.id] = token
    await message.answer("Готово! Теперь доступны /balance, /predict, /history.")


@dp.message(F.text == "/balance")
async def balance(message: Message) -> None:
    token = sessions.get(message.from_user.id)
    if token is None:
        await message.answer("Сначала привяжи аккаунт: /link КОД")
        return
    response = await http.get(
        "/billing/balance", headers={"Authorization": f"Bearer {token}"}
    )
    data = response.json()
    await message.answer(f"Доступно: {data['available']:.0f} кредитов")


@dp.message(F.text.startswith("/predict "))
async def predict(message: Message) -> None:
    token = sessions.get(message.from_user.id)
    if token is None:
        await message.answer("Сначала привяжи аккаунт: /link КОД")
        return
    text = message.text.split(maxsplit=1)[1]
    response = await http.post(
        "/api/v1/predict",
        json={"reviews": [text]},
        headers={"Authorization": f"Bearer {token}"},
    )
    if response.status_code != 200:
        await message.answer(f"Ошибка: {response.status_code}")
        return
    prediction = response.json()["predictions"][0]
    await message.answer(
        f"{prediction['label']} "
        f"(уверенность {max(prediction['probabilities'].values()):.0%})"
    )


async def main() -> None:
    bot = Bot(token=settings.bot_token)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
```

**Листинг 14.8.** `bot/main.py` на aiogram 3.x. `CommandStart` и `F.text` — фильтры, а не декораторы «на всё»; `sessions` — словарь в памяти, который в продакшене заменяется на Redis (бот может перезапуститься, и токены не должны пропадать). `/predict` ходит в **внешний** API `/api/v1/predict`, а не в `/ml/predict`: это тот же контракт, что у сторонних интеграций, и бот заодно служит его живым тестом.

Long polling против webhook — выбор, который стоит понимать. Polling (`start_polling`) сам опрашивает Telegram и не требует публичного HTTPS: идеален для разработки и небольших ботов. Webhook требует, чтобы Telegram мог достучаться до твоего сервера, зато не тратит запросы и быстрее доставляет события. В продакшене (глава 19) бот переезжает на webhook, и его endpoint живёт рядом с API за тем же Caddy.

Push-уведомление «задача готова» делается из воркера: в задаче после `done` вызывается `send_telegram(chat_id, text)`, где `chat_id` хранится у пользователя (поле `telegram_chat_id`, добавленное миграцией). Важно: отправка сообщения — **не** часть транзакции биллинга; если Telegram недоступен, результат всё равно сохранён, а уведомление можно повторить отдельной задачей.

```mermaid
sequenceDiagram
    autonumber
    participant U as "Пользователь"
    participant B as "Telegram bot"
    participant API as "FastAPI"
    participant W as "Celery worker"

    U->>API: в дашборде «Привязать Telegram»
    API-->>U: одноразовый код (10 мин)
    U->>B: /link КОД
    B->>API: POST /telegram/link {code, telegram_id}
    API->>API: code → user, сохранить chat_id
    API-->>B: JWT пользователя
    B-->>U: «Готово»
    U->>B: /predict Отличный товар!
    B->>API: POST /api/v1/predict
    API-->>B: label=positive
    B-->>U: positive (92%)
    Note over W: задача done → send_telegram(chat_id)
    W->>B: Telegram API sendMessage
    B-->>U: «Задача готова!»
```

**Рис. 14.4.** Привязка Telegram и уведомление. На рисунке видно, что бот не хранит пароль и не создаёт вторую учётную запись: одноразовый код связывает `telegram_id` с существующим пользователем, а дальше бот работает с обычным JWT. Push-уведомление идёт в обход API — воркер обращается к Telegram напрямую, потому что это доставка события, а не бизнес-операция.

## 14.6. Внешний REST API

Внешний API — это продукт для интеграторов: колл-центр хочет отправлять отзывы из своей CRM, агентство — встроить анализ в свой отчёт. Отличается он от внутреннего тремя вещами: **версией в пути**, **ключами вместо JWT** и **жёсткими контрактами пагинации и ошибок**.

Версия `/api/v1/` в пути — самое простое решение из существующих. Она позволяет выпустить `/api/v2/` с ломающими изменениями, не выключая старых клиентов; альтернативы (заголовок `Accept-Version`, версия в домене) гибче, но требуют дисциплины от интегратора. Правило: ломающее изменение — новая версия; добавление поля — та же версия.

Минимальный контракт внешнего API — пять эндпоинтов и единый формат ошибок.

| Метод и путь | Назначение | Лимит |
|---|---|---|
| `POST /api/v1/predict` | синхронный инференс | до 50 строк за запрос |
| `POST /api/v1/predict/async` | задача в очередь | 3 активные на пользователя |
| `GET /api/v1/history` | история с фильтрами | `limit` ≤ 100 |
| `GET /api/v1/billing/balance` | баланс и резерв | — |
| `POST /api/v1/api-keys` | выпуск ключа | один показ `raw` |

**Таблица 14.1.** Эндпоинты `/api/v1/`. Ограничения — часть контракта, а не «настройки на сервере»: интегратор должен узнать о них из документации и из `422`/`429`, а не из таймаута. Для каждого лимита в тексте ошибки указывается, что делать: «use /predict/async for >50 rows», «retry after 60s».

Формат ошибок — единый для всех версий и клиентов: `{"detail": "..."}` от FastAPI мы расширяем до `{"error": {"code": "insufficient_credits", "message": "...", "request_id": "..."}}` обработчиком из главы 5. Зачем `code`, если есть HTTP-статус? Потому что один статус покрывает разные ситуации: `409` может быть «дубликат email», «сумма не сошлась» и «промокод уже использован», а клиенту нужно ветвление по машинному коду, а не по тексту сообщения. `request_id` — тот самый correlation ID из главы 5, по нему поддержка находит запрос в логах; без него разбор инцидента начинается с «а когда это было?».

Отдельно про `429` и заголовок `Retry-After`: клиент, который получил лимит, должен знать, когда повторить. Для rate limiting по тарифам (глава 18) мы вернём это значение вместе с ответом, а SDK-обёртки смогут автоматически ждать. Это дешевле, чем «клиент долбит каждую секунду и злится».

```python
# app/models/api_key.py
import hashlib
import secrets
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class ApiKey(Base):
    __tablename__ = "api_keys"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    name: Mapped[str] = mapped_column(String(64))
    prefix: Mapped[str] = mapped_column(String(16), index=True)
    hashed_key: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


def generate_api_key() -> tuple[str, str, str]:
    """Возвращает (raw, prefix, hash). Raw показывается пользователю один раз."""
    raw = f"sk_live_{secrets.token_urlsafe(32)}"
    prefix = raw[:12]
    hashed = hashlib.sha256(raw.encode()).hexdigest()
    return raw, prefix, hashed
```

**Листинг 14.9.** Модель API-ключа. Ключ хранится **хешем**, как пароль (глава 11): утечка базы не даёт рабочих ключей. `prefix` нужен, чтобы в интерфейсе показать «ключ `sk_live_ab12…`» и дать пользователю понять, какой ключ он отзывает. `raw` показывается один раз при создании — восстановить его нельзя, только выпустить новый.

```python
# app/api/deps.py — аутентификация по ключу
import hashlib
from datetime import datetime, timezone

from fastapi import Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models import ApiKey, User


async def get_api_key_user(
    authorization: str | None = Header(default=None),
    db: AsyncSession = Depends(get_db),
) -> User:
    if not authorization or not authorization.startswith("Bearer sk_"):
        raise HTTPException(status_code=401, detail="api key required")
    raw = authorization.removeprefix("Bearer ").strip()
    hashed = hashlib.sha256(raw.encode()).hexdigest()
    key = await db.scalar(
        select(ApiKey).where(ApiKey.hashed_key == hashed,
                             ApiKey.revoked_at.is_(None))
    )
    if key is None:
        raise HTTPException(status_code=401, detail="invalid api key")
    user = await db.get(User, key.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=403, detail="user disabled")
    key.last_used_at = datetime.now(timezone.utc)
    return user
```

**Листинг 14.10.** Зависимость `get_api_key_user`. Сравнение идёт по хешу, а не по сырому ключу — база не знает секрета. `revoked_at.is_(None)` — отзыв без удаления: история «когда ключ использовался» остаётся. `last_used_at` обновляется на каждом запросе; на высоком трафике это лишняя запись, и её стоит батчить, но для MVP честная телеметрия важнее.

```python
# app/api/v1/router.py
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_api_key_user
from app.api.ml import submit_ml_request
from app.db.session import get_db
from app.models import MLRequest, User
from app.schemas.ml import MLSubmitRequest

router = APIRouter(prefix="/api/v1", tags=["v1"])


@router.post("/predict")
def predict_sync(
    payload: MLSubmitRequest,
    request: Request,
    user: User = Depends(get_api_key_user),
) -> dict:
    """Синхронный инференс для небольших батчей (до 50 строк)."""
    if len(payload.reviews) > 50:
        raise HTTPException(status_code=422, detail="use /predict/async for >50 rows")
    predictor = request.app.state.predictor   # загружен один раз в lifespan (глава 5)
    predictions = predictor.predict_batch(payload.reviews)
    return {"predictions": predictions}


@router.post("/predict/async", status_code=202)
async def predict_async(
    payload: MLSubmitRequest,
    user: User = Depends(get_api_key_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    return await submit_ml_request(payload, user=user, db=db)


@router.get("/history")
async def history(
    user: User = Depends(get_api_key_user),
    db: AsyncSession = Depends(get_db),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    status: str | None = None,
) -> list[dict]:
    stmt = select(MLRequest).where(MLRequest.user_id == user.id)
    if status:
        stmt = stmt.where(MLRequest.status == status)
    stmt = stmt.order_by(MLRequest.created_at.desc()).limit(limit).offset(offset)
    rows = (await db.execute(stmt)).scalars().all()
    return [
        {"request_uid": str(r.request_uid), "status": r.status.value,
         "created_at": r.created_at.isoformat()}
        for r in rows
    ]


@router.get("/billing/balance")
async def balance(
    user: User = Depends(get_api_key_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    from app.api.billing import get_balance

    return await get_balance(user=user, db=db)
```

**Листинг 14.11.** `app/api/v1/router.py`. Обрати внимание на `def predict_sync` — **не** `async def`: FastAPI выполнит синхронный эндпоинт в пуле потоков и не заблокирует event loop (урок главы 12). Порог в 50 строк — продуктовое ограничение: синхронный вызов для больших батчей противоречит самой идее API, и лучше вернуть `422` с подсказкой, чем держать соединение минутами. `limit/offset` ограничены `Query(le=100)`: без верхней границы клиент может запросить миллион записей и уронить и сервер, и себя.

Ключи выпускаются через отдельный эндпоинт: `POST /api-keys` возвращает `raw` один раз, `GET /api-keys` — список с префиксами, `DELETE /api-keys/{id}` — ставит `revoked_at`. Это тот же паттерн, что с refresh-токенами: секрет показывается один раз, а хранится хеш.

```mermaid
flowchart LR
    C["Внешний клиент"] -->|"Authorization: Bearer sk_live_..."| GW["FastAPI /api/v1"]
    GW --> H["sha256(key)"]
    H --> DB[("api_keys<br/>hashed_key unique")]
    DB -->|"key найден и не отозван"| U["User"]
    U --> ML["/predict /predict/async"]
    U --> B["/billing/balance"]
    DB -->|"нет ключа"| E["401"]
    ML --> R["202 / predictions"]
    B --> R2["balance"]
```

**Рис. 14.5.** Аутентификация по API-ключу. На рисунке видно, что ключ нигде не хранится в открытом виде: клиент присылает его, сервер хеширует и ищет по хешу. Отзыв ключа — это `revoked_at`, а не удаление строки, поэтому старые запросы в логах остаются объяснимыми.

## 14.7. Единые контракты

Последняя и самая важная мысль главы: у всех клиентов должны быть **одни и те же Pydantic-схемы** и одни и те же правила. Дашборд, бот и внешний API вызывают разные эндпоинты, но получают `MLSubmitRequest`, `MLStatusResponse`, `BalanceOut` из одних модулей. Если завтра в ответе появится поле `model_version`, оно появится везде, и ни один клиент не сломается.

Есть и вторая половина этой мысли: **OpenAPI-схема — тоже контракт**, и её надо беречь. FastAPI генерирует `/openapi.json` из тех же Pydantic-моделей, поэтому любое изменение схемы автоматически попадает в документацию и в SDK, сгенерированные интеграторами. Практический приём: в CI (глава 19) сохранять `openapi.json` и сравнивать с версией из репозитория; если diff есть, а версия API не менялась — сборка падает. Это ловит случайные ломающие изменения (`reviews: list[str]` → `reviews: str`) до того, как их заметит чужой код.

Контрактные тесты — дешёвый способ удержать совместимость. Они не проверяют бизнес-логику, а фиксируют форму: обязательные поля, типы, коды ответов. Пример: `assert set(response.json()) == {"task_id", "status", "rows", "credits_reserved"}`. Если кто-то добавит поле — тест упадёт, и это повод осознанно решить: это расширение (можно) или ломающее изменение (нужна `/v2`). Без такого теста «добавил поле» и «переименовал поле» выглядят одинаково — до первого интегратора.

Проверяется это E2E-тестом, который проходит путь целиком: логин → отправка → опрос → результат. Мы напишем его в главе 15, но каркас стоит показать здесь, потому что он фиксирует контракт:

```python
# tests/test_e2e.py — эскиз, подробности в главе 15
import pytest


@pytest.mark.asyncio
async def test_full_flow(async_client, auth_headers, celery_eager):
    headers = await auth_headers()
    response = await async_client.post(
        "/ml/submit", json={"reviews": ["Отличный товар!"]}, headers=headers
    )
    assert response.status_code == 202
    task_id = response.json()["task_id"]

    status = await async_client.get(f"/ml/status/{task_id}", headers=headers)
    assert status.json()["status"] == "done"
    assert status.json()["result"]["predictions"][0]["label"] == "positive"
```

**Листинг 14.12.** Эскиз E2E-теста. `celery_eager` — фикстура, которая заставляет Celery выполнять задачи синхронно в том же процессе (`task_always_eager=True`), чтобы тест не требовал Redis и воркера. Это компромисс: он не проверяет реальную очередь, но проверяет контракт «submit → status → result», а очередь мы покрываем отдельным интеграционным тестом.

Проверь себя: чем Streamlit отличается от классического фронтенда? Тем, что весь UI — Python-скрипт, исполняемый на сервере при каждом взаимодействии, а браузер получает готовые виджеты; нет отдельного JS-приложения и API-слоя между ними. Зачем версионировать API? Чтобы менять контракт, не ломая интеграторов: старая версия живёт, пока клиенты мигрируют. Что такое polling и когда он проигрывает webhook'ам? Polling — периодический опрос статуса клиентом; он прост, но создаёт лишние запросы и задержку. Webhook лучше, когда событий много и нужна мгновенная реакция, но требует публичного endpoint'а и идемпотентности (глава 13).

## Резюме

- Развели интерфейс и фронтенд: дашборд, бот и внешний API — тонкие клиенты одного бэкенда.
- Разобрали модель исполнения Streamlit: скрипт перезапускается целиком, состояние живёт в `session_state`.
- Сделали `ApiClient` с единой обработкой ошибок и прозрачным refresh-токеном.
- Собрали четыре страницы: баланс, загрузка CSV с прогрессом, история со скачиванием, покупка кредитов.
- Подключили Telegram-бота: привязка по одноразовому коду, команды, push-уведомление из воркера.
- Спроектировали внешний API: `/api/v1/`, ключи в виде хешей, пагинация с верхней границей, синхронный инференс только для малых батчей.
- Закрепили единые контракты и набросали E2E-тест сквозного сценария.

## Состояние репозитория

- **Создано:** `dashboard/app.py`, `dashboard/api_client.py`, `dashboard/pages/dashboard.py`, `new_request.py`, `history.py`, `billing.py`, `dashboard/counter_demo.py`; `bot/main.py`, `bot/config.py`; `app/api/v1/router.py`, `app/api/api_keys.py`, `app/models/api_key.py`.
- **Дополнено:** `app/api/deps.py` (`get_api_key_user`), `app/main.py` (монтирование `/api/v1`), `app/api/requests.py` (фильтры `status`, `date_from`, `date_to`), `app/models/user.py` (`telegram_chat_id`).
- **Миграции:** `add api keys`, `add telegram chat id to users`.
- **Наследует:** auth (глава 11), `/ml/submit` и статусы (глава 12), биллинг и пакеты (глава 13), `MLRequestRepository` (глава 8).
- **Дальше по нити:** в главе 15 появятся `tests/conftest.py`, `test_e2e.py` и мок платёжного шлюза; в главе 17 — метрики на эндпоинты; в главе 19 — прод-конфигурация дашборда и бота.

**Что дальше.** Интерфейсы работают, но проверяются руками: кто-то нажимает кнопки, кто-то отправляет `curl`. Это не масштабируется и не защищает от регрессий в биллинге. В главе 15 мы построим пирамиду тестов: pytest, асинхронный клиент, тестовая БД с откатом, моки шлюза и фабрики данных — и доведём покрытие до уровня, при котором деплой перестаёт быть страшным.
