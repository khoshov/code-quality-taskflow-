# TaskFlow Kanban — Канбан-доска для управления задачами и оценки рисков

Итоговый проект по дисциплине **«Управление качеством и оптимизация программного кода»** (Python 3.12 + FastAPI + SQLite).  
**Выбранный кейс:** Кейс №3 (с базой данных) — *«Канбан-доска для управления задачами (Клон Trello)»*.

---

## Навигация по артефактам проекта

| Этап | Артефакт | Назначение |
| :---: | :--- | :--- |
| **Этап 1** | Ветка `mvp` + [`TZ.md`](TZ.md) | Исходный AI-код (Vibe coding) без изменений + Техническое задание (1 стр.) |
| **Этап 2** | [`REVIEW.md`](REVIEW.md) + [`TODO.md`](TODO.md) | Self-review (12 замечаний: критические / важные / рекомендательные) и бэклог техдолга |
| **Этап 3** | [`ANALYSIS.md`](ANALYSIS.md) | Метрики (`radon`, `pytest-cov`, `ruff`), связность, плотность дефектов и антипаттерны |
| **Этап 4** | [`.github/workflows/ci.yml`](.github/workflows/ci.yml), [`Dockerfile`](Dockerfile), [`compose.yaml`](compose.yaml), [`pyproject.toml`](pyproject.toml), [`.pre-commit-config.yaml`](.pre-commit-config.yaml) | Линтер, форматтер, строгая типизация, pre-commit хуки, Docker и CI/CD Quality Gate + [`docs/ci-verification-log.md`](docs/ci-verification-log.md) |
| **Этап 5** | [`REFACTORING.md`](REFACTORING.md) | Архитектурный рефакторинг (Clean Architecture, SOLID) и метрики «было $\rightarrow$ стало» |
| **Этап 6** | [`docs/TaskFlow_Presentation.pptx`](docs/TaskFlow_Presentation.pptx) · [`docs/presentation.html`](docs/presentation.html) · [`docs/PRESENTATION.md`](docs/PRESENTATION.md) | Презентация PowerPoint (5 слайдов) + интерактивная HTML-версия + скрипт защиты с ответами на вопросы |

---

## Краткое описание и возможности

- **Веб-интерфейс Канбан-доски (`/`):** 5 колонок (`To Do`, `In Progress`, `Review`, `Done`, `Blocked`), Drag-and-Drop перенос карточек, фильтрация и поиск, доступное модальное окно (`<dialog>`) для создания/редактирования карточек и просмотра журнала изменений.
- **Доменный скоринг (`urgency_score`):** автоматический расчёт срочности `0..100` с учётом приоритета, категории, дедлайна, оценки трудоёмкости и блокировок.
- **Бизнес-инварианты:** запрет переноса в `Review` без исполнителя и запрет переоткрытия `Done` для задач ниже `critical`.
- **Аналитический дашборд:** KPI проекта и автооценка состояния здоровья (`healthy`, `warning`, `critical`).

![TaskFlow Kanban UI](docs/kanban-demo.png)

---

## Бэклог технического долга (сводка)

Полный реестр задач с оценками и Roadmap развития (`P3`) находится в [`TODO.md`](TODO.md).

- **P0 (Критические):** `CR-01`..`CR-04`, `CR-07` (God Class, DRY в скоринге, утечки SQLite, DOM-XSS через `innerHTML`) — **выполнено в `main`**.
- **P1 (Высокие):** `CR-05`, `CR-06`, `CR-08`, `CR-09` (снижение CC с 36 до $\le 9$, Pydantic-схемы, вынос Web UI, покрытие 100%) — **выполнено в `main`**.
- **P2 (Средние):** `CR-10`..`CR-12` (`StrEnum`, `except ValueError`, `TaskFilter` + SQL-индексы) — **выполнено в `main`**.
- **P3 (Развитие):** переход на PostgreSQL + Alembic, real-time WebSocket синхронизация, JWT-авторизация — **в плане**.

---

## Запуск приложения

### 1. Локальный запуск (Python 3.11+)
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

uvicorn app:app --reload --port 8000
```
- **Канбан-доска (Web UI):** `http://127.0.0.1:8000/`
- **Swagger UI (OpenAPI):** `http://127.0.0.1:8000/docs`

### 2. Запуск в Docker Compose
```bash
docker compose up --build -d
```

---

## Проверка качества (Quality Gate) и CI/CD

```bash
# 1. Тесты и покрытие (порог >= 85%, факт: 100.00% на 20 тестах)
pytest

# 2. Линтер и форматирование (Ruff + McCabe CC <= 10)
ruff check taskflow app.py test_app.py
ruff format --check taskflow app.py test_app.py

# 3. Статический анализ типов
mypy taskflow app.py

# 4. Цикломатическая сложность и поддерживаемость (Radon)
radon cc taskflow app.py -s -a
radon cc taskflow app.py -n C
radon mi taskflow app.py -s
```

Подробные логи прогона всех проверок зафиксированы в [`docs/ci-verification-log.md`](docs/ci-verification-log.md).  
На GitHub включите **Branch Protection Rule** для ветки `main` (*Require status checks to pass before merging*: `quality-gate`, `unit-tests`, `docker-build`), после чего скриншот успешного прогона GitHub Actions можно приложить в `docs/`.

---

## Документация REST API и примеры `curl`

| Метод | Эндпоинт | Описание | Коды ответа |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | Веб-интерфейс Канбан-доски | `200 OK` |
| `GET` | `/health` | Проверка работоспособности сервиса | `200 OK` |
| `POST` | `/tasks` | Создание карточки задачи с расчётом `urgency_score` и записью в аудит | `201 Created`, `400 Bad Request` |
| `GET` | `/tasks` | Список карточек с фильтрами (`status`, `priority`, `category`, `assignee`, `search`, `sort_by`) | `200 OK` |
| `GET` | `/tasks/{task_id}` | Получение карточки по ID вместе с историей `audit_logs` | `200 OK`, `404 Not Found` |
| `PUT` | `/tasks/{task_id}` | Обновление полей или перенос в другую колонку (с проверкой правил) | `200 OK`, `400 Bad Request`, `404 Not Found` |
| `DELETE` | `/tasks/{task_id}` | Удаление карточки и связанных записей аудита | `200 OK`, `404 Not Found` |
| `GET` | `/tasks/analytics/summary` | Сводная аналитика доски, KPI и статус `project_health` | `200 OK` |

### Примеры запросов
```bash
# 1. Создать карточку на доске
curl -X POST http://127.0.0.1:8000/tasks \
  -H "Content-Type: application/json" \
  -d '{"title": "Настроить CI/CD Quality Gate", "priority": "high", "category": "devops", "assignee": "alice", "estimated_hours": 6}'

# 2. Переместить карточку #1 в колонку Review (имитация Drag-and-Drop)
curl -X PUT http://127.0.0.1:8000/tasks/1 \
  -H "Content-Type: application/json" \
  -d '{"status": "review"}'

# 3. Отфильтровать задачи по статусу и отсортировать по срочности
curl "http://127.0.0.1:8000/tasks?status=review&sort_by=urgency"

# 4. Получить сводную аналитику и здоровье проекта
curl http://127.0.0.1:8000/tasks/analytics/summary
```
