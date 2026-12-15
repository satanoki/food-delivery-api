# Food Delivery API

## Лабораторные работы

**Дисциплина:** Разработка серверных приложений (РСП)  
**Студент:** Аблязов Т. А.  
**Группа:** И-2-23  
**Вариант №2:** Агрегатор доставки из ресторанов

Каждая лабораторная работа представлена отдельной веткой Git. Ветка `main` содержит итоговую версию проекта.

| № | Тема лабораторной работы | Исходный код | Изменения |
|---|---|---|---|
| 1 | Проектирование архитектуры, C4 и ERD | [lab01](../../tree/refs/heads/lab01) | [Коммит](../../commit/7edf3c5) |
| 2 | Проектирование REST API и OpenAPI | [lab02](../../tree/refs/heads/lab02) | [Коммит](../../commit/c9f75eb) |
| 3 | Структура приложения, конфигурация и Health Endpoint | [lab03](../../tree/refs/heads/lab03) | [Коммит](../../commit/b4a9ab0) |
| 4 | Контейнеризация приложения Docker | [lab04](../../tree/refs/heads/lab04) | [Коммит](../../commit/a9cb819) |
| 5 | PostgreSQL, миграции и Docker Compose | [lab05](../../tree/refs/heads/lab05) | [Коммит](../../commit/7091a94) |
| 6 | Репозитории и интеграционные тесты | [lab06](../../tree/refs/heads/lab06) | [Коммит](../../commit/2949de5) |
| 7 | Сервисы, REST CRUD и модульные тесты | [lab07](../../tree/refs/heads/lab07) | [Коммит](../../commit/216a24f) |
| 8 | Валидация и централизованная обработка ошибок | [lab08](../../tree/refs/heads/lab08) | [Коммит](../../commit/8b6d2c1) |
| 9 | Аутентификация, JWT, RBAC и Ownership | [lab09](../../tree/refs/heads/lab09) | [Коммит](../../commit/421102b) |
| 10 | E2E-тестирование, наблюдаемость и итоговая сборка | [lab10](../../tree/refs/heads/lab10) | [Коммит](../../commit/f015eec) |

Все лабораторные работы выполнялись последовательно в рамках единого проекта.

---

## Описание проекта



Учебный сквозной проект по дисциплине «Разработка серверных приложений». **Вариант №2 — «Агрегатор доставки из ресторанов»**.

Клиенты выбирают блюда из меню ресторана, оформляют заказы и получают обновления их статусов. Представители ресторанов ведут меню и отмечают этапы приготовления. Администратор назначает курьера, а курьер принимает готовый заказ и подтверждает доставку.

Серверное приложение проверяет состояние PostgreSQL, обслуживает каталог, управление ресторанами и меню, оформление и обработку заказов.

- [Архитектура, сценарии и схема данных](ARCHITECTURE.md)
- [Спецификация REST API OpenAPI 3.0.3](openapi.yaml)
- [Отчёт по ЛР №1 и контрольные вопросы](docs/labs/lab01.md)

## Просмотр REST API

После запуска откройте Swagger UI на `http://localhost:8080/docs`. Он использует тот же OpenAPI 3.0.3, что и `openapi.yaml` в репозитории. Для защищённых операций войдите через `POST /api/v1/auth/login` и вставьте полученный `access_token` в **Authorize**. Спецификацию можно открыть и отдельно. [Swagger Editor](https://editor.swagger.io/)

## Технологии

- Python 3.10+, FastAPI и Pydantic для приложения, REST и WebSocket.
- PostgreSQL, Psycopg 3 с пулом соединений, SQL-миграции UP/DOWN с golang-migrate.
- JWT и bcrypt для аутентификации. OpenAPI 3.0 и Swagger UI для документации API.
- Docker и Docker Compose для запуска, pytest для тестирования, Mermaid для диаграмм, Git и GitHub для ведения проекта.

## Устройство приложения и правила заказов

Контроллеры FastAPI передают валидированные DTO сервисам. Сервисы проверяют доступ и бизнес-правила, а репозитории выполняют параметризованные запросы к PostgreSQL. Приложение работает одним процессом. Схема БД содержит аккаунты, рестораны, меню, заказы, позиции и историю статусов. [Архитектура и ERD](ARCHITECTURE.md#модель-данных)

- Заказ содержит блюда одного активного ресторана. При оформлении записываются цены покупки и начальный статус `PENDING`. Итог рассчитывается как сумма произведений количества и сохранённой цены.
- Ресторан проводит заказ через `CONFIRMED`, `PREPARING` и `READY`. Администратор назначает курьера, который переводит заказ из `READY` в `DELIVERING`, затем в `DELIVERED`.
- Клиент может отменить собственный заказ в `PENDING`, администратор — любой заказ в этом статусе. Отменённый заказ остаётся доступен в истории. Отключение доступности скрывает использованную позицию меню из каталога.

## Переменные окружения

Скопируйте `.env.example` в `.env`, задайте пароль БД и сгенерируйте ключ JWT по инструкции ЛР №9. Значения из окружения процесса имеют приоритет над `.env`.

| Переменная | Назначение | Значение по умолчанию или пример |
|---|---|---|
| `APP_NAME`, `APP_VERSION` | Имя и версия в health | `food-delivery-api`, `1.0.0` |
| `APP_ENV` | Имя окружения приложения | `development` |
| `HTTP_PORT` | HTTP-порт на хосте. В контейнере используется `8080` | `8080` |
| `DB_HOST`, `DB_PORT` | PostgreSQL для запуска Python с хоста. Compose использует `db:5432` | `127.0.0.1`, `5432` в шаблоне |
| `DB_HOST_PORT` | Опубликованный порт PostgreSQL и порт для интеграционных тестов | `5432` |
| `DB_USER`, `DB_NAME` | Учётная запись PostgreSQL и основная БД | `food_delivery` в шаблоне для обоих |
| `DB_PASSWORD` | Пароль PostgreSQL | Обязательное значение |
| `DB_MAX_CONNS` | Лимит соединений пула | `10` |
| `JWT_SECRET`, `JWT_TTL` | Ключ подписи JWT и срок токена в секундах | Случайный ключ от 32 байт и `3600` |
| `TEST_DB_NAME` | Отдельная мигрированная БД для полного набора тестов | `food_delivery_test`, задаётся перед тестами |

## ЛР №3. Локальный запуск

- `app/main.py` собирает приложение и запускает сервер.
- `app/config.py` загружает настройки из переменных окружения и локального `.env`.
- `app/controller/` обрабатывает HTTP-запросы, `app/dto/` описывает ответы, `app/service/` рассчитывает uptime, `app/domain/` содержит независимую от HTTP модель состояния.
- `app/repository/` содержит подключение к PostgreSQL, интерфейсы и реализации репозиториев.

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

Если локального `.env` ещё нет, скопируйте `.env.example`, задайте пароль БД и сгенерируйте ключ JWT по инструкции ЛР №9. Используйте плагин `docker compose`.

```powershell
docker compose up --build -d
docker compose ps -a
docker compose logs db migrate app
docker compose exec db psql -U food_delivery -d food_delivery -c '\dt' -c 'SELECT version, dirty FROM schema_migrations;'
curl.exe -i http://localhost:8080/health
```

Если вы изменили `DB_USER` или `DB_NAME` в `.env`, подставьте эти значения в аргументы `psql`. Сервисы `db` и `app` должны быть `healthy`, мигратор должен завершиться с кодом 0. В `schema_migrations` ожидаются `version = 1` и `dirty = f`. В Compose приложение подключается к `db:5432`. Для запуска Python с хоста укажите `DB_HOST=127.0.0.1` и `DB_PORT`, равный опубликованному `DB_HOST_PORT`. Если Compose уже занял `HTTP_PORT`, задайте другой HTTP-порт для локального процесса.

Оба маршрута, `/health` и `/api/v1/health`, возвращают `200` с `database: UP` после успешного SQL-запроса, либо `503` с `status: DOWN` и `database: DOWN`. Проверить восстановление можно остановкой и запуском `db` через `docker compose stop db` и `docker compose start db`, повторяя HTTP-запрос после каждой команды. Данные в именованном томе сохраняются после `docker compose down` и нового `docker compose up -d`.

Для проверки отката используйте только отдельный учебный Compose-проект с пустой базой или тестовыми данными. Команда `down 1` удаляет таблицы и их содержимое. Если проект запущен с `-p`, передайте то же имя во всех командах.

```powershell
docker compose stop app
docker compose run --rm migrate down 1
docker compose exec db psql -U food_delivery -d food_delivery -c '\dt'
docker compose run --rm migrate up
docker compose up -d
```

## ЛР №6. Репозитории и интеграционные тесты

При запуске с PostgreSQL приложение создаёт репозитории в `app.state.repositories`. Для связанных SQL-операций можно передать одно соединение в `create_repositories(connection)` и выполнить вызовы внутри `connection.transaction()`. Денежные поля читаются как `Decimal`. Хеш пароля доступен приложению для проверки учётных данных и исключён из сериализации модели пользователя.

Запустите Compose, создайте отдельную пустую базу и примените к ней миграции. В аргументах `psql` используйте свои `DB_USER` и `DB_NAME`. Если стек запущен с `-p`, добавляйте его ко всем командам Compose. Базу достаточно создать один раз.

```powershell
docker compose up --build -d
docker compose exec db psql -U food_delivery -d food_delivery -c 'CREATE DATABASE food_delivery_test;'
docker compose run --rm -e PGDATABASE=food_delivery_test migrate up
$env:TEST_DB_NAME = "food_delivery_test"
python -m pytest -q
```

Фикстура подключается к `127.0.0.1:DB_HOST_PORT` и откатывает изменения после каждого теста. Для запуска только PostgreSQL-тестов используйте `python -m pytest -q tests/integration`. Без `TEST_DB_NAME` интеграционные тесты пропускаются.

| SQLSTATE или результат запроса | Ошибка репозитория | Будущий HTTP-статус |
|---|---|---|
| Строка отсутствует при чтении, обновлении или удалении | `ErrNotFound` | `404` |
| `23505`, нарушение уникальности | `ErrAlreadyExists` | `409` |
| `23503`, нарушение внешнего ключа | `ErrConflict` | `409` |
| `23514` / `22P02`, нарушение CHECK или неверный формат | `ErrInvalidInput` | `400` |
| Другой сбой PostgreSQL | `RuntimeError` с исходным исключением | `500` |

## ЛР 7. Сервисы и REST CRUD

Контроллеры передают данные из DTO сервисам. Сервисы получают репозитории и фабрику транзакций через конструктор. HTTP-проверки ЛР №7 подменяют `get_current_actor` внутри тестового приложения, а проверки ЛР №9 проходят через Bearer JWT.

| Метод | Путь относительно `/api/v1` | При успехе |
|---|---|---|
| GET | `/restaurants`, `/restaurants/{restaurantId}/menu-items` | `200`, публичный каталог |
| GET, POST | `/management/restaurants` | `200`, `201` |
| GET, PATCH | `/management/restaurants/{restaurantId}` | `200` |
| GET, POST | `/management/restaurants/{restaurantId}/menu-items` | `200`, `201` |
| GET, PUT, DELETE | `/management/restaurants/{restaurantId}/menu-items/{menuItemId}` | `200`, `200`, `204` |
| GET, POST | `/orders` | `200`, `201` |
| GET, PATCH | `/orders/{orderId}` | `200` |
| PATCH | `/orders/{orderId}/courier` | `200` |

При создании `Location` ведёт к карточке ресурса. Списки поддерживают `limit` и `offset`; список заказов также фильтруется по `restaurant_id` и `status` в пределах области доступа аккаунта.

| Правило | Ответ |
|---|---|
| Состав заказа непустой, позиции уникальны, количества положительные, все блюда принадлежат выбранному ресторану | `400` при нарушении, `404` при отсутствии ресурса |
| Ресторан активен и все выбранные блюда доступны | `409` при нарушении |
| Цена покупки берётся из меню в транзакции. Изменения меню сохраняют исходные цены и суммы заказов | Цена и сумма в ответе представлены числами |
| Заказ проходит `PENDING → CONFIRMED → PREPARING → READY → DELIVERING → DELIVERED`; отмена возможна из `PENDING` | `409` при недопустимом переходе |
| Назначить курьера можно в `CONFIRMED`, `PREPARING` и `READY`. Для начала доставки требуется назначение | `400` для неподходящей роли, `409` для неподходящего состояния |
| Удаление позиции меню со ссылкой из заказа запрещено внешним ключом | `409` |

Создание заказа, состава и первой записи истории выполняется в одной транзакции. При изменении статуса блокировка строки заказа защищает переход и запись истории от конкурирующих запросов.

Запустите `docker compose up --build -d` и подготовьте отдельную тестовую базу по инструкции ЛР №6. При занятых портах перед запуском задайте, например, `DB_HOST_PORT=15432` и `HTTP_PORT=18080` в окружении PowerShell.

```powershell
python -m pytest -q tests/test_orders_service.py
$env:TEST_DB_NAME = "food_delivery_test"
python -m pytest -q tests/integration/test_api_lab7.py
```

Приёмка П1–П9 проверяется HTTP-запросами к Uvicorn на loopback с тестовым PostgreSQL. Последовательность проверок в тесте даёт `201 + Location`, `200` с двумя элементами, `200` с обновлённой ценой, `404`, `201` с заказом, `400` при дубликате в составе, `409` при удалении использованной позиции, `200/409` при конкурентной отмене и `204` с пустым телом.

## ЛР 8. Валидация и обработка ошибок

| Запрос | Правила |
|---|---|
| POST и PATCH ресторана | Владелец передаётся как UUID. Название и адрес содержат непробельные символы. Описание — строка, активность — логическое значение. PATCH требует хотя бы одно поле и отклоняет `null` |
| POST и PUT позиции меню | Название непустое, цена — число от `0.01` до `9999999999.99` с точностью до двух знаков. Доступность — логическое значение. Доступной позиции требуется непустое описание. PUT требует все поля, в том числе `description` |
| POST заказа | UUID ресторана, непустой адрес, непустой список позиций. Каждая позиция содержит UUID и целое количество от 1 до 2147483647 |
| PATCH заказа и назначение курьера | Статус из `OrderStatus` и UUID курьера соответственно |
| Параметры маршрутов | UUID для идентификаторов, `limit` от 1 до 100, целый `offset` от 0, UUID и допустимый статус для фильтров заказов |

Ошибки возвращаются объектом `error` с полями `code`, `message`, `requestId` и `timestamp` в UTC. Для ошибок валидации `details` содержит пары `field` и `issue`. Сервер генерирует `X-Request-ID` для каждого запроса, повторяет его в ошибке и использует в журнале. Исключения 500 с диагностикой записываются в журнал с маскированием секретов. [Схема Error и ответы OpenAPI](openapi.yaml)

| HTTP | Код | Когда возвращается |
|---|---|---|
| 400 | `VALIDATION_ERROR` | Ошибка поля DTO, связи полей, пути или параметра запроса |
| 400 | `MALFORMED_JSON` | Некорректный JSON или неизвестное JSON-поле |
| 400 | `INVALID_INPUT` | Входные данные нарушают бизнес-правило сервиса |
| 401 / 403 | `UNAUTHORIZED` / `FORBIDDEN` | Нет аутентификации или прав |
| 404 / 409 | `NOT_FOUND` / `CONFLICT` | Ресурс отсутствует или операция конфликтует с состоянием |
| 500 | `INTERNAL_ERROR` | Внутренний сбой, включая недоступность БД при запросе ресурса |

Подготовьте тестовую БД по ЛР №6. Используйте `TEST_DB_NAME` при запуске всей серии.

```powershell
python -m pytest -q tests/test_api_validation.py
$env:TEST_DB_NAME = "food_delivery_test"
python -m pytest -q
```

Для проверки П9 используйте порт вашего Compose. До остановки и после восстановления БД оба GET-запроса должны вернуть `200`. При остановленной БД сравните `X-Request-ID` и `error.requestId` ответа каталога с записью `Request failed` в журнале.

```powershell
$api = "http://localhost:8080/api/v1"
try {
    docker compose stop db
    curl.exe -i "$api/health"
    curl.exe -i "$api/restaurants"
    docker compose logs --since 2m app
} finally {
    docker compose start db
}
curl.exe -i "$api/health"
curl.exe -i "$api/restaurants"
```

| Проверка | Фактический результат |
|---|---|
| П1 | `400 VALIDATION_ERROR`, в `details` указаны `name`, `price` и `is_available` |
| П2 | Позиция без описания при включённой доступности дала `400 VALIDATION_ERROR` |
| П3–П4 | Неизвестное поле и повреждённый JSON дали `400 MALFORMED_JSON` |
| П5–П6 | Слишком большой `limit` и некорректный UUID дали `400 VALIDATION_ERROR` |
| П7 | Блюдо другого ресторана дало `400 INVALID_INPUT` |
| П8 | Отсутствующий ресторан дал `404 NOT_FOUND` |
| П9 | При остановленной БД health дал `503`, каталог дал `500 INTERNAL_ERROR`. ID `b3c29f9d-654b-46c5-ae5d-8fa92b43b00f` совпал в заголовке, теле и записи со стеком ошибки. После запуска БД оба маршрута вернули `200` |

## ЛР №9. Аутентификация и авторизация

В локальном `.env` установите `JWT_SECRET` (случайный ключ не короче 32 байт) и `JWT_TTL` (срок действия, по умолчанию 3600 секунд). Для нового `.env` во время настройки замените пустое значение без вывода ключа в консоль:

```powershell
python -c "from pathlib import Path; from secrets import token_urlsafe; p = Path('.env'); text = p.read_text(encoding='utf-8-sig'); assert 'JWT_SECRET=' in text.splitlines(); p.write_text(text.replace('JWT_SECRET=\n', 'JWT_SECRET=' + token_urlsafe(48) + '\n', 1), encoding='utf-8')"
```

Регистрация создаёт только роль `user`. Email канонизируется, а пароль от 8 символов до 72 байт UTF-8 хэшируется bcrypt. Вход выдаёт JWT с ID, ролью, временем выпуска и сроком действия. После смены роли войдите заново. Отсутствующий или неверный токен даёт `401 UNAUTHORIZED`, недостаток прав — `403 FORBIDDEN`.

| HTTP-операция | Доступ |
|---|---|
| Health, регистрация, вход, публичный список ресторанов и меню | Без токена |
| Список и карточка ресторана в `/management/restaurants` | `restaurant` для своих ресторанов, `admin` для всех |
| Создание и изменение ресторана | `admin` |
| Чтение и изменение меню через `/management/restaurants` | `restaurant` для своих ресторанов, `admin` для всех |
| Создание заказа | `user` |
| Список и карточка заказа | `user` для своих, `restaurant` для своих ресторанов, `courier` для назначенных, `admin` для всех |
| Отмена `PENDING` | `user` для своих, `admin` для всех |
| Приготовление или доставка | `restaurant` для заказов своих ресторанов, `courier` для назначенных доставок |
| Назначение курьера, изменение роли | `admin` |

### Первый администратор

Зарегистрируйте отдельный новый аккаунт с уникальным паролем. Из доверенной консоли оператора откройте PostgreSQL, подставив свои `DB_USER` и `DB_NAME`:

```powershell
docker compose exec db psql -U food_delivery -d food_delivery
```

```sql
\prompt 'Email нового аккаунта: ' admin_email
UPDATE users
SET role = 'admin', updated_at = CURRENT_TIMESTAMP
WHERE email = lower(btrim(:'admin_email')) AND role = 'user'
RETURNING id, role;
```

Проверьте, что обновилась ровно одна строка, и выполните вход. Дальнейшие назначения ролей выполняются через `PATCH /api/v1/users/{userId}` с токеном администратора.

```powershell
$api = "http://localhost:8080/api/v1"
$email = Read-Host "Email"
$password = Read-Host "Пароль" -AsSecureString
$body = @{email = $email; password = [System.Net.NetworkCredential]::new("", $password).Password}
$headers = @{ Authorization = "Bearer " + (Invoke-RestMethod -Method Post "$api/auth/login" -ContentType "application/json" -Body ($body | ConvertTo-Json)).access_token }
Invoke-RestMethod "$api/orders" -Headers $headers
```

Подготовьте тестовую БД по ЛР №6. Запустите только проверки безопасности командой `python -m pytest -q tests/integration/test_api_lab9.py` или весь набор командой `python -m pytest -q`. Установите `TEST_DB_NAME` перед запуском.

| Приёмка ЛР №9 | Результат HTTP-проверки с PostgreSQL |
|---|---|
| П1, П2 | Регистрация вернула `201` с `Location` и без пароля или хэша. Повторный email дал `409 CONFLICT` |
| П3, П4 | Неверный пароль дал общий `401 UNAUTHORIZED`, верные данные дали `200` с JWT |
| П5, П6 | Без токена и с повреждённым токеном API вернул `401 UNAUTHORIZED` |
| П7, П8 | Создание ресторана ролью `user` дало `403 FORBIDDEN`, ролью `admin` — `201` |
| П9 | Получение чужого заказа дало `403 FORBIDDEN` |

## ЛР №10. Запросы, WebSocket и наблюдаемость

Основные маршруты можно вызвать через Swagger UI или curl. После получения `$headers` по примеру входа из ЛР №9:

```powershell
curl.exe -fsS "$api/health"
curl.exe -fsS "$api/restaurants?limit=20&offset=0"
curl.exe -fsS -H "Authorization: $($headers.Authorization)" "$api/orders"
```

Для регистрации задайте email, имя и уникальный пароль. Передайте JSON через stdin curl:

```powershell
$OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$email = Read-Host "Email нового аккаунта"
$name = Read-Host "Имя"
$password = Read-Host "Пароль" -AsSecureString
@{email = $email; full_name = $name; password = [System.Net.NetworkCredential]::new("", $password).Password} |
    ConvertTo-Json -Compress | curl.exe -fsS -X POST -H "Content-Type: application/json" --data-binary '@-' "$api/auth/register"
```

Приложение пишет по одной JSON-записи для каждого HTTP-запроса. Поля `requestId`, `method`, `path`, `status`, `durationMs` связывают журнал с заголовком `X-Request-ID`. Для аутентифицированного запроса добавляется `userId`. `path` содержит шаблон маршрута или `<unmatched>`, чтобы параметры и случайные сегменты пути не попали в журнал. Диагностика `500` включает тип исключения и стек без значений из запроса. Для просмотра используйте `docker compose logs --tail=20 app`.

### Обновления заказов

Клиент с ролью `user` открывает `ws://localhost:8080/api/v1/orders/{orderId}/ws` для своего заказа. Используйте клиент, позволяющий передать в handshake заголовок `Authorization: Bearer <JWT>`. В рабочей среде используйте `wss://`. После подключения и каждого переподключения получайте актуальную карточку через REST. В уведомлении приходят `type: order.status_changed`, `order_id`, `event_id`, `status` и `timestamp`. Повторный `event_id` можно пропустить. Если события пропущены или пришли в другом порядке, снова запросите карточку. [Контракт WebSocket и коды отказов](ARCHITECTURE.md#обновление-статусов-через-websocket)

### Полный прогон тестов

Создайте отдельную базу и примените миграции по инструкции ЛР №6. В активированном окружении с `requirements-dev.txt` выполните одну команду PowerShell. Если меняли опубликованный порт PostgreSQL, задайте тот же `DB_HOST_PORT` и для тестов.

```powershell
$env:TEST_DB_NAME = "food_delivery_test"; python -m pytest -q
```

Набор включает модульные тесты суммы и переходов статуса, репозитории PostgreSQL, валидацию и авторизацию, сквозной HTTP-сценарий заказа и WebSocket. Для локальной приёмки спецификации можно использовать `python -m openapi_spec_validator openapi.yaml` после отдельной установки `openapi-spec-validator==0.7.2`.

### Приёмка ЛР №10

Проверки выполнены в изолированном Compose-проекте `food-delivery-check-lab10-20261209`. API доступен на `http://127.0.0.1:28081/api/v1`, Swagger UI — на `http://127.0.0.1:28081/docs`, опубликованный порт PostgreSQL — `25433`.

| Проверка | Фактический результат |
|---|---|
| П1 | После проверки принадлежности единственного тома `down -v` пересоздал только временный том. Мигратор запустился автоматически и завершился с кодом 0. В `schema_migrations` версия 1 без признака `dirty`. Сервисы `app` и `db` стали `healthy` |
| П2 | `/api/v1/health` и `/health` вернули `200` с `status: UP` и `database: UP` |
| П3 | После остановки PostgreSQL оба маршрута вернули `503` с `DOWN`, `app` стал `unhealthy`. После запуска БД восстановились `200` и `healthy` |
| П4 | Найдены 7 JSON-записей по своим `X-Request-ID`, включая ошибки `401` и `404`. У авторизованного запроса есть `userId`. Переданные пароли, JWT и параметры с токеном в логах отсутствовали |
| П5 | `python -m pytest -q` с отдельной базой PostgreSQL завершилась с кодом 0. Пройдено 72 теста, пропусков нет |
| П6 | Валидатор подтвердил OpenAPI 3.0.3. Swagger UI и `/openapi.json` ответили `200`. JSON совпал с YAML, 21 REST-операция сверена с роутерами |
| П7 | Проверены отслеживаемые и неигнорируемые файлы. Секреты и артефакты не обнаружены. Локальный `.env` исключён из Git и отсутствует в истории |

## Прогресс

| ЛР | Тема | Состояние |
|---|---|---|
| 1 | Предметная область, сценарии, C4 Container и ERD | Архитектура спроектирована |
| 2 | REST API и OpenAPI | Контракт спроектирован |
| 3 | Структура приложения, конфигурация и health endpoint | Реализована |
| 4 | Контейнеризация приложения | Реализована |
| 5 | PostgreSQL, миграции и Docker Compose | Реализована |
| 6 | Репозитории и интеграционные тесты | Реализована |
| 7 | Сервисы, CRUD и модульные тесты | Реализована |
| 8 | Валидация и централизованные ошибки | Реализована |
| 9 | Аутентификация, RBAC и Ownership | Реализована |
| 10 | E2E, наблюдаемость и итоговая сборка | Реализована |
