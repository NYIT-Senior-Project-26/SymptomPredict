"""The model trains itself on the first prediction when no model file exists.

Run from backend/:  pytest tests/test_model_autotrain.py -v

Every test points ml_layer.config.MODEL_PATH at a temp folder, so the real
backend/models/lgbm_model.pkl is never read, replaced or deleted.
"""

import threading
import time

import joblib
import pytest

import ml_layer.train_model as train_module
from app.prediction import ml_model
from ml_layer import config
from ml_layer.model import load_model


@pytest.fixture
def model_path(tmp_path, monkeypatch):
    path = tmp_path / "models" / "lgbm_model.pkl"
    monkeypatch.setattr(config, "MODEL_PATH", path)
    monkeypatch.setattr(ml_model, "_training_failed", False)
    load_model.cache_clear()
    yield path
    load_model.cache_clear()


def fake_trainer(calls: list, delay: float = 0.0):
    """Stands in for train_and_save: records the call and saves a tiny stand-in model."""

    def train(path):
        calls.append(path)
        time.sleep(delay)
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump({"stand-in": "model"}, path)

    return train


def test_first_prediction_trains_and_saves_a_real_model(model_path):
    assert not model_path.exists()
    ranking = ml_model.rank(["Rash", "Itching"], {})
    assert model_path.exists()
    assert ranking.available
    assert ranking.candidates[0].name == "fungal infection"
    # No temp files left next to the model
    assert [p.name for p in model_path.parent.iterdir()] == ["lgbm_model.pkl"]


def test_existing_model_is_loaded_not_retrained(model_path, monkeypatch):
    calls = []
    monkeypatch.setattr(train_module, "train_and_save", fake_trainer(calls))
    model_path.parent.mkdir(parents=True)
    joblib.dump({"already": "trained"}, model_path)
    assert ml_model._load() == {"already": "trained"}
    assert calls == []


def test_later_predictions_reuse_the_trained_model(model_path, monkeypatch):
    calls = []
    monkeypatch.setattr(train_module, "train_and_save", fake_trainer(calls))
    first = ml_model._load()
    second = ml_model._load()
    assert first == second == {"stand-in": "model"}
    assert calls == [model_path]


def test_concurrent_first_requests_train_only_once(model_path, monkeypatch):
    calls = []
    monkeypatch.setattr(train_module, "train_and_save", fake_trainer(calls, delay=0.3))
    results = []
    threads = [threading.Thread(target=lambda: results.append(ml_model._load())) for _ in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(calls) == 1
    assert results == [{"stand-in": "model"}] * 5


def test_failed_training_falls_back_and_is_not_retried(model_path, monkeypatch):
    calls = []

    def broken(path):
        calls.append(path)
        raise RuntimeError("dataset missing")

    monkeypatch.setattr(train_module, "train_and_save", broken)
    assert ml_model._load() is None
    assert ml_model._load() is None
    assert len(calls) == 1  # a broken setup doesn't cost every request a training run
    ranking = ml_model.rank(["Rash"], {})
    assert not ranking.available and ranking.unmatched == ["Rash"]
