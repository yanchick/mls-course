---
title: Лекция 02. Разработка и версионирование ML-модели
---

# Лекция 2. Разработка и версионирование ML-модели — слайды (Marp)

Лекция модуля М2 (неделя 3) курса «Практикум по разработке ML-сервисов».
Оформление в едином стиле с лекциями курса по агентлупу и Лекциями 0–1 этого курса:
beamer-подобная синяя гамма (`#1B50A0`), формат 4:3, те же компоненты
(`block`, `alert`, `example`, `quiz`, `cols`), Mermaid как `<div class="mermaid">`,
TikZ как заранее отрендеренные SVG в `tikz/`.

## Структура лекции (82 слайда)

- Вступление — план, результаты обучения, что уже есть после М1
- **Часть I. Выбор задачи** — классификация vs генерация, критерии выбора для курса
- **Часть II. Данные** — Amazon product reviews, train/test split, очистка,
  leakage, вес классов
- **Часть III. Обучение ядра** — TF-IDF + LogisticRegression, Pipeline,
  гиперпараметры, (опционально) DistilBERT
- **Часть IV. Метрики** — accuracy/precision/recall, confusion matrix,
  микро/макро усреднение, (опционально) latency p50/p95
- **Часть V. Сохранение** — joblib vs onnx vs torchscript, артефакт версии v1,
  структура папки `models/sentiment/v1/`
- **Часть VI. Версионирование** — MLflow Tracking, эксперименты, параметры,
  артефакты, регистрация версии, (опционально) DVC
- **Часть VII. Predictor** — интерфейс `predict(text) -> dict`, класс
  `SentimentPredictor`, `predict_batch`, кэширование `lru_cache`, тест инференса
- **Часть VIII. Практика 2** — задание, шаги, критерии приёмки, типичные ошибки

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

- [бриф](../../project/brief.md) — модуль М2, практика 2
- [бриф на проект](../../project/brief.md) — вариант «загрузка пользовательской модели» (опционально, М2)
- [Лекция 1](../lecture-01/index.md) — где модель живёт в архитектуре
