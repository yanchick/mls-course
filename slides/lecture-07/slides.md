---
marp: true
html: true
size: "4:3"
paginate: true
math: katex
footer: "Лекция 7 · Интерфейсы и внешний API · ИТМО"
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
## Лекция 7. Интерфейсы на Python и внешний API

Ян · ИТМО
Неделя 8 · Модуль М7

---

<!-- _class: outline -->

## План лекции

1. Один бэкенд — много клиентов
2. Streamlit: модель мышления «rerun»
3. State: st.session\_state и токен
4. Страницы дашборда
5. Polling статуса задачи
6. Telegram-бот (опционально)
7. REST API для внешних клиентов
8. Пагинация и фильтры
9. API-ключи
10. Практика 7: дашборд + API

---

## Где мы на карте курса

| Неделя | Модуль | Артефакт | Статус |
|:-:|:-:|---|:-:|
| 6–7 | М5–М6 | очередь + биллинг | сдан |
| **8** | **М7 · интерфейсы** | **дашборд + внешний API** | **сегодня** |
| 9–11 | М8–М10 | Docker, мониторинг, деплой | далее |

<div class="alert">М7 — «витрина»: всё, что построено в М2–М6, становится видимым для пользователя и внешних интеграций.</div>

---

## Спека модуля М7

<div class="block">
  <div class="title">Spec: М7 — интерфейсы</div>
  <div class="body">Страницы Streamlit (login, dashboard, new\_request, history, billing) · REST-контракты с пагинацией и фильтрами · API-ключи · edge cases (устаревший токен, пустая история, большой CSV) · acceptance criteria</div>
</div>

---

<!-- _class: lead -->

# Часть 1
## Один бэкенд — много клиентов

---

## Архитектура: бэкенд как сердце

![Один бэкенд](tikz/one-backend.svg)

Streamlit, бот и внешние интеграции — клиенты одного и того же REST API. Бизнес-логика **не дублируется**.

---

## Почему не Flask-шаблоны и не React

<div class="cols">
<div>

**Flask + HTML-шаблоны**
- фронтенд-логика руками
- без интерактивности «из коробки»

</div>
<div>

**React/Next.js**
- отдельный язык и сборка
- для курса — избыточная сложность

</div>
</div>

Streamlit: <strong>Python-скрипт = страница</strong>. Полная концентрация на сервисе, а не на вёрстке.


---

## Много клиентов: почему это выгодно курсу

<div class="cols">
<div>

**Для продукта**
- разные пользователи — разные привычки
- уведомления там, где человек

</div>
<div>

**Для защиты проекта**
- демонстрация: «то же самое через curl»
- доказательство, что логика не в UI

</div>
</div>

---

## Три клиента в цифрах практики

| Клиент | Эндпоинтов использует | Объём кода |
|---|:-:|:-:|
| Streamlit-дашборд | 12–15 | ~500 строк |
| Telegram-бот (опц.) | 5–6 | ~200 строк |
| Внешний скрипт | 2–3 | 20 строк |

Один бэкенд делает всех тремя клиентами <strong>дешёвыми</strong> — в этом смысл архитектуры М1.

---

## История интерфейсных решений курса (мини-итог)

| Решение | Где заложено | Проявилось в М7 |
|---|:-:|:-:|
| REST-контракты | М1 | Streamlit и бот на одном API |
| Pydantic-схемы | М2–М4 | Swagger без документации |
| keyset-индекс | М3 | быстрая история |
| 402/429 коды | М4–М5 | осмысленные тексты UI |
| версии артефактов | М2 | результат с версией модели |

Семь недель архитектуры = интерфейс, который «сам собой» правильный.

---

## История интерфейсных решений курса (мини-итог)

| Решение | Где заложено | Проявилось в М7 |
|---|:-:|:-:|
| REST-контракты | М1 | Streamlit и бот на одном API |
| Pydantic-схемы | М2–М4 | Swagger без документации |
| keyset-индекс | М3 | быстрая история |
| 402/429 коды | М4–М5 | осмысленные тексты UI |
| версии артефактов | М2 | результат с версией модели |

Семь недель архитектуры = интерфейс, который «сам собой» правильный.



---

## Почему не «логика внутри Streamlit»

<div class="example">
  <div class="title">Анти-паттерн</div>
  Streamlit напрямую лезет в БД и очередь → логика тарифов и статусов живёт в двух местах → бот и API дублируют третий раз → рассинхрон.
</div>

Правило: интерфейс = презентация. Всё решение — в бэкенде (М4–М6 уже сделали это возможным).

---

## Единые Pydantic-модели для всех клиентов

```python
# одна схема ответа /history
class HistoryItem(BaseModel):
    id: int
    status: str
    credits_charged: int
    created_at: datetime
```

- Streamlit рендерит её, бот — краткую сводку, API — JSON
- изменение контракта = правка модели = новые схемы в /docs
- <strong>консистентность</strong>: одна логика биллинга и ML независимо от входа


---

## Сравнение интерфейсов

| | Streamlit | Telegram-бот | REST API |
|---|:-:|:-:|:-:|
| скорость разработки | часы | день | день |
| кто пользуется | человек в браузере | человек в мессенджере | разработчик/скрипт |
| для чего | полный функционал | уведомления, быстрые действия | интеграции, автоматизация |
| аутентификация | JWT | связка telegram\_id | JWT или API-ключ |

---

<!-- _class: lead -->

# Часть 2
## Streamlit: модель мышления

---

## Streamlit: скрипт перезапускается целиком

![Streamlit rerun](tikz/streamlit-rerun.svg)

Каждый клик = полный повтор скрипта сверху вниз. Состояние живёт не в переменных, а в `st.session_state`.

---

## st.session\_state: долговременные данные

```python
# после логина
st.session_state["access_token"] = tokens["access_token"]
st.session_state["user"] = user

# на любой странице
if "access_token" not in st.session_state:
    st.error("Войдите сначала")
    st.stop()
```

Логаут = удаление ключей + отзыв refresh (М4).

---

## Жизненный цикл токенов в UI (сводка)

| Событие | Действие api\_client |
|---|---|
| 401 от API | POST /auth/refresh → retry |
| refresh тоже 401 | очистка state → страница login |
| логаут кнопкой | отзыв refresh + очистка |
| регистрация | сразу логин (автовход) |

Прогнать оба сценария на walkthrough — UI-путь авторизации целиком в api\_client.


---

## Авто-refresh в api\_client

```python
def request(self, method, path, **kw):
    r = self.http.request(method, path, headers=auth, **kw)
    if r.status_code == 401:
        self.refresh()                     # POST /auth/refresh
        r = self.http.request(method, path, headers=auth, **kw)
    if r.status_code == 401:
        self.logout()                      # refresh тоже мёртв
    return r
```

Один клиент = одно место обработки 401 для всех страниц UI.

---

## Дашборд: связь с биллингом

<div class="mermaid">
flowchart LR
  D["pages/billing.py"] -->|"GET /billing/packages"| P["пакеты и цены"]
  P -->|"кнопка Купить"| U["purchase → payment\_url"]
  U -->|"st.markdown ссылка"| G["страница оплаты"]
  D -->|"GET /billing/balance"| B["метрика баланса"]
  style D fill:#1B50A0,color:#fff
</div>

Биллинг-страница = два GET и один POST — вся логика уже в бэкенде (М6).

---

## Дашборд: связь с биллингом

<div class="mermaid">
flowchart LR
  D["pages/billing.py"] -->|"GET /billing/packages"| P["пакеты и цены"]
  P -->|"кнопка Купить"| U["purchase → payment\_url"]
  U -->|"st.markdown ссылка"| G["страница оплаты"]
  D -->|"GET /billing/balance"| B["метрика баланса"]
  style D fill:#1B50A0,color:#fff
</div>

Биллинг-страница = два GET и один POST — вся логика уже в бэкенде (М6).



---

## Жизненный цикл сессии Streamlit

<div class="mermaid">
flowchart LR
  L["страница login"] -->|"POST /auth/token"| T["токены в session\_state"]
  T --> D["dashboard: баланс, статистика"]
  D --> N["new\_request: submit"]
  N -->|"polling"| S["history: результат"]
  T -->|"истёк access"| R["refresh → снова в state"]
  style T fill:#1B50A0,color:#fff
</div>

---

## Формы: ввод отзывов

```python
with st.form("new_request"):
    uploaded = st.file_uploader("CSV с отзывами", type="csv")
    submitted = st.form_submit_button("Запустить анализ")

if submitted and uploaded:
    df = pd.read_csv(uploaded)
    if df.empty or "text" not in df.columns:
        st.error("Нужен столбец text")
    else:
        task = api.submit(df["text"].tolist())
        st.switch_page("pages/new_request.py")
```

Валидация формы — повторение Pydantic-контрактов бэкенда: 422 показываем как текст.

---

## Обработка ошибок в UI: какие коды показывать

| Код | Что показываем |
|:-:|---|
| 401 | «Сессия истекла» + авто-refresh, затем логин |
| 402 | «Пополните баланс» + кнопка в Billing |
| 403 | «Недостаточно прав» |
| 429 | «Слишком много задач, подождите» |
| 5xx | «Внутренняя ошибка, мы уже смотрим» |

UI переводит HTTP-коды в <strong>человеческие действия</strong>, а не в stacktrace.

---

## Состояние «задача не удалась» в UI

```python
if stt["state"] == "FAILURE":
    st.error("Задача не удалась. Кредиты возвращены.")
    st.button("Подробнее")   # статус + причина из БД
    st.button("Попробовать снова")  # новый submit
```

Провал — не тупик, а управляемый сценарий. Пользователь остаётся в сервисе.



---

## Прогресс-бар: polling

```python
while True:
    stt = api.status(task["task_id"])
    if stt["state"] == "SUCCESS":
        break
    if stt["state"] == "FAILURE":
        st.error("Задача не удалась")
        st.stop()
    p = stt["meta"].get("current", 0) / stt["meta"]["total"]
    bar.progress(int(p * 100))
    time.sleep(1.5)
```

---

## Страницы дашборда

![Страницы](tikz/dashboard-pages.svg)

Каждая страница — отдельный файл в `pages/`; между ними общий `session_state`.

---

## pages/dashboard.py

```python
st.title("Обзор")

bal = api.balance()
st.metric("Баланс", f"{bal['balance']} кр.",
          f"-{bal['reserved']} в работе")

stats = api.my_stats()
st.metric("Запросов за месяц", stats["count"])
st.metric("Средняя точность последнего", stats["last_acc"])
```

`st.metric` — готовый компонент «цифра + дельта»: дашборд за минуты.

---

## pages/history.py

```python
page = st.session_state.get("page", 0)
items = api.history(limit=20, offset=page * 20)

st.table([{ "статус": i["status"],
            "создан": i["created_at"],
            "кредиты": i["credits_charged"]}
          for i in items])

col1, col2 = st.columns(2)
col1.button("← назад", on_click=lambda: ...)
col2.button("вперёд →", on_click=lambda: ...)
```

Пагинация в UI — те же limit/offset, что и в API.

---

## Что показываем на странице истории

| Колонка | Источник |
|---|---|
| created\_at | MLRequest (М3) |
| статус (цвет) | статусная модель М3 |
| кредиты | credits\_charged |
| версия модели | metadata результата (М2) |
| скачать | ссылка из воркера (М5) |

История — «отчёт о честности»: видно, за что и когда списаны кредиты.

---

## Пустая история и первые шаги

<div class="block">
  <div class="title">Edge case из спеки</div>
  <div class="body">Новый пользователь открывает History: пустой список. UI показывает «ещё нет задач — создайте первую» с кнопкой перехода, а не пустую таблицу. Уточнение UX записывается в acceptance criteria М7.</div>
</div>


---

## Скачивание результата

```python
st.download_button(
    "Скачать отчёт CSV",
    data=open(path, "rb").read(),
    file_name=f"report_{request_id}.csv",
    mime="text/csv")
```

Файл отчёта сгенерировал воркер (М5); UI лишь отдаёт ссылку. Один источник правды.

---

## Скачивание: что за файл

| Формат | Когда |
|:-:|:-:|
| CSV | по умолчанию, машинная обработка |
| Excel | по кнопке «для руководства» |
| JSON | для интеграций |

Один и тот же результат, три представления — выбор за клиентом, бэкенд умеет все (формат сериализации — не бизнес-логика).


---

<!-- _class: lead -->

# Часть 3
## Telegram-бот (опционально)

---

## Зачем бот, если есть дашборд

<div class="cols">
<div>

**Сценарии бота**
- уведомление «задача готова»
- быстрый баланс и история
- запуск маленькой задачи текстом

</div>
<div>

**Не для бота**
- загрузка гигантских CSV
- администрирование
- тонкие фильтры истории

</div>
</div>

Бот — companion, а не замена: быстрые действия в мессенджере.

---

## Что бот НЕ делает (и почему)

| Не делает | Почему |
|:-:|:-:|
| админ-функции | админ-доступ через мессенджер — риск |
| массовые операции | случайный «вперёд» не должен списывать сотни |
| хранит токены в чате | чат — не безопасное место |

Бот получает «читабельные срезы» — безопасность за счёт ограниченной поверхности.

---

## Команды бота

| Команда | Ответ |
|---|---|
| /start | приветствие + кнопка «Привязать аккаунт» |
| /login \<code\> | связка telegram\_id ↔ user\_id |
| /balance | баланс и резервы |
| /history | последние 5 задач |
| /status \<id\> | статус конкретной задачи |

Inline-кнопки для пагинации истории: callback\_query → тот же REST API.

---

## Inline-кнопки: навигация без текста

```python
kb = InlineKeyboardMarkup()
kb.row(InlineKeyboardButton("←",
        callback_data=f"hist:{page-1}"),
       InlineKeyboardButton("→",
        callback_data=f"hist:{page+1}"))
```

callback\_data несёт только страницу — данные берём из API по user\_id. Бот stateless: любая кнопка = новый запрос.


---

## Уведомление: от события к сообщению

```python
# воркер после SUCCESS
notify_bot.delay(request_id)

# бот
async def notify(request_id):
    user = await linked(request_id)
    await bot.send_message(user.tg_id,
        f"Задача {request_id} готова ✅ /history")
```

Механика из М5: воркер → очередь → бот. Опционально, но превращает UX.


---

## Аутентификация бота: связка аккаунтов

<div class="mermaid">
sequenceDiagram
  participant U as пользователь
  participant B as бот
  participant D as дашборд
  U->>D: «Получить код»
  D->>U: код 7231 (5 минут)
  U->>B: /login 7231
  B->>B: проверка кода
  B->>B: связка telegram\_id ↔ user\_id
  B-->>U: «Привязано»
</div>

Одноразовый код вместо пароля: бот никогда не видит ваш пароль.

---

## Код привязки: модель и безопасность

```python
class LinkCode(Base):
    code: Mapped[str] = mapped_column(String(6))
    user_id: Mapped[int]
    expires_at: Mapped[datetime]      # 5 минут
    used: Mapped[bool] = mapped_column(default=False)
```

- код одноразовый и короткоживущий
- попытки /login ограничены (как логин в М4)
- телеграм\_id хранится в UserProfile


---

## Каркас бота: aiogram 3

```python
from aiogram import Bot, Dispatcher, Router

router = Router()

@router.message(Command("balance"))
async def balance(msg: Message):
    user = await linked_user(msg.from_user.id)
    bal = await api.balance_for(user.id)
    await msg.answer(f"Баланс: {bal['balance']} кр.")

dp.include_router(router)
await dp.start_polling(bot)
```

Long polling для старта; webhook — после деплоя (М10).

---

## Локализация и текст бота

<div class="block">
  <div class="title">Тексты — часть продукта</div>
  <div class="body">«Задача готова» / «Не хватило кредитов — /balance» / «Слишком много задач, повторите через минуту». Тексты ответов соответствуют кодам API (402 → пополнение, 429 → подождать). Хранить в словаре констант, не в коде обработчиков.</div>
</div>

---

<!-- _class: lead -->

# Часть 4
## REST API для внешних клиентов

---

## Внешний API: контракты

| Эндпоинт | Назначение |
|---|---|
| POST `/api/v1/predict` | синхронный, ≤ 10 отзывов |
| POST `/api/v1/predict/async` | батч, возвращает task\_id |
| GET `/api/v1/history` | история с пагинацией и фильтрами |
| GET `/api/v1/billing/balance` | баланс |
| POST `/api/v1/api-keys` | выпуск ключа |

Версия в пути (`/v1/`) — место для будущих breaking changes.

---

## Контракт синхронного predict

```json
POST /api/v1/predict
{"texts": ["отлично!", "не советую"]}
→ 200
{"results": [
  {"label": "позитив", "score": 0.97, "version": "v3"},
  {"label": "негатив", "score": 0.88, "version": "v3"}],
 "billed": 2}
```

`version` в каждом результате — из М2: пользователь знает, какой моделью посчитано. `billed` — прозрачность списания.

---

## Контракт синхронного predict

```json
POST /api/v1/predict
{"texts": ["отлично!", "не советую"]}
→ 200
{"results": [
  {"label": "позитив", "score": 0.97, "version": "v3"},
  {"label": "негатив", "score": 0.88, "version": "v3"}],
 "billed": 2}
```

`version` в каждом результате — из М2: пользователь знает, какой моделью посчитано. `billed` — прозрачность списания.


---

## Пагинация: keyset для истории

```python
@app.get("/api/v1/history")
async def history(user = Depends(get_current_user),
                  cursor: datetime | None = None,
                  limit: int = Query(20, le=100)):
    stmt = select(MLRequest).where(
        MLRequest.user_id == user.id)
    if cursor:
        stmt = stmt.where(MLRequest.created_at < cursor)
    rows = (await db.execute(
        stmt.order_by(MLRequest.created_at.desc())
            .limit(limit))).scalars()
    return {"items": [...],
            "next_cursor": rows[-1].created_at if rows else None}
```

Тот же keyset-паттерн из М3, только как HTTP-контракт.

---

## Почему keyset на внешнем API критичен

<div class="example">
  <div class="title">Offset и интеграция</div>
  Скрипт клиента листает страницу 2 (offset 20). В этот момент добавились записи → страницы «съехали» → скрипт <strong>обработал запись дважды</strong>.
</div>

Keyset: курсор «после этого времени» — вставки не сдвигают прошлые страницы. Для интеграций это вопрос корректности, не скорости.


---

## Фильтры: status и даты

```python
filters = []
if status: filters.append(MLRequest.status == status)
if date_from: filters.append(MLRequest.created_at >= date_from)
if date_to: filters.append(MLRequest.created_at <= date_to)
stmt = stmt.where(*filters)
```

- статус — из белого списка (pending/processing/done/failed)
- даты — datetime с таймзоной
- всё это уже проиндексировано (user\_id, created\_at DESC) — М3 работает

---

## Сводка: чей это контракт

| Вопрос | Ответ в курсе |
|---|---|
| какие статусы бывают? | М3, статусная модель |
| сколько записей на страницу? | М3 keyset + лимит из конфига |
| почему 402/429? | М4–М5 |
| что в результате? | М2, метаданные артефакта |

Интерфейс не придумывает контракты — он их <strong>отражает</strong>.

---

## Сводка кодов ответов API (шпаргалка)

| Код | Смысл | Пример |
|:-:|---|---|
| 200 | успех | predict, history |
| 201 | создано | register, api-keys |
| 401 | нет/просрочен токен | всё защищённое |
| 402 | нет оплаты | ML без кредитов |
| 403 | нет прав | admin для free |
| 409 | конфликт | повторный email |
| 422 | невалидный вход | пустые texts |
| 429 | лимит | 4-я параллельная задача |

Коды — договор с клиентами: свобода UI опираться на них.


---

## Тестирование API без UI

```python
async def test_history_pagination(client):
    r1 = await client.get("/api/v1/history?limit=5")
    r2 = await client.get(
        f"/api/v1/history?limit=5&cursor={r1.json()['next_cursor']}")
    ids1 = {i["id"] for i in r1.json()["items"]}
    ids2 = {i["id"] for i in r2.json()["items"]}
    assert not ids1 & ids2            # без пересечений
```

API-тесты дешевле UI-тестов и покрывают то же самое.


---

## OpenAPI: документация бесплатно

<div class="mermaid">
flowchart LR
  S["Pydantic-схемы"] --> O["OpenAPI spec<br/>автоматически"]
  O --> SW["Swagger UI<br/>/docs"]
  O --> C["клиенты для интеграций"]
  style O fill:#1B50A0,color:#fff
</div>

Спека == код: Pydantic-модели из М3–М6 превращаются в документацию Swagger без отдельного слова.

---

## Что проверяем в Swagger

- все эндпоинты описаны (нет «секретных»)
- коды ошибок 401/402/403/429 — в описании каждого
- примеры схем валидны (файл example)
- security scheme: OAuth2 + ApiKeyAuth

Swagger — первый интерфейс, который увидит проверяющий на защите.

---

## Внешний API как продукт (растяжка)

<div class="example">
  <div class="title">Взгляд вперёд</div>
  API-ключи + Swagger + прайс = вы уже умеете запускать публичный ML API — как Hugging Face Inference API из Лекции 1. Осталось: деплой (М10) и правила использования (rate limits уже есть).
</div>


---

## API-ключи: для скриптов и интеграций

![API-ключи](tikz/api-keys.svg)

Ключ = долгоживущий токен с правами роли; показывается **один раз** при создании.

---

## Код: api-keys

```python
def generate_key() -> str:
    return "sk_" + secrets.token_hex(24)

@app.post("/api/v1/api-keys")
async def new_key(name: str,
                  user = Depends(get_current_user),
                  db = Depends(get_db)):
    key = generate_key()
    await keys_repo.create(db, user.id,
                           name=name,
                           key_hash=sha256(key))
    return {"key": key}   # показываем один раз
```

Хеш в БД (как refresh в М4): утечка дампа не даёт действующих ключей.

---

## API-ключи: таблица

```python
class ApiKey(Base):
    __tablename__ = "api_keys"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    name: Mapped[str]
    key_hash: Mapped[str] = mapped_column(unique=True)
    revoked: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime]
```

Миграция М7 добавляет таблицу к схеме М3 — рутинная операция, отработанная трижды.


---

## Использование ключа: заголовок

```python
async def get_user_by_api_key(
    x_api_key: str = Header(None),
    db = Depends(get_db)):
    if not x_api_key:
        return None                    # попробуем JWT
    return await keys_repo.user_by_hash(
        db, sha256(x_api_key))
```

Двойная зависимость: JWT или ключ — и тот, и другой дают `user`. Клиент сам выбирает способ.


---

## Ключи vs JWT: когда что

| | JWT (access) | API-ключ |
|---|:-:|:-:|
| срок жизни | 15 минут | месяцы (до отзыва) |
| для чего | человек в интерфейсе | скрипты, CI, интеграции |
| ротация | refresh-цикл | выпуск нового + отзыв старого |
| revoke | сложно (exp) | мгновенно в БД |

Ключ — «долгосрочный паспорт»; ревокация — его преимущество перед JWT.

---

## Формат и хранение ключа

```
sk_9f8a7b6c...          # сам ключ
sha256(key) в БД        # хеш
prefix sk_ + первые 8   # для отображения в кабинете
```

- показывается один раз, потом только маска
- отзыв: revoked=true → мгновенно
- метка name («для скрипта отчётов») — аудит интеграций


---

<!-- _class: quiz -->

**Проверка понимания**

1. Почему Streamlit не должен читать БД напрямую?
2. Почему next\_cursor удобнее page=2 при частых вставках?
3. Почему ключ показывается один раз и где хранится?

---

<!-- _class: lead -->

# Часть 5
## Режим «агент + ревью»

---

## Спека М7: что фиксируем

<div class="block">
  <div class="title">Разделы</div>
  <div class="body">User stories для каждой страницы · REST-контракты (точные схемы и коды) · правила пагинации · API-ключи (формат, хранение, отзыв) · edge cases (401 в середине работы, пустая история, CSV на 100 МБ)</div>
</div>

---

## Промпт агенту на интерфейсы

```text
Реализуй по specs/m7-interfaces.md:
- Streamlit pages/ по контракту (только HTTP к API,
  никаких прямых SQL)
- /api/v1/*: keyset-пагинация, фильтры, api-keys
- aiogram-бот (опционально): /start /login /balance
Тесты: API happy path + 401 + пагинация, fixture api_keys.
UI-тесты не нужны — ревью глазами + ручной сценарий.
---

## Ручной сценарий сдачи (что показывать)

1. Регистрация → логин в UI
2. Дашборд: баланс и метрики
3. Загрузка CSV → submit → прогресс-бар
4. History: статус done, скачивание отчёта
5. Billing: покупка пакета в sandbox
6. Внешний клиент: curl с API-ключом → predict
7. Отзыв ключа → curl отвечает 401

Это почти полный финальный сценарий защиты!
---

## Что осталось для финального сценария (после М8–М10)

- контейнеризация: `docker compose up` одной командой (М8)
- мониторинг: метрики и алерты (М9)
- деплой: публичный URL и HTTPS (М10)

Интерфейсы — последний «функциональный» модуль: дальше сервис только крепнет.

---

## Что осталось для финального сценария (после М8–М10)

- контейнеризация: `docker compose up` одной командой (М8)
- мониторинг: метрики и алерты (М9)
- деплой: публичный URL и HTTPS (М10)

Интерфейсы — последний «функциональный» модуль: дальше сервис только крепнет.


```

---

## Ревью интерфейсов: на что смотреть

1. Streamlit ходит **только** через HTTP API (нет psycopg2!)

---

## Ревью: пример «нарушения №1» из жизни

```python
# плохой паттерн в pages/history.py
conn = psycopg2.connect(settings.db_url)   # ← стоп!
rows = conn.execute("SELECT ...")
```

UI в БД = вторая копия правды, обход auth и rate limits, скрипт «на всё». Правильно: `api.history(...)` в api\_client.

2. Токены не логируются и не попадают в ответы страниц
3. next\_cursor и лимиты честные (не «верни всё»)
4. Коды ошибок бэкенда отображаются понятным текстом
5. API-ключи: хеш, показ один раз, отзыв работает
6. Бот не обходит rate limits (поль­зовательские лимиты — те же)

---

## Бот и rate limits: общие лимиты

<div class="example">
  <div class="title">Один пользователь — один лимит</div>
  Бот и дашборд — два окна одного пользователя. Rate limit и лимит задач считаются по user\_id, а не по каналу. Бот, дёргающий API чаще дашборда, упирается в те же 429.
</div>

---

<!-- _class: lead -->

# Часть 6
## Практика 7

---

## Практика 7: что делаем

<div class="block">
  <div class="title">Задание недели</div>
  <div class="body">
  1) Streamlit: login, dashboard, new\_request, history, billing ·
  2) REST API: predict, predict/async, history, balance ·
  3) API-ключи: выпуск, отзыв, использование ·
  4) Swagger-документация читаема ·
  5) (опционально) Telegram-бот с /login по коду.

---

## Бот: уведомления по желанию

```python
/user-settings → «Уведомлять о готовности: [Вкл]»
```

- настройка в UserProfile (notify\_enabled)
- воркер читает флаг перед notify
- уважение к пользователю = меньше отписок

  </div>
</div>

Режим: **агент + ревью**.

---

## Streamlit rerun: подводные камни

<div class="cols">
<div>

**Кнопки теряют состояние**
- ответ API не сохранить в локальной переменной
- только session\_state

</div>
<div>

**Polling блокирует**
- `while True` без sleep — rerun storm
- sleep 1–2 с, плюс кнопка «отменить»

</div>
</div>

Streamlit — Python без фронтенда, но с собственной моделью: спека и ревью учитывают её.

---

## Загрузка большого CSV: защита

| Проблема | Решение |
|---|:-:|
| 200 МБ в браузере | ограничение размера (5000 строк) |
| кривые колонки | валидация схемы до submit |
| дубликаты строк | dedupe в UI или в пайплайне (М2) |

Клиентская валидация — экономия очереди: мусор не доезжает до воркера.

---

## Rate limiting UI-действий

<div class="block">
  <div class="title">Кнопка «Запустить» ≠ спам-кнопка</div>
  <div class="body">Двойной клик → два submit. В api\_client — debounce (не чаще 1 запроса в 2 с), в бэкенде — тот же idempotency-key (М5). Обе защиты, потому что кнопка может нажаться и в двух вкладках.</div>
</div>


---

## Критерии приёмки практики 7

| # | Критерий | Проверка |
|:-:|---|---|
| 1 | Логин в UI → дашборд с балансом | ручной сценарий |
| 2 | CSV → submit → прогресс → результат в истории | ручной сценарий |
| 3 | /api/v1/history пагинируется (next\_cursor) | тест |
| 4 | /api/v1/predict без ключа/токена → 401 | тест |
| 5 | API-ключ отзывается мгновенно | тест |
| 6 | /docs отражает все эндпоинты | Swagger |
| 7 | Бот (если есть): /login по коду работает | демонстрация |

---

## Типичные ошибки недели

1. Streamlit с прямым SQL — нарушены все границы
2. UI не обрабатывает 401 → «белый экран» после часа работы
3. Пагинация offset на 10k строк — медленная история
4. API-ключ лежит в БД открытым текстом
5. Бот со своей логикой биллинга — вторая копия правды

---

## Итоги лекции

<div class="block">
  <div class="title">Что вы теперь умеете</div>
  <div class="body">
  - строить интерфейс без фронтенд-фреймворков (Streamlit)
  - проектировать REST-контракты с пагинацией и фильтрами
  - выпускать и отзывать API-ключи
  - держать много клиентов на одном честном бэкенде
  - ревьюить сгенерированный интерфейсный код по чек-листу
  </div>
</div>

---

## Анонс лекции 8

<div class="block">
  <div class="title">М8: Docker и тестирование</div>
  <div class="body">Multi-stage builds · docker-compose полного сервиса · pytest + async-клиент · фикстуры БД и моки шлюза · Factory Boy · GitHub Actions: lint → test → build.</div>
</div>

**К следующей паре:** полный пользовательский сценарий через UI и API.

---

<!-- _class: quiz -->

## Финальный квиз

<div class="quiz">1. Бот «на всякий случай» читает CreditBalance напрямую. Что сломается в долгую и какой пункт ревью это ловит?<br><br>2. Почему next\_cursor-based пагинация не показывает «пропуски» при вставке новых записей, в отличие от offset?<br><br>3. Пользователь потерял API-ключ. Опишите ваши действия и почему сценарий вообще возможен.</div>

---

<!-- _class: lead -->

# Спасибо
## Вопросы?

*«Интерфейс — это promises, которые вы даёте пользователю. Бэкенд — где вы их держите.»*

**К следующей паре:** дашборд + API + ключи.

<script src="https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.min.js"></script>
<script>mermaid.initialize({startOnLoad: true, theme: "default"});</script>
