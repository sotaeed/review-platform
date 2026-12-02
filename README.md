# review-platform

Веб-сервіс, де користувачі залишають оцінки (1–5) та коментарі про заклади, товари, послуги й навчальні курси.

## Архітектура

Клієнт-серверна: **React SPA (Vite)** + **Django REST Framework** (модульний моноліт) + **PostgreSQL** (або **SQLite** за замовчуванням для локального запуску).
Деталі та відповідність діаграмам Лаб 2: [docs/architecture.md](docs/architecture.md).

## Структура репозиторію

```text
backend/
  manage.py
  requirements.txt         # сумісні версії залежностей Python
  .env.example             # шаблон конфігурації (PostgreSQL опціонально, дефолт — SQLite)
  pytest.ini
  config/                  # API Gateway: settings.py, urls.py, views.py (/api/health), wsgi.py
  apps/
    accounts/              # Auth-модуль (JWT, ролі, блокування)      FR-01–FR-04
    catalog/               # Catalog-модуль (об'єкти, категорії, пошук) FR-05–FR-09, FR-18
    reviews/               # Reviews-модуль (відгуки, рейтинг)        FR-10–FR-14
    moderation/            # Moderation-модуль (скарги, модерація)    FR-15–FR-17, FR-19
  tests/                   # unit-, компонентні та системні тести (pytest + pytest-django + pytest-cov)
frontend/
  package.json             # React, Vite, Axios, React Router
  vite.config.js
  index.html
  .env.example             # VITE_API_URL
  src/
    api/clients.js         # Axios-клієнт з JWT-інтерсепторами та викликами REST API
    context/AuthContext.jsx# AuthContext (збереження JWT та профілю)
    components/Navbar.jsx  # верхня панель навігації
    pages/                 # CatalogPage, ObjectPage, LoginPage, RegisterPage, ModerationPage
docs/                      # архітектура, звіт Лаб 6 (lab6_test_report.md), Postman-колекція (review_platform_postman.json)
```

У кожному застосунку бекенду шари: `views` → `services` → `repositories` → `models`.
Бізнес-правила лише в `services`; сервіси залежать від абстракцій (`ReviewRepository`, `RatingUpdater`, `ComplaintRepository`, `UserBlocker` — SOLID DIP/ISP/LSP).

## Запуск проєкту

### 1. Бекенд (Django REST Framework)

#### Windows (PowerShell)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1        # або в cmd: .venv\Scripts\activate.bat
pip install -r requirements.txt
Copy-Item .env.example .env         # за замовчуванням використовується SQLite; PostgreSQL — опціонально
python manage.py makemigrations accounts catalog reviews moderation
python manage.py migrate
python manage.py seed_demo          # опціонально: 4 категорії, 4 тестові об'єкти та модератор (moderator / mod123456)
python manage.py runserver
```

> Якщо PowerShell блокує `Activate.ps1` політикою виконання, запускайте команди напряму через `.\.venv\Scripts\python.exe` та `.\.venv\Scripts\pip.exe` (або в `cmd.exe` через `.venv\Scripts\activate.bat`).

#### Linux / macOS
```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python manage.py makemigrations accounts catalog reviews moderation
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Перевірка роботи бекенду: <http://localhost:8000/api/health> (очікується `200 OK` та `{"status": "ok", "database": "sqlite"}`).
Для перемикання на **PostgreSQL** розкоментуйте змінні `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, `POSTGRES_PORT` у `backend/.env` і повторно виконайте `python manage.py migrate`.

### 2. Фронтенд (React + Vite)

#### Windows (PowerShell)
```powershell
cd frontend
Copy-Item .env.example .env
npm install          # якщо PowerShell блокує npm.ps1, використовуйте npm.cmd install
npm run dev          # або npm.cmd run dev
```

#### Linux / macOS
```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

Відкрити у браузері: <http://localhost:5173>
Збірка production-бандлу: `npm run build` (результат у `frontend/dist/`).

### 3. Тести та Postman-колекція

```powershell
cd backend
pytest --cov=apps --cov-report=term-missing   # усі 70 тестів (unit, component, system) + покриття 99%
pytest -m unit                                # лише ізольовані unit-тести без БД (46 тестів)
python manage.py test apps.reviews            # інтеграційний тест REST API (Django APITestCase)
```

Для ручного та напівавтоматичного тестування REST API у **Postman** імпортуйте колекцію v2.1: [docs/review_platform_postman.json](docs/review_platform_postman.json) (змінні `baseUrl = http://localhost:8000`, `accessToken`, `moderatorAccessToken` заповнюються автоматично у Test-скриптах). Детальний звіт про тестування: [docs/lab6_test_report.md](docs/lab6_test_report.md).

## Основні ендпоінти REST API

| Метод і шлях | Модуль | Опис |
|---|---|---|
| `GET /api/health` | `config` | Перевірка доступності сервера та БД (`200 OK`) |
| `POST /api/accounts/register/` | `accounts` | Реєстрація користувача та видача JWT |
| `POST /api/accounts/login/` | `accounts` | Вхід (JWT `access` / `refresh` + дані профілю) |
| `POST /api/accounts/token/refresh/` | `accounts` | Оновлення JWT access-токена |
| `GET /api/accounts/me/` | `accounts` | Профіль авторизованого користувача |
| `GET, POST /api/catalog/categories/` | `catalog` | Список категорій / створення категорії (модератор) |
| `GET, POST /api/catalog/objects/` | `catalog` | Каталог об'єктів (`?search=`, `?category=`, `?ordering=`) / додавання об'єкта |
| `GET, PATCH, DELETE /api/catalog/objects/<id>/` | `catalog` | Деталі, редагування та видалення об'єкта |
| `GET, POST /api/reviews/object/<id>/` | `reviews` | Видимі відгуки об'єкта / створення відгуку з перерахунком рейтингу |
| `PATCH, DELETE /api/reviews/<id>/` | `reviews` | Редагування або видалення відгуку з перерахунком рейтингу |
| `GET, POST /api/moderation/complaints/` | `moderation` | Черга скарг (модератор) / подання скарги на відгук |
| `POST /api/moderation/complaints/<id>/resolve/` | `moderation` | Розгляд скарги (`HIDE_REVIEW` або `REJECT`) |
| `POST /api/moderation/users/<id>/block/` | `moderation` | Блокування / розблокування користувача |

## Відповідність вимогам

### Функціональні вимоги (FR-01–FR-19)

| Код | Вимога | Модуль / Компонент | Реалізація | Статус |
|---|---|---|---|---|
| **FR-01** | Реєстрація нового користувача | `accounts`, `RegisterPage` | `POST /api/accounts/register/`, `AccountService.register` | Реалізовано |
| **FR-02** | Автентифікація користувача (JWT) | `accounts`, `LoginPage`, `AuthContext` | `POST /api/accounts/login/`, `POST /api/accounts/token/refresh/` | Реалізовано |
| **FR-03** | Перегляд профілю та вихід із системи | `accounts`, `Navbar`, `AuthContext` | `GET /api/accounts/me/`, очищення JWT у `localStorage` | Реалізовано |
| **FR-04** | Розмежування ролей (`USER`, `MODERATOR`, `ADMIN`) і контроль блокування | `accounts` | `User.role`, `User.is_blocked`, `IsModeratorOrAdmin`, `IsNotBlocked` | Реалізовано |
| **FR-05** | Перегляд каталогу об'єктів | `catalog`, `CatalogPage` | `GET /api/catalog/objects/`, `CatalogService.list_objects` | Реалізовано |
| **FR-06** | Перегляд детальної картки об'єкта з рейтингом | `catalog`, `ObjectPage` | `GET /api/catalog/objects/<id>/`, `CatalogService.get_object` | Реалізовано |
| **FR-07** | Пошук об'єктів за назвою та описом | `catalog`, `CatalogPage` | `GET /api/catalog/objects/?search=...` | Реалізовано |
| **FR-08** | Фільтрація за категорією та сортування (рейтинг, новизна, назва, відгуки) | `catalog`, `CatalogPage` | `GET /api/catalog/objects/?category=...&ordering=...` | Реалізовано |
| **FR-09** | Додавання, редагування та видалення об'єктів каталогу | `catalog`, `CatalogPage` | `POST /api/catalog/objects/`, `PATCH/DELETE /api/catalog/objects/<id>/` | Реалізовано |
| **FR-10** | Створення відгуку з оцінкою (1–5) та текстом (1 відгук на об'єкт від автора) | `reviews`, `ObjectPage` | `POST /api/reviews/object/<id>/`, `ReviewService.create`, `UniqueConstraint` | Реалізовано |
| **FR-11** | Редагування власного відгуку | `reviews`, `ObjectPage` | `PATCH /api/reviews/<id>/`, `ReviewService.update` | Реалізовано |
| **FR-12** | Видалення власного відгуку (або модератором) | `reviews`, `ObjectPage` | `DELETE /api/reviews/<id>/`, `ReviewService.delete` | Реалізовано |
| **FR-13** | Перегляд списку видимих (`VISIBLE`) відгуків об'єкта | `reviews`, `ObjectPage` | `GET /api/reviews/object/<id>/`, `ReviewService.list_for_object` | Реалізовано |
| **FR-14** | Автоматичний перерахунок середнього рейтингу та кількості відгуків | `reviews` → `catalog` | `ReviewService._recalculate_rating` → `RatingUpdater` (`DjangoRatingUpdater`) | Реалізовано |
| **FR-15** | Подання скарги користувачем на відгук | `moderation`, `ObjectPage` | `POST /api/moderation/complaints/`, `ModerationService.create_complaint` | Реалізовано |
| **FR-16** | Розгляд скарг модератором (приховування відгуку з перерахунком рейтингу або відхилення) | `moderation`, `ModerationPage` | `GET /api/moderation/complaints/`, `POST .../resolve/`, `ReviewService.hide_review` | Реалізовано |
| **FR-17** | Блокування та розблокування користувачів-порушників | `moderation` → `accounts`, `ModerationPage` | `POST /api/moderation/users/<id>/block/`, `UserBlocker` (`DjangoUserBlocker`) | Реалізовано |
| **FR-18** | Управління категоріями об'єктів без зміни коду (OCP) | `catalog` | `GET/POST /api/catalog/categories/`, Django Admin (`CategoryAdmin`) | Реалізовано |
| **FR-19** | Аудит рішень модерації та адміністрування даних | `moderation`, `admin` | Поля `status`, `resolved_by`, `resolved_at` у `Complaint`, Django Admin для всіх моделей | Реалізовано |

### Нефункціональні вимоги (NFR)

| Код | Категорія | Вимога | Реалізація у проєкті |
|---|---|---|---|
| **NFR-01** | Безпека | Хешування паролів, JWT-авторизація, контроль доступу за ролями та авторством | `djangorestframework-simplejwt`, `AbstractUser` (PBKDF2), `IsModeratorOrAdmin`, `IsNotBlocked`, перевірка `author_id` у `ReviewService` |
| **NFR-02** | Архітектура та SOLID | Модульний моноліт, ізоляція бізнес-логіки від ORM та HTTP | Шари `views → services → repositories → models`, абстракції `ReviewRepository`, `RatingUpdater`, `ComplaintRepository`, `UserBlocker` |
| **NFR-03** | Портативність і конфігурація | Налаштування через `.env`, підтримка PostgreSQL та локальний запуск без БД | `python-dotenv`, `backend/.env.example`, `frontend/.env.example`; SQLite за замовчуванням, PostgreSQL при заданні `POSTGRES_DB` |
| **NFR-04** | Інтеграція клієнт–сервер | Крос-доменна взаємодія SPA і REST API, моніторинг стану сервісу | `django-cors-headers` для `http://localhost:5173`, `GET /api/health`, Axios-інтерсептори з автооновленням токена |
| **NFR-05** | Тестованість і надійність | Швидкі ізольовані unit-тести та інтеграційні тести API | `pytest` з `InMemoryReviewRepository` та `FakeRatingUpdater` + Django `APITestCase` |
| **NFR-06** | Зручність використання (UI) | Адаптивний інтерфейс SPA з обробкою помилок і станів завантаження | React 19 + Vite + React Router, повідомлення про помилки з API, адаптивна сітка карток |

## Команда та ролі

| Учасник | Роль | Відповідальність |
|---|---|---|
| Гайдак Ярослав Вікторович | Backend-розробник | Django/DRF, модель даних PostgreSQL/SQLite, автентифікація, безпека, деплой |
| Музиченко Владислав Юрійович | Frontend-розробник | React-інтерфейс, макети Figma, адаптивність, доступність |
| Ковальногов Олександр Юрійович | Аналітик / Scrum-майстер / QA | Специфікація, беклог, тест-кейси, unit-тести, Postman |

## Статус

**Лабораторна робота №5 виконана:** інтегровано всі компоненти бекенду (Django REST Framework, JWT, CORS, PostgreSQL/SQLite) та фронтенду (React + Vite + Axios + React Router), зафіксовано сумісні залежності, реалізовано unit- та інтеграційні тести.
