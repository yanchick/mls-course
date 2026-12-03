---
title: Лекция 08. Docker и тестирование
---

# Лекция 8. Docker и тестирование — слайды (Marp)

Лекция модуля М8 (неделя 9) курса «Практикум по разработке ML-сервисов».
Оформление в едином стиле с лекциями курса по агентлупу и Лекциями 0–7 этого курса:
beamer-подобная синяя гамма (`#1B50A0`), формат 4:3, те же компоненты
(`block`, `alert`, `example`, `quiz`, `cols`), Mermaid как `<div class="mermaid">`,
TikZ как заранее отрендеренные SVG в `tikz/`.

## Структура лекции (~80 слайдов)

- Вступление — план, спека «контейнеры и тесты», зачем это всё перед деплоем
- **Часть I. Docker: модель** — образ/контейнер/слои, кеш слоёв, теги
- **Часть II. Multi-stage builds** — зачем, Dockerfile.fastapi (build + runtime),
  Dockerfile.celery, размер образов
- **Часть III. docker-compose полного сервиса** — сервисы fastapi / celery\_worker /
  flower / postgres / redis, сети, volumes для models/, depends\_on, entrypoint
- **Часть IV. Тестирование** — пирамида тестов, pytest + pytest-asyncio + httpx,
  фикстуры (test\_db, async\_client, mock\_yookassa), Factory Boy, покрытие > 70%
- **Часть V. Что тестируем** — auth, billing (вебхук, идемпотентность),
  ML-очередь (лимит, retry), тесты транзакций
- **Часть VI. CI/CD** — GitHub Actions: lint → test → build docker, кеш Poetry,
  статус-чеки в PR
- **Часть VII. Агент + ревью** — спека, промпт, чек-лист ревью Dockerfile и тестов
- **Часть VIII. Практика 8** — Dockerfiles, compose, тесты, workflow; критерии
  приёмки; типичные ошибки

## Файлы

- `slides.md` — слайды
- `tikz/*.tex`, `tikz/*.svg` — TikZ-диаграммы: `multi-stage`, `compose-services`,
  `test-pyramid`, `ci-pipeline`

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

- [бриф](../../project/brief.md) — модуль М8, практика 8, рубрика «качество кода и тестов»
- [Лекция 1](../lecture-01/index.md) — compose.local как фундамент
- [Лекция 5](../lecture-05/index.md) — контейнеризация воркера
