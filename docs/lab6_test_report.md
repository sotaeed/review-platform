# Лабораторна робота №6. Тестування та валідація програмної системи «review-platform»

## 1. Загальна інформація та середовище тестування

**Мета роботи:** провести комплексну верифікацію (модульне, компонентне та системне тестування) і валідацію функціональних (`FR-01–FR-19`) та нефункціональних (`NFR-01–NFR-06`) вимог інтегрованої платформи відгуків `review-platform`, оцінити покриття коду тестами, перевірити часові характеристики продуктивності REST API та виявити потенційні слабкі місця системи.

### Тестове середовище та інструменти

| Параметр | Значення |
|---|---|
| ОС / Платформа | Windows (`win32`) |
| Python | `3.15.1` (ізольоване середовище `backend/.venv`) |
| Веб-фреймворк | `Django 6.1.3` + `Django REST Framework 3.18.3` + `SimpleJWT 5.5.1` |
| Інструменти тестування | `pytest 9.2.0`, `pytest-django 4.14.0`, `pytest-cov 7.1.0`, `DRF APIClient`, **Postman (колекція v2.1)** |
| Postman-колекція | [`docs/review_platform_postman.json`](review_platform_postman.json) — 19 запитів зі змінними `baseUrl`, `accessToken`, `moderatorAccessToken` та автозбереженням токенів/ID у Test-скриптах |
| Тестова БД | SQLite (in-memory для `pytest-django` та `manage.py test`) |
| Команда запуску | `pytest --cov=apps --cov-report=term-missing -v` |

### Архітектура тестової піраміди

```text
backend/tests/
  conftest.py                          # спільні фікстури (APIClient, JWT, фабрики користувачів/об'єктів)
  unit/                                # 46 ізольованих unit-тестів (без БД, 0.06 с)
    test_account_service.py            # AccountService (11 тест-кейсів)
    test_catalog_service.py            # CatalogService (10 тест-кейсів)
    test_review_service.py             # ReviewService (16 тест-кейсів)
    test_moderation_service.py         # ModerationService (9 тест-кейсів)
  component/                           # 20 компонентних API-тестів (DRF APIClient + БД)
    test_accounts_api.py               # /api/health, /api/accounts/* (9 тест-кейсів)
    test_catalog_api.py                # /api/catalog/*, seed_demo (5 тест-кейсів)
    test_reviews_api.py                # /api/reviews/* (3 комплексні тест-кейси)
    test_moderation_api.py             # /api/moderation/* (3 комплексні тест-кейси)
  system/                              # 4 системні E2E та NFR-тести
    test_e2e_flow.py                   # повний E2E-життєвий цикл + безпека/CORS (2 тест-кейси)
    test_performance_nfr.py            # перевірка latency ключових ендпоїнтів (2 тест-кейси)
```

---

## 2. Результати тестування за трьома рівнями

**Загальний підсумок прогону:** `70 passed, 0 failed` (100% успішність), час виконання повного набору — **16.98 с** (із яких 46 ізольованих unit-тестів виконуються за **0.06 с**). Додатково підтверджено проходження базового інтеграційного тесту `python manage.py test apps.reviews` (`1 passed in 0.625s`).

### 2.1. Модульне (Unit) тестування (`backend/tests/unit/`)

Усі юніт-тести реалізовано із підміною репозиторіїв через in-memory реалізації (`InMemoryUserRepository`, `InMemoryCategoryRepository`, `InMemoryCatalogObjectRepository`, `InMemoryReviewRepository`, `FakeRatingUpdater`, `InMemoryComplaintRepository`, `FakeUserBlocker`), що водночас верифікує дотримання принципів SOLID (DIP/LSP/ISP) без жодного звернення до БД.

| Файл тестів | Сервіс | К-сть тестів | Перевірена бізнес-логіка та edge-кейси | Результат |
|---|---|---:|---|---|
| `tests/unit/test_account_service.py` | `AccountService` | 11 | Нормалізація (`strip`/lowercase) `username` та `email`, граничні довжини (3 символи username, 6 символів пароль), відхилення коротких/порожніх значень, перевірка дублікатів без урахування регістру | **11 / 11 PASSED** |
| `tests/unit/test_catalog_service.py` | `CatalogService` | 10 | Створення/перелік категорій, явний `slug`, автогенерація ASCII-slug та кириличний fallback, порожні назви (`CatalogError`), обрізання пробілів, перевірка існування категорії при створенні/оновленні об'єкта, пошук/фільтрація, `CatalogNotFoundError` при читанні/оновленні/видаленні | **10 / 10 PASSED** |
| `tests/unit/test_review_service.py` | `ReviewService` | 16 | Перерахунок середнього рейтингу й округлення до 2 знаків (`4.33`), граничні оцінки `1` і `5`, заборона дублікатів (`DuplicateReviewError`) при дозволі відгуків на різні об'єкти, невалідні оцінки (`0, -1, 6, 100, 4.5, "5", None`), порожній/пробільний текст, права редагування/видалення (власник vs чужий vs модератор), приховування відгуку (`hide_review`) та обнулення рейтингу `(0.0, 0)` | **16 / 16 PASSED** |
| `tests/unit/test_moderation_service.py` | `ModerationService` | 9 | Подання скарги з `strip`, заборона порожньої причини та дубліката активної `PENDING`-скарги, дозвіл повторної скарги після відхилення, розгляд `HIDE_REVIEW` (приховування + перерахунок рейтингу + аудит `resolved_by`/`resolved_at`), `REJECT` (без зміни рейтингу), фільтрація черги за статусом, блокування/розблокування користувача, заборона самоблокування, помилки `ModerationNotFoundError` | **9 / 9 PASSED** |
| **Разом (Unit)** | **4 сервіси** | **46** | **Ізольована перевірка бізнес-правил за 0.06 с** | **46 / 46 PASSED** |

### 2.2. Компонентне тестування (`backend/tests/component/`)

Компонентні тести виконуються через `rest_framework.test.APIClient` із реальною взаємодією шарів `views → serializers → services → repositories → Django ORM` та міжмодульними зв'язками (`reviews ↔ catalog`, `moderation ↔ reviews ↔ catalog`, `moderation ↔ accounts`).

| Файл тестів | Модуль / Ендпоїнти | К-сть тестів | Перевірені HTTP-статуси | Перевірка JSON та БД | Результат |
|---|---|---:|---|---|---|
| `tests/component/test_accounts_api.py` | `config`, `accounts` (`/api/health`, `/register/`, `/login/`, `/token/refresh/`, `/me/`) | 9 | `200`, `201`, `400`, `401` | Структура `user/access/refresh`, збереження `User` у БД, PBKDF2-хешування пароля, невалідні токени | **9 / 9 PASSED** |
| `tests/component/test_catalog_api.py` | `catalog` (`/categories/`, `/objects/`, `/objects/<id>/`, `seed_demo`) | 5 | `200`, `201`, `204`, `400`, `401`, `403`, `404` | JSON-поля `CatalogObject`/`Category`, пошук, фільтрація за `id`/`slug`, сортування, ідемпотентність `seed_demo`, збереження/видалення у БД | **5 / 5 PASSED** |
| `tests/component/test_reviews_api.py` | `reviews` (`/object/<id>/`, `/<id>/`) | 3 | `200`, `201`, `204`, `400`, `401`, `403`, `404`, `409` | Фільтрація лише `VISIBLE`-відгуків, JSON-поля `Review`, оновлення `CatalogObject.average_rating` і `reviews_count` у БД при `POST`/`PATCH`/`DELETE`, `409 Conflict` на дублікат | **3 / 3 PASSED** |
| `tests/component/test_moderation_api.py` | `moderation` (`/complaints/`, `/resolve/`, `/users/<id>/block/`) | 3 | `200`, `201`, `400`, `401`, `403`, `404` | Повна структура `ComplaintSerializer` (17 полів), аудит `resolved_by`/`resolved_at`, зміна `Review.status=HIDDEN` та перерахунок рейтингу у БД, блокування/розблокування `User.is_blocked` і контроль `IsNotBlocked` | **3 / 3 PASSED** |
| **Разом (Component)** | **Усі модулі REST API** | **20** | **200, 201, 204, 400, 401, 403, 404, 409** | **Усі контракти та стан БД підтверджено** | **20 / 20 PASSED** |

### 2.3. Системне тестування та валідація NFR (`backend/tests/system/`)

1. **End-to-End сценарій (`test_full_end_to_end_user_and_moderation_lifecycle`):**
   - `GET /api/health` → `200 OK`;
   - реєстрація двох користувачів (`alice_kpi`, `spammer_kpi`) → `201 Created`;
   - логін користувачів і модератора (`POST /api/accounts/login/`), перевірка профілю (`GET /api/accounts/me/`) та оновлення JWT (`POST /api/accounts/token/refresh/`) → `200 OK`;
   - перегляд категорій і пошук у каталозі (`?search=кава&category=places&ordering=-rating`) → знайдено цільову кав'ярню (рейтинг `0.0`, відгуків `0`);
   - додавання двох відгуків з оцінками `5` і `1` → рейтинг об'єкта автоматично оновлено до `3.0` (`reviews_count = 2`);
   - подання скарги на спам-відгук (`POST /api/moderation/complaints/`) → `201 Created`, статус `PENDING`;
   - перегляд черги модератором і розгляд скарги з дією `HIDE_REVIEW` → `200 OK`, статус скарги `RESOLVED`, статус відгуку `HIDDEN`, зафіксовано `resolved_by_username` та `resolved_at`;
   - перевірка оновленого рейтингу (`GET /api/catalog/objects/<id>/`) → `average_rating = 5.0`, `reviews_count = 1`; у списку `GET /api/reviews/object/<id>/` залишився лише видимий відгук;
   - блокування порушника (`POST /api/moderation/users/<id>/block/`) → подальша спроба заблокованого користувача подати скаргу відхилена з кодом `403 Forbidden`.
2. **Системна перевірка безпеки та CORS (`test_security_and_cors_nfr_validation`):**
   - підтверджено заголовок `Access-Control-Allow-Origin: http://localhost:5173` для SPA;
   - підтверджено збереження пароля у форматі `pbkdf2_sha256$` та відсутність пароля у декодованому payload JWT.
3. **Тестування продуктивності NFR (`tests/system/test_performance_nfr.py`):**
   - тестову БД наповнено реалістичним набором: **4 категорії, 50 об'єктів каталогу, 100 відгуків, 20 активних скарг, 16 користувачів**;
   - для кожного ключового ендпоїнта виконано прогрівальний запит і серію вимірювань через `time.perf_counter()`.

#### Результати вимірювання часу відповіді ключових API-ендпоїнтів (NFR)

| Ендпоїнт | Операція / Контекст | Середній час, мс | Макс. час, мс | Цільовий поріг NFR | Статус |
|---|---|---:|---:|---:|---|
| `GET /api/health` | Перевірка доступності сервера та БД | `0.20` | `0.26` | `< 200 мс` | **PASS** |
| `GET /api/catalog/categories/` | Список категорій | `0.58` | `0.69` | `< 200 мс` | **PASS** |
| `GET /api/catalog/objects/` | Повний каталог (50 об'єктів) | `2.72` | `2.97` | `< 200 мс` | **PASS** |
| `GET /api/catalog/objects/?search=...&category=places&ordering=-rating` | Пошук + фільтрація + сортування | `1.75` | `2.23` | `< 200 мс` | **PASS** |
| `GET /api/catalog/objects/<id>/` | Детальна картка об'єкта | `1.18` | `1.32` | `< 200 мс` | **PASS** |
| `GET /api/reviews/object/<id>/` | Видимі відгуки об'єкта (10 записів) | `1.58` | `1.89` | `< 200 мс` | **PASS** |
| `GET /api/moderation/complaints/?status=PENDING` | Черга скарг модератора (20 записів) | `3.17` | `3.55` | `< 200 мс` | **PASS** |
| `POST /api/reviews/object/<id>/` | Створення відгуку + перерахунок рейтингу | `2.65` | `3.08` | `< 200 мс` | **PASS** |
| `POST /api/moderation/complaints/<id>/resolve/` | Приховування відгуку + аудит + рейтинг | `4.24` | `4.65` | `< 200 мс` | **PASS** |
| `POST /api/accounts/login/` | Перевірка PBKDF2-пароля + видача JWT | `201.09` | `201.97` | `< 500 мс` | **PASS** |

> **Примітка щодо `POST /api/accounts/login/` (~201 мс):** такий час зумовлений криптографічною стійкістю алгоритму `PBKDF2-SHA256` у Django 6.1 (висока кількість ітерацій для захисту від brute-force атак). Це очікувана поведінка, яка вкладається у верхню межу вимог (`< 500 мс`).

---

## 3. Таблиця покриття коду (`pytest --cov=apps --cov-report=term-missing`)

Із підрахунку покриття виключено автогенеровані міграції Django (`*/migrations/*`) та застарілий файл інтеграційного тесту (`*/tests.py`) через `backend/.coveragerc`.

### Зведення за модулями

| Модуль | Інструкцій (`Stmts`) | Не покрито (`Miss`) | Покриття (`Cover`) | Непокриті рядки |
|---|---:|---:|---:|---|
| `apps/accounts` | 127 | 0 | **100%** | — |
| `apps/catalog` | 234 | 2 | **99%** | `views.py: 73-74` |
| `apps/moderation` | 184 | 0 | **100%** | — |
| `apps/reviews` | 217 | 4 | **98%** | `views.py: 54-55, 78-79` |
| **TOTAL (`apps/`)** | **762** | **6** | **99%** | **6 захисних `except`-рядків** |

### Детальна таблиця покриття по файлах

| Файл | Stmts | Miss | Cover | Missing |
|---|---:|---:|---:|---|
| `apps/accounts/admin.py` | 8 | 0 | 100% | |
| `apps/accounts/apps.py` | 5 | 0 | 100% | |
| `apps/accounts/models.py` | 15 | 0 | 100% | |
| `apps/accounts/permissions.py` | 11 | 0 | 100% | |
| `apps/accounts/repositories.py` | 19 | 0 | 100% | |
| `apps/accounts/serializers.py` | 17 | 0 | 100% | |
| `apps/accounts/services.py` | 18 | 0 | 100% | |
| `apps/accounts/urls.py` | 4 | 0 | 100% | |
| `apps/accounts/views.py` | 30 | 0 | 100% | |
| `apps/catalog/admin.py` | 11 | 0 | 100% | |
| `apps/catalog/apps.py` | 5 | 0 | 100% | |
| `apps/catalog/management/commands/seed_demo.py` | 19 | 0 | 100% | |
| `apps/catalog/models.py` | 23 | 0 | 100% | |
| `apps/catalog/repositories.py` | 42 | 0 | 100% | |
| `apps/catalog/serializers.py` | 25 | 0 | 100% | |
| `apps/catalog/services.py` | 36 | 0 | 100% | |
| `apps/catalog/urls.py` | 3 | 0 | 100% | |
| `apps/catalog/views.py` | 70 | 2 | 97% | `73-74` |
| `apps/moderation/admin.py` | 7 | 0 | 100% | |
| `apps/moderation/apps.py` | 5 | 0 | 100% | |
| `apps/moderation/models.py` | 18 | 0 | 100% | |
| `apps/moderation/repositories.py` | 30 | 0 | 100% | |
| `apps/moderation/serializers.py` | 23 | 0 | 100% | |
| `apps/moderation/services.py` | 41 | 0 | 100% | |
| `apps/moderation/urls.py` | 3 | 0 | 100% | |
| `apps/moderation/views.py` | 57 | 0 | 100% | |
| `apps/reviews/admin.py` | 7 | 0 | 100% | |
| `apps/reviews/apps.py` | 5 | 0 | 100% | |
| `apps/reviews/entities.py` | 13 | 0 | 100% | |
| `apps/reviews/models.py` | 18 | 0 | 100% | |
| `apps/reviews/repositories.py` | 43 | 0 | 100% | |
| `apps/reviews/serializers.py` | 16 | 0 | 100% | |
| `apps/reviews/services.py` | 57 | 0 | 100% | |
| `apps/reviews/urls.py` | 3 | 0 | 100% | |
| `apps/reviews/views.py` | 55 | 4 | 93% | `54-55, 78-79` |
| **TOTAL** | **762** | **6** | **99%** | |

**Пояснення 6 непокритих рядків:**
- `apps/catalog/views.py:73-74` — захисний блок `except CatalogError` при створенні об'єкта; у поточній версії `CatalogService.create_object()` генерує лише `CatalogNotFoundError` (обробляється на рядках 71–72).
- `apps/reviews/views.py:54-55, 78-79` — захисні блоки `except ReviewError` у `POST`/`PATCH`, які не досягаються через HTTP, оскільки `ReviewCreateUpdateSerializer` (DRF) за замовчуванням автоматично обрізає пробіли (`trim_whitespace=True`) та перевіряє діапазон `1..5` ще до виклику `ReviewService`. Сама логіка `ReviewService._validate()` повністю покрита (100%) юніт-тестами.

---

## 4. Таблиця валідації функціональних вимог (FR-01–FR-19)

| Код | Вимога | Рівень перевірки | Підтверджувальні тести | Статус |
|---|---|---|---|---|
| **FR-01** | Реєстрація нового користувача | Unit, Component, System | `test_account_service.py`, `test_accounts_api.py::test_register_*`, `test_e2e_flow.py` | **Пройдено** |
| **FR-02** | Автентифікація користувача (JWT) | Component, System | `test_accounts_api.py::test_login_and_token_refresh_*`, `test_e2e_flow.py`, `test_performance_nfr.py` | **Пройдено** |
| **FR-03** | Перегляд профілю та вихід із системи | Component, System | `test_accounts_api.py::test_profile_endpoint_requires_authentication`, `test_e2e_flow.py` (клієнтський вихід через очищення JWT у `AuthContext`) | **Пройдено** |
| **FR-04** | Розмежування ролей (`USER`, `MODERATOR`, `ADMIN`) і контроль блокування | Component, System | `test_catalog_api.py`, `test_reviews_api.py`, `test_moderation_api.py`, `test_e2e_flow.py` (перевірки `401`/`403` для ролей і `is_blocked`) | **Пройдено** |
| **FR-05** | Перегляд каталогу об'єктів | Unit, Component, System | `test_catalog_service.py`, `test_catalog_api.py`, `test_performance_nfr.py` | **Пройдено** |
| **FR-06** | Перегляд детальної картки об'єкта з рейтингом | Unit, Component, System | `test_catalog_service.py::test_get_object_and_not_found`, `test_catalog_api.py`, `test_e2e_flow.py` | **Пройдено** |
| **FR-07** | Пошук об'єктів за назвою та описом | Unit, Component, System | `test_catalog_service.py::test_list_objects_*`, `test_catalog_api.py::test_catalog_objects_search_filter_and_ordering`, `test_e2e_flow.py` | **Пройдено** |
| **FR-08** | Фільтрація за категорією та сортування (рейтинг, новизна, назва, відгуки) | Component, System | `test_catalog_api.py::test_catalog_objects_search_filter_and_ordering`, `test_performance_nfr.py` | **Пройдено** |
| **FR-09** | Додавання, редагування та видалення об'єктів каталогу | Unit, Component | `test_catalog_service.py`, `test_catalog_api.py::test_create_object_*`, `test_object_detail_patch_and_delete_*` | **Пройдено** |
| **FR-10** | Створення відгуку з оцінкою (1–5) та текстом (1 відгук на об'єкт від автора) | Unit, Component, System | `test_review_service.py`, `test_reviews_api.py::test_create_review_*` (вкл. `409 Conflict`), `test_e2e_flow.py` | **Пройдено** |
| **FR-11** | Редагування власного відгуку | Unit, Component | `test_review_service.py::test_update_review_*`, `test_reviews_api.py::test_update_and_delete_review_*` | **Пройдено** |
| **FR-12** | Видалення власного відгуку (або модератором) | Unit, Component | `test_review_service.py::test_delete_review_*`, `test_reviews_api.py::test_update_and_delete_review_*` | **Пройдено** |
| **FR-13** | Перегляд списку видимих (`VISIBLE`) відгуків об'єкта | Unit, Component, System | `test_review_service.py::test_hide_review_*`, `test_reviews_api.py::test_list_object_reviews_*`, `test_e2e_flow.py` | **Пройдено** |
| **FR-14** | Автоматичний перерахунок середнього рейтингу та кількості відгуків | Unit, Component, System | `test_review_service.py`, `test_reviews_api.py`, `test_moderation_api.py`, `test_e2e_flow.py` | **Пройдено** |
| **FR-15** | Подання скарги користувачем на відгук | Unit, Component, System | `test_moderation_service.py::test_create_complaint_*`, `test_moderation_api.py::test_create_and_list_complaints_*`, `test_e2e_flow.py` | **Пройдено** |
| **FR-16** | Розгляд скарг модератором (приховування з перерахунком рейтингу або відхилення) | Unit, Component, System | `test_moderation_service.py::test_resolve_complaint_*`, `test_moderation_api.py::test_resolve_complaint_*`, `test_e2e_flow.py` | **Пройдено** |
| **FR-17** | Блокування та розблокування користувачів-порушників | Unit, Component, System | `test_moderation_service.py::test_set_user_blocked_*`, `test_moderation_api.py::test_user_block_and_unblock_*`, `test_e2e_flow.py` | **Пройдено** |
| **FR-18** | Управління категоріями об'єктів без зміни коду (OCP) | Unit, Component | `test_catalog_service.py::test_create_and_list_categories_*`, `test_catalog_api.py::test_list_and_create_categories_*`, `test_seed_demo_*` | **Пройдено** |
| **FR-19** | Аудит рішень модерації та адміністрування даних | Unit, Component, System | `test_moderation_api.py` (`status`, `resolved_by_username`, `resolved_at`), `test_e2e_flow.py`, реєстрація всіх моделей у `admin.py` (100% покриття) | **Пройдено** |

---

## 5. Таблиця валідації нефункціональних вимог (NFR-01–NFR-06)

| Код | Категорія | Вимога | Метод валідації та фактичний результат | Статус |
|---|---|---|---|---|
| **NFR-01** | Безпека | Хешування паролів, JWT-авторизація, контроль доступу за ролями та авторством | Автотестами `test_e2e_flow.py::test_security_and_cors_nfr_validation` та `component/*` підтверджено PBKDF2-SHA256 хешування, відсутність пароля у JWT, коректні `401`/`403` для анонімних, заблокованих, чужих авторів та не-модераторів | **Пройдено** |
| **NFR-02** | Архітектура та SOLID | Модульний моноліт, ізоляція бізнес-логіки від ORM та HTTP | Усі 4 сервіси протестовано в `tests/unit/` із in-memory репозиторіями без БД (DIP/LSP/ISP); дотримано шари `views → services → repositories → models` | **Пройдено** |
| **NFR-03** | Портативність і конфігурація | Налаштування через `.env`, підтримка PostgreSQL та локальний запуск без зовнішньої БД | Тести без додаткового налаштування запускаються на SQLite; `config/settings.py` підтримує перемикання на PostgreSQL через `POSTGRES_DB`; ідемпотентний `seed_demo` перевірено тестом | **Пройдено** |
| **NFR-04** | Інтеграція клієнт–сервер | Крос-доменна взаємодія SPA і REST API, моніторинг стану сервісу | Перевірено `GET /api/health` (`0.20 мс`, `200 OK`), `Access-Control-Allow-Origin: http://localhost:5173` у `test_e2e_flow.py`, оновлення JWT через `/api/accounts/token/refresh/` | **Пройдено** |
| **NFR-05** | Тестованість, надійність і продуктивність | Швидкі ізольовані unit-тести, інтеграційні тести API, час відповіді ключових ендпоїнтів `< 200–500 мс` | 70/70 тестів зелені, покриття `apps/` — **99%**; 46 unit-тестів виконуються за `0.06 с`; усі GET/POST бізнес-ендпоїнти відповідають за `0.2–4.65 мс` (`< 200 мс`), логін — `201 мс` (`< 500 мс`) | **Пройдено** |
| **NFR-06** | Зручність використання (UI) | Адаптивний інтерфейс SPA з обробкою помилок і станів завантаження | API повертає стандартизовані JSON-помилки (`{"detail": ...}` та помилки полів DRF) з коректними кодами `400/401/403/404/409` для відображення в React SPA; *примітка:* UI-тести браузера (Playwright/Vitest) ще не автоматизовані | **Частково (бекенд-контракти пройдено; потрібні UI-автотести)** |

---

## 6. Виявлені слабкі місця, edge-кейси та рекомендації щодо оптимізації

У процесі написання тестів та аналізу вихідного коду виявлено такі потенційні ризики й точки для покращення:

1. **Пропуск `bool` як `int` у валідації оцінки (`apps/reviews/services.py:27`)**
   - *Проблема:* у Python `bool` є підкласом `int`, тому `isinstance(True, int)` повертає `True`, а `1 <= True <= 5` виконується (оскільки `True == 1`). При прямому виклику `ReviewService.create(..., rating=True, ...)` помилка валідації не виникне.
   - *Рекомендація:* змінити перевірку на `if isinstance(rating, bool) or not isinstance(rating, int) or not (1 <= rating <= 5):`.

2. **Відсутність пагінації у REST API (`config/settings.py`)**
   - *Проблема:* ендпоїнти `GET /api/catalog/objects/`, `GET /api/reviews/object/<id>/` та `GET /api/moderation/complaints/` повертають усі записи одним масивом. На 50 об'єктах це займає ~2.7 мс, але при зростанні бази до 5 000–50 000 об'єктів час відповіді та обсяг JSON перевищать поріг NFR (`200–500 мс`).
   - *Рекомендація:* увімкнути `PageNumberPagination` (`PAGE_SIZE = 20`) у `REST_FRAMEWORK` або окремих view із підтримкою `?page=` та `?page_size=`.

3. **Відсутність транзакційної атомарності при перерахунку рейтингу та модерації**
   - *Проблема:* методи `ReviewService.create/update/delete/hide_review` та `ModerationService.resolve_complaint(action="HIDE_REVIEW")` виконують декілька послідовних запитів до БД без `@transaction.atomic`. При одночасних запитах можливий стан гонитви (race condition) або часткове збереження при збої між приховуванням відгуку та оновленням статусу скарги.
   - *Рекомендація:* обгорнути мутаційні операції у `transaction.atomic()` та використати `select_for_update()` на записі `CatalogObject` у PostgreSQL для консистентного перерахунку рейтингу.

4. **Відсутність індексів БД для частих запитів фільтрації та сортування**
   - *Проблема:* запити в `DjangoCatalogObjectRepository.search()` сортують за `average_rating`, `created_at`, `reviews_count`, а `DjangoReviewRepository` і `DjangoComplaintRepository` постійно фільтрують за `(catalog_object, status)` та `(review, reporter, status)`, але відповідні індекси в `Meta.indexes` моделей відсутні.
   - *Рекомендація:* додати складені індекси `models.Index(fields=["catalog_object", "status"])` у `Review`, `models.Index(fields=["status", "-created_at"])` у `Complaint` та `db_index=True` для `CatalogObject.average_rating`.

5. **Доступ заблокованого користувача до логіну та оновлення JWT**
   - *Проблема:* `LoginView` (`CustomTokenObtainPairSerializer`) і `TokenRefreshView` не перевіряють поле `user.is_blocked`. Заблокований користувач може отримати нову пару JWT-токенів (хоча всі дії запису блокуються `IsNotBlocked` із `403`).
   - *Рекомендація:* явно документувати це як режим «read-only для заблокованих» або додати перевірку `if self.user.is_blocked:` у `CustomTokenObtainPairSerializer.validate()` залежно від бізнес-вимог.

6. **Генерація кириличного `slug` у `CatalogService.create_category()`**
   - *Проблема:* якщо передати кириличну назву категорії без явного `slug`, `slugify(cleaned_name, allow_unicode=False)` повертає порожній рядок, і fallback формує кириличний slug (`"навчальні-курси"`), який згодом не пройде стандартний ASCII `serializers.SlugField`.
   - *Рекомендація:* додати транслітерацію (наприклад, через `unidecode`) або зробити поле `slug` обов'язковим при створенні категорії.

7. **Відсутність rate limiting (`throttling`) та автоматизованих UI-тестів фронтенду**
   - *Проблема:* відсутні обмеження частоти запитів на `POST /api/accounts/login/` (де один запит потребує ~201 мс CPU через PBKDF2, що робить ендпоїнт чутливим до DoS/brute-force), а також відсутні автоматичні тести React SPA (NFR-06).
   - *Рекомендація:* налаштувати `AnonRateThrottle` / `ScopedRateThrottle` у DRF для auth-ендпоїнтів та додати компонентні/E2E тести фронтенду (`Vitest` + `Playwright`).

---

## 7. Висновки

У межах Лабораторної роботи №6 для платформи `review-platform` розроблено та успішно виконано трирівневу систему автоматизованого тестування:
- **46 модульних (unit) тестів** — перевіряють бізнес-логіку, валідацію, розрахунок рейтингів і edge-кейси усіх чотирьох доменних сервісів (`accounts`, `catalog`, `reviews`, `moderation`) ізольовано від БД за `0.06 с`;
- **20 компонентних (API) тестів** — верифікують взаємодію модулів, HTTP-статуси (`200, 201, 204, 400, 401, 403, 404, 409`), структуру JSON-відповідей та коректність збереження даних у БД;
- **4 системні тести** — підтверджують повний end-to-end сценарій (від реєстрації до модерації та перерахунку рейтингу), безпеку/CORS і відповідність часовим вимогам NFR (`0.2–4.65 мс` для бізнес-ендпоїнтів, `201 мс` для PBKDF2-логіну).

Загальне покриття бізнес-модулів `backend/apps/` становить **99%** (`762` інструкції, `6` непокритих захисних рядків), **100% тестів (70/70)** проходять успішно. Усі 19 функціональних вимог (`FR-01–FR-19`) та ключові нефункціональні вимоги (`NFR-01–NFR-05`) валідовано; для `NFR-06` та масштабування системи сформульовано конкретні рекомендації щодо подальшої оптимізації.
