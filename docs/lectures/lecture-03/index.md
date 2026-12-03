---
title: Лекция 03. Реляционные БД и SQLAlchemy async
---

# Лекция 3. Реляционные БД и SQLAlchemy (async) — слайды (Marp)

Лекция модуля М3 (неделя 4) курса «Практикум по разработке ML-сервисов».
Оформление в едином стиле с лекциями курса по агентлупу и Лекциями 0–2 этого курса:
beamer-подобная синяя гамма (`#1B50A0`), формат 4:3, те же компоненты
(`block`, `alert`, `example`, `quiz`, `cols`), Mermaid как `<div class="mermaid">`,
TikZ как заранее отрендеренные SVG в `tikz/`.

## Структура лекции (82 слайда)

- Вступление — план, результаты обучения, что уже есть после М2
- **Часть I. Почему асинхронная БД** — event loop, asyncpg vs psycopg2,
  пул соединений, измерение выгоды
- **Часть II. SQLAlchemy 2.0 async** — архитектура слоёв, AsyncSession,
  select(), ленивые связи, паттерн «сессия на запрос»
- **Часть III. Alembic** — миграции, автогенерация, downgrade, entrypoint
- **Часть IV. Индексы** — B-tree, составной индекс `(user_id, created_at DESC)`,
  EXPLAIN ANALYZE, цены индексов
- **Часть V. Транзакции и консистентность** — ACID, `async with session.begin()`,
  уровни изоляции, гонка «проверка-списание», атомарный UPDATE, строки блокировки
- **Часть VI. Паттерн Repository** — абстракция над CRUD, репозитории юзера и
  кредитов, `charge_credits()` / `refund_credits()`, границы модулей
- **Часть VII. Схема БД курса** — ER-диаграмма 5 таблиц, сидирование планов
- **Часть VIII. Практика 3** — модели, миграции, CRUD, критерии приёмки,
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

- [бриф](../../project/brief.md) — модуль М3, практика 3
- [Лекция 1](../lecture-01/index.md) — где БД в архитектуре
- [Лекция 2](../lecture-02/index.md) — артефакт модели, чей реестр ляжет в БД
