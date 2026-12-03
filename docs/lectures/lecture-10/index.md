---
title: Лекция 10. Продакшен-деплой и масштабирование
---

# Лекция 10. Продакшен-деплой и масштабирование — слайды (Marp)

Лекция модуля М10 (неделя 11) курса «Практикум по разработке ML-сервисов».
Оформление в едином стиле с лекциями курса по агентлупу и Лекциями 0–9 этого курса:
beamer-подобная синяя гамма (`#1B50A0`), формат 4:3, те же компоненты
(`block`, `alert`, `example`, `quiz`, `cols`), Mermaid как `<div class="mermaid">`,
TikZ как заранее отрендеренные SVG в `tikz/`.

## Структура лекции (~80 слайдов)

- Вступление — план, спека деплоя, «от docker compose up на ноутбуке к серверу»
- **Часть I. CI/CD целиком** — build → push → deploy, реестр образов, теги
- **Часть II. VPS** — Yandex Cloud Compute, firewall (80/443), SSH, non-root
- **Часть III. Reverse proxy** — зачем нужен, Caddy с авто-HTTPS vs Traefik,
  заголовки безопасности
- **Часть IV. Прод-compose** — отличия от локального, restart-политики,
  env-секреты, healthchecks
- **Часть V. Масштабирование** — scale воркеров, вертикальные лимиты,
  connection budget
- **Часть VI. Бэкапы** — pg\_dump в Object Storage, cron, проверка
  восстановления, ретенция
- **Часть VII. Миграции на проде** — entrypoint-порядок, совместимость миграций
  с двумя версиями кода
- **Часть VIII. Первый деплой: чек-лист и инцидент** — «что сломалось в первый
  раз», откат, post-mortem-привычка
- **Часть IX. Агент + ревью** — спека, промпт, чек-лист
- **Часть X. Практика 10** — деплой, критерии приёмки, типичные ошибки

## Файлы

- `slides.md` — слайды
- `tikz/*.tex`, `tikz/*.svg` — TikZ-диаграммы: `ci-cd`, `prod-topology`,
  `backup-cycle`, `scale-workers`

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

- [бриф](../../project/brief.md) — модуль М10, практика 10, защита проекта
- [Лекция 8](../lecture-08/index.md) — образы из CI
- [Лекция 9](../lecture-09/index.md) — метрики и алерты в проде
- [Лекция 11](../lecture-11/index.md) — что показывает деплой
