---
marp: true
html: true
size: "4:3"
paginate: true
math: katex
footer: "Лекция 10 · Продакшен-деплой и масштабирование · ИТМО"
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
  section.outline ol { columns: 2; column-gap: 60px; font-size: 0.95em; }
  section.outline ol li { margin-bottom: 6px; }
  footer {
    color: var(--beamer-blue);
    font-size: 16px;
  }

---


<!-- _class: lead -->

# Практикум по разработке ML-сервисов
## Лекция 10. Продакшен-деплой и масштабирование

Ян · ИТМО
Неделя 11 · Модуль М10

---

<!-- _class: outline -->

## План лекции

1. CI/CD целиком: build → push → deploy
2. VPS: Yandex Cloud, firewall, non-root
3. Reverse proxy: Caddy и авто-HTTPS
4. Прод-compose: отличия от локального
5. Масштабирование: воркеры и connection budget
6. Бэкапы: pg_dump → Object Storage
7. Миграции на проде
8. Первый деплой: чек-лист и инциденты
9. Агент + ревью
10. Практика 10: деплой

---

## Где мы на карте курса

| Неделя | Модуль | Артефакт | Статус |
|:-:|:-:|---|:-:|
| 9–10 | М8–М9 | контейнеры, CI, мониторинг | сдан |
| **11** | **М10 · деплой** | **публичный URL с HTTPS** | **сегодня** |
| 12–14 | — | интеграция и защита | финиш |

<div class="alert">М10 — «финальная миля»: сценарий «регистрация → пополнение → ML → результат» начинает работать <strong>в интернете</strong>, а не на ноутбуке.</div>

---

## Спека модуля М10

<div class="block">
  <div class="title">Spec: М10 — деплой</div>
  <div class="body">CI/CD-пайплайн · сервер и firewall · reverse proxy + HTTPS · бэкапы с проверкой восстановления · edge cases (зависший деплой, откат, потеря данных) · acceptance criteria</div>
</div>

---

<!-- _class: lead -->

# Часть 1
## CI/CD целиком

---

## Путь от коммита до сервера

![CI/CD](tikz/ci-cd.svg)

Один sha сквозь все стадии: что протестировано — то и деплоится.

---

## GitHub Secrets: что туда кладём

| Secret | Назначение |
|---|---|
| REGISTRY\_TOKEN | push образов |
| SSH\_KEY | деплой на сервер |
| YK\_WEBHOOK\_SECRET | прод-ключ шлюза |

Секреты не попадают в логи CI: маскировка встроена. Проверка: `echo $SECRET` в логе — значение замаскировано.


---

## Ручной деплой vs деплой из CI

<div class="cols">
<div>

**Ручной (старт)**
- ssh → pull → up
- быстрее настроить
- зависит от дисциплины

</div>
<div>

**Из CI (растяжение)**
- workflow деплоит после зелёных тестов
- нет «забыл запустить deploy.sh»
- SSH-ключ в Secrets

</div>
</div>

Начинаем ручным скриптом

---

## Что такое «работающий деплой» для рубрики

| Требование рубрики | Как закрыто |
|---|:-:|
| сервис запускается одной командой | deploy.sh + README |
| мониторинг есть | М9 смотрит на прод |
| откат | тот же скрипт, другой тег |
| бэкапы | таймер + restore |

Деплой — прямое доказательство каждого пункта финальной рубрики.
; автоматизация — один шаг дальше по тому же пути.

---

## Идёмпотентный деплой: idempotency повторов

```bash
docker pull ...           # тянет только новое
docker compose up -d      # меняет только отличившееся
curl -f /health           # проверяет результат
```

Деплой-скрипт можно запускать дважды: второй — no-op. Это свойство «одинаковых команд» (М5-паттерн) на уровне инфраструктуры.



---

## Реестр образов

```bash
docker build -t cr.yandex/mlsvc-api:${SHA} .
docker push cr.yandex/mlsvc-api:${SHA}
```

- тег = git-sha или версия — никогда «latest» (М8)
- на сервере: `docker pull` именно этого тега
- откат = деплой предыдущего тега

---

## Деплой-скрипт: минимум

```bash
#!/bin/bash
# deploy.sh
ssh deploy@server << 'EOF'
  docker pull cr.yandex/mlsvc-api:${SHA}
  docker compose up -d --remove-orphans
  docker compose ps
  curl -f https://mlsvc.ru/health
EOF
```

- миграции — в entrypoint контейнера (М8)
- healthcheck после старта — деплой «не удался» виден сразу

---

## Полный deploy.sh: скелет

```bash
#!/bin/bash
set -e
ssh deploy@server "cd /opt/mlsvc && docker compose pull && docker compose up -d"
sleep 10
curl -f https://mlsvc.ru/health || echo "ROLLBACK NEEDED"
```

- set -e: упало = стоп
- health не прошёл → ручной rollback одной командой
- 15 строк — и деплой уже «взрослый»

- скрипт коммитится в репозиторий: деплой — тоже код

---

## Параметризация деплоя: SHA и домен

```bash
# deploy.sh берёт версию из аргумента
./deploy.sh deploy 1.2.3
./deploy.sh rollback 1.2.2
```

- команды одинаковы для деплоя и отката
- версию подставляет CI (artifacts, М8)
- README описывает обе команды для проверяющего


---

<!-- _class: lead -->

# Часть 2
## VPS

---

## Выбор и подготовка сервера

| Решение | Курс |
|---|---|
| провайдер | Yandex Cloud Compute |
| размер | 2 vCPU / 4 GB RAM |
| ОС | Ubuntu 24.04 LTS |
| диск | 30 GB |

Для учебного сервиса этого достаточно с запасом; при дефиците — карта масштабирования ниже.

---

## Firewall: минимально открытое

```
открыты: 22 (SSH), 80 (HTTP), 443 (HTTPS)
закрыты: 5432 (postgres), 6379 (redis), 5555 (flower)
```

- внутренние сервисы не публикуют порты наружу (М8)
- к Flower — SSH-туннель: `ssh -L 5555:localhost:5555`

---

## Проверка портов снаружи: nmap

```bash
nmap -p 22,80,443,5432,6379,5555 mlsvc.ru
```

Ожидаем: 22/80/443 open, остальные filtered/closed. Скриншот nmap — часть критерия 7 практики (скан портов).

- внутренние сервисы не публикуют порты наружу (М8)
- к Flower — SSH-туннель: `ssh -L 5555:localhost:5555`

---

## SSH-туннель для админ-интерфейсов

```bash
ssh -L 5555:localhost:5555 deploy@server
# локально: http://localhost:5555 — Flower
```

Админ-интерфейсы (Flower, Grafana) доступны через туннель, а не через порт наружу. Процедура — в README.


<div class="alert">«У Redis нет пароля, но порт закрыт» — самая частая причина взломов на VPS.

---

## Redis на проде: пароль всё же ставим

```
# .env.prod
REDIS_URL=redis://:password@redis:6379/0
```

- защита в глубину: закрытый порт + пароль
- пароль в GitHub Secrets, не в репо
- то же правило для Postgres
 Не открываем.</div>

---

## Non-root и SSH

```bash
adduser deploy
usermod -aG docker deploy
# ssh-key ed25519, вход по паролю запрещён
```

- приложения не под root
- SSH только по ключу
- fail2ban для брутфорса (или дефолтная защита Yandex Cloud)

---

## Обновления сервера

```bash
apt update && apt upgrade -y
reboot   # согласованный даунтайм
```

- обновления безопасности — еженедельно
- рестарт после обновления — проверка «сервис встаёт сам» (restart-политики, М8)
- инцидент «сервер ребутнулся, всё поднялось само» = пройденный тест


---

<!-- _class: lead -->

# Часть 3
## Reverse proxy

---

## Зачем reverse proxy

![Prod topology](tikz/prod-topology.svg)

Один вход 443

---

## Почему не «TLS прямо в uvicorn»

<div class="block">
  <div class="title">Три причины прокси</div>
  <div class="body">
  1) продление сертификатов — отдельная рутина, у Caddy автоматом
  2) uvicorn не умеет HTTP/2 и заголовки безопасности
  3) прокси = один вход для будущих сервисов (масштабирование М1)
  </div>
</div>: TLS, заголовки, маршрутизация — всё в прокси, приложение остаётся простым.

---

## TLS: что обещает замочек в браузере

- шифрование трафика пользователю
- подлинность домена (сертификат)
- HSTS (заголовок из М9) — «только HTTPS впредь»

HTTP после первого визита блокируется браузером — поэтому редирект 80 → 443 обязателен.


---

## Caddy: HTTPS из коробки

```
mlsvc.ru {
    reverse_proxy api:8000
    header Strict-Transport-Security "max-age=31536000"
    header X-Content-Type-Options "nosniff"
}
```

- сам получает сертификат Let's Encrypt и продлевает
- редирект 80 → 443 автоматически
- конфиг из 4 строк вместо танцев с certbot

---

## Security headers: три строки в Caddyfile

```
Strict-Transport-Security: max-age=31536000
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
```

Список из М9. Проверка: `curl -I https://mlsvc.ru` — заголовки на месте.


---

## Caddy vs Traefik

| | Caddy | Traefik |
|---|:-:|:-:|
| настройка | файл в 4 строки | лейблы контейнеров |
| авто-HTTPS | из коробки | из коробки |
| динамическая маршрутизация | слабее | сильнее |
| для курса | **да** | если хочется «взрослее» |

---

<!-- _class: lead -->

# Часть 4
## Прод-compose

---

## Отличия прод-compose от локального

| | local | prod |
|---|:-:|:-:|
| порты наружу | все | только 80/443 через Caddy |
| restart-политика | нет | `unless-stopped` |
| секреты | .env локальный | GitHub Secrets → .env на сервере |
| образы | build | pull из реестра |
| логи | свободно | драйвер + ротация |

---

## prod-compose: скелет

```yaml
services:
  caddy:
    image: caddy:2
    ports: ["80:80", "443:443"]
    volumes: [Caddyfile:/etc/caddy/Caddyfile]
  api:
    image: cr.yandex/mlsvc-api:${SHA}
    restart: unless-stopped
    env_file: .env.prod
    command: ./entrypoint.sh
  worker:
    deploy: {replicas: 2}
    restart: unless-stopped
  postgres:
    restart: unless-stopped
    volumes: [pgdata:/var/lib/postgresql/data]
```

---

## Логи на проде: ротация

```yaml
logging:
  driver: json-file
  options: {max-size: "10m", max-file: "5"}
```

Без ротации диск забивается логами за неделю — классический «инцидент вторника».

---

<!-- _class: lead -->

# Часть 5
## Масштабирование

---

## Scale воркеров: горизонтально

![Scale](tikz/scale-workers.svg)

Очередь раздаёт задачи честно (prefetch=1, М5) — воркеры просто добавляются.

---

## Практика scale: демонстрация

```bash
docker compose up -d --scale worker=4
docker compose ps        # 4 воркера
# submit 10 задач → backlog схлопывается
```

- измеряем backlog до и после (М9)
- правило: масштабируем под измерение, а не под страх
- откат: `--scale worker=2` — та же команда


---

## Денежная цена масштабирования (для финмодели)

| Ресурс | Цена при росте |
|---|:-:|
| воркер ×2 | +1 vCPU, +2 GB RAM |
| БД больше | смена тарифа |
| Object Storage | копейки за ГБ |

Стоимость обслуживания растёт <strong>линейно</strong> — аргумент для подписок с фиксированным потолком нагрузки.


---

## Вертикальный запас: лимиты контейнеров

```yaml
deploy:
  resources:
    limits:
      cpus: "1.5"
      memory: 2g
```

- воркер с моделью не должен съесть память API
- OOM-kill воркера = «задача умерла», а не «сервер умер»
- мониторинг (М9) покажет, когда упёрлись

---

## Как почувствовать, что пора масштабироваться

| Симптом в дашборде (М9) | Действие |
|---|:-:|
| queue\_backlog растёт | scale worker +1 |
| p95 API растёт при ровном CPU | смотреть БД, не CPU |
| OOM-kill в логах | лимит памяти +1 воркер |
| connection errors | увеличить pool или отдельная БД |

Масштабирование — не догма, а реакция на измерения.


---

## Connection budget: не забыть Postgres

```
max_connections = 100
api: pool_size 10 × 1 процесс = 10
worker: pool_size 5 × 2 воркера = 10
flower/скрипты: ~5
итого ~25 из 100 — запас есть
```

<div class="alert">Увеличивая воркеров, считайте соединения: «scale=5» может поднять счётчик пулов до отказа Postgres.</div>

---

## Мониторинг connection budget

```text
pg_stat_activity: сколько соединений прямо сейчас
alert: connections > 80% от max на 10 минут
```

Пул-лимиты рассчитываются в спеке (М10), а мониторинг подтверждает расчёт живыми цифрами.

<div class="alert">Увеличивая воркеров, считайте соединения: «scale=5» может поднять счётчик пулов до отказа Postgres.</div>

---

<!-- _class: lead -->

# Часть 6
## Бэкапы

---

## Цикл бэкапов

![Backups](tikz/backup-cycle.svg)

Бэкап без проверенного восстановления — просто надежда.

---

## RPO и RTO: два обещания бэкапа

| Термин | Смысл | Наше обещание |
|---|:-:|---|
| RPO | сколько данных потеряем | ≤ 6 часов (частота бэкапа) |
| RTO | сколько чиним | ≤ 30 минут (restore-скрипт) |

Два числа превращают «есть бэкапы» в измеримое обещание — прямо в спеку.


---

## Бэкап и восстановление: два разных навыка

<div class="cols">
<div>

**Бэкап**
- cron, gzip, cloud
- 15 минут настройки

</div>
<div>

**Восстановление**
- скрипт restore в README
- репетиция на test-контуре
- проверка целостности (журнал = баланс, М3!)

</div>
</div>

Инвариант «журнал = баланс» из М3 — <strong>тест корректности восстановления</strong>.

---

## Ретенция бэкапов: политика

| Хранилище | Сколько храним |
|:-:|:-:|
| локально на сервере | 7 дней |
| Object Storage | 90 дней + 4 «первого числа» |

Ретенция записана в спеке: сколько храним и почему (для учебного проекта достаточно 90 дней).

---

## Бэкапы и доверие: публичное обещание

<div class="block">
  <div class="title">Строка для витрины (М11)</div>
  <div class="body">«Ваши данные резервируются каждые 6 часов, хранятся 90 дней, восстановление отрепетировано». Бэкап — часть продукта: пользователь платит за сохранность своих результатов.</div>
</div>



---

## Скрипт бэкапа

```bash
# backup.sh (cron каждые 6 часов)
TIMESTAMP=$(date +%Y%m%d-%H%M)
docker compose exec -T postgres \
  pg_dump -U mlsvc mlsvc | gzip \
  > /tmp/backup-${TIMESTAMP}.sql.gz

yc storage cp /tmp/backup-${TIMESTAMP}.sql.gz \
  s3://mlsvc-backups/
find /tmp -name 'backup-*.gz' -mtime +7 -delete
```

- локальная копия на 7 дней + постоянная в Object Storage
- ретенция в облаке настраивается bucket-политикой

---

## Проверка восстановления: квартальное упражнение

```bash
gunzip -c backup-20261201.sql.gz | \
  docker compose exec -T postgres psql -U mlsvc restore_test
# проверить: юзеры на месте, балансы сходятся
```

<div class="alert">Восстановление репетируется на тест-контуре.

---

## systemd-таймер: 6 часов

```ini
# /etc/systemd/system/mlsvc-backup.timer
[Timer]
OnCalendar=00/6:00
Persistent=true
```

- Persistent=true — догонит пропущенный запуск после простоя
- лог таймера в journalctl — проверяемый
- альтернатива: Celery beat-задача (М5) — но на хосте надёжнее
 Первый настоящий restore не должен быть «впервые».</div>

---

## Что бэкапим кроме БД

| Данные | Где живут | Бэкап |
|---|:-:|:-:|
| БД (юзеры, кредиты, история) | postgres | pg_dump |
| модели | в образах | образы в реестре |
| .env и секреты | сервер | отдельная копия (не в git!) |
| Caddyfile, конфиги | репозиторий | git |

БД — главное, но не единственное.

---

<!-- _class: lead -->

# Часть 7
## Миграции на проде

---

## Порядок: миграции до старта кода

```
entrypoint.sh:
  alembic upgrade head && exec uvicorn ...
```

- код не стартует против полусхемы (М8)
- воркеры: тоже ждут миграций — depends_on api healthy

---

## Совместимость: expand-contract

<div class="mermaid">
flowchart LR
  E1["expand: добавляем<br/>колонку nullable"] --> D["деплой нового кода,<br/>читающего/пишущего её"]
  D --> F["backfill данных<br/>фоновой задачей"]
  F --> C["contract: делаем<br/>NOT NULL в след. релизе"]
  style E1 fill:#1B50A0,color:#fff
  style C fill:#123A75,color:#fff
</div>

Никогда «в одном релизе»

---

## Миграции и два экземпляра кода

<div class="example">
  <div class="title">Окно деплоя</div>
  Старый воркер живёт, пока новый стартует → обе версии пишут в одну БД. Миграция должна <strong>одновременно</strong> подходить обоим (expand-фаза) — иначе старый воркер умирает посреди деплоя.
</div>: добавить колонку + сразу NOT NULL + удалить старую = откат невозможен.

---

<!-- _class: lead -->

# Часть 8
## Первый деплой

---

## Чек-лист первого деплоя

1. сервер: docker, compose, user deploy, firewall
2. секреты: .env.prod на сервере (не в git)
3. DNS: домен → IP, проверка 443
4. деплой-скрипт: pull → up → health
5. сквозной сценарий снаружи: регистрация → покупка → predict

---

## DNS и домен: 10 минут, о которых забывают

1. домен куплен/заведён (или nip.io для курса)
2. A-запись → IP сервера
3. Caddy сам получит сертификат при первом визите
4. проверка: замочек в браузере

Домен — продуктовая деталь: имя сервиса в URL уже «витрина» (М0).

6. мониторинг смотрит на прод (М9)

---

## После деплоя: неделя наблюдения

1. алерты приходят? (одно тестовое нарушение порога)
2. бэкапы появились в бакете?
3. 429 по free срабатывает?
4. nightly job не падает?
5. лист исправлений — за неделю, не за вечер

Деплой — не «после пары», а процесс наблюдения первой недели.


---

## Прод и мониторинг: связка

```yaml
scrape_configs:
  - job_name: prod
    static_configs:
      - targets: ["mlsvc.ru:443"]   # за TLS
```

- Prometheus на сервере или вне (один стек, М9)
- Grafana: те же панели, второй дашборд «prod»
- алерты: те же правила, другой канал получателя

7. бэкап запустился и проверен
8. откат: предыдущий тег деплоится за минуты

---

## Инцидент первого дня: анатомия

<div class="mermaid">
sequenceDiagram
  participant D as деплой
  participant H as /health
  participant U as пользователь
  D->>H: 503 (redis: down)
  Note over D: скрипт остановил деплой
  D->>D: откат на предыдущий тег
  H-->>U: 200
  Note over D: пост-мортем в notes/ — 10 строк
</div>

Инцидент — нормальный этап.

---

## Post-mortem: 10 строк на инцидент

```
Дата: 2026-12-05 20:14–20:22 (8 мин)
Что: p95 латентности 5 с
Причина: backlog воркера, OOM
Фикс: memory limit 2g + scale=3
Извлечение: лимиты на воркера — с первого дня
```

Формат — от руки в notes/. Смысл: инцидент, который записан, не повторится.

---

## Деплой завершён: что дальше

- М11: интеграция, доработка, продуктовая упаковка, защита
- сервис живёт: мониторинг смотрит, бэкапы идут
- свободное время недель 12–13: чистить тексты UI, собирать отзывы первых пользователей

После М10 курс из «строим» переходит в «эксплуатируем и показываем».
 Плохо, когда он повторяется без записанного вывода.

---

## Откат как первая линия

```bash
# deploy.sh rollback
docker pull cr.yandex/mlsvc-api:${PREV_SHA}
docker compose up -d
curl -f https://mlsvc.ru/health
```

Откат — та же операция, что деплой, с другим тегом.

---

## Деплой и UI: окно обновления

```
1. pull нового образа        ← старый контейнер ещё жив
2. up -d                     ← пересоздание api
3. секундная пауза соединений
4. health ok                 ← новый код в бою
```

- пользователи могут увидеть 1–2 сброса соединений
- для курса допустимо; полная zero-downtime — растяжение (два контейнера + прокси)


---

## Откат данных: сложный случай

| Ситуация | Откат кода | Откат данных |
|---|:-:|:-:|
| бажная фича (код) | да: предыдущий тег | не нужен |
| миграция расширила схему | да | не нужна (expand) |
| миграция с backfill сломала данные | да | restore из бэкапа |

Вот почему expand-contract: <strong>код откатывается всегда, данные — только осторожно</strong>.
 Если «откат страшнее аварии» — деплой недооформлен.

---

<!-- _class: quiz -->

**Проверка понимания**

1. Почему flower и redis не публикуют порты на проде?
2. Что покажет healthcheck после `up -d`, если миграция упала?
3. Почему «expand-contract», а не один релиз с NOT NULL?

---

<!-- _class: lead -->

# Часть 9
## Агент + ревью

---

## Промпт агенту на М10

```text
Реализуй по specs/m10-deploy.md:
- Caddyfile (домен из .env, авто-HTTPS, security headers)
- compose.prod.yml: caddy/api/worker×2/postgres/redis,
  restart-политики, лимиты ресурсов, ротация логов
- deploy.sh: pull → up → health → откат при 503
- backup.sh + systemd-таймер на 6 часов
- README-раздел «деплой и откат»
Тесты не обязательны; валидируется сценарием на сервере.
```

---

## Чек-лист ревью деплоя

1. Секреты: только на сервере/GitHub Secrets, не в репо
2. Внешние порты: только 80/443
3. entrypoint: миграции до старта, ретраи соединения
4. healthcheck в деплое, откат автоматом
5. Бэкап: cron есть, restore-процедура описана
6. Логи: ротация настроена
7. README: команды деплоя и отката для проверяющего

---

<!-- _class: lead -->

# Часть 10
## Практика 10

---

## Практика 10: что делаем

<div class="block">
  <div class="title">Задание недели</div>
  <div class="body">
  1) VPS: подготовить сервер (docker, user, firewall) ·

---

## Окружение деплоя: никакого «build» на сервере

<div class="example">
  <div class="title">Правило</div>
  На сервере <strong>не собираем</strong>: только pull готовых образов из реестра (М8). Сборка на проде = другой код на проде, чем в CI.
</div>
  2) Caddyfile + prod-compose ·

---

## VPS-альтернатива: Managed сервисы (обзор)

| Свой (курс) | Managed (растяжение) |
|:-:|:-:|
| postgres в контейнере | Yandex Managed PostgreSQL |
| бэкапы скриптом | автоматические снапшоты |
| полный контроль и обучение | меньше настройки |

Курс — про понимание: сначала руками, managed — осознанный выбор после.

  3) deploy.sh: деплой и откат ·
  4) backup.sh + таймер ·
  5) полный сценарий снаружи по HTTPS ·
  6) README-раздел «как деплоить».

---

## README: минимальный раздел деплоя

```text
## Деплой
./deploy.sh deploy <тег>      # деплой версии
./deploy.sh rollback <тег>    # откат
./deploy.sh health            # статус
## Бэкапы
cron каждые 6 часов; restore: ./restore.sh <файл>
```

Проверяющий должен суметь повторить деплой по README — это часть защиты.

  </div>
</div>

---

## Критерии приёмки практики 10

| # | Критерий | Проверка |
|:-:|---|---|
| 1 | https://\<домен\>/health → 200 | браузер |

---

## Smoke-тест после деплоя

```bash
curl -f https://mlsvc.ru/health
curl -f https://mlsvc.ru/docs -o /dev/null
```

- health: 200
- /docs: 200 (Swagger доступен)
- логин-страница открывается
- 5-минутный чек-лист в конце deploy.sh

| 2 | сертификат Let's Encrypt валиден | замочек |
| 3 | полный сценарий снаружи работает | ручной прогон |
| 4 | откат на предыдущий тег < 5 минут | демонстрация |
| 5 | бэкап в Object Storage + restore-скрипт | файл в бакете |

---

## Что показывает защитнику работающий деплой

- владение инфраструктурой: сервер настроен руками
- дисциплина: всё в README, всё повторяемо
- зрелость: откат и бэкапы — не «гениальная мысль», а рутинная операция
- честность: прод — это тот же код из git, без ручных правок

Это 50% рубрики «работающий сервис» плюс прямая демонстрация М8–М9.

| 6 | README: деплой одной командой | ревью |
| 7 | postgres/redis недоступны извне | скан портов |

---

## Типичные ошибки недели

1. 5432 открыт миру → брутфорс postgres
2. Секреты в репо или в образе
3. Миграции вручную по SSH «один раз» → расхождение сред
4. Бэкап есть, restore не проверен → «бэкап-надежда»
5. Нет ротации логов → диск полный через неделю
6. Откат «пересборкой мира» → минуты становятся часами

---

## Итоги лекции

<div class="block">
  <div class="title">Что вы теперь умеете</div>
  <div class="body">
  - вывозить сервис на публичный домен с HTTPS
  - настраивать деплой и откат одной командой
  - бэкапить и — главное — репетировать восстановление
  - масштабировать воркеры и держать connection budget
  - относиться к первому инциденту как к работе, а не катастрофе
  </div>
</div>

---

## Анонс лекции 11

<div class="block">
  <div class="title">М11: Интеграция и защита финального проекта</div>
  <div class="body">Сборка всего воедино: финальный сценарий, рубрика оценивания, продуктовая упаковка (позиционирование, витрина, pricing, роадмап), подготовка демо и защита.</div>
</div>

**К следующей паре:** сервис живёт по HTTPS-адресу, бэкапится и откатывается.

---

<!-- _class: quiz -->

## Финальный квиз

<div class="quiz">1. Деплой упал на healthcheck: миграция применилась, но redis-URL опечатан. Опишите, что видит пользователь, что делает скрипт и что чините вы.<br><br>2. Сосед предлагает «просто поставить postgres-порт наружу для удобства отладки». Дайте три аргумента против.<br><br>3. Пользователь заплатил в 20:00, вебхук не дошёл, сверка не запускалась. Какие два механизма М10/М6 спасают деньги пользователя?</div>

---

<!-- _class: lead -->

# Спасибо
## Вопросы?

*«Деплой — это не событие. Это рутинная операция, которую умеют делать все и за пять минут.»*

**К следующей паре:** сервис в интернете.

<script src="https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.min.js"></script>
<script>mermaid.initialize({startOnLoad: true, theme: "default"});</script>
