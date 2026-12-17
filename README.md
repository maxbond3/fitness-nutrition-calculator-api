# Fitness & Nutrition Calculator API

REST API на **Python 3.10+ / FastAPI / Pydantic v2** с десятью реальными
спортивно-медицинскими расчётами. Готово к деплою на PythonAnywhere через
WSGI-адаптер `a2wsgi`.

## Эндпоинты

| Метод | Путь | Что считает |
| --- | --- | --- |
| POST | `/calc/bmi` | BMI, категория веса (ВОЗ), диапазон идеального веса |
| POST | `/calc/bmr` | Базовый метаболизм (Миффлин — Сан-Жеор) |
| POST | `/calc/tdee` | TDEE с коэффициентом активности и коррекцией под цель |
| POST | `/calc/macros` | БЖУ в граммах и калориях |
| POST | `/calc/heart-rate-zones` | Зоны пульса по Карвонену |
| POST | `/calc/one-rep-max` | 1RM по Эпли (1–30 повторений) |
| POST | `/calc/running-pace` | Темп, скорость и прогноз по Ригелю (5 км, 10 км, полумарафон, марафон) |
| POST | `/calc/body-fat` | Процент жира по ВМС США / U.S. Navy и тощая масса |
| POST | `/calc/calories-burned` | Калории по MET (вид активности или свой MET) |
| GET | `/calc/water-intake` | Норма воды: `?weight_kg=70&exercise_minutes=60&hot_climate=true` |

Интерактивная документация **Swagger UI**: `http://127.0.0.1:8000/docs`,
альтернативная ReDoc: `/redoc`, OpenAPI-схема: `/openapi.json`.

### Пример запроса

```bash
curl -X POST http://127.0.0.1:8000/calc/bmr \
  -H 'Content-Type: application/json' \
  -d '{"sex": "male", "age": 30, "height_m": 1.75, "weight_kg": 70}'
```

Неверные типы/диапазоны и лишние поля дают **422**, некорректные
физиологические сочетания (например, `resting_hr >= 220 - age` или
`waist_cm <= neck_cm`) — **400** с текстом ошибки в `detail`.

## Локальный запуск

```bash
# Python 3.10+; virtualenv рекомендуется
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Откройте <http://127.0.0.1:8000/docs>.

## Тесты

```bash
pytest -q
# или с покрытием исходного кода:
pytest --cov=app -q   # требует: pip install pytest-cov
```

Тесты находятся в `tests/`: проверяют точность всех формул, граничные
значения и ошибки валидации (422/400) через `fastapi.testclient.TestClient`.

## Деплой на PythonAnywhere

1. Загрузите проект (например, `git clone`) в `/home/<username>/fitness-nutrition-calculator-api`.
2. Создайте виртуальное окружение Python 3.10+ и установите зависимости:

   ```bash
   cd ~/fitness-nutrition-calculator-api
   python3.10 -m venv .venv
   source .venv/bin/activate
   pip install --upgrade pip
   pip install -r requirements.txt
   ```

3. На вкладке **Web** → **Add a new web app** → **Manual configuration** → Python 3.10+.
4. Укажите virtualenv: `/home/<username>/fitness-nutrition-calculator-api/.venv`.
5. Откройте **WSGI configuration file** и замените его содержимое:

   ```python
   import sys

   path = "/home/<username>/fitness-nutrition-calculator-api"
   if path not in sys.path:
       sys.path.insert(0, path)

   from wsgi import application
   ```

   Файл `wsgi.py` в корне проекта уже содержит:

   ```python
   from a2wsgi import ASGIMiddleware
   from app.main import app
   application = ASGIMiddleware(app)
   ```

6. Нажмите **Reload** и проверьте `https://<username>.pythonanywhere.com/docs`.

Логи приложения и ошибки импорта смотрите на вкладке **Web** → **Error log**.

## Структура

```text
app/
  __init__.py
  main.py          # FastAPI-приложение, 10 маршрутов
  calculators.py   # чистые функции с формулами
  schemas.py       # строгие Pydantic-модели
tests/
  test_calculators.py
  test_api.py
wsgi.py            # ASGI -> WSGI адаптер для PythonAnywhere
requirements.txt
README.md
```
