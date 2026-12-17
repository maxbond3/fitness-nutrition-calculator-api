"""Чистые функции спортивно-медицинских расчётов.

Никакой бизнес-логики в роутах: функции принимают уже валидированные значения,
возвращают словари и при некорректных физиологических параметрах выбрасывают
CalculationError (роуты превращают её в HTTP 400).
"""

from __future__ import annotations

import math
from enum import Enum
from typing import Any

ACTIVITY_FACTORS = {
    "sedentary": 1.2,
    "light": 1.375,
    "moderate": 1.55,
    "active": 1.725,
    "very_active": 1.9,
}

GOAL_ADJUSTMENTS = {
    "weight_loss": -500.0,
    "maintenance": 0.0,
    "muscle_gain": 500.0,
}

MACRO_SPLITS = {
    "weight_loss": {"proteins": 0.4, "fats": 0.3, "carbs": 0.3},
    "maintenance": {"proteins": 0.3, "fats": 0.3, "carbs": 0.4},
    "muscle_gain": {"proteins": 0.3, "fats": 0.25, "carbs": 0.45},
}

KCAL_PER_GRAM = {"proteins": 4.0, "fats": 9.0, "carbs": 4.0}

HEART_RATE_ZONES = (
    ("warm_up", "Разминка", 0.5, 0.6),
    ("fat_burn", "Жиросжигание", 0.6, 0.7),
    ("aerobic", "Аэробная", 0.7, 0.8),
    ("anaerobic", "Анаэробная", 0.8, 0.9),
    ("maximum", "Максимальная", 0.9, 1.0),
)

RIEGEL_EXPONENT = 1.06
RACE_DISTANCES = {
    "5k": 5.0,
    "10k": 10.0,
    "half_marathon": 21.0975,
    "marathon": 42.195,
}

MET_VALUES = {
    "walking": 3.0,
    "running": 8.0,
    "cycling": 7.5,
    "swimming": 7.0,
    "strength_training": 5.0,
    "yoga": 2.5,
    "jumping_rope": 12.3,
    "hiking": 6.0,
}


class CalculationError(ValueError):
    """Ошибка доменных ограничений формулы (не ошибка схемы запроса)."""


def _value(value: Any) -> Any:
    """Привести str-Enum к строке, оставив обычные значения без изменений."""
    return value.value if isinstance(value, Enum) else value


def _r(value: float, digits: int = 2) -> float:
    return round(float(value), digits)


def _format_duration(minutes: float) -> str:
    total_seconds = int(round(float(minutes) * 60))
    hours, remainder = divmod(total_seconds, 3600)
    mins, secs = divmod(remainder, 60)
    return f"{hours:02d}:{mins:02d}:{secs:02d}"


def calculate_bmi(*, height_m: float, weight_kg: float) -> dict[str, Any]:
    """BMI = weight / height²; идеальный вес рассчитывается по BMI 18.5–24.9."""
    if height_m <= 0 or weight_kg <= 0:
        raise CalculationError("Рост и вес должны быть положительными")

    bmi = weight_kg / (height_m**2)
    if bmi < 18.5:
        category, description = "underweight", "Недостаточная масса тела"
    elif bmi < 25:
        category, description = "normal", "Нормальная масса тела"
    elif bmi < 30:
        category, description = "overweight", "Избыточная масса тела"
    else:
        category, description = "obese", "Ожирение"

    return {
        "bmi": _r(bmi),
        "category": category,
        "category_description": description,
        "ideal_weight_min_kg": _r(18.5 * height_m**2),
        "ideal_weight_max_kg": _r(24.9 * height_m**2),
    }


def calculate_bmr(*, sex: Any, age: int, height_m: float, weight_kg: float) -> dict[str, Any]:
    """Формула Миффлина — Сан-Жеора: 10·w + 6.25·h − 5·age + s."""
    if height_m <= 0 or weight_kg <= 0 or age <= 0:
        raise CalculationError("Рост, вес и возраст должны быть положительными")

    sex_value = _value(sex)
    if sex_value not in ("male", "female"):
        raise CalculationError("Пол должен быть male или female")
    sex_correction = 5 if sex_value == "male" else -161
    bmr = 10 * weight_kg + 6.25 * (height_m * 100) - 5 * age + sex_correction
    if bmr <= 0:
        raise CalculationError("Получен некорректный BMR: проверьте параметры")

    return {"bmr": _r(bmr), "formula": "Mifflin-St Jeor"}


def calculate_tdee(
    *,
    sex: Any,
    age: int,
    height_m: float,
    weight_kg: float,
    activity_level: Any,
    goal: Any = "maintenance",
) -> dict[str, Any]:
    """TDEE = BMR × коэффициент активности; цель добавляет/убирает 500 ккал."""
    level = _value(activity_level)
    if level not in ACTIVITY_FACTORS:
        raise CalculationError(f"Неизвестный уровень активности: {level}")

    goal_value = _value(goal)
    if goal_value not in GOAL_ADJUSTMENTS:
        raise CalculationError(f"Неизвестная цель: {goal_value}")

    bmr = calculate_bmr(sex=sex, age=age, height_m=height_m, weight_kg=weight_kg)["bmr"]
    factor = ACTIVITY_FACTORS[level]
    tdee = bmr * factor
    adjustment = GOAL_ADJUSTMENTS[goal_value]

    return {
        "bmr": _r(bmr),
        "activity_factor": factor,
        "tdee": _r(tdee),
        "goal_adjustment": adjustment,
        "target_calories": _r(tdee + adjustment),
    }


def calculate_macros(*, target_calories: float, goal: Any) -> dict[str, Any]:
    """БЖУ из долей калорий: белки/углеводы 4 ккал/г, жиры 9 ккал/г."""
    if target_calories <= 0:
        raise CalculationError("Целевая калорийность должна быть положительной")

    goal_value = _value(goal)
    if goal_value not in MACRO_SPLITS:
        raise CalculationError(f"Неизвестная цель: {goal_value}")

    splits = MACRO_SPLITS[goal_value]
    result: dict[str, Any] = {
        "target_calories": _r(target_calories),
        "goal": goal_value,
    }
    for name in ("proteins", "fats", "carbs"):
        calories = target_calories * splits[name]
        result[name] = {
            "calories": _r(calories),
            "grams": _r(calories / KCAL_PER_GRAM[name]),
            "share_percent": _r(splits[name] * 100),
        }
    return result


def calculate_heart_rate_zones(*, age: int, resting_hr: float) -> dict[str, Any]:
    """Метод Карвонена: HR_target = HR_rest + intensity × (220 − age − HR_rest)."""
    hr_max = 220 - age
    hr_reserve = hr_max - resting_hr
    if hr_reserve <= 0:
        raise CalculationError(
            f"Пульс в покое ({resting_hr}) должен быть меньше максимального ({hr_max})"
        )

    zones = []
    for name, description, low, high in HEART_RATE_ZONES:
        zones.append(
            {
                "name": name,
                "description": description,
                "min_pct": _r(low * 100, 1),
                "max_pct": _r(high * 100, 1),
                "min_bpm": _r(resting_hr + low * hr_reserve, 1),
                "max_bpm": _r(resting_hr + high * hr_reserve, 1),
            }
        )

    return {
        "age": age,
        "resting_hr": _r(resting_hr, 1),
        "hr_max": _r(hr_max, 1),
        "hr_reserve": _r(hr_reserve, 1),
        "zones": zones,
    }


def calculate_one_rep_max(*, weight_kg: float, reps: int) -> dict[str, Any]:
    """Формула Эпли: 1RM = weight × (1 + reps / 30)."""
    if weight_kg <= 0:
        raise CalculationError("Рабочий вес должен быть положительным")
    if not 1 <= reps <= 30:
        raise CalculationError("Количество повторений должно быть от 1 до 30")

    one_rep_max = weight_kg * (1 + reps / 30)
    return {
        "weight_kg": _r(weight_kg),
        "reps": reps,
        "one_rep_max_kg": _r(one_rep_max),
        "formula": "weight × (1 + reps / 30)",
    }


def calculate_running_pace(*, distance_km: float, time_minutes: float) -> dict[str, Any]:
    """Формула Ригеля: T₂ = T₁ × (D₂ / D₁)^1.06."""
    if distance_km <= 0 or time_minutes <= 0:
        raise CalculationError("Дистанция и время должны быть положительными")

    pace = time_minutes / distance_km
    speed = 60 / pace
    predictions = {}
    for key, race_distance in RACE_DISTANCES.items():
        race_time = time_minutes * (race_distance / distance_km) ** RIEGEL_EXPONENT
        predictions[key] = {
            "distance_km": race_distance,
            "time_minutes": _r(race_time),
            "time_formatted": _format_duration(race_time),
            "pace_min_per_km": _r(race_time / race_distance),
        }

    return {
        "distance_km": _r(distance_km),
        "time_minutes": _r(time_minutes),
        "pace_min_per_km": _r(pace),
        "speed_kmh": _r(speed),
        "predictions": predictions,
    }


def calculate_body_fat(
    *,
    sex: Any,
    height_m: float,
    weight_kg: float,
    waist_cm: float,
    neck_cm: float,
    hip_cm: float | None = None,
) -> dict[str, Any]:
    """Формула ВМС США / U.S. Navy (все обхваты в сантиметрах)."""
    if min(height_m, weight_kg, waist_cm, neck_cm) <= 0:
        raise CalculationError("Рост, вес и обхваты должны быть положительными")
    if waist_cm <= neck_cm:
        raise CalculationError("Обхват талии должен быть больше обхвата шеи")

    height_cm = height_m * 100
    sex_value = _value(sex)
    if sex_value == "male":
        denominator = (
            1.0324
            - 0.19077 * math.log10(waist_cm - neck_cm)
            + 0.15456 * math.log10(height_cm)
        )
        formula = "U.S. Navy (male)"
    elif sex_value == "female":
        if hip_cm is None or hip_cm <= 0:
            raise CalculationError("Для женщин обязателен положительный обхват бёдер (hip_cm)")
        denominator = (
            1.29579
            - 0.35004 * math.log10(waist_cm + hip_cm - neck_cm)
            + 0.22100 * math.log10(height_cm)
        )
        formula = "U.S. Navy (female)"
    else:
        raise CalculationError("Пол должен быть male или female")

    if denominator <= 0:
        raise CalculationError("Некорректные обхваты: проверьте измерения")
    body_fat = 495 / denominator - 450
    if not 0 < body_fat < 100:
        raise CalculationError("Некорректные обхваты: процент жира вне диапазона 0–100%")

    lean_mass = weight_kg * (1 - body_fat / 100)
    return {
        "body_fat_percent": _r(body_fat),
        "lean_mass_kg": _r(lean_mass),
        "fat_mass_kg": _r(weight_kg - lean_mass),
        "formula": formula,
    }


def calculate_calories_burned(
    *, activity: Any, weight_kg: float, duration_min: float, met_value: float | None = None
) -> dict[str, Any]:
    """MET-формула: ккал = MET × 3.5 × вес_кг / 200 × минуты."""
    if weight_kg <= 0 or duration_min <= 0:
        raise CalculationError("Вес и длительность должны быть положительными")

    activity_value = _value(activity)
    if met_value is not None:
        if met_value <= 0:
            raise CalculationError("Коэффициент MET должен быть положительным")
        met = met_value
    else:
        if activity_value not in MET_VALUES:
            raise CalculationError(f"Неизвестный вид активности: {activity_value}")
        met = MET_VALUES[activity_value]

    return {
        "activity": activity_value,
        "met": _r(met),
        "weight_kg": _r(weight_kg),
        "duration_min": _r(duration_min),
        "calories_burned": _r(met * 3.5 * weight_kg / 200 * duration_min),
    }


def calculate_water_intake(
    *, weight_kg: float, exercise_minutes: float = 0.0, hot_climate: bool = False
) -> dict[str, Any]:
    """35 мл/кг + 0.5 л за каждый час тренировки + 0.5 л в жару."""
    if weight_kg <= 0:
        raise CalculationError("Вес должен быть положительным")
    if exercise_minutes < 0:
        raise CalculationError("Минуты тренировки не могут быть отрицательными")

    base = 0.035 * weight_kg
    exercise = 0.5 * (exercise_minutes / 60)
    climate = 0.5 if hot_climate else 0.0
    total = base + exercise + climate

    return {
        "weight_kg": _r(weight_kg),
        "exercise_minutes": _r(exercise_minutes, 1),
        "hot_climate": bool(hot_climate),
        "base_water_l": _r(base),
        "exercise_water_l": _r(exercise),
        "climate_water_l": _r(climate),
        "total_water_l": _r(total),
        "glasses_250ml": math.ceil(total / 0.25),
    }
