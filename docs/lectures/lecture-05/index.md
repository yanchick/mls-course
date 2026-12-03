---
title: Лекция 05. Celery и обработка ML-задач
---

# Лекция 5. Celery и обработка тяжёлых ML-задач — слайды (Marp)

Лекция модуля М5 (неделя 6) курса «Практикум по разработке ML-сервисов».
Оформление в едином стиле с лекциями курса по агентлупу и Лекциями 0–4 этого курса:
beamer-подобная синяя гамма (`#1B50A0`), формат 4:3, те же компоненты
(`block`, `alert`, `example`, `quiz`, `cols`), Mermaid как `<div class="mermaid">`,
TikZ как заранее отрендеренные SVG в `tikz/`.

## Структура лекции (~80 слайдов)

- Вступление — план, результаты обучения, спека очереди
- **Часть I. Проблема** — синхронный inference блокирует API, пользовательский
  опыт, FastAPI BackgroundTasks недостаточно
- **Часть II. Архитектура Celery** — broker/worker/backend, Redis как broker,
  приложение, prefetch, concurrency, модель в памяти воркера
- **Часть III. Эндпоинты** — /ml/submit (валидация, idempotency-key, лимит),
  /ml/status, жизненный цикл MLRequest, прогресс через update\_state,
  связь статусов Celery и БД
- **Часть IV. Надёжность** — retry с экспоненциальной задержкой и jitter,
  transient vs permanent, acks\_late, soft/hard time limit, идемпотентность,
  dead letter и возврат кредитов
- **Часть V. Лимиты** — 3 параллельных задачи, проверка по БД, 429, тарифы
- **Часть VI. Результаты** — где хранить (БД/файл), генерация CSV в воркере
- **Часть VII. Мониторинг** — Flower (UI, сквозная проверка), Prometheus-метрики,
  мост к алертам М9, уведомление «задача готова»
- **Часть VIII. Агент + ревью** — спека очереди, промпт, чек-лист ревью
- **Часть IX. Практика 5** — docker-compose (worker, flower), критерии приёмки,
  демонстрация, типичные ошибки

## Файлы

- `slides.md` — слайды
- `tikz/*.tex`, `tikz/*.svg` — TikZ-диаграммы: `sync-blocking`,
  `celery-architecture`, `retry-backoff`, `flower-ui`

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

- [бриф](../../project/brief.md) — модуль М5, практика 5
- [Лекция 3](../lecture-03/index.md) — резервы кредитов и статусы MLRequest
- [Лекция 2](../lecture-02/index.md) — Predictor в воркере
