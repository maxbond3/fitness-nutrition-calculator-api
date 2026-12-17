"""Точные проверки формул и доменных граничных случаев."""

from __future__ import annotations

import math

import pytest

from app.calculators import (
    ACTIVITY_FACTORS,
    CalculationError,
    calculate_bmi,
    calculate_body_fat,
    calculate_bmr,
    calculate_calories_burned,
    calculate_heart_rate_zones,
    calculate_macros,
    calculate_one_rep_max,
    calculate_running_pace,
    calculate_tdee,
    calculate_water_intake,
)


# --- BMI ---------------------------------------------------------------------


def test_bmi_formula_categories_and_ideal_weight():
    result = calculate_bmi(height_m=1.75, weight_kg=70)

    assert result["bmi"] == pytest.approx(round(70 / 1.75**2, 2))
    assert result["bmi"] == 22.86
    assert result["category"] == "normal"
    assert result["ideal_weight_min_kg"] == pytest.approx(round(18.5 * 1.75**2, 2))
    assert result["ideal_weight_max_kg"] == pytest.approx(round(24.9 * 1.75**2, 2))


@pytest.mark.parametrize(
    ("weight", "expected"),
    [
        (55.0, "underweight"),
        (70.0, "normal"),
        (80.0, "overweight"),
        (95.0, "obese"),
    ],
)
def test_bmi_categories(weight, expected):
    assert calculate_bmi(height_m=1.75, weight_kg=weight)["category"] == expected


def test_bmi_boundaries_18_5_and_25():
    assert calculate_bmi(height_m=1.0, weight_kg=18.5)["category"] == "normal"
    assert calculate_bmi(height_m=1.0, weight_kg=25.0)["category"] == "overweight"


def test_bmi_zero_values_rejected_in_service():
    with pytest.raises(CalculationError, match="положительными"):
        calculate_bmi(height_m=0, weight_kg=70)


# --- BMR ---------------------------------------------------------------------


def test_bmr_mifflin_male_exact():
    result = calculate_bmr(sex="male", age=30, height_m=1.75, weight_kg=70)

    # 10*70 + 6.25*175 - 5*30 + 5 = 1648.75
    assert result["bmr"] == 1648.75
    assert result["formula"] == "Mifflin-St Jeor"


def test_bmr_mifflin_female_exact():
    result = calculate_bmr(sex="female", age=30, height_m=1.75, weight_kg=70)

    # 10*70 + 6.25*175 - 5*30 - 161 = 1482.75
    assert result["bmr"] == 1482.75


def test_bmr_rejects_unknown_sex():
    with pytest.raises(CalculationError, match="male или female"):
        calculate_bmr(sex="other", age=30, height_m=1.75, weight_kg=70)


# --- TDEE --------------------------------------------------------------------


@pytest.mark.parametrize("level", list(ACTIVITY_FACTORS))
def test_tdee_activity_factor_and_maintenance(level):
    result = calculate_tdee(
        sex="male", age=30, height_m=1.75, weight_kg=70, activity_level=level
    )

    assert result["bmr"] == 1648.75
    assert result["activity_factor"] == ACTIVITY_FACTORS[level]
    assert result["tdee"] == pytest.approx(round(1648.75 * ACTIVITY_FACTORS[level], 2))
    assert result["goal_adjustment"] == 0
    assert result["target_calories"] == result["tdee"]


@pytest.mark.parametrize(
    ("goal", "adjustment"),
    [("weight_loss", -500.0), ("maintenance", 0.0), ("muscle_gain", 500.0)],
)
def test_tdee_goal_adjustment(goal, adjustment):
    result = calculate_tdee(
        sex="male",
        age=30,
        height_m=1.75,
        weight_kg=70,
        activity_level="moderate",
        goal=goal,
    )

    assert result["goal_adjustment"] == adjustment
    assert result["target_calories"] == pytest.approx(
        round(1648.75 * 1.55 + adjustment, 2)
    )


def test_tdee_rejects_unknown_level_and_goal():
    with pytest.raises(CalculationError, match="активности"):
        calculate_tdee(
            sex="male", age=30, height_m=1.75, weight_kg=70, activity_level="extreme"
        )
    with pytest.raises(CalculationError, match="цель"):
        calculate_tdee(
            sex="male",
            age=30,
            height_m=1.75,
            weight_kg=70,
            activity_level="light",
            goal="unknown",
        )


# --- Macros -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("goal", "protein_g", "fat_g", "carb_g"),
    [
        ("weight_loss", 200.0, 66.67, 150.0),
        ("maintenance", 150.0, 66.67, 200.0),
        ("muscle_gain", 150.0, 55.56, 225.0),
    ],
)
def test_macros_grams_and_calories(goal, protein_g, fat_g, carb_g):
    result = calculate_macros(target_calories=2000, goal=goal)

    assert result["target_calories"] == 2000
    assert result["goal"] == goal
    assert result["proteins"]["grams"] == protein_g
    assert result["fats"]["grams"] == fat_g
    assert result["carbs"]["grams"] == carb_g
    assert result["proteins"]["calories"] + result["fats"]["calories"] + result["carbs"]["calories"] == pytest.approx(2000)


def test_macros_rejects_zero_and_unknown_goal():
    with pytest.raises(CalculationError, match="положительной"):
        calculate_macros(target_calories=0, goal="maintenance")
    with pytest.raises(CalculationError, match="цель"):
        calculate_macros(target_calories=2000, goal="unknown")


# --- Heart rate zones ---------------------------------------------------------


def test_heart_rate_zones_karvonen_exact():
    result = calculate_heart_rate_zones(age=30, resting_hr=60)

    assert result["hr_max"] == 190
    assert result["hr_reserve"] == 130
    assert [zone["name"] for zone in result["zones"]] == [
        "warm_up",
        "fat_burn",
        "aerobic",
        "anaerobic",
        "maximum",
    ]
    expected = [(125, 138), (138, 151), (151, 164), (164, 177), (177, 190)]
    for zone, (low, high) in zip(result["zones"], expected):
        assert zone["min_bpm"] == low
        assert zone["max_bpm"] == high
    assert [zone["min_pct"] for zone in result["zones"]] == [50, 60, 70, 80, 90]


def test_heart_rate_zones_rejects_non_positive_reserve():
    with pytest.raises(CalculationError, match="должен быть меньше"):
        calculate_heart_rate_zones(age=30, resting_hr=190)
    with pytest.raises(CalculationError, match="должен быть меньше"):
        calculate_heart_rate_zones(age=30, resting_hr=200)


# --- 1RM ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("reps", "expected"),
    [(1, 103.33), (5, 116.67), (10, 133.33), (30, 200.0)],
)
def test_one_rep_max_epley(reps, expected):
    result = calculate_one_rep_max(weight_kg=100, reps=reps)

    assert result["one_rep_max_kg"] == pytest.approx(round(100 * (1 + reps / 30), 2))
    assert result["one_rep_max_kg"] == expected


def test_one_rep_max_rejects_out_of_range():
    for reps in (0, 31):
        with pytest.raises(CalculationError, match="от 1 до 30"):
            calculate_one_rep_max(weight_kg=100, reps=reps)
    with pytest.raises(CalculationError, match="положительным"):
        calculate_one_rep_max(weight_kg=0, reps=5)


# --- Running pace / Riegel ----------------------------------------------------


def test_running_pace_and_riegel_predictions():
    result = calculate_running_pace(distance_km=10, time_minutes=50)

    assert result["pace_min_per_km"] == 5.0
    assert result["speed_kmh"] == 12.0
    assert set(result["predictions"]) == {"5k", "10k", "half_marathon", "marathon"}
    assert result["predictions"]["10k"]["time_minutes"] == 50.0
    assert result["predictions"]["10k"]["time_formatted"] == "00:50:00"
    for key, distance in (
        ("5k", 5.0),
        ("half_marathon", 21.0975),
        ("marathon", 42.195),
    ):
        expected = round(50 * (distance / 10) ** 1.06, 2)
        assert result["predictions"][key]["time_minutes"] == pytest.approx(expected)
        assert result["predictions"][key]["distance_km"] == distance
        assert result["predictions"][key]["pace_min_per_km"] == pytest.approx(
            round(expected / distance, 2)
        )


def test_running_pace_rejects_zero_values():
    with pytest.raises(CalculationError, match="положительными"):
        calculate_running_pace(distance_km=0, time_minutes=50)
    with pytest.raises(CalculationError, match="положительными"):
        calculate_running_pace(distance_km=10, time_minutes=0)


# --- Body fat -----------------------------------------------------------------


def test_body_fat_us_navy_male_exact():
    height_cm, waist, neck = 175.0, 82.0, 38.0
    denominator = (
        1.0324
        - 0.19077 * math.log10(waist - neck)
        + 0.15456 * math.log10(height_cm)
    )
    expected_bf = 495 / denominator - 450

    result = calculate_body_fat(
        sex="male", height_m=1.75, weight_kg=75, waist_cm=waist, neck_cm=neck
    )

    assert result["body_fat_percent"] == pytest.approx(round(expected_bf, 2))
    assert result["lean_mass_kg"] == pytest.approx(round(75 * (1 - expected_bf / 100), 2))
    assert result["fat_mass_kg"] == pytest.approx(round(75 - 75 * (1 - expected_bf / 100), 2))
    assert result["formula"] == "U.S. Navy (male)"


def test_body_fat_us_navy_female_exact():
    height_cm, waist, neck, hip = 165.0, 70.0, 32.0, 98.0
    denominator = (
        1.29579
        - 0.35004 * math.log10(waist + hip - neck)
        + 0.221 * math.log10(height_cm)
    )
    expected_bf = 495 / denominator - 450

    result = calculate_body_fat(
        sex="female",
        height_m=1.65,
        weight_kg=60,
        waist_cm=waist,
        neck_cm=neck,
        hip_cm=hip,
    )

    assert result["body_fat_percent"] == pytest.approx(round(expected_bf, 2))
    assert result["lean_mass_kg"] == pytest.approx(round(60 * (1 - expected_bf / 100), 2))
    assert result["formula"] == "U.S. Navy (female)"


def test_body_fat_rejects_invalid_measurements():
    with pytest.raises(CalculationError, match="талии"):
        calculate_body_fat(
            sex="male", height_m=1.75, weight_kg=75, waist_cm=30, neck_cm=40
        )
    with pytest.raises(CalculationError, match="бёдер"):
        calculate_body_fat(
            sex="female", height_m=1.65, weight_kg=60, waist_cm=70, neck_cm=32
        )


# --- Calories burned ----------------------------------------------------------


@pytest.mark.parametrize(
    ("activity", "weight", "minutes", "met", "expected"),
    [
        ("running", 70, 30, 8.0, 294.0),
        ("yoga", 60, 60, 2.5, 157.5),
        ("jumping_rope", 80, 15, 12.3, 258.3),
    ],
)
def test_calories_burned_met_formula(activity, weight, minutes, met, expected):
    result = calculate_calories_burned(
        activity=activity, weight_kg=weight, duration_min=minutes
    )

    assert result["calories_burned"] == pytest.approx(
        round(met * 3.5 * weight / 200 * minutes, 2)
    )
    assert result["calories_burned"] == expected
    assert result["met"] == met


def test_calories_burned_custom_met():
    result = calculate_calories_burned(
        activity="walking", weight_kg=70, duration_min=20, met_value=12.3
    )

    assert result["met"] == 12.3
    assert result["calories_burned"] == pytest.approx(round(12.3 * 3.5 * 70 / 200 * 20, 2))


def test_calories_burned_domain_errors():
    with pytest.raises(CalculationError, match="положительными"):
        calculate_calories_burned(activity="running", weight_kg=0, duration_min=30)
    with pytest.raises(CalculationError, match="MET"):
        calculate_calories_burned(
            activity="running", weight_kg=70, duration_min=30, met_value=0
        )
    with pytest.raises(CalculationError, match="активности"):
        calculate_calories_burned(activity="unknown", weight_kg=70, duration_min=30)


# --- Water intake -------------------------------------------------------------


@pytest.mark.parametrize(
    ("weight", "minutes", "hot", "expected_total", "expected_glasses"),
    [
        (70, 0, False, 2.45, 10),
        (70, 60, False, 2.95, 12),
        (70, 60, True, 3.45, 14),
        (100, 30, True, 4.25, 17),
    ],
)
def test_water_intake_formula(weight, minutes, hot, expected_total, expected_glasses):
    result = calculate_water_intake(
        weight_kg=weight, exercise_minutes=minutes, hot_climate=hot
    )

    assert result["base_water_l"] == pytest.approx(round(0.035 * weight, 2))
    assert result["exercise_water_l"] == pytest.approx(round(0.5 * minutes / 60, 2))
    assert result["climate_water_l"] == (0.5 if hot else 0.0)
    assert result["total_water_l"] == pytest.approx(expected_total)
    assert result["glasses_250ml"] == expected_glasses


def test_water_intake_domain_errors():
    with pytest.raises(CalculationError, match="положительным"):
        calculate_water_intake(weight_kg=0)
    with pytest.raises(CalculationError, match="отрицательными"):
        calculate_water_intake(weight_kg=70, exercise_minutes=-1)
