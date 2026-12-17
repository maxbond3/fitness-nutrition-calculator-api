"""Pydantic-схемы запросов и ответов для калькуляторов.

Все входные модели строгие: лишние поля запрещены, строки не преобразуются
в числа/булевы значения, что даёт предсказуемые ошибки 422.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator

COMMON_DESCRIPTION = "Все размеры указаны в метрах и килограммах, если не оговорено иное."


class StrictModel(BaseModel):
    """Базовая модель с жёсткой валидацией входных данных."""

    model_config = ConfigDict(extra="forbid", strict=True, validate_assignment=True)


class Sex(str, Enum):
    male = "male"
    female = "female"


class ActivityLevel(str, Enum):
    sedentary = "sedentary"
    light = "light"
    moderate = "moderate"
    active = "active"
    very_active = "very_active"


class Goal(str, Enum):
    weight_loss = "weight_loss"
    maintenance = "maintenance"
    muscle_gain = "muscle_gain"


class ActivityType(str, Enum):
    walking = "walking"
    running = "running"
    cycling = "cycling"
    swimming = "swimming"
    strength_training = "strength_training"
    yoga = "yoga"
    jumping_rope = "jumping_rope"
    hiking = "hiking"


# --- POST /calc/bmi -----------------------------------------------------------


class BMICalculationRequest(StrictModel):
    height_m: float = Field(
        ...,
        ge=0.5,
        le=2.5,
        description="Рост в метрах (0.5–2.5 м).",
        examples=[1.75],
    )
    weight_kg: float = Field(
        ...,
        ge=1.0,
        le=500.0,
        description="Масса тела в килограммах (1–500 кг).",
        examples=[70.0],
    )


class BMICalculationResponse(BaseModel):
    bmi: float = Field(description="Индекс массы тела, weight / height².")
    category: str = Field(description="Категория: underweight / normal / overweight / obese.")
    category_description: str = Field(description="Описание категории на русском языке.")
    ideal_weight_min_kg: float = Field(description="Нижняя граница нормального веса (BMI 18.5).")
    ideal_weight_max_kg: float = Field(description="Верхняя граница нормального веса (BMI 24.9).")


# --- POST /calc/bmr -----------------------------------------------------------


class BMRCalculationRequest(StrictModel):
    sex: Sex = Field(strict=False, description="Пол: male или female.")
    age: int = Field(..., ge=16, le=100, description="Возраст в годах (16–100).", examples=[30])
    height_m: float = Field(..., ge=0.5, le=2.5, description="Рост в метрах.", examples=[1.75])
    weight_kg: float = Field(..., ge=1.0, le=500.0, description="Вес в килограммах.", examples=[70.0])


class BMRCalculationResponse(BaseModel):
    bmr: float = Field(description="Базовый метаболизм, ккал/сутки.")
    formula: str = Field(description="Использованная формула.")


# --- POST /calc/tdee ----------------------------------------------------------


class TDEECalculationRequest(StrictModel):
    sex: Sex = Field(strict=False, description="Пол: male или female.")
    age: int = Field(..., ge=16, le=100, description="Возраст в годах (16–100).", examples=[30])
    height_m: float = Field(..., ge=0.5, le=2.5, description="Рост в метрах.", examples=[1.75])
    weight_kg: float = Field(..., ge=1.0, le=500.0, description="Вес в килограммах.", examples=[70.0])
    activity_level: ActivityLevel = Field(
        strict=False,
        description=(
            "Уровень активности: sedentary (×1.2), light (×1.375), moderate (×1.55), "
            "active (×1.725), very_active (×1.9)."
        ),
        examples=["moderate"],
    )
    goal: Goal = Field(
        default=Goal.maintenance,
        strict=False,
        description="Цель: weight_loss (−500 ккал), maintenance (0), muscle_gain (+500 ккал).",
        examples=["maintenance"],
    )


class TDEECalculationResponse(BaseModel):
    bmr: float = Field(description="Базовый метаболизм, ккал/сутки.")
    activity_factor: float = Field(description="Коэффициент активности.")
    tdee: float = Field(description="Суточные затраты энергии без коррекции цели, ккал/сутки.")
    goal_adjustment: float = Field(description="Коррекция под цель, ккал/сутки.")
    target_calories: float = Field(description="Рекомендуемая калорийность, ккал/сутки.")


# --- POST /calc/macros --------------------------------------------------------


class MacrosCalculationRequest(StrictModel):
    target_calories: float = Field(
        ...,
        gt=0,
        le=20_000,
        description="Целевая калорийность в сутки, ккал (больше 0, максимум 20000).",
        examples=[2000.0],
    )
    goal: Goal = Field(
        strict=False,
        description=(
            "Цель определяет доли БЖУ: weight_loss 40/30/30, maintenance 30/30/40, "
            "muscle_gain 30/25/45."
        ),
        examples=["maintenance"],
    )


class MacroNutrient(BaseModel):
    calories: float = Field(description="Калории за счёт макронутриента, ккал.")
    grams: float = Field(description="Количество макронутриента, г.")
    share_percent: float = Field(description="Доля от целевой калорийности, %.")


class MacrosCalculationResponse(BaseModel):
    target_calories: float = Field(description="Целевая калорийность, ккал.")
    goal: Goal = Field(description="Выбранная цель.")
    proteins: MacroNutrient = Field(description="Белки (4 ккал/г).")
    fats: MacroNutrient = Field(description="Жиры (9 ккал/г).")
    carbs: MacroNutrient = Field(description="Углеводы (4 ккал/г).")


# --- POST /calc/heart-rate-zones ----------------------------------------------


class HeartRateZonesRequest(StrictModel):
    age: int = Field(..., ge=16, le=100, description="Возраст в годах (16–100).", examples=[30])
    resting_hr: float = Field(
        ...,
        ge=30,
        le=120,
        description="Пульс в покое, ударов в минуту (30–120). Должен быть меньше 220 − age.",
        examples=[60.0],
    )


class HeartRateZone(BaseModel):
    name: str = Field(description="Код зоны: warm_up / fat_burn / aerobic / anaerobic / maximum.")
    description: str = Field(description="Название зоны на русском языке.")
    min_pct: float = Field(description="Нижняя граница интенсивности от резерва пульса, %.")
    max_pct: float = Field(description="Верхняя граница интенсивности от резерва пульса, %.")
    min_bpm: float = Field(description="Нижняя граница пульса, уд/мин.")
    max_bpm: float = Field(description="Верхняя граница пульса, уд/мин.")


class HeartRateZonesResponse(BaseModel):
    age: int = Field(description="Возраст.")
    resting_hr: float = Field(description="Пульс в покое, уд/мин.")
    hr_max: float = Field(description="Максимальный пульс по формуле 220 − age.")
    hr_reserve: float = Field(description="Резерв пульса: hr_max − resting_hr.")
    zones: list[HeartRateZone] = Field(description="Пять целевых зон пульса.")


# --- POST /calc/one-rep-max ---------------------------------------------------


class OneRepMaxRequest(StrictModel):
    weight_kg: float = Field(
        ..., gt=0, le=1000, description="Рабочий вес в килограммах (больше 0).", examples=[100.0]
    )
    reps: int = Field(..., ge=1, le=30, description="Количество повторений (1–30).", examples=[5])


class OneRepMaxResponse(BaseModel):
    weight_kg: float = Field(description="Рабочий вес.")
    reps: int = Field(description="Количество повторений.")
    one_rep_max_kg: float = Field(description="Расчётный одноповторный максимум, кг.")
    formula: str = Field(description="Формула Эпли: weight × (1 + reps / 30).")


# --- POST /calc/running-pace --------------------------------------------------


class RunningPaceRequest(StrictModel):
    distance_km: float = Field(
        ..., gt=0, le=1000, description="Пройденная дистанция в км (больше 0).", examples=[10.0]
    )
    time_minutes: float = Field(
        ..., gt=0, le=10080, description="Время на дистанции в минутах (больше 0).", examples=[50.0]
    )


class RacePrediction(BaseModel):
    distance_km: float = Field(description="Дистанция прогноза, км.")
    time_minutes: float = Field(description="Прогнозируемое время, минуты.")
    time_formatted: str = Field(description="Прогнозируемое время в формате ЧЧ:ММ:СС.")
    pace_min_per_km: float = Field(description="Прогнозируемый темп, мин/км.")


class RunningPaceResponse(BaseModel):
    distance_km: float = Field(description="Исходная дистанция, км.")
    time_minutes: float = Field(description="Исходное время, минуты.")
    pace_min_per_km: float = Field(description="Текущий темп, мин/км.")
    speed_kmh: float = Field(description="Средняя скорость, км/ч.")
    predictions: dict[str, RacePrediction] = Field(
        description="Прогнозы: 5k, 10k, half_marathon, marathon."
    )


# --- POST /calc/body-fat ------------------------------------------------------


class BodyFatRequest(StrictModel):
    sex: Sex = Field(strict=False, description="Пол: male или female.")
    height_m: float = Field(..., ge=0.5, le=2.5, description="Рост в метрах.", examples=[1.75])
    weight_kg: float = Field(..., ge=1.0, le=500.0, description="Вес в килограммах.", examples=[75.0])
    waist_cm: float = Field(
        ..., ge=10, le=300, description="Обхват талии в сантиметрах.", examples=[82.0]
    )
    neck_cm: float = Field(
        ..., ge=10, le=100, description="Обхват шеи в сантиметрах.", examples=[38.0]
    )
    hip_cm: float | None = Field(
        default=None,
        ge=10,
        le=300,
        description="Обхват бёдер в сантиметрах. Обязателен для female, игнорируется для male.",
        examples=[98.0],
    )

    @model_validator(mode="after")
    def check_required_hip(self) -> BodyFatRequest:
        if self.sex is Sex.female and self.hip_cm is None:
            raise ValueError("hip_cm обязателен для женщин: укажите обхват бёдер")
        return self


class BodyFatResponse(BaseModel):
    body_fat_percent: float = Field(description="Процент жира в организме, %.")
    lean_mass_kg: float = Field(description="Сухая мышечная (тощая) масса, кг.")
    fat_mass_kg: float = Field(description="Масса жира, кг.")
    formula: str = Field(description="Формула ВМС США / U.S. Navy.")


# --- POST /calc/calories-burned ------------------------------------------------


class CaloriesBurnedRequest(StrictModel):
    activity: ActivityType = Field(
        strict=False,
        description=(
            "Вид активности и его MET: walking 3.0, running 8.0, cycling 7.5, swimming 7.0, "
            "strength_training 5.0, yoga 2.5, jumping_rope 12.3, hiking 6.0."
        ),
        examples=["running"],
    )
    weight_kg: float = Field(..., ge=1.0, le=500.0, description="Вес в килограммах.", examples=[70.0])
    duration_min: float = Field(
        ..., gt=0, le=1440, description="Длительность тренировки в минутах (больше 0).", examples=[30.0]
    )
    met_value: float | None = Field(
        default=None,
        gt=0,
        le=30,
        description="Необязательное переопределение коэффициента MET (0 < MET ≤ 30).",
        examples=[8.3],
    )


class CaloriesBurnedResponse(BaseModel):
    activity: ActivityType = Field(description="Вид активности.")
    met: float = Field(description="Использованный коэффициент MET.")
    weight_kg: float = Field(description="Вес.")
    duration_min: float = Field(description="Длительность, минуты.")
    calories_burned: float = Field(description="Сожжённые калории, ккал.")


# --- GET /calc/water-intake ----------------------------------------------------


class WaterIntakeResponse(BaseModel):
    weight_kg: float = Field(description="Вес.")
    exercise_minutes: float = Field(description="Минуты тренировки в день.")
    hot_climate: bool = Field(description="Жаркий климат.")
    base_water_l: float = Field(description="Базовая норма: 35 мл на кг веса, л.")
    exercise_water_l: float = Field(description="Дополнительная вода за тренировку: 0.5 л/час, л.")
    climate_water_l: float = Field(description="Дополнительная вода в жару: 0.5 л, л.")
    total_water_l: float = Field(description="Итого рекомендуемая норма, л/сутки.")
    glasses_250ml: int = Field(description="Эквивалент в стаканах по 250 мл (округление вверх).")
