---
marp: true
html: true
size: "4:3"
paginate: true
math: katex
footer: "Лекция 2 · Разработка и версионирование ML-модели · ИТМО"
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
  section.outline ol { columns: 2; column-gap: 60px; font-size: 1.05em; }
  footer {
    color: var(--beamer-blue);
    font-size: 16px;
  }
---

<!-- _class: lead -->

# Практикум по разработке ML-сервисов
## Лекция 2. Разработка и версионирование ML-модели

Ян · ИТМО
Неделя 3 · Модуль М2

---

<!-- _class: outline -->

## План лекции

1. Выбор задачи: классификация vs генерация
2. Данные: датасет, split, очистка, leakage
3. Обучение ядра: TF-IDF + LogisticRegression
4. Метрики качества: accuracy, precision, recall
5. Сохранение модели: joblib, onnx, torchscript
6. Версионирование: MLflow Tracking
7. Класс Predictor: интерфейс и кэширование
8. Метрики латентности: p50, p95
9. Практика 2: обучение и упаковка модели

---

## Где мы на карте курса

| Неделя | Модуль | Артефакт | Статус |
|:-:|:-:|---|:-:|
| 1 | М0 · идея | PRD-лайт | сдан |
| 2 | М1 · архитектура | skeleton + спека | сдан |
| **3** | **М2 · ML Core** | **модель + Predictor** | **сегодня** |
| 4 | М3 · БД | модели, миграции | далее |

<div class="alert">Это первый модуль, где рождается <strong>ядро ценности</strong>: всё, что дальше — auth, биллинг, UI — существует ради того, чтобы доставить результат этой модели пользователю.</div>

---

## Цели лекции 2

<div class="block">
  <div class="title">К концу лекции вы сможете</div>
  <div class="body">
  1) обучить модель на реальном датасете и честно её оценить ·
  2) сохранить артефакт в формате, пригодном для быстрого инференса ·
  3) версионировать эксперименты в MLflow и знать, как откатиться ·
  4) упаковать модель в класс Predictor с интерфейсом `predict` и кэшем ·
  5) измерить latency (p50/p95) и уложиться в бюджет < 100 мс.
  </div>
</div>

---

## Спека модуля М2 — что фиксируем заранее

<div class="block">
  <div class="title">Spec: М2 — ML-пайплайн</div>
  <div class="body">Датасет и метрики · интерфейс `predict(text: str) -> dict` · формат артефакта · edge cases (пустой текст, латиница, emoji) · acceptance criteria (accuracy > 0.85, latency < 100 мс)</div>
</div>

Режим: **руками**. Спеку пишете до кода — это ядро курса, код-агента тут нет.

---

<!-- _class: lead -->

# Часть 1
## Выбор задачи: что моделировать

---

## Два класса задач для сервиса

<div class="cols">
<div>

**Классификация**
- вход: текст → выход: метка
- предсказуемая латентность (миллисекунды)
- простые метрики: accuracy, precision
- пример: тональность отзыва

</div>
<div>

**Генерация**
- вход: промпт → выход: текст
- латентность: секунды, недетерминирована
- метрики сложнее: BLEU, человеческая оценка
- пример: саммаризация, ответы

</div>
</div>

Для курса **классификация — ядро**, генерация — допустимое расширение.

---

## Критерии выбора задачи для вашего сервиса

| Критерий | Вопрос к себе |
|---|---|
| Данные | где возьму размеченный датасет? |
| Латентность | сколько пользователь готов ждать? |
| Ценность | за что пользователь платит за этот результат? |
| Валидация | как пойму, что модель «хорошая»? |

<div class="example"><div class="title">Сквозной пример</div>«AI-анализатор отзывов»: классификация тональности по 3 классам (позитив/негатив/нейтрально), датасет Amazon Reviews, ответ <strong>за сотни миллисекунд</strong>.</div>

---

## Вариант ядра: sklearn TF-IDF + LogisticRegression

<div class="block">
  <div class="title">Почему это ядро курса, а не трансформер</div>
  <div class="body">
  - артефакт лёгкий: единицы МБ, а не сотни
  - инференс: миллисекунды на CPU без GPU
  - прозрачная метрика и откат версии — как у кода
  - всё внимание идёт на <strong>обвязку</strong> — а именно её мы учим в курсе
  </div>
</div>

---

## Опционально: DistilBERT через transformers

- даёт +3–5 пунктов accuracy на сложном тексте
- артефакт: ~250 МБ, инференс: 100–500 мс на CPU
- тогда возникает отдельная проблема: **GPU или терпеть CPU**

<div class="alert">Это <em>stretch-задание</em>: сначала добейтесь работающей цепочки «модель → Predictor → API» на лёгкой модели. Тяжёлую подключите, когда контур живой.</div>

---

<!-- _class: lead -->

# Часть 2
## Данные: датасет, split, очистка

---

## Датасет: Amazon product reviews

<div class="example">
  <div class="title">Источник</div>
  Hugging Face <code>datasets</code>: <code>load_dataset("amazon_polarity")</code> или подмножество Amazon product reviews с рейтингом 1–5 звёзд.
</div>

- отзыв: заголовок + текст
- разметка: по рейтингу (1–2 → негатив, 3 → нейтрально, 4–5 → позитив)
- объём: берём выборку, достаточную для первого обучения (10–50 тыс.)

---

## Загрузка данных

```python
from datasets import load_dataset

ds = load_dataset("amazon_polarity")
# ds["train"], ds["test"] — сплит уже задан
```

<div class="alert">Если датасет не имеет готового сплита — делаете его <strong>сами один раз</strong> и фиксируете в артефакте. Каждый повторный случайный сплит = другой датасет = несравнимые метрики.</div>

---

## Триадный сплит: train / validation / test

![Триадный сплит](tikz/train-test-split.svg)

- **train** — учится модель
- **validation** — подбираем гиперпараметры
- **test** — трогаем один раз, в самом конце

---

## Data leakage: главная этическая ошибка ML

<div class="example">
  <div class="title">Как просачивается тест</div>
  1) подбирая гиперпараметры, смотрим на <strong>test</strong> ·
  2) векторизуем до сплита — словарь «видел» тестовые слова ·
  3) удаляем дубликаты неаккуратно: один отзыв в train и в test
</div>

<div class="alert">Правило: любая статистика (словарь, частоты, нормировка) считается <strong>только на train</strong> и потом применяется к остальным.</div>

---

## Очистка: что делаем, а что нет

| Действие | Делаем? | Почему |
|---|:-:|---|
| дедупликация по тексту | да | дубли в train и test = утечка |
| пустые и сверхкороткие | решаем | < 3 слов часто не классифицируются |
| удаление HTML/тегов | да | шум разметки |
| стоп-слова, стемминг | нет | TF-IDF сам справится; теряем контекст |

Список решений — в спеку: очистка тоже должна быть воспроизводимой.

---

## Дисбаланс классов

<div class="example">
  <div class="title">Проблема</div>
  Реальные отзывы: 70% позитив, 20% негатив, 10% нейтрально. Модель «всегда позитив» получит 70% accuracy, не поняв ничего.
</div>

Что делаем:
1. считаем доли классов до обучения
2. `class_weight="balanced"` у LogisticRegression
3. метрики смотрим **по классам**, а не только общие

---

## Требование к данным из спеки

```yaml
Данные:
  датасет: amazon_polarity (subset 50k train / 10k test)
  классы: [негатив, нейтрально, позитив]
  очистка: dedupe, длина >= 3 слов, без HTML
  фиксация: random_seed=42 в конфиге, не в коде
```

Seed в **конфиге**, а не в коде: воспроизводимость — acceptance criterion.

---

<!-- _class: quiz -->

**Проверка понимания 1**

1. Почему случайный сплит «каждый раз заново» разрушает сравнение экспериментов?
2. Назовите свой пример утечки для задачи тональности.
3. Что даст `class_weight="balanced"` при 90% позитивных?

---

## Опционально: генерация как расширение ядра

<div class="block">
  <div class="title">Если добавляем саммаризацию отзывов</div>
  <div class="body">
  - латентность: секунды → обязателен асинхронный контур (М5), не «синхронный predict»
  - метрики: нет честного accuracy → оценка выборкой + экспертная
  - артефакт: тот же принцип версий, но большие файлы
  </div>
</div>

<div class="alert">Генерация — тот же пайплайн версии/реестра/Predictor, просто другой движок и другой бюджет латентности. Ядро курса остаётся классификацией.</div>

---

<!-- _class: lead -->

# Часть 3
## Обучение ядра: TF-IDF + LogisticRegression

---

## Пайплайн обучения целиком

![ML-пайплайн](tikz/ml-pipeline.svg)

Каждый шаг — артефакт следующего шага: датасет → словарь → веса → метрики → файл.

---

## Подготовка данных: поток в коде

<div class="mermaid">
flowchart LR
  RAW["datasets<br/>amazon_polarity"] --> CLEAN["очистка<br/>dedupe, длина"]
  CLEAN --> SPLIT["split<br/>seed=42"]
  SPLIT --> T["train<br/>40k"]
  SPLIT --> V["validation<br/>10k"]
  SPLIT --> S["test<br/>10k"]
  T --> VEC["TfidfVectorizer<br/>словарь на train"]
  VEC --> CLF["LogisticRegression"]
  CLF --> M["метрики<br/>test один раз"]
  style SPLIT fill:#1B50A0,color:#fff
  style M fill:#123A75,color:#fff
</div>

---

## TF-IDF изнутри: что считает векторизатор

$$\text{tfidf}(w, d) = \text{tf}(w, d) \times \log\frac{N}{\text{df}(w)}$$

- **tf** — как часто слово встречается в этом отзыве
- **idf** — насколько слово редкое во всём корпусе
- «векторизованный отзыв» — разреженный вектор длиной до 50 000

<div class="example"><div class="title">Почему это хорошо для прод</div>Инференс = умножение матриц: миллисекунды на CPU, без GPU и без тяжёлых зависимостей.</div>

---

## sklearn Pipeline: одна сущность вместо двух

```python
from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

pipe = Pipeline([
    ("tfidf", TfidfVectorizer(max_features=50_000,
                              ngram_range=(1, 2))),
    ("clf", LogisticRegression(max_iter=1000,
                               class_weight="balanced")),
])
pipe.fit(X_train, y_train)
```

Пайплайн сохраняется **целиком** — векторизатор едет вместе с моделью.

---

## Почему Pipeline, а не две переменные

```python
# анти-паттерн
vec = TfidfVectorizer().fit_transform(X_train)   # словарь X_train
clf.fit(vec, y_train)                            # веса
# ...а в проде один фрагмент забыт — словарь «из воздуха»
```

<div class="alert">Один сохранённый Pipeline = гарантия, что словарь и веса <strong>согласованы</strong>. Ровно то же правило границ модулей, что и в М1: одна сущность — один контракт.</div>

---

## K-fold кросс-валидация

<div class="block">
  <div class="title">Когда данных мало</div>
  <div class="body">Если train недостаточно велик, чтобы делить на train/validation: делим train на k частей и k раз обучаем, проверяя на каждой. Средняя метрика надёжнее одного сплита.</div>
</div>

В курсе: `cv=3` в GridSearchCV — это уже k-fold по train. Test по-прежнему не трогаем.

---

## Ключевые гиперпараметры

| Параметр | Значение | Что меняет |
|---|---|---|
| `max_features` | 50 000 | размер словаря, память |
| `ngram_range` | (1, 2) | униграммы + биграммы («не советую») |
| `C` | 1.0 (подбираем) | сила регуляризации |
| `class_weight` | balanced | компенсация дисбаланса |

Подбор — только по **validation**, никогда по test.

---

## Подбор гиперпараметров: минимальный честный цикл

```python
from sklearn.model_selection import GridSearchCV

grid = {"clf__C": [0.1, 1, 10]}
gs = GridSearchCV(pipe, grid, cv=3,
                  scoring="f1_macro")
gs.fit(X_train, y_train)   # НЕ трогаем test!
best = gs.best_estimator_
```

<div class="alert">`cv=3` — внутренняя валидация на train. Test остаётся запечатанным до финальной оценки.</div>

---

## Что писать в лог эксперимента (уже сейчас)

- датасет: название, версия, seed, размер
- гиперпараметры: все значения пайплайна
- метрики: accuracy, f1_macro, по классам
- время обучения и размер артефакта

Пока это текстовый файл. Через 4 слайда — MLflow, и оно станет системным.

---

## Файл экспериментов: что это выглядело бы руками

| run | дата | C | max\_feat | acc | f1\_m | seed |
|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| 12 | пн | 1.0 | 50k | 0.89 | 0.84 | 42 |
| 13 | вт | 10 | 50k | 0.87 | 0.82 | 42 |
| 14 | чт | 1.0 | 100k | 0.91 | 0.86 | 42 |

Таблица не синхронизируется сама: забыл строку — эксперимент потерян.
MLflow автоматизирует ровно это.

---

<!-- _class: lead -->

# Часть 4
## Метрики качества

---

## Confusion matrix для 3 классов

![Confusion matrix](tikz/confusion-matrix.svg)

Диагональ — правильные ответы. Всё вне её — ошибки, и **важно, какие**.

---

## Accuracy: когда её недостаточно

$$\text{accuracy} = \frac{\text{верных}}{\text{всех}}$$

<div class="example">
  <div class="title">Ловушка</div>
  92% данных позитив → модель «всегда позитив» имеет accuracy 0.92 и <strong>ноль пользы</strong> для негативных отзывов, которые и есть самое ценное.
</div>

---

## Precision и recall на примере класса «негатив»

<div class="cols">
<div>

**Precision** (точность)
$$\frac{TP}{TP+FP}$$
Из помеченных «негатив» скольк*и* действительно негатив?
Дорого: ложная тревога.

</div>
<div>

**Recall** (полнота)
$$\frac{TP}{TP+FN}$$
Из всех настоящих негативных скольк*о* нашли?
Дорого: пропустили сигнал.

</div>
</div>

F1 — их гармоническое среднее: баланс обоих.

---

## Макро и микро усреднение

| Усреднение | Что делает | Когда важно |
|---|---|---|
| **macro** | среднее метрик по классам | дисбаланс: редкий класс «весит» как частый |
| **micro** | по всем суммам TP/FP/FN | каждый пример равнозначен |

<div class="alert">Для дисбалансированных данных смотрите <strong>f1_macro</strong> и метрики по классам отдельно — так виден провал редкого класса.</div>

---

## Сравнение: sklearn vs transformers

| Критерий | TF-IDF + LogReg | DistilBERT |
|---|:-:|:-:|
| accuracy на амазонских отзывах | ~0.89 | ~0.94 |
| размер артефакта | ~12 МБ | ~250 МБ |
| инференс на CPU | < 20 мс | 100–500 мс |
| зависимости | sklearn | torch |
| сложность деплоя | низкая | средняя |

<div class="block">
  <div class="title">Правило ядра курса</div>
  <div class="body">Сначала <strong>полный контур</strong> на лёгкой модели. Тяжёлая модель — осознанное решение после того, как измерена нагрузка и понятен реальный прирост качества.</div>
</div>

---

## Отчёт классификации

```python
from sklearn.metrics import classification_report
print(classification_report(y_test, y_pred,
      target_names=["негатив", "нейтрально", "позитив"]))
```

```
              precision  recall  f1-score  support
    негатив        0.88    0.84      0.86     4000
 нейтрально        0.71    0.66      0.68     2000
    позитив        0.90    0.93      0.91     8000
       macro        0.83    0.81      0.82    14000
```

---

## Честный протокол оценки

1. модель обучена **только** на train (+validation для подбора)
2. test прогнан **один раз** после фиксации конфига
3. метрики залогированы вместе с версией данных и параметров
4. если мы «улучшили» модель — новый эксперимент, а не правка старого лога

<div class="alert">MLflow из следующей части делает этот протокол автоматическим.</div>

---

<!-- _class: quiz -->

**Проверка понимания 2**

1. accuracy 0.92, но f1 по классу «негатив» 0.31 — модель подходит для продукта? Почему?
2. Где правильно подбирать гиперпараметры и почему не на test?

---

<!-- _class: lead -->

# Часть 5
## Сохранение модели

---

## Артефакт модели: что сохраняем

<div class="block">
  <div class="title">Сохраняется не «модель», а целый пайплайн</div>
  <div class="body">векторизатор + веса + метаданные (версия, seed, датасет, метрики). Загрузка артефакта должна быть достаточна для инференса без чтения кода обучения.</div>
</div>

---

## Форматы: joblib vs ONNX vs TorchScript

| Критерий | joblib | ONNX | TorchScript |
|---|:-:|:-:|:-:|
| привычность | да (sklearn-native) | нет | нет |
| скорость инференса | хорошая | быстрее (оптимизации) | быстрее для нейросетей |
| переносимость | только Python + sklearn | любой рантайм | PyTorch |
| когда выбираем | **ядро курса** | оптимизация, если нужно | только transformers |

Для sklearn-модели выбор по умолчанию — **joblib**.

---

## Сохранение: версии, а не «model.pkl»

```
models/
  sentiment/
    v1/
      pipeline.joblib      # векторизатор + веса
      metadata.json        # датасет, seed, метрики, дата
    v2/                    # следующий эксперимент
```

<div class="alert">Ни одного файла без версии. «model.pkl» — это то, что невозможно откатить.</div>

---

## metadata.json: паспорт артефакта

```json
{
  "version": "v1",
  "created": "2026-12-01",
  "dataset": "amazon_polarity/50k/seed42",
  "params": {"C": 1.0, "ngram": [1, 2]},
  "metrics": {"accuracy": 0.89, "f1_macro": 0.84},
  "size_mb": 12.3
}
```

Паспорт — то, что читает мониторинг (М9) и код отката.

---

## Иммутабельность артефакта: v1 не переписываем

<div class="block">
  <div class="title">Профессиональное правило</div>
  <div class="body">Обучили лучше — новый номер версии, а не перезапись старой. Артефакт версии <strong>неизменяем</strong>: на нём могли быть запущены задачи, чьи результаты надо воспроизвести.</div>
</div>

<div class="example"><div class="title">Связь с курсом</div>В М5 завершённые MLRequest'ы ссылаются на version в metadata. Перезапись v1 разрушила бы воспроизводимость истории.</div>

---

## Паттерн «загрузи один раз»

```python
# плохо: на каждый запрос
@app.post("/ml/predict")
def predict(text):
    pipe = joblib.load("models/sentiment/v1/pipeline.joblib")  # 2 сек!
    return pipe.predict([text])
```

```python
# хорошо: при старте приложения
pipe = joblib.load("models/sentiment/v1/pipeline.joblib")
```

Загрузка тяжёлая — делаем её редким событием.

---

## Артефакт в git? Нет — git-lfs или хранилище

<div class="cols">
<div>

**Почему не plain git**
- двоичные файлы в истории раздухают репозиторий
- каждый эксперимент = новый коммит × 12 МБ

</div>
<div>

**Что делаем в курсе**
- `models/` в `.gitignore`
- артефакты живут в MLflow и в `models/`
- git хранит **код и metadata.json**, не веса

</div>
</div>

<div class="example"><div class="title">Позже</div>При загрузке пользовательских моделей (бриф, опционально) — артефакт попадает в объектное хранилище, в БД лишь ссылка.</div>

---

<!-- _class: lead -->

# Часть 6
## Версионирование: MLflow Tracking

---

## Проблема: эксперименты в голове

<div class="example">
  <div class="title">Знакомая ситуация</div>
  «В прошлый раз с max_features=100000 получалось лучше... кажется, в четверг...»
  <br>Итог: эксперименты не сравнимы, откат невозможен, объяснить результат на защите нельзя.
</div>

---

## MLflow Tracking: что логируем

![MLflow Tracking](tikz/mlflow-tracking.svg)

Один прогон эксперимента = одна строка в UI, все параметры и метрики сравнимы.

---

## Код трекинга: минимальный

```python
import mlflow

with mlflow.start_run(run_name="tfidf-v1"):
    mlflow.log_params({"C": 1.0, "max_features": 50_000,
                       "seed": 42, "dataset": "amazon_polarity"})
    pipe.fit(X_train, y_train)
    mlflow.log_metrics({"accuracy": acc, "f1_macro": f1})
    mlflow.log_artifact("models/sentiment/v1/pipeline.joblib")
```

Каждый запуск создаёт прогон: параметры + метрики + артефакт.

---

## Сравнение прогонов в UI

<div class="cols">
<div>

**Что видно**
- таблица прогонов
- diff параметров двух прогонов
- графики метрик по времени

</div>
<div>

**Что это даёт**
- честный выбор лучшей версии
- историю для защиты проекта
- базу для отката: v1 → v2 → v1

</div>
</div>

`mlflow ui` — локально, без облака.

---

## Model Registry: версии и стадии

<div class="mermaid">
flowchart LR
  E1["Эксперимент A<br/>accuracy 0.85"] --> R["Model Registry"]
  E2["Эксперимент B<br/>accuracy 0.89"] --> R
  R --> V1["sentiment v1<br/>staging"]
  R --> V2["sentiment v2<br/>production"]
  V2 -- "откат" --> V1
  style R fill:#1B50A0,color:#fff
  style V2 fill:#123A75,color:#fff
</div>

Регистрируем артефакты как версии одной модели: «production» — ссылка, а не файл.

---

## Опционально: DVC для версионирования данных

- MLflow версионирует **эксперименты и артефакты**
- данные версионирует DVC: `dvc add data/reviews.parquet` + тег
- git-коммит ссылается на конкретный датасет

Для курса достаточно: датасет фиксирован seed'ом и подмножеством — и так воспроизводим.

---

## Откат версии: сценарий

<div class="block">
  <div class="title">Понедельник: v2 в проде. Вторник: жалобы</div>
  <div class="body">
  1) смотрим метрики v2 vs v1 в MLflow
  2) откат: указатель production → v1
  3) перезапуск воркера: он читает новую ссылку
  4) инцидент длиной минуты, а не расследование
  </div>
</div>

Возможен только потому, что артефакты версионируются с первого дня.

---

## Совместимость версии модели и кода

<div class="cols">
<div>

**Проблема**
- v2 ждёт `labels` из 3 классов
- старый код Predictor v1-поля
- обновили не то — сервис врёт

</div>
<div>

**Правило**
- версия модели и версия Predictor меняются **в одном PR**
- на совместимость — тест: загрузи v1 и v2 обе
- обратная совместимость API ответа не меняется

</div>
</div>

---

## К переобучению: петля MLOps уже знакома

<div class="mermaid">
flowchart LR
  M2["М2: обучили v1"] --> M5["М5: задачи в Celery<br/>drift по данным"]
  M5 --> M9["М9: мониторинг<br/>показывает деградацию"]
  M9 --> R["Решение:<br/>retrain на новых данных"]
  R --> M2b["v2 → registry → прод"]
  M2b -- "и снова петля" --> M5
  style M2 fill:#1B50A0,color:#fff
  style R fill:#123A75,color:#fff
</div>

Практика 2 — первый оборот этой петли. Мониторинг (М9) её замкнёт.

---

## Чек-лист ML-модуля (пригодится на ревью)

1. сплит зафиксирован seed'ом, test запечатан
2. очистка описана и воспроизводима
3. Pipeline сохранён целиком + metadata.json
4. эксперимент виден в MLflow (params, metrics, artifact)
5. Predictor — единственная точка входа в модель
6. кэш не подменяет измерения латентности
7. edge cases покрыты тестами
8. латентный бюджет измерен на p95

---

<!-- _class: quiz -->

**Проверка понимания 3**

1. Что сохраняем в артефакте, кроме весов?
2. Чем Model Registry отличается от папки с версиями?
3. Что бы случилось без MLflow, если v2 оказался хуже v1?

---

<!-- _class: lead -->

# Часть 7
## Класс Predictor: интерфейс и кэширование

---

## Predictor: контракт между ML и API

<div class="block">
  <div class="title">Интерфейс из спеки</div>
  <div class="body">
  <code>predict(text: str) -> {"label": str, "score": float, "version": str}</code><br>
  <code>predict_batch(texts: list[str]) -> list[dict]</code><br>
  Задача Predictor — спрятать детали: joblib, словари, классы, версии.
  </div>
</div>

FastAPI вызывает Predictor, ничего не зная о sklearn. Это и есть граница модуля.

---

## Класс SentimentPredictor

```python
class SentimentPredictor:
    def __init__(self, model_dir: str):
        self.pipe = joblib.load(f"{model_dir}/pipeline.joblib")
        self.meta = json.load(open(f"{model_dir}/metadata.json"))

    def predict(self, text: str) -> dict:
        proba = self.pipe.predict_proba([text])[0]
        idx = proba.argmax()
        return {"label": self.meta["labels"][idx],
                "score": float(proba[idx]),
                "version": self.meta["version"]}

    def predict_batch(self, texts: list[str]) -> list[dict]:
        return [self.predict(t) for t in texts]
```

---

## predict_batch: зачем отдельный метод

<div class="cols">
<div>

**Экономия**
- векторизация батча эффективнее цикла
- один проход БД при сохранении результатов
- ниже латентность на каждый отзыв

</div>
<div>

**Требование из спеки**
- практика 2: загрузка CSV
- М5: batch inference в Celery-задаче
- М9: метрики по батчам

</div>
</div>

---

## Кэширование: `functools.lru_cache`

```python
from functools import lru_cache

@lru_cache(maxsize=2048)
def predict_cached(text: str) -> tuple:
    p = predictor.predict(text)
    return (p["label"], p["score"])

predictor = SentimentPredictor("models/sentiment/v1")
```

Часто повторяющиеся тексты («отлично!») не считаются заново.

---

## Кэш: что он и чего не делает

| Делает | Не делает |
|---|---|
| мгновенный ответ на повтор | не ускоряет первый расчёт |
| экономит CPU | не заменяет очередь для тяжёлых батчей |
| управляется размером | не живёт между рестартами |

<div class="alert">Позже (М9) посмотрим на hit-rate кэша как метрику. Сейчас — просто не считать одно и то же дважды.</div>

---

## Кэш и hit-rate: мини-метрика

```python
hits, misses = predictor.cache.info(4)[1], 0
```

<div class="example">
  <div class="title">Что считаем в тесте</div>
  1000 запросов, из них 300 повторов → hit-rate 30% → 300 расчётов сэкономлено.
  Метрика логируется вместе с экспериментом: она характеризует <strong>продукт</strong>, а не модель.
</div>

---

## Edge cases из спеки: что передаём в модель

<div class="block">
  <div class="title">Прогоняем через тесты</div>
  <div class="body">
  - пустая строка → `{"label": "нейтрально", "score": ...}` без падения
  - латиница и emoji → валидный ответ
  - текст 50 000 символов → ответ за латентный бюджет (обрезка)
  - `None` → ошибка валидации на границе API, не внутри Predictor
  </div>
</div>

---

## Тест латентности: p50 и p95

![Латентность](tikz/latency-distribution.svg)

p95 — что видит «несчастливый» 5% пользователей. Продуктовый бюджет — именно на p95, а не на p50.

---

## Как измерить латентность

```python
import time, statistics

times = []
for text in sample_texts:
    t0 = time.perf_counter()
    predictor.predict(text)
    times.append(time.perf_counter() - t0)

p50 = statistics.quantiles(times, n=100)[49]
p95 = statistics.quantiles(times, n=100)[94]
assert p95 < 0.100  # бюджет из спеки
```

Тест на латентность — такой же acceptance criterion, как accuracy.

---

## Бюджет латентности: из спеки

| Операция | Бюджет |
|---|:-:|
| predict одного отзыва | < 100 мс |
| predict_batch (100 отзывов) | < 3 с |
| загрузка артефакта при старте | < 30 с |

<div class="alert">Не влезли в бюджет? Профилируйте: обычно виноваты размер словаря и ngram, а не сам LogisticRegression.</div>

---

<!-- _class: quiz -->

**Проверка понимания 4**

1. Почему пайплайн сохраняем целиком, а не векторизатор отдельно?
2. Что вернёт `predict("")` в вашей реализации и где это проверено?
3. Почему бюджет задаётся на p95, а не на среднюю латентность?

---

<!-- _class: lead -->

# Часть 8
## Практика 2: обучение и упаковка модели

---

## Практика 2: что делаем

<div class="block">
  <div class="title">Задание недели</div>
  <div class="body">
  1) загрузить датасет Amazon product reviews ·
  2) обучить TfidfVectorizer + LogisticRegression (3 класса) ·
  3) accuracy > 0.85 на честном test ·
  4) сохранить в `models/sentiment/v1/` + metadata ·
  5) залогировать эксперимент в MLflow ·
  6) `ml/predictor.py` с `SentimentPredictor` + `lru_cache` ·
  7) тест инференса: latency < 100 мс.
  </div>
</div>

Режим: **руками** — это ядро курса.

---

## Структура кода ML-модуля

```
ml/
  data.py        # загрузка, очистка, сплит (seed из конфига)
  train.py       # обучение, GridSearch, MLflow-лог
  predictor.py   # класс SentimentPredictor
  __init__.py
models/
  sentiment/
    v1/
      pipeline.joblib
      metadata.json
```

`train.py` можно перезапустить и получить **тот же** артефакт.

---

## Критерии приёмки практики 2

| # | Критерий | Проверка |
|:-:|---|---|
| 1 | Модель в `models/sentiment/v1/` + metadata.json | файлы |
| 2 | accuracy > 0.85, честный test | лог MLflow |
| 3 | Эксперимент залогирован (params, metrics, artifact) | mlflow ui |
| 4 | `predict(text) -> dict` с label/score/version | тест |
| 5 | Edge cases из спеки покрыты тестами | pytest |
| 6 | p95 latency < 100 мс | latency-тест |

---

## Типичные ошибки недели

1. сплит каждый раз новый → метрики несравнимы
2. векторизация до сплита → утечка, «поддельный» accuracy
3. `joblib.load` на каждый запрос → 2 секунды на отзыв
4. артефакт без metadata → откат невозможен
5. нет тестов edge cases → API падает на пустом тексте (М5)

---

## Связь с брифом

<div class="example">
  <div class="title">Вариант «загрузка пользовательской модели» (опционально)</div>
  Эндпоинт <code>/models/upload</code>: принимает joblib-артефакт, добавляет в реестр версий. Допустимое <strong>расширение</strong> ядра: своя обученная модель остаётся обязательной.
</div>

---

## Итоги лекции

<div class="block">
  <div class="title">Что вы теперь умеете</div>
  <div class="body">
  - вести честный ML-эксперимент: сплит, подвал-валидация, запечатанный test
  - сохранять версионированный артефакт с паспортом
  - логировать и сравнивать эксперименты в MLflow
  - прятать модель за интерфейсом Predictor с кэшем
  - измерять и соблюдать бюджет латентности
  </div>
</div>

---

## Анонс лекции 3

<div class="block">
  <div class="title">М3: Реляционные БД и SQLAlchemy (async)</div>
  <div class="body">asyncpg vs psycopg2 · AsyncSession и select() · Alembic-миграции · индексы для MLRequest · транзакции и консистентность биллинга (проверка баланса и списание атомарно) · паттерн Repository. Спека: схема БД.</div>
</div>

**К следующей паре:** модель в `models/sentiment/v1/` + Predictor + MLflow-эксперимент.

---

<!-- _class: quiz -->

## Финальный квиз

<div class="quiz">1. Сосед «улучшил» модель: 0.89 → 0.91. Выяснилось, что гиперпараметры он подбирал на test. Чем опасен такой результат для продукта?<br><br>2. Пользователь 100 раз прислал один и тот же текст. Что произойдёт в вашей реализации: сколько раз считается predict и почему?<br><br>3. В проде v2 показывает жалобы на качество. Опишите шаги отката от этой минуты до работающей v1.</div>

---

<!-- _class: lead -->

# Спасибо
## Вопросы?

*«Модель без версии — это не модель, а загадка.»*

**К следующей паре:** артефакт v1 + Predictor + MLflow.

<script src="https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.min.js"></script>
<script>mermaid.initialize({startOnLoad: true, theme: "default"});</script>
