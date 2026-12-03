---
title: Литература и ресурсы
---


## Основная литература (Документация и база)

В этом разделе собраны официальные руководства по ключевым технологиям стека.

- **"FastAPI Official Documentation"** (fastapi.tiangolo.com) — базовый гид по созданию асинхронных API, Pydantic, Dependency Injection и безопасности.
- **"SQLAlchemy 2.0 & Alembic Documentation"** — полное руководство по асинхронной ORM, моделям данных и миграциям БД.
- **"Celery & Redis Documentation"** — настройка распределенных очередей задач, мониторинг через Flower и работа с брокерами.
- **"Docker & Compose Documentation"** — контейнеризация приложений, мульти-стейдж сборки и оркестрация локального окружения.
- **"MLflow & DVC Documentation"** — инструменты для версионирования моделей, данных и трекинга экспериментов.
- **"Prometheus & Grafana Documentation"** — сбор метрик, построение дашбордов и настройка алертов (Observability).
- **"Stripe & YooKassa API Documentation"** — интеграция платежных шлюзов, работа с вебхуками и рекуррентными платежами.

---

## Вспомогательная литература по модулям

### 1. Архитектура и системное проектирование
- **"Designing Data-Intensive Applications"** (Мартин Клеппманн) — фундаментальная книга по распределенным системам, базам данных и очередям.
- **"Designing Machine Learning Systems"** (Чи Понг Хуен) — системный подход к проектированию production-ready ML-сервисов и MLOps-пайплайнов.
- **"Building Microservices"** (Сэм Ньюмен) — принципы создания микросервисной архитектуры и сравнение с монолитом.
- **"Architecture Patterns with Python"** (Гарри Персиваль) — паттерны Repository, Unit of Work и CQRS в контексте Python-разработки.
- **"Hidden Technical Debt in Machine Learning Systems"** (Sculley et al.) — классическая статья о проблемах жизненного цикла ML в продакшене.

### 2. Веб-разработка и асинхронность на Python
- **"asyncio: We Did It Wrong"** (Юрий Селиванов) — глубокое понимание работы асинхронности в Python.
- **"Pydantic Documentation"** — валидация данных, управление настройками (Settings) и производительность.
- **"Uvicorn & Starlette Documentation"** — низкоуровневые основы ASGI-фреймворков и серверов.

### 3. Базы данных и хранение данных
- **"PostgreSQL High Performance"** (Грегори Смит) — оптимизация запросов, индексы и глубокая настройка PostgreSQL.
- **"Essential SQLAlchemy"** (Рик Коупленд) — практические паттерны работы с ORM и Core составляющими библиотеки.
- **"asyncpg Documentation"** — работа с максимально производительным асинхронным драйвером для PostgreSQL.

### 4. Асинхронные задачи и очереди
- **"Celery in Action"** (А. Голомазов) — практическое руководство по построению сложных цепочек задач (canvases, chords).
- **"Redis Documentation"** — использование Redis не только как брокера, но и как кэша и хранилища состояний.

### 5. Безопасность и аутентификация
- **"JWT Handbook"** (Auth0) — стандарты токенов, стратегии refresh/access и OAuth2 Flow.
- **"Web Application Hacker's Handbook"** (Дафидд Статтард) — практическое руководство по защите от SQLi, XSS и CSRF атак.
- **"OWASP Top 10"** — актуальный список критических угроз безопасности веб-приложений.

### 6. Тестирование, UI и CI/CD
- **"Python Testing with pytest"** (Брайан Оккен) — эффективное написание тестов, использование фикстур и моков.
- **"Streamlit Documentation"** — создание быстрых интерфейсов для ML-моделей и управление состоянием сессии.
- **"GitHub Actions Documentation"** — автоматизация CI/CD пайплайнов для тестирования и деплоя в Docker.

### 7. Мониторинг и SRE
- **"Site Reliability Engineering"** (Google) — принципы надежности, мониторинга, обработки инцидентов и алертинга.
- **"Observability Engineering"** (Charity Majors) — логирование (structlog), метрики и распределенный трейсинг (OpenTelemetry).
- **"Caddy & Traefik Documentation"** — современные reverse-proxy серверы с автоматическим SSL.

### 8. Продукт и бизнес-логика
- **"The Lean Startup"** (Эрик Рис) — методология валидации идей и продуктовой разработки.
- **"The SaaS Playbook"** (Роб Уоллинг) — финансовые метрики (CAC, LTV, churn) и модели монетизации.
- **"Inspired"** (Марти Каган) — создание технологических продуктов, которые любят пользователи.

---

## Сводная таблица технологического стека

| Категория          | Основной инструмент     | Рекомендуемый ресурс                    |
| ------------------ | ----------------------- | --------------------------------------- |
| **API Framework**  | FastAPI                 | Официальная документация (tiangolo.com) |
| **Task Queue**     | Celery + Redis          | "Celery in Action" + Flower docs        |
| **Database / ORM** | PostgreSQL + SQLAlchemy | SQLAlchemy 2.0 Docs + Alembic           |
| **Infrastructure** | Docker + Compose        | "The Docker Book" (J. Turnbull)         |
| **MLOps**          | MLflow / DVC            | MLflow Tracking Guide                   |
| **Monitoring**     | Prometheus + Grafana    | "Prometheus: Up & Running"              |
| **Frontend/UI**    | Streamlit               | Streamlit Gallery & Components          |
| **Testing**        | pytest                  | "Python Testing with pytest"            |

---

## Рекомендуемые онлайн-ресурсы

- **TestDriven.io** — продвинутые курсы по Full Stack FastAPI, Celery и Docker.
- **RealPython.com** — глубокие статьи по асинхронности и лучшим практикам Python.
- **DeepLearning.AI (Coursera)** — специализация MLOps (MLflow, CI/CD для ML).
- **System Design Primer** (GitHub) — база по архитектуре высоконагруженных систем.
