import pytest
from playwright.sync_api import Page, expect
import subprocess
import time
import requests
import os
from pathlib import Path


@pytest.fixture(scope="module", autouse=True)
def start_services():
    """Запускает Backend и Frontend для E2E-тестов."""
    backend_dir = Path(__file__).parent.parent / "backend"
    frontend_dir = Path(__file__).parent.parent / "frontend-streamlit"

    env = os.environ.copy()
    env["TESTING"] = "1"
    env["STREAMLIT_SERVER_HEADLESS"] = "true"

    backend_process = subprocess.Popen(
        ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"],
        cwd=backend_dir,
        env=env,
    )

    frontend_process = subprocess.Popen(
        ["streamlit", "run", "app.py", "--server.port", "8501"],
        cwd=frontend_dir,
        env=env,
    )

    for _ in range(60):
        try:
            requests.get("http://localhost:8000/docs", timeout=1)
            requests.get("http://localhost:8501", timeout=1)
            break
        except requests.ConnectionError:
            time.sleep(0.5)

    yield

    backend_process.terminate()
    backend_process.wait()
    frontend_process.terminate()
    frontend_process.wait()


URL_INPUT = 'input[type="text"]'


def test_successful_short_link_creation(page: Page):
    """
    Сценарий 1: успешное создание короткой ссылки.
    1. Открытие страницы
    2. Ввод URL в поле
    3. Нажатие на кнопку
    4. Проверка появления корректной короткой ссылки
    """
    page.goto("http://localhost:8501")
    page.wait_for_selector(URL_INPUT, timeout=30000)

    # Вводим URL
    url_input = page.locator(URL_INPUT).first
    url_input.fill("https://example.com/test/very/long/url")

    # Нажимаем кнопку "Сократить"
    submit_button = page.get_by_role("button", name="Сократить")
    submit_button.click()

    # Ждём появления блока с короткой ссылкой (берём первый найденный)
    short_link = page.locator("text=http://localhost:8000/s/").first
    expect(short_link).to_be_visible(timeout=15000)


def test_invalid_url_rejected(page: Page):
    """
    Сценарий 2: введённая ссылка не является корректным URL.
    """
    page.goto("http://localhost:8501")
    page.wait_for_selector(URL_INPUT, timeout=30000)

    url_input = page.locator(URL_INPUT).first
    url_input.fill("not-a-valid-url")

    submit_button = page.get_by_role("button", name="Сократить")
    submit_button.click()

    # Проверяем сообщение об ошибке
    error_message = page.locator("text=Некорректный URL")
    expect(error_message).to_be_visible(timeout=15000)


def test_empty_url_warning(page: Page):
    """
    Сценарий 3: пустой URL -> предупреждение.
    """
    page.goto("http://localhost:8501")
    page.wait_for_selector(URL_INPUT, timeout=30000)

    submit_button = page.get_by_role("button", name="Сократить")
    submit_button.click()

    # Проверяем предупреждение
    warning_message = page.locator("text=Пожалуйста, введите URL")
    expect(warning_message).to_be_visible(timeout=15000)