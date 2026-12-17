"""API-тесты: все 10 эндпоинтов, Swagger и ошибки 422/400."""

from __future__ import annotations

import math

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


BMI = {"height_m": 1.75, "weight_kg": 70}
BMR = {"sex": "male", "age": 30, "height_m": 1.75, "weight_kg": 70}
TDEE = {**BMR, "activity_level": "moderate", "goal": "weight_loss"}
MACROS = {"target_calories": 2000, "goal": "maintenance"}
HR = {"age": 30, "resting_hr": 60}
ONE_RM = {"weight_kg": 100, "reps": 5}
RUN = {"distance_km": 10, "time_minutes": 50}
BODY_FAT = {
    "sex": "male",
    "height_m": 1.75,
    "weight_kg": 75,
    "waist_cm": 82,
    "neck_cm": 38,
}
BURNED = {"activity": "running", "weight_kg": 70, "duration_min": 30}


def post(path: str, payload: dict):
    return client.post(f"/calc/{path}", json=payload)


# --- Инфраструктура -----------------------------------------------------------


def test_exactly_ten_calc_endpoints():
    paths = app.openapi()["paths"]
    assert len(paths) == 10
    assert {path for path in paths if path.startswith("/calc")} == {
        "/calc/bmi",
        "/calc/bmr",
        "/calc/tdee",
        "/calc/macros",
        "/calc/heart-rate-zones",
        "/calc/one-rep-max",
        "/calc/running-pace",
        "/calc/body-fat",
        "/calc/calories-burned",
        "/calc/water-intake",
    }
    methods = [method.upper() for item in paths.values() for method in item]
    assert methods.count("POST") == 9
    assert methods.count("GET") == 1


def test_swagger_and_openapi_available():
    assert client.get("/docs").status_code == 200
    schema = client.get("/openapi.json")
    assert schema.status_code == 200
    assert schema.json()["info"]["title"] == "Fitness & Nutrition Calculator API"
    assert len(schema.json()["paths"]) == 10


# --- 1. BMI -------------------------------------------------------------------


def test_bmi_endpoint():
    response = post("bmi", BMI)
    assert response.status_code == 200
    body = response.json()
    assert body["bmi"] == 22.86
    assert body["category"] == "normal"
    assert body["ideal_weight_min_kg"] == 56.66
    assert body["ideal_weight_max_kg"] == 76.26


# --- 2. BMR -------------------------------------------------------------------


def test_bmr_endpoint():
    response = post("bmr", BMR)
    assert response.status_code == 200
    assert response.json()["bmr"] == 1648.75


def test_bmr_endpoint_female():
    response = post("bmr", {**BMR, "sex": "female"})
    assert response.status_code == 200
    assert response.json()["bmr"] == 1482.75


# --- 3. TDEE ------------------------------------------------------------------


def test_tdee_endpoint():
    response = post("tdee", TDEE)
    assert response.status_code == 200
    body = response.json()
    assert body["bmr"] == 1648.75
    assert body["activity_factor"] == 1.55
    assert body["tdee"] == 2555.56
    assert body["goal_adjustment"] == -500
    assert body["target_calories"] == 2055.56


def test_tdee_default_goal_is_maintenance():
    payload = {key: value for key, value in TDEE.items() if key != "goal"}
    response = post("tdee", payload)
    assert response.status_code == 200
    assert response.json()["goal_adjustment"] == 0


# --- 4. Macros -----------------------------------------------------------------


def test_macros_endpoint():
    response = post("macros", MACROS)
    assert response.status_code == 200
    body = response.json()
    assert body["goal"] == "maintenance"
    assert body["proteins"] == {"calories": 600, "grams": 150, "share_percent": 30}
    assert body["fats"] == {"calories": 600, "grams": 66.67, "share_percent": 30}
    assert body["carbs"] == {"calories": 800, "grams": 200, "share_percent": 40}


# --- 5. Heart rate zones ------------------------------------------------------


def test_heart_rate_zones_endpoint():
    response = post("heart-rate-zones", HR)
    assert response.status_code == 200
    body = response.json()
    assert body["hr_max"] == 190
    assert body["hr_reserve"] == 130
    assert len(body["zones"]) == 5
    assert body["zones"][0]["min_bpm"] == 125
    assert body["zones"][-1]["max_bpm"] == 190


# --- 6. 1RM -------------------------------------------------------------------


def test_one_rep_max_endpoint():
    response = post("one-rep-max", ONE_RM)
    assert response.status_code == 200
    body = response.json()
    assert body["one_rep_max_kg"] == 116.67
    assert body["reps"] == 5


# --- 7. Running pace ----------------------------------------------------------


def test_running_pace_endpoint():
    response = post("running-pace", RUN)
    assert response.status_code == 200
    body = response.json()
    assert body["pace_min_per_km"] == 5
    assert body["speed_kmh"] == 12
    assert set(body["predictions"]) == {"5k", "10k", "half_marathon", "marathon"}
    assert body["predictions"]["10k"]["time_formatted"] == "00:50:00"
    assert body["predictions"]["marathon"]["distance_km"] == pytest.approx(42.195)


# --- 8. Body fat --------------------------------------------------------------


def test_body_fat_endpoint_male():
    response = post("body-fat", BODY_FAT)
    assert response.status_code == 200
    body = response.json()
    denominator = 1.0324 - 0.19077 * math.log10(82 - 38) + 0.15456 * math.log10(175)
    expected_bf = 495 / denominator - 450
    assert body["body_fat_percent"] == pytest.approx(round(expected_bf, 2))
    assert body["lean_mass_kg"] + body["fat_mass_kg"] == pytest.approx(75)


def test_body_fat_endpoint_female():
    payload = {
        **BODY_FAT,
        "sex": "female",
        "height_m": 1.65,
        "weight_kg": 60,
        "waist_cm": 70,
        "neck_cm": 32,
        "hip_cm": 98,
    }
    response = post("body-fat", payload)
    assert response.status_code == 200
    assert 0 < response.json()["body_fat_percent"] < 100


# --- 9. Calories burned -------------------------------------------------------


def test_calories_burned_endpoint():
    response = post("calories-burned", BURNED)
    assert response.status_code == 200
    body = response.json()
    assert body["met"] == 8
    assert body["calories_burned"] == 294


def test_calories_burned_custom_met_endpoint():
    response = post("calories-burned", {**BURNED, "met_value": 12.3})
    assert response.status_code == 200
    assert response.json()["met"] == 12.3


# --- 10. Water intake (GET) ---------------------------------------------------


def test_water_intake_endpoint():
    response = client.get(
        "/calc/water-intake",
        params={"weight_kg": 70, "exercise_minutes": 60, "hot_climate": "true"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["base_water_l"] == 2.45
    assert body["exercise_water_l"] == 0.5
    assert body["hot_climate"] is True
    assert body["total_water_l"] == 3.45
    assert body["glasses_250ml"] == 14


def test_water_intake_defaults():
    response = client.get("/calc/water-intake", params={"weight_kg": 70})
    assert response.status_code == 200
    body = response.json()
    assert body["exercise_minutes"] == 0
    assert body["hot_climate"] is False
    assert body["total_water_l"] == 2.45
    assert body["glasses_250ml"] == 10


# --- Ошибки схемы: 422 ---------------------------------------------------------


@pytest.mark.parametrize(
    ("path", "payload"),
    [
        ("bmi", {"height_m": -1.75, "weight_kg": 70}),
        ("bmi", {"height_m": 1.75, "weight_kg": 0}),
        ("bmi", {"height_m": 3.0, "weight_kg": 70}),
        ("bmi", {"height_m": 1.75, "weight_kg": "70"}),
        ("bmi", {**BMI, "unknown_field": 1}),
        ("bmr", {**BMR, "age": 15}),
        ("bmr", {**BMR, "age": 101}),
        ("bmr", {**BMR, "sex": "unknown"}),
        ("tdee", {**TDEE, "activity_level": "extreme"}),
        ("tdee", {**TDEE, "goal": "unknown"}),
        ("macros", {"target_calories": 0, "goal": "maintenance"}),
        ("macros", {"target_calories": -100, "goal": "maintenance"}),
        ("heart-rate-zones", {"age": 30, "resting_hr": -10}),
        ("one-rep-max", {"weight_kg": 100, "reps": 0}),
        ("one-rep-max", {"weight_kg": 100, "reps": 31}),
        ("one-rep-max", {"weight_kg": -100, "reps": 5}),
        ("running-pace", {"distance_km": 0, "time_minutes": 50}),
        ("running-pace", {"distance_km": 10, "time_minutes": -1}),
        ("body-fat", {**BODY_FAT, "sex": "female"}),  # без hip_cm
        ("body-fat", {**BODY_FAT, "waist_cm": -82}),
        ("calories-burned", {**BURNED, "duration_min": 0}),
        ("calories-burned", {**BURNED, "activity": "unknown"}),
        ("calories-burned", {**BURNED, "met_value": 0}),
    ],
)
def test_invalid_payloads_return_422(path, payload):
    response = post(path, payload)
    assert response.status_code == 422, response.text
    assert isinstance(response.json()["detail"], list)


@pytest.mark.parametrize(
    "params",
    [
        {"weight_kg": -70},
        {"weight_kg": 0},
        {"weight_kg": 70, "exercise_minutes": -1},
        {"weight_kg": 70, "hot_climate": "maybe"},
    ],
)
def test_invalid_query_params_return_422(params):
    response = client.get("/calc/water-intake", params=params)
    assert response.status_code == 422, response.text


# --- Ошибки домена: 400 --------------------------------------------------------


def test_heart_rate_domain_error_returns_400():
    # age=100 -> HR_max=120; resting_hr=120 proходит схему, но резерв пульса = 0
    response = post("heart-rate-zones", {"age": 100, "resting_hr": 120})
    assert response.status_code == 400
    assert "пульс в покое" in response.json()["detail"].lower()


def test_body_fat_domain_error_returns_400():
    response = post("body-fat", {**BODY_FAT, "waist_cm": 30, "neck_cm": 40})
    assert response.status_code == 400
    assert "талии" in response.json()["detail"].lower()
