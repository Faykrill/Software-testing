from unittest.mock import patch
from app import models


def test_create_short_link_success(client, db_session):
    """Успешное создание короткой ссылки."""
    payload = {"long_url": "https://example.com/very/long/path"}
    response = client.post("/api/links", json=payload)
    
    assert response.status_code == 200
    data = response.json()
    assert "short_url" in data
    assert data["short_url"].startswith("http://localhost:8000/s/")
    
    # Проверяем, что запись появилась в БД
    link = db_session.query(models.Link).first()
    assert link is not None
    assert link.long_url == "https://example.com/very/long/path"


def test_create_short_link_invalid_url(client):
    """Некорректный URL отклоняется валидацией Pydantic."""
    payload = {"long_url": "not-a-url"}
    response = client.post("/api/links", json=payload)
    assert response.status_code == 422


def test_create_short_link_missing_body(client):
    """Отсутствующее тело запроса."""
    response = client.post("/api/links", json={})
    assert response.status_code == 422


def test_redirect_success(client, db_session):
    """Успешное перенаправление по короткому коду."""
    # Создаём запись в БД
    link = models.Link(short_code="abc123", long_url="https://example.com")
    db_session.add(link)
    db_session.commit()

    response = client.get("/s/abc123", follow_redirects=False)
    assert response.status_code == 307
    assert response.headers["location"] == "https://example.com"


def test_redirect_not_found(client):
    """Код не найден — 404."""
    response = client.get("/s/nonexistent")
    assert response.status_code == 404


def test_create_short_link_db_error(client, db_session):
    """Ошибка БД при создании (например, дубликат после 5 попыток)."""
    with patch("app.crud.create_link", side_effect=RuntimeError("Не удалось сгенерировать уникальный код")):
        # dependency_overrides уже установлен, но crud.create_link вызывается внутри эндпоинта
        # Нужно переопределить crud через patch
        pass
    
    # Другой подход — мок через patch эндпоинта:
    with patch("app.main.crud.create_link", side_effect=RuntimeError("fail")):
        response = client.post("/api/links", json={"long_url": "https://example.com"})
        assert response.status_code == 500
        assert "fail" in response.json()["detail"]