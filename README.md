# Food Delivery API

Учебный сквозной проект по дисциплине «Разработка серверных приложений». **Вариант №2 — «Агрегатор доставки из ресторанов»**.

Клиенты выбирают блюда из меню ресторана, оформляют заказы и получают обновления их статусов. Представители ресторанов ведут меню и отмечают этапы приготовления. Администратор назначает курьера, а курьер принимает готовый заказ и подтверждает доставку.

Спроектированы архитектура и контракт REST API. Серверное приложение реализует проверку состояния сервиса.

- [Архитектура, сценарии и схема данных](ARCHITECTURE.md)
- [Спецификация REST API OpenAPI 3.0.3](openapi.yaml)
- [Отчёт по ЛР №1 и контрольные вопросы](docs/labs/lab01.md)

## Просмотр REST API

Откройте Swagger Editor, выберите `File → Import file` и загрузите `openapi.yaml` из корня проекта. Справа появится документация с маршрутами и схемами. Для её просмотра запуск сервера не требуется. [Swagger Editor](https://editor.swagger.io/)

## Технологии

- Python 3.10+, FastAPI и Pydantic для приложения, REST и WebSocket.
- PostgreSQL, Psycopg 3 с пулом соединений, SQL-миграции UP/DOWN с golang-migrate.
- JWT и bcrypt для аутентификации. OpenAPI 3.0 и Swagger UI для документации API.
- Docker и Docker Compose для запуска, pytest для тестирования, Mermaid для диаграмм, Git и GitHub для ведения проекта.

## ЛР №3. Локальный запуск

- `app/main.py` собирает приложение и запускает сервер.
- `app/config.py` загружает настройки из переменных окружения и локального `.env`.
- `app/controller/` обрабатывает HTTP-запросы, `app/dto/` описывает ответы, `app/service/` рассчитывает uptime, `app/domain/` содержит независимую от HTTP модель состояния.
- `app/repository/` предназначен для слоя доступа к данным в следующих лабораторных.

В PowerShell из корня проекта выполните:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m app.main
```

Для запуска без PostgreSQL оставьте переменные подключения `DB_*` незаданными в окружении и локальном `.env`. В `.env` можно задать `APP_NAME`, `APP_ENV`, `APP_VERSION` и `HTTP_PORT`. Переменные процесса имеют приоритет над значениями файла. Для запуска без тестовых зависимостей достаточно `requirements.txt`.

В другом терминале проверьте ответ и запустите тесты в активированном окружении:

```powershell
curl.exe -i http://localhost:8080/api/v1/health
python -m pytest -q
```

Проверка возвращает HTTP 200 и заголовок `X-Request-ID` с UUID. Тело содержит `service`, `version`, `uptime_seconds`, `status: UP` и `database: NOT_CONFIGURED`. Uptime измеряется в целых секундах с момента запуска приложения. Маршрут `/health` вызывает тот же обработчик.

## ЛР №4. Запуск в Docker

Запустите Docker и остановите локальный сервер, если он занимает порт 8080. Выполните в PowerShell из корня проекта:

```powershell
docker build -t food-delivery-api:latest .
docker images food-delivery-api:latest
docker run -d --name food-delivery-api-lab4 -p 8080:8080 food-delivery-api:latest
docker ps --filter name=food-delivery-api-lab4
docker logs food-delivery-api-lab4
curl.exe -i http://localhost:8080/api/v1/health
```

При изменении порта хоста укажите его слева в аргументе `-p`. После проверки остановите и удалите тестовый контейнер:

```powershell
docker stop food-delivery-api-lab4
docker rm food-delivery-api-lab4
```

## ЛР №5. PostgreSQL и Docker Compose

Если локального `.env` ещё нет, скопируйте `.env.example` и задайте собственный пароль вместо `change_me`. Используйте плагин `docker compose`.

```powershell
docker compose up --build -d
docker compose ps -a
docker compose logs db migrate app
docker compose exec db psql -U food_delivery -d food_delivery -c '\dt' -c 'SELECT version, dirty FROM schema_migrations;'
curl.exe -i http://localhost:8080/health
```

Если вы изменили `DB_USER` или `DB_NAME` в `.env`, подставьте эти значения в аргументы `psql`. PostgreSQL должен быть `healthy`, мигратор должен завершиться с кодом 0. В `schema_migrations` ожидаются `version = 1` и `dirty = f`. В Compose приложение подключается к `db:5432`. Для запуска Python с хоста укажите `DB_HOST=127.0.0.1` и `DB_PORT`, равный опубликованному `DB_HOST_PORT`. Если Compose уже занял `HTTP_PORT`, задайте другой HTTP-порт для локального процесса.

Оба маршрута, `/health` и `/api/v1/health`, возвращают `200` с `database: UP` после успешного SQL-запроса, либо `503` с `status: DOWN` и `database: DOWN`. Проверить восстановление можно остановкой и запуском `db` через `docker compose stop db` и `docker compose start db`, повторяя HTTP-запрос после каждой команды. Данные в именованном томе сохраняются после `docker compose down` и нового `docker compose up -d`.

Для проверки отката используйте только отдельный учебный Compose-проект с пустой базой или тестовыми данными. Команда `down 1` удаляет таблицы и их содержимое. Если проект запущен с `-p`, передайте то же имя во всех командах.

```powershell
docker compose stop app
docker compose run --rm migrate down 1
docker compose exec db psql -U food_delivery -d food_delivery -c '\dt'
docker compose run --rm migrate up
docker compose up -d
```

## Прогресс

| ЛР | Тема | Состояние |
|---|---|---|
| 1 | Предметная область, сценарии, C4 Container и ERD | Архитектура спроектирована |
| 2 | REST API и OpenAPI | Контракт спроектирован |
| 3 | Структура приложения, конфигурация и health endpoint | Реализована |
| 4 | Контейнеризация приложения | Реализована |
| 5 | PostgreSQL, миграции и Docker Compose | Реализована |
| 6 | Репозитории и интеграционные тесты | Запланирована |
| 7 | Сервисы, CRUD и модульные тесты | Запланирована |
| 8 | Валидация и централизованные ошибки | Запланирована |
| 9 | Аутентификация, RBAC и Ownership | Запланирована |
| 10 | E2E, наблюдаемость и итоговая сборка | Запланирована |
