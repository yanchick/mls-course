---
marp: true
html: true
size: "4:3"
paginate: true
math: katex
footer: "Лекция 4 · Пользователи и JWT-аутентификация · ИТМО"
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
## Лекция 4. Система пользователей и JWT-аутентификация

Ян · ИТМО
Неделя 5 · Модуль М4

---

<!-- _class: outline -->

## План лекции

1. Зачем auth в ML-сервисе
2. Модель User и миграция 0002
3. Хранение паролей: bcrypt и argon2
4. JWT: структура и claims
5. Access и Refresh токены
6. OAuth2 Password Bearer flow
7. Роли: free / pro / admin
8. Безопасность: rate limiting, CSRF, XSS
9. Режим «агент + ревью»: спека и ревью кода
10. Практика 4: auth-система

---

## Где мы на карте курса

| Неделя | Модуль | Артефакт | Статус |
|:-:|:-:|---|:-:|
| 1–3 | М0–М2 | PRD, архитектура, модель | сдан |
| 4 | М3 | схема БД + репозитории | сдан |
| **5** | **М4 · auth** | **JWT-система** | **сегодня** |
| 6 | М5 · Celery | очередь | далее |

<div class="alert">Важно: с этой недели меняется <strong>режим работы</strong> — М1–М3 вы писали руками, в М4–М7 код генерирует агент по вашей спеке, а вы ревьюите и тестируете. Спека становится главным артефактом.</div>

---

## Спека модуля М4

<div class="block">
  <div class="title">Spec: М4 — auth</div>
  <div class="body">Эндпоинты (register, login, refresh) · JWT-claims (sub, exp, role) · роли и права · edge cases (повторная регистрация, просроченный токен, утечка секрета) · acceptance criteria</div>
</div>

---

<!-- _class: lead -->

# Часть 1
## Зачем auth в ML-сервисе

---

## Auth отвечает на три вопроса

<div class="cols">
<div>

**Аутентификация**
- «кто ты?»
- email + пароль → JWT

</div>
<div>

**Авторизация**
- «что тебе можно?»
- роль и тариф → доступ к эндпоинтам

</div>
<div>

**Учёт**
- «что ты сделал?»
- user\_id в логах, метриках, MLRequest

</div>
</div>

---

## Почему ML-сервис не работает без auth

1. **Деньги**: инференс списывает кредиты — нужно знать, чьи
2. **Лимиты**: rate limiting по тарифу — нужен user\_id
3. **Данные**: история запросов пользователя — приватна
4. **Модель**: грузится в память — нельзя дать гнать её анонимам

<div class="alert">В OpenAI API без ключа нет ни одного вызова. Ваш сервис — то же самое.</div>

---

<!-- _class: lead -->

# Часть 2
## Модель User и миграция 0002

---

## Расширение таблицы из М3

```python
class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255),
                                       unique=True, index=True)
    created_at: Mapped[datetime] = ...
    # ── новое в М4 ──
    hashed_password: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(16),
                                      default="free")
```

Миграция 0002 добавляет колонки к живой таблице — именно для этого мы учили Alembic.

---

## Миграция 0002 в коде

```python
def upgrade():
    op.add_column("users",
        sa.Column("hashed_password", sa.String(255), nullable=False,
                  server_default="!"))
    op.add_column("users",
        sa.Column("role", sa.String(16), nullable=False,
                  server_default="free"))
    op.create_table("refresh_tokens", ...)

def downgrade():
    op.drop_table("refresh_tokens")
    op.drop_column("users", "role")
    op.drop_column("users", "hashed_password")
```

`server_default` — чтобы старые строки не нарушали NOT NULL.


---

## Новая таблица RefreshToken

```python
class RefreshToken(Base):
    __tablename__ = "refresh_tokens"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    token_hash: Mapped[str] = mapped_column(String(255), index=True)
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True))
    revoked: Mapped[bool] = mapped_column(default=False)
```

Refresh-токены храним **серверно** — чтобы уметь отозвать.

---

## Индексы auth-таблиц

| Таблица | Индекс | Зачем |
|---|---|---|
| users | unique(email) | логин по email за O(log N) |
| refresh\_tokens | index(token\_hash) | поиск refresh по хешу |
| refresh\_tokens | index(user\_id) | отзыв всех токенов пользователя |

Миграция 0002 добавляет и колонки, и эти индексы — одной операцией.


---

## Профиль и правила

<div class="example">
  <div class="title">Кто владеет таблицами</div>
  Таблицы `users` и `refresh_tokens` — зона модуля <strong>auth</strong>. Остальные модули получают пользователя через <code>get_current_user</code> и не делают прямых SELECT к ним — правило границ М1 в действии.
</div>

---

<!-- _class: lead -->

# Часть 3
## Хранение паролей

---

## Почему нельзя хранить пароль в открытом виде

<div class="example">
  <div class="title">Сценарий утечки</div>
  Дамп БД уезжает в публичный доступ → у злоумышленника пароли пользователей, <strong>которые те переиспользуют</strong> в почте и банках.
</div>

Правило: сервис не должен уметь показывать ваш пароль **никому**, включая себя.

---

## Хеш ≠ шифрование

| | Шифрование | Хеш |
|---|:-:|:-:|
| обратимо? | да (с ключом) | **нет** |
| хранит ключ? | да | нет |
| детерминированный? | да | да (+соль) |
| пример | AES | bcrypt, argon2 |

Хеш необратим: по `hash` пароль не восстановить. Сверка — хешируем введённое и сравниваем.

---

## bcrypt: как это работает

![bcrypt](tikz/bcrypt-flow.svg)

Соль уникальна для каждого пароля → одинаковые пароли дают разные хеши (радужные таблицы бесполезны).

---

## Политики паролей: что проверяем на входе

| Правило | Как проверяем |
|---|---|
| длина ≥ 8 | Pydantic min\_length |
| не из слитых баз | словарь топ-10k паролей (файл) |
| валидация без «правил сложности» | длина > экзотика (NIST 800-63B) |

Pydantic-схема отклоняет слабый пароль **до** хеширования: 422 с понятным текстом.


---

## Код: passlib

```python
from passlib.context import CryptContext

pwd_ctx = CryptContext(schemes=["bcrypt"],
                       deprecated="auto")

def hash_password(plain: str) -> str:
    return pwd_ctx.hash(plain)

def verify_password(plain: str, hashed: str) -> bool:
    return pwd_ctx.verify(plain, hashed)
```

---

## Argon2: почему он тоже упоминается

- bcrypt — проверенная классика (2^cost раундов Blowfish)
- **argon2** — победитель Password Hashing Competition: память + время
- защита от GPU-брутфорса: хеш ест память, GPU беспомощен

```bash
poetry add argon2-cffi
pwd_ctx = CryptContext(schemes=["argon2"])
```

Для курса достаточно bcrypt; argon2 — плюс к ревью.

---

## Регистрация: пользовательские ошибки

<div class="alert">
  «User already exists» для занятого email — <strong>без подсказок</strong> вроде «email верный, пароль неверный». Иначе сервис превращается в перечислитель аккаунтов.
</div>

Ответ: 409 Conflict с общим текстом; лог — полная причина, ответ — минимальная.

---

## Валидация входа: Pydantic-схемы

```python
class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)

class TokenOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
```

Контракт эндпоинтов = те же Pydantic-модели, что придут в М7 в API-часть.


---

<!-- _class: quiz -->

**Проверка понимания 1**

1. Чем хеш отличается от шифрования и почему для пароля нужен именно хеш?
2. Зачем паролю соль, если сам хеш необратим?
3. Почему bcrypt «медленный» — и почему это хорошо?

---

<!-- _class: lead -->

# Часть 4
## JWT: структура и claims

---

## JWT: три части через точку

![JWT структура](tikz/jwt-structure.svg)

Header и payload — открытый base64url (читаются кем угодно), подпись — доказательство, что их не меняли.

---

## Base64url: что можно прочитать в токене

```text
eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9
  .{"sub":"42","exp":1735600000,"role":"pro","iat":...}
  .SflKxwRJSMeKKF2QT4fwpMeJf36...
```

Первые две части декодируются в один ход. Токен — это <strong>не секрет</strong>, это <strong>подписанная визитка</strong>.


---

## Подпись: HMAC + секрет

```python
token = jwt.encode(payload, settings.jwt_secret,
                   algorithm="HS256")
claims = jwt.decode(token, settings.jwt_secret,
                    algorithms=["HS256"])
```

- сервер знает `jwt_secret` — он в `.env`, не в git
- подделка payload без подписи → `InvalidSignatureError`
- `algorithms=` указывать явно — защита от атаки «alg: none»

---

## Claims: что лежит в payload

| Claim | Значение | Зачем |
|---|---|---|
| `sub` | user\_id | кого токен описывает |
| `exp` | «когда истекает» | срок жизни, проверка обязательна |
| `iat` | «выдан в» | аудит, отладка |
| `role` | free/pro/admin | авторизация без запроса в БД |

<div class="alert">JWT <strong>не шифрован</strong>: роль, id, сроки — видны всем. Никаких паролей и персональных данных в payload.</div>

---

## Что кладём в JWT и что нет

<div class="cols">
<div>

**Кладём**
- sub, exp, iat
- role (нужна на каждый запрос)
- jti (id токена — для отзыва)

</div>
<div>

**Не кладём**
- пароль, email целиком
- баланс кредитов (устареет мгновенно)
- «права навсегда» — всё должно истекать

</div>
</div>

---

## Свойство JWT: он самодостаточен

<div class="block">
  <div class="title">Проверка без похода в БД</div>
  <div class="body">Signature верна + exp не прошёл → запрос разрешён. Никакой таблицы сессий на каждый запрос — отсюда скорость и живучесть при рестартах.</div>
</div>

Обратная сторона: **отозвать** токен до exp нельзя без дополнительного механизма (об этом в refresh-части).

---

## jti: идентификатор токена

```python
claims = {"sub": str(user.id), "exp": exp, "iat": iat,
          "role": user.role, "jti": str(uuid4())}
```

- каждый access получает свой id
- при инциденте: чёрный список jti в Redis с TTL = до exp
- масштабируемый компромисс между «не отзываем ничего» и «сессии в БД»

Для курса достаточно помнить: jti — путь к точечному отзыву.

---

## HS256 vs RS256 (обзорно)

| | HS256 | RS256 |
|---|:-:|:-:|
| ключ | один общий секрет | приватный + публичный |
| проверка подписи | тем же секретом | только публичным |
| когда выбираем | один сервис (наш случай) | несколько сервисов проверяют |

RS256 нужен, когда токен проверяют микросервисы, не знающие секрета. В модульном монолите HS256 достаточно.


---

<!-- _class: lead -->

# Часть 5
## Access и Refresh

---

## Два токена: зачем

| | Access | Refresh |
|---|---|---|
| жизнь | 15 минут | 7 дней |
| где живёт | память клиента | httpOnly cookie / БД |
| попадает в API | на каждый запрос | только при обновлении |
| отзываем | нет (корото живёт) | да, в таблице |

Короткий access ограничивает ущерб от кражи; долгий refresh даёт удобство без логина каждую четверть часа.

---

## Полный цикл токенов

![Token lifecycle](tikz/token-lifecycle.svg)

Refresh работает только пока не истёк и не отозван; access не продлевается — выдаётся новый.

---

## Поток refresh: sequence

<div class="mermaid">
sequenceDiagram
  participant C as клиент
  participant A as /auth/refresh
  participant DB as PostgreSQL
  C->>A: refresh\_token (из cookie)
  A->>DB: SELECT по sha256(token)
  alt revoked или expired
    DB-->>A: нет
    A-->>C: 401 + алерт «возможная кража»
  else ок
    DB-->>A: строка
    A-->>C: access + refresh v2
    A->>DB: v1.revoked = true
  end
</div>

---

## Хранение токенов на клиенте

<div class="cols">
<div>

**Streamlit-дашборд (М7)**
- access в `st.session_state` — память сессии
- refresh — в cookies или скрытом поле
- логаут = очистка state + отзыв refresh

</div>
<div>

**Внешний клиент (API-ключи, М7)**
- токен в заголовке Authorization
- ключи хранит клиент сам

</div>
</div>

`localStorage` для refresh — анти-паттерн: скрипт страницы может его прочитать.


---

## Ротация refresh: каждое обновление = новый refresh

<div class="mermaid">
flowchart LR
  A["login: refresh v1"] --> B["refresh: выдаём access + refresh v2"]
  B --> C["v1 помечаем revoked"]
  C --> D["кража v1 после ротации →<br/>повторный вход с v1 = сигнал кражи"]
  style D fill:#123A75,color:#fff
</div>

Ротация превращает таблицу RefreshToken в детектор краж: старый токен уже не должен работать.

---

## Отзыв всех сессий пользователя

```python
# смена пароля или подозрение на кражу
await db.execute(
    update(RefreshToken)
    .where(RefreshToken.user_id == uid)
    .values(revoked=True))
```

Пользователь перелогинится; украденные refresh мертвы. Access доживут свои ≤ 15 минут.


---

## Refresh в БД: почему хеш, а не сам токен

```python
token_hash = sha256(refresh_token).hexdigest()
# в таблице — только хеш
```

Утечка дампа БД не даёт действующих refresh-токенов: хеш — необратим.

---

<!-- _class: lead -->

# Часть 6
## OAuth2 Password Bearer flow

---

## Три эндпоинта auth

| Эндпоинт | Вход | Выход |
|---|---|---|
| POST `/auth/register` | email, password | 201, user |
| POST `/auth/login` (`/auth/token`) | email, password (form) | access + refresh |
| POST `/auth/refresh` | refresh token | новая пара |

Плюс: GET `/users/me` — проверка «кто я» для дашборда.

---

## Регистрация и логин: sequence

<div class="mermaid">
sequenceDiagram
  participant C as клиент
  participant A as /auth/*
  participant DB as PostgreSQL
  C->>A: POST /auth/register (email, password)
  A->>A: Pydantic-валидация + bcrypt.hash
  A->>DB: INSERT users
  A-->>C: 201
  C->>A: POST /auth/token (form)
  A->>DB: SELECT по email
  A->>A: bcrypt.verify
  A-->>C: access + refresh
</div>

---

## /auth/token: стандарт OAuth2 Password flow

```python
from fastapi.security import OAuth2PasswordRequestForm

@app.post("/auth/token")
async def token(
    form: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db)):
    user = await repo.get_by_email(form.username)
    if not user or not verify_password(form.password,
                                       user.hashed_password):
        raise HTTPException(401, "Неверный email или пароль")
    return issue_tokens(user)
```

Swagger из коробки умеет в эту форму — кнопка «Authorize».

---

## Ручной сценарий проверки через Swagger

1. «Authorize» → login → токен в контексте
2. `/users/me` — «кто я»
3. `/ml/predict` без роли admin — смотрим 402/403
4. повторный login → новая пара; старый refresh → 401
5. руками испортить подпись в токене → 401, не 500

Это сценарий, который вы прогоняете на walkthrough.


---

## Зависимость get_current_user

```python
from fastapi.security import OAuth2PasswordBearer

oauth2 = OAuth2PasswordBearer(tokenUrl="/auth/token")

async def get_current_user(
    token: str = Depends(oauth2),
    db: AsyncSession = Depends(get_db)) -> User:
    claims = jwt.decode(token, settings.jwt_secret,
                        algorithms=["HS256"])
    return await user_repo.get(int(claims["sub"]))
```

Любой эндпоинт получает текущего пользователя одной строкой: `user = Depends(get_current_user)`.

---

## Порядок проверок в защищённом эндпоинте

<div class="mermaid">
flowchart TD
  T["Bearer-токен в заголовке"] --> S["подпись верна?"]
  S -- нет --> E1["401"]
  S -- да --> X["exp не прошёл?"]
  X -- нет --> E1
  X -- да --> R["роль достаточна?"]
  R -- нет --> E2["403"]
  R -- да --> B["подписка активна? (БД)"]
  B -- нет --> E3["402"]
  B -- да --> H["обработчик"]
  style E1 fill:#123A75,color:#fff
  style H fill:#1B50A0,color:#fff
</div>

401 ≠ 403 ≠ 402: не аутентифицирован / нет прав / нет оплаты. Разные коды — часть контракта из спеки.


---

## Защита эндпоинта: одна зависимость

```python
@app.post("/ml/predict")
async def predict(
    req: PredictIn,
    user: User = Depends(get_current_user)):
    ...
```

<div class="alert">Проверка auth — <strong>не код внутри обработчика</strong>, а зависимость. Так shestтo проверяется единообразно и не забывается в новом эндпоинте.</div>

---

<!-- _class: lead -->

# Часть 7
## Роли: free / pro / admin

---

## Ролевая модель (RBAC)

| Роль | Что может |
|---|---|
| **free** | 100 кредитов/мес, 60 запросов/час |
| **pro** | 1000 кредитов/мес, 1000 запросов/час |
| **admin** | управление планами, просмотр метрик всех |

Роль живёт в JWT (claims), но «свежесть» тарифа при спорных операциях проверяем по БД.

---

## Связь с биллингом (М6)

- `/ml/predict` защищён `require_active_subscription` — это «дверь»
- кредиты и списания — «счётчик за дверью» (М6)
- 402 без оплаты подготавливает сценарий «пополните баланс»

Две разные защиты на одном эндпоинте: auth (кто ты) и биллинг (чем платишь).


---

## require_role: фабрика зависимостей

```python
def require_role(*roles: str):
    async def checker(user = Depends(get_current_user)):
        if user.role not in roles:
            raise HTTPException(403, "Недостаточно прав")
        return user
    return checker

@app.get("/admin/stats")
async def stats(user = Depends(require_role("admin"))): ...
```

---

## require_active_subscription на ML-эндпоинте

```python
async def require_active_subscription(
    user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)):
    plan = await plans_repo.for_user(db, user.id)
    if plan is None:
        raise HTTPException(402, "Нет активной подписки")
    return user
```

<div class="alert">Role в JWT — «кто ты», подписка — «что у тебя оплачено <em>сейчас</em>». Оплаченное состояние проверяем по БД, а не по токену.</div>

---

## Матрица прав

| Эндпоинт | free | pro | admin |
|---|:-:|:-:|:-:|
| /ml/predict | 100 кр/мес | 1000 кр/мес | без лимита |
| /billing/purchase | да | да | да |
| /admin/stats | нет | нет | да |
| /users/me | да | да | да |

Матрица — часть спеки и источник параметризованных тестов.

---

## Смена роли: когда JWT «врёт»

<div class="example">
  <div class="title">Сценарий</div>
  Пользователь стал pro. Но его access ещё 10 минут живёт со старым role:free.
</div>

Решения:
1. терпим: access короткий, ошибка живёт ≤ 15 минут
2. принудительная ротация: отзываем refresh, пользователь перелогинится

Для курса — вариант 1 + комментарий в спеке: «роль в JWT консистентна в пределах exp».


---

<!-- _class: lead -->

# Часть 8
## Безопасность

---

## Rate limiting на логин

<div class="example">
  <div class="title">Атака: брутфорс пароля</div>
  10 000 попыток/минуту на один email → подбор через сутки. Защита: лимит попыток <strong>на email и на IP</strong> (например, 5 в 10 минут), затем блокировка и алерт.
</div>

Реализация: простой счётчик в Redis с TTL (то же Redis, что и для очереди).

---

## Сценарий: просроченный access в дашборде

<div class="example">
  <div class="title">Что видит пользователь</div>
  Открыл дашборд через 20 минут → 401 на первом запросе → клиент молча зовёт `/auth/refresh` → данные перезагружены. Пользователь <strong>ничего не заметил</strong>.
</div>

Это и есть цель разделения токенов: перелогин только при живом refresh, не чаще.

---

## Логи auth: что фиксируем

```json
{"event":"auth.login", "user_id":42, "ip":"203.0.113.7",
 "outcome":"ok", "ts":"2026-12-01T10:03:00Z"}
```

- логин удачный/неудачный, ip, время
- лог неудачных логинов — вход алерта М9 (5 подряд → Telegram)
- <strong>никаких</strong> паролей и токенов в логах — проверка на ревью


---

## Перечисление пользователей (user enumeration)

| Ситуация | Хороший ответ |
|---|:-:|
| login с несуществующим email | 401 «неверный email или пароль» |
| login с неверным паролем | 401 «неверный email или пароль» |
| register на занятый email | 409 без деталей |

Одинаковый ответ скрывает, существует ли аккаунт.

---

## Соль-и-перчик (pepper)

<div class="cols">
<div>

**Соль** — у каждого пароля, лежит в БД рядом с хешем
- защита от радужных таблиц

</div>
<div>

**Перчик** — один секрет всего сервиса, лежит <strong>вне БД</strong> (.env)
- дамп БД без перчика не «прогревается» на GPU

</div>
</div>

bcrypt добавляет соль автоматически; перчик — осознанное решение, которое надо тестировать при ротации.


---

## CSRF и XSS: что относится к нашему API

<div class="cols">
<div>

**CSRF** — чужой сайт шлёт запрос «от имени» браузера жертвы
- релевантно, если refresh в **cookie**
- защита: SameSite=Lax/Strict, проверка Origin

</div>
<div>

**XSS** — внедрение скрипта в страницу
- релевантно Streamlit минимально: фреймворк экранирует
- в API: валидация входа Pydantic'ом

</div>
</div>

---

## Секреты и их хранение

- `jwt_secret` — в `.env`, длина ≥ 32 байт (`openssl rand -hex 32`)
- один секрет на окружение; утечка = немедленная ротация
- **никогда** в коде, git, логах, докере-образе

---

## Ротация секрета: план на случай утечки

1. новый секрет в `.env`, рестарт
2. все access-токены умирают мгновенно (подпись не совпадёт)
3. refresh-токены — хеш, не подписаны секретом → живы, пользователи перелогинятся
4. инцидент длиной в рестарт, а не «пересборка мира»

Заметили: refresh выжил именно потому, что хранится **серверно**.


<div class="alert">Проверка на ревью: найти все места, где секрет может «просочиться». Это обязательный пункт чек-листа М4.</div>

---

<!-- _class: quiz -->

**Проверка понимания 2**

1. Почему refresh-токен храним в БД как хеш, а не как строку?
2. Роль лежит в JWT. Почему подписку (pro/free) проверяем по БД?
3. Что произойдёт при повторном входе с уже отозванным refresh-токеном и почему это «сигнал кражи»?

---

<!-- _class: lead -->

# Часть 9
## Режим «агент + ревью»

---

## С этой недели код пишет агент

<div class="block">
  <div class="title">Модель работы М4–М7</div>
  <div class="body">1) вы пишете спеку auth по шаблону · 2) агент генерирует код по спеке · 3) вы ревьюите: сравниваете код со спекой · 4) тестируете и запускаете · 5) объясняете код на walkthrough.</div>
</div>

Агент — ускоритель, не заменитель: **vibe coding** (слепое принятие) не засчитывается.

---

## Промпт агенту: на основе спеки

```text
Реализуй auth-модуль по спеке specs/m4-auth.md:
- Endpoints: /auth/register, /auth/token, /auth/refresh
- JWT HS256, claims: sub, exp, iat, role, jti
- passlib bcrypt, refresh в БД (hash), ротация
- Зависимости: get_current_user, require_role
Правила: изолируй в app/auth/, не импортируй чужие
внутренности, SQLAlchemy async из М3, тесты pytest.
```

Спека прикрепляется к промпту целиком — не пересказывается.

---

## Чек-лист ревью сгенерированного auth

1. Пароли **хешируются** (не шифруются, не логируются)
2. `algorithms=` у decode указан явно
3. exp проверяется; access короткий, refresh ротируется
4. Ошибки не раскрывают, существует ли email
5. Нет секретов в коде/логах
6. Границы модуля соблюдены (auth ничего не знает о billing)
7. Тесты покрывают happy path + edge cases из спеки

---

## Code walkthrough: как объяснить чужой код

<div class="example">
  <div class="title">Формат объяснения (2–3 минуты на функцию)</div>
  «`get_current_user` получает заголовок Authorization → декодирует JWT, проверяя подпись и exp → достаёт sub → берёт пользователя из репозитория. Edge case: просроченный токен даёт 401 <em>до</em> похода в БД.»
</div>

Если не можете объяснить функцию — вернитесь к спеке и коду ещё раз. Защита проекта потребует именно этого.

---

## Где агент хорош и где ошибается

| Агент силён | Агент ошибается |
|---|:-:|
| шаблонный JWT-код | детали: alg:none, слабый секрет |
| тесты happy path | edge cases из спеки забывает |
| типовые зависимости | границы модулей не чтит |

Поэтому ревью — по чек-листу, а не «на глаз».


---

<!-- _class: lead -->

# Часть 10
## Практика 4

---

## Практика 4: что делаем

<div class="block">
  <div class="title">Задание недели</div>
  <div class="body">
  1) миграция 0002: поля User + таблица RefreshToken ·
  2) эндпоинты register / login / refresh ·
  3) `get_current_user` и `require_role` ·
  4) `require_active_subscription` на `/ml/predict` ·
  5) скрипт `create_superuser.py` ·
  6) тесты: register → login → защищённый эндпоинт.
  </div>
</div>

Режим: **агент + ревью** — спека ваша, код генерирует агент.

---

## Спека до промпта: почему порядок не менять

<div class="example">
  <div class="title">Спека-первая vs код-первая</div>
  Код-первая: агент «догадался» про роли сам → на ревью вы не можете сверить → спор «а так тоже работает». Спека-первая: у вас есть документ, код сравнивается с ним, расхождение — аргумент.
</div>

---

## Кто владеет auth-таблицами

<div class="example">
  <div class="title">Правило границ М1</div>
  `users`, `refresh_tokens` — модуль auth. `billing` не читает `hashed_password` никогда: ему нужен только `user.id` и роль через `get_current_user`. Нарушение = замечание на ревью.
</div>

---

## Критерии приёмки практики 4

| # | Критерий | Проверка |
|:-:|---|---|
| 1 | Регистрация + логин возвращают JWT-пару | curl/Swagger |
| 2 | `/users/me` отвечает по access-токену | Swagger Authorize |
| 3 | Refresh ротируется, старый отклоняется | тест |
| 4 | `/ml/predict` без токена → 401, free без подписки → 402 | тесты |
| 5 | `/admin/*` для free → 403 | тест |
| 6 | Спека + объяснение кода на walkthrough | ревью |

---

## Типичные ошибки недели

1. Пароль в логе или в ответе API
2. `algorithms` не указан → мёртвая уязвимость
3. Access «на неделю» вместо 15 минут
4. Refresh без ротации и без отзыва
5. Роль из JWT используется для проверки оплаты
6. Агенту не дали спеку — код «в среднем правильный»

---

## Итоги лекции

<div class="block">
  <div class="title">Что вы теперь умеете</div>
  <div class="body">
  - хранить пароли только хешем (bcrypt/argon2) и объяснять почему
  - читать и выпускать JWT: подпись, claims, сроки
  - строить пару access/refresh с ротацией и отзывом
  - защищать эндпоинты зависимостями и ролями
  - работать с агентом: спека → код → ревью → walkthrough
  </div>
</div>

---

## Анонс лекции 5

<div class="block">
  <div class="title">М5: Celery и обработка тяжёлых ML-задач</div>
  <div class="body">Почему долгий inference блокирует API · архитектура broker/worker/backend · retry с экспоненциальной задержкой · прогресс задач · лимит 3 параллельных задач на пользователя · Flower и Prometheus-метрики.</div>
</div>

**К следующей паре:** JWT-система + спека М4 + walkthrough.

---

<!-- _class: quiz -->

## Финальный квиз

<div class="quiz">1. Утечка дампа БД: что злоумышленник может и чего не может сделать с вашими паролями и refresh-токенами? Почему?<br><br>2. Access-токен пользователя попал в руки злоумышленника. Сколько времени у него есть и почему refresh-ротация не спасает access?<br><br>3. Агент сгенерировал login-эндпоинт с текстом «email не найден» для несуществующего пользователя. Какой пункт ревью это ловит и в чём риск?</div>

---

<!-- _class: lead -->

# Спасибо
## Вопросы?

*«Пароль — единственный секрет, который сервис не должен знать. Всё остальное — вопрос дисциплины.»*

**К следующей паре:** спека М4 + сгенерированный и понятый вами код.

<script src="https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.min.js"></script>
<script>mermaid.initialize({startOnLoad: true, theme: "default"});</script>
