"""/predict: structured health profile and deterministic red flags.

Run from backend/:  pytest tests/test_predict_profile.py -v

Claude is replaced with a fake, so these run offline. The ML model is stubbed
out too, to show red flags don't depend on it.
"""

import anthropic
import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.prediction import engine, ml_model
from app.prediction.claude_client import build_user_content
from app.schemas.prediction import PatientProfile, PredictionResult, SymptomInput

client = TestClient(app)
URL = "/api/v1/predict"

# The shape the app sends (frontend/src/intake/request.ts)
PROFILE = {
    "blood_pressure": "high",
    "smoking_status": "former",
    "medications": [
        {"name": "Lisinopril", "frequency": "once daily", "dosage": 10, "unit": "mg",
         "route": "oral", "prescribed": True},
    ],
    "medication_names": ["Vitamin D3"],
    "allergies": [{"allergen": "Penicillin", "category": "medication"}],
    "conditions": [{"name": "Hypertension"}],
}


def mild_result(**overrides) -> PredictionResult:
    fields = dict(
        conditions=[{
            "name": "Common cold", "likelihood": "medium", "description": "A viral infection.",
            "matching_symptoms": ["Cough"], "rationale": "Cough without fever.",
        }],
        urgency="self_care",
        next_step="Rest at home",
        recommended_specialty="Primary care",
        advice="Drink fluids and rest.",
        warning_signs=["Fever above 101°F"],
    )
    fields.update(overrides)
    return PredictionResult(**fields)


@pytest.fixture
def no_model(monkeypatch):
    monkeypatch.setattr(ml_model, "_load", lambda: None)


@pytest.fixture
def fake_claude(monkeypatch):
    """Records what Claude was given; returns `fake_claude.result` (or raises it)."""

    class Fake:
        result: PredictionResult | Exception = mild_result()
        calls: list = []

    async def fake(data, ranking, red_flags=()):
        Fake.calls.append({"data": data, "red_flags": red_flags})
        if isinstance(Fake.result, Exception):
            raise Fake.result
        return Fake.result

    monkeypatch.setattr(engine, "analyze_symptoms", fake)
    Fake.calls = []
    return Fake


# ---------------------------------------------------------------------------
# Structured profile
# ---------------------------------------------------------------------------

def test_profile_reaches_claude_as_readable_lines():
    data = SymptomInput(symptoms=["Cough"], profile=PROFILE)
    content = build_user_content(data, ml_model.Ranking())
    assert content["health_profile"] == {
        "blood_pressure": "high",
        "smoking": "former",
        "medications": [
            "Lisinopril 10 mg, oral, once daily (prescribed)",
            "Vitamin D3 (dose and frequency not given)",
        ],
        "allergies": ["Penicillin (medication) - unknown"],
        "conditions": ["Hypertension - not sure, diagnosed"],
    }


def test_profile_is_optional():
    content = build_user_content(SymptomInput(symptoms=["Cough"]), ml_model.Ranking())
    assert content["health_profile"] is None
    assert PatientProfile().summary()["medications"] == []


def test_predict_accepts_profile(no_model, fake_claude):
    r = client.post(URL, json={"symptoms": ["Cough"], "profile": PROFILE})
    assert r.status_code == 200
    profile = fake_claude.calls[0]["data"].profile
    assert profile.medications[0].dosage == 10
    assert profile.medication_names == ["Vitamin D3"]


@pytest.mark.parametrize(
    "bad",
    [
        {"blood_pressure": "very high"},
        {"smoking": "never"},  # typo'd field name: extra="forbid"
        {"medications": [{"name": "Lisinopril"}]},  # frequency is required
        {"medications": [{"name": "X", "frequency": "once daily", "dosage": 10}]},  # dose without unit
        {"allergies": [{"allergen": "Penicillin", "category": "drug"}]},  # not a shared category
        {"medication_names": ["  "]},
    ],
)
def test_bad_profile_is_422(bad, fake_claude):
    r = client.post(URL, json={"symptoms": ["Cough"], "profile": bad})
    assert r.status_code == 422
    assert fake_claude.calls == []


# ---------------------------------------------------------------------------
# Red flags
# ---------------------------------------------------------------------------

def test_no_red_flags_keeps_claudes_urgency(no_model, fake_claude):
    body = client.post(URL, json={"symptoms": ["Cough"]}).json()
    assert body["urgency"] == "self_care"
    assert body["red_flags"] == []
    assert fake_claude.calls[0]["red_flags"] == []


def test_red_flags_override_a_mild_answer_from_claude(no_model, fake_claude):
    # App chip labels; the model is unavailable, the rules still fire
    body = client.post(URL, json={"symptoms": ["Chest pain", "Shortness of breath"]}).json()
    assert [f["rule_id"] for f in body["red_flags"]] == ["heart_attack"]
    assert body["urgency"] == "emergency"
    assert body["next_step"] == "Call 911 or go to the nearest ER now"
    assert body["warning_signs"] == []
    assert "heart or lung emergency" in body["advice"]
    # Claude was told, and its conditions are still shown
    assert fake_claude.calls[0]["red_flags"][0].rule_id == "heart_attack"
    assert body["conditions"][0]["name"] == "Common cold"


def test_red_flags_keep_claudes_wording_when_it_agrees(no_model, fake_claude):
    fake_claude.result = mild_result(urgency="emergency", next_step="Call 911 now", warning_signs=["x"])
    body = client.post(URL, json={"symptoms": ["Chest pain", "Sweating"]}).json()
    assert body["next_step"] == "Call 911 now"
    assert body["warning_signs"] == []  # self-care only


def test_emergency_is_returned_even_when_claude_fails(no_model, fake_claude):
    request = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    fake_claude.result = anthropic.APIConnectionError(request=request)
    r = client.post(URL, json={"symptoms": ["Slurred speech"]})
    assert r.status_code == 200
    body = r.json()
    assert body["urgency"] == "emergency"
    assert body["conditions"] == []
    assert body["red_flags"][0]["rule_id"] == "stroke"


def test_claude_failure_without_red_flags_is_502(no_model, fake_claude):
    fake_claude.result = RuntimeError("Claude declined this request")
    assert client.post(URL, json={"symptoms": ["Cough"]}).status_code == 502
