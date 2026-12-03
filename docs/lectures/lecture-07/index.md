---
title: Лекция 07. Интерфейсы и внешний API
---

# Лекция 7. Интерфейсы на Python и внешний API — слайды (Marp)

Лекция модуля М7 (неделя 8) курса «Практикум по разработке ML-сервисов».
Оформление в едином стиле с лекциями курса по агентлупу и Лекциями 0–6 этого курса:
beamer-подобная синяя гамма (`#1B50A0`), формат 4:3, те же компоненты
(`block`, `alert`, `example`, `quiz`, `cols`), Mermaid как `<div class="mermaid">`,
TikZ как заранее отрендеренные SVG в `tikz/`.

## Структура лекции (80 слайдов)

- Вступление — план, спека интерфейсов, «витрина» курса
- **Часть I. Один бэкенд — много клиентов** — Streamlit / Telegram-бот / REST
  как клиенты одного API, сравнение, единые Pydantic-модели
- **Часть II. Streamlit** — модель «rerun», st.session\_state и токен,
  жизненный цикл сессии, формы, прогресс-бар, страницы дашборда,
  скачивание отчёта, авто-refresh в api\_client, обработка ошибок UI
- **Часть III. Telegram-бот (опционально)** — команды, связка аккаунтов через
  одноразовый код, aiogram 3, inline-кнопки, уведомления, общие лимиты
- **Часть IV. REST API** — эндпоинты /api/v1, keyset-пагинация, фильтры,
  OpenAPI/Swagger, API-ключи (выпуск, хранение, отзыв, ключ vs JWT)
- **Часть V. Агент + ревью** — спека, промпт, чек-лист ревью интерфейсов
- **Часть VI. Практика 7** — Streamlit pages + REST API + API-ключи, критерии
  приёмки, ручной сценарий сдачи, типичные ошибки

## Файлы

- `slides.md` — слайды
- `tikz/*.tex`, `tikz/*.svg` — TikZ-диаграммы: `one-backend`,
  `streamlit-rerun`, `dashboard-pages`, `api-keys`

Mermaid-диаграммы рендерятся в браузере через CDN `mermaid.js`
(скрипт в конце `slides.md`) — для HTML/PDF нужен интернет.

## Сборка

```bash
npx @marp-team/marp-cli slides.md --html -o slides.html
npx @marp-team/marp-cli slides.md --html --pdf --allow-local-files -o slides.pdf
```

## Пересборка TikZ

```bash
cd tikz && pdflatex имя.tex && dvisvgm --pdf --exact --output=имя.svg имя.pdf
```

## Связанные материалы

- [бриф](../../project/brief.md) — модуль М7, практика 7
- [Лекция 4](../lecture-04/index.md) — JWT в UI и API-ключи
- [Лекция 5](../lecture-05/index.md) — polling статуса и файлы отчётов
- [Лекция 6](../lecture-06/index.md) — страница Billing и 402
