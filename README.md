# Практикум по разработке ML-сервисов

Сайт курса ИТМО: лекции, практики и книга «От идеи до деплоя». Собирается из Markdown через MkDocs Material, слайды лекций — Marp (4:3, фирменная гамма `#1B50A0`).

## Структура репозитория

```
docs/
  index.md              — главная
  lectures/lecture-NN/  — по папке на лекцию: index.md (конспект) + ассеты (tikz/, img/)
  practices/            — практики П0–П10, шаблоны PRD/спеки, лист приёмки
  project/              — бриф и ТЗ на итоговый проект
  book/                 — книга «От идеи до деплоя»: 20 глав + приложения + план
  literature.md
slides/lecture-NN/      — Marp-слайды лекций (docs/slides собираются из них)
scripts/                — build_slides.sh, check_links.py
.github/workflows/      — pages.yml (деплой), ci.yml (PR-проверка)
```

## Работа локально

```bash
make install   # venv + pip + npm (marp)
make serve     # http://localhost:8000
make build     # строгая сборка site/ + слайды
make check     # build --strict + проверка внутренних ссылок
```

## Публикация

Пуш в `main` → `pages.yml` → GitHub Pages (Settings → Pages → Source: GitHub Actions).

## Правила контента

- Одна лекция = папка `docs/lectures/lecture-NN/` с `index.md` и ассетами; слайды — `slides/lecture-NN/slides.md`.
- Одна практика = один файл `docs/practices/practice-NN.md`.
- Главы книги — `docs/book/chapter-NN.md`, ничего не переименовываем: ссылки в брифе и ТЗ ведут на эти пути.
