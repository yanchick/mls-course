---
title: Глава 19. Деплой CI CD, VPS, бэкапы и масштабирование
---


# Глава 19. Деплой: CI/CD, VPS, бэкапы и масштабирование

> *«Продукт, который не открывается по ссылке, — это репозиторий. Деплой — момент, когда код становится обязательством: у него появляются пользователи, простой и ответственность.»*
>
> До этой главы SentimentApp работал на твоей машине. В этой главе он переедет на VPS с доменом и HTTPS, соберётся в CI, прогонит тесты, запушит образ в registry и обновится одной командой. Мы настроим миграции до старта трафика, бэкапы, которые проверяются восстановлением, и масштабирование воркеров — без преждевременного Kubernetes.

**В этой главе:**

- построишь CI/CD-пайплайн: lint → test → build → push → deploy;
- подготовишь VPS: firewall, non-root пользователь, SSH-ключи;
- поставишь Caddy с автоматическим SSL и разберёшься, зачем нужен reverse proxy;
- соберёшь `docker-compose.prod.yml` без проброшенных наружу БД и Redis;
- запустишь миграции Alembic в `entrypoint.sh` до старта API;
- настроишь `pg_dump` в объектное хранилище и проверку восстановления;
- научишься масштабировать воркеры и поймёшь, когда пора менять архитектуру, а не количество реплик.

## 19.1. CI/CD

**CI** (Continuous Integration) — автоматическая проверка каждого изменения: линтер, типы, тесты, сборка. **CD** (Continuous Delivery/Deployment) — автоматическая доставка прошедшего проверку артефакта на сервер. Смысл не в «модности», а в том, что человек не выполняет деплой по памяти: последовательность шагов записана и воспроизводима.

Пайплайн SentimentApp состоит из пяти стадий. Первые три быстрые и дешёвые, четвёртая — сборка образа, пятая — собственно деплой. Если упало на lint, нет смысла собирать образ; если упал тест, нет смысла деплоить. Это экономит и минуты CI, и нервы.

```mermaid
flowchart LR
    A["git push / PR"] --> B["lint<br/>ruff, mypy"]
    B --> C["test<br/>pytest + Postgres + Redis"]
    C --> D["build<br/>multi-stage image"]
    D --> E["push<br/>GHCR :sha"]
    E --> F["deploy<br/>ssh + compose pull"]
    F --> G["migrate<br/>alembic upgrade"]
    G --> H["health check<br/>/health"]
    H -->|"ok"| I["трафик на новую версию"]
    H -->|"fail"| J["откат на предыдущий тег"]
    B -->|"fail"| K["CI красный, деплой запрещён"]
    C -->|"fail"| K
    style K fill:#f9d5d5,stroke:#b33
    style I fill:#d7eed7,stroke:#2e7d32
    style J fill:#fdebc8,stroke:#b8860b
```

**Рис. 19.1.** Пять стадий от коммита до трафика. На рисунке 19.1 видно, что деплой — не одна команда, а последовательность с воротами: каждая стадия может остановить пайплайн. Откат — тоже часть пайплайна, а не ручная операция «в панике».

```yaml
# .github/workflows/deploy.yml
name: deploy

on:
  push:
    branches: [main]
    tags: ["v*"]
  pull_request:
    branches: [main]

concurrency:
  group: deploy-${{ github.ref }}
  cancel-in-progress: true

env:
  REGISTRY: ghcr.io/${{ github.repository }}

jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
          cache: poetry
      - run: pip install poetry==1.8.3
      - run: poetry install --no-root
      - run: poetry run ruff check .
      - run: poetry run mypy app workers ml

  test:
    runs-on: ubuntu-latest
    needs: lint
    services:
      postgres:
        image: postgres:16
        env:
          POSTGRES_USER: sentiment
          POSTGRES_PASSWORD: sentiment
          POSTGRES_DB: sentiment_test
        ports: ["5432:5432"]
        options: >-
          --health-cmd "pg_isready -U sentiment"
          --health-interval 5s --health-timeout 3s --health-retries 10
      redis:
        image: redis:7
        ports: ["6379:6379"]
        options: >-
          --health-cmd "redis-cli ping"
          --health-interval 5s --health-timeout 3s --health-retries 10
    env:
      DATABASE_URL: postgresql+asyncpg://sentiment:sentiment@localhost:5432/sentiment_test
      TEST_DATABASE_URL: postgresql+asyncpg://sentiment:sentiment@localhost:5432/sentiment_test
      REDIS_URL: redis://localhost:6379/0
      JWT_SECRET: ci-only-secret
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
          cache: poetry
      - run: pip install poetry==1.8.3
      - run: poetry install --no-root
      - run: poetry run pytest -q --cov=app --cov=workers --cov-fail-under=70
      - run: pip install pip-audit
      - run: pip-audit || true

  build:
    runs-on: ubuntu-latest
    needs: test
    strategy:
      matrix:
        include:
          - image: sentiment-api
            dockerfile: Dockerfile.fastapi
          - image: sentiment-worker
            dockerfile: Dockerfile.celery
          - image: sentiment-dashboard
            dockerfile: Dockerfile.dashboard
    permissions:
      contents: read
      packages: write
    steps:
      - uses: actions/checkout@v4
      - uses: docker/setup-buildx-action@v3
      - uses: docker/login-action@v3
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}
      - uses: docker/build-push-action@v6
        with:
          context: .
          file: ${{ matrix.dockerfile }}
          push: ${{ github.event_name != 'pull_request' }}
          tags: |
            ${{ env.REGISTRY }}/${{ matrix.image }}:${{ github.sha }}
            ${{ env.REGISTRY }}/${{ matrix.image }}:latest
          cache-from: type=gha,scope=${{ matrix.image }}
          cache-to: type=gha,mode=max,scope=${{ matrix.image }}

  deploy:
    runs-on: ubuntu-latest
    needs: build
    if: github.ref == 'refs/heads/main' || startsWith(github.ref, 'refs/tags/v')
    environment: production
    steps:
      - name: Deploy over SSH
        uses: appleboy/ssh-action@v1.0.3
        with:
          host: ${{ secrets.VPS_HOST }}
          username: deploy
          key: ${{ secrets.VPS_SSH_KEY }}
          script: |
            set -euo pipefail
            cd /srv/sentiment
            echo "${{ secrets.GHCR_TOKEN }}" | docker login ghcr.io -u ${{ github.actor }} --password-stdin
            export IMAGE_TAG=${{ github.sha }}
            docker compose -f docker-compose.prod.yml pull api worker beat dashboard
            docker compose -f docker-compose.prod.yml run --rm api migrate
            docker compose -f docker-compose.prod.yml up -d --remove-orphans
            curl -fsS --retry 10 --retry-delay 3 https://api.sentiment.example/health
```

**Листинг 19.1.** `.github/workflows/deploy.yml`. Разберём решения, а не синтаксис. `concurrency` отменяет предыдущий прогон на той же ветке: два одновременных деплоя — гарантированный конфликт миграций. `needs` выстраивает цепочку, а `if` у деплоя не даёт выкатывать pull request в прод. `permissions.packages: write` — минимум для пуша в GHCR; без явного блока токен получит больше прав, чем нужно. В `deploy` образ тянется по `github.sha`, а не `latest` — это позволяет откатиться на конкретный коммит одной переменной.

`pip-audit || true` — сознательный компромисс: уязвимость в транзитивной зависимости не должна блокировать хотфикс. Но `|| true` означает, что отчёт надо смотреть; в зрелой команде он превращается в отдельный job с порогом по severity. Для MVP главное — что отчёт вообще есть.

Про секреты: `VPS_HOST`, `VPS_SSH_KEY`, `GHCR_TOKEN` живут в Settings → Secrets and variables → Actions. Ключ — отдельный, только для деплоя, а не твой личный: его можно отозвать, не теряя доступ. `environment: production` позволяет повесить на деплой ручное подтверждение — полезно, когда над проектом больше одного человека.

## 19.2. Сервер

Для SentimentApp хватает VPS на 2 CPU и 4 ГБ памяти: API + воркер + PostgreSQL + Redis + Caddy. Модель на 300 МБ, база на старте — мегабайты. Это не «мало», это ровно столько, сколько нужно MVP; вертикальное масштабирование до 4 CPU/8 ГБ откладывается до первых сотен пользователей.

Первые полчаса на новом сервере — самые важные. Порядок:

```bash
# 1. обновление и базовые пакеты
sudo apt update && sudo apt upgrade -y
sudo apt install -y fail2ban ufw curl git postgresql-client awscli

# 2. отдельный пользователь для деплоя
sudo adduser --disabled-password --gecos "" deploy
sudo usermod -aG docker deploy            # после установки Docker
sudo mkdir -p /home/deploy/.ssh && sudo chmod 700 /home/deploy/.ssh

# 3. SSH-ключ деплоя (публичную часть кладём на сервер)
echo "ssh-ed25519 AAAA... deploy@github" | sudo tee /home/deploy/.ssh/authorized_keys
sudo chown -R deploy:deploy /home/deploy/.ssh
sudo chmod 600 /home/deploy/.ssh/authorized_keys

# 4. запрет root-логина и паролей
sudo sed -i 's/^#\?PermitRootLogin.*/PermitRootLogin no/' /etc/ssh/sshd_config
sudo sed -i 's/^#\?PasswordAuthentication.*/PasswordAuthentication no/' /etc/ssh/sshd_config
sudo systemctl restart ssh

# 5. firewall: только SSH, HTTP, HTTPS
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow 22/tcp
sudo ufw allow 80,443/tcp
sudo ufw --force enable

# 6. Docker и compose plugin
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker deploy
```

**Листинг 19.2.** Подготовка VPS. `PermitRootLogin no` и `PasswordAuthentication no` — два изменения, которые отсекают большинство автоматических атак: боты перебирают root и пароли, а по ключу их перебор бессмыслен. `ufw` по умолчанию закрывает всё, кроме 22/80/443; PostgreSQL и Redis не должны быть видны снаружи — и в prod-compose мы даже не будем публиковать их порты. `fail2ban` добавляет ещё один слой против SSH-брутфорса.

Проверь себя: почему деплой-пользователь не root? Потому что компрометация CI-ключа не должна давать root на сервере. `deploy` состоит в группе `docker` — это фактически root-эквивалент (Docker монтирует хостовую ФС), поэтому ключ деплоя хранится только в GitHub Secrets, а не на ноутбуке каждого разработчика.

Каталог приложения — `/srv/sentiment`: там лежат `docker-compose.prod.yml`, `.env` (права `600`, владелец `deploy`), `Caddyfile` и каталог `backups/` (локальная копия перед отправкой в объектное хранилище). Код туда не копируется: код живёт в образе, а compose только ссылается на тег.

## 19.3. Обратный прокси и SSL

**Reverse proxy** (обратный прокси) стоит между интернетом и приложением: принимает TLS, выбирает, куда проксировать запрос, добавляет заголовки, ограничивает размер тела, отдаёт статику. В SentimentApp он решает четыре задачи: HTTPS, единый домен для API и дашборда, реальный IP клиента для rate limiting (глава 18) и базовая защита от больших тел.

| Критерий | Caddy | Traefik |
|---|---|---|
| SSL | автоматически, из коробки | через ACME-конфиг |
| Конфиг | короткий `Caddyfile` | YAML/CRD, больше возможностей |
| Динамические сервисы | вручную | авто-обнаружение (Docker labels) |
| Порог входа | низкий | средний |
| Когда выбирать | один сервер, MVP | много сервисов, k8s |

**Таблица 19.1.** Caddy против Traefik. Для одного VPS и пяти контейнеров Caddy выигрывает по простоте: две строки — и сертификат получен и продлевается сам. Traefik окупается, когда сервисов десятки и они появляются динамически; в MVP это преждевременная сложность.

```text
# Caddyfile
{
    email ops@sentiment.example
    admin off
}

api.sentiment.example {
    encode gzip zstd

    @health path /health
    handle @health {
        reverse_proxy api:8000
    }

    handle /api/* {
        reverse_proxy api:8000
        header Content-Security-Policy "default-src 'none'; frame-ancestors 'none'"
    }

    handle /billing/* {
        reverse_proxy api:8000
    }

    handle /auth/* {
        reverse_proxy api:8000
    }

    handle /docs* {
        reverse_proxy api:8000
    }

    handle /redoc* {
        reverse_proxy api:8000
    }

    handle /openapi.json {
        reverse_proxy api:8000
    }

    handle {
        reverse_proxy dashboard:8501
    }

    header {
        Strict-Transport-Security "max-age=31536000; includeSubDomains"
        X-Content-Type-Options "nosniff"
        X-Frame-Options "DENY"
        Referrer-Policy "strict-origin-when-cross-origin"
        -Server
    }

    request_body {
        max_size 10MB
    }

    log {
        output file /var/log/caddy/access.log
        format json
    }
}
```

**Листинг 19.3.** `Caddyfile`. Caddy сам получает сертификат Let's Encrypt и продлевает его — ручной `certbot` и cron не нужны. Пути `/api/*`, `/billing/*`, `/auth/*`, `/docs*` и `/openapi.json` уходят в FastAPI, всё остальное — в Streamlit: так дашборд и API живут на одном origin, и CORS из главы 18 становится не нужен (список origin можно оставить только для локальной разработки). `request_body max_size 10MB` — защита от «CSV на гигабайт» на уровне края, до того как тело дойдёт до Python. `header` добавляет HSTS и базовые security-заголовки; `-Server` убирает версию Caddy из ответов. Строгий CSP стоит только на `/api/*`, где ответы — JSON: Streamlit требует inline-скриптов и websocket, и политика `default-src 'self'` сломала бы дашборд. Для интерфейса CSP настраивается отдельно, после того как собраны реальные нарушения в report-only режиме.

Реальный IP клиента Caddy передаёт в `X-Forwarded-For` автоматически. Чтобы slowapi видел его, а не адрес прокси, в настройках приложения нужно доверять прокси:

```python
# app/core/rate_limit.py — доверие прокси
from slowapi.util import get_remote_address

def client_ip(request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return get_remote_address(request)
```

**Листинг 19.4.** IP за прокси. Замени `get_remote_address` в `rate_key` (глава 18) на `client_ip` — иначе лимит считает по адресу Caddy и все пользователи делят одну квоту. Брать первый адрес из `X-Forwarded-For` можно только потому, что запрос пришёл от нашего Caddy, а не напрямую от клиента: порт API не опубликован наружу (раздел 19.4). Если бы API был доступен напрямую, заголовок можно подделать, и лимит обходился бы сменой строки.

## 19.4. Продакшен-compose

Продакшен-compose отличается от локального не «парой строк», а тем, что в нём нет ничего для удобства разработчика: исходники не монтируются, порты БД закрыты, `--reload` выключен, образы берутся из registry по тегу. На сервере в `.env` лежат `PG_PASSWORD`, `GITHUB_REPOSITORY`, `JWT_SECRET`, ключи ЮKassa и SMTP; `IMAGE_TAG` экспортирует деплой-скрипт из `github.sha`. Тег — единственное, что меняется между релизами, поэтому откат — это `IMAGE_TAG=<старый sha>` и `up -d`.

```yaml
# docker-compose.prod.yml
name: sentiment

services:
  postgres:
    image: postgres:16
    restart: unless-stopped
    environment:
      POSTGRES_USER: sentiment
      POSTGRES_PASSWORD: ${PG_PASSWORD}
      POSTGRES_DB: sentiment
    volumes:
      - pgdata:/var/lib/postgresql/data
      - ./backups:/backups
    ports:
      - "127.0.0.1:5432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U sentiment -d sentiment"]
      interval: 10s
      timeout: 5s
      retries: 10
    deploy:
      resources:
        limits:
          memory: 1g

  redis:
    image: redis:7
    restart: unless-stopped
    command: ["redis-server", "--appendonly", "yes", "--maxmemory", "256mb",
              "--maxmemory-policy", "noeviction"]
    volumes:
      - redisdata:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s
      timeout: 5s
      retries: 10

  api:
    image: ghcr.io/${GITHUB_REPOSITORY}/sentiment-api:${IMAGE_TAG}
    restart: unless-stopped
    env_file: .env
    environment:
      DATABASE_URL: postgresql+asyncpg://sentiment:${PG_PASSWORD}@postgres:5432/sentiment
      REDIS_URL: redis://redis:6379/0
      DEBUG: "false"
    depends_on:
      postgres: {condition: service_healthy}
      redis: {condition: service_healthy}
    expose: ["8000"]
    entrypoint: ["/app/entrypoint.sh"]
    command: ["serve"]
    healthcheck:
      test: ["CMD", "curl", "-fsS", "http://localhost:8000/health"]
      interval: 15s
      timeout: 5s
      retries: 5
      start_period: 30s

  worker:
    image: ghcr.io/${GITHUB_REPOSITORY}/sentiment-worker:${IMAGE_TAG}
    restart: unless-stopped
    env_file: .env
    environment:
      DATABASE_URL: postgresql+psycopg://sentiment:${PG_PASSWORD}@postgres:5432/sentiment
      CELERY_BACKEND_URL: postgresql+psycopg://sentiment:${PG_PASSWORD}@postgres:5432/sentiment
      REDIS_URL: redis://redis:6379/0
    depends_on:
      postgres: {condition: service_healthy}
      redis: {condition: service_healthy}
    command: ["celery", "-A", "workers.celery_app.celery_app", "worker",
              "--loglevel=INFO", "--concurrency=2", "-Q", "ml"]

  beat:
    image: ghcr.io/${GITHUB_REPOSITORY}/sentiment-worker:${IMAGE_TAG}
    restart: unless-stopped
    env_file: .env
    environment:
      DATABASE_URL: postgresql+psycopg://sentiment:${PG_PASSWORD}@postgres:5432/sentiment
      CELERY_BACKEND_URL: postgresql+psycopg://sentiment:${PG_PASSWORD}@postgres:5432/sentiment
      REDIS_URL: redis://redis:6379/0
    depends_on:
      postgres: {condition: service_healthy}
      redis: {condition: service_healthy}
    command: ["celery", "-A", "workers.celery_app.celery_app", "beat", "--loglevel=INFO"]

  dashboard:
    image: ghcr.io/${GITHUB_REPOSITORY}/sentiment-dashboard:${IMAGE_TAG}
    restart: unless-stopped
    environment:
      API_URL: http://api:8000
    expose: ["8501"]
    depends_on:
      api: {condition: service_healthy}

  caddy:
    image: caddy:2.8
    restart: unless-stopped
    ports: ["80:80", "443:443"]
    volumes:
      - ./Caddyfile:/etc/caddy/Caddyfile:ro
      - caddydata:/data
      - caddyconfig:/config
    depends_on:
      api: {condition: service_healthy}

  prometheus:
    image: prom/prometheus:v2.54.1
    restart: unless-stopped
    volumes:
      - ./ops/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./ops/alerts.yml:/etc/prometheus/alerts.yml:ro
      - promdata:/prometheus
    expose: ["9090"]

  grafana:
    image: grafana/grafana:11.1.0
    restart: unless-stopped
    environment:
      GF_SECURITY_ADMIN_PASSWORD__FILE: /run/secrets/grafana_password
    ports:
      - "127.0.0.1:3000:3000"
    volumes:
      - grafanadata:/var/lib/grafana
      - ./ops/grafana/provisioning:/etc/grafana/provisioning:ro
    secrets: [grafana_password]

volumes:
  pgdata:
  redisdata:
  promdata:
  grafanadata:
  caddydata:
  caddyconfig:

secrets:
  grafana_password:
    file: ./secrets/grafana_password
```

**Листинг 19.5.** `docker-compose.prod.yml`. Ключевые отличия от dev. **`image:` вместо `build:`** — на сервере ничего не собирается, только тянется готовый артефакт. **`expose` вместо `ports`** у API и Prometheus: они видны только внутри сети, наружу смотрит Caddy. **PostgreSQL** слушает `127.0.0.1:5432` — не интернет, а петлевой интерфейс: это нужно, чтобы бэкап с хоста мог подключиться, и при этом база недоступна снаружи. **`restart: unless-stopped`** — контейнер поднимается после падения и перезагрузки сервера. **`deploy.resources.limits`** — PostgreSQL не съест всю память и не убьёт воркер OOM-killer'ом. **Пароль БД** приходит из `.env` с правами `600` (владелец `deploy`): для одиночного VPS это разумный компромисс, а `POSTGRES_PASSWORD_FILE` — следующий шаг, если рядом с сервером появляются другие люди. **Grafana** слушает только `127.0.0.1:3000`; дашборды смотрят через SSH-туннель, а не через публичный URL.

Два образа — `sentiment-api` и `sentiment-worker` — собираются из разных Dockerfile (глава 16) и пушатся с одним тегом `github.sha`. Это чуть больше работы в CI, зато воркер не тащит uvicorn, а API — `libgomp1`; и невозможно задеплоить версии, которые разошлись. `beat` использует образ воркера: ему нужны те же зависимости Celery и код задач.

### entrypoint.sh и миграции

Миграции до старта трафика — правило, а не рекомендация. Если API поднимется раньше, чем схема обновится, он начнёт падать на отсутствующих колонках; если миграция упадёт, лучше не запускать API вовсе.

```bash
#!/usr/bin/env bash
# entrypoint.sh
set -euo pipefail

CMD="${1:-serve}"

case "$CMD" in
  migrate)
    echo "running migrations..."
    alembic upgrade head
    ;;
  serve)
    echo "running migrations before serving..."
    alembic upgrade head
    exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2
    ;;
  *)
    exec "$@"
    ;;
esac
```

**Листинг 19.6.** `entrypoint.sh`. `set -euo pipefail` — если миграция упала, скрипт завершится с ошибкой, контейнер не запустится, healthcheck не пройдёт, деплой остановится. `exec` обязателен: без него PID 1 — это bash, и SIGTERM от `docker stop` не дойдёт до uvicorn; контейнер будет убит через 10 секунд, оборвав запросы. `alembic upgrade head` идемпотентен: повторный запуск ничего не делает, поэтому можно спокойно деплоить несколько реплик (миграции при этом должны быть совместимы с параллельным запуском — избегай долгих `ALTER TABLE ... LOCK`).

Скрипт нужно положить в образ API — добавь в `Dockerfile.fastapi` две строки рядом с копированием кода:

```dockerfile
COPY entrypoint.sh /app/entrypoint.sh
RUN chmod +x /app/entrypoint.sh
```

**Листинг 19.7.** Дополнение к `Dockerfile.fastapi`. Без `chmod +x` compose упадёт с `permission denied` при старте. Воркер и beat этот файл не используют: их команды прописаны в compose явно, а миграции — забота API-контейнера.

> [!warning] Типичные ошибки
> **1. Деплой без миграций.** Симптом: новая версия API падает с `UndefinedColumn`; в логах — ошибки на каждом запросе. Причина: образ обновили, схему — нет. Лекарство: `alembic upgrade head` в entrypoint до `exec uvicorn`.
> **2. Долгая миграция под трафиком.** Симптом: деплой «завис», API отвечает 504. Причина: `ALTER TABLE` с блокировкой на миллионе строк. Лекарство: миграции, совместимые с предыдущей версией (добавить nullable-колонку, заполнить батчами, потом сделать NOT NULL), и вынос тяжёлых операций в отдельный шаг.
> **3. `docker compose up` без `pull`.** Симптом: на сервере остался старый образ, потому что тег `latest` не обновился локально. Лекарство: всегда `pull` перед `up`, тег — `github.sha`, а не `latest`.
> **4. Проброшенный наружу PostgreSQL.** Симптом: в логах базы — попытки входа с чужих IP, через день — шифровальщик. Лекарство: `expose` вместо `ports`, firewall, пароль только из secrets.

```mermaid
sequenceDiagram
    autonumber
    participant Dev as "git push"
    participant CI as "GitHub Actions"
    participant Reg as "GHCR"
    participant Srv as "VPS"
    participant C as "Caddy"
    participant U as "Пользователь"

    Dev->>CI: push в main
    CI->>CI: lint + test (Postgres, Redis)
    CI->>CI: build image :sha
    CI->>Reg: push :sha и :latest
    CI->>Srv: ssh: pull + migrate + up -d
    Srv->>Reg: pull :sha
    Srv->>Srv: one-off migrate → alembic upgrade head
    Srv->>Srv: start api, worker, beat
    Srv-->>CI: health /health ok
    U->>C: https://api.sentiment.example
    C->>Srv: proxy → api:8000
```

**Рис. 19.2.** Путь деплоя. На рисунке 19.2 видно, что сервер не собирает код: он только тянет готовый образ и запускает его. Это разделение ответственности — главное, что даёт CI/CD: сборка происходит в чистом окружении, а прод получает ровно тот артефакт, который прошёл тесты.

## 19.5. Бэкапы

Данные — единственное, что нельзя пересобрать из git. Код восстановится из репозитория, образ — из registry, модель — из MLflow, а пользователей, платежи и историю задач — только из бэкапа. Поэтому бэкап — не «хорошая практика», а условие существования продукта.

Три правила:

1. **Бэкап вне того же диска.** `pg_dump` в `/srv/sentiment/backups` защищает от ошибки, но не от смерти VPS. Копия уезжает в объектное хранилище (Yandex Object Storage, S3, B2).
2. **Регулярно и автоматически.** Cron каждые 6 часов: RPO (сколько данных можно потерять) — до 6 часов. Для MVP это приемлемо; для биллинга можно чаще.
3. **Проверяется восстановлением.** Бэкап, который никто не восстанавливал, — это надежда, а не бэкап. Раз в месяц — восстановление в тестовую базу и сверка количества строк.

```bash
#!/usr/bin/env bash
# ops/backup.sh — запускается на хосте, не внутри контейнера
set -euo pipefail
cd "$(dirname "$0")/.."

# .env содержит PG_PASSWORD; не печатаем его
set -a
# shellcheck disable=SC1091
source .env
set +a

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
FILE="/srv/sentiment/backups/sentiment-${STAMP}.dump"
BUCKET="s3://sentiment-backups/postgres"

PGPASSWORD="${PG_PASSWORD}" pg_dump \
  -h 127.0.0.1 -U sentiment -d sentiment -Fc -f "$FILE"

# проверка, что дамп читается (клиент postgresql-client на хосте)
pg_restore --list "$FILE" > /dev/null

# отправка в объектное хранилище (awscli на хосте)
aws s3 cp "$FILE" "${BUCKET}/$(basename "$FILE")" --endpoint-url "$S3_ENDPOINT"

# локально храним 2 дня, в облаке — lifecycle rule на 30
find /srv/sentiment/backups -name 'sentiment-*.dump' -mtime +2 -delete

echo "backup ok: $FILE ($(du -h "$FILE" | cut -f1))"
```

**Листинг 19.8.** `ops/backup.sh`. Скрипт живёт на хосте, а не в контейнере PostgreSQL: в образе `postgres:16` нет ни `aws`, ни привычного `pg_restore`-окружения для проверки, а ставить туда лишние пакеты — увеличивать поверхность атаки. Поэтому на VPS стоят `postgresql-client` и `awscli` (листинг 19.2), а база доступна только на петлевом интерфейсе. `-Fc` — custom format: сжатый, восстанавливается выборочно (`pg_restore -t users`), в отличие от plain SQL. `pg_restore --list` — дешёвая проверка целостности: если файл битый, скрипт упадёт до отправки и алерт сработает. `aws s3 cp --endpoint-url` работает с любым S3-совместимым хранилищем. Ротация: локально два дня (чтобы быстро откатиться), в облаке — lifecycle rule на 30 дней.

```bash
# crontab -e для пользователя deploy
0 */6 * * * cd /srv/sentiment && ./ops/backup.sh >> /var/log/backup.log 2>&1
```

**Листинг 19.9.** Cron каждые шесть часов. Скрипт запускается от `deploy` и сам читает `.env`; лог пишется в файл, а не в stdout cron, — иначе ошибки бэкапа уходят в почту, которую никто не читает. Хорошая практика — добавить в скрипт отправку метрики `backup_last_success_timestamp` и алерт «бэкапа не было 8 часов» (глава 17).

```bash
# проверка восстановления — раз в месяц, руками
createdb -h localhost -U sentiment sentiment_restore_test
pg_restore -h localhost -U sentiment -d sentiment_restore_test /backups/latest.dump
psql -h localhost -U sentiment -d sentiment_restore_test -c \
  "SELECT count(*) FROM users; SELECT count(*) FROM payments;"
dropdb -h localhost -U sentiment sentiment_restore_test
```

**Листинг 19.10.** Учебное восстановление. Смысл не в командах, а в привычке: восстановление идёт в **отдельную** базу, чтобы не затереть прод, и сверяются контрольные числа. Если `payments` пустая или схема не та — бэкап бесполезен, и узнать об этом лучше сейчас, а не в день инцидента.

```mermaid
flowchart LR
    DB[("PostgreSQL")] -->|"pg_dump -Fc каждые 6ч"| F["/backups/*.dump"]
    F -->|"pg_restore --list"| V{"дамп читается?"}
    V -->|"нет"| AL["алерт: бэкап сломан"]
    V -->|"да"| S3["Object Storage<br/>lifecycle 30 дней"]
    S3 -->|"раз в месяц"| R["restore в test"]
    R -->|"сверка count"| OK["бэкап подтверждён"]
    style AL fill:#f9d5d5,stroke:#b33
    style OK fill:#d7eed7,stroke:#2e7d32
```

**Рис. 19.3.** Жизненный цикл бэкапа. На рисунке 19.3 видно, что проверка — не один шаг, а два: целостность файла сразу после дампа и восстановление раз в месяц. Первая ловит битый диск, вторая — несовместимость схемы и человеческую ошибку в самом скрипте.

> [!warning] Типичные ошибки
> **1. Бэкапы, которые никто не восстанавливал.** Симптом: в день аварии выясняется, что дампы пустые или без нужных таблиц. Причина: скрипт писал `pg_dump` без `-d`/с неверным пользователем, а ошибку никто не читал. Лекарство: `pg_restore --list` в скрипте + ежемесячное восстановление.
> **2. Бэкап на том же диске.** Симптом: сервер умер — вместе с ним и бэкапы. Лекарство: объектное хранилище в другом регионе.
> **3. Секреты в дампе.** Симптом: дамп утёк, а в нём `users.hashed_password` и `refresh_tokens`. Лекарство: шифрование бакета, ограниченный доступ, ротация refresh-токенов после инцидента.

## 19.6. Масштабирование

Масштабирование начинается не с Kubernetes, а с вопроса «что именно узкое место». У SentimentApp три кандидата: API (лёгкий, редко узкое место), воркеры (тяжёлый инференс — обычно узкое место) и PostgreSQL (общий ресурс, который нельзя просто «добавить»).

Воркеры масштабируются одной командой:

```bash
docker compose -f docker-compose.prod.yml up -d --scale worker=3
```

**Листинг 19.11.** Три воркера. Compose поднимет три контейнера, каждый со своей `--concurrency=2`, итого шесть процессов инференса. Важно: `worker` не должен иметь фиксированного `container_name`, иначе второй экземпляр не запустится; в листинге 19.5 его нет. Задача из Redis достанется одному из воркеров — конкуренция за сообщения безопасна.

Но у масштабирования есть потолок, который виден не сразу:

- **CPU.** Шесть процессов на 2 ядрах — это очередь из процессов, а не ускорение. Смотреть на `node_cpu` и на p95, а не на количество контейнеров.
- **Память.** Каждый воркер держит копию модели; при 4 ГБ и модели 300 МБ четыре воркера — уже 1.2 ГБ только на модели, плюс Python.
- **PostgreSQL connections.** Каждый процесс открывает пул; десять воркеров × пул 5 = 50 соединений. Дефолтный `max_connections=100` кончится быстрее, чем CPU.
- **Долгие задачи.** Если одна задача занимает 10 минут, масштабирование воркеров уменьшает очередь, но не время ожидания конкретного пользователя; тут нужны приоритеты или разбиение батча.

Когда масштабирования воркеров мало, наступает очередь архитектуры. Признаки: очередь не пустеет при добавлении реплик, база упирается в connections, инференс требует GPU, а API и воркер начали мешать друг другу релизами. Тогда — Strangler Fig из главы 2: сначала вынести воркер в отдельный сервис со своим деплоем (он уже отдельный образ и отдельная очередь), затем — биллинг, затем — всё остальное. Не наоборот.

```mermaid
flowchart TB
    subgraph S1["1 сервер: 2 CPU / 4 GB"]
        A1["api ×2"] --> W1["worker ×2<br/>concurrency 2"]
        W1 --> DB1[("postgres")]
        A1 --> DB1
    end
    subgraph S2["Вертикально: 4 CPU / 8 GB"]
        A2["api ×2"] --> W2["worker ×4<br/>concurrency 2"]
        W2 --> DB2[("postgres + pool")]
        A2 --> DB2
    end
    subgraph S3["Горизонтально: 2 сервера"]
        A3["api"] --> Q[("redis")]
        Q --> W3["worker ×4<br/>сервер A"]
        Q --> W4["worker ×4<br/>сервер B"]
        W3 --> DB3[("postgres<br/>managed")]
        W4 --> DB3
    end
    S1 -->|"CPU 90%, очередь растёт"| S2
    S2 -->|"connections, память, релизы"| S3
    style S1 fill:#eef2ff,stroke:#4338ca
    style S2 fill:#fdebc8,stroke:#b8860b
    style S3 fill:#d7eed7,stroke:#2e7d32
```

**Рис. 19.4.** Три шага масштабирования. На рисунке 19.4 видно, что переход к нескольким серверам — не «следующий размер», а смена архитектуры: Redis становится общим, база — управляемой, воркеры перестают делить процесс с API. Каждый шаг делается по измеренной причине, а не заранее.

## 19.7. Мониторинг сервера

Приложение мы наблюдаем с главы 17, но остаётся железо: диск, память, load average. `node_exporter` отдаёт метрики хоста, Prometheus их скрейпит, Grafana рисует, алерты срабатывают на пороги.

```yaml
# docker-compose.prod.yml — дополнение
  node-exporter:
    image: prom/node-exporter:v1.8.2
    restart: unless-stopped
    pid: host
    volumes:
      - /proc:/host/proc:ro
      - /sys:/host/sys:ro
      - /:/rootfs:ro
    command:
      - "--path.procfs=/host/proc"
      - "--path.sysfs=/host/sys"
      - "--path.rootfs=/rootfs"
    expose: ["9100"]
```

**Листинг 19.12.** `node-exporter`. `pid: host` и монтирование `/proc`, `/sys`, `/` нужны, чтобы контейнер видел метрики хоста, а не свои собственные. Порты не публикуются: Prometheus ходит внутри сети compose.

Минимальные алерты по железу: диск > 85% (бэкапы и логи растут быстро), память > 90% пять минут (риск OOM-killer, который убьёт воркер), load average > числа ядер десять минут. Всё это — в `ops/alerts.yml` рядом с бизнес-правилами из главы 17.

Проверь себя: зачем миграции до старта API? Чтобы новая версия не работала со старой схемой; если миграция упала, API лучше не запускать. Чем Caddy удобен для SSL? Автоматически получает и продлевает сертификаты, не требуя cron и ручных конфигов. Когда масштабировать воркеров? Когда очередь устойчиво растёт, а CPU и память не насыщены; если насыщены — сначала вертикально, потом архитектура.

> [!tip] Попробуй сам
> Прогони полный сценарий на своём сервере: открой домен, зарегистрируйся, оплати пакет тестовой картой, загрузи CSV на 100 строк, дождись результата в дашборде, скачай его. Затем останови воркер (`docker compose stop worker`), отправь задачу и посмотри, что покажет дашборд и что — `ml_queue_depth`. Подними воркер и убедись, что задача доехала. Это не тест кода, а тест эксплуатации: именно так выглядит первый реальный инцидент.

## Резюме

- Построили CI/CD из пяти стадий: lint, test с Postgres и Redis, build, push в GHCR, deploy по SSH.
- Подготовили VPS: non-root пользователь, SSH только по ключу, firewall 22/80/443, fail2ban.
- Поставили Caddy с автоматическим SSL, единым доменом для API и дашборда и лимитом тела запроса.
- Собрали `docker-compose.prod.yml`: образы из registry, `expose` вместо `ports`, secrets, лимиты памяти, healthcheck.
- Настроили миграции в `entrypoint.sh` до старта трафика и `exec` для корректного SIGTERM.
- Сделали бэкапы `pg_dump -Fc` каждые 6 часов в объектное хранилище с проверкой и ежемесячным восстановлением.
- Разобрали три шага масштабирования: реплики воркеров, вертикальный рост, переход к нескольким серверам.
- Добавили `node-exporter` и алерты на диск, память и load average.

> [!info] Состояние репозитория
> - **Создано:** `.github/workflows/deploy.yml`, `docker-compose.prod.yml`, `Caddyfile`, `entrypoint.sh`, `ops/backup.sh`, `ops/node-exporter` (в compose).
> - **Дополнено:** `Dockerfile.fastapi` (entrypoint), `app/core/rate_limit.py` (`client_ip` за прокси), `ops/prometheus.yml` (джоба node), `ops/alerts.yml` (диск/память/load).
> - **Инфраструктура:** `/srv/sentiment` на VPS, `deploy` в группе docker, `.env` с правами `600` для БД и JWT, secret для Grafana, GHCR с тегом `github.sha`, cron бэкапа каждые 6 часов.
> - **Наследует:** multi-stage образы из главы 16, метрики и алерты из главы 17, CORS и лимиты из главы 18, миграции из главы 8, healthcheck из главы 3.
> - **Дальше по нити:** в главе 20 сервис в интернете станет продуктом: юнит-экономика, лендинг, пятиминутное демо и финальный чек-лист.

## Что дальше

Техника готова: сервис доступен по HTTPS, обновляется из CI, переживает падение контейнера и потерю диска. Осталось превратить его в продукт — упаковать, посчитать экономику и показать. Этим займётся последняя глава.
