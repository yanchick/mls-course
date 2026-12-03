---
title: Лекция 04. Пользователи и JWT-аутентификация
---

# Лекция 4. Система пользователей и JWT-аутентификация — слайды (Marp)

Лекция модуля М4 (неделя 5) курса «Практикум по разработке ML-сервисов».
Оформление в едином стиле с лекциями курса по агентлупу и Лекциями 0–3 этого курса:
beamer-подобная синяя гамма (`#1B50A0`), формат 4:3, те же компоненты
(`block`, `alert`, `example`, `quiz`, `cols`), Mermaid как `<div class="mermaid">`,
TikZ как заранее отрендеренные SVG в `tikz/`.

## Структура лекции (80 слайдов)

- Вступление — план, результаты обучения, смена режима курса на «агент + ревью»
- **Часть I. Зачем auth в ML-сервисе** — кто может вызывать ML, тарифы, аудит
- **Часть II. Модель User** — расширение таблицы из М3, индексы, миграция 0002
- **Часть III. Хранение паролей** — почему не в открытом виде, bcrypt/argon2,
  соль, соль-и-перчик, проверки
- **Часть IV. JWT** — структура header.payload.signature, подпись HMAC, claims
  (sub, exp, iat, role), что нельзя класть в payload
- **Часть V. Access vs Refresh** — 15 минут против 7 дней, таблица RefreshToken,
  ротация и отзыв, flow `/auth/token` и `/auth/refresh`
- **Часть VI. OAuth2 Password Bearer flow** — эндпоинты, `get_current_user`,
  middleware, зависимости FastAPI
- **Часть VII. Роли (RBAC)** — free/pro/admin, `require_role("pro")`,
  `require_active_subscription` на `/ml/predict`, матрица прав
- **Часть VIII. Безопасность** — rate limiting логина, перечисление пользователей,
  CSRF/XSS в контексте API, секреты
- **Часть IX. Режим «агент + ревью»** — спека auth, промпт агенту, чек-лист ревью
  сгенерированного кода, code walkthrough
- **Часть X. Практика 4** — эндпоинты, миграция, superuser, критерии приёмки,
  типичные ошибки

## Файлы

- `slides.md` — слайды
- `tikz/*.tex` — исходники TikZ-диаграмм
- `tikz/*.svg` — скомпилированные диаграммы (встраиваются через `!`tikz/``)

Mermaid-диаграммы в слайдах рендерятся в браузере через CDN `mermaid.js`
(скрипт подключён в конце `slides.md`) — при открытии HTML/PDF нужен интернет.

## Сборка

```bash
npx @marp-team/marp-cli slides.md --html -o slides.html
npx @marp-team/marp-cli slides.md --html --pdf --allow-local-files -o slides.pdf
```

## Пересборка TikZ

```bash
cd tikz
pdflatex имя.tex && dvisvgm --pdf --exact --output=имя.svg имя.pdf
```

## Связанные материалы

- [бриф](../../project/brief.md) — модуль М4, практика 4
- [Лекция 3](../lecture-03/index.md) — модель User и миграции
- [Лекция 0](../lecture-00/index.md) — работа с агентом по спеке
