import pytest
from pathlib import Path
from pact import Pact, match


@pytest.fixture
def pact():
    """Set up a Pact mock provider for consumer tests."""
    pact = Pact("StreamlitFrontend", "FastAPIBackend").with_specification("V4")
    yield pact
    # Сохраняем pact-файл после теста
    pact_dir = Path(__file__).parent.parent / "pacts"
    pact_dir.mkdir(exist_ok=True)
    pact.write_file(pact_dir)


def test_create_short_link_contract(pact):
    """
    Consumer-тест: Frontend ожидает, что POST /api/links вернёт short_url.
    Этот тест генерирует pact-файл для верификации Backend'ом.
    """
    # Описываем ожидаемый ответ
    response = {
        "short_url": match.regex(
            "http://localhost:8000/s/abc123",
            regex=r"http://localhost:8000/s/[a-zA-Z0-9]+"
        )
    }
    
    # Описываем тело запроса
    request_body = {
        "long_url": match.regex(
            "https://example.com/very/long/path",
            regex=r"https?://.+"
        )
    }
    
    # Определяем взаимодействие
    (
        pact.upon_receiving("A request to create a short link")
        .given("URL shortening service is available")
        .with_request("POST", "/api/links")
        .with_body(request_body, content_type="application/json")
        .will_respond_with(200)
        .with_body(response, content_type="application/json")
    )
    
    # Запускаем mock-сервер и выполняем запрос
    with pact.serve() as srv:
        import requests
        # Эмулируем запрос от Frontend
        resp = requests.post(
            f"{srv.url}/api/links",
            json={"long_url": "https://example.com/very/long/path"},
            headers={"Content-Type": "application/json"}
        )
        
        # Проверяем, что ответ соответствует ожиданиям
        assert resp.status_code == 200
        data = resp.json()
        assert "short_url" in data
        assert data["short_url"].startswith("http://localhost:8000/s/")