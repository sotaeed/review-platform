# Архітектура

Клієнт-серверна архітектура: React SPA + Django REST Framework (модульний моноліт) + PostgreSQL.
Діаграми: див. звіт до Лаб 2 (компонентів, розгортання, класів, послідовностей, станів).

## Відповідність діаграми компонентів і коду

| Компонент (Лаб 2) | Код |
|---|---|
| API Gateway (urls, middleware, CORS) | `backend/config/urls.py`, `settings.py` |
| Auth-модуль | `backend/apps/accounts/` |
| Catalog-модуль | `backend/apps/catalog/` |
| Reviews-модуль | `backend/apps/reviews/` |
| Moderation-модуль | `backend/apps/moderation/` |
| ORM (Django Models) | `models.py` у кожному застосунку |
| React SPA (+Router, Axios) | `frontend/src/` |
| Django Admin | `admin.py` у застосунках |

## Шари всередині модуля
`views.py` (HTTP) → `services.py` (бізнес-логіка) → `repositories.py` (абстракція доступу до даних) → `models.py` (Django ORM).

## SOLID у проєкті
- **S**: view приймає запит, service містить правила, repository працює з БД.
- **O**: нові причини скарг/категорії додаються даними (Category — запис у БД), а не зміною коду.
- **L**: `DjangoReviewRepository` та `InMemoryReviewRepository` (у тестах) взаємозамінні.
- **I**: окремі вузькі інтерфейси: `ReviewRepository`, `RatingUpdater`, `ComplaintRepository`, `UserBlocker`.
- **D**: `ReviewService` залежить від абстракцій, а не від Django ORM.
