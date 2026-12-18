import pytest


@pytest.fixture(autouse=True)
def no_real_gemini(monkeypatch):
    """Tests never call the real Gemini API, even if backend/.env has a key."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
