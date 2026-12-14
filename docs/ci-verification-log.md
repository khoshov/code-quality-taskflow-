# Логи успешного прогона Quality Gate и CI-проверок

Данный отчёт фиксирует реальные результаты запуска всех проверок из [`.github/workflows/ci.yml`](../.github/workflows/ci.yml) и [`.pre-commit-config.yaml`](../.pre-commit-config.yaml) на ветке `main`.

## 1. Линтер, форматирование и статическая типизация (`ruff`, `mypy`)

```text
$ .venv/bin/ruff check taskflow app.py test_app.py
All checks passed!

$ .venv/bin/ruff format --check taskflow app.py test_app.py
17 files already formatted

$ .venv/bin/mypy taskflow app.py
Success: no issues found in 16 source files
```

## 2. Контроль цикломатической сложности и поддерживаемости (`radon`)

```text
$ .venv/bin/radon cc taskflow app.py -n C
(пустой вывод — ни одного блока со сложностью > 10)

$ .venv/bin/radon cc taskflow app.py -s -a
65 blocks (classes, functions, methods) analyzed.
Average complexity: A (2.2615384615384615)
Максимум: AnalyticsService.generate_summary - B (9)

$ .venv/bin/radon mi taskflow app.py -s
taskflow/__init__.py - A (100.00)
taskflow/repositories/database.py - A (60.20)
taskflow/repositories/__init__.py - A (100.00)
taskflow/repositories/task_repository.py - A (46.72)
taskflow/api/__init__.py - A (100.00)
taskflow/api/dependencies.py - A (68.72)
taskflow/api/routes.py - A (53.57)
taskflow/domain/enums.py - A (100.00)
taskflow/domain/scoring.py - A (54.26)
taskflow/domain/__init__.py - A (100.00)
taskflow/domain/schemas.py - A (39.13)
taskflow/domain/exceptions.py - A (100.00)
taskflow/services/task_service.py - A (34.58)
taskflow/services/__init__.py - A (100.00)
taskflow/services/analytics_service.py - A (38.43)
app.py - A (100.00)
```

## 3. Модульные и интеграционные тесты (`pytest --cov`)

```text
$ .venv/bin/pytest
20 passed in 2.54s

Name                                       Stmts   Miss  Cover   Missing
------------------------------------------------------------------------
app.py                                         9      0   100%
taskflow/__init__.py                           0      0   100%
taskflow/api/__init__.py                       0      0   100%
taskflow/api/dependencies.py                  15      0   100%
taskflow/api/routes.py                        51      0   100%
taskflow/domain/__init__.py                    0      0   100%
taskflow/domain/enums.py                      27      0   100%
taskflow/domain/exceptions.py                  3      0   100%
taskflow/domain/schemas.py                    66      0   100%
taskflow/domain/scoring.py                    54      0   100%
taskflow/repositories/__init__.py              0      0   100%
taskflow/repositories/database.py             27      0   100%
taskflow/repositories/task_repository.py      66      0   100%
taskflow/services/__init__.py                  0      0   100%
taskflow/services/analytics_service.py        59      0   100%
taskflow/services/task_service.py             94      0   100%
------------------------------------------------------------------------
TOTAL                                        471      0   100%

Required test coverage of 85% reached. Total coverage: 100.00%
```

## 4. Docker-конфигурация

- Клиент Docker установлен локально (`Docker version 29.4.3`), однако локальный демон Docker Desktop не был запущен во время прогона (`Docker daemon not running locally`).
- Сборка образа `docker build -t taskflow-api:ci .` автоматически выполняется в джобе `docker-build` в [`.github/workflows/ci.yml`](../.github/workflows/ci.yml) после успешного прохождения `quality-gate` и `unit-tests`.
