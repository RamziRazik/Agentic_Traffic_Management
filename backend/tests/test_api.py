import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client(tmp_path):
    app.state.db_path = tmp_path / "test.db"
    with TestClient(app) as c:
        yield c


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_reset_and_step(client):
    state = client.post("/simulation/reset", json={"scenario": "peak", "seed": 3}).json()
    assert state["scenario"] == "peak" and state["ticks"] == 0
    state = client.post("/simulation/step", json={"ticks": 120}).json()
    assert state["ticks"] == 120
    assert set(state["intersections"]) == {"A", "B"}
    assert state["links"]["A->B"]["capacity"] == 20


def test_state_has_every_approach(client):
    state = client.get("/simulation/state").json()
    for inter in ("A", "B"):
        assert set(state["intersections"][inter]["approaches"]) == {"N", "S", "E", "W"}


@pytest.mark.parametrize("path, body", [
    ("/simulation/reset", {"scenario": "rush"}),
    ("/simulation/reset", {"seed": -1}),
    ("/simulation/step", {"ticks": 0}),
    ("/simulation/step", {"ticks": 10_000}),
])
def test_invalid_data_returns_validation_error(client, path, body):
    assert client.post(path, json=body).status_code == 422
