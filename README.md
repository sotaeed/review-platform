# review-platform
Веб-сервіс, де користувачі залишають оцінки (1–5) та коментарі про заклади, товари, послуги й навчальні курси.

## Архітектура
Клієнт-серверна: **React SPA** + **Django REST Framework** (модульний моноліт) + **PostgreSQL**.
Деталі та відповідність діаграмам Лаб 2: [docs/architecture.md](docs/architecture.md).

## Структура репозиторію
```
backend/
  config/            # API Gateway: settings, urls, wsgi
  apps/
    accounts/        # Auth-модуль (JWT, ролі)            FR-01–FR-04
    catalog/         # Catalog-модуль (об'єкти, пошук)    FR-05–FR-09, FR-18
    reviews/         # Reviews-модуль (відгуки, рейтинг)  FR-10–FR-14
    moderation/      # Moderation-модуль (скарги, блок.)  FR-15–FR-17, FR-19
  tests/             # unit-тести сервісів (pytest)
frontend/
  src/
    api/             # Axios-клієнт та виклики REST API
    context/         # AuthContext (JWT)
    pages/           # Catalog, Object, Login, Register
    components/      # спільні компоненти
docs/                # архітектура, робота з Git
.github/             # шаблон Pull Request
```
У кожному застосунку бекенду шари: `views` → `services` → `repositories` → `models`.
Бізнес-правила лише в `services`; сервіси залежать від абстракцій (SOLID, див. docs).

## Запуск
### Бекенд
```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # задайте параметри PostgreSQL
python manage.py makemigrations accounts catalog reviews moderation
python manage.py migrate
python manage.py runserver
```
Перевірка: <http://localhost:8000/api/health>

### Фронтенд
```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```
Відкрити <http://localhost:5173>

### Тести
```bash
cd backend
pytest
```

## Команда та ролі
| Учасник | Роль | Відповідальність |
|---|---|---|
| Гайдак Ярослав Вікторович | Backend-розробник | Django/DRF, модель даних PostgreSQL, автентифікація, безпека, деплой |
| Музиченко Владислав Юрійович | Frontend-розробник | React-інтерфейс, макети Figma, адаптивність, доступність |
| Ковальногов Олександр Юрійович | Аналітик / Scrum-майстер / QA | Специфікація, беклог, тест-кейси, unit-тести, Postman |

## Внесок кожного в цю лабораторну (Лаб 4)
- **Гайдак Я. В.** — структура `backend/`, моделі, `config`, застосунки `accounts` і `catalog`.
- **Музиченко В. Ю.** — структура `frontend/`, маршрутизація, Axios-клієнт, AuthContext, сторінки-заготовки.
- **Ковальногов О. Ю.** — `reviews` і `moderation` (сервіси), тести, README, документація, `.gitignore`.

## Робота з Git
`main` захищена; кожна задача — у власній гілці `feature/<модуль>-<опис>`, злиття через Pull Request із рев'ю. Див. [docs/git-workflow.md](docs/git-workflow.md).

## Статус
Базова структура готова (Спринт 1). Заглушки з позначкою `TODO` реалізуються у спринтах 1–4 згідно з беклогом у Trello.
