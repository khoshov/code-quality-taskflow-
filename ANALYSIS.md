# Отчёт по статическому анализу и метрикам кода (`ANALYSIS.md`)

**Объект анализа:** ветка `mvp` (файл `app.py`, тесты `test_app.py`)  
**Инструменты анализа:** `radon` (Cyclomatic Complexity, Maintainability Index, Halstead, Raw metrics), `pytest-cov`, `ruff`.

---

## 1. Сводные количественные метрики (Raw & Halstead Metrics)

Замеры выполнены на ветке `mvp` командами `radon raw app.py`, `radon hal app.py`, `radon mi app.py -s`, `pytest --cov=app` и `ruff check --select E,F,W,C90,B,UP,SIM,PL app.py`:

| Метрика | Значение в `mvp` | Норматив / Целевое значение | Оценка |
| :--- | :---: | :---: | :--- |
| **LOC (Lines of Code)** | 611 | $\le 250$ на модуль | 🔴 Монолит (бэкенд + UI в 1 файле) |
| **LLOC (Logical Lines of Code)** | 355 | $\le 150$ на модуль | 🔴 Превышение в 2.4 раза |
| **SLOC (Source Lines of Code)** | 541 | — | Информативно |
| **Maintainability Index (MI)** | **11.35 (Ранг B)** | **> 65.0 (Ранг A)** | 🔴 Низкая поддерживаемость |
| **Halstead Volume ($V$)** | 3351.68 | < 1500 на модуль | 🟠 Высокий объём логики |
| **Halstead Difficulty ($D$)** | 15.10 | < 10.0 | 🟠 Трудно читать и модифицировать |
| **Halstead Estimated Bugs ($B$)** | **1.12** (1.1172) | < 0.3 на модуль | 🔴 Высокий риск дефектов |
| **Test Coverage (`pytest-cov`)** | **29%** (100 / 345 stmts) | **$\ge 60\%$** (цель $\ge 85\%$) | 🔴 Критически низкое покрытие |
| **Нарушения линтера (`ruff` extended)** | **51 ошибка** | **0 ошибок** | 🔴 Много code smells |

---

## 2. Цикломатическая сложность Макейба (Cyclomatic Complexity)

Результаты выполнения `radon cc app.py -s -a`:

```text
app.py
    M 188:4 TaskManagerGod.update_task_all_in_one - E (36)
    M 54:4 TaskManagerGod.process_and_create_task - E (35)
    C 13:0 TaskManagerGod - C (18)
    M 382:4 TaskManagerGod.generate_big_analytics_report - C (18)
    M 338:4 TaskManagerGod.query_tasks_and_analytics - B (9)
    F 574:0 get_task - A (3)
    F 599:0 delete_task - A (2)
    M 14:4 TaskManagerGod.__init__ - A (2)
    F 533:0 get_manager - A (1)
    F 538:0 kanban_board - A (1)
    F 543:0 health_check - A (1)
    F 548:0 create_task - A (1)
    F 555:0 list_tasks - A (1)
    F 568:0 get_analytics - A (1)
    F 592:0 update_task - A (1)
    M 18:4 TaskManagerGod.init_db - A (1)

16 blocks (classes, functions, methods) analyzed.
Average complexity: B (8.1875)
```

### Интерпретация:
- **`update_task_all_in_one` (CC = 36, ранг E):** 35 точек ветвления в одном методе. Согласно теории тестирования, минимальное число тест-кейсов для покрытия всех независимых путей (basis path testing) равно 36.
- **`process_and_create_task` (CC = 35, ранг E):** аналогичное дерево вложенных `if/elif`, что делает метод хрупким при изменении правил скоринга.
- **`generate_big_analytics_report` (CC = 18, ранг C):** в одном цикле совмещены агрегация метрик, обработка дат и расчёт порогов здоровья проекта.

---

## 3. Анализ связности и зацепления (Coupling & Cohesion)

- **Внутреннее зацепление (Cohesion — Low / Coincidental):** класс `TaskManagerGod` объединяет разнородные ответственности (DDL SQLite, CRUD, валидацию, скоринг, аналитику, HTTP-исключения). По метрике **LCOM** методы расчёта срочности и аналитики не используют состояние объекта (`self.db_path`), кроме факта нахождения в одном классе.
- **Внешняя связность (Coupling — Tight):**
  - Бизнес-методы жёстко связаны с веб-слоем (`fastapi.HTTPException`), что исключает их переиспользование в CLI, фоновых задачах или миграциях.
  - Контроллеры `get_task` (`app.py:574`) и `delete_task` (`app.py:599`) напрямую вызывают `sqlite3.connect` в обход менеджера, дублируя зависимость от схемы таблиц.
  - Слой представления (`KANBAN_HTML`, `app.py:448-530`) жёстко вшит в Python-модуль маршрутизации.

---

## 4. Плотность дефектов (Defect Density)

Для расчёта плотности дефектов используется объём кодовой базы `app.py`: $\text{KLOC} = \frac{611}{1000} = 0.611$.  
Формула: $D = \frac{N_{\text{defects}}}{\text{KLOC}}$.

| Показатель дефектности | Количество ($N$) | Плотность на 1 KLOC | Оценка |
| :--- | :---: | :---: | :--- |
| **Замечания Code Review (`REVIEW.md`)** | 12 findings (`CR-01`..`CR-12`) | **19.64 / KLOC** | 🔴 Высокая концентрация архитектурного долга |
| **Нарушения статического анализа (`ruff`)** | 51 ошибка | **83.47 / KLOC** | 🔴 Нарушение стандартов кодирования и magic numbers |
| **Теоретическая плотность дефектов (Halstead $B$)** | 1.1172 ожидаемого бага | **1.83 / KLOC** | 🟠 Повышенный риск скрытых багов в ветвлениях |

---

## 5. Выявленные признаки некачественного кода (Anti-patterns)

1. **God Class (`TaskManagerGod`, `app.py:13-444`):** 431 строка, нарушение Single Responsibility Principle (SRP).
2. **Long Method & Deep Nesting (`process_and_create_task`, `update_task_all_in_one`):** методы длиной ~130–148 строк с 4-уровневой вложенностью условий.
3. **Copy-Paste Programming / Нарушение DRY (`app.py:87-149` vs `239-301`):** 62 строки логики `urgency_score` продублированы без изменений.
4. **Feature Envy & Layer Leakage (`get_task`, `delete_task`):** HTTP-роуты лезут напрямую в детали SQLite-хранилища.
5. **Embedded UI & DOM-XSS (`KANBAN_HTML`, `app.py:448-530`):** смешение бэкенда и фронтенда + вставка недоверенного ввода через `innerHTML`.
6. **Magic Numbers & Primitive Obsession:** числовые пороги (`500`, `120`, `75`, `40`, `50`) и статусы передаются сырыми литералами без `Enum` и констант.
7. **Resource Leak Hazard:** ручной `sqlite3.connect()` / `conn.close()` без `with` и `rollback`.

---

## 6. Приоритеты устранения и обоснование влияния на качество

| Приоритет | Проблемная область | Почему это критично / влияние на сопровождение и качество |
| :---: | :--- | :--- |
| **P0 (Немедленно)** | `CR-03` (Утечки БД), `CR-04` (DOM-XSS), `CR-01`/`CR-02` (God Class & DRY) | **Риски отказа и безопасности:** незакрытые соединения приводят к блокировке SQLite (`database is locked`) под нагрузкой; `innerHTML` открывает XSS при создании карточки с `<script>`; дублирование формулы `urgency_score` вызывает рассинхронизацию скоринга между `POST` и `PUT`. |
| **P1 (Высокий)** | `CR-05` (CC 35–36), `CR-06` (Нет Pydantic), `CR-08` (Вынос Web UI), `CR-09` (Покрытие 29%) | **Стоимость сопровождения и регрессий:** при CC > 30 вероятность внесения ошибки при доработке превышает 40%, а покрытие 29% оставляет 71% строк (весь `PUT`, фильтрацию и аналитику) без автоматической проверки при изменениях. |
| **P2 (Средний)** | `CR-10` (Magic Numbers), `CR-11` (`except Exception`), `CR-12` (`TaskFilter` + SQL-индексы) | **Эволюционность и производительность:** именованные константы и `StrEnum` снижают когнитивную нагрузку на команду, узкий `except ValueError` предотвращает маскировку сбоев, а индексы ускоряют фильтрацию по колонкам и чтение аудита. |
