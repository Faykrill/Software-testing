from app.services import generate_short_code
from app.crud import create_link, get_link_by_code
from unittest.mock import MagicMock
from sqlalchemy.exc import IntegrityError
import pytest


def test_generate_short_code_length():
    code = generate_short_code(length=8)
    assert len(code) == 8


def test_generate_short_code_default_length():
    code = generate_short_code()
    assert len(code) == 6


def test_generate_short_code_uniqueness():
    codes = {generate_short_code() for _ in range(100)}
    # С высокой вероятностью все 100 уникальны
    assert len(codes) == 100


def test_create_link_success(db_session):
    code = create_link(db_session, "https://example.com")
    assert len(code) == 6
    
    link = get_link_by_code(db_session, code)
    assert link.long_url == "https://example.com"


def test_create_link_collision_retry(db_session):
    """Симулируем коллизию — первая попытка падает с IntegrityError."""
    original_add = db_session.add
    call_count = {"n": 0}

    def mock_add(obj):
        call_count["n"] += 1
        if call_count["n"] == 1:
            # Первая попытка падает
            raise IntegrityError(statement="", params={}, orig=None)
        return original_add(obj)

    db_session.add = mock_add
    code = create_link(db_session, "https://example.com")
    assert len(code) == 6


def test_create_link_max_retries_exceeded(db_session):
    """Все попытки генерации падают — RuntimeError."""
    def always_fail(obj):
        raise IntegrityError(statement="", params={}, orig=None)

    db_session.add = always_fail
    with pytest.raises(RuntimeError, match="Не удалось сгенерировать уникальный код"):
        create_link(db_session, "https://example.com", max_retries=3)


def test_get_link_by_code_not_found(db_session):
    result = get_link_by_code(db_session, "no-such-code")
    assert result is None