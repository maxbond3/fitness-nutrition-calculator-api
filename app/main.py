"""FastAPI-приложение: ровно 10 калькуляторов фитнеса и питания.

Локальный запуск:
    uvicorn app.main:app --reload

Документация (Swagger UI): http://127.0.0.1:8000/docs
"""

from __future__ import annotations

from fastapi import APIRouter, FastAPI, HTTPException, Query

from app.calculators import CalculationError
from app.calculators import calculate_bmi as _bmi
from app.calculators import calculate_body_fat as _body_fat
from app.calculators import calculate_bmr as _bmr
from app.calculators import calculate_calories_burned as _calories_burned
from app.calculators import calculate_heart_rate_zones as _heart_rate_zones
from app.calculators import calculate_macros as _macros
from app.calculators import calculate_one_rep_max as _one_rep_max
from app.calculators import calculate_running_pace as _running_pace
from app.calculators import calculate_tdee as _tdee
from app.calculators import calculate_water_intake as _water_intake
from app.schemas import (
    BMICalculationRequest,
    BMICalculationResponse,
    BMRCalculationRequest,
    BMRCalculationResponse,
    BodyFatRequest,
    BodyFatResponse,
    CaloriesBurnedRequest,
    CaloriesBurnedResponse,
    HeartRateZonesRequest,
    HeartRateZonesResponse,
    MacrosCalculationRequest,
    MacrosCalculationResponse,
    OneRepMaxRequest,
    OneRepMaxResponse,
    RunningPaceRequest,
    RunningPaceResponse,
    TDEECalculationRequest,
    TDEECalculationResponse,
    WaterIntakeResponse,
)

DESCRIPTION = """
REST API с десятью реальными спортивно-медицинскими расчётами.

* **BMI** — индекс массы тела, категория и идеальный вес по росту.
* **BMR** — базовый метаболизм по Миффлину — Сан-Жеору.
* **TDEE** — суточные затраты с коэффициентом активности и коррекцией под цель.
* **Macros** — БЖУ в граммах и калориях по целевой калорийности.
* **Heart rate zones** — зоны пульса по Карвонену.
* **1RM** — одноповторный максимум по Эпли.
* **Running pace** — темп, скорость и прогноз по Ригелю.
* **Body fat** — процент жира по формуле ВМС США / U.S. Navy.
* **Calories burned** — затраты энергии по MET.
* **Water intake** — норма воды (GET с query-параметрами).

Все тела запросов строгие: неизвестные поля и строки вместо чисел возвращают **422**.
Ошибки физиологических ограничений (например, пульс покоя выше максимального)
возвращают **400** с пояснением в `detail`.
"""

ERROR_400 = {400: {"description": "Некорректные физиологические параметры"}}

app = FastAPI(
    title="Fitness & Nutrition Calculator API",
    description=DESCRIPTION,
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    openapi_tags=[
        {
            "name": "calculators",
            "description": "10 калькуляторов: 9 POST и 1 GET.",
        }
    ],
)

router = APIRouter(prefix="/calc", tags=["calculators"])


def _bad_request(exc: CalculationError) -> HTTPException:
    return HTTPException(status_code=400, detail=str(exc))


@router.post(
    "/bmi",
    response_model=BMICalculationResponse,
    summary="Индекс массы тела (BMI)",
    description="BMI = вес (кг) / рост² (м). Категории ВОЗ и диапазон веса при BMI 18.5–24.9.",
    responses=ERROR_400,
)
def bmi(body: BMICalculationRequest) -> dict:
    try:
        return _bmi(**body.model_dump(mode="json"))
    except CalculationError as exc:
        raise _bad_request(exc) from exc


@router.post(
    "/bmr",
    response_model=BMRCalculationResponse,
    summary="Базовый метаболизм (BMR)",
    description="Миффлин — Сан-Жеор: 10·вес + 6.25·рост(см) − 5·возраст + 5 (муж.)/−161 (жен.).",
    responses=ERROR_400,
)
def bmr(body: BMRCalculationRequest) -> dict:
    try:
        return _bmr(**body.model_dump(mode="json"))
    except CalculationError as exc:
        raise _bad_request(exc) from exc


@router.post(
    "/tdee",
    response_model=TDEECalculationResponse,
    summary="Суточная норма калорий (TDEE)",
    description=(
        "TDEE = BMR × коэффициент активности (1.2 / 1.375 / 1.55 / 1.725 / 1.9). "
        "Цель weight_loss/muscle_gain корректирует результат на ∓500 ккал."
    ),
    responses=ERROR_400,
)
def tdee(body: TDEECalculationRequest) -> dict:
    try:
        return _tdee(**body.model_dump(mode="json"))
    except CalculationError as exc:
        raise _bad_request(exc) from exc


@router.post(
    "/macros",
    response_model=MacrosCalculationResponse,
    summary="Дневная норма БЖУ",
    description=(
        "Белки и углеводы — 4 ккал/г, жиры — 9 ккал/г. Доли по цели: "
        "weight_loss 40/30/30, maintenance 30/30/40, muscle_gain 30/25/45."
    ),
    responses=ERROR_400,
)
def macros(body: MacrosCalculationRequest) -> dict:
    try:
        return _macros(**body.model_dump(mode="json"))
    except CalculationError as exc:
        raise _bad_request(exc) from exc


@router.post(
    "/heart-rate-zones",
    response_model=HeartRateZonesResponse,
    summary="Целевые зоны пульса",
    description=(
        "Метод Карвонена: HR = пульс покоя + интенсивность × (220 − возраст − пульс покоя). "
        "Зоны: 50–60, 60–70, 70–80, 80–90, 90–100%."
    ),
    responses=ERROR_400,
)
def heart_rate_zones(body: HeartRateZonesRequest) -> dict:
    try:
        return _heart_rate_zones(**body.model_dump(mode="json"))
    except CalculationError as exc:
        raise _bad_request(exc) from exc


@router.post(
    "/one-rep-max",
    response_model=OneRepMaxResponse,
    summary="Одноповторный максимум (1RM)",
    description="Формула Эпли: 1RM = вес × (1 + повторения / 30), повторения от 1 до 30.",
    responses=ERROR_400,
)
def one_rep_max(body: OneRepMaxRequest) -> dict:
    try:
        return _one_rep_max(**body.model_dump(mode="json"))
    except CalculationError as exc:
        raise _bad_request(exc) from exc


@router.post(
    "/running-pace",
    response_model=RunningPaceResponse,
    summary="Темп бега и прогноз по Ригелю",
    description=(
        "Темп = время / дистанцию, скорость = 60 / темп. "
        "Прогноз: T₂ = T₁ × (D₂ / D₁)^1.06 для 5 км, 10 км, полумарафона и марафона."
    ),
    responses=ERROR_400,
)
def running_pace(body: RunningPaceRequest) -> dict:
    try:
        return _running_pace(**body.model_dump(mode="json"))
    except CalculationError as exc:
        raise _bad_request(exc) from exc


@router.post(
    "/body-fat",
    response_model=BodyFatResponse,
    summary="Процент жира (U.S. Navy)",
    description=(
        "Формула ВМС США по росту, талии, шее и (для женщин) бёдрам; "
        "Дополнительно рассчитываются жировая и тощая масса."
    ),
    responses=ERROR_400,
)
def body_fat(body: BodyFatRequest) -> dict:
    try:
        return _body_fat(**body.model_dump(mode="json"))
    except CalculationError as exc:
        raise _bad_request(exc) from exc


@router.post(
    "/calories-burned",
    response_model=CaloriesBurnedResponse,
    summary="Сожжённые калории (MET)",
    description=(
        "ккал = MET × 3.5 × вес (кг) / 200 × длительность (мин). "
        "MET берётся из вида активности или задаётся полем met_value."
    ),
    responses=ERROR_400,
)
def calories_burned(body: CaloriesBurnedRequest) -> dict:
    try:
        return _calories_burned(**body.model_dump(mode="json"))
    except CalculationError as exc:
        raise _bad_request(exc) from exc


@router.get(
    "/water-intake",
    response_model=WaterIntakeResponse,
    summary="Норма воды в день",
    description=(
        "GET с query-параметрами. 35 мл/кг + 0.5 л за каждый час тренировки "
        "+ 0.5 л в жарком климате; стаканы по 250 мл округляются вверх."
    ),
    responses=ERROR_400,
)
def water_intake(
    weight_kg: float = Query(..., gt=0, le=500, description="Вес в килограммах.", examples=[70.0]),
    exercise_minutes: float = Query(
        0, ge=0, le=1440, description="Минуты тренировки в день.", examples=[60.0]
    ),
    hot_climate: bool = Query(False, description="Жаркий климат: true или false.", examples=[False]),
) -> dict:
    try:
        return _water_intake(
            weight_kg=weight_kg, exercise_minutes=exercise_minutes, hot_climate=hot_climate
        )
    except CalculationError as exc:
        raise _bad_request(exc) from exc


app.include_router(router)

__all__ = ["app", "router"]
