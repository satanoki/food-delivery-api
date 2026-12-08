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
Copy-Item .env.example .env
python -m app.main
```

Локальный `.env` задаёт `APP_NAME`, `APP_ENV`, `APP_VERSION` и `HTTP_PORT`. Переменные процесса имеют приоритет над значениями файла. Для запуска без тестовых зависимостей достаточно `requirements.txt`.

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
docker run -d --name food-delivery-api-lab4 -p 8080:8080 --env-file .env.example food-delivery-api:latest
docker ps --filter name=food-delivery-api-lab4
docker logs food-delivery-api-lab4
curl.exe -i http://localhost:8080/api/v1/health
```

Файл `.env.example` передаётся при запуске. При изменении `HTTP_PORT` укажите новый порт контейнера справа в аргументе `-p`. После проверки остановите и удалите тестовый контейнер:

```powershell
docker stop food-delivery-api-lab4
docker rm food-delivery-api-lab4
```

## Прогресс

| ЛР | Тема | Состояние |
|---|---|---|
| 1 | Предметная область, сценарии, C4 Container и ERD | Архитектура спроектирована |
| 2 | REST API и OpenAPI | Контракт спроектирован |
| 3 | Структура приложения, конфигурация и health endpoint | Реализована |
| 4 | Контейнеризация приложения | Реализована |
| 5 | PostgreSQL, миграции и Docker Compose | Запланирована |
| 6 | Репозитории и интеграционные тесты | Запланирована |
| 7 | Сервисы, CRUD и модульные тесты | Запланирована |
| 8 | Валидация и централизованные ошибки | Запланирована |
| 9 | Аутентификация, RBAC и Ownership | Запланирована |
| 10 | E2E, наблюдаемость и итоговая сборка | Запланирована |
