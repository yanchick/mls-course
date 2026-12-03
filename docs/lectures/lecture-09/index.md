---
title: Лекция 09. Observability и безопасность
---

# Лекция 9. Observability и безопасность — слайды (Marp)

Лекция модуля М9 (неделя 10) курса «Практикум по разработке ML-сервисов».
Оформление в едином стиле с лекциями курса по агентлупу и Лекциями 0–8 этого курса:
beamer-подобная синяя гамма (`#1B50A0`), формат 4:3, те же компоненты
(`block`, `alert`, `example`, `quiz`, `cols`), Mermaid как `<div class="mermaid">`,
TikZ как заранее отрендеренные SVG в `tikz/`.

## Структура лекции (~80 слайдов)

- Вступление — план, спека «мониторинг», зачем наблюдаемость перед деплоем
- **Часть I. Три кита observability** — логи / метрики / трейсы, что когда
  применяется, где лежат (stdout, Prometheus, OpenTelemetry)
- **Часть II. Логи** — structlog JSON, поля (timestamp, level, event, user\_id,
  request\_id), корреляция запроса через middleware, log-driven алерты
- **Часть III. Метрики** — типы Prometheus (Counter, Histogram, Gauge),
  instrumentator, HTTP-метрики, ML-метрики (latency p95)
- **Часть IV. Бизнес-метрики** — ml\_requests\_total, ml\_credits\_spent\_total,
  очередь, конверсия; дашборд Grafana (RPS, latency, ошибки, кредиты)
- **Часть V. Алерты** — правила, Alertmanager → Telegram, кому и что пишет,
  тишина и шум
- **Часть VI. Безопасность сервиса** — CORS, rate limiting по тарифам
  (slowapi), защита от SQLi/XSS/CSRF сводкой, заголовки
- **Часть VII. Трейсинг (опционально)** — OpenTelemetry, spans через
  FastAPI → Celery → DB
- **Часть VIII. Агент + ревью** — спека, промпт, чек-лист
- **Часть IX. Практика 9** — instrumentator, кастомные метрики, Grafana,
  slowapi; критерии приёмки; типичные ошибки

## Файлы

- `slides.md` — слайды
- `tikz/*.tex`, `tikz/*.svg` — TikZ-диаграммы: `three-pillars`,
  `metric-types`, `alert-flow`, `rate-limit`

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

- [бриф](../../project/brief.md) — модуль М9, практика 9
- [Лекция 1](../lecture-01/index.md) — structlog с М1
- [Лекция 5](../lecture-05/index.md) — метрики задач
- [Лекция 6](../lecture-06/index.md) — бизнес-метрики кредитов
